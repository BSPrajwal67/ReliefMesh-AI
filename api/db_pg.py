"""
ReliefMesh AI — Backend Database Layer (Supabase PostgreSQL + Local-Only SQLite Guard)
Production (APP_ENV=production or VERCEL=1) requires Supabase and never falls back to SQLite.
"""

import os
from datetime import datetime, timezone
import json
import secrets
import sqlite3
import uuid
import pandas as pd

from reliefmesh_ai.agents import DEFAULT_INVENTORY, DEFAULT_VEHICLES

IS_PROD = os.getenv("APP_ENV") == "production" or os.getenv("VERCEL") == "1"
SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip()
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()

LOCAL_DB_PATH = os.path.join(os.path.dirname(__file__), "..", "reliefmesh_ai", "reliefmesh_demo.db")


def using_supabase() -> bool:
    if SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY:
        return True
    if IS_PROD:
        raise RuntimeError(
            "FATAL: Production environment requires SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY. "
            "SQLite fallback is disabled in production."
        )
    return False


def _get_supabase():
    from supabase import create_client
    return create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)


def _get_sqlite() -> sqlite3.Connection:
    conn = sqlite3.connect(LOCAL_DB_PATH, check_same_thread=False, timeout=10.0)
    conn.row_factory = sqlite3.Row
    return conn


def init_local_db() -> None:
    if using_supabase():
        return
    conn = _get_sqlite()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS emergency_requests (
                id TEXT PRIMARY KEY,
                tracking_token TEXT NOT NULL,
                idempotency_key TEXT UNIQUE NOT NULL,
                requester_name TEXT NOT NULL,
                organisation TEXT NOT NULL,
                disaster_type TEXT NOT NULL,
                area TEXT NOT NULL,
                supply_item TEXT NOT NULL,
                quantity INTEGER NOT NULL CHECK (quantity > 0),
                priority TEXT NOT NULL,
                description TEXT,
                status TEXT NOT NULL DEFAULT 'PENDING',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS dispatch_recommendations (
                id TEXT PRIMARY KEY,
                request_id TEXT NOT NULL,
                allocations_json TEXT NOT NULL,
                vehicles_json TEXT NOT NULL,
                routes_json TEXT NOT NULL,
                failure_reason TEXT,
                agent_logs_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS approval_history (
                id TEXT PRIMARY KEY,
                request_id TEXT NOT NULL,
                coordinator_email TEXT NOT NULL,
                decision TEXT NOT NULL,
                notes TEXT,
                decided_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS dispatch_records (
                id TEXT PRIMARY KEY,
                request_id TEXT NOT NULL,
                warehouses_summary TEXT NOT NULL,
                vehicles_summary TEXT NOT NULL,
                approved_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS warehouses_inventory (
                warehouse TEXT PRIMARY KEY,
                location TEXT NOT NULL,
                water_units INTEGER NOT NULL,
                food_units INTEGER NOT NULL,
                medicine_units INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS vehicles_fleet (
                vehicle TEXT PRIMARY KEY,
                location TEXT NOT NULL,
                capacity INTEGER NOT NULL,
                available INTEGER NOT NULL
            );
            """
        )
        if conn.execute("SELECT COUNT(*) FROM warehouses_inventory").fetchone()[0] == 0:
            for w in DEFAULT_INVENTORY:
                conn.execute(
                    "INSERT INTO warehouses_inventory VALUES (?, ?, ?, ?, ?)",
                    (w["Warehouse"], w["Location"], w["Water (units)"], w["Food (units)"], w["Medicine (units)"]),
                )
        if conn.execute("SELECT COUNT(*) FROM vehicles_fleet").fetchone()[0] == 0:
            for v in DEFAULT_VEHICLES:
                conn.execute(
                    "INSERT INTO vehicles_fleet VALUES (?, ?, ?, ?)",
                    (v["Vehicle"], v["Location"], v["Capacity"], 1 if v["Available"] else 0),
                )
        conn.commit()
    finally:
        conn.close()


def get_inventory_and_fleet() -> tuple[pd.DataFrame, pd.DataFrame]:
    if using_supabase():
        sb = _get_supabase()
        inv_rows = sb.table("warehouses_inventory").select("*").execute().data
        veh_rows = sb.table("vehicles_fleet").select("*").execute().data
        inv_df = pd.DataFrame([
            {
                "Warehouse": r["warehouse"],
                "Location": r["location"],
                "Water (units)": r["water_units"],
                "Food (units)": r["food_units"],
                "Medicine (units)": r["medicine_units"],
            }
            for r in inv_rows
        ])
        veh_df = pd.DataFrame([
            {
                "Vehicle": r["vehicle"],
                "Location": r["location"],
                "Capacity": r["capacity"],
                "Available": bool(r["available"]),
            }
            for r in veh_rows
        ])
        return inv_df, veh_df

    init_local_db()
    conn = _get_sqlite()
    try:
        inv_rows = conn.execute("SELECT * FROM warehouses_inventory").fetchall()
        veh_rows = conn.execute("SELECT * FROM vehicles_fleet").fetchall()
        inv_df = pd.DataFrame([
            {
                "Warehouse": r["warehouse"],
                "Location": r["location"],
                "Water (units)": r["water_units"],
                "Food (units)": r["food_units"],
                "Medicine (units)": r["medicine_units"],
            }
            for r in inv_rows
        ])
        veh_df = pd.DataFrame([
            {
                "Vehicle": r["vehicle"],
                "Location": r["location"],
                "Capacity": r["capacity"],
                "Available": bool(r["available"]),
            }
            for r in veh_rows
        ])
        return inv_df, veh_df
    finally:
        conn.close()


def submit_request(payload: dict) -> dict:
    req_id = f"REQ-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(2).upper()}"
    token = secrets.token_urlsafe(12)
    now_iso = datetime.now(timezone.utc).isoformat()
    idem = payload.get("idempotency_key") or str(uuid.uuid4())

    if using_supabase():
        sb = _get_supabase()
        existing = sb.table("emergency_requests").select("id,tracking_token,status,created_at").eq("idempotency_key", idem).execute().data
        if existing:
            return existing[0]
        row = {
            "id": req_id,
            "tracking_token": token,
            "idempotency_key": idem,
            "requester_name": payload["requester_name"].strip(),
            "organisation": payload["organisation"].strip(),
            "disaster_type": payload["disaster_type"],
            "area": payload["area"],
            "supply_item": payload["supply_item"],
            "quantity": int(payload["quantity"]),
            "priority": payload["priority"],
            "description": payload.get("description", "").strip(),
            "status": "PENDING",
            "created_at": now_iso,
        }
        sb.table("emergency_requests").insert(row).execute()
        return {"id": req_id, "tracking_token": token, "status": "PENDING", "created_at": now_iso}

    init_local_db()
    conn = _get_sqlite()
    try:
        existing = conn.execute(
            "SELECT id, tracking_token, status, created_at FROM emergency_requests WHERE idempotency_key = ?",
            (idem,),
        ).fetchone()
        if existing:
            return dict(existing)
        conn.execute(
            """
            INSERT INTO emergency_requests (
                id, tracking_token, idempotency_key, requester_name, organisation,
                disaster_type, area, supply_item, quantity, priority, description, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', ?)
            """,
            (
                req_id, token, idem,
                payload["requester_name"].strip(), payload["organisation"].strip(),
                payload["disaster_type"], payload["area"], payload["supply_item"],
                int(payload["quantity"]), payload["priority"],
                payload.get("description", "").strip(), now_iso,
            ),
        )
        conn.commit()
        return {"id": req_id, "tracking_token": token, "status": "PENDING", "created_at": now_iso}
    finally:
        conn.close()


def track_request(request_id: str, tracking_token: str) -> dict | None:
    if using_supabase():
        sb = _get_supabase()
        rows = (
            sb.table("emergency_requests")
            .select("id,disaster_type,area,supply_item,quantity,priority,status,created_at")
            .eq("id", request_id.strip())
            .eq("tracking_token", tracking_token.strip())
            .execute()
            .data
        )
        return rows[0] if rows else None

    init_local_db()
    conn = _get_sqlite()
    try:
        row = conn.execute(
            """
            SELECT id, disaster_type, area, supply_item, quantity, priority, status, created_at
            FROM emergency_requests WHERE id = ? AND tracking_token = ?
            """,
            (request_id.strip(), tracking_token.strip()),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def list_all_requests() -> list[dict]:
    if using_supabase():
        sb = _get_supabase()
        return sb.table("emergency_requests").select("*").order("created_at", desc=True).execute().data
    init_local_db()
    conn = _get_sqlite()
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM emergency_requests ORDER BY created_at DESC").fetchall()]
    finally:
        conn.close()


def save_plan_results(results: list[dict], logs: list[dict]) -> None:
    now_iso = datetime.now(timezone.utc).isoformat()
    if using_supabase():
        sb = _get_supabase()
        for res in results:
            sb.table("dispatch_recommendations").insert({
                "request_id": res["request_id"],
                "allocations_json": res.get("allocations", []),
                "vehicles_json": res.get("vehicles", []),
                "routes_json": res.get("routes", []),
                "failure_reason": res.get("reason"),
                "agent_logs_json": logs,
                "created_at": now_iso,
            }).execute()
            sb.table("emergency_requests").update({"status": "PLANNED" if res["ok"] else "FAILED"}).eq("id", res["request_id"]).execute()
        return

    init_local_db()
    conn = _get_sqlite()
    try:
        for res in results:
            conn.execute(
                """
                INSERT INTO dispatch_recommendations (
                    id, request_id, allocations_json, vehicles_json, routes_json,
                    failure_reason, agent_logs_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid.uuid4()), res["request_id"],
                    json.dumps(res.get("allocations", [])), json.dumps(res.get("vehicles", [])),
                    json.dumps(res.get("routes", [])), res.get("reason"),
                    json.dumps(logs), now_iso,
                ),
            )
            conn.execute(
                "UPDATE emergency_requests SET status = ? WHERE id = ?",
                ("PLANNED" if res["ok"] else "FAILED", res["request_id"]),
            )
        conn.commit()
    finally:
        conn.close()


def atomic_decide(request_id: str, decision: str, coordinator_email: str, recommendation: dict | None) -> tuple[bool, str]:
    now_iso = datetime.now(timezone.utc).isoformat()
    if using_supabase():
        sb = _get_supabase()
        allocs = recommendation.get("allocations", []) if recommendation else []
        vehs = [v["Vehicle"] for v in recommendation.get("vehicles", [])] if recommendation else []
        item = recommendation.get("item", "") if recommendation else ""
        res = sb.rpc(
            "approve_dispatch_atomic",
            {
                "p_request_id": request_id,
                "p_decision": decision,
                "p_coordinator_email": coordinator_email,
                "p_item": item,
                "p_allocations": allocs,
                "p_vehicles": vehs,
            },
        ).execute().data
        if isinstance(res, list) and res:
            res = res[0]
        return bool(res.get("ok")), str(res.get("message", "Done"))

    init_local_db()
    conn = _get_sqlite()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT status FROM emergency_requests WHERE id = ?", (request_id,)).fetchone()
        if not row:
            conn.rollback()
            return False, f"Request {request_id} not found."
        if row["status"] in ("APPROVED", "REJECTED"):
            conn.rollback()
            return False, f"Conflict: {request_id} is already {row['status']}."

        if decision == "REJECTED":
            conn.execute("UPDATE emergency_requests SET status = 'REJECTED' WHERE id = ?", (request_id,))
            conn.execute(
                "INSERT INTO approval_history VALUES (?, ?, ?, 'REJECTED', 'Rejected by coordinator', ?)",
                (str(uuid.uuid4()), request_id, coordinator_email, now_iso),
            )
            conn.commit()
            return True, f"Request {request_id} rejected."

        if not recommendation or not recommendation.get("ok"):
            conn.rollback()
            return False, "Cannot approve a failed or missing recommendation."

        col_map = {"Water": "water_units", "Food": "food_units", "Medicine": "medicine_units"}
        col = col_map.get(recommendation["item"])
        if not col:
            conn.rollback()
            return False, "Invalid supply item."

        for a in recommendation["allocations"]:
            w_row = conn.execute(f"SELECT {col} FROM warehouses_inventory WHERE warehouse = ?", (a["warehouse"],)).fetchone()
            if not w_row or int(w_row[0]) < int(a["allocated"]):
                conn.rollback()
                return False, f"Insufficient stock in {a['warehouse']}."

        for v in recommendation["vehicles"]:
            v_row = conn.execute("SELECT available FROM vehicles_fleet WHERE vehicle = ?", (v["Vehicle"],)).fetchone()
            if not v_row or int(v_row["available"]) != 1:
                conn.rollback()
                return False, f"Vehicle {v['Vehicle']} is no longer available."

        for a in recommendation["allocations"]:
            conn.execute(
                f"UPDATE warehouses_inventory SET {col} = {col} - ? WHERE warehouse = ?",
                (int(a["allocated"]), a["warehouse"]),
            )
        for v in recommendation["vehicles"]:
            conn.execute("UPDATE vehicles_fleet SET available = 0 WHERE vehicle = ?", (v["Vehicle"],))

        alloc_text = ", ".join(f"{a['warehouse']} ({a['allocated']}u)" for a in recommendation["allocations"])
        veh_text = ", ".join(f"{v['Vehicle']} ({v['AssignedLoad']}/{v['Capacity']}u)" for v in recommendation["vehicles"])

        conn.execute("UPDATE emergency_requests SET status = 'APPROVED' WHERE id = ?", (request_id,))
        conn.execute(
            "INSERT INTO approval_history VALUES (?, ?, ?, 'APPROVED', 'Approved atomically', ?)",
            (str(uuid.uuid4()), request_id, coordinator_email, now_iso),
        )
        conn.execute(
            "INSERT INTO dispatch_records VALUES (?, ?, ?, ?, ?)",
            (str(uuid.uuid4()), request_id, alloc_text, veh_text, now_iso),
        )
        conn.commit()
        return True, f"Dispatch {request_id} approved atomically."
    except sqlite3.Error as exc:
        conn.rollback()
        return False, f"Transaction error: {exc}"
    finally:
        conn.close()


def list_dispatch_records() -> list[dict]:
    if using_supabase():
        sb = _get_supabase()
        return sb.table("dispatch_records").select("*").order("approved_at", desc=True).execute().data
    init_local_db()
    conn = _get_sqlite()
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM dispatch_records ORDER BY approved_at DESC").fetchall()]
    finally:
        conn.close()

