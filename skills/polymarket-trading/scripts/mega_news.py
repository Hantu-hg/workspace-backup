"""
MEGA NEWS - Advanced Multi-Source News Intelligence Engine
Scan berita dari SEMUA sumber sebelum execute order:
  - Google News
  - Twitter/X mentions
  - Reddit sentiment
  - BBC, Reuters, AP
  - Scoring: tiap sumber konfirmasi = +1 confidence

Digunakan oleh genius_bot.py sebelum setiap order.
"""
import subprocess, json, time, re, os
from datetime import datetime

# ─────────────────────────────────────────────
#  Helper: run gsk search (tanpa flag -n)
# ─────────────────────────────────────────────

def _gsk(query: str) -> str:
    """Run gsk search, return stdout string (max 30s)."""
    try:
        r = subprocess.run(
            ['gsk', 'search', query],
            capture_output=True, text=True, timeout=30
        )
        return r.stdout or ""
    except Exception as e:
        return f"[gsk error: {e}]"


# ─────────────────────────────────────────────
#  Source scanners
# ─────────────────────────────────────────────

def scan_google_news(topic: str) -> dict:
    """Google News via gsk search (general query)."""
    query = f"{topic} news latest 2026"
    result = _gsk(query)
    hits = bool(re.search(re.escape(topic.split()[0].lower()), result.lower()))
    return {
        "source": "google_news",
        "query": query,
        "raw": result[:600],
        "hit": hits,
        "snippet": result[:200]
    }


def scan_twitter(topic: str) -> dict:
    """Twitter/X mentions via gsk."""
    query = f'site:twitter.com OR site:x.com {topic}'
    result = _gsk(query)
    hits = bool(re.search(re.escape(topic.split()[0].lower()), result.lower()))
    return {
        "source": "twitter",
        "query": query,
        "raw": result[:600],
        "hit": hits,
        "snippet": result[:200]
    }


def scan_reddit(topic: str) -> dict:
    """Reddit sentiment via gsk."""
    query = f'site:reddit.com {topic}'
    result = _gsk(query)
    hits = bool(re.search(re.escape(topic.split()[0].lower()), result.lower()))
    # Extra: look for upvote/comment words as proxy for sentiment
    upvote_words = ['confirmed', 'likely', 'believe', 'think', 'going to', 'bullish', 'bearish']
    sentiment_hits = sum(1 for w in upvote_words if w in result.lower())
    return {
        "source": "reddit",
        "query": query,
        "raw": result[:600],
        "hit": hits,
        "sentiment_hits": sentiment_hits,
        "snippet": result[:200]
    }


def scan_bbc_reuters_ap(topic: str) -> dict:
    """BBC, Reuters, AP berita terbaru via gsk."""
    query = f'site:bbc.com OR site:reuters.com OR site:apnews.com {topic} 2026'
    result = _gsk(query)
    hits = bool(re.search(re.escape(topic.split()[0].lower()), result.lower()))
    # Count how many of the three outlets appear
    outlets = sum([
        1 if 'bbc' in result.lower() else 0,
        1 if 'reuters' in result.lower() else 0,
        1 if 'apnews' in result.lower() or 'associated press' in result.lower() else 0,
    ])
    return {
        "source": "bbc_reuters_ap",
        "query": query,
        "raw": result[:600],
        "hit": hits,
        "outlet_count": outlets,
        "snippet": result[:200]
    }


def scan_breaking_general(topic: str) -> dict:
    """General breaking-news sweep."""
    query = f'{topic} breaking news today'
    result = _gsk(query)
    hits = bool(re.search(re.escape(topic.split()[0].lower()), result.lower()))
    return {
        "source": "breaking_general",
        "query": query,
        "raw": result[:600],
        "hit": hits,
        "snippet": result[:200]
    }


# ─────────────────────────────────────────────
#  Sentiment helpers
# ─────────────────────────────────────────────

BULLISH_WORDS  = ['confirmed', 'likely', 'probable', 'expected', 'imminent',
                  'soon', 'will', 'positive', 'increase', 'rise', 'win',
                  'victory', 'success', 'advance', 'breakthrough', 'record']
BEARISH_WORDS  = ['unlikely', 'impossible', 'denied', 'cancelled', 'failed',
                  'no chance', 'not going', 'never', 'decrease', 'lose',
                  'delayed', 'halt', 'retreat', 'collapse', 'abandon']

def _sentiment(text: str) -> tuple:
    """Return (bull_score, bear_score)."""
    t = text.lower()
    bull = sum(1 for w in BULLISH_WORDS if w in t)
    bear = sum(1 for w in BEARISH_WORDS if w in t)
    return bull, bear


# ─────────────────────────────────────────────
#  Core: multi-source scan for a single topic
# ─────────────────────────────────────────────

def scan_all_sources(topic: str, verbose: bool = True) -> dict:
    """
    Scan semua sumber berita untuk satu topik.
    Return:
      {
        'topic': str,
        'sources': [list of source dicts],
        'confirming_sources': int,   # number of sources with hit=True
        'confidence': int,           # 0-100
        'bull_score': int,
        'bear_score': int,
        'sentiment': 'bullish'|'bearish'|'neutral',
        'summary': str
      }
    """
    if verbose:
        ts = datetime.now().strftime('%H:%M:%S')
        print(f"\n[{ts}] 🔍 MEGA_NEWS scanning: '{topic}'")
        print("  Sources: Google News | Twitter | Reddit | BBC/Reuters/AP | Breaking")

    sources = []
    scanners = [
        scan_google_news,
        scan_twitter,
        scan_reddit,
        scan_bbc_reuters_ap,
        scan_breaking_general,
    ]

    for scanner in scanners:
        try:
            result = scanner(topic)
            sources.append(result)
            if verbose:
                icon = "✅" if result["hit"] else "⬜"
                print(f"  {icon} [{result['source']:20s}] hit={result['hit']}")
        except Exception as e:
            sources.append({"source": scanner.__name__, "hit": False, "error": str(e)})
        time.sleep(2)   # rate-limit gsk

    # Aggregate
    confirming = sum(1 for s in sources if s.get("hit"))

    # Gather all raw text for sentiment analysis
    combined_text = " ".join(s.get("raw", "") for s in sources)
    bull, bear = _sentiment(combined_text)

    # Confidence scoring:
    #   - Base: (confirming / total_sources) × 60   → max 60 pts
    #   - Sentiment delta bonus: up to 20 pts
    #   - Outlet count bonus from bbc_reuters_ap: up to 20 pts
    base_score = (confirming / len(sources)) * 60
    sentiment_delta = min(abs(bull - bear) * 4, 20)
    outlet_source = next((s for s in sources if s.get("source") == "bbc_reuters_ap"), {})
    outlet_bonus  = min(outlet_source.get("outlet_count", 0) * 7, 20)
    confidence = int(min(base_score + sentiment_delta + outlet_bonus, 100))

    if bull > bear:
        sentiment = "bullish"
    elif bear > bull:
        sentiment = "bearish"
    else:
        sentiment = "neutral"

    summary = (
        f"{confirming}/{len(sources)} sources confirm '{topic}'. "
        f"Sentiment: {sentiment} (bull={bull}, bear={bear}). "
        f"Confidence: {confidence}%"
    )

    if verbose:
        print(f"  📊 Confirming: {confirming}/{len(sources)} | "
              f"Sentiment: {sentiment} | Confidence: {confidence}%")

    return {
        "topic": topic,
        "sources": sources,
        "confirming_sources": confirming,
        "confidence": confidence,
        "bull_score": bull,
        "bear_score": bear,
        "sentiment": sentiment,
        "summary": summary,
        "timestamp": datetime.now().isoformat()
    }


# ─────────────────────────────────────────────
#  Market-level intelligence gate
# ─────────────────────────────────────────────

MIN_SOURCES_REQUIRED = 3   # minimal 3 sumber harus konfirmasi
MIN_CONFIDENCE       = 55  # threshold sebelum execute order

def should_trade(market_question: str,
                 recommendation: str,
                 min_confidence: int = MIN_CONFIDENCE,
                 verbose: bool = True) -> dict:
    """
    Gunakan mega_news untuk menentukan apakah order layak dieksekusi.

    Args:
        market_question: pertanyaan market Polymarket
        recommendation:  'YES' atau 'NO' dari AI analysis
        min_confidence:  threshold confidence untuk execute (default 55)

    Returns:
        {
            'execute': bool,
            'confidence': int,
            'reasoning': str,
            'news_data': dict   (full scan result)
        }
    """
    # Buat topic query dari market question
    # Ambil frasa paling informatif (50 char pertama)
    topic = market_question[:60].strip()

    if verbose:
        print(f"\n{'─'*60}")
        print(f"🧠 MEGA_NEWS gate: '{topic[:50]}'")
        print(f"   Recommendation: {recommendation} | Min confidence: {min_confidence}%")

    news = scan_all_sources(topic, verbose=verbose)

    # Cek apakah cukup sumber mengonfirmasi
    enough_sources = news["confirming_sources"] >= MIN_SOURCES_REQUIRED

    # Alignment: apakah sentimen sesuai dengan rekomendasi?
    if recommendation == "YES":
        aligned = news["sentiment"] in ("bullish", "neutral")
    else:  # NO
        aligned = news["sentiment"] in ("bearish", "neutral")

    # Pinalti: kalau sentimen berlawanan, kurangi confidence
    effective_conf = news["confidence"]
    if not aligned:
        effective_conf = int(effective_conf * 0.6)

    execute = effective_conf >= min_confidence and enough_sources

    if recommendation == "YES":
        direction_note = f"Sentiment={news['sentiment']} ({'aligned' if aligned else 'MISALIGNED'})"
    else:
        direction_note = f"Sentiment={news['sentiment']} ({'aligned' if aligned else 'MISALIGNED'})"

    if execute:
        reasoning = (
            f"✅ EXECUTE: {news['confirming_sources']}/{len(news['sources'])} sources confirm. "
            f"{direction_note}. Effective confidence: {effective_conf}% (>= {min_confidence}%). "
            f"{news['summary']}"
        )
    else:
        reason_parts = []
        if not enough_sources:
            reason_parts.append(
                f"only {news['confirming_sources']}/{len(news['sources'])} sources "
                f"(need {MIN_SOURCES_REQUIRED})"
            )
        if effective_conf < min_confidence:
            reason_parts.append(
                f"confidence {effective_conf}% < threshold {min_confidence}%"
            )
        if not aligned:
            reason_parts.append(
                f"sentiment {news['sentiment']} misaligned with {recommendation}"
            )
        reasoning = (
            f"⏭️  SKIP: {'; '.join(reason_parts)}. {news['summary']}"
        )

    if verbose:
        print(f"  → {reasoning[:100]}")

    return {
        "execute": execute,
        "confidence": effective_conf,
        "reasoning": reasoning,
        "news_data": news
    }


# ─────────────────────────────────────────────
#  Standalone test
# ─────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("  MEGA NEWS - Multi-Source Intelligence Engine")
    print("=" * 60)

    test_topic = "Will the US use military force against Iran in 2026?"
    result = should_trade(test_topic, "YES")

    print(f"\n{'='*60}")
    print(f"DECISION: {'EXECUTE ✅' if result['execute'] else 'SKIP ⏭️ '}")
    print(f"Confidence: {result['confidence']}%")
    print(f"Reasoning: {result['reasoning']}")
