"use client";

import { useState } from "react";
import { ExternalLink, Newspaper, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorBanner } from "@/components/ui/ErrorBanner";
import { PanelSkeleton } from "@/components/ui/Skeleton";
import { StatusPill, type PillTone } from "@/components/ui/StatusPill";
import { useTickerContext } from "@/context/TickerContext";
import { useApi } from "@/hooks/useApi";
import { ApiError, apiRequest } from "@/lib/api";
import { SENTIMENT_LABELS } from "@/lib/labels";
import type { NewsListResponse } from "@/lib/types";

export function NewsPanel() {
  const { selectedTicker, refreshNonce, triggerDataRefresh } = useTickerContext();
  const [filterTickerOnly, setFilterTickerOnly] = useState<boolean>(false);
  const [sentimentFilter, setSentimentFilter] = useState<string>("");
  const [ingesting, setIngesting] = useState<boolean>(false);
  const [ingestMsg, setIngestMsg] = useState<string | null>(null);
  const [ingestErr, setIngestErr] = useState<string | null>(null);

  const params = new URLSearchParams({ limit: "30", _r: String(refreshNonce) });
  if (filterTickerOnly) params.set("ticker", selectedTicker);
  if (sentimentFilter) params.set("sentiment", sentimentFilter);

  const { data, error, errorKind, loading, retry } = useApi<NewsListResponse>(
    `/api/v1/news?${params.toString()}`
  );

  const handleIngestNews = async () => {
    setIngesting(true);
    setIngestMsg(null);
    setIngestErr(null);
    try {
      const res = await apiRequest<{ inserted: number; skipped_duplicates: number }>(
        "/api/v1/news/ingest",
        { method: "POST" }
      );
      setIngestMsg(
        `Berita diperbarui: ${res.inserted} artikel baru (${res.skipped_duplicates} duplikat dilewati).`
      );
      triggerDataRefresh();
    } catch (err) {
      setIngestErr(err instanceof ApiError ? err.message : "Gagal mengambil berita RSS.");
    } finally {
      setIngesting(false);
    }
  };

  const articles = data?.articles ?? [];

  return (
    <Card
      title="Berita Keuangan & Sentimen NLP"
      subtitle="Sumber RSS legal terdeduplikasi otomatis (berita lama yang viral ditandai terpisah)"
      icon={<Newspaper className="h-4 w-4" />}
      action={
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant={filterTickerOnly ? "primary" : "secondary"}
            onClick={() => setFilterTickerOnly((v) => !v)}
          >
            {filterTickerOnly ? `Filter: ${selectedTicker}` : "Semua Emiten"}
          </Button>
          <label htmlFor="news-sentiment-filter" className="sr-only">
            Filter Sentimen Berita
          </label>
          <select
            id="news-sentiment-filter"
            value={sentimentFilter}
            onChange={(e) => setSentimentFilter(e.target.value)}
            className="h-9 rounded-lg border border-borderSubtle bg-elevated px-2.5 text-xs text-slate-100 focus:outline-none focus:ring-2 focus:ring-sky-400"
          >
            <option value="">Semua Sentimen</option>
            <option value="POSITIVE">Positif</option>
            <option value="NEGATIVE">Negatif</option>
            <option value="NEUTRAL">Netral</option>
          </select>
          <Button variant="primary" onClick={handleIngestNews} disabled={ingesting}>
            <RefreshCw className={`h-3.5 w-3.5 ${ingesting ? "animate-spin" : ""}`} />
            {ingesting ? "Mengambil..." : "Perbarui Berita RSS"}
          </Button>
        </div>
      }
    >
      <div className="space-y-3">
        {ingestMsg && <p className="text-xs text-emerald-300">{ingestMsg}</p>}
        {ingestErr && <ErrorBanner message={ingestErr} kind="SERVER_ERROR" />}

        {loading ? (
          <PanelSkeleton rows={5} />
        ) : error ? (
          <ErrorBanner message={error} kind={errorKind} onRetry={retry} />
        ) : articles.length === 0 ? (
          <EmptyState
            title="Belum ada berita tersimpan untuk filter ini"
            description="Ambil berita terbaru dari feed RSS finansial Indonesia & global untuk dianalisis sentimennya secara otomatis."
            actionLabel={ingesting ? "Mengambil..." : "Perbarui Berita RSS"}
            onAction={handleIngestNews}
            actionDisabled={ingesting}
          />
        ) : (
          <div className="divide-y divide-borderSubtle/70">
            {articles.map((art) => {
              const tone: PillTone =
                art.sentiment_label === "POSITIVE"
                  ? "bullish"
                  : art.sentiment_label === "NEGATIVE"
                  ? "bearish"
                  : "neutral";
              return (
                <article key={art.id} className="flex flex-wrap items-start justify-between gap-3 py-3">
                  <div className="max-w-3xl space-y-1.5">
                    <a
                      href={art.url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1.5 text-[13px] font-medium text-sky-300 hover:underline"
                    >
                      <span>{art.title}</span>
                      <ExternalLink className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                    </a>
                    <div className="flex flex-wrap items-center gap-2 text-xs text-slate-400">
                      <span className="font-medium text-slate-300">{art.source}</span>
                      <span>•</span>
                      <span className="num-tabular">{art.published_at.slice(0, 16).replace("T", " ")}</span>
                      <StatusPill tone="neutral" showDot={false}>
                        {art.event_type}
                      </StatusPill>
                      {art.is_viral_repost && (
                        <StatusPill tone="warning" showDot={false}>
                          Repost Viral
                        </StatusPill>
                      )}
                      {art.tickers.map((t) => (
                        <StatusPill key={t.ticker} tone="info" showDot={false}>
                          {t.ticker} ({Math.round(t.relevance * 100)}%)
                        </StatusPill>
                      ))}
                    </div>
                  </div>
                  <StatusPill tone={tone}>
                    <span className="num-tabular">
                      {SENTIMENT_LABELS[art.sentiment_label] ?? art.sentiment_label} (
                      {Math.round(art.confidence * 100)}%)
                    </span>
                  </StatusPill>
                </article>
              );
            })}
          </div>
        )}
      </div>
    </Card>
  );
}
