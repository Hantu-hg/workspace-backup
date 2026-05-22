"""
Polymarket CLOB Order Book Analysis
Analisis tekanan beli/jual tersembunyi dari order book
"""
import subprocess, json, requests

CLOB_BASE = "https://clob.polymarket.com"

def get_orderbook_signal(token_id, current_price):
    """
    Analisis order book untuk deteksi tekanan tersembunyi.
    Return: {'signal': 'BUY'|'SELL'|'NEUTRAL', 'confidence_adj': int, 'reason': str}
    """
    if not token_id:
        return {'signal': 'NEUTRAL', 'confidence_adj': 0, 'reason': 'no_token'}

    try:
        # Fetch order book
        r = requests.get(f"{CLOB_BASE}/book?token_id={token_id}", timeout=6)
        book = r.json()

        bids = book.get('bids', [])  # [{'price': '0.55', 'size': '100'}, ...]
        asks = book.get('asks', [])

        if not bids and not asks:
            return {'signal': 'NEUTRAL', 'confidence_adj': 0, 'reason': 'empty_book'}

        # Hitung total volume bids vs asks
        bid_vol = sum(float(b.get('size', 0)) for b in bids[:10])
        ask_vol = sum(float(a.get('size', 0)) for a in asks[:10])
        total_vol = bid_vol + ask_vol

        if total_vol < 10:
            return {'signal': 'NEUTRAL', 'confidence_adj': 0, 'reason': 'low_liquidity'}

        bid_ratio = bid_vol / total_vol

        # Spread analysis
        best_bid = float(bids[0]['price']) if bids else 0
        best_ask = float(asks[0]['price']) if asks else 1
        spread = best_ask - best_bid

        # Anomaly: banyak bid tapi harga tidak naik (potential manipulation)
        price_pressure_up = bid_ratio > 0.65
        price_pressure_down = bid_ratio < 0.35
        tight_spread = spread < 0.03

        if price_pressure_up and tight_spread:
            return {'signal': 'BUY', 'confidence_adj': +10, 'reason': f'strong_bid_pressure bid_ratio={bid_ratio:.2f}'}
        elif price_pressure_down and tight_spread:
            return {'signal': 'SELL', 'confidence_adj': -10, 'reason': f'strong_ask_pressure bid_ratio={bid_ratio:.2f}'}
        elif price_pressure_up:
            return {'signal': 'BUY', 'confidence_adj': +5, 'reason': f'moderate_bid_pressure bid_ratio={bid_ratio:.2f}'}
        elif price_pressure_down:
            return {'signal': 'SELL', 'confidence_adj': -5, 'reason': f'moderate_ask_pressure bid_ratio={bid_ratio:.2f}'}
        else:
            return {'signal': 'NEUTRAL', 'confidence_adj': 0, 'reason': f'balanced bid_ratio={bid_ratio:.2f}'}

    except Exception as e:
        return {'signal': 'NEUTRAL', 'confidence_adj': 0, 'reason': f'error:{e}'}
