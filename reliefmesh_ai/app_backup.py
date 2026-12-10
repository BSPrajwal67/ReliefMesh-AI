import streamlit as st
import pandas as pd
from datetime import datetime

st.set_page_config(page_title="ReliefMesh AI", page_icon="🚑", layout="wide")

# -------------------- DEMO DATA --------------------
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
AREAS = ["North", "Central", "South", "East", "West"]

if "inventory" not in st.session_state:
    st.session_state.inventory = pd.DataFrame(DEFAULT_INVENTORY)
if "vehicles" not in st.session_state:
    st.session_state.vehicles = pd.DataFrame(DEFAULT_VEHICLES)
if "dispatch_result" not in st.session_state:
    st.session_state.dispatch_result = None
if "agent_log" not in st.session_state:
    st.session_state.agent_log = []

# -------------------- LOGIC / AGENTS --------------------
def weather_agent(scenario, affected_area):
    risk = {"Flood": "HIGH", "Cyclone": "HIGH", "Supply disruption": "MEDIUM"}[scenario]
    blocked = [affected_area]
    return {"risk": risk, "blocked_areas": blocked,
            "message": f"{scenario} scenario detected. {affected_area} marked as high-risk."}

def inventory_agent(inventory, required):
    results = []
    for _, row in inventory.iterrows():
        available = int(row[f"{required} (units)"])
        if available > 0:
            results.append({"warehouse": row["Warehouse"], "location": row["Location"],
                            "available": available})
    return sorted(results, key=lambda x: x["available"], reverse=True)

def route_agent(origin, destination, blocked):
    # Simple demo network. A real deployment must use verified live road/closure data.
    graph = {
        "North": ["Central", "East"],
        "Central": ["North", "South", "East", "West"],
        "South": ["Central", "West"],
        "East": ["North", "Central"],
        "West": ["Central", "South"]
    }
    # Breadth-first search avoiding the blocked area, except if it is the destination.
    from collections import deque
    q = deque([[origin]])
    seen = {origin}
    while q:
        path = q.popleft()
        node = path[-1]
        if node == destination:
            return path
        for nxt in graph.get(node, []):
            if nxt not in seen and (nxt not in blocked or nxt == destination):
                seen.add(nxt)
                q.append(path + [nxt])
    return [origin, destination]

def fleet_agent(vehicles, route):
    candidates = vehicles[vehicles["Available"] == True].copy()
    if candidates.empty:
        return None
    # Prefer a vehicle with enough capacity; if none, choose largest available.
    candidates = candidates.sort_values("Capacity", ascending=False)
    return candidates.iloc[0].to_dict()

def dispatch_agent(area, priority, item, quantity, inventory, vehicles, weather):
    stock = inventory_agent(inventory, item)
    stock = [s for s in stock if s["available"] >= quantity]
    if not stock:
        return {"ok": False, "reason": f"No single warehouse has {quantity} units of {item}."}

    source = stock[0]
    route = route_agent(source["location"], area, weather["blocked_areas"])
    vehicle = fleet_agent(vehicles, route)
    if vehicle is None:
        return {"ok": False, "reason": "No available vehicles."}
    if int(vehicle["Capacity"]) < quantity:
        return {"ok": False, "reason": "Available vehicle capacity is insufficient for this request."}

    return {"ok": True, "source": source, "route": route, "vehicle": vehicle,
            "priority": priority, "area": area, "item": item, "quantity": quantity}

# -------------------- SIDEBAR --------------------
st.sidebar.title("🚑 ReliefMesh AI")
st.sidebar.caption("Autonomous emergency response & supply coordination")
page = st.sidebar.radio("Navigation", ["Command Center", "Inventory & Fleet", "How it works"])
st.sidebar.divider()
st.sidebar.caption("Prototype mode · Uses simulated data")
st.sidebar.warning("Not for real-world emergency dispatch. Verify all routes, stock and conditions with authorities.")

# -------------------- COMMAND CENTER --------------------
if page == "Command Center":
    st.title("🚨 Emergency Command Center")
    st.caption("Multi-agent coordination for disaster relief logistics")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Warehouses", len(st.session_state.inventory))
    c2.metric("Vehicles available", int(st.session_state.vehicles["Available"].sum()))
    c3.metric("Tracked areas", len(AREAS))
    c4.metric("Dispatches", 1 if st.session_state.dispatch_result and st.session_state.dispatch_result.get("ok") else 0)

    st.subheader("Create emergency scenario")
    left, right = st.columns(2)
    with left:
        scenario = st.selectbox("Disaster type", ["Flood", "Cyclone", "Supply disruption"])
        affected_area = st.selectbox("Affected area", AREAS, index=1)
        priority = st.select_slider("Emergency priority", options=["Low", "Medium", "High", "Critical"], value="Critical")
    with right:
        item = st.selectbox("Required supply", ["Water", "Food", "Medicine"])
        quantity = st.number_input("Required quantity (units)", min_value=1, max_value=1000, value=100, step=10)
        st.info("The demo uses a sample regional road network and simulated warehouse/vehicle data.")

    if st.button("⚡ Run autonomous response", type="primary", use_container_width=True):
        weather = weather_agent(scenario, affected_area)
        result = dispatch_agent(affected_area, priority, item, int(quantity),
                                st.session_state.inventory, st.session_state.vehicles, weather)
        st.session_state.dispatch_result = result
        st.session_state.agent_log = [
            ("Weather Agent", weather["message"]),
            ("Inventory Agent", f"Checked regional stock for {item}."),
            ("Route Agent", f"Evaluated route options to {affected_area}."),
            ("Fleet Agent", "Checked available vehicle capacity."),
            ("Dispatch Agent", "Prepared dispatch recommendation." if result["ok"] else result["reason"]),
            ("Orchestrator", "Agent workflow completed.")
        ]

    result = st.session_state.dispatch_result
    if result:
        st.subheader("Response recommendation")
        if result["ok"]:
            st.success("A feasible dispatch recommendation has been generated.")
            a, b, c = st.columns(3)
            a.metric("Supply", f'{result["quantity"]} {result["item"]}')
            b.metric("Priority", result["priority"])
            c.metric("Vehicle", result["vehicle"]["Vehicle"])
            st.write(f'**Dispatch from:** {result["source"]["warehouse"]} ({result["source"]["location"]})')
            st.write(f'**Destination:** {result["area"]}')
            st.write("**Suggested route:** " + " → ".join(result["route"]))
            st.caption("Route is based on the prototype's sample graph, not live road conditions.")
            st.write("**Recommended action:** Human coordinator reviews and approves dispatch.")
        else:
            st.error("Dispatch could not be completed.")
            st.write(result["reason"])

        st.subheader("Agent activity log")
        for agent, message in st.session_state.agent_log:
            st.write(f"**{agent}:** {message}")

    st.subheader("Regional overview")
    map_df = pd.DataFrame([
        {"area": "North", "lat": 13.08, "lon": 77.58, "status": "Warehouse"},
        {"area": "Central", "lat": 12.98, "lon": 77.59, "status": "Warehouse"},
        {"area": "South", "lat": 12.88, "lon": 77.60, "status": "Warehouse"},
        {"area": "East", "lat": 12.99, "lon": 77.70, "status": "Response area"},
        {"area": "West", "lat": 12.98, "lon": 77.48, "status": "Response area"},
    ])
    st.map(map_df, latitude="lat", longitude="lon")
    st.caption("Illustrative Bengaluru-area coordinates for the demo only; they do not represent verified facilities.")

# -------------------- INVENTORY & FLEET --------------------
elif page == "Inventory & Fleet":
    st.title("📦 Inventory & Fleet Management")
    st.caption("Edit the simulated data to test different response conditions.")
    st.subheader("Warehouse inventory")
    edited_inventory = st.data_editor(st.session_state.inventory, use_container_width=True, num_rows="fixed")
    st.session_state.inventory = edited_inventory
    st.subheader("Vehicle fleet")
    edited_vehicles = st.data_editor(st.session_state.vehicles, use_container_width=True, num_rows="fixed")
    st.session_state.vehicles = edited_vehicles
    if st.button("Restore demo data"):
        st.session_state.inventory = pd.DataFrame(DEFAULT_INVENTORY)
        st.session_state.vehicles = pd.DataFrame(DEFAULT_VEHICLES)
        st.session_state.dispatch_result = None
        st.rerun()

# -------------------- EXPLANATION --------------------
else:
    st.title("🧠 How ReliefMesh AI works")
    st.write("A central orchestrator coordinates specialist agents. Each agent performs one task and shares its result with the next agent.")
    steps = [
        ("1. Weather Agent", "Reads the selected disaster scenario and flags the affected area."),
        ("2. Inventory Agent", "Checks which warehouse can fulfil the requested supply quantity."),
        ("3. Route Agent", "Finds a path through the sample road network while avoiding blocked intermediate areas."),
        ("4. Fleet Agent", "Finds an available vehicle and checks its carrying capacity."),
        ("5. Dispatch Agent", "Combines the results and produces a human-reviewable dispatch recommendation."),
        ("6. Orchestrator", "Coordinates the workflow and displays the combined result.")
    ]
    for title, detail in steps:
        with st.expander(title, expanded=True):
            st.write(detail)
    st.warning("Current limitations: simulated weather, sample inventory, sample road graph, no GPS tracking, no live supplier feeds and no automatic real-world dispatch. The prototype is a decision-support demonstration.")

st.sidebar.divider()
st.sidebar.caption("Built for hackathon demonstration · ReliefMesh AI")
