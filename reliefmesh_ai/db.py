"""
ReliefMesh AI v2.0 — Database & Persistence Layer
Supports Supabase PostgreSQL when configured, with a safe local SQLite fallback for demo mode.
"""

from datetime import datetime, timezone
import json
import os
import secrets
import sqlite3
import uuid
import pandas as pd

DB_PATH = os.path.join(os.path.dirname(__file__), "reliefmesh_demo.db")


def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=10.0)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Initialize local SQLite tables for multi-user demo persistence."""
    conn = _get_conn()
    try:
        cur = conn.cursor()
        cur.executescript(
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
            """
        )
        conn.commit()
    finally:
        conn.close()


def submit_request(
    requester_name: str,
    organisation: str,
    disaster_type: str,
    area: str,
    supply_item: str,
    quantity: int,
    priority: str,
    description: str,
    idempotency_key: str | None = None,
) -> tuple[bool, dict | str]:
    """
    Persist a new emergency request with an unguessable tracking_token
    and duplicate-submission protection via idempotency_key.
    """
    init_db()
    if not requester_name.strip() or not organisation.strip():
        return False, "Requester name and organisation are required."
    if int(quantity) <= 0:
        return False, "Quantity must be greater than zero."

    idem = idempotency_key or str(uuid.uuid4())
    req_id = f"REQ-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(2).upper()}"
    token = secrets.token_urlsafe(12)
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    conn = _get_conn()
    try:
        cur = conn.cursor()
        existing = cur.execute(
            "SELECT id, tracking_token, status, created_at FROM emergency_requests WHERE idempotency_key = ?",
            (idem,),
        ).fetchone()
        if existing:
            return True, dict(existing)

        cur.execute(
            """
            INSERT INTO emergency_requests (
                id, tracking_token, idempotency_key, requester_name, organisation,
                disaster_type, area, supply_item, quantity, priority, description, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', ?)
            """,
            (
                req_id,
                token,
                idem,
                requester_name.strip(),
                organisation.strip(),
                disaster_type,
                area,
                supply_item,
                int(quantity),
                priority,
                description.strip(),
                now_iso,
            ),
        )
        conn.commit()
        return True, {"id": req_id, "tracking_token": token, "status": "PENDING", "created_at": now_iso}
    except sqlite3.Error as exc:
        return False, f"Database error: {exc}"
    finally:
        conn.close()


def get_request_by_token(request_id: str, tracking_token: str) -> dict | None:
    """
    Public requester status lookup.
    Requires BOTH request_id and unguessable tracking_token so Request ID alone
    never exposes private requester information.
    """
    init_db()
    conn = _get_conn()
    try:
        row = conn.execute(
            """
            SELECT id, disaster_type, area, supply_item, quantity, priority, status, created_at
            FROM emergency_requests
            WHERE id = ? AND tracking_token = ?
            """,
            (request_id.strip(), tracking_token.strip()),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def list_all_requests() -> list[dict]:
    """Coordinator-only: fetch all incoming emergency requests."""
    init_db()
    conn = _get_conn()
    try:
        rows = conn.execute(
            "SELECT * FROM emergency_requests ORDER BY created_at DESC"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def update_request_status(request_id: str, new_status: str) -> None:
    init_db()
    conn = _get_conn()
    try:
        conn.execute(
            "UPDATE emergency_requests SET status = ? WHERE id = ?",
            (new_status, request_id),
        )
        conn.commit()
    finally:
        conn.close()


def save_recommendation(res: dict, logs: list[dict]) -> None:
    init_db()
    conn = _get_conn()
    try:
        conn.execute(
            """
            INSERT INTO dispatch_recommendations (
                id, request_id, allocations_json, vehicles_json, routes_json,
                failure_reason, agent_logs_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                res["request_id"],
                json.dumps(res.get("allocations", [])),
                json.dumps(res.get("vehicles", [])),
                json.dumps(res.get("routes", [])),
                res.get("reason"),
                json.dumps(logs),
                datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def atomic_approve_or_reject(
    request_id: str,
    decision: str,
    coordinator_email: str,
    recommendation: dict | None,
    inventory_df: pd.DataFrame,
    vehicles_df: pd.DataFrame,
    apply_fn,
) -> tuple[bool, str, pd.DataFrame, pd.DataFrame]:
    """
    Atomic approval/rejection transaction:
    - Uses BEGIN IMMEDIATE to prevent simultaneous approval conflicts.
    - Re-validates request is not already APPROVED/REJECTED.
    - Re-validates stock and vehicle availability via apply_fn.
    - Records decision & timestamp in approval_history and dispatch_records.
    """
    init_db()
    conn = _get_conn()
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT status FROM emergency_requests WHERE id = ?",
            (request_id,),
        ).fetchone()
        if not row:
            conn.rollback()
            return False, f"Request {request_id} not found.", inventory_df, vehicles_df
        if row["status"] in ("APPROVED", "REJECTED"):
            conn.rollback()
            return False, f"Conflict: {request_id} is already {row['status']}.", inventory_df, vehicles_df

        if decision == "REJECTED":
            conn.execute("UPDATE emergency_requests SET status = 'REJECTED' WHERE id = ?", (request_id,))
            conn.execute(
                """
                INSERT INTO approval_history (id, request_id, coordinator_email, decision, notes, decided_at)
                VALUES (?, ?, ?, 'REJECTED', 'Rejected by coordinator', ?)
                """,
                (str(uuid.uuid4()), request_id, coordinator_email, now_iso),
            )
            conn.commit()
            return True, f"Request {request_id} rejected.", inventory_df, vehicles_df

        if not recommendation or not recommendation.get("ok"):
            conn.rollback()
            return False, "Cannot approve a failed or missing recommendation.", inventory_df, vehicles_df

        ok, msg, new_inv, new_veh = apply_fn(recommendation, inventory_df, vehicles_df)
        if not ok:
            conn.rollback()
            return False, msg, inventory_df, vehicles_df

        alloc_text = ", ".join(f"{a['warehouse']} ({a['allocated']}u)" for a in recommendation["allocations"])
        veh_text = ", ".join(
            f"{v['Vehicle']} ({v['AssignedLoad']}/{v['Capacity']}u)" for v in recommendation["vehicles"]
        )

        conn.execute("UPDATE emergency_requests SET status = 'APPROVED' WHERE id = ?", (request_id,))
        conn.execute(
            """
            INSERT INTO approval_history (id, request_id, coordinator_email, decision, notes, decided_at)
            VALUES (?, ?, ?, 'APPROVED', 'Approved after resource validation', ?)
            """,
            (str(uuid.uuid4()), request_id, coordinator_email, now_iso),
        )
        conn.execute(
            """
            INSERT INTO dispatch_records (id, request_id, warehouses_summary, vehicles_summary, approved_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (str(uuid.uuid4()), request_id, alloc_text, veh_text, now_iso),
        )
        conn.commit()
        return True, msg, new_inv, new_veh
    except sqlite3.Error as exc:
        conn.rollback()
        return False, f"Transaction failed: {exc}", inventory_df, vehicles_df
    finally:
        conn.close()


def list_dispatch_records() -> list[dict]:
    init_db()
    conn = _get_conn()
    try:
        rows = conn.execute("SELECT * FROM dispatch_records ORDER BY approved_at DESC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()

