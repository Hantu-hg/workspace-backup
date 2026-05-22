"""
POSITION MANAGER - Auto close, price momentum, expiry checker, anti-duplicate
Fitur #1 #2 #3 #4 #7 dalam satu module
"""
import subprocess, json, time, os, urllib3, httpx
from datetime import datetime, timedelta
from dotenv import load_dotenv
load_dotenv()
urllib3.disable_warnings()

import py_clob_client.http_helpers.helpers as helpers
from py_clob_client.client import ClobClient
from py_clob_client.constants import POLYGON
from py_clob_client.clob_types import ApiCreds
import config

PROXY_URL    = f'http://{os.getenv("PROXY_USER")}:{os.getenv("PROXY_PASS")}@{os.getenv("PROXY_HOST")}:{os.getenv("PROXY_PORT")}'
PROXY_WALLET = '0x2755CA84807BAeDFb1D3E4839B04E6b7cC93A0F2'

# ── Settings ──
AUTO_CLOSE_HOURS    = 72     # cancel order yang tidak fill > 72 jam (#1)
MOMENTUM_WINDOW     = 3      # cek 3 harga terakhir untuk momentum (#2)
MIN_EXPIRY_DAYS     = 3      # skip market expire < 3 hari (#7)
MAX_POSITIONS       = 3      # expand dari 2 → 3 (#13)
STOP_LOSS_PCT       = 0.50   # cancel kalau harga drop 50% dari entry
MIN_PRICE_KEEP      = 0.04   # cancel kalau prob < 4%

# Anti-duplicate: track token_id yang sudah diorder session ini
_ordered_this_session = set()


def _make_client():
    from order_engine import make_client
    return make_client()


def _curl(url: str) -> dict:
    r = subprocess.run(
        ['curl', '-s', '--max-time', '8', '--proxy', PROXY_URL, '-k', url],
        capture_output=True, text=True, timeout=10
    )
    try:
        return json.loads(r.stdout)
    except:
        return {}


# ─────────────────────────────────────────
#  #1 AUTO CLOSE - stale order cleanup
# ─────────────────────────────────────────

def auto_close_stale(client, orders: list, notify_fn=None) -> list:
    """
    Cancel order yang sudah > AUTO_CLOSE_HOURS dan tidak fill.
    Return list order_id yang di-cancel.
    """
    cancelled = []
    now = datetime.now()

    for order in orders:
        oid   = order.get('id', '')
        price = float(order.get('price', 0))
        size_original = float(order.get('original_size', order.get('size', 1)))
        size_matched  = float(order.get('size_matched', 0))
        fill_pct = size_matched / size_original if size_original > 0 else 0

        # Parse created_at
        created_raw = order.get('created_at', '')
        age_hours = 0
        try:
            if isinstance(created_raw, (int, float)):
                ts = int(created_raw)
                # Polymarket created_at adalah UNIX seconds (bukan ms)
                if ts > 1e12:  # kalau lebih dari 1 triliun → milliseconds
                    ts = ts / 1000
                order_time = datetime.fromtimestamp(ts)
            else:
                order_time = datetime.fromisoformat(str(created_raw).replace('Z', ''))
            age_hours = (now - order_time).total_seconds() / 3600
        except:
            pass

        reasons = []
        token_id = order.get('asset_id', '')

        # Cek stale
        if age_hours > AUTO_CLOSE_HOURS and fill_pct < 0.1:
            reasons.append(f"stale {age_hours:.1f}h unfilled")

        # Cek stop loss via current price
        if token_id:
            data = _curl(f"https://clob.polymarket.com/last-trade-price?token_id={token_id}")
            curr = float(data.get('price', price))
            if curr < MIN_PRICE_KEEP:
                reasons.append(f"prob collapsed ({curr:.3f})")
            elif price > 0 and curr < price * (1 - STOP_LOSS_PCT):
                reasons.append(f"stop-loss hit {curr:.3f}<{price*(1-STOP_LOSS_PCT):.3f}")

        if reasons:
            try:
                client.cancel(oid)
                cancelled.append(oid)
                reason_str = ', '.join(reasons)
                print(f"  🛡️  Cancelled {oid[:20]}... [{reason_str}]")
                if notify_fn:
                    notify_fn(f"🛡️ **AUTO CLOSE**\nOrder `{oid[:20]}...`\nReason: {reason_str}")
            except Exception as e:
                print(f"  ❌ Cancel failed {oid[:20]}: {e}")

    return cancelled


# ─────────────────────────────────────────
#  #2 PRICE MOMENTUM DETECTOR
# ─────────────────────────────────────────

def get_price_momentum(token_id: str) -> dict:
    """
    Cek apakah harga sedang trending naik / turun.
    Pakai last-trade-price + orderbook mid.
    Return: {direction: 'up'|'down'|'flat', strength: 0-1, current: float}
    """
    # Last trade price
    data = _curl(f"https://clob.polymarket.com/last-trade-price?token_id={token_id}")
    last = float(data.get('price', 0))

    # Orderbook bid/ask
    book = _curl(f"https://clob.polymarket.com/book?token_id={token_id}")
    bids = book.get('bids', [])
    asks = book.get('asks', [])

    best_bid = float(bids[0]['price']) if bids else last
    best_ask = float(asks[0]['price']) if asks else last
    mid = (best_bid + best_ask) / 2 if (best_bid and best_ask) else last

    spread = best_ask - best_bid if best_ask and best_bid else 0.05

    # Momentum: kalau last trade > mid = buying pressure (up)
    #           kalau last trade < mid = selling pressure (down)
    if last == 0:
        return {'direction': 'flat', 'strength': 0, 'current': mid,
                'bid': best_bid, 'ask': best_ask, 'spread': spread}

    diff = (last - mid) / mid if mid > 0 else 0
    strength = min(abs(diff) * 10, 1.0)

    if diff > 0.02:
        direction = 'up'
    elif diff < -0.02:
        direction = 'down'
    else:
        direction = 'flat'

    return {
        'direction': direction,
        'strength':  round(strength, 3),
        'current':   last,
        'bid':       best_bid,
        'ask':       best_ask,
        'spread':    round(spread, 4),
        'mid':       round(mid, 4)
    }


def momentum_score_bonus(token_id: str, side: str) -> int:
    """
    Return confidence bonus (+/-) berdasarkan momentum.
    side = 'YES' atau 'NO'
    """
    mom = get_price_momentum(token_id)
    direction = mom['direction']
    strength  = mom['strength']

    # Beli YES saat momentum UP = bagus (+bonus)
    # Beli YES saat momentum DOWN = risiko (-penalty)
    if side == 'YES':
        if direction == 'up':
            return int(strength * 15)   # +0 to +15
        elif direction == 'down':
            return -int(strength * 10)  # -0 to -10
    else:  # NO
        if direction == 'down':
            return int(strength * 15)
        elif direction == 'up':
            return -int(strength * 10)
    return 0


# ─────────────────────────────────────────
#  #3 EVENT CALENDAR CHECKER
# ─────────────────────────────────────────

def days_until_expiry(end_date_str: str) -> float:
    """Parse end_date dan return hari sampai expiry."""
    if not end_date_str:
        return 999
    try:
        # Format: "2026-04-30" atau "2026-04-30T00:00:00Z"
        clean = end_date_str.replace('Z', '').split('T')[0]
        end = datetime.strptime(clean, '%Y-%m-%d')
        return max((end - datetime.now()).days, 0)
    except:
        return 999


def check_expiry_safe(end_date_str: str, min_days: int = MIN_EXPIRY_DAYS) -> bool:
    """Return True kalau market masih aman (belum mau expire)."""
    days = days_until_expiry(end_date_str)
    return days >= min_days


# ─────────────────────────────────────────
#  #4 ANTI-DUPLICATE
# ─────────────────────────────────────────

def is_duplicate(token_id: str, open_orders: list) -> bool:
    """
    Return True kalau token_id sudah ada di open orders ATAU
    sudah diorder session ini.
    """
    if token_id in _ordered_this_session:
        return True
    open_ids = {o.get('asset_id', '') for o in open_orders}
    return token_id in open_ids


def mark_ordered(token_id: str):
    """Tandai token_id sudah diorder session ini."""
    _ordered_this_session.add(token_id)


# ─────────────────────────────────────────
#  #8 ODDS MOVEMENT TRACKER (smart money)
# ─────────────────────────────────────────

_price_history: dict = {}   # token_id → [price1, price2, ...]

def track_price(token_id: str) -> dict:
    """
    Track pergerakan harga dari waktu ke waktu.
    Deteksi big move (smart money masuk).
    Return: {big_move: bool, direction: str, pct_change: float}
    """
    data = _curl(f"https://clob.polymarket.com/last-trade-price?token_id={token_id}")
    current = float(data.get('price', 0))

    if token_id not in _price_history:
        _price_history[token_id] = []

    history = _price_history[token_id]
    history.append({'price': current, 'time': datetime.now().isoformat()})

    # Keep only last 10
    _price_history[token_id] = history[-10:]

    if len(history) < 2:
        return {'big_move': False, 'direction': 'flat', 'pct_change': 0, 'current': current}

    oldest = history[0]['price']
    if oldest == 0:
        return {'big_move': False, 'direction': 'flat', 'pct_change': 0, 'current': current}

    pct_change = (current - oldest) / oldest

    big_move  = abs(pct_change) > 0.10   # >10% perubahan = smart money
    direction = 'up' if pct_change > 0 else 'down'

    return {
        'big_move':   big_move,
        'direction':  direction,
        'pct_change': round(pct_change, 4),
        'current':    current,
        'oldest':     oldest
    }


# ─────────────────────────────────────────
#  #9 CONSENSUS SCORE
# ─────────────────────────────────────────

def consensus_boost(question: str, recommendation: str) -> int:
    """
    Jalankan 3 query berbeda tentang market ini.
    Kalau 2/3 agree → boost confidence +20.
    Kalau 3/3 agree → boost confidence +35.
    """
    queries = [
        f"{question} latest news prediction 2026",
        f"Will {question[:50]} happen odds analysis",
        f"site:reddit.com {question[:40]} prediction"
    ]

    votes = {'YES': 0, 'NO': 0, 'SKIP': 0}

    bullish_w = ['likely', 'probable', 'will happen', 'confirmed', 'expected',
                 'imminent', 'positive', 'yes', 'win', 'success']
    bearish_w = ['unlikely', 'impossible', 'will not', 'denied', 'no chance',
                 'cancelled', 'lose', 'fail', 'doubt', 'no']

    for q in queries:
        try:
            r = subprocess.run(['gsk', 'search', q],
                capture_output=True, text=True, timeout=25)
            text = r.stdout.lower()
            bull = sum(1 for w in bullish_w if w in text)
            bear = sum(1 for w in bearish_w if w in text)
            if bull > bear + 1:
                votes['YES'] += 1
            elif bear > bull + 1:
                votes['NO'] += 1
            else:
                votes['SKIP'] += 1
            time.sleep(2)
        except:
            votes['SKIP'] += 1

    agree = votes.get(recommendation, 0)
    if agree == 3:
        return 35   # 3/3 unanimous
    elif agree == 2:
        return 20   # 2/3 agree
    else:
        return 0


# ─────────────────────────────────────────
#  #10 NEGATIVE NEWS FILTER
# ─────────────────────────────────────────

COUNTER_SIGNAL_WORDS = {
    'YES': ['cancelled', 'denied', 'impossible', 'failed', 'retreat',
            'called off', 'halt', 'abandoned', 'reversed', 'no deal'],
    'NO':  ['confirmed', 'signed', 'approved', 'launched', 'started',
            'imminent', 'certain', 'definite', 'official', 'announced']
}

def has_counter_signal(question: str, recommendation: str) -> bool:
    """
    Scan berita untuk sinyal yang berlawanan dengan rekomendasi.
    Return True kalau ada counter-signal kuat → block order.
    """
    query = f"{question[:60]} 2026 latest update"
    try:
        r = subprocess.run(['gsk', 'search', query],
            capture_output=True, text=True, timeout=25)
        text = r.stdout.lower()

        counter_words = COUNTER_SIGNAL_WORDS.get(recommendation, [])
        hits = sum(1 for w in counter_words if w in text)

        # Kalau > 3 counter-signal words → block
        return hits >= 3
    except:
        return False


# ─────────────────────────────────────────
#  Full pre-order check (gabungan semua)
# ─────────────────────────────────────────

def full_position_check(
    token_id: str,
    question: str,
    recommendation: str,
    end_date: str,
    open_orders: list,
    base_confidence: int,
    verbose: bool = True
) -> dict:
    """
    Jalankan semua checks sebelum order:
    - Anti-duplicate
    - Expiry check
    - Momentum bonus
    - Odds movement
    - Negative news filter

    Return: {
        ok: bool,
        confidence: int,   (adjusted)
        reason: str,
        momentum: dict,
        odds_move: dict
    }
    """
    if verbose:
        print(f"\n  🔬 Position Check: {question[:50]}")

    # #4 Anti-duplicate
    if is_duplicate(token_id, open_orders):
        return {'ok': False, 'confidence': 0, 'reason': 'Duplicate — already have position'}

    # #7 Expiry check
    days = days_until_expiry(end_date)
    if days < MIN_EXPIRY_DAYS:
        return {'ok': False, 'confidence': 0,
                'reason': f'Expiry too soon ({days} days)'}

    adj_conf = base_confidence

    # #2 Momentum bonus
    mom_bonus = momentum_score_bonus(token_id, recommendation)
    adj_conf += mom_bonus
    if verbose:
        print(f"    Momentum bonus: {mom_bonus:+d}%")

    # #8 Odds movement (smart money)
    odds_move = track_price(token_id)
    if odds_move['big_move']:
        if odds_move['direction'] == 'up' and recommendation == 'YES':
            adj_conf += 10
            if verbose:
                print(f"    Smart money UP +10% (pct={odds_move['pct_change']:.1%})")
        elif odds_move['direction'] == 'down' and recommendation == 'NO':
            adj_conf += 10
        else:
            adj_conf -= 8
            if verbose:
                print(f"    Smart money AGAINST -{8}%")

    # #10 Negative news filter
    counter = has_counter_signal(question, recommendation)
    if counter:
        return {'ok': False, 'confidence': adj_conf,
                'reason': f'Counter-signal detected for {recommendation}',
                'momentum': odds_move}

    adj_conf = max(0, min(adj_conf, 100))
    if verbose:
        print(f"    Final confidence: {base_confidence} → {adj_conf}%")
        print(f"    Expiry: {days} days | Momentum: {odds_move['direction']}")

    return {
        'ok':         True,
        'confidence': adj_conf,
        'reason':     'All checks passed. Expiry={}d momentum={}'.format(days, odds_move['direction']),
        'momentum':   odds_move,
        'odds_move':  odds_move
    }
