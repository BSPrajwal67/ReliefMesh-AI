import Link from "next/link";

export function HeroHeader({
  subtitle,
  rightActions,
}: {
  subtitle: string;
  rightActions?: React.ReactNode;
}) {
  return (
    <header className="rounded-2xl border border-slate-800 bg-gradient-to-br from-slate-950 via-slate-900 to-slate-800 px-6 py-5 text-slate-100 shadow-lg">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <svg width="44" height="44" viewBox="0 0 42 42" fill="none" aria-hidden="true">
            <rect width="42" height="42" rx="10" fill="#0f172a" stroke="#2dd4bf" strokeWidth="1.5" />
            <path
              d="M21 8L32 14V24C32 29.5 27.2 33.8 21 35C14.8 33.8 10 29.5 10 24V14L21 8Z"
              fill="#1e293b"
              stroke="#38bdf8"
              strokeWidth="1.5"
            />
            <path d="M21 15V27M15 21H27" stroke="#2dd4bf" strokeWidth="2.5" strokeLinecap="round" />
          </svg>
          <div>
            <div className="text-xl font-extrabold tracking-wide text-white">RELIEFMESH AI</div>
            <div className="text-xs font-semibold uppercase tracking-widest text-teal-400">
              AI Response Network
            </div>
            <div className="mt-0.5 text-sm text-slate-400">
              Intelligent Coordination. Faster Decisions.
            </div>
          </div>
        </div>

        <div className="flex flex-col items-start gap-2 sm:items-end">
          <div className="text-sm font-semibold text-slate-200">{subtitle}</div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-full border border-blue-400/30 bg-blue-500/15 px-3 py-0.5 text-xs font-bold uppercase tracking-wider text-blue-300">
              Version 2.0
            </span>
            <span className="rounded-full border border-teal-400/30 bg-teal-500/15 px-3 py-0.5 text-xs font-bold uppercase tracking-wider text-teal-300">
              Simulation Mode
            </span>
            <Link
              href="/"
              className="rounded-full border border-slate-600 bg-slate-800/80 px-3 py-0.5 text-xs font-semibold text-slate-200 hover:bg-slate-700"
            >
              Requester Portal
            </Link>
            <Link
              href="/track"
              className="rounded-full border border-slate-600 bg-slate-800/80 px-3 py-0.5 text-xs font-semibold text-slate-200 hover:bg-slate-700"
            >
              Track Request
            </Link>
            <Link
              href="/coordinator"
              className="rounded-full border border-slate-600 bg-slate-800/80 px-3 py-0.5 text-xs font-semibold text-slate-200 hover:bg-slate-700"
            >
              Coordinator
            </Link>
            {rightActions}
          </div>
        </div>
      </div>
    </header>
  );
}

