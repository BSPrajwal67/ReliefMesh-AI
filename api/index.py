"""
ReliefMesh AI — FastAPI Backend Entry Point for Vercel Functions (/api/*)
Reuses all six logical agents from reliefmesh_ai/agents.py.
"""

import os
import sys
from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, Field

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from reliefmesh_ai.agents import PRIORITY_RANK, orchestrator_run_queue
from api.auth_supa import (
    COOKIE_NAME,
    authenticate_coordinator,
    create_session_token,
    require_coordinator,
)
from api import db_pg

app = FastAPI(title="ReliefMesh AI API", version="2.0.0")


class SubmitRequestBody(BaseModel):
    requester_name: str = Field(min_length=1, max_length=120)
    organisation: str = Field(min_length=1, max_length=120)
    disaster_type: str = Field(pattern="^(Flood|Cyclone|Supply disruption)$")
    area: str = Field(pattern="^(North|Central|South|East|West)$")
    supply_item: str = Field(pattern="^(Water|Food|Medicine)$")
    quantity: int = Field(gt=0, le=5000)
    priority: str = Field(pattern="^(Critical|High|Medium|Low)$")
    description: str = Field(default="", max_length=500)
    idempotency_key: str | None = None


class LoginBody(BaseModel):
    email: str
    password: str


class DecideBody(BaseModel):
    request_id: str
    decision: str = Field(pattern="^(APPROVED|REJECTED)$")
    recommendation: dict | None = None


@app.get("/")
@app.get("/api/health")
def health():
    return {"ok": True, "service": "ReliefMesh AI FastAPI", "version": "2.0.0"}


@app.post("/api/requests")
def create_request(body: SubmitRequestBody):
    return db_pg.submit_request(body.model_dump())


@app.get("/api/requests/track")
def track_request(id: str, token: str):
    record = db_pg.track_request(id, token)
    if not record:
        raise HTTPException(status_code=404, detail="Request not found or invalid tracking token.")
    return record


@app.post("/api/auth/login")
def login(body: LoginBody, response: Response):
    ok, msg, email = authenticate_coordinator(body.email, body.password)
    if not ok or not email:
        raise HTTPException(status_code=401, detail=msg)
    token, csrf = create_session_token(email)
    is_prod = os.getenv("APP_ENV") == "production" or os.getenv("VERCEL") == "1"
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        secure=is_prod,
        samesite="lax",
        max_age=8 * 3600,
        path="/",
    )
    return {"ok": True, "email": email, "role": "coordinator", "csrf_token": csrf}


@app.post("/api/auth/logout")
def logout(response: Response):
    response.delete_cookie(key=COOKIE_NAME, path="/")
    return {"ok": True}


@app.get("/api/auth/me")
def me(request: Request):
    user = require_coordinator(request, check_csrf=False)
    return {"ok": True, "email": user["email"], "role": user["role"], "csrf_token": user["csrf"]}


@app.get("/api/coordinator/overview")
def coordinator_overview(request: Request):
    require_coordinator(request, check_csrf=False)
    reqs = db_pg.list_all_requests()
    inv_df, veh_df = db_pg.get_inventory_and_fleet()
    records = db_pg.list_dispatch_records()
    return {
        "requests": reqs,
        "inventory": inv_df.to_dict(orient="records"),
        "vehicles": veh_df.to_dict(orient="records"),
        "dispatch_history": records,
    }


@app.post("/api/coordinator/plan")
def coordinator_plan(request: Request):
    require_coordinator(request, check_csrf=True)
    reqs = db_pg.list_all_requests()
    pending = [r for r in reqs if r["status"] in ("PENDING", "PLANNED")]
    if not pending:
        return {"results": [], "logs": []}

    sorted_pending = sorted(pending, key=lambda r: (-PRIORITY_RANK.get(r["priority"], 0), r["created_at"]))
    agent_reqs = [
        {
            "id": r["id"],
            "created_seq": idx,
            "scenario": r["disaster_type"],
            "area": r["area"],
            "priority": r["priority"],
            "item": r["supply_item"],
            "quantity": r["quantity"],
        }
        for idx, r in enumerate(sorted_pending)
    ]
    inv_df, veh_df = db_pg.get_inventory_and_fleet()
    results, logs = orchestrator_run_queue(agent_reqs, inv_df, veh_df)
    db_pg.save_plan_results(results, logs)
    return {"results": results, "logs": logs}


@app.post("/api/coordinator/decide")
def coordinator_decide(body: DecideBody, request: Request):
    user = require_coordinator(request, check_csrf=True)
    ok, msg = db_pg.atomic_decide(body.request_id, body.decision, user["email"], body.recommendation)
    if not ok:
        raise HTTPException(status_code=409, detail=msg)
    return {"ok": True, "message": msg}

