"use client";

import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/Button";

export interface ChartPoint {
  time: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  sma_short?: number | null;
  sma_mid?: number | null;
  bb_upper?: number | null;
  bb_lower?: number | null;
  rsi?: number | null;
  macd?: number | null;
  macd_signal?: number | null;
}

interface CandlestickChartProps {
  data: ChartPoint[];
  support?: number | null;
  resistance?: number | null;
}

export default function CandlestickChart({ data, support, resistance }: CandlestickChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [containerWidth, setContainerWidth] = useState<number>(840);
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);

  const [showSma, setShowSma] = useState<boolean>(true);
  const [showBb, setShowBb] = useState<boolean>(true);
  const [showSr, setShowSr] = useState<boolean>(true);
  const [showSubPane, setShowSubPane] = useState<boolean>(true);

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
      <div className="flex h-64 items-center justify-center rounded-lg border border-borderSubtle bg-canvas/70 text-xs text-slate-400">
        Belum ada data grafik. Klik tombol Perbarui Data Harga untuk memuat grafik candlestick.
      </div>
    );
  }

  const width = Math.max(320, Math.floor(containerWidth));
  const isCompact = width < 520;
  const padX = isCompact ? 48 : 60;
  const padRight = 14;
  const plotW = Math.max(width - padX - padRight, 120);

  const priceH = 220;
  const volH = 52;
  const rsiH = showSubPane ? 62 : 0;
  const macdH = showSubPane ? 62 : 0;
  const xAxisH = 24;
  const totalHeight = priceH + volH + rsiH + macdH + xAxisH;

  const prices = data.flatMap((d) => [
    d.high,
    d.low,
    ...(showBb && d.bb_upper ? [d.bb_upper] : []),
    ...(showBb && d.bb_lower ? [d.bb_lower] : []),
  ]);
  const minP = Math.min(...prices) * 0.992;
  const maxP = Math.max(...prices) * 1.008;
  const spanP = Math.max(maxP - minP, 1);
  const maxV = Math.max(...data.map((d) => d.volume), 1);

  const macdVals = data.flatMap((d) => [
    ...(d.macd !== null && d.macd !== undefined ? [d.macd] : []),
    ...(d.macd_signal !== null && d.macd_signal !== undefined ? [d.macd_signal] : []),
  ]);
  const maxAbsMacd = Math.max(...macdVals.map((v) => Math.abs(v)), 1);

  const toX = (i: number) => padX + (i + 0.5) * (plotW / data.length);
  const toY = (p: number) => 12 + ((maxP - p) / spanP) * (priceH - 22);
  const toYRsi = (r: number) => priceH + volH + 8 + ((100 - Math.min(100, Math.max(0, r))) / 100) * (rsiH - 16);
  const macdTop = priceH + volH + rsiH;
  const toYMacd = (m: number) => macdTop + macdH / 2 - (m / maxAbsMacd) * (macdH / 2 - 8);

  const candleW = Math.max(2, Math.min(10, (plotW / data.length) * 0.65));

  const buildPath = (
    getter: (d: ChartPoint) => number | null | undefined,
    yMapper: (v: number) => number
  ) => {
    let dStr = "";
    data.forEach((pt, idx) => {
      const v = getter(pt);
      if (v === null || v === undefined) return;
      dStr += `${dStr === "" ? "M" : "L"}${toX(idx).toFixed(1)},${yMapper(v).toFixed(1)} `;
    });
    return dStr;
  };

  const activePoint = hoverIdx !== null ? data[hoverIdx] : data[data.length - 1];
  const tickStep = Math.max(1, Math.floor(data.length / (isCompact ? 3 : 6)));

  return (
    <div ref={containerRef} className="space-y-3">
      {/* Header OHLCV + Overlay Toggles */}
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-300">
        <div className="flex flex-wrap items-center gap-3 num-tabular">
          <span className="font-semibold text-slate-50">{activePoint.time}</span>
          <span>Buka: {activePoint.open.toLocaleString("id-ID")}</span>
          <span>Tinggi: {activePoint.high.toLocaleString("id-ID")}</span>
          <span>Rendah: {activePoint.low.toLocaleString("id-ID")}</span>
          <span className="font-semibold text-slate-50">
            Tutup: {activePoint.close.toLocaleString("id-ID")}
          </span>
          <span>Vol: {activePoint.volume.toLocaleString("id-ID")}</span>
          {activePoint.rsi !== null && activePoint.rsi !== undefined && (
            <span className="text-sky-300">RSI: {activePoint.rsi.toFixed(1)}</span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <Button
            variant={showSma ? "primary" : "secondary"}
            className="h-7 px-2"
            onClick={() => setShowSma((v) => !v)}
          >
            SMA 20/50
          </Button>
          <Button
            variant={showBb ? "primary" : "secondary"}
            className="h-7 px-2"
            onClick={() => setShowBb((v) => !v)}
          >
            Bollinger
          </Button>
          <Button
            variant={showSr ? "primary" : "secondary"}
            className="h-7 px-2"
            onClick={() => setShowSr((v) => !v)}
          >
            S/R
          </Button>
          <Button
            variant={showSubPane ? "primary" : "secondary"}
            className="h-7 px-2"
            onClick={() => setShowSubPane((v) => !v)}
          >
            RSI &amp; MACD
          </Button>
        </div>
      </div>

      <svg
        width={width}
        height={totalHeight}
        viewBox={`0 0 ${width} ${totalHeight}`}
        aria-label="Grafik candlestick harga saham harian, volume, RSI, dan MACD"
        className="block min-h-[260px] w-full rounded-lg border border-borderSubtle bg-[#070b12]"
        onMouseLeave={() => setHoverIdx(null)}
      >
        {/* Price Grid */}
        {[0, 0.25, 0.5, 0.75, 1].map((ratio) => {
          const pVal = maxP - ratio * spanP;
          const y = toY(pVal);
          return (
            <g key={ratio}>
              <line x1={padX} y1={y} x2={width - padRight} y2={y} stroke="#1e293b" strokeDasharray="3,3" />
              <text x={4} y={y + 4} fill="#94a3b8" fontSize="11">
                {Math.round(pVal).toLocaleString("id-ID")}
              </text>
            </g>
          );
        })}

        {/* Support & Resistance */}
        {showSr && resistance && resistance >= minP && resistance <= maxP && (
          <line
            x1={padX}
            y1={toY(resistance)}
            x2={width - padRight}
            y2={toY(resistance)}
            stroke="#ef4444"
            strokeOpacity={0.55}
            strokeDasharray="5,4"
          />
        )}
        {showSr && support && support >= minP && support <= maxP && (
          <line
            x1={padX}
            y1={toY(support)}
            x2={width - padRight}
            y2={toY(support)}
            stroke="#10b981"
            strokeOpacity={0.55}
            strokeDasharray="5,4"
          />
        )}

        {/* Overlays */}
        {showBb && (
          <>
            <path d={buildPath((d) => d.bb_upper, toY)} fill="none" stroke="#22d3ee" strokeOpacity={0.4} strokeDasharray="4,4" />
            <path d={buildPath((d) => d.bb_lower, toY)} fill="none" stroke="#22d3ee" strokeOpacity={0.4} strokeDasharray="4,4" />
          </>
        )}
        {showSma && (
          <>
            <path d={buildPath((d) => d.sma_short, toY)} fill="none" stroke="#fbbf24" strokeWidth={1.5} />
            <path d={buildPath((d) => d.sma_mid, toY)} fill="none" stroke="#a78bfa" strokeWidth={1.5} />
          </>
        )}

        {/* Candles & Volume */}
        {data.map((d, i) => {
          const x = toX(i);
          const isUp = d.close >= d.open;
          const color = isUp ? "#10b981" : "#ef4444";
          const yTop = toY(Math.max(d.open, d.close));
          const yBot = toY(Math.min(d.open, d.close));
          const bodyH = Math.max(yBot - yTop, 1.5);
          const vH = (d.volume / maxV) * (volH - 8);
          const vY = priceH + (volH - vH);

          return (
            <g key={d.time + i} onMouseEnter={() => setHoverIdx(i)} className="cursor-crosshair">
              <rect x={x - plotW / data.length / 2} y={0} width={plotW / data.length} height={totalHeight - xAxisH} fill="transparent" />
              <line x1={x} y1={toY(d.high)} x2={x} y2={toY(d.low)} stroke={color} strokeWidth={1.2} />
              <rect x={x - candleW / 2} y={yTop} width={candleW} height={bodyH} fill={color} rx={0.5} />
              <rect x={x - candleW / 2} y={vY} width={candleW} height={vH} fill={color} fillOpacity={0.45} />
            </g>
          );
        })}

        {/* Hover Crosshair */}
        {hoverIdx !== null && (
          <line
            x1={toX(hoverIdx)}
            y1={0}
            x2={toX(hoverIdx)}
            y2={totalHeight - xAxisH}
            stroke="#64748b"
            strokeDasharray="3,3"
          />
        )}

        {/* Sub-pane: RSI (14) & MACD */}
        {showSubPane && (
          <g>
            <line x1={padX} y1={priceH + volH} x2={width - padRight} y2={priceH + volH} stroke="#1e293b" />
            <text x={4} y={priceH + volH + 14} fill="#94a3b8" fontSize="11">
              RSI
            </text>
            <line x1={padX} y1={toYRsi(70)} x2={width - padRight} y2={toYRsi(70)} stroke="#ef4444" strokeOpacity={0.35} strokeDasharray="3,3" />
            <line x1={padX} y1={toYRsi(30)} x2={width - padRight} y2={toYRsi(30)} stroke="#10b981" strokeOpacity={0.35} strokeDasharray="3,3" />
            <path d={buildPath((d) => d.rsi, toYRsi)} fill="none" stroke="#38bdf8" strokeWidth={1.4} />

            <line x1={padX} y1={macdTop} x2={width - padRight} y2={macdTop} stroke="#1e293b" />
            <text x={4} y={macdTop + 14} fill="#94a3b8" fontSize="11">
              MACD
            </text>
            <line x1={padX} y1={toYMacd(0)} x2={width - padRight} y2={toYMacd(0)} stroke="#334155" strokeDasharray="2,2" />
            {data.map((d, i) => {
              if (d.macd === null || d.macd === undefined || d.macd_signal === null || d.macd_signal === undefined) {
                return null;
              }
              const hist = d.macd - d.macd_signal;
              const y0 = toYMacd(0);
              const yh = toYMacd(hist);
              return (
                <rect
                  key={`mh-${i}`}
                  x={toX(i) - candleW / 2}
                  y={Math.min(y0, yh)}
                  width={candleW}
                  height={Math.max(Math.abs(yh - y0), 1)}
                  fill={hist >= 0 ? "#10b981" : "#ef4444"}
                  fillOpacity={0.5}
                />
              );
            })}
            <path d={buildPath((d) => d.macd, toYMacd)} fill="none" stroke="#60a5fa" strokeWidth={1.3} />
            <path d={buildPath((d) => d.macd_signal, toYMacd)} fill="none" stroke="#f59e0b" strokeWidth={1.3} />
          </g>
        )}

        {/* X-Axis Dates */}
        {data.map((d, i) => {
          if (i % tickStep !== 0 && i !== data.length - 1) return null;
          return (
            <text
              key={`dt-${i}`}
              x={toX(i)}
              y={totalHeight - 6}
              textAnchor="middle"
              fill="#94a3b8"
              fontSize="11"
            >
              {d.time.slice(2, 10)}
            </text>
          );
        })}
      </svg>
    </div>
  );
}
