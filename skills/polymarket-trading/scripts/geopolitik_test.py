"""
GEOPOLITIK TEST - Test semua market geopolitik yang ada
========================================================
Test geopolitik_brain.py dengan market Iran terbaru.
"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from geopolitik_brain import (
    analyze_geopolitik,
    detect_event_type,
    get_geopolitik_context,
    get_wikipedia_url_for_event,
)

# ── Market Data ───────────────────────────────────────────────

markets = [
    {
        "question": "US forces enter Iran by April 30?",
        "yes_price": 0.56,
        "no_price": 0.44,
        "one_day_change": 0.02,
        "one_week_change": 0.05,
        "liquidity": 250_000,
        "days_left": 27,
    },
    {
        "question": "US x Iran ceasefire by April 30?",
        "yes_price": 0.35,
        "no_price": 0.65,
        "one_day_change": -0.01,
        "one_week_change": -0.03,
        "liquidity": 180_000,
        "days_left": 27,
    },
    {
        "question": "Will the Iranian regime fall by April 30?",
        "yes_price": 0.03,
        "no_price": 0.97,
        "one_day_change": 0.00,
        "one_week_change": -0.01,
        "liquidity": 120_000,
        "days_left": 27,
    },
]

# ── Test Functions ────────────────────────────────────────────

def print_separator(char='=', width=70):
    print(char * width)

def test_event_type_detection():
    """Test deteksi event type."""
    print_separator()
    print("TEST 1: Event Type Detection")
    print_separator()
    test_cases = [
        ("US forces enter Iran by April 30?", "WAR_ESCALATION"),
        ("US x Iran ceasefire by April 30?", "CEASEFIRE"),
        ("Will the Iranian regime fall by April 30?", "REGIME_CHANGE"),
        ("Will US impose new sanctions on Iran?", "SANCTIONS"),
        ("Will Iran and US reach diplomatic agreement?", "DIPLOMACY"),
    ]
    passed = 0
    for q, expected in test_cases:
        detected = detect_event_type(q)
        status = "✅" if detected == expected else "⚠️ "
        if detected == expected:
            passed += 1
        print(f"  {status} '{q[:50]}...' → {detected}")
    print(f"\n  Result: {passed}/{len(test_cases)} passed")
    return passed == len(test_cases)


def test_wiki_url_detection():
    """Test Wikipedia URL selection."""
    print_separator()
    print("TEST 2: Wikipedia URL Detection")
    print_separator()
    test_cases = [
        ("US forces enter Iran by April 30?", "2026_Iran_war"),
        ("Will Russia and Ukraine ceasefire?", "Russian_invasion_of_Ukraine"),
        ("Will China invade Taiwan?", "Taiwan_Strait"),
        ("Will Hamas agree to ceasefire?", "Israel%E2%80%93Hamas"),
    ]
    for q, expected_fragment in test_cases:
        url = get_wikipedia_url_for_event(q)
        has_match = url and expected_fragment in url if url else False
        status = "✅" if has_match else "⚠️ "
        print(f"  {status} '{q[:45]}...'")
        print(f"      URL: {url}")


def test_context_fetch(market):
    """Test context fetching untuk satu market."""
    q = market['question']
    print(f"\n  📌 Market: {q}")
    print(f"     Prices: YES={market['yes_price']:.2f} NO={market['no_price']:.2f}")
    print(f"     Days left: {market['days_left']} | Liquidity: ${market['liquidity']:,}")

    print("\n  🔍 Fetching geopolitik context...")
    t0 = time.time()
    ctx = get_geopolitik_context(q)
    elapsed = time.time() - t0

    print(f"  ⏱️  Time: {elapsed:.1f}s")
    print(f"  🌍 Event Type: {ctx['event_type']}")
    print(f"  📚 Wiki URL: {ctx.get('wiki_url', 'N/A')}")

    wiki_sum = ctx.get('wiki_summary', '')
    if wiki_sum:
        print(f"  📖 Wiki Summary ({len(wiki_sum)} chars): {wiki_sum[:200]}...")
    else:
        print(f"  📖 Wiki Summary: (empty)")

    poly_ctx = ctx.get('poly_context', '')
    if poly_ctx:
        print(f"  📋 Poly Context ({len(poly_ctx)} chars): {poly_ctx[:150]}...")
    else:
        print(f"  📋 Poly Context: (empty)")

    news = ctx.get('news_snippets', '')
    if news:
        print(f"  📰 News ({len(news)} chars): {news[:200]}...")
    else:
        print(f"  📰 News: (empty)")


def test_full_analysis(market):
    """Test full analisis untuk satu market."""
    q = market['question']
    print(f"\n  📌 Analyzing: {q}")
    print(f"     YES={market['yes_price']:.2f} NO={market['no_price']:.2f} | "
          f"Days={market['days_left']} Liq=${market['liquidity']:,}")

    t0 = time.time()
    result = analyze_geopolitik(
        question=q,
        yes_price=market['yes_price'],
        no_price=market['no_price'],
        one_day_change=market.get('one_day_change'),
        one_week_change=market.get('one_week_change'),
        liquidity_num=market.get('liquidity', 0),
        days_left=market.get('days_left', 30),
    )
    elapsed = time.time() - t0

    # Display result
    rec   = result.get('rec', '?')
    conf  = result.get('conf', 0)
    prob  = result.get('ai_prob', 0)
    edge  = result.get('edge', 0)
    score = result.get('score', 0)
    etype = result.get('event_type', '?')
    sigs  = result.get('key_signals', [])
    reason= result.get('reason', '')
    srcs  = result.get('sources_with_signal', 0)

    # Color indicators
    rec_icon = {'YES': '🟢', 'NO': '🔴', 'SKIP': '⚫'}.get(rec, '❓')

    print(f"\n  {rec_icon} RECOMMENDATION: {rec}")
    print(f"  📊 Confidence: {conf}% | AI Prob: {prob:.0%} | Edge: {edge:+.2f}")
    print(f"  🏆 Score: {score}/100 | Sources: {srcs}/3 | Time: {elapsed:.1f}s")
    print(f"  🌍 Event Type: {etype}")
    if result.get('kelly_size'):
        print(f"  💰 Kelly Size: ${result['kelly_size']:.2f}")
    print(f"  📝 Reason: {reason[:200]}")
    if sigs:
        print(f"  🔑 Key Signals:")
        for sig in sigs[:5]:
            print(f"       - {sig}")

    return result


def test_smart_analyzer_routing():
    """Test bahwa smart_analyzer.py routing dengan benar ke geopolitik_brain."""
    print_separator()
    print("TEST 4: smart_analyzer.py Routing Check")
    print_separator()
    try:
        from smart_analyzer import analyze_smart, _is_geopolitik_topic, _GEO_BRAIN_AVAILABLE
        print(f"  📦 Geo Brain Available: {_GEO_BRAIN_AVAILABLE}")

        test_questions = [
            ("US forces enter Iran by April 30?", True),
            ("Will San Antonio Spurs win NBA Finals?", False),
            ("Will Bitcoin reach $100k by December?", False),
            ("Will Iran ceasefire by April 30?", True),
            ("Ukraine Russia war end in 2026?", True),
        ]
        all_ok = True
        for q, expected_geo in test_questions:
            is_geo = _is_geopolitik_topic(q)
            ok = is_geo == expected_geo
            status = "✅" if ok else "❌"
            if not ok:
                all_ok = False
            print(f"  {status} Geo={is_geo} (expected {expected_geo}): '{q[:55]}'")

        print(f"\n  Result: {'All routing correct ✅' if all_ok else 'Some routing errors ❌'}")
        return all_ok
    except ImportError as e:
        print(f"  ❌ Import error: {e}")
        return False


# ── Main Test Runner ─────────────────────────────────────────

def main():
    print("\n" + "🌍" * 35)
    print("  GEOPOLITIK BRAIN - FULL TEST SUITE")
    print("  Polymarket Bot - Iran / Geopolitics Markets")
    print("🌍" * 35)
    print(f"\n  Testing {len(markets)} markets:")
    for m in markets:
        print(f"   • {m['question'][:60]}")

    # ── Test 1: Event Type Detection ─────────────────────────
    print()
    test_event_type_detection()

    # ── Test 2: Wikipedia URL Detection ──────────────────────
    print()
    test_wiki_url_detection()

    # ── Test 3: Context Fetch ─────────────────────────────────
    print()
    print_separator()
    print("TEST 3: Geopolitik Context Fetch")
    print_separator()
    for market in markets:
        test_context_fetch(market)

    # ── Test 4: Routing Check ─────────────────────────────────
    print()
    test_smart_analyzer_routing()

    # ── Test 5: Full Analysis ─────────────────────────────────
    print()
    print_separator()
    print("TEST 5: Full Geopolitik Analysis")
    print_separator()

    results = []
    for market in markets:
        result = test_full_analysis(market)
        results.append({
            'question': market['question'],
            'yes_price': market['yes_price'],
            'result': result,
        })

    # ── Final Summary ─────────────────────────────────────────
    print()
    print_separator('=', 70)
    print("📊 FINAL SUMMARY")
    print_separator('=', 70)
    print(f"{'Market':<45} {'REC':>5} {'AI%':>6} {'Edge':>7} {'Score':>6} {'Type':<18}")
    print("-" * 70)
    for item in results:
        q   = item['question'][:43]
        r   = item['result']
        rec   = r.get('rec', '?')
        prob  = r.get('ai_prob', 0)
        edge  = r.get('edge', 0)
        score = r.get('score', 0)
        etype = r.get('event_type', '?')[:18]
        mkt   = item['yes_price']

        rec_icon = {'YES': '🟢 YES', 'NO': '🔴 NO ', 'SKIP': '⚫ SKP'}.get(rec, '❓ ???')
        print(f"  {q:<43} {rec_icon} {prob:>5.0%} {edge:>+7.2f} {score:>5}/100 {etype}")

    print()
    total_yes  = sum(1 for i in results if i['result'].get('rec') == 'YES')
    total_no   = sum(1 for i in results if i['result'].get('rec') == 'NO')
    total_skip = sum(1 for i in results if i['result'].get('rec') == 'SKIP')
    print(f"  Orders: {total_yes} YES, {total_no} NO, {total_skip} SKIP")
    print()
    print("  ✅ Geopolitik Brain test selesai!")
    print_separator('=', 70)


if __name__ == "__main__":
    main()
