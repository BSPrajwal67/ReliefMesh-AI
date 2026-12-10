import uuid
from datetime import datetime
import pandas as pd
import streamlit as st

from agents import (
    AREAS,
    DEFAULT_INVENTORY,
    DEFAULT_VEHICLES,
    PRIORITY_RANK,
    apply_approved_dispatch,
    orchestrator_run_queue,
)
from auth import (
    _get_coordinator_credentials,
    is_coordinator_authenticated,
    logout_coordinator,
    verify_coordinator_login,
)
import db

st.set_page_config(
    page_title="RELIEFMESH AI · Emergency Operations Center",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# -------------------- ENTERPRISE DESIGN SYSTEM (LIGHT & DARK SAFE) --------------------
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
    .eoc-brand-row { display: flex; align-items: center; gap: 0.95rem; }
    .eoc-brand-name { font-size: 1.45rem; font-weight: 800; letter-spacing: 0.04em; color: #f8fafc; line-height: 1.1; }
    .eoc-brand-sub { font-size: 0.78rem; font-weight: 600; color: #2dd4bf; text-transform: uppercase; letter-spacing: 0.08em; margin-top: 0.15rem; }
    .eoc-tagline { font-size: 0.88rem; color: #94a3b8; margin-top: 0.25rem; }
    .eoc-right { display: flex; flex-direction: column; align-items: flex-end; gap: 0.45rem; }
    .eoc-center-title { font-size: 0.92rem; font-weight: 700; color: #e2e8f0; letter-spacing: 0.02em; }
    .eoc-pills { display: flex; gap: 0.5rem; flex-wrap: wrap; }
    .pill { display: inline-flex; align-items: center; padding: 0.25rem 0.7rem; border-radius: 9999px; font-size: 0.72rem; font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase; }
    .pill-version { background-color: rgba(59, 130, 246, 0.18); color: #60a5fa; border: 1px solid rgba(96, 165, 250, 0.35); }
    .pill-sim { background-color: rgba(20, 184, 166, 0.16); color: #2dd4bf; border: 1px solid rgba(45, 212, 191, 0.35); }
    .pill-status { background-color: rgba(148, 163, 184, 0.15); color: #cbd5e1; border: 1px solid rgba(148, 163, 184, 0.3); }

    /* Theme-aware Simulation Notice & KPI Cards */
    .sim-notice {
        background: var(--secondary-background-color);
        border: 1px solid rgba(148, 163, 184, 0.35);
        border-left: 4px solid #0284c7;
        border-radius: 8px;
        padding: 0.65rem 1rem;
        font-size: 0.84rem;
        color: var(--text-color);
        margin-bottom: 1.15rem;
    }
    .kpi-card {
        background: var(--secondary-background-color);
        border: 1px solid rgba(148, 163, 184, 0.3);
        border-radius: 12px;
        padding: 1rem 1.1rem;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.06);
        height: 100%;
    }
    .kpi-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.55rem; }
    .kpi-label { font-size: 0.74rem; font-weight: 700; color: var(--text-color); opacity: 0.75; text-transform: uppercase; letter-spacing: 0.05em; }
    .kpi-icon { width: 32px; height: 32px; border-radius: 8px; display: flex; align-items: center; justify-content: center; font-size: 1rem; }
    .kpi-value { font-size: 1.75rem; font-weight: 800; color: var(--text-color); line-height: 1.15; }
    .kpi-desc { font-size: 0.76rem; color: var(--text-color); opacity: 0.7; margin-top: 0.3rem; }
    .sec-header { font-size: 1.08rem; font-weight: 700; color: var(--text-color); margin: 0.35rem 0 0.6rem 0; }

    /* Priority & Status Badges */
    .badge { display: inline-block; padding: 0.2rem 0.65rem; border-radius: 9999px; font-size: 0.72rem; font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase; }
    .prio-Critical { background-color: #fef2f2; color: #dc2626; border: 1px solid #fecaca; }
    .prio-High     { background-color: #fff7ed; color: #ea580c; border: 1px solid #fed7aa; }
    .prio-Medium   { background-color: #fffbeb; color: #d97706; border: 1px solid #fde68a; }
    .prio-Low      { background-color: #f0fdf4; color: #16a34a; border: 1px solid #bbf7d0; }
    .status-APPROVED { background-color: #f0fdf4; color: #16a34a; border: 1px solid #bbf7d0; }
    .status-FAILED   { background-color: #fef2f2; color: #dc2626; border: 1px solid #fecaca; }
    .status-PENDING  { background-color: #eff6ff; color: #2563eb; border: 1px solid #bfdbfe; }
    .status-PLANNED  { background-color: #eff6ff; color: #2563eb; border: 1px solid #bfdbfe; }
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
db.init_db()
if "inventory" not in st.session_state:
    st.session_state.inventory = pd.DataFrame(DEFAULT_INVENTORY)
if "vehicles" not in st.session_state:
    st.session_state.vehicles = pd.DataFrame(DEFAULT_VEHICLES)
if "dispatch_results" not in st.session_state:
    st.session_state.dispatch_results = []
if "agent_log" not in st.session_state:
    st.session_state.agent_log = []
if "my_submitted_requests" not in st.session_state:
    st.session_state.my_submitted_requests = []
if "form_idem_key" not in st.session_state:
    st.session_state.form_idem_key = str(uuid.uuid4())


def render_hero(center_title: str):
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
        f'<div class="eoc-center-title">{center_title}</div>'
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
        '<div class="sim-notice"><strong>Simulated Environment Notice:</strong> Uses simulated warehouse stock, '
        "illustrative Bengaluru-area coordinates, and a sample road graph. Not connected to live GPS, weather, or real-world emergency services.</div>",
        unsafe_allow_html=True,
    )


# -------------------- SIDEBAR & PORTAL ROUTING --------------------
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

query_portal = st.query_params.get("portal", "requester").lower()
default_portal_idx = 1 if query_portal == "coordinator" else 0
portal = st.sidebar.radio(
    "Select Portal",
    ["Requester Portal (Public)", "Coordinator Command Center"],
    index=default_portal_idx,
)

st.sidebar.divider()
st.sidebar.info("Simulation Mode: All weather, inventory, fleet, and road data is simulated.")
st.sidebar.warning("Prototype only. Never used for real-world emergency dispatch.")


# ==============================================================================
# PORTAL 1: PUBLIC REQUESTER PORTAL
# ==============================================================================
if portal == "Requester Portal (Public)":
    render_hero("Public Emergency Supply Request Portal")

    col_form, col_track = st.columns([1.2, 1])

    with col_form:
        st.markdown('<div class="sec-header">1. Submit Emergency Supply Request</div>', unsafe_allow_html=True)
        with st.form("requester_submit_form", clear_on_submit=False):
            r_name = st.text_input("Your Name *", placeholder="e.g., Dr. Ananya Rao")
            r_org = st.text_input("Organisation / Relief Camp *", placeholder="e.g., Community Relief Center")
            c1, c2 = st.columns(2)
            with c1:
                r_disaster = st.selectbox("Disaster Type", ["Flood", "Cyclone", "Supply disruption"])
                r_area = st.selectbox("Affected Location", AREAS)
                r_item = st.selectbox("Required Supply", ["Water", "Food", "Medicine"])
            with c2:
                r_qty = st.number_input("Required Quantity (units)", min_value=1, max_value=5000, value=100, step=25)
                r_prio = st.select_slider(
                    "Emergency Priority",
                    options=["Low", "Medium", "High", "Critical"],
                    value="High",
                )
            r_desc = st.text_area("Short Description", placeholder="Briefly describe the situation and urgent needs...")
            submitted = st.form_submit_button("📨 Submit Emergency Request", type="primary", use_container_width=True)

        if submitted:
            ok, res = db.submit_request(
                requester_name=r_name,
                organisation=r_org,
                disaster_type=r_disaster,
                area=r_area,
                supply_item=r_item,
                quantity=int(r_qty),
                priority=r_prio,
                description=r_desc,
                idempotency_key=st.session_state.form_idem_key,
            )
            if ok:
                st.session_state.form_idem_key = str(uuid.uuid4())
                if not any(x["id"] == res["id"] for x in st.session_state.my_submitted_requests):
                    st.session_state.my_submitted_requests.insert(0, res)
                st.success(f"Request submitted! Save your **Request ID** and **Tracking Token**:")
                st.code(f"Request ID:     {res['id']}\nTracking Token: {res['tracking_token']}", language="text")
            else:
                st.error(res)

    with col_track:
        st.markdown('<div class="sec-header">2. Track Your Request Status</div>', unsafe_allow_html=True)
        st.caption("Both Request ID and Tracking Token are required to protect requester privacy.")

        default_id = st.session_state.my_submitted_requests[0]["id"] if st.session_state.my_submitted_requests else ""
        default_tok = st.session_state.my_submitted_requests[0]["tracking_token"] if st.session_state.my_submitted_requests else ""

        t_id = st.text_input("Request ID", value=default_id, placeholder="REQ-YYYYMMDD-XXXX")
        t_tok = st.text_input("Tracking Token", value=default_tok, type="password", placeholder="Unguessable token")

        @st.fragment(run_every="5s")
        def live_status_tracker(req_id: str, token: str):
            if not req_id.strip() or not token.strip():
                st.info("Enter your Request ID and Tracking Token above to view live status updates.")
                return
            record = db.get_request_by_token(req_id, token)
            if not record:
                st.warning("No matching request found. Check your Request ID and Tracking Token.")
                return
            st.markdown(
                f"""
                <div class="kpi-card">
                    <div class="kpi-top">
                        <span class="kpi-label">{record['id']}</span>
                        <span class="badge status-{record['status']}">{record['status']}</span>
                    </div>
                    <div style="font-size:1.05rem;font-weight:700;color:var(--text-color);">
                        {record['quantity']} {record['supply_item']} → {record['area']}
                    </div>
                    <div class="kpi-desc">
                        Priority: <strong>{record['priority']}</strong> · Scenario: {record['disaster_type']}<br>
                        Submitted: {record['created_at']}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        live_status_tracker(t_id, t_tok)


# ==============================================================================
# PORTAL 2: PROTECTED COORDINATOR COMMAND CENTER
# ==============================================================================
else:
    # Server-side authentication gate
    if not is_coordinator_authenticated():
        render_hero("Coordinator Authentication Required")
        _, login_col, _ = st.columns([1, 1.4, 1])
        with login_col:
            with st.container(border=True):
                st.subheader("🔐 Coordinator Sign In")
                demo_email, demo_pass, is_demo = _get_coordinator_credentials()
                if is_demo:
                    st.info(f"Demo credentials: `{demo_email}` / `{demo_pass}`")
                with st.form("coord_login_form"):
                    email_in = st.text_input("Coordinator Email", placeholder=demo_email)
                    pass_in = st.text_input("Password", type="password")
                    login_btn = st.form_submit_button("Sign In to Command Center", type="primary", use_container_width=True)
                if login_btn:
                    ok, msg = verify_coordinator_login(email_in, pass_in)
                    if ok:
                        st.rerun()
                    else:
                        st.error(msg)
        st.stop()

    # Authenticated Coordinator Sidebar Controls
    st.sidebar.divider()
    st.sidebar.success(f"Signed in: {st.session_state.get('auth_email')}")
    if st.sidebar.button("🚪 Sign Out", use_container_width=True):
        logout_coordinator()
        st.rerun()

    coord_page = st.sidebar.radio("Coordinator Views", ["Command Center", "Inventory & Fleet", "How it works"])

    if coord_page == "Command Center":
        render_hero("Emergency Operations Center")

        @st.fragment(run_every="5s")
        def coordinator_live_dashboard():
            all_reqs = db.list_all_requests()
            pending_reqs = [r for r in all_reqs if r["status"] in ("PENDING", "PLANNED")]
            approved_records = db.list_dispatch_records()
            failed_count = sum(1 for r in all_reqs if r["status"] == "FAILED")
            avail_vehicles = int(st.session_state.vehicles["Available"].sum())
            total_vehicles = len(st.session_state.vehicles)
            remaining_inv = int(
                st.session_state.inventory[["Water (units)", "Food (units)", "Medicine (units)"]].sum().sum()
            )

            # 5 Dynamic KPI Cards
            k1, k2, k3, k4, k5 = st.columns(5)
            k1.markdown(
                '<div class="kpi-card">'
                '<div class="kpi-top"><span class="kpi-label">Emergency Requests</span>'
                '<span class="kpi-icon" style="background:#eff6ff;color:#2563eb;">📥</span></div>'
                f'<div class="kpi-value">{len(all_reqs)}</div>'
                f'<div class="kpi-desc">{len(pending_reqs)} awaiting action</div>'
                '</div>',
                unsafe_allow_html=True,
            )
            k2.markdown(
                '<div class="kpi-card">'
                '<div class="kpi-top"><span class="kpi-label">Approved Dispatches</span>'
                '<span class="kpi-icon" style="background:#f0fdf4;color:#16a34a;">✅</span></div>'
                f'<div class="kpi-value" style="color:#16a34a;">{len(approved_records)}</div>'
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
                f'<div class="kpi-value">{avail_vehicles} <span style="font-size:1rem;opacity:0.65;">/ {total_vehicles}</span></div>'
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
            st.markdown('<div class="sec-header">1. Live Incoming Emergency Queue (Auto-Refreshing Every 5s)</div>', unsafe_allow_html=True)

            if pending_reqs:
                sorted_pending = sorted(
                    pending_reqs,
                    key=lambda r: (-PRIORITY_RANK.get(r["priority"], 0), r["created_at"]),
                )
                q_df = pd.DataFrame(sorted_pending)[
                    ["id", "priority", "requester_name", "organisation", "disaster_type", "area", "supply_item", "quantity", "status", "created_at"]
                ]
                q_df.columns = ["Request ID", "Priority", "Requester", "Organisation", "Scenario", "Area", "Supply", "Qty", "Status", "Submitted"]
                st.dataframe(q_df, use_container_width=True, hide_index=True)

                if st.button("⚡ Run 6-Agent Autonomous Planning (Priority Order)", type="primary", use_container_width=True):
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
                    results, logs = orchestrator_run_queue(
                        agent_reqs,
                        st.session_state.inventory,
                        st.session_state.vehicles,
                    )
                    st.session_state.dispatch_results = results
                    st.session_state.agent_log = logs
                    for res in results:
                        db.save_recommendation(res, logs)
                        db.update_request_status(res["request_id"], "PLANNED" if res["ok"] else "FAILED")
                    st.rerun()
            else:
                st.info("No pending emergency requests in the database. New submissions from the Requester Portal appear here automatically.")

        coordinator_live_dashboard()

        # 2. Operational Dispatch Recommendations (Atomic Approval)
        if st.session_state.dispatch_results:
            st.divider()
            st.markdown('<div class="sec-header">2. Operational Dispatch Recommendations (Atomic Approval)</div>', unsafe_allow_html=True)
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
                            f"**{req_id}** &nbsp; <span class='badge prio-{prio}'>{prio}</span> &nbsp; "
                            f"**{res['quantity']} {res['item']}** → **{res['area']}** ({res['scenario']})",
                            unsafe_allow_html=True,
                        )
                    with h_right:
                        st.markdown(
                            f"<div style='text-align:right;'><span class='badge status-{status_cls}'>{status_label}</span></div>",
                            unsafe_allow_html=True,
                        )

                    if res["ok"]:
                        c1, c2, c3 = st.columns(3)
                        with c1:
                            st.markdown("**Multi-Warehouse Allocation**")
                            for a in res["allocations"]:
                                st.write(f"• {a['warehouse']}: **{a['allocated']} units**")
                        with c2:
                            st.markdown("**Multi-Vehicle Assignment**")
                            for v in res["vehicles"]:
                                st.write(f"• {v['Vehicle']}: **{v['AssignedLoad']}/{v['Capacity']} units**")
                        with c3:
                            st.markdown("**Sample Network Routes**")
                            for r in res["routes"]:
                                st.write(f"• {r['warehouse']}: `{' → '.join(r['path'])}`")

                        if status == "PENDING_APPROVAL":
                            b1, b2, _ = st.columns([1, 1, 4])
                            with b1:
                                if st.button("✅ Approve", key=f"app_{req_id}_{idx}", type="primary", use_container_width=True):
                                    ok, msg, new_inv, new_veh = db.atomic_approve_or_reject(
                                        req_id,
                                        "APPROVED",
                                        st.session_state.get("auth_email", "coordinator"),
                                        res,
                                        st.session_state.inventory,
                                        st.session_state.vehicles,
                                        apply_approved_dispatch,
                                    )
                                    if ok:
                                        st.session_state.inventory = new_inv
                                        st.session_state.vehicles = new_veh
                                        st.session_state.dispatch_results[idx]["status"] = "APPROVED"
                                        st.toast(msg)
                                        st.rerun()
                                    else:
                                        st.error(msg)
                            with b2:
                                if st.button("❌ Reject", key=f"rej_{req_id}_{idx}", use_container_width=True):
                                    ok, msg, _, _ = db.atomic_approve_or_reject(
                                        req_id,
                                        "REJECTED",
                                        st.session_state.get("auth_email", "coordinator"),
                                        None,
                                        st.session_state.inventory,
                                        st.session_state.vehicles,
                                        apply_approved_dispatch,
                                    )
                                    if ok:
                                        st.session_state.dispatch_results[idx]["status"] = "REJECTED"
                                        st.toast(msg)
                                        st.rerun()
                                    else:
                                        st.error(msg)
                    else:
                        st.error(f"**Insufficient Resources:** {res['reason']}")

        # 3. Multi-Agent Activity Log
        if st.session_state.agent_log:
            st.divider()
            st.markdown('<div class="sec-header">3. Multi-Agent Activity Log</div>', unsafe_allow_html=True)
            log_df = pd.DataFrame(st.session_state.agent_log)
            log_df.columns = ["Time", "Agent", "Level", "Request", "Decision / Message"]
            selected_agent = st.selectbox("Filter by Agent", ["All"] + sorted(log_df["Agent"].unique().tolist()))
            filtered = log_df if selected_agent == "All" else log_df[log_df["Agent"] == selected_agent]
            st.dataframe(filtered, use_container_width=True, hide_index=True)

        # 4. Approved Dispatch History
        records = db.list_dispatch_records()
        if records:
            st.divider()
            st.markdown('<div class="sec-header">4. Approved Dispatch History</div>', unsafe_allow_html=True)
            st.dataframe(pd.DataFrame(records), use_container_width=True, hide_index=True)

        # 5. Regional Overview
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

    elif coord_page == "Inventory & Fleet":
        st.title("📦 Inventory & Fleet Management")
        st.subheader("Warehouse Inventory")
        edited_inv = st.data_editor(st.session_state.inventory, use_container_width=True, num_rows="fixed")
        for col in ["Water (units)", "Food (units)", "Medicine (units)"]:
            edited_inv[col] = pd.to_numeric(edited_inv[col], errors="coerce").fillna(0).clip(lower=0).astype(int)
        st.session_state.inventory = edited_inv

        st.subheader("Vehicle Fleet")
        st.session_state.vehicles = st.data_editor(st.session_state.vehicles, use_container_width=True, num_rows="fixed")

        if st.button("🔄 Restore Demo Data"):
            st.session_state.inventory = pd.DataFrame(DEFAULT_INVENTORY)
            st.session_state.vehicles = pd.DataFrame(DEFAULT_VEHICLES)
            st.session_state.dispatch_results = []
            st.session_state.agent_log = []
            st.rerun()

    else:
        st.title("🧠 How ReliefMesh AI v2.0 Works")
        st.write("A central Orchestrator coordinates six specialist agents in priority order (Critical > High > Medium > Low).")
        for title, detail in [
            ("1. Weather Agent", "Assesses simulated disaster scenario and flags blocked intermediate areas."),
            ("2. Inventory Agent", "Combines available stock across multiple warehouses."),
            ("3. Route Agent", "Finds shortest paths through the sample road network."),
            ("4. Fleet Agent", "Coordinates multiple available vehicles based on carrying capacity."),
            ("5. Dispatch Agent", "Combines agent outputs into a human-reviewable recommendation."),
            ("6. Orchestrator", "Processes the priority queue with tentative reservations until atomic human approval."),
        ]:
            with st.expander(title, expanded=True):
                st.write(detail)
