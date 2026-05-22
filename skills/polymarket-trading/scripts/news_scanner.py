"""
News Scanner - Scan berita dari berbagai sumber untuk inform Polymarket trading
Integrates dengan bot utama untuk signal trading berbasis berita
"""
import subprocess, json, time, re
from datetime import datetime

# Keywords untuk setiap kategori market Polymarket
TOPICS = {
    "iran_war": {
        "keywords": ["iran", "us forces iran", "middle east war", "hormuz", "tehran strike", "khamenei"],
        "markets": ["US forces enter Iran", "Iran ceasefire", "Kharg Island", "Hormuz"],
        "signal": "YES"  # berita perang = YES lebih mungkin
    },
    "crypto": {
        "keywords": ["bitcoin", "btc price", "ethereum", "crypto crash", "sec crypto"],
        "markets": ["BTC", "ETH", "crypto"],
        "signal": "DEPENDS"
    },
    "politics_us": {
        "keywords": ["trump", "biden", "election", "congress", "white house"],
        "markets": ["US election", "Trump", "president"],
        "signal": "DEPENDS"
    },
    "sports": {
        "keywords": ["nba", "ncaa", "world cup", "fifa", "champions league"],
        "markets": ["NBA", "NCAA", "World Cup", "FIFA"],
        "signal": "DEPENDS"
    },
    "china_taiwan": {
        "keywords": ["china taiwan", "taiwan invasion", "pla military", "taiwan strait"],
        "markets": ["China invades Taiwan", "GTA VI"],
        "signal": "YES"
    }
}

def gsk_search(query, n=5):
    """Cari berita via gsk search"""
    try:
        r = subprocess.run(
            ['gsk', 'search', query],
            capture_output=True, text=True, timeout=30
        )
        return r.stdout
    except Exception as e:
        return f"Error: {e}"

def extract_sentiment(text, topic_keywords):
    """Analisis sederhana sentimen berita"""
    text_lower = text.lower()
    
    positive_words = ['escalat', 'attack', 'strike', 'war', 'invad', 'conflict', 'crisis', 'tension']
    negative_words = ['peace', 'ceasefire', 'deal', 'agreement', 'withdraw', 'calm', 'resolv']
    
    pos_score = sum(1 for w in positive_words if w in text_lower)
    neg_score = sum(1 for w in negative_words if w in text_lower)
    keyword_hits = sum(1 for k in topic_keywords if k.lower() in text_lower)
    
    return {
        'pos_score': pos_score,
        'neg_score': neg_score,
        'keyword_hits': keyword_hits,
        'relevant': keyword_hits >= 2
    }

def scan_all_news():
    """Scan berita untuk semua topic penting"""
    results = {}
    
    print(f"\n{'='*60}")
    print(f"NEWS SCAN - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*60}")
    
    for topic, config in TOPICS.items():
        query = ' OR '.join(config['keywords'][:3])
        print(f"\n📰 Scanning: {topic.upper()}")
        print(f"   Query: {query}")
        
        news = gsk_search(query, n=5)
        sentiment = extract_sentiment(news, config['keywords'])
        
        results[topic] = {
            'news': news[:500],  # first 500 chars
            'sentiment': sentiment,
            'markets': config['markets'],
            'default_signal': config['signal']
        }
        
        if sentiment['relevant']:
            print(f"   ⚡ RELEVANT! Keyword hits: {sentiment['keyword_hits']}")
            print(f"   📊 Pos/Neg score: {sentiment['pos_score']}/{sentiment['neg_score']}")
        else:
            print(f"   ✓ Low relevance (hits: {sentiment['keyword_hits']})")
        
        time.sleep(2)  # rate limit
    
    return results

def get_trading_signals(news_results, active_markets):
    """
    Cocokkan berita dengan pasar Polymarket yang aktif
    Return list of (token_id, side, confidence, reason)
    """
    signals = []
    
    for market in active_markets:
        question = market.get('question', '').lower()
        tokens = market.get('tokens', [])
        
        for topic, result in news_results.items():
            # Cek apakah market match dengan topic
            topic_markets = [m.lower() for m in result['markets']]
            match = any(tm in question for tm in topic_markets)
            
            if not match:
                continue
                
            sentiment = result['sentiment']
            if not sentiment['relevant']:
                continue
            
            # Tentukan signal
            for tok in tokens:
                outcome = tok.get('outcome', '').lower()
                price = float(tok.get('price', 0.5))
                
                if sentiment['pos_score'] > sentiment['neg_score']:
                    # Berita mendukung YES
                    if outcome == 'yes' and price < 0.7:
                        signals.append({
                            'token_id': tok['token_id'],
                            'side': 'BUY',
                            'price': price,
                            'confidence': min(sentiment['keyword_hits'] * 20, 80),
                            'reason': f"News supports YES for: {market['question'][:40]}",
                            'topic': topic
                        })
                else:
                    # Berita mendukung NO
                    if outcome == 'no' and price < 0.7:
                        signals.append({
                            'token_id': tok['token_id'],
                            'side': 'BUY',
                            'price': price,
                            'confidence': min(sentiment['keyword_hits'] * 20, 80),
                            'reason': f"News supports NO for: {market['question'][:40]}",
                            'topic': topic
                        })
    
    # Sort by confidence
    signals.sort(key=lambda x: x['confidence'], reverse=True)
    return signals

def print_signals(signals):
    if not signals:
        print("\n⚪ No strong signals found")
        return
    
    print(f"\n🎯 TRADING SIGNALS ({len(signals)} found):")
    print("-" * 50)
    for i, sig in enumerate(signals[:5], 1):
        print(f"{i}. {sig['reason']}")
        print(f"   Side: {sig['side']} | Price: {sig['price']:.2f} | Confidence: {sig['confidence']}%")
        print(f"   Topic: {sig['topic']}")

if __name__ == "__main__":
    print("Starting News Scanner for Polymarket...")
    
    # Scan berita
    news = scan_all_news()
    
    # Ambil markets aktif untuk crosscheck
    import urllib3
    urllib3.disable_warnings()
    
    r = subprocess.run([
        'curl', '-s', '--max-time', '10',
        '--proxy', 'http://lumi-a9k10uy84qlc_area-JP:S5z8XbAl8jtFKiZv@as.lumiproxy.io:5888',
        '-k', 'https://clob.polymarket.com/sampling-markets?limit=50'
    ], capture_output=True, text=True, timeout=15)
    
    try:
        markets = json.loads(r.stdout).get('data', [])
        signals = get_trading_signals(news, markets)
        print_signals(signals)
    except:
        print("Could not fetch markets for signal matching")
    
    print(f"\n✅ News scan complete!")
