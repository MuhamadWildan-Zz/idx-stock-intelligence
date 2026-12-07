"use client";

import type { ReactNode } from "react";

export type PillTone = "bullish" | "bearish" | "warning" | "info" | "neutral";

interface StatusPillProps {
  tone?: PillTone;
  children: ReactNode;
  title?: string;
  showDot?: boolean;
}

const TONE_STYLES: Record<PillTone, { wrap: string; dot: string }> = {
  bullish: {
    wrap: "border-emerald-500/40 bg-emerald-500/10 text-emerald-300",
    dot: "bg-emerald-400",
  },
  bearish: {
    wrap: "border-rose-500/40 bg-rose-500/10 text-rose-300",
    dot: "bg-rose-400",
  },
  warning: {
    wrap: "border-amber-500/40 bg-amber-500/10 text-amber-300",
    dot: "bg-amber-400",
  },
  info: {
    wrap: "border-sky-500/40 bg-sky-500/10 text-sky-300",
    dot: "bg-sky-400",
  },
  neutral: {
    wrap: "border-slate-700 bg-elevated text-slate-300",
    dot: "bg-slate-400",
  },
};

export function StatusPill({
  tone = "neutral",
  children,
  title,
  showDot = true,
}: StatusPillProps) {
  const s = TONE_STYLES[tone];
  return (
    <span
      title={title}
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium ${s.wrap}`}
    >
      {showDot && <span className={`h-1.5 w-1.5 rounded-full ${s.dot}`} aria-hidden="true" />}
      {children}
    </span>
  );
}
