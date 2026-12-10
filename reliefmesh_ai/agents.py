"""
ReliefMesh AI v2.0 — Multi-Agent Core Logic
Simulated decision-support agents for emergency response & supply chain logistics.
"""

from collections import deque
from datetime import datetime
import pandas as pd

# -------------------- CONSTANTS & SIMULATED DATA --------------------
PRIORITY_RANK = {
    "Critical": 4,
    "High": 3,
    "Medium": 2,
    "Low": 1,
}

AREAS = ["North", "Central", "South", "East", "West"]

SAMPLE_ROAD_GRAPH = {
    "North": ["Central", "East"],
    "Central": ["North", "South", "East", "West"],
    "South": ["Central", "West"],
    "East": ["North", "Central"],
    "West": ["Central", "South"],
}

DEFAULT_INVENTORY = [
    {"Warehouse": "North Hub", "Location": "North", "Water (units)": 500, "Food (units)": 300, "Medicine (units)": 120},
    {"Warehouse": "Central Hub", "Location": "Central", "Water (units)": 350, "Food (units)": 450, "Medicine (units)": 200},
    {"Warehouse": "South Hub", "Location": "South", "Water (units)": 600, "Food (units)": 250, "Medicine (units)": 160},
]

DEFAULT_VEHICLES = [
    {"Vehicle": "TRK-01", "Location": "North", "Capacity": 400, "Available": True},
    {"Vehicle": "TRK-02", "Location": "Central", "Capacity": 300, "Available": True},
    {"Vehicle": "TRK-03", "Location": "South", "Capacity": 500, "Available": True},
]


def _log_entry(agent: str, message: str, level: str = "INFO", request_id: str | None = None) -> dict:
    """Create a structured agent activity log entry."""
    return {
        "timestamp": datetime.now().strftime("%H:%M:%S"),
        "agent": agent,
        "level": level,
        "request_id": request_id or "-",
        "message": message,
    }


# -------------------- SPECIALIST AGENTS --------------------
def weather_agent(scenario: str, affected_area: str, request_id: str | None = None) -> tuple[dict, list[dict]]:
    """Assess simulated disaster scenario and flag blocked intermediate areas."""
    risk_map = {
        "Flood": "HIGH",
        "Cyclone": "HIGH",
        "Supply disruption": "MEDIUM",
    }
    risk = risk_map.get(scenario, "MEDIUM")
    blocked = [affected_area]
    msg = (
        f"Simulated {scenario} in {affected_area} -> Risk: {risk}. "
        f"Flagged {affected_area} as blocked for intermediate transit."
    )
    result = {
        "scenario": scenario,
        "risk": risk,
        "blocked_areas": blocked,
        "message": msg,
    }
    logs = [_log_entry("Weather Agent", msg, "WARNING" if risk == "HIGH" else "INFO", request_id)]
    return result, logs


def inventory_agent(
    inventory_df: pd.DataFrame,
    item: str,
    quantity: int,
    request_id: str | None = None,
) -> tuple[dict, list[dict]]:
    """
    Multi-warehouse inventory allocation.
    Combines available stock from multiple warehouses (largest stock first) to fulfil one request.
    Does NOT mutate inventory_df; returns tentative allocations.
    """
    col = f"{item} (units)"
    if col not in inventory_df.columns:
        msg = f"Supply type '{item}' not found in warehouse inventory."
        return {"ok": False, "reason": msg, "allocations": [], "total_available": 0}, [
            _log_entry("Inventory Agent", msg, "ERROR", request_id)
        ]

    available_stocks = []
    for _, row in inventory_df.iterrows():
        avail = max(0, int(row[col]))
        if avail > 0:
            available_stocks.append({
                "warehouse": row["Warehouse"],
                "location": row["Location"],
                "available": avail,
            })

    available_stocks.sort(key=lambda x: x["available"], reverse=True)
    total_available = sum(s["available"] for s in available_stocks)

    if total_available < quantity:
        shortfall = quantity - total_available
        msg = (
            f"Insufficient {item}: requested {quantity} units, "
            f"total available across all warehouses is {total_available} units (shortfall: {shortfall} units)."
        )
        return {
            "ok": False,
            "reason": msg,
            "allocations": [],
            "total_available": total_available,
        }, [_log_entry("Inventory Agent", msg, "ERROR", request_id)]

    allocations = []
    remaining = quantity
    for stock in available_stocks:
        if remaining <= 0:
            break
        take = min(stock["available"], remaining)
        allocations.append({
            "warehouse": stock["warehouse"],
            "location": stock["location"],
            "allocated": take,
            "remaining_after": stock["available"] - take,
        })
        remaining -= take

    summary = ", ".join(f"{a['warehouse']}: {a['allocated']}u" for a in allocations)
    msg = f"Allocated {quantity} units of {item} across {len(allocations)} warehouse(s) [{summary}]."
    return {
        "ok": True,
        "allocations": allocations,
        "total_available": total_available,
    }, [_log_entry("Inventory Agent", msg, "SUCCESS", request_id)]


def route_agent(
    origin: str,
    destination: str,
    blocked: list[str],
    request_id: str | None = None,
) -> tuple[list[str], list[dict]]:
    """
    Find shortest path through the sample road network using BFS,
    avoiding blocked intermediate areas (unless it is the destination).
    """
    q = deque([[origin]])
    seen = {origin}
    while q:
        path = q.popleft()
        node = path[-1]
        if node == destination:
            msg = f"Optimal sample route {origin} -> {destination}: {' -> '.join(path)} ({len(path) - 1} hop(s))."
            return path, [_log_entry("Route Agent", msg, "INFO", request_id)]
        for nxt in SAMPLE_ROAD_GRAPH.get(node, []):
            if nxt not in seen and (nxt not in blocked or nxt == destination):
                seen.add(nxt)
                q.append(path + [nxt])

    fallback = [origin, destination]
    msg = f"No unblocked intermediate path {origin} -> {destination}; using direct fallback {' -> '.join(fallback)}."
    return fallback, [_log_entry("Route Agent", msg, "WARNING", request_id)]


def fleet_agent(
    vehicles_df: pd.DataFrame,
    quantity: int,
    request_id: str | None = None,
) -> tuple[dict, list[dict]]:
    """
    Multi-vehicle coordination.
    Assigns one or more available vehicles based on carrying capacity (largest first).
    """
    candidates = vehicles_df[vehicles_df["Available"] == True].copy()
    if candidates.empty:
        msg = "No available vehicles in fleet."
        return {"ok": False, "reason": msg, "vehicles": []}, [
            _log_entry("Fleet Agent", msg, "ERROR", request_id)
        ]

    candidates = candidates.sort_values("Capacity", ascending=False)
    total_capacity = int(candidates["Capacity"].sum())

    if total_capacity < quantity:
        msg = (
            f"Insufficient vehicle capacity: requested {quantity} units, "
            f"total available fleet capacity is {total_capacity} units across {len(candidates)} vehicle(s)."
        )
        return {"ok": False, "reason": msg, "vehicles": []}, [
            _log_entry("Fleet Agent", msg, "ERROR", request_id)
        ]

    assigned = []
    remaining = quantity
    for _, row in candidates.iterrows():
        if remaining <= 0:
            break
        cap = int(row["Capacity"])
        load = min(cap, remaining)
        assigned.append({
            "Vehicle": row["Vehicle"],
            "Location": row["Location"],
            "Capacity": cap,
            "AssignedLoad": load,
        })
        remaining -= load

    summary = ", ".join(f"{v['Vehicle']} ({v['AssignedLoad']}/{v['Capacity']}u)" for v in assigned)
    msg = f"Assigned {len(assigned)} vehicle(s) for {quantity} units: [{summary}]."
    return {"ok": True, "vehicles": assigned}, [_log_entry("Fleet Agent", msg, "SUCCESS", request_id)]


def dispatch_agent(
    request: dict,
    inventory_df: pd.DataFrame,
    vehicles_df: pd.DataFrame,
) -> tuple[dict, list[dict]]:
    """
    Coordinate Weather, Inventory, Route, and Fleet agents for a single emergency request.
    Returns a dispatch recommendation (pending human approval) or a clear failure result.
    """
    req_id = request["id"]
    area = request["area"]
    priority = request["priority"]
    item = request["item"]
    quantity = int(request["quantity"])
    scenario = request["scenario"]

    logs = []

    # 1. Weather Agent
    weather, w_logs = weather_agent(scenario, area, req_id)
    logs.extend(w_logs)

    # 2. Inventory Agent (multi-warehouse)
    inv_res, i_logs = inventory_agent(inventory_df, item, quantity, req_id)
    logs.extend(i_logs)
    if not inv_res["ok"]:
        reason = inv_res["reason"]
        logs.append(_log_entry("Dispatch Agent", f"Dispatch blocked: {reason}", "ERROR", req_id))
        return {
            "ok": False,
            "request_id": req_id,
            "area": area,
            "priority": priority,
            "item": item,
            "quantity": quantity,
            "scenario": scenario,
            "reason": reason,
            "status": "FAILED",
        }, logs

    # 3. Route Agent (for each allocated warehouse)
    routes = []
    for alloc in inv_res["allocations"]:
        path, r_logs = route_agent(alloc["location"], area, weather["blocked_areas"], req_id)
        logs.extend(r_logs)
        routes.append({
            "warehouse": alloc["warehouse"],
            "origin": alloc["location"],
            "destination": area,
            "allocated": alloc["allocated"],
            "path": path,
        })

    # 4. Fleet Agent (multi-vehicle)
    fleet_res, f_logs = fleet_agent(vehicles_df, quantity, req_id)
    logs.extend(f_logs)
    if not fleet_res["ok"]:
        reason = fleet_res["reason"]
        logs.append(_log_entry("Dispatch Agent", f"Dispatch blocked: {reason}", "ERROR", req_id))
        return {
            "ok": False,
            "request_id": req_id,
            "area": area,
            "priority": priority,
            "item": item,
            "quantity": quantity,
            "scenario": scenario,
            "reason": reason,
            "status": "FAILED",
        }, logs

    logs.append(
        _log_entry(
            "Dispatch Agent",
            f"Prepared dispatch recommendation for {req_id} ({priority} · {quantity} {item} -> {area}). Awaiting human approval.",
            "SUCCESS",
            req_id,
        )
    )

    return {
        "ok": True,
        "request_id": req_id,
        "area": area,
        "priority": priority,
        "item": item,
        "quantity": quantity,
        "scenario": scenario,
        "weather": weather,
        "allocations": inv_res["allocations"],
        "routes": routes,
        "vehicles": fleet_res["vehicles"],
        "status": "PENDING_APPROVAL",
    }, logs


def orchestrator_run_queue(
    requests: list[dict],
    inventory_df: pd.DataFrame,
    vehicles_df: pd.DataFrame,
) -> tuple[list[dict], list[dict]]:
    """
    Orchestrator Agent:
    Sorts emergency requests by priority (Critical > High > Medium > Low),
    then runs Dispatch Agent sequentially using tentative resource reservations
    so higher-priority requests get first claim on stock and vehicles.
    Actual inventory_df and vehicles_df are NOT modified until human approval.
    """
    if not requests:
        return [], [_log_entry("Orchestrator", "No emergency requests in queue.", "INFO")]

    sorted_reqs = sorted(
        requests,
        key=lambda r: (-PRIORITY_RANK.get(r["priority"], 0), r.get("created_seq", 0)),
    )

    logs = [
        _log_entry(
            "Orchestrator",
            f"Starting priority-ordered dispatch planning for {len(sorted_reqs)} request(s): "
            + ", ".join(f"{r['id']}({r['priority']})" for r in sorted_reqs),
            "INFO",
        )
    ]

    # Work on tentative copies so real state is untouched until human approval
    tentative_inv = inventory_df.copy()
    tentative_veh = vehicles_df.copy()
    results = []

    for req in sorted_reqs:
        res, req_logs = dispatch_agent(req, tentative_inv, tentative_veh)
        logs.extend(req_logs)
        results.append(res)

        # Reserve resources tentatively for subsequent lower-priority requests in the queue
        if res["ok"]:
            col = f"{req['item']} (units)"
            for alloc in res["allocations"]:
                mask = tentative_inv["Warehouse"] == alloc["warehouse"]
                tentative_inv.loc[mask, col] = (
                    tentative_inv.loc[mask, col].astype(int) - int(alloc["allocated"])
                ).clip(lower=0)
            for veh in res["vehicles"]:
                v_mask = tentative_veh["Vehicle"] == veh["Vehicle"]
                tentative_veh.loc[v_mask, "Available"] = False

    feasible_count = sum(1 for r in results if r["ok"])
    failed_count = len(results) - feasible_count
    logs.append(
        _log_entry(
            "Orchestrator",
            f"Planning complete: {feasible_count} feasible recommendation(s), {failed_count} failed. "
            "Inventory and fleet will only update after human approval.",
            "SUCCESS" if feasible_count > 0 else "WARNING",
        )
    )
    return results, logs


def apply_approved_dispatch(
    recommendation: dict,
    inventory_df: pd.DataFrame,
    vehicles_df: pd.DataFrame,
) -> tuple[bool, str, pd.DataFrame, pd.DataFrame]:
    """
    Validate and commit an approved dispatch recommendation to inventory and fleet.
    Prevents negative inventory and double-booked vehicles.
    """
    if not recommendation.get("ok"):
        return False, "Cannot approve a failed dispatch.", inventory_df, vehicles_df

    inv = inventory_df.copy()
    veh = vehicles_df.copy()
    col = f"{recommendation['item']} (units)"

    # Re-validate stock before mutating
    for alloc in recommendation["allocations"]:
        mask = inv["Warehouse"] == alloc["warehouse"]
        if not mask.any():
            return False, f"Warehouse {alloc['warehouse']} not found.", inventory_df, vehicles_df
        current = int(inv.loc[mask, col].iloc[0])
        if current < int(alloc["allocated"]):
            return (
                False,
                f"Approval blocked: {alloc['warehouse']} only has {current} units of {recommendation['item']} left (needs {alloc['allocated']}).",
                inventory_df,
                vehicles_df,
            )

    # Re-validate vehicles before mutating
    for v in recommendation["vehicles"]:
        v_mask = veh["Vehicle"] == v["Vehicle"]
        if not v_mask.any():
            return False, f"Vehicle {v['Vehicle']} not found.", inventory_df, vehicles_df
        if not bool(veh.loc[v_mask, "Available"].iloc[0]):
            return (
                False,
                f"Approval blocked: Vehicle {v['Vehicle']} is no longer available.",
                inventory_df,
                vehicles_df,
            )

    # Commit deductions
    for alloc in recommendation["allocations"]:
        mask = inv["Warehouse"] == alloc["warehouse"]
        inv.loc[mask, col] = int(inv.loc[mask, col].iloc[0]) - int(alloc["allocated"])

    for v in recommendation["vehicles"]:
        v_mask = veh["Vehicle"] == v["Vehicle"]
        veh.loc[v_mask, "Available"] = False

    return True, f"Dispatch {recommendation['request_id']} approved and inventory/fleet updated.", inv, veh

