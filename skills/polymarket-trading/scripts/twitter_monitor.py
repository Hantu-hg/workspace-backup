"""
Twitter/X Monitor - Breaking news tracker untuk Polymarket edge
Scan tweet dari akun berita terpercaya dan influencer
"""
import subprocess, json, time, re
from datetime import datetime

# Akun Twitter penting untuk tiap kategori
TWITTER_ACCOUNTS = {
    "breaking_news": [
        "BreakingNews", "Reuters", "AP", "BBCBreaking", 
        "CNNbrk", "nytimes", "washingtonpost"
    ],
    "geopolitics": [
        "ReutersWorld", "APWorldwide", "BBCWorld",
        "Middle_East_Eye", "AJEnglish"
    ],
    "iran_war": [
        "IraniansOFC", "PersianLeague", "IranIntl_En"
    ],
    "crypto": [
        "coindesk", "CoinTelegraph", "Cointelegraph",
        "BitcoinMagazine"
    ],
    "sports": [
        "NBA", "ESPNNBA", "NCAA", "FIFAWorldCup"
    ],
    "politics": [
        "realDonaldTrump", "WhiteHouse", "POTUS",
        "SpeakerJohnson", "HouseGOP"
    ]
}

# Keywords yang trigger trading signal
SIGNAL_KEYWORDS = {
    "iran_escalate": {
        "words": ["iran attack", "us strike iran", "bomb iran", "war iran",
                  "iran nuclear", "hormuz closed", "tehran", "khamenei killed"],
        "market_signal": "US forces enter Iran → BUY YES",
        "confidence_boost": 30
    },
    "iran_peace": {
        "words": ["iran deal", "iran ceasefire", "iran talks", "nuclear agreement",
                  "iran withdraw", "peace iran"],
        "market_signal": "US x Iran ceasefire → BUY YES",
        "confidence_boost": 25
    },
    "china_taiwan": {
        "words": ["china taiwan", "pla military", "taiwan invasion", "taiwan strait",
                  "xi jinping taiwan", "taiwan blockade"],
        "market_signal": "China invades Taiwan → BUY YES",
        "confidence_boost": 35
    },
    "trump_action": {
        "words": ["trump signs", "trump announces", "executive order", "trump declares",
                  "white house confirms"],
        "market_signal": "Check Trump-related markets",
        "confidence_boost": 20
    },
    "crypto_crash": {
        "words": ["bitcoin crash", "crypto crash", "btc dumps", "crypto ban",
                  "sec crypto", "exchange hack"],
        "market_signal": "Crypto down markets → BUY NO on price targets",
        "confidence_boost": 20
    },
    "crypto_pump": {
        "words": ["bitcoin ath", "btc record", "crypto rally", "bitcoin etf",
                  "institutional buy"],
        "market_signal": "Crypto up markets → BUY YES on price targets",
        "confidence_boost": 20
    }
}

def search_twitter(query, max_results=10):
    """Search Twitter/X via gsk"""
    try:
        r = subprocess.run(
            ['gsk', 'search', f'site:twitter.com OR site:x.com {query}'],
            capture_output=True, text=True, timeout=25
        )
        return r.stdout
    except Exception as e:
        return ""

def search_breaking_news(query, max_results=5):
    """Search berita breaking langsung"""
    try:
        r = subprocess.run(
            ['gsk', 'search', f'{query} breaking news latest 2026'],
            capture_output=True, text=True, timeout=25
        )
        return r.stdout
    except:
        return ""

def detect_signals(text):
    """Deteksi signal trading dari text berita/tweet"""
    text_lower = text.lower()
    signals = []
    
    for signal_name, config in SIGNAL_KEYWORDS.items():
        hits = [w for w in config['words'] if w in text_lower]
        if len(hits) >= 1:
            signals.append({
                'signal': signal_name,
                'market_action': config['market_signal'],
                'confidence_boost': config['confidence_boost'],
                'trigger_words': hits,
                'strength': len(hits)
            })
    
    return sorted(signals, key=lambda x: x['strength'], reverse=True)

def scan_all_topics():
    """Scan semua topik penting"""
    all_signals = []
    
    topics_to_scan = [
        ("Iran US war 2026", "iran_war"),
        ("China Taiwan military 2026", "china_taiwan"),
        ("Trump executive order 2026", "trump_action"),
        ("Bitcoin price crash pump 2026", "crypto"),
        ("Middle East breaking news today", "geopolitics"),
        ("World Cup 2026 result", "sports"),
    ]
    
    print(f"\n{'='*55}")
    print(f"🐦 TWITTER/NEWS SCAN - {datetime.now().strftime('%H:%M:%S')}")
    print(f"{'='*55}")
    
    for query, category in topics_to_scan:
        print(f"\n📡 Scanning: {category.upper()}")
        
        # Search news
        news = search_breaking_news(query, max_results=5)
        
        if not news:
            print(f"   ⚪ No results")
            continue
        
        # Detect signals
        signals = detect_signals(news)
        
        if signals:
            for sig in signals:
                print(f"   ⚡ SIGNAL: {sig['signal']}")
                print(f"      Action: {sig['market_action']}")
                print(f"      Boost:  +{sig['confidence_boost']}%")
                print(f"      Words:  {', '.join(sig['trigger_words'])}")
                all_signals.append({
                    'category': category,
                    'query': query,
                    **sig,
                    'timestamp': datetime.now().isoformat()
                })
        else:
            print(f"   ✓ No strong signals")
        
        time.sleep(3)  # rate limit gsk
    
    return all_signals

def get_top_signals(signals, min_strength=1):
    """Filter dan rank signals terbaik"""
    filtered = [s for s in signals if s['strength'] >= min_strength]
    return sorted(filtered, key=lambda x: x['confidence_boost'], reverse=True)

if __name__ == "__main__":
    print("🐦 Twitter/News Monitor untuk Polymarket")
    signals = scan_all_topics()
    
    top = get_top_signals(signals)
    if top:
        print(f"\n🎯 TOP SIGNALS ({len(top)}):")
        for s in top:
            print(f"  [{s['confidence_boost']:+d}%] {s['market_action']}")
    else:
        print("\n⚪ No actionable signals found")
