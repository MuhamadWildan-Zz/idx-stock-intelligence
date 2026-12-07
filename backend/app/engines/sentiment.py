"""Bilingual (ID/EN) Financial NLP Engine: Sentiment, Event Extraction, NER, Relevance & Deduplication."""

import hashlib
import re
from typing import Any, Dict, List, Set, Tuple

# Bilingual financial sentiment lexicon with weights
POSITIVE_LEXICON: Dict[str, float] = {
    # Indonesian
    "laba": 0.6, "tumbuh": 0.7, "naik": 0.5, "melonjak": 0.9, "menguat": 0.7,
    "rekor": 0.85, "dividen": 0.65, "ekspansi": 0.7, "surplus": 0.75, "untung": 0.7,
    "akuisisi": 0.45, "buyback": 0.65, "bullish": 0.85, "prospek": 0.45, "optimis": 0.7,
    "efisiensi": 0.55, "membaik": 0.65, "rekomendasi beli": 0.8, "target naik": 0.75,
    "peningkatan": 0.6, "positif": 0.6, "breakout": 0.65,
    # English
    "profit": 0.6, "growth": 0.7, "surge": 0.85, "rally": 0.8, "beat": 0.75,
    "outperform": 0.75, "upgrade": 0.8, "dividend": 0.6, "expansion": 0.65,
    "record": 0.75, "strong": 0.65, "gain": 0.6, "soar": 0.85, "bullish": 0.85,
    "buyback": 0.65, "boost": 0.65, "upside": 0.7, "resilient": 0.6,
}

NEGATIVE_LEXICON: Dict[str, float] = {
    # Indonesian
    "rugi": -0.8, "anjlok": -0.9, "turun": -0.55, "melemah": -0.7, "merosot": -0.8,
    "suspensi": -0.9, "gagal bayar": -0.95, "utang": -0.4, "pkpu": -0.9, "pailit": -0.95,
    "koreksi": -0.45, "bearish": -0.85, "tekanan jual": -0.75, "defisit": -0.7,
    "penurunan": -0.6, "negatif": -0.6, "risiko": -0.4, "denda": -0.7, "phk": -0.65,
    # English
    "loss": -0.8, "drop": -0.6, "plunge": -0.9, "slump": -0.8, "downgrade": -0.8,
    "default": -0.95, "lawsuit": -0.75, "bankruptcy": -0.95, "miss": -0.7,
    "weak": -0.65, "decline": -0.65, "bearish": -0.85, "risk": -0.4, "selloff": -0.8,
    "suspension": -0.9, "cut": -0.55, "probe": -0.65, "fraud": -0.95,
}

NEGATIONS: Set[str] = {"tidak", "bukan", "gagal", "tanpa", "not", "no", "never", "fail"}

EVENT_RULES: List[Tuple[str, List[str]]] = [
    ("DIVIDEND", ["dividen", "dividend", "cum date", "ex-dividend"]),
    ("EARNINGS", ["laba", "pendapatan", "kuartal", "earnings", "revenue", "profit", "eps", "q1", "q2", "q3", "q4"]),
    ("MERGER_ACQUISITION", ["akuisisi", "merger", "acquisition", "takeover", "konsolidasi"]),
    ("SUSPENSION", ["suspensi", "suspension", "gembok", "uma", "unusual market activity"]),
    ("BUYBACK", ["buyback", "pembelian kembali saham"]),
    ("EXPANSION", ["ekspansi", "pabrik baru", "capex", "expansion", "proyek baru", "kontrak baru"]),
    ("REGULATORY", ["ojk", "bei", "idx", "bank indonesia", "bi rate", "regulasi", "keterbukaan informasi"]),
    ("MANAGEMENT_CHANGE", ["rups", "direksi", "komisaris", "ceo", "cfo", "resign", "pengunduran diri"]),
    ("DEBT_RISK", ["pkpu", "gagal bayar", "default", "restrukturisasi utang", "pailit"]),
]

IDX_ENTITY_ALIASES: Dict[str, List[str]] = {
    "BBCA": ["bbca", "bank central asia", "bca"],
    "BBRI": ["bbri", "bank rakyat indonesia", "bri"],
    "BMRI": ["bmri", "bank mandiri", "mandiri"],
    "BBNI": ["bbni", "bank negara indonesia", "bni"],
    "TLKM": ["tlkm", "telkom indonesia", "telkom"],
    "ASII": ["asii", "astra international", "astra"],
    "UNTR": ["untr", "united tractors"],
    "ICBP": ["icbp", "indofood cbp"],
    "INDF": ["indf", "indofood sukses"],
    "ADRO": ["adro", "alamtri", "adaro"],
    "PTBA": ["ptba", "bukit asam"],
    "ANTM": ["antm", "aneka tambang", "antam"],
    "MDKA": ["mdka", "merdeka copper"],
    "AMMN": ["ammn", "amman mineral"],
    "KLBF": ["klbf", "kalbe farma"],
    "CPIN": ["cpin", "charoen pokphand"],
    "SMGR": ["smgr", "semen indonesia"],
    "INKP": ["inkp", "indah kiat"],
    "GOTO": ["goto", "gojek tokopedia"],
    "^JKSE": ["ihsg", "jkse", "indeks harga saham gabungan", "idx composite"],
}


def compute_url_hash(url: str) -> str:
    """Compute SHA-256 hash of canonicalized URL for exact deduplication."""
    clean = url.strip().lower().split("?utm_")[0].rstrip("/")
    return hashlib.sha256(clean.encode("utf-8")).hexdigest()


def tokenize_normalized(text: str) -> List[str]:
    """Normalize text into lowercase alphanumeric tokens."""
    return re.findall(r"[a-z0-9]+", text.lower())


def compute_content_hash(title: str) -> str:
    """Compute sorted-token fingerprint to detect viral reposts of the same headline."""
    tokens = sorted(set(tokenize_normalized(title)))
    return hashlib.sha256(" ".join(tokens).encode("utf-8")).hexdigest()


def jaccard_similarity(text_a: str, text_b: str) -> float:
    """Compute token Jaccard similarity between two headlines."""
    a = set(tokenize_normalized(text_a))
    b = set(tokenize_normalized(text_b))
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def extract_event_type(text: str) -> str:
    """Classify financial event type from headline and summary."""
    lower = text.lower()
    for event_name, keywords in EVENT_RULES:
        if any(kw in lower for kw in keywords):
            return event_name
    return "GENERAL"


def identify_tickers(
    title: str,
    summary: str = "",
    known_stocks: Dict[str, str] | None = None,
) -> List[Dict[str, Any]]:
    """Recognize IDX stock tickers & company names and score relevance [0, 1]."""
    title_l = title.lower()
    body_l = f"{title} {summary}".lower()
    matches: List[Dict[str, Any]] = []

    alias_map: Dict[str, List[str]] = {k: list(v) for k, v in IDX_ENTITY_ALIASES.items()}
    if known_stocks:
        for ticker, cname in known_stocks.items():
            t_clean = ticker.upper()
            aliases = alias_map.setdefault(t_clean, [t_clean.lower()])
            short_name = cname.lower().replace(" tbk", "").replace("(persero)", "").strip()
            if short_name and short_name not in aliases:
                aliases.append(short_name)

    for ticker, keywords in alias_map.items():
        title_hit = False
        body_hit = False
        for kw in keywords:
            pattern = rf"\b{re.escape(kw)}\b" if not kw.startswith("^") else re.escape(kw)
            if re.search(pattern, title_l):
                title_hit = True
                break
            if re.search(pattern, body_l):
                body_hit = True
        if title_hit or body_hit:
            relevance = 0.95 if title_hit else 0.65
            matches.append({"ticker": ticker, "relevance_score": relevance})

    matches.sort(key=lambda m: m["relevance_score"], reverse=True)
    return matches


def analyze_news_item(
    title: str,
    summary: str = "",
    known_stocks: Dict[str, str] | None = None,
) -> Dict[str, Any]:
    """Perform sentiment scoring, confidence estimation, event extraction, and ticker NER."""
    full_text = f"{title}. {summary}".strip()
    lower = full_text.lower()
    tokens = tokenize_normalized(full_text)

    raw_score = 0.0
    hits = 0

    # Phrase-level and token-level matching with simple window negation
    for lexicon in (POSITIVE_LEXICON, NEGATIVE_LEXICON):
        for phrase, weight in lexicon.items():
            if " " in phrase:
                if phrase in lower:
                    raw_score += weight
                    hits += 1
            else:
                for idx, tok in enumerate(tokens):
                    if tok == phrase:
                        prev_window = set(tokens[max(0, idx - 2) : idx])
                        eff_weight = -weight * 0.7 if (prev_window & NEGATIONS) else weight
                        raw_score += eff_weight
                        hits += 1

    # Normalize score to [-1.0, 1.0] using smooth saturation
    norm_score = max(-1.0, min(1.0, raw_score / 2.2)) if hits > 0 else 0.0
    if norm_score >= 0.15:
        label = "POSITIVE"
    elif norm_score <= -0.15:
        label = "NEGATIVE"
    else:
        label = "NEUTRAL"

    confidence = min(0.95, round(0.45 + 0.12 * hits + 0.25 * abs(norm_score), 4)) if hits > 0 else 0.40
    event_type = extract_event_type(full_text)
    event_weight = 1.25 if event_type in {"EARNINGS", "DIVIDEND", "SUSPENSION", "DEBT_RISK", "MERGER_ACQUISITION"} else 1.0
    impact_score = round(min(1.0, abs(norm_score) * confidence * event_weight), 4)
    tickers = identify_tickers(title, summary, known_stocks=known_stocks)

    return {
        "sentiment_label": label,
        "sentiment_score": round(norm_score, 4),
        "confidence": confidence,
        "event_type": event_type,
        "impact_score": impact_score,
        "tickers": tickers,
        "url_hash": "",
        "content_hash": compute_content_hash(title),
    }
