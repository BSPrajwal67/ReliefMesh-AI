"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { HeroHeader } from "@/components/HeroHeader";
import {
  ApiError,
  decideCoordinatorRequest,
  getCoordinatorMe,
  getCoordinatorOverview,
  logoutCoordinator,
  runCoordinatorPlan,
} from "@/lib/api";

const PRIO_COLOR: Record<string, string> = {
  Critical: "bg-red-50 text-red-700 border-red-200",
  High: "bg-orange-50 text-orange-700 border-orange-200",
  Medium: "bg-amber-50 text-amber-700 border-amber-200",
  Low: "bg-emerald-50 text-emerald-700 border-emerald-200",
};

const PRIO_RANK: Record<string, number> = { Critical: 4, High: 3, Medium: 2, Low: 1 };

export default function CoordinatorDashboardPage() {
  const router = useRouter();
  const [csrf, setCsrf] = useState<string>("");
  const [email, setEmail] = useState<string>("");
  const [overview, setOverview] = useState<{
    requests: any[];
    inventory: any[];
    vehicles: any[];
    dispatch_history: any[];
  } | null>(null);
  const [planResults, setPlanResults] = useState<any[]>([]);
  const [agentLogs, setAgentLogs] = useState<any[]>([]);
  const [agentFilter, setAgentFilter] = useState("All");
  const [bannerMsg, setBannerMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const loadData = useCallback(async () => {
    try {
      const me = await getCoordinatorMe();
      setCsrf(me.csrf_token);
      setEmail(me.email);
      const data = await getCoordinatorOverview();
      setOverview(data);
    } catch (err: any) {
      if (err instanceof ApiError && (err.status === 401 || err.status === 403)) {
        router.replace("/coordinator/login");
      } else {
        setErrorMsg(err.message || "Failed to load coordinator overview.");
      }
    }
  }, [router]);

  useEffect(() => {
    loadData();
    const timer = setInterval(loadData, 5000);
    return () => clearInterval(timer);
  }, [loadData]);

  async function handleRunPlan() {
    setBusy(true);
    setErrorMsg(null);
    setBannerMsg(null);
    try {
      const res = await runCoordinatorPlan(csrf);
      setPlanResults(res.results || []);
      setAgentLogs(res.logs || []);
      setBannerMsg("6-Agent priority planning completed. Review recommendations below.");
      await loadData();
    } catch (err: any) {
      setErrorMsg(err.message || "Planning failed.");
    } finally {
      setBusy(false);
    }
  }

  async function handleDecide(requestId: string, decision: "APPROVED" | "REJECTED", rec: any | null) {
    if (!window.confirm(`Confirm ${decision} for ${requestId}?`)) return;
    setBusy(true);
    setErrorMsg(null);
    setBannerMsg(null);
    try {
      const res = await decideCoordinatorRequest(csrf, requestId, decision, rec);
      setBannerMsg(res.message);
      setPlanResults((prev) =>
        prev.map((r) => (r.request_id === requestId ? { ...r, status: decision } : r))
      );
      await loadData();
    } catch (err: any) {
      setErrorMsg(err.message || `Failed to ${decision.toLowerCase()} request.`);
    } finally {
      setBusy(false);
    }
  }

  async function handleLogout() {
    await logoutCoordinator();
    router.replace("/coordinator/login");
  }

  if (!overview) {
    return (
      <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
        <HeroHeader subtitle="Emergency Operations Center" />
        <div className="mt-8 text-sm text-slate-500">Verifying coordinator session...</div>
      </main>
    );
  }

  const allReqs = overview.requests;
  const pendingReqs = allReqs
    .filter((r) => r.status === "PENDING" || r.status === "PLANNED")
    .sort((a, b) => (PRIO_RANK[b.priority] || 0) - (PRIO_RANK[a.priority] || 0));
  const approvedCount = overview.dispatch_history.length;
  const failedCount = allReqs.filter((r) => r.status === "FAILED").length;
  const availVehicles = overview.vehicles.filter((v) => v.Available).length;
  const remainingInv = overview.inventory.reduce(
    (acc, w) => acc + (w["Water (units)"] || 0) + (w["Food (units)"] || 0) + (w["Medicine (units)"] || 0),
    0
  );

  const uniqueAgents = ["All", ...Array.from(new Set(agentLogs.map((l) => l.agent)))];
  const filteredLogs = agentFilter === "All" ? agentLogs : agentLogs.filter((l) => l.agent === agentFilter);

  return (
    <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
      <HeroHeader
        subtitle={`Emergency Operations Center · ${email}`}
        rightActions={
          <button
            onClick={handleLogout}
            className="rounded-full border border-red-400/40 bg-red-500/20 px-3 py-0.5 text-xs font-bold text-red-200 hover:bg-red-500/30"
          >
            Sign Out
          </button>
        }
      />

      <div className="mt-4 rounded-lg border-l-4 border-sky-600 bg-white px-4 py-2.5 text-xs text-slate-700 shadow-sm dark:bg-slate-900 dark:text-slate-300">
        <strong>Simulated Environment:</strong> Live 5-second polling active. Warehouse stock, fleet, and regional
        coordinates are simulated.
      </div>

      {bannerMsg && (
        <div className="mt-4 rounded-lg border border-emerald-300 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-900">
          {bannerMsg}
        </div>
      )}
      {errorMsg && (
        <div className="mt-4 rounded-lg border border-red-300 bg-red-50 px-4 py-2.5 text-sm text-red-800">
          {errorMsg}
        </div>
      )}

      {/* 5 Dynamic KPI Cards */}
      <section className="mt-5 grid grid-cols-2 gap-4 lg:grid-cols-5">
        <KpiCard label="Emergency Requests" value={allReqs.length} desc={`${pendingReqs.length} awaiting action`} />
        <KpiCard label="Approved Dispatches" value={approvedCount} desc="Verified by coordinator" accent="text-emerald-600" />
        <KpiCard label="Failed Requests" value={failedCount} desc="Insufficient stock or fleet" accent="text-red-600" />
        <KpiCard label="Available Vehicles" value={`${availVehicles} / ${overview.vehicles.length}`} desc="Ready in simulated fleet" />
        <KpiCard label="Remaining Inventory" value={remainingInv.toLocaleString()} desc="Total units across hubs" />
      </section>

      {/* 1. Priority Queue */}
      <section className="mt-6 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-base font-bold">1. Live Incoming Priority Queue (5s Polling)</h2>
          <button
            onClick={handleRunPlan}
            disabled={busy || pendingReqs.length === 0}
            className="rounded-xl bg-blue-600 px-4 py-2 text-xs font-bold text-white hover:bg-blue-700 disabled:opacity-50"
          >
            ⚡ Run 6-Agent Autonomous Planning
          </button>
        </div>

        {pendingReqs.length === 0 ? (
          <p className="mt-3 text-sm text-slate-500">No pending requests in queue.</p>
        ) : (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-xs sm:text-sm">
              <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                <tr>
                  <th className="py-2 pr-3">ID</th>
                  <th className="py-2 pr-3">Priority</th>
                  <th className="py-2 pr-3">Requester / Org</th>
                  <th className="py-2 pr-3">Scenario</th>
                  <th className="py-2 pr-3">Area</th>
                  <th className="py-2 pr-3">Supply</th>
                  <th className="py-2 pr-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {pendingReqs.map((r) => (
                  <tr key={r.id}>
                    <td className="py-2.5 pr-3 font-mono font-semibold">{r.id}</td>
                    <td className="py-2.5 pr-3">
                      <span className={`rounded-full border px-2.5 py-0.5 text-xs font-bold ${PRIO_COLOR[r.priority] || ""}`}>
                        {r.priority}
                      </span>
                    </td>
                    <td className="py-2.5 pr-3">
                      {r.requester_name} <span className="text-slate-400">({r.organisation})</span>
                    </td>
                    <td className="py-2.5 pr-3">{r.disaster_type}</td>
                    <td className="py-2.5 pr-3">{r.area}</td>
                    <td className="py-2.5 pr-3 font-semibold">
                      {r.quantity} {r.supply_item}
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-xs">{r.status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* 2. Dispatch Recommendations */}
      {planResults.length > 0 && (
        <section className="mt-6 space-y-4">
          <h2 className="text-base font-bold">2. Operational Dispatch Recommendations (Atomic Approval)</h2>
          {planResults.map((res) => (
            <div
              key={res.request_id}
              className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="font-mono font-bold">{res.request_id}</span>
                  <span className={`rounded-full border px-2.5 py-0.5 text-xs font-bold ${PRIO_COLOR[res.priority] || ""}`}>
                    {res.priority}
                  </span>
                  <span className="text-sm font-semibold">
                    {res.quantity} {res.item} → {res.area}
                  </span>
                </div>
                <span className="rounded-full bg-slate-100 px-3 py-0.5 text-xs font-bold dark:bg-slate-800">
                  {res.status}
                </span>
              </div>

              {res.ok ? (
                <>
                  <div className="mt-4 grid gap-4 sm:grid-cols-3 text-xs sm:text-sm">
                    <div>
                      <div className="font-bold text-slate-600 dark:text-slate-400">Multi-Warehouse Allocation</div>
                      {res.allocations.map((a: any) => (
                        <div key={a.warehouse}>• {a.warehouse}: {a.allocated}u</div>
                      ))}
                    </div>
                    <div>
                      <div className="font-bold text-slate-600 dark:text-slate-400">Multi-Vehicle Assignment</div>
                      {res.vehicles.map((v: any) => (
                        <div key={v.Vehicle}>• {v.Vehicle}: {v.AssignedLoad}/{v.Capacity}u</div>
                      ))}
                    </div>
                    <div>
                      <div className="font-bold text-slate-600 dark:text-slate-400">Sample Network Routes</div>
                      {res.routes.map((rt: any) => (
                        <div key={rt.warehouse}>• {rt.warehouse}: {rt.path.join(" → ")}</div>
                      ))}
                    </div>
                  </div>
                  {res.status === "PENDING_APPROVAL" && (
                    <div className="mt-4 flex gap-3">
                      <button
                        onClick={() => handleDecide(res.request_id, "APPROVED", res)}
                        disabled={busy}
                        className="rounded-lg bg-emerald-600 px-4 py-2 text-xs font-bold text-white hover:bg-emerald-700"
                      >
                        ✅ Approve Dispatch
                      </button>
                      <button
                        onClick={() => handleDecide(res.request_id, "REJECTED", null)}
                        disabled={busy}
                        className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-bold hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                      >
                        ❌ Reject
                      </button>
                    </div>
                  )}
                </>
              ) : (
                <div className="mt-3 text-sm font-medium text-red-600">{res.reason}</div>
              )}
            </div>
          ))}
        </section>
      )}

      {/* 3. Multi-Agent Activity Log */}
      {agentLogs.length > 0 && (
        <section className="mt-6 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-bold">3. Multi-Agent Activity Log</h2>
            <select
              value={agentFilter}
              onChange={(e) => setAgentFilter(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
            >
              {uniqueAgents.map((a) => (
                <option key={a} value={a}>{a}</option>
              ))}
            </select>
          </div>
          <div className="mt-3 max-h-64 overflow-y-auto text-xs">
            {filteredLogs.map((l, i) => (
              <div key={i} className="border-b border-slate-100 py-1.5 dark:border-slate-800">
                <span className="font-mono text-slate-400">[{l.timestamp}]</span>{" "}
                <strong>{l.agent}</strong> ({l.request_id}): {l.message}
              </div>
            ))}
          </div>
        </section>
      )}

      {/* 4. Inventory, Fleet & Simulated Regional Overview */}
      <section className="mt-6 grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-base font-bold">4. Simulated Warehouse Inventory & Fleet</h2>
          <div className="mt-3 space-y-2 text-xs">
            {overview.inventory.map((w) => (
              <div key={w.Warehouse} className="flex justify-between rounded-lg bg-slate-50 px-3 py-2 dark:bg-slate-950">
                <strong>{w.Warehouse} ({w.Location})</strong>
                <span>Water: {w["Water (units)"]} · Food: {w["Food (units)"]} · Med: {w["Medicine (units)"]}</span>
              </div>
            ))}
            {overview.vehicles.map((v) => (
              <div key={v.Vehicle} className="flex justify-between rounded-lg bg-slate-50 px-3 py-2 dark:bg-slate-950">
                <strong>{v.Vehicle} ({v.Location})</strong>
                <span>Cap: {v.Capacity}u · {v.Available ? "Available" : "In Transit"}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-base font-bold">5. Regional Overview (SIMULATED)</h2>
          <p className="mt-1 text-xs text-slate-500">
            Illustrative Bengaluru-area coordinates for simulation only; not verified facilities or live GPS.
          </p>
          <div className="mt-3 space-y-2 text-xs">
            {[
              { area: "North", role: "Warehouse Hub (North Hub)", coords: "13.08, 77.58" },
              { area: "Central", role: "Warehouse Hub (Central Hub)", coords: "12.98, 77.59" },
              { area: "South", role: "Warehouse Hub (South Hub)", coords: "12.88, 77.60" },
              { area: "East", role: "Response Area", coords: "12.99, 77.70" },
              { area: "West", role: "Response Area", coords: "12.98, 77.48" },
            ].map((node) => (
              <div key={node.area} className="flex justify-between rounded-lg bg-slate-50 px-3 py-2 dark:bg-slate-950">
                <strong>{node.area}</strong>
                <span>{node.role} · ({node.coords})</span>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 6. Dispatch History */}
      {overview.dispatch_history.length > 0 && (
        <section className="mt-6 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-base font-bold">6. Approved Dispatch History</h2>
          <div className="mt-3 overflow-x-auto text-xs">
            <table className="w-full text-left">
              <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                <tr>
                  <th className="py-2 pr-3">Request ID</th>
                  <th className="py-2 pr-3">Warehouses</th>
                  <th className="py-2 pr-3">Vehicles</th>
                  <th className="py-2 pr-3">Approved At</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {overview.dispatch_history.map((d) => (
                  <tr key={d.id}>
                    <td className="py-2 pr-3 font-mono font-semibold">{d.request_id}</td>
                    <td className="py-2 pr-3">{d.warehouses_summary}</td>
                    <td className="py-2 pr-3">{d.vehicles_summary}</td>
                    <td className="py-2 pr-3">{d.approved_at}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </main>
  );
}

function KpiCard({
  label,
  value,
  desc,
  accent = "",
}: {
  label: string;
  value: string | number;
  desc: string;
  accent?: string;
}) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
      <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">{label}</div>
      <div className={`mt-1 text-2xl font-extrabold ${accent}`}>{value}</div>
      <div className="mt-1 text-xs text-slate-500">{desc}</div>
    </div>
  );
}

