import os
import sys
import time
import pandas as pd
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from api.index import app
from api import db_pg
from reliefmesh_ai.agents import (
    DEFAULT_INVENTORY,
    DEFAULT_VEHICLES,
    weather_agent,
    inventory_agent,
    route_agent,
    fleet_agent,
    dispatch_agent,
    orchestrator_run_queue,
)


@pytest.fixture(autouse=True)
def clean_local_db():
    if os.path.exists(db_pg.LOCAL_DB_PATH):
        os.remove(db_pg.LOCAL_DB_PATH)
    db_pg.init_local_db()
    yield
    if os.path.exists(db_pg.LOCAL_DB_PATH):
        os.remove(db_pg.LOCAL_DB_PATH)


def test_health_and_routes():
    client = TestClient(app)
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["ok"] is True
    routes = {r.path for r in app.routes}
    for expected in [
        "/api/health",
        "/api/requests",
        "/api/requests/track",
        "/api/auth/login",
        "/api/auth/logout",
        "/api/auth/me",
        "/api/coordinator/overview",
        "/api/coordinator/plan",
        "/api/coordinator/decide",
    ]:
        assert expected in routes


def test_all_six_agents():
    inv = pd.DataFrame(DEFAULT_INVENTORY)
    veh = pd.DataFrame(DEFAULT_VEHICLES)

    w, _ = weather_agent("Flood", "Central", "REQ-1")
    assert w["risk"] == "HIGH" and "Central" in w["blocked_areas"]

    inv_res, _ = inventory_agent(inv, "Water", 850, "REQ-1")
    assert inv_res["ok"] and len(inv_res["allocations"]) == 2

    path, _ = route_agent("North", "South", ["Central"], "REQ-1")
    assert path[0] == "North" and path[-1] == "South"

    fl_res, _ = fleet_agent(veh, 850, "REQ-1")
    assert fl_res["ok"] and len(fl_res["vehicles"]) == 2

    req = {"id": "REQ-1", "area": "Central", "priority": "Critical", "item": "Water", "quantity": 850, "scenario": "Flood"}
    d_res, _ = dispatch_agent(req, inv, veh)
    assert d_res["ok"] and d_res["status"] == "PENDING_APPROVAL"

    q_res, _ = orchestrator_run_queue([req], inv, veh)
    assert len(q_res) == 1 and q_res[0]["ok"]


def test_request_validation_idempotency_and_token_privacy():
    client = TestClient(app)
    bad = client.post("/api/requests", json={"requester_name": "", "organisation": "Org", "disaster_type": "Flood", "area": "Central", "supply_item": "Water", "quantity": -5, "priority": "Critical"})
    assert bad.status_code == 422

    payload = {
        "requester_name": "Alice Private",
        "organisation": "Red Cross",
        "disaster_type": "Flood",
        "area": "Central",
        "supply_item": "Water",
        "quantity": 100,
        "priority": "Critical",
        "description": "Urgent",
        "idempotency_key": "idem-unique-1",
    }
    r1 = client.post("/api/requests", json=payload)
    assert r1.status_code == 200
    d1 = r1.json()

    r2 = client.post("/api/requests", json=payload)
    assert r2.status_code == 200
    assert r2.json()["id"] == d1["id"]

    # Wrong token rejected
    assert client.get(f"/api/requests/track?id={d1['id']}&token=wrong").status_code == 404
    # Valid token returns status WITHOUT private requester_name
    tr = client.get(f"/api/requests/track?id={d1['id']}&token={d1['tracking_token']}")
    assert tr.status_code == 200
    assert "requester_name" not in tr.json()


def test_coordinator_auth_rbac_and_csrf():
    client = TestClient(app)
    assert client.get("/api/coordinator/overview").status_code == 401
    assert client.post("/api/coordinator/plan").status_code == 401

    bad_login = client.post("/api/auth/login", json={"email": "coordinator@reliefmesh.local", "password": "wrong"})
    assert bad_login.status_code == 401

    login = client.post("/api/auth/login", json={"email": "coordinator@reliefmesh.local", "password": "ReliefMeshDemo2026!"})
    assert login.status_code == 200
    csrf = login.json()["csrf_token"]

    assert client.get("/api/coordinator/overview").status_code == 200
    # Missing CSRF rejected with 403
    assert client.post("/api/coordinator/plan").status_code == 403
    # Valid CSRF succeeds
    assert client.post("/api/coordinator/plan", headers={"X-CSRF-Token": csrf}).status_code == 200


def test_atomic_approval_conflicts_and_rollback():
    client = TestClient(app)
    r = client.post("/api/requests", json={
        "requester_name": "Bob", "organisation": "NGO", "disaster_type": "Flood",
        "area": "Central", "supply_item": "Water", "quantity": 600, "priority": "Critical"
    }).json()

    login = client.post("/api/auth/login", json={"email": "coordinator@reliefmesh.local", "password": "ReliefMeshDemo2026!"}).json()
    csrf = login["csrf_token"]

    plan = client.post("/api/coordinator/plan", headers={"X-CSRF-Token": csrf}).json()
    rec = plan["results"][0]
    assert rec["ok"]

    # First approval succeeds
    ok1 = client.post("/api/coordinator/decide", json={"request_id": r["id"], "decision": "APPROVED", "recommendation": rec}, headers={"X-CSRF-Token": csrf})
    assert ok1.status_code == 200

    # Competing simultaneous/second approval fails with 409 Conflict
    ok2 = client.post("/api/coordinator/decide", json={"request_id": r["id"], "decision": "APPROVED", "recommendation": rec}, headers={"X-CSRF-Token": csrf})
    assert ok2.status_code == 409

    # Verify no duplicate dispatch records
    assert len(db_pg.list_dispatch_records()) == 1


def test_production_guard_refuses_sqlite(monkeypatch):
    monkeypatch.setattr(db_pg, "IS_PROD", True)
    monkeypatch.setattr(db_pg, "SUPABASE_URL", "")
    monkeypatch.setattr(db_pg, "SUPABASE_SERVICE_ROLE_KEY", "")
    with pytest.raises(RuntimeError, match="Production environment requires SUPABASE_URL"):
        db_pg.using_supabase()


def test_benchmark_six_agent_workflow():
    inv = pd.DataFrame(DEFAULT_INVENTORY)
    veh = pd.DataFrame(DEFAULT_VEHICLES)
    queue = [
        {"id": f"REQ-{i}", "created_seq": i, "scenario": "Flood", "area": "Central", "priority": "Critical", "item": "Water", "quantity": 100}
        for i in range(10)
    ]
    t0 = time.perf_counter()
    results, _ = orchestrator_run_queue(queue, inv, veh)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    assert len(results) == 10
    print(f"\nBENCHMARK_10_REQUESTS_MS={elapsed_ms:.2f}")

