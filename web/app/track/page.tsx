"use client";

import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { HeroHeader } from "@/components/HeroHeader";
import { trackEmergencyRequest, TrackResponse } from "@/lib/api";

const TERMINAL_STATES = new Set(["APPROVED", "REJECTED", "FAILED"]);

const STATUS_BADGE: Record<string, string> = {
  PENDING: "bg-blue-50 text-blue-700 border-blue-200",
  PLANNED: "bg-blue-50 text-blue-700 border-blue-200",
  APPROVED: "bg-emerald-50 text-emerald-700 border-emerald-200",
  REJECTED: "bg-slate-100 text-slate-700 border-slate-300",
  FAILED: "bg-red-50 text-red-700 border-red-200",
};

function TrackerInner() {
  const params = useSearchParams();
  const [reqId, setReqId] = useState(params.get("id") || "");
  const [token, setToken] = useState(params.get("token") || "");
  const [activeQuery, setActiveQuery] = useState<{ id: string; token: string } | null>(
    params.get("id") && params.get("token")
      ? { id: params.get("id")!, token: params.get("token")! }
      : null
  );
  const [record, setRecord] = useState<TrackResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!activeQuery) return;
    let cancelled = false;
    let timer: ReturnType<typeof setInterval> | null = null;

    async function fetchStatus() {
      try {
        const data = await trackEmergencyRequest(activeQuery!.id, activeQuery!.token);
        if (!cancelled) {
          setRecord(data);
          setError(null);
          if (TERMINAL_STATES.has(data.status) && timer) {
            clearInterval(timer);
          }
        }
      } catch (err: any) {
        if (!cancelled) {
          setError(err.message || "Unable to fetch request status.");
          setRecord(null);
        }
      }
    }

    fetchStatus();
    timer = setInterval(fetchStatus, 5000);
    return () => {
      cancelled = true;
      if (timer) clearInterval(timer);
    };
  }, [activeQuery]);

  function handleLookup(e: React.FormEvent) {
    e.preventDefault();
    if (!reqId.trim() || !token.trim()) {
      setError("Both Request ID and Tracking Token are required.");
      return;
    }
    setActiveQuery({ id: reqId.trim(), token: token.trim() });
  }

  return (
    <section className="mt-6 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
      <h1 className="text-lg font-bold text-slate-900 dark:text-white">Track Emergency Request</h1>
      <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
        Polls every 5 seconds until a final decision (APPROVED, REJECTED, or FAILED) is reached.
      </p>

      <form onSubmit={handleLookup} className="mt-4 grid gap-3 sm:grid-cols-3">
        <input
          type="text"
          value={reqId}
          onChange={(e) => setReqId(e.target.value)}
          placeholder="Request ID (REQ-YYYYMMDD-XXXX)"
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
        />
        <input
          type="password"
          value={token}
          onChange={(e) => setToken(e.target.value)}
          placeholder="Private Tracking Token"
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
        />
        <button
          type="submit"
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-bold text-white hover:bg-blue-700"
        >
          Track Status
        </button>
      </form>

      {error && (
        <div className="mt-4 rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          {error}
        </div>
      )}

      {record && (
        <div className="mt-5 rounded-xl border border-slate-200 bg-slate-50 p-5 dark:border-slate-800 dark:bg-slate-950">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-mono text-sm font-bold">{record.id}</span>
            <span
              className={`rounded-full border px-3 py-0.5 text-xs font-bold uppercase ${
                STATUS_BADGE[record.status] || "bg-slate-100 text-slate-700"
              }`}
            >
              {record.status}
            </span>
          </div>
          <div className="mt-3 text-base font-bold">
            {record.quantity} {record.supply_item} → {record.area}
          </div>
          <div className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Priority: <strong>{record.priority}</strong> · Scenario: {record.disaster_type} · Submitted:{" "}
            {record.created_at}
          </div>
        </div>
      )}
    </section>
  );
}

export default function TrackPage() {
  return (
    <main className="mx-auto max-w-4xl px-4 py-6 sm:px-6">
      <HeroHeader subtitle="Request Status Tracker" />
      <Suspense fallback={<div className="mt-6 text-sm text-slate-500">Loading tracker...</div>}>
        <TrackerInner />
      </Suspense>
    </main>
  );
}

