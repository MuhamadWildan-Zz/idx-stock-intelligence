/**
 * Centralized mapping of backend enum/technical codes to natural Indonesian UI labels
 * and concise explanatory tooltips.
 */

export interface LabelMeta {
  label: string;
  description: string;
}

export const DATA_MODE_LABELS: Record<string, LabelMeta> = {
  REALTIME: {
    label: "Real-Time",
    description: "Data pasar langsung dari penyedia berlisensi tanpa penundaan.",
  },
  DELAYED: {
    label: "Tertunda (~15m)",
    description: "Data gratis dari Yahoo Finance dengan jeda sekitar 15–20 menit atau akhir hari.",
  },
  HISTORICAL: {
    label: "Historis",
    description: "Data candle historis harian yang tersimpan di basis data lokal.",
  },
  SIMULATED: {
    label: "Simulasi 24/7",
    description: "Simulasi pergerakan harga di luar jam bursa untuk menguji aliran WebSocket.",
  },
};

export const SCREENER_CATEGORY_LABELS: Record<string, LabelMeta> = {
  COMPOSITE_RANKING: {
    label: "Peringkat Gabungan",
    description: "Peringkat menyeluruh berdasarkan kombinasi momentum, volume, likuiditas, dan kualitas data.",
  },
  TOP_GAINERS: {
    label: "Kenaikan Tertinggi",
    description: "Saham dengan persentase kenaikan harga harian terbesar.",
  },
  TOP_LOSERS: {
    label: "Penurunan Terdalam",
    description: "Saham dengan persentase penurunan harga harian terbesar.",
  },
  HIGHEST_VOLUME: {
    label: "Nilai Transaksi Terbesar",
    description: "Saham dengan rata-rata nilai transaksi harian (IDR) tertinggi.",
  },
  UNUSUAL_VOLUME: {
    label: "Lonjakan Volume Tidak Normal",
    description: "Saham dengan Z-Score atau rasio volume (RVOL) jauh di atas rata-rata 20 hari.",
  },
  STRONG_MOMENTUM: {
    label: "Momentum Kuat",
    description: "Saham dengan kekuatan momentum dan performa relatif positif terhadap IHSG.",
  },
  POTENTIAL_BREAKOUT: {
    label: "Potensi Breakout",
    description: "Saham yang menembus ke atas level resistance 20 hari dengan dukungan volume.",
  },
  POTENTIAL_BREAKDOWN: {
    label: "Potensi Breakdown",
    description: "Saham yang menembus ke bawah level support 20 hari.",
  },
  HIGH_VOLATILITY: {
    label: "Volatilitas Tinggi",
    description: "Saham dengan fluktuasi harga tahunan terbesar.",
  },
  LOW_VOLATILITY: {
    label: "Volatilitas Rendah",
    description: "Saham dengan pergerakan harga paling stabil.",
  },
  BULLISH_SIGNAL: {
    label: "Sinyal Bullish",
    description: "Saham dengan konsensus indikator teknikal mengarah naik.",
  },
  BEARISH_SIGNAL: {
    label: "Sinyal Bearish",
    description: "Saham dengan konsensus indikator teknikal mengarah turun.",
  },
  HIGH_RELATIVE_STRENGTH: {
    label: "Unggul dari IHSG",
    description: "Saham dengan imbal hasil 20 hari tertinggi dibanding indeks IHSG.",
  },
};

export const BACKTEST_STRATEGY_LABELS: Record<string, LabelMeta> = {
  TECHNICAL_CONSENSUS: {
    label: "Konsensus Teknikal",
    description: "Menggabungkan tren SMA20/50, persilangan MACD, zona sehat RSI, dan konfirmasi volume.",
  },
  MOMENTUM_BREAKOUT: {
    label: "Breakout Momentum",
    description: "Masuk saat harga menembus puncak 20 hari dengan RVOL tinggi, keluar saat turun di bawah SMA20.",
  },
  ML_WALK_FORWARD: {
    label: "Model AI Walk-Forward",
    description: "Strategi berbasis prediksi model ML yang dilatih bertahap tanpa melihat data masa depan.",
  },
};

export const SCORE_CATEGORY_LABELS: Record<string, string> = {
  technical_score: "Tren Teknikal",
  momentum_score: "Momentum",
  volume_score: "Volume",
  liquidity_score: "Likuiditas",
  orderflow_score: "Order Flow",
  fundamental_score: "Fundamental",
  sentiment_score: "Sentimen Berita",
  market_condition_score: "Kondisi Pasar",
  volatility_risk_score: "Stabilitas Volatilitas",
  ai_prediction_score: "Prediksi AI",
};

export const RISK_LEVEL_LABELS: Record<string, string> = {
  LOW: "Rendah",
  MODERATE: "Sedang",
  HIGH: "Tinggi",
  EXTREME: "Ekstrem",
};

export const SIGNAL_LABELS: Record<string, string> = {
  BULLISH: "Bullish (Naik)",
  NEUTRAL: "Netral",
  BEARISH: "Bearish (Turun)",
};

export const PBO_TOOLTIP =
  "Probability of Backtest Overfitting (PBO): peluang strategi yang tampak bagus di masa lalu gagal di periode baru. Semakin rendah semakin baik.";

export const SENTIMENT_LABELS: Record<string, string> = {
  POSITIVE: "Positif",
  NEGATIVE: "Negatif",
  NEUTRAL: "Netral",
};

export const HEALTH_RATING_LABELS: Record<string, string> = {
  STRONG: "Sangat Sehat",
  HEALTHY: "Sehat",
  MODERATE: "Cukup",
  WEAK: "Lemah",
  NO_DATA: "Belum Ada Data",
};

export const RS_DRIVER_LABELS: Record<string, string> = {
  OUTPERFORMING_IDIOSYNCRATIC_MOMENTUM: "Mengungguli Pasar (Momentum Spesifik Saham)",
  FOLLOWING_MARKET_BETA: "Mengikuti Arah Pasar (IHSG)",
  UNDERPERFORMING_WEAKNESS: "Tertinggal dari Pasar",
  NEUTRAL_RELATIVE_STRENGTH: "Sejalan / Netral terhadap IHSG",
  BENCHMARK_UNAVAILABLE: "Data IHSG Belum Tersedia",
  INSUFFICIENT_DATA: "Data Belum Mencukupi",
};
