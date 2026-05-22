"""
NEWS BRAIN - Global Intelligence Engine untuk Polymarket
=========================================================
Scan berita seluruh dunia dari BANYAK sumber dan kategori,
terus-menerus tiap 30 menit. Hasil disimpan ke news_cache.json
agar genius_bot bisa pakai tanpa re-scan tiap cycle.

Sumber:
  - Google News (global trending)
  - BBC World, Reuters, AP News
  - Twitter/X breaking
  - Reddit hot discussions
  - Bloomberg, FT, CNBC (ekonomi)
  - Al Jazeera, Middle East Eye (geopolitik)
  - CoinDesk, CoinTelegraph (crypto)
  - ESPN, BBC Sport (olahraga)
  - Local breaking per region

Kategori (30+ topik):
  Geopolitik, Crypto, Politik US, Olahraga, Ekonomi,
  Teknologi, Iklim, Kesehatan, Hiburan, dan lainnya
"""

import subprocess, json, time, os, re
from datetime import datetime
from pathlib import Path

CACHE_FILE   = Path(__file__).parent / "news_cache.json"
SCAN_INTERVAL = 1800   # 30 menit

# ─────────────────────────────────────────────────────────────
#  QUERY BANK — 40+ queries dari berbagai kategori & sumber
# ─────────────────────────────────────────────────────────────

QUERY_BANK = [
    # ── GEOPOLITIK ──
    {"cat": "🌍 Geopolitik",    "q": "Iran US war attack military 2026 breaking"},
    {"cat": "🌍 Geopolitik",    "q": "site:reuters.com OR site:apnews.com Iran military 2026"},
    {"cat": "🌍 Geopolitik",    "q": "China Taiwan PLA military invasion 2026"},
    {"cat": "🌍 Geopolitik",    "q": "Ukraine Russia war ceasefire peace deal 2026"},
    {"cat": "🌍 Geopolitik",    "q": "North Korea missile nuclear Kim Jong 2026"},
    {"cat": "🌍 Geopolitik",    "q": "Middle East Gaza Israel Lebanon 2026 breaking"},
    {"cat": "🌍 Geopolitik",    "q": "site:bbc.com world news today breaking 2026"},
    {"cat": "🌍 Geopolitik",    "q": "NATO alliance war military Europe 2026"},

    # ── POLITIK US ──
    {"cat": "🇺🇸 Politik US",   "q": "Trump executive order White House policy 2026"},
    {"cat": "🇺🇸 Politik US",   "q": "site:twitter.com OR site:x.com Trump announcement today"},
    {"cat": "🇺🇸 Politik US",   "q": "US Congress Senate House bill vote 2026"},
    {"cat": "🇺🇸 Politik US",   "q": "2026 US midterm election polls prediction"},
    {"cat": "🇺🇸 Politik US",   "q": "Trump tariff trade war China Europe 2026"},
    {"cat": "🇺🇸 Politik US",   "q": "Federal Reserve Fed interest rate decision 2026"},

    # ── CRYPTO ──
    {"cat": "₿ Crypto",         "q": "Bitcoin BTC price crash pump ATH 2026"},
    {"cat": "₿ Crypto",         "q": "site:coindesk.com OR site:cointelegraph.com breaking news today"},
    {"cat": "₿ Crypto",         "q": "Ethereum ETH altcoin DeFi news 2026"},
    {"cat": "₿ Crypto",         "q": "SEC crypto regulation Bitcoin ETF approval 2026"},
    {"cat": "₿ Crypto",         "q": "site:reddit.com r/bitcoin r/cryptocurrency news today"},
    {"cat": "₿ Crypto",         "q": "crypto exchange hack scam collapse 2026"},

    # ── EKONOMI GLOBAL ──
    {"cat": "📈 Ekonomi",       "q": "site:bloomberg.com OR site:ft.com economy recession 2026"},
    {"cat": "📈 Ekonomi",       "q": "US GDP inflation unemployment rate 2026"},
    {"cat": "📈 Ekonomi",       "q": "stock market S&P500 crash rally 2026"},
    {"cat": "📈 Ekonomi",       "q": "oil price crude OPEC energy 2026"},
    {"cat": "📈 Ekonomi",       "q": "China economy GDP growth slowdown 2026"},

    # ── OLAHRAGA ──
    {"cat": "⚽ Olahraga",      "q": "NBA playoffs championship results today 2026"},
    {"cat": "⚽ Olahraga",      "q": "FIFA World Cup 2026 results standings group"},
    {"cat": "⚽ Olahraga",      "q": "NCAA March Madness bracket results 2026"},
    {"cat": "⚽ Olahraga",      "q": "Champions League Europa League results today"},
    {"cat": "⚽ Olahraga",      "q": "Formula 1 F1 race results standings 2026"},
    {"cat": "⚽ Olahraga",      "q": "Tennis Grand Slam Wimbledon US Open 2026"},

    # ── TEKNOLOGI ──
    {"cat": "🤖 Teknologi",     "q": "OpenAI GPT-5 Anthropic Claude Gemini AI breakthrough 2026"},
    {"cat": "🤖 Teknologi",     "q": "AI regulation ban government policy 2026"},
    {"cat": "🤖 Teknologi",     "q": "SpaceX NASA Starship rocket launch 2026"},

    # ── TWITTER/X BREAKING ──
    {"cat": "🐦 Twitter",       "q": "site:twitter.com OR site:x.com breaking news world today"},
    {"cat": "🐦 Twitter",       "q": "site:twitter.com OR site:x.com Iran war attack today"},
    {"cat": "🐦 Twitter",       "q": "site:twitter.com OR site:x.com crypto bitcoin breaking"},
    {"cat": "🐦 Twitter",       "q": "site:twitter.com OR site:x.com Trump announcement policy"},

    # ── REDDIT SENTIMENT ──
    {"cat": "🔴 Reddit",        "q": "site:reddit.com world news hot today 2026"},
    {"cat": "🔴 Reddit",        "q": "site:reddit.com politics election prediction 2026"},

    # ── GLOBAL TRENDING ──
    {"cat": "🔥 Trending",      "q": "top world news trending today March 2026"},
    {"cat": "🔥 Trending",      "q": "breaking news today worldwide 2026"},
    {"cat": "🔥 Trending",      "q": "what happened today world news 2026"},
]

# ─────────────────────────────────────────────────────────────
#  Polymarket topic matcher
# ─────────────────────────────────────────────────────────────

POLY_TOPICS = [
    {"tag": "Iran",         "kw": ["iran", "khamenei", "tehran", "irgc", "hormuz", "iranian"]},
    {"tag": "Taiwan",       "kw": ["taiwan", "pla", "xi jinping taiwan", "taiwan strait"]},
    {"tag": "Trump",        "kw": ["trump", "white house", "executive order", "maga", "donald"]},
    {"tag": "Russia",       "kw": ["russia", "ukraine", "putin", "zelensky", "nato", "kyiv"]},
    {"tag": "Bitcoin",      "kw": ["bitcoin", "btc", "crypto", "ethereum", "coinbase", "binance"]},
    {"tag": "NBA",          "kw": ["nba", "basketball", "finals", "playoffs", "lakers", "celtics"]},
    {"tag": "WorldCup",     "kw": ["world cup", "fifa", "soccer", "football 2026"]},
    {"tag": "Fed",          "kw": ["federal reserve", "fed rate", "interest rate", "powell"]},
    {"tag": "Election",     "kw": ["election", "vote", "poll", "midterm", "primary", "candidate"]},
    {"tag": "AI",           "kw": ["openai", "gpt", "anthropic", "gemini", "agi", "ai model"]},
    {"tag": "NorthKorea",   "kw": ["north korea", "kim jong", "dprk", "missile", "nuclear korea"]},
    {"tag": "Israel",       "kw": ["israel", "hamas", "gaza", "netanyahu", "idf", "hezbollah"]},
    {"tag": "F1",           "kw": ["formula 1", "f1 race", "verstappen", "hamilton", "ferrari"]},
    {"tag": "NCAA",         "kw": ["ncaa", "march madness", "college basketball", "bracket"]},
    {"tag": "StockMarket",  "kw": ["s&p", "dow jones", "nasdaq", "stock crash", "wall street"]},
    {"tag": "Oil",          "kw": ["crude oil", "opec", "oil price", "brent", "energy price"]},
    {"tag": "China",        "kw": ["china economy", "ccp", "beijing", "xi jinping economy"]},
    {"tag": "SpaceX",       "kw": ["spacex", "starship", "nasa", "rocket", "elon musk space"]},
]

BULLISH_W = ["confirmed", "likely", "probable", "expected", "imminent", "will", "success",
             "win", "victory", "advance", "breakthrough", "record high", "surge", "rally",
             "approved", "signed", "agreement", "deal reached", "positive"]
BEARISH_W = ["unlikely", "impossible", "denied", "cancelled", "failed", "no chance",
             "lose", "delayed", "halt", "collapse", "abandon", "retreat", "banned",
             "rejected", "crash", "plunge", "fall", "negative", "denied", "dispute"]


def _gsk(query: str, retries: int = 2) -> str:
    for attempt in range(retries):
        try:
            r = subprocess.run(
                ['gsk', 'search', query],
                capture_output=True, text=True, timeout=30
            )
            out = r.stdout or ""
            if len(out) > 50:
                return out
        except Exception as e:
            pass
        time.sleep(3)
    return ""


def _sentiment(text: str) -> dict:
    t = text.lower()
    bull = sum(1 for w in BULLISH_W if w in t)
    bear = sum(1 for w in BEARISH_W if w in t)
    if bull > bear:
        mood = "bullish"
    elif bear > bull:
        mood = "bearish"
    else:
        mood = "neutral"
    return {"bull": bull, "bear": bear, "mood": mood}


def _match_topics(text: str) -> list:
    t = text.lower()
    matched = []
    for tp in POLY_TOPICS:
        hits = [kw for kw in tp["kw"] if kw in t]
        if hits:
            matched.append({"tag": tp["tag"], "keywords": hits})
    return matched


def run_full_scan(verbose: bool = True) -> dict:
    """
    Scan semua query, return intelligence report.
    Simpan ke CACHE_FILE.
    """
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if verbose:
        print(f"\n{'='*65}")
        print(f"  🌍 NEWS BRAIN — Full Global Scan")
        print(f"  {ts}")
        print(f"  Queries: {len(QUERY_BANK)} | Topics: {len(POLY_TOPICS)}")
        print(f"{'='*65}")

    results_by_cat: dict = {}
    topic_intelligence: dict = {}  # tag → {mentions, sentiments, snippets}
    all_snippets: list = []

    for i, item in enumerate(QUERY_BANK, 1):
        cat = item["cat"]
        q   = item["q"]

        if verbose:
            print(f"\n[{i:02d}/{len(QUERY_BANK)}] {cat}")
            print(f"  🔍 {q[:70]}")

        text = _gsk(q)
        if not text:
            if verbose:
                print(f"  ⬜ No result")
            time.sleep(2)
            continue

        sentiment = _sentiment(text)
        topics    = _match_topics(text)
        snippet   = text[:300]

        if verbose:
            mood_icon = "📈" if sentiment["mood"] == "bullish" else ("📉" if sentiment["mood"] == "bearish" else "➖")
            print(f"  {mood_icon} Sentiment: {sentiment['mood']} (bull={sentiment['bull']}, bear={sentiment['bear']})")
            if topics:
                print(f"  🏷️  Topics: {', '.join(t['tag'] for t in topics)}")

        # Aggregate by category
        if cat not in results_by_cat:
            results_by_cat[cat] = {"snippets": [], "bull": 0, "bear": 0}
        results_by_cat[cat]["snippets"].append(snippet)
        results_by_cat[cat]["bull"] += sentiment["bull"]
        results_by_cat[cat]["bear"] += sentiment["bear"]

        # Aggregate by Polymarket topic
        for tp in topics:
            tag = tp["tag"]
            if tag not in topic_intelligence:
                topic_intelligence[tag] = {
                    "tag": tag,
                    "mentions": 0,
                    "bull": 0,
                    "bear": 0,
                    "snippets": [],
                    "queries_hit": []
                }
            topic_intelligence[tag]["mentions"]    += 1
            topic_intelligence[tag]["bull"]        += sentiment["bull"]
            topic_intelligence[tag]["bear"]        += sentiment["bear"]
            topic_intelligence[tag]["snippets"].append(snippet[:150])
            topic_intelligence[tag]["queries_hit"].append(q[:50])

        all_snippets.append(snippet)
        time.sleep(2)  # rate-limit gsk

    # ── Post-process topic intelligence ──
    for tag, data in topic_intelligence.items():
        bull, bear = data["bull"], data["bear"]
        total = bull + bear
        if total == 0:
            data["sentiment"] = "neutral"
            data["confidence"] = 30
        else:
            ratio = bull / total
            if ratio > 0.55:
                data["sentiment"] = "bullish"
            elif ratio < 0.45:
                data["sentiment"] = "bearish"
            else:
                data["sentiment"] = "neutral"
            # confidence berdasarkan mention count dan sentiment strength
            data["confidence"] = min(int(data["mentions"] * 15 + abs(bull - bear) * 5), 95)

    # Sort topics by mentions
    sorted_topics = sorted(
        topic_intelligence.values(),
        key=lambda x: (x["mentions"], x["confidence"]),
        reverse=True
    )

    report = {
        "timestamp":        ts,
        "queries_run":      len(QUERY_BANK),
        "topics_detected":  len(topic_intelligence),
        "top_topics":       sorted_topics[:15],
        "by_category":      results_by_cat,
        "raw_snippets":     all_snippets[:20],
    }

    # Save to cache
    with open(CACHE_FILE, "w") as f:
        json.dump(report, f, indent=2)

    if verbose:
        print(f"\n{'='*65}")
        print(f"  ✅ Scan complete — {len(topic_intelligence)} topics detected")
        print(f"\n  🏆 TOP TOPICS BY MENTIONS:")
        for t in sorted_topics[:10]:
            mood_icon = "📈" if t["sentiment"] == "bullish" else ("📉" if t["sentiment"] == "bearish" else "➖")
            print(f"    {mood_icon} [{t['tag']:12s}] mentions={t['mentions']:2d} | {t['sentiment']:8s} | conf={t['confidence']}%")
        print(f"{'='*65}\n")

    return report


def load_cache() -> dict:
    """Load hasil scan terakhir dari cache file."""
    try:
        with open(CACHE_FILE) as f:
            return json.load(f)
    except:
        return {}


def get_topic_signal(tag: str) -> dict:
    """
    Ambil signal untuk satu Polymarket topic dari cache.
    Return: {sentiment, confidence, mentions, snippets}
    """
    cache = load_cache()
    for t in cache.get("top_topics", []):
        if t["tag"].lower() == tag.lower():
            return t
    return {"tag": tag, "sentiment": "neutral", "confidence": 0, "mentions": 0}


def get_all_signals() -> list:
    """Return semua topic signals dari cache, sorted by confidence."""
    cache = load_cache()
    return sorted(
        cache.get("top_topics", []),
        key=lambda x: x.get("confidence", 0),
        reverse=True
    )


def cache_age_minutes() -> float:
    """Berapa menit sejak scan terakhir."""
    try:
        with open(CACHE_FILE) as f:
            data = json.load(f)
        ts = datetime.strptime(data["timestamp"], "%Y-%m-%d %H:%M:%S")
        return (datetime.now() - ts).total_seconds() / 60
    except:
        return 9999.0


def get_or_refresh(force: bool = False, verbose: bool = True) -> dict:
    """
    Return cache kalau masih fresh (< 30 menit).
    Kalau sudah lama atau force=True, run full scan dulu.
    """
    age = cache_age_minutes()
    if not force and age < 30:
        if verbose:
            print(f"📰 News cache fresh ({age:.0f} min ago) — skip re-scan")
        return load_cache()
    if verbose:
        print(f"📰 News cache stale ({age:.0f} min) — running full scan...")
    return run_full_scan(verbose=verbose)


def print_dashboard(report: dict):
    """Print ringkasan intelligence dashboard."""
    print(f"\n{'━'*65}")
    print(f"  📡 GLOBAL NEWS INTELLIGENCE DASHBOARD")
    print(f"  Last scan: {report.get('timestamp','?')}")
    print(f"  Queries run: {report.get('queries_run','?')} | Topics: {report.get('topics_detected','?')}")
    print(f"{'━'*65}")

    for t in report.get("top_topics", [])[:12]:
        mood_icon = "📈" if t["sentiment"] == "bullish" else ("📉" if t["sentiment"] == "bearish" else "➖")
        bar = "█" * min(t.get("mentions", 0), 10)
        print(f"  {mood_icon} {t['tag']:12s} | {bar:10s} | {t['sentiment']:8s} | conf={t.get('confidence',0)}%")

    print(f"{'━'*65}\n")


# ─────────────────────────────────────────────────────────────
#  Standalone runner (juga bisa di-import oleh genius_bot)
# ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys
    force = "--force" in sys.argv
    report = get_or_refresh(force=force, verbose=True)
    print_dashboard(report)
