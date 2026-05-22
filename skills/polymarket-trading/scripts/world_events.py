"""
WORLD EVENTS - Trending World News → Hot Polymarket Markets
Scan top trending world news, match ke Polymarket markets yang relevan,
return list market paling hot berdasarkan berita.
"""
import subprocess, json, time, re, os
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()

PROXY_URL = (
    f'http://{os.getenv("PROXY_USER")}:{os.getenv("PROXY_PASS")}'
    f'@{os.getenv("PROXY_HOST")}:{os.getenv("PROXY_PORT")}'
)

# ──────────────────────────────────────────────────
#  Trending news topic list (refreshed every run)
# ──────────────────────────────────────────────────

TRENDING_QUERIES = [
    "top world news breaking 2026",
    "geopolitics war conflict today 2026",
    "US politics Trump White House today",
    "China Taiwan military latest",
    "Iran nuclear deal war latest",
    "Middle East breaking news today",
    "Bitcoin cryptocurrency news today",
    "US election politics 2026",
    "Ukraine Russia war 2026",
    "NATO military news today",
    "World Cup 2026 latest",
    "NBA playoffs championship 2026",
    "Federal Reserve interest rate 2026",
    "AI technology breakthrough 2026",
    "Climate disaster extreme weather 2026",
]

# Keyword → Polymarket topic mapping
TOPIC_MAP = [
    {
        "keywords": ["iran", "khamenei", "tehran", "hormuz", "irgc", "nuclear iran"],
        "polymarket_tags": ["Iran", "US forces", "nuclear", "Middle East"],
        "label": "🇮🇷 Iran / Middle East"
    },
    {
        "keywords": ["taiwan", "pla", "china military", "taiwan strait", "xi jinping taiwan"],
        "polymarket_tags": ["Taiwan", "China invades", "PLA"],
        "label": "🇨🇳 China / Taiwan"
    },
    {
        "keywords": ["trump", "white house", "executive order", "maga", "republican"],
        "polymarket_tags": ["Trump", "US election", "president", "Republican"],
        "label": "🇺🇸 US Politics / Trump"
    },
    {
        "keywords": ["ukraine", "russia", "zelensky", "putin", "nato"],
        "polymarket_tags": ["Ukraine", "Russia", "NATO", "ceasefire"],
        "label": "🇺🇦 Ukraine / Russia"
    },
    {
        "keywords": ["bitcoin", "btc", "ethereum", "crypto", "sec crypto", "coinbase"],
        "polymarket_tags": ["Bitcoin", "BTC", "ETH", "crypto"],
        "label": "₿ Crypto Markets"
    },
    {
        "keywords": ["nba", "finals", "championship", "basketball"],
        "polymarket_tags": ["NBA", "championship", "Finals"],
        "label": "🏀 NBA"
    },
    {
        "keywords": ["world cup", "fifa", "football", "soccer 2026"],
        "polymarket_tags": ["World Cup", "FIFA", "soccer"],
        "label": "⚽ World Cup 2026"
    },
    {
        "keywords": ["federal reserve", "interest rate", "fed rate", "inflation"],
        "polymarket_tags": ["Fed rate", "interest rate", "Federal Reserve"],
        "label": "🏦 Federal Reserve"
    },
    {
        "keywords": ["ai", "openai", "gpt", "anthropic", "gemini", "agi"],
        "polymarket_tags": ["AI", "OpenAI", "AGI"],
        "label": "🤖 AI / Tech"
    },
    {
        "keywords": ["north korea", "kim jong", "missile", "dprk"],
        "polymarket_tags": ["North Korea", "Kim Jong", "DPRK"],
        "label": "🇰🇵 North Korea"
    },
]


def _gsk(query: str) -> str:
    try:
        r = subprocess.run(
            ['gsk', 'search', query],
            capture_output=True, text=True, timeout=30
        )
        return r.stdout or ""
    except Exception as e:
        return f"[error: {e}]"


def fetch_polymarket_markets(limit: int = 50) -> list:
    """Fetch active Polymarket markets sorted by 24h volume."""
    url = (
        f"https://gamma-api.polymarket.com/markets"
        f"?active=true&closed=false&limit={limit}&order=volume24hr&ascending=false"
    )
    r = subprocess.run(
        ['curl', '-s', '--max-time', '12', '--proxy', PROXY_URL, '-k', url],
        capture_output=True, text=True, timeout=15
    )
    try:
        return json.loads(r.stdout)
    except:
        return []


def _match_topic(text: str) -> list:
    """Return list of matching topic labels for given text."""
    text_lower = text.lower()
    matched = []
    for topic in TOPIC_MAP:
        if any(kw in text_lower for kw in topic["keywords"]):
            matched.append(topic)
    return matched


def scan_trending_news() -> list:
    """
    Scan trending world news, return list of trending topic dicts.
    Each dict: { label, news_text, hit_count, keywords_found }
    """
    print(f"\n{'='*60}")
    print(f"  🌍 WORLD EVENTS - Trending News Scanner")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*60}")

    topic_scores: dict = {}

    for query in TRENDING_QUERIES:
        news_text = _gsk(query)
        if not news_text or len(news_text) < 50:
            continue

        matches = _match_topic(news_text)
        for topic in matches:
            label = topic["label"]
            if label not in topic_scores:
                topic_scores[label] = {
                    "label": label,
                    "polymarket_tags": topic["polymarket_tags"],
                    "keywords": topic["keywords"],
                    "hit_count": 0,
                    "news_snippets": [],
                    "keywords_found": set(),
                }
            entry = topic_scores[label]
            entry["hit_count"] += 1
            # Find which keywords matched
            found = [kw for kw in topic["keywords"] if kw in news_text.lower()]
            entry["keywords_found"].update(found)
            entry["news_snippets"].append(news_text[:200])

        time.sleep(2)  # rate-limit

    # Convert sets to lists for serialisation
    for v in topic_scores.values():
        v["keywords_found"] = list(v["keywords_found"])

    trending = sorted(topic_scores.values(), key=lambda x: x["hit_count"], reverse=True)

    print(f"\n📊 Trending topics ({len(trending)} detected):")
    for i, t in enumerate(trending[:8], 1):
        print(f"  {i}. {t['label']} — mentions: {t['hit_count']}")

    return trending


def match_trending_to_markets(trending: list, markets: list) -> list:
    """
    Match trending topics to Polymarket markets.
    Return sorted list: { market, trend_label, relevance_score, volume24h }
    """
    hot_markets = []

    for market in markets:
        question = market.get("question", "").lower()
        volume   = float(market.get("volume24hr", 0) or 0)
        prices   = market.get("outcomePrices", ["0.5", "0.5"])

        try:
            yes_price = float(prices[0])
            no_price  = float(prices[1])
        except:
            yes_price, no_price = 0.5, 0.5

        # Skip extreme markets (likely already resolved)
        if yes_price < 0.05 or yes_price > 0.95:
            continue

        best_score = 0
        best_label = ""

        for trend in trending:
            # Check polymarket_tags against question
            tag_matches = sum(
                1 for tag in trend["polymarket_tags"]
                if tag.lower() in question
            )
            # Check keywords_found against question
            kw_matches  = sum(
                1 for kw in trend.get("keywords_found", [])
                if kw in question
            )
            score = (tag_matches * 3) + (kw_matches * 2) + trend["hit_count"]

            if score > best_score:
                best_score = score
                best_label = trend["label"]

        if best_score >= 3:
            hot_markets.append({
                "question":       market.get("question", ""),
                "slug":           market.get("slug", ""),
                "yes_price":      yes_price,
                "no_price":       no_price,
                "volume24h":      volume,
                "trend_label":    best_label,
                "relevance_score": best_score,
            })

    # Sort: relevance first, then volume
    hot_markets.sort(key=lambda x: (x["relevance_score"], x["volume24h"]), reverse=True)
    return hot_markets


def get_hot_markets(limit: int = 10) -> list:
    """
    Main entry point.
    Return list of dicts for the hottest Polymarket markets based on trending news.
    """
    trending = scan_trending_news()
    if not trending:
        print("⚠️  No trending topics detected.")
        return []

    print("\n🔗 Fetching Polymarket markets...")
    markets = fetch_polymarket_markets(limit=50)
    if not markets:
        print("⚠️  Could not fetch Polymarket markets.")
        return []

    hot = match_trending_to_markets(trending, markets)

    print(f"\n🔥 HOT MARKETS based on world news ({len(hot)} found):")
    for i, m in enumerate(hot[:limit], 1):
        print(f"  {i}. [{m['trend_label']}] {m['question'][:60]}")
        print(f"     YES: {m['yes_price']:.2f} | Vol24h: ${m['volume24h']:,.0f} | Score: {m['relevance_score']}")

    return hot[:limit]


if __name__ == "__main__":
    hot = get_hot_markets()
    print(f"\n✅ World Events scan complete — {len(hot)} hot markets identified.")
