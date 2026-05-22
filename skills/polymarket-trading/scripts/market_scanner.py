"""
Market Scanner - Scan & filter Polymarket markets untuk peluang trading
"""
import requests
import json
from config import CLOB_HOST, GAMMA_HOST

def get_active_markets(limit=50, min_volume=10000):
    """Ambil market yang aktif dengan volume minimum"""
    try:
        url = f"{GAMMA_HOST}/markets"
        params = {
            "active": "true",
            "closed": "false",
            "limit": limit,
            "order": "volume24hr",
            "ascending": "false"
        }
        resp = requests.get(url, params=params, timeout=10)
        markets = resp.json()
        
        # Filter by volume
        filtered = []
        for m in markets:
            vol = float(m.get("volume24hr", 0) or 0)
            if vol >= min_volume:
                filtered.append(m)
        return filtered
    except Exception as e:
        print(f"[Scanner] Error fetching markets: {e}")
        return []

def get_market_orderbook(token_id):
    """Ambil orderbook untuk token tertentu"""
    try:
        url = f"{CLOB_HOST}/book"
        params = {"token_id": token_id}
        resp = requests.get(url, params=params, timeout=10)
        return resp.json()
    except Exception as e:
        print(f"[Scanner] Error fetching orderbook: {e}")
        return None

def analyze_market(market):
    """Analisis market untuk potensi edge"""
    slug = market.get("slug", "")
    question = market.get("question", "")
    outcomes = market.get("outcomes", [])
    prices = market.get("outcomePrices", [])
    
    try:
        prices = [float(p) for p in prices]
    except:
        return None
    
    if len(prices) != 2:
        return None
    
    # Cek apakah harga wajar (tidak terlalu ekstrem)
    yes_price = prices[0]
    no_price = prices[1]
    
    # Implied probability
    total = yes_price + no_price
    
    # Edge detection: jika total jauh dari 1.0, ada mispricing
    edge = abs(1.0 - total)
    
    return {
        "slug": slug,
        "question": question[:80],
        "yes_price": yes_price,
        "no_price": no_price,
        "total_implied": total,
        "edge": edge,
        "volume24hr": market.get("volume24hr", 0),
        "outcomes": outcomes,
    }

def scan_for_opportunities(min_edge=0.02, top_n=10):
    """Scan semua market dan temukan peluang terbaik"""
    print("[Scanner] Fetching active markets...")
    markets = get_active_markets(limit=100, min_volume=5000)
    print(f"[Scanner] Found {len(markets)} markets with sufficient volume")
    
    opportunities = []
    for m in markets:
        analysis = analyze_market(m)
        if analysis and analysis["edge"] >= min_edge:
            opportunities.append(analysis)
    
    # Sort by edge descending
    opportunities.sort(key=lambda x: x["edge"], reverse=True)
    
    return opportunities[:top_n]

if __name__ == "__main__":
    opps = scan_for_opportunities(min_edge=0.01)
    print(f"\n{'='*60}")
    print(f"TOP OPPORTUNITIES")
    print(f"{'='*60}")
    for i, opp in enumerate(opps, 1):
        print(f"\n{i}. {opp['question']}")
        print(f"   YES: {opp['yes_price']:.3f} | NO: {opp['no_price']:.3f}")
        print(f"   Total Implied: {opp['total_implied']:.4f} | Edge: {opp['edge']:.4f}")
        print(f"   Volume 24h: ${float(opp['volume24hr'] or 0):,.0f}")
