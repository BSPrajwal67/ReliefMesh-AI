"use client";

import { useState } from "react";
import Link from "next/link";
import { HeroHeader } from "@/components/HeroHeader";
import { submitEmergencyRequest, SubmitRequestResponse } from "@/lib/api";

export default function RequesterPortalPage() {
  const [name, setName] = useState("");
  const [org, setOrg] = useState("");
  const [disaster, setDisaster] = useState<"Flood" | "Cyclone" | "Supply disruption">("Flood");
  const [area, setArea] = useState<"North" | "Central" | "South" | "East" | "West">("Central");
  const [item, setItem] = useState<"Water" | "Food" | "Medicine">("Water");
  const [quantity, setQuantity] = useState(100);
  const [priority, setPriority] = useState<"Critical" | "High" | "Medium" | "Low">("High");
  const [description, setDescription] = useState("");
  const [idemKey, setIdemKey] = useState(() => crypto.randomUUID());
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [receipt, setReceipt] = useState<SubmitRequestResponse | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (!name.trim() || !org.trim()) {
      setError("Please enter both your name and organisation.");
      return;
    }
    if (quantity < 1 || quantity > 5000) {
      setError("Quantity must be between 1 and 5000 units.");
      return;
    }
    setLoading(true);
    try {
      const res = await submitEmergencyRequest({
        requester_name: name,
        organisation: org,
        disaster_type: disaster,
        area,
        supply_item: item,
        quantity,
        priority,
        description,
        idempotency_key: idemKey,
      });
      setReceipt(res);
      setIdemKey(crypto.randomUUID());
    } catch (err: any) {
      setError(err.message || "Failed to submit request.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="mx-auto max-w-5xl px-4 py-6 sm:px-6">
      <HeroHeader subtitle="Public Emergency Supply Request Portal" />

      <div className="mt-4 rounded-lg border-l-4 border-sky-600 bg-white px-4 py-3 text-sm text-slate-700 shadow-sm dark:bg-slate-900 dark:text-slate-300">
        <strong>Simulated Environment Notice:</strong> This is a disaster-response decision-support prototype.
        It is not connected to live GPS, weather, or real-world emergency dispatch services.
      </div>

      <section className="mt-6 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <h1 className="text-lg font-bold text-slate-900 dark:text-white">
          Submit Emergency Supply Request
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Requests are queued for coordinator review and multi-agent logistics planning.
        </p>

        {error && (
          <div className="mt-4 rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
            {error}
          </div>
        )}

        {receipt && (
          <div className="mt-4 rounded-xl border border-emerald-300 bg-emerald-50 p-4 text-sm text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200">
            <div className="font-bold">Request Submitted Successfully</div>
            <div className="mt-2 grid gap-1 font-mono text-xs sm:text-sm">
              <div>
                Request ID: <strong>{receipt.id}</strong>
              </div>
              <div>
                Tracking Token: <strong>{receipt.tracking_token}</strong>
              </div>
            </div>
            <p className="mt-2 text-xs">
              Save both values. Your Tracking Token is required to view live status updates.
            </p>
            <Link
              href={`/track?id=${encodeURIComponent(receipt.id)}&token=${encodeURIComponent(receipt.tracking_token)}`}
              className="mt-3 inline-block rounded-lg bg-emerald-700 px-4 py-2 text-xs font-bold text-white hover:bg-emerald-800"
            >
              Track Request Status →
            </Link>
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-5 grid gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-400">
              Your Name *
            </label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g., Dr. Ananya Rao"
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-400">
              Organisation / Relief Camp *
            </label>
            <input
              type="text"
              required
              value={org}
              onChange={(e) => setOrg(e.target.value)}
              placeholder="e.g., Community Relief Center"
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-400">
              Disaster Type
            </label>
            <select
              value={disaster}
              onChange={(e) => setDisaster(e.target.value as any)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="Flood">Flood</option>
              <option value="Cyclone">Cyclone</option>
              <option value="Supply disruption">Supply disruption</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-400">
              Affected Location
            </label>
            <select
              value={area}
              onChange={(e) => setArea(e.target.value as any)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="North">North</option>
              <option value="Central">Central</option>
              <option value="South">South</option>
              <option value="East">East</option>
              <option value="West">West</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-400">
              Required Supply
            </label>
            <select
              value={item}
              onChange={(e) => setItem(e.target.value as any)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="Water">Water</option>
              <option value="Food">Food</option>
              <option value="Medicine">Medicine</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-400">
              Quantity (units)
            </label>
            <input
              type="number"
              min={1}
              max={5000}
              required
              value={quantity}
              onChange={(e) => setQuantity(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
          </div>

          <div className="sm:col-span-2">
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-400">
              Emergency Priority
            </label>
            <div className="mt-1 grid grid-cols-4 gap-2">
              {(["Critical", "High", "Medium", "Low"] as const).map((p) => (
                <button
                  key={p}
                  type="button"
                  onClick={() => setPriority(p)}
                  className={`rounded-lg border px-3 py-2 text-xs font-bold uppercase transition ${
                    priority === p
                      ? "border-blue-600 bg-blue-600 text-white"
                      : "border-slate-300 bg-slate-50 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
                  }`}
                >
                  {p}
                </button>
              ))}
            </div>
          </div>

          <div className="sm:col-span-2">
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-400">
              Short Description
            </label>
            <textarea
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Briefly describe the situation and urgent needs..."
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
          </div>

          <div className="sm:col-span-2">
            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-xl bg-blue-600 px-5 py-3 text-sm font-bold text-white shadow hover:bg-blue-700 disabled:opacity-50"
            >
              {loading ? "Submitting Request..." : "Submit Emergency Supply Request"}
            </button>
          </div>
        </form>
      </section>
    </main>
  );
}

