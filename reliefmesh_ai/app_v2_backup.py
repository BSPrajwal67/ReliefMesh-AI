import streamlit as st
import pandas as pd
from datetime import datetime
from agents import (
    AREAS,
    DEFAULT_INVENTORY,
    DEFAULT_VEHICLES,
    PRIORITY_RANK,
    apply_approved_dispatch,
    orchestrator_run_queue,
)

st.set_page_config(
    page_title="RELIEFMESH AI · Emergency Operations Center",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# -------------------- ENTERPRISE DESIGN SYSTEM --------------------
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    }

    .block-container {
        padding-top: 1.25rem;
        padding-bottom: 2.5rem;
        max-width: 1320px;
    }

    /* Sidebar */
    section[data-testid="stSidebar"] {
        background-color: #0f172a;
        border-right: 1px solid #1e293b;
    }
    section[data-testid="stSidebar"] * {
        color: #e2e8f0;
    }
    section[data-testid="stSidebar"] .stRadio > label {
        color: #94a3b8 !important;
        font-size: 0.78rem;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        font-weight: 700;
    }

    /* Hero Header */
    .eoc-hero {
        background: linear-gradient(135deg, #0b1120 0%, #0f172a 55%, #162238 100%);
        border: 1px solid #1e293b;
        border-radius: 14px;
        padding: 1.25rem 1.6rem;
        margin-bottom: 1rem;
        box-shadow: 0 10px 25px -5px rgba(15, 23, 42, 0.25);
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 1rem;
    }
    .eoc-brand-row {
        display: flex;
        align-items: center;
        gap: 0.95rem;
    }
    .eoc-brand-name {
        font-size: 1.45rem;
        font-weight: 800;
        letter-spacing: 0.04em;
        color: #f8fafc;
        line-height: 1.1;
    }
    .eoc-brand-sub {
        font-size: 0.78rem;
        font-weight: 600;
        color: #2dd4bf;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        margin-top: 0.15rem;
    }
    .eoc-tagline {
        font-size: 0.88rem;
        color: #94a3b8;
        margin-top: 0.25rem;
    }
    .eoc-right {
        display: flex;
        flex-direction: column;
        align-items: flex-end;
        gap: 0.45rem;
    }
    .eoc-center-title {
        font-size: 0.92rem;
        font-weight: 700;
        color: #e2e8f0;
        letter-spacing: 0.02em;
    }
    .eoc-pills {
        display: flex;
        gap: 0.5rem;
        flex-wrap: wrap;
    }
    .pill {
        display: inline-flex;
        align-items: center;
        gap: 0.35rem;
        padding: 0.25rem 0.7rem;
        border-radius: 9999px;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.04em;
        text-transform: uppercase;
    }
    .pill-version {
        background-color: rgba(59, 130, 246, 0.18);
        color: #60a5fa;
        border: 1px solid rgba(96, 165, 250, 0.35);
    }
    .pill-sim {
        background-color: rgba(20, 184, 166, 0.16);
        color: #2dd4bf;
        border: 1px solid rgba(45, 212, 191, 0.35);
    }
    .pill-status {
        background-color: rgba(148, 163, 184, 0.15);
        color: #cbd5e1;
        border: 1px solid rgba(148, 163, 184, 0.3);
    }

    /* Simulation Notice */
    .sim-notice {
        background: var(--secondary-background-color);
        border: 1px solid rgba(148, 163, 184, 0.35);
        border-left: 4px solid #0284c7;
        border-radius: 8px;
        padding: 0.65rem 1rem;
        font-size: 0.84rem;
        color: var(--text-color);
        margin-bottom: 1.15rem;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    }

    /* KPI Cards */
    .kpi-card {
        background: var(--secondary-background-color);
        border: 1px solid rgba(148, 163, 184, 0.3);
        border-radius: 12px;
        padding: 1rem 1.1rem;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.06);
        height: 100%;
    }
    .kpi-top {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 0.55rem;
    }
    .kpi-label {
        font-size: 0.74rem;
        font-weight: 700;
        color: var(--text-color);
        opacity: 0.75;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    .kpi-icon {
        width: 32px;
        height: 32px;
        border-radius: 8px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 1rem;
    }
    .kpi-value {
        font-size: 1.75rem;
        font-weight: 800;
        color: var(--text-color);
        line-height: 1.15;
    }
    .kpi-desc {
        font-size: 0.76rem;
        color: var(--text-color);
        opacity: 0.7;
        margin-top: 0.3rem;
    }

    /* Section Headers */
    .sec-header {
        font-size: 1.08rem;
        font-weight: 700;
        color: var(--text-color);
        margin: 0.35rem 0 0.6rem 0;
        display: flex;
        align-items: center;
        gap: 0.5rem;
    }

    /* Priority & Status Badges */
    .badge {
        display: inline-block;
        padding: 0.2rem 0.65rem;
        border-radius: 9999px;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.04em;
        text-transform: uppercase;
    }
    .prio-Critical { background-color: #fef2f2; color: #dc2626; border: 1px solid #fecaca; }
    .prio-High     { background-color: #fff7ed; color: #ea580c; border: 1px solid #fed7aa; }
    .prio-Medium   { background-color: #fffbeb; color: #d97706; border: 1px solid #fde68a; }
    .prio-Low      { background-color: #f0fdf4; color: #16a34a; border: 1px solid #bbf7d0; }

    .status-APPROVED { background-color: #f0fdf4; color: #16a34a; border: 1px solid #bbf7d0; }
    .status-FAILED   { background-color: #fef2f2; color: #dc2626; border: 1px solid #fecaca; }
    .status-PENDING  { background-color: #eff6ff; color: #2563eb; border: 1px solid #bfdbfe; }
    .status-REJECTED { background-color: #f8fafc; color: #475569; border: 1px solid #cbd5e1; }
    </style>
    """,
    unsafe_allow_html=True,
)

LOGO_SVG = """
<svg width="42" height="42" viewBox="0 0 42 42" fill="none" xmlns="http://www.w3.org/2000/svg">
  <rect width="42" height="42" rx="10" fill="#0f172a" stroke="#2dd4bf" stroke-width="1.5"/>
  <path d="M21 8L32 14V24C32 29.5 27.2 33.8 21 35C14.8 33.8 10 29.5 10 24V14L21 8Z" fill="#1e293b" stroke="#38bdf8" stroke-width="1.5"/>
  <path d="M21 15V27M15 21H27" stroke="#2dd4bf" stroke-width="2.5" stroke-linecap="round"/>
</svg>
"""

# -------------------- SESSION STATE --------------------
if "inventory" not in st.session_state:
    st.session_state.inventory = pd.DataFrame(DEFAULT_INVENTORY)
if "vehicles" not in st.session_state:
    st.session_state.vehicles = pd.DataFrame(DEFAULT_VEHICLES)
if "request_queue" not in st.session_state:
    st.session_state.request_queue = []
if "next_req_seq" not in st.session_state:
    st.session_state.next_req_seq = 1
if "dispatch_results" not in st.session_state:
    st.session_state.dispatch_results = []
if "agent_log" not in st.session_state:
    st.session_state.agent_log = []
if "dispatch_history" not in st.session_state:
    st.session_state.dispatch_history = []


def add_request_to_queue(scenario: str, area: str, priority: str, item: str, quantity: int):
    seq = st.session_state.next_req_seq
    st.session_state.next_req_seq += 1
    st.session_state.request_queue.append(
        {
            "id": f"REQ-{seq:03d}",
            "created_seq": seq,
            "scenario": scenario,
            "area": area,
            "priority": priority,
            "item": item,
            "quantity": int(quantity),
            "created_at": datetime.now().strftime("%H:%M:%S"),
        }
    )


def load_sample_queue():
    st.session_state.request_queue = []
    st.session_state.dispatch_results = []
    add_request_to_queue("Flood", "Central", "Critical", "Water", 850)
    add_request_to_queue("Cyclone", "East", "High", "Food", 400)
    add_request_to_queue("Supply disruption", "West", "Low", "Medicine", 150)


# -------------------- SIDEBAR --------------------
sidebar_brand_html = (
    '<div style="display:flex;align-items:center;gap:0.65rem;padding:0.25rem 0 0.75rem 0;">'
    f"{LOGO_SVG.strip()}"
    '<div>'
    '<div style="font-weight:800;font-size:1.02rem;letter-spacing:0.04em;color:#f8fafc;">RELIEFMESH AI</div>'
    '<div style="font-size:0.72rem;color:#2dd4bf;font-weight:600;">AI Response Network</div>'
    '</div>'
    '</div>'
)
st.sidebar.markdown(sidebar_brand_html, unsafe_allow_html=True)
page = st.sidebar.radio("Navigation", ["Command Center", "Inventory & Fleet", "How it works"])
st.sidebar.divider()
st.sidebar.info("Simulation Mode: All weather, inventory, fleet, and road data is simulated.")
st.sidebar.warning(
    "Decision-support prototype only. Not connected to live GPS, weather, or emergency services. "
    "Human approval is required before any simulated stock deduction."
)

# -------------------- COMMAND CENTER --------------------
if page == "Command Center":
    header_html = (
        '<div class="eoc-hero">'
        '<div class="eoc-brand-row">'
        f"{LOGO_SVG.strip()}"
        '<div>'
        '<div class="eoc-brand-name">RELIEFMESH AI</div>'
        '<div class="eoc-brand-sub">AI Response Network</div>'
        '<div class="eoc-tagline">Intelligent Coordination. Faster Decisions.</div>'
        '</div>'
        '</div>'
        '<div class="eoc-right">'
        '<div class="eoc-center-title">Emergency Operations Center</div>'
        '<div class="eoc-pills">'
        '<span class="pill pill-version">Version 2.0</span>'
        '<span class="pill pill-sim">Simulation Mode</span>'
        '<span class="pill pill-status">Offline Prototype · No Live Feeds</span>'
        '</div>'
        '</div>'
        '</div>'
    )
    st.markdown(header_html, unsafe_allow_html=True)

    st.markdown(
        '<div class="sim-notice"><strong>Simulated Environment Notice:</strong> This dashboard operates on '
        "simulated warehouse inventory, sample fleet capacities, illustrative Bengaluru-area coordinates, and a "
        "sample road graph. No real-world emergency dispatch is performed.</div>",
        unsafe_allow_html=True,
    )

    # Dynamic KPI Calculations from Session State
    total_requests = len(st.session_state.request_queue)
    approved_count = len(st.session_state.dispatch_history)
    failed_count = sum(1 for r in st.session_state.dispatch_results if r.get("status") == "FAILED")
    avail_vehicles = int(st.session_state.vehicles["Available"].sum())
    total_vehicles = len(st.session_state.vehicles)
    remaining_inv = int(
        st.session_state.inventory[["Water (units)", "Food (units)", "Medicine (units)"]].sum().sum()
    )

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.markdown(
        '<div class="kpi-card">'
        '<div class="kpi-top"><span class="kpi-label">Emergency Requests</span>'
        '<span class="kpi-icon" style="background:#eff6ff;color:#2563eb;">📥</span></div>'
        f'<div class="kpi-value">{total_requests}</div>'
        '<div class="kpi-desc">Queued for coordination</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    k2.markdown(
        '<div class="kpi-card">'
        '<div class="kpi-top"><span class="kpi-label">Approved Dispatches</span>'
        '<span class="kpi-icon" style="background:#f0fdf4;color:#16a34a;">✅</span></div>'
        f'<div class="kpi-value" style="color:#16a34a;">{approved_count}</div>'
        '<div class="kpi-desc">Verified by coordinator</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    k3.markdown(
        '<div class="kpi-card">'
        '<div class="kpi-top"><span class="kpi-label">Failed Requests</span>'
        '<span class="kpi-icon" style="background:#fef2f2;color:#dc2626;">⚠️</span></div>'
        f'<div class="kpi-value" style="color:#dc2626;">{failed_count}</div>'
        '<div class="kpi-desc">Insufficient stock or fleet</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    k4.markdown(
        '<div class="kpi-card">'
        '<div class="kpi-top"><span class="kpi-label">Available Vehicles</span>'
        '<span class="kpi-icon" style="background:#f0fdfa;color:#0d9488;">🚚</span></div>'
        f'<div class="kpi-value">{avail_vehicles} <span style="font-size:1rem;color:#64748b;font-weight:600;">/ {total_vehicles}</span></div>'
        '<div class="kpi-desc">Ready in simulated fleet</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    k5.markdown(
        '<div class="kpi-card">'
        '<div class="kpi-top"><span class="kpi-label">Remaining Inventory</span>'
        '<span class="kpi-icon" style="background:#f8fafc;color:#334155;">📦</span></div>'
        f'<div class="kpi-value">{remaining_inv:,}</div>'
        '<div class="kpi-desc">Total units across all hubs</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    st.markdown("<div style='height:0.8rem;'></div>", unsafe_allow_html=True)

    # 1. Emergency Request Intake & Priority Queue
    st.markdown('<div class="sec-header">1. Emergency Request Intake & Priority Queue</div>', unsafe_allow_html=True)
    with st.container(border=True):
        left, right = st.columns(2)
        with left:
            scenario = st.selectbox("Disaster type", ["Flood", "Cyclone", "Supply disruption"])
            affected_area = st.selectbox("Affected area", AREAS, index=1)
            priority = st.select_slider(
                "Emergency priority (Critical > High > Medium > Low)",
                options=["Low", "Medium", "High", "Critical"],
                value="Critical",
            )
        with right:
            item = st.selectbox("Required supply", ["Water", "Food", "Medicine"])
            quantity = st.number_input("Required quantity (units)", min_value=1, max_value=5000, value=100, step=50)
            b_add, b_demo = st.columns(2)
            with b_add:
                if st.button("➕ Add to Queue", use_container_width=True):
                    add_request_to_queue(scenario, affected_area, priority, item, int(quantity))
                    st.toast(f"Queued {priority} request: {quantity} {item} -> {affected_area}")
                    st.rerun()
            with b_demo:
                if st.button("📋 Load Demo Queue (3)", use_container_width=True):
                    load_sample_queue()
                    st.toast("Loaded 3-request multi-priority demo queue.")
                    st.rerun()

    if st.session_state.request_queue:
        sorted_preview = sorted(
            st.session_state.request_queue,
            key=lambda r: (-PRIORITY_RANK.get(r["priority"], 0), r["created_seq"]),
        )
        q_rows = []
        for rank, r in enumerate(sorted_preview, start=1):
            q_rows.append(
                {
                    "Dispatch Rank": f"#{rank}",
                    "Request ID": r["id"],
                    "Priority": r["priority"],
                    "Scenario": r["scenario"],
                    "Area": r["area"],
                    "Supply": r["item"],
                    "Quantity": r["quantity"],
                    "Queued At": r["created_at"],
                }
            )
        st.dataframe(pd.DataFrame(q_rows), use_container_width=True, hide_index=True)

        act1, act2, _ = st.columns([2, 1, 2])
        with act1:
            run_clicked = st.button("⚡ Run Autonomous Response (Priority Order)", type="primary", use_container_width=True)
        with act2:
            if st.button("🗑️ Clear Queue", use_container_width=True):
                st.session_state.request_queue = []
                st.session_state.dispatch_results = []
                st.rerun()

        if run_clicked:
            results, logs = orchestrator_run_queue(
                st.session_state.request_queue,
                st.session_state.inventory,
                st.session_state.vehicles,
            )
            st.session_state.dispatch_results = results
            st.session_state.agent_log = logs
            st.rerun()
    else:
        st.info("Queue is empty. Add an emergency request above or click **Load Demo Queue (3)**.")

    # 2. Dispatch Recommendations (Human Approval Required)
    if st.session_state.dispatch_results:
        st.divider()
        st.markdown(
            '<div class="sec-header">2. Operational Dispatch Recommendations (Human Approval Required)</div>',
            unsafe_allow_html=True,
        )
        st.caption("Inventory and vehicle availability are NOT modified until a human coordinator clicks Approve.")

        for idx, res in enumerate(st.session_state.dispatch_results):
            req_id = res["request_id"]
            prio = res["priority"]
            status = res.get("status", "PENDING_APPROVAL")
            status_cls = "PENDING" if status == "PENDING_APPROVAL" else status
            status_label = "PENDING APPROVAL" if status == "PENDING_APPROVAL" else status

            with st.container(border=True):
                h_left, h_right = st.columns([4, 1])
                with h_left:
                    st.markdown(
                        f"**{req_id}** &nbsp; "
                        f"<span class='badge prio-{prio}'>{prio}</span> &nbsp; "
                        f"**{res['quantity']} {res['item']}** → **{res['area']}** ({res['scenario']})",
                        unsafe_allow_html=True,
                    )
                with h_right:
                    st.markdown(
                        f"<div style='text-align:right;'><span class='badge status-{status_cls}'>{status_label}</span></div>",
                        unsafe_allow_html=True,
                    )

                if res["ok"]:
                    c_alloc, c_fleet, c_route = st.columns(3)
                    with c_alloc:
                        st.markdown("**Multi-Warehouse Allocation**")
                        for a in res["allocations"]:
                            st.write(f"• {a['warehouse']}: **{a['allocated']} units**")
                    with c_fleet:
                        st.markdown("**Multi-Vehicle Assignment**")
                        for v in res["vehicles"]:
                            st.write(f"• {v['Vehicle']}: **{v['AssignedLoad']}/{v['Capacity']} units**")
                    with c_route:
                        st.markdown("**Sample Network Routes**")
                        for r in res["routes"]:
                            st.write(f"• {r['warehouse']}: `{' → '.join(r['path'])}`")

                    if status == "PENDING_APPROVAL":
                        b1, b2, _ = st.columns([1, 1, 4])
                        with b1:
                            if st.button("✅ Approve", key=f"approve_{req_id}_{idx}", type="primary", use_container_width=True):
                                ok, msg, new_inv, new_veh = apply_approved_dispatch(
                                    res, st.session_state.inventory, st.session_state.vehicles
                                )
                                if ok:
                                    st.session_state.inventory = new_inv
                                    st.session_state.vehicles = new_veh
                                    st.session_state.dispatch_results[idx]["status"] = "APPROVED"
                                    alloc_text = ", ".join(
                                        f"{a['warehouse']} ({a['allocated']}u)" for a in res["allocations"]
                                    )
                                    veh_text = ", ".join(
                                        f"{v['Vehicle']} ({v['AssignedLoad']}/{v['Capacity']}u)" for v in res["vehicles"]
                                    )
                                    st.session_state.dispatch_history.append(
                                        {
                                            "Request ID": req_id,
                                            "Priority": prio,
                                            "Area": res["area"],
                                            "Supply": f"{res['quantity']} {res['item']}",
                                            "Warehouses": alloc_text,
                                            "Vehicles": veh_text,
                                            "Approved At": datetime.now().strftime("%H:%M:%S"),
                                        }
                                    )
                                    st.toast(msg)
                                    st.rerun()
                                else:
                                    st.error(msg)
                        with b2:
                            if st.button("❌ Reject", key=f"reject_{req_id}_{idx}", use_container_width=True):
                                st.session_state.dispatch_results[idx]["status"] = "REJECTED"
                                st.rerun()
                else:
                    st.error(f"**Insufficient Resources:** {res['reason']}")

    # 3. Multi-Agent Activity Log
    if st.session_state.agent_log:
        st.divider()
        st.markdown('<div class="sec-header">3. Multi-Agent Activity Log</div>', unsafe_allow_html=True)
        log_df = pd.DataFrame(st.session_state.agent_log)
        log_df.columns = ["Time", "Agent", "Level", "Request", "Decision / Message"]
        agents_list = ["All"] + sorted(log_df["Agent"].unique().tolist())
        selected_agent = st.selectbox("Filter by Agent", agents_list, index=0)
        filtered_log = log_df if selected_agent == "All" else log_df[log_df["Agent"] == selected_agent]
        st.dataframe(filtered_log, use_container_width=True, hide_index=True)

    # 4. Approved Dispatch History
    if st.session_state.dispatch_history:
        st.divider()
        st.markdown('<div class="sec-header">4. Approved Dispatch History</div>', unsafe_allow_html=True)
        st.dataframe(pd.DataFrame(st.session_state.dispatch_history), use_container_width=True, hide_index=True)

    # 5. Regional Overview (Simulated Network)
    st.divider()
    st.markdown('<div class="sec-header">5. Regional Overview (Simulated Network)</div>', unsafe_allow_html=True)
    map_df = pd.DataFrame(
        [
            {"Area": "North", "lat": 13.08, "lon": 77.58, "Role": "Warehouse Hub (North Hub)"},
            {"Area": "Central", "lat": 12.98, "lon": 77.59, "Role": "Warehouse Hub (Central Hub)"},
            {"Area": "South", "lat": 12.88, "lon": 77.60, "Role": "Warehouse Hub (South Hub)"},
            {"Area": "East", "lat": 12.99, "lon": 77.70, "Role": "Response Area"},
            {"Area": "West", "lat": 12.98, "lon": 77.48, "Role": "Response Area"},
        ]
    )
    m_col, t_col = st.columns([2, 1])
    with m_col:
        st.map(map_df, latitude="lat", longitude="lon")
    with t_col:
        st.dataframe(map_df[["Area", "Role"]], use_container_width=True, hide_index=True)
        st.caption("Illustrative Bengaluru-area coordinates for simulation only; not verified facilities or live GPS.")

# -------------------- INVENTORY & FLEET --------------------
elif page == "Inventory & Fleet":
    st.title("📦 Inventory & Fleet Management")
    st.caption("Edit simulated warehouse stock and vehicle availability to test different response conditions.")

    st.subheader("Warehouse Inventory")
    edited_inventory = st.data_editor(st.session_state.inventory, use_container_width=True, num_rows="fixed")
    for col in ["Water (units)", "Food (units)", "Medicine (units)"]:
        edited_inventory[col] = pd.to_numeric(edited_inventory[col], errors="coerce").fillna(0).clip(lower=0).astype(int)
    st.session_state.inventory = edited_inventory

    st.subheader("Vehicle Fleet")
    edited_vehicles = st.data_editor(st.session_state.vehicles, use_container_width=True, num_rows="fixed")
    st.session_state.vehicles = edited_vehicles

    if st.button("🔄 Restore Demo Data"):
        st.session_state.inventory = pd.DataFrame(DEFAULT_INVENTORY)
        st.session_state.vehicles = pd.DataFrame(DEFAULT_VEHICLES)
        st.session_state.request_queue = []
        st.session_state.dispatch_results = []
        st.session_state.agent_log = []
        st.session_state.dispatch_history = []
        st.rerun()

# -------------------- HOW IT WORKS --------------------
else:
    st.title("🧠 How ReliefMesh AI v2.0 Works")
    st.write(
        "A central Orchestrator coordinates six specialist agents in priority order "
        "(Critical > High > Medium > Low). Inventory and fleet state only update after human approval."
    )
    steps = [
        ("1. Weather Agent", "Reads the simulated disaster scenario and flags the affected area as blocked for intermediate transit."),
        ("2. Inventory Agent", "Combines available stock across multiple warehouses to fulfil large emergency requests."),
        ("3. Route Agent", "Finds shortest paths through the sample road network while avoiding blocked intermediate areas."),
        ("4. Fleet Agent", "Coordinates multiple available vehicles based on carrying capacity when a single vehicle is insufficient."),
        ("5. Dispatch Agent", "Combines all agent outputs into a human-reviewable recommendation or reports exact resource shortfalls."),
        ("6. Orchestrator", "Processes the multi-emergency queue in priority order with tentative reservations until human approval."),
    ]
    for title, detail in steps:
        with st.expander(title, expanded=True):
            st.write(detail)
    st.warning(
        "Current limitations: simulated weather, sample inventory, sample road graph, no GPS tracking, "
        "no live supplier feeds, and no automatic real-world dispatch."
    )

st.sidebar.divider()
st.sidebar.caption("RELIEFMESH AI · Version 2.0")
