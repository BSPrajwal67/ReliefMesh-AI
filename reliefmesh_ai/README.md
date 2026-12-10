# ReliefMesh AI v2.0 — Multi-User Emergency Response & Supply Chain Logistics

ReliefMesh AI is a hackathon decision-support prototype featuring a **Public Requester Portal** and a **Protected Coordinator Command Center** powered by six modular logical agents.

## Key Features
- **Public Requester Portal (`?portal=requester`)**: Submit emergency supply requests, receive a unique Request ID + unguessable Tracking Token, and track live status updates.
- **Protected Coordinator Command Center (`?portal=coordinator`)**: Server-side authenticated dashboard with 5-second auto-refreshing incoming requests, dynamic KPI cards, atomic Approve/Reject controls, activity logs, and dispatch history.
- **Six Logical Agents (`agents.py`)**:
  1. **Weather Agent**: Evaluates simulated disaster scenarios and flags blocked intermediate areas.
  2. **Inventory Agent**: Combines stock across multiple warehouses to fulfil large requests.
  3. **Route Agent**: Computes shortest paths on the sample road network while avoiding blocked intermediate areas.
  4. **Fleet Agent**: Coordinates multiple available vehicles based on carrying capacity.
  5. **Dispatch Agent**: Produces human-reviewable recommendations or exact shortfall messages.
  6. **Orchestrator**: Processes requests in priority order (`Critical > High > Medium > Low`) with tentative reservations.
- **Approval & Resource Safety**: Inventory and vehicle availability only update after atomic coordinator approval, preventing negative inventory and double-booking.

## Run Locally (Safe Demo Mode)
1. Install Python 3.10 or newer.
2. Create and activate a virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
3. Install dependencies:
   ```powershell
   pip install -r reliefmesh_ai\requirements.txt
   ```
4. Start the application:
   ```powershell
   streamlit run reliefmesh_ai\app.py
   ```
   - Requester Portal: `http://localhost:8501/?portal=requester`
   - Coordinator Portal: `http://localhost:8501/?portal=coordinator`
   - Demo Coordinator Login (when no env/secrets are set): `coordinator@reliefmesh.local` / `ReliefMeshDemo2026!`

## Deployment (Streamlit Community Cloud)
1. Push this repository to GitHub (`.gitignore` excludes `.venv/`, `.env`, `secrets.toml`, and `*.db`).
2. In Streamlit Community Cloud, set the **Main file path** to `reliefmesh_ai/app.py`.
3. Add `COORDINATOR_EMAIL` and `COORDINATOR_PASSWORD` in **App Settings → Secrets** (see `reliefmesh_ai/.streamlit/secrets.toml.example`).
4. Optional: Run `reliefmesh_ai/schema.sql` in Supabase and add `SUPABASE_URL` and `SUPABASE_KEY` to Secrets.

## Important Limitations
This is a hackathon decision-support prototype using simulated warehouse, vehicle, weather, and road network data. It is not connected to live GPS, weather, or real-world emergency services and must not be used for real emergency dispatch.
