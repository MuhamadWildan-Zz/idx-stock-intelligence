"use client";

import { useEffect, useRef, useState } from "react";

export interface EquityPoint {
  date: string;
  equity: number;
  drawdown_pct: number;
  close?: number;
}

export default function EquityCurveChart({ data }: { data: EquityPoint[] }) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [containerWidth, setContainerWidth] = useState<number>(840);
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const update = () => {
      if (el.clientWidth > 0) setContainerWidth(el.clientWidth);
    };
    update();
    const ro = new ResizeObserver(update);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  if (!data || data.length === 0) {
    return (
      <div className="flex h-44 items-center justify-center rounded-lg border border-borderSubtle bg-canvas/70 text-xs text-slate-400">
        Jalankan Simulasi Strategi untuk melihat kurva ekuitas, pembanding Buy &amp; Hold, dan drawdown.
      </div>
    );
  }

  const width = Math.max(320, Math.floor(containerWidth));
  const isCompact = width < 520;
  const padX = isCompact ? 62 : 76;
  const padRight = 14;
  const plotW = Math.max(width - padX - padRight, 120);

  const eqH = 165;
  const ddH = 65;
  const xAxisH = 24;
  const totalH = eqH + ddH + xAxisH;

  // Derive Buy & Hold baseline from bar close prices when available
  const firstClose = data[0]?.close;
  const firstEq = data[0]?.equity || 100_000_000;
  const buyHoldSeries = data.map((d) =>
    firstClose && d.close ? (d.close / firstClose) * firstEq : null
  );

  const allValues = [
    ...data.map((d) => d.equity),
    ...buyHoldSeries.filter((v): v is number => v !== null),
  ];
  const minEq = Math.min(...allValues) * 0.99;
  const maxEq = Math.max(...allValues) * 1.01;
  const spanEq = Math.max(maxEq - minEq, 1);
  const minDd = Math.min(...data.map((d) => d.drawdown_pct), -1);

  const toX = (i: number) => padX + (i / Math.max(data.length - 1, 1)) * plotW;
  const toYEq = (v: number) => 12 + ((maxEq - v) / spanEq) * (eqH - 22);
  const toYDd = (dd: number) => eqH + 8 + (dd / Math.min(minDd, -0.5)) * (ddH - 14);

  const eqPath = data
    .map((d, i) => `${i === 0 ? "M" : "L"}${toX(i).toFixed(1)},${toYEq(d.equity).toFixed(1)}`)
    .join(" ");

  const bhPath = buyHoldSeries
    .map((v, i) =>
      v === null ? "" : `${i === 0 ? "M" : "L"}${toX(i).toFixed(1)},${toYEq(v).toFixed(1)}`
    )
    .filter(Boolean)
    .join(" ");

  const ddPath = data
    .map((d, i) => `${i === 0 ? "M" : "L"}${toX(i).toFixed(1)},${toYDd(d.drawdown_pct).toFixed(1)}`)
    .join(" ");

  const active = hoverIdx !== null ? data[hoverIdx] : data[data.length - 1];
  const activeBh = hoverIdx !== null ? buyHoldSeries[hoverIdx] : buyHoldSeries[buyHoldSeries.length - 1];
  const tickStep = Math.max(1, Math.floor(data.length / (isCompact ? 3 : 6)));

  return (
    <div ref={containerRef} className="space-y-2.5">
      {/* Hover Summary & Legend */}
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-300">
        <div className="flex flex-wrap items-center gap-3 num-tabular">
          <span className="font-semibold text-slate-50">{active.date}</span>
          <span className="text-bullish">
            Ekuitas: Rp {Math.round(active.equity).toLocaleString("id-ID")}
          </span>
          {activeBh !== null && (
            <span className="text-sky-300">
              Buy &amp; Hold: Rp {Math.round(activeBh).toLocaleString("id-ID")}
            </span>
          )}
          <span className="text-bearish">Drawdown: {active.drawdown_pct.toFixed(2)}%</span>
        </div>
        <div className="flex items-center gap-3 text-xs">
          <span className="text-bullish">— Strategi</span>
          {bhPath && <span className="text-sky-300">- - Buy &amp; Hold</span>}
          <span className="text-bearish">— Drawdown</span>
        </div>
      </div>

      <svg
        width={width}
        height={totalH}
        viewBox={`0 0 ${width} ${totalH}`}
        aria-label="Grafik kurva ekuitas strategi, pembanding Buy and Hold, dan drawdown"
        className="block min-h-[240px] w-full rounded-lg border border-borderSubtle bg-[#070b12]"
        onMouseLeave={() => setHoverIdx(null)}
      >
        <text x={6} y={18} fill="#94a3b8" fontSize="11">
          Rp {(maxEq / 1e6).toFixed(1)}Jt
        </text>
        <text x={6} y={eqH - 6} fill="#94a3b8" fontSize="11">
          Rp {(minEq / 1e6).toFixed(1)}Jt
        </text>
        <line x1={padX} y1={eqH + 8} x2={width - padRight} y2={eqH + 8} stroke="#1e293b" strokeDasharray="3,3" />
        <text x={6} y={eqH + 18} fill="#fb7185" fontSize="11">
          DD 0%
        </text>
        <text x={6} y={eqH + ddH - 2} fill="#fb7185" fontSize="11">
          {minDd.toFixed(1)}%
        </text>

        {bhPath && (
          <path d={bhPath} fill="none" stroke="#38bdf8" strokeWidth={1.5} strokeDasharray="4,4" />
        )}
        <path d={eqPath} fill="none" stroke="#10b981" strokeWidth={2} />
        <path d={ddPath} fill="none" stroke="#ef4444" strokeWidth={1.5} />

        {/* Hover Interaction Slices */}
        {data.map((d, i) => (
          <rect
            key={`${d.date}-${i}`}
            x={toX(i) - plotW / Math.max(data.length, 1) / 2}
            y={0}
            width={plotW / Math.max(data.length, 1)}
            height={totalH - xAxisH}
            fill="transparent"
            className="cursor-crosshair"
            onMouseEnter={() => setHoverIdx(i)}
          />
        ))}

        {hoverIdx !== null && (
          <line
            x1={toX(hoverIdx)}
            y1={0}
            x2={toX(hoverIdx)}
            y2={totalH - xAxisH}
            stroke="#64748b"
            strokeDasharray="3,3"
          />
        )}

        {/* X-Axis Dates */}
        {data.map((d, i) => {
          if (i % tickStep !== 0 && i !== data.length - 1) return null;
          return (
            <text
              key={`xd-${i}`}
              x={toX(i)}
              y={totalH - 6}
              textAnchor="middle"
              fill="#94a3b8"
              fontSize="11"
            >
              {d.date.slice(2, 10)}
            </text>
          );
        })}
      </svg>
    </div>
  );
}
