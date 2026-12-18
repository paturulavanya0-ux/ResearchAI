import Link from "next/link";

export function Logo({ href = "/", compact = false }: { href?: string; compact?: boolean }) {
  return (
    <Link href={href} className="inline-flex items-center gap-2.5 group">
      <div className="relative flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-blue-600 via-cyan-500 to-teal-400 p-0.5 shadow-lg shadow-cyan-500/20">
        <div className="flex h-full w-full items-center justify-center rounded-[10px] bg-[#071124]">
          <svg
            viewBox="0 0 24 24"
            className="h-5 w-5 text-cyan-400 transition-transform duration-200 group-hover:scale-110"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M9 3h6" />
            <path d="M10 3v6l-4.5 7.5A2 2 0 0 0 7.2 19.5h9.6a2 2 0 0 0 1.7-3L14 9V3" />
            <circle cx="10.5" cy="14.5" r="1" fill="currentColor" />
            <circle cx="14" cy="16" r="1" fill="currentColor" />
          </svg>
        </div>
      </div>
      {!compact && (
        <div className="flex flex-col">
          <span className="text-base font-bold tracking-tight text-white">
            RESEARCHMATE <span className="text-cyan-400">AI</span>
          </span>
          <span className="text-[10px] font-medium tracking-wider text-slate-400 uppercase">
            Scientific Multi-Agent Lab
          </span>
        </div>
      )}
    </Link>
  );
}
