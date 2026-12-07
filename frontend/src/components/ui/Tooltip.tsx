"use client";

import { HelpCircle } from "lucide-react";

interface TooltipProps {
  text: string;
  label?: string;
}

export function Tooltip({ text, label = "Penjelasan" }: TooltipProps) {
  return (
    <span className="group relative inline-flex items-center">
      <button
        type="button"
        aria-label={`${label}: ${text}`}
        className="inline-flex h-4 w-4 items-center justify-center rounded-full text-slate-400 transition-colors hover:text-slate-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
      >
        <HelpCircle className="h-3.5 w-3.5" aria-hidden="true" />
      </button>
      <span
        role="tooltip"
        className="pointer-events-none absolute bottom-full left-1/2 z-30 mb-2 hidden w-60 -translate-x-1/2 rounded-lg border border-borderSubtle bg-elevated px-2.5 py-2 text-xs font-normal leading-relaxed text-slate-200 shadow-lg group-hover:block group-focus-within:block"
      >
        {text}
      </span>
    </span>
  );
}
