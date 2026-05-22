"""
Polymarket Auto Trading Bot
- Auto-rotate Blurpath JP sessions
- Market scanner untuk cari peluang terbaik
- Risk management built-in
"""
import time, random, string, subprocess, json, urllib3, httpx, os, sys
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()
urllib3.disable_warnings()

# ============================================================
# CONFIG
# ============================================================
PROXY_WALLET  = '0x2755CA84807BAeDFb1D3E4839B04E6b7cC93A0F2'
BLURPATH_USER = 'hantu-zone-resi-region-JP-st--city--session'
BLURPATH_PASS = 'Jembtu12'
BLURPATH_HOST = 'blurpath.net'
BLURPATH_PORT = '15127'
SESSION_TIME  = 120   # menit

ORDER_SIZE    = 5.0   # USDC per order
MIN_PRICE     = 0.30  # min probability (30%)
MAX_PRICE     = 0.70  # max probability (70%)
MAX_POSITIONS = 3     # max open positions
SCAN_INTERVAL = 60    # detik antara scan
TICK_SIZE     = 0.01  # default tick size

import py_clob_client.http_helpers.helpers as helpers
from py_clob_client.client import ClobClient
from py_clob_client.constants import POLYGON
from py_clob_client.clob_types import ApiCreds, OrderArgs, OrderType, BalanceAllowanceParams, AssetType
import config

# ============================================================
# SESSION MANAGEMENT
# ============================================================
_current_proxy = None
_session_created = 0
_client = None

def gen_session_id(length=4):
    return ''.join(random.choices(string.ascii_letters, k=length))

def get_proxy_url():
    sess = gen_session_id()
    user = f"{BLURPATH_USER}-{sess}-sessionTime-{SESSION_TIME}"
    return f"http://{user}:{BLURPATH_PASS}@{BLURPATH_HOST}:{BLURPATH_PORT}"

def make_client(proxy_url):
    transport = httpx.HTTPTransport(proxy=proxy_url, verify=False, retries=2)
    helpers._http_client = httpx.Client(transport=transport, verify=False, timeout=20.0)
    creds = ApiCreds(api_key=config.API_KEY, api_secret=config.API_SECRET, api_passphrase=config.API_PASSPHRASE)
    client = ClobClient(
        host=config.CLOB_HOST,
        key=config.PRIVATE_KEY,
        chain_id=POLYGON,
        creds=creds,
        signature_type=2,
        funder=PROXY_WALLET
    )
    return client

def refresh_client():
    global _current_proxy, _session_created, _client
    _current_proxy = get_proxy_url()
    _session_created = time.time()
    _client = make_client(_current_proxy)
    log(f"Session refreshed: ...{_current_proxy[50:80]}...")
    return _client

def get_client():
    global _client, _session_created
    # Refresh setiap 100 menit (sebelum 120 menit habis)
    if _client is None or (time.time() - _session_created) > 6000:
        return refresh_client()
    return _client

# ============================================================
# UTILS
# ============================================================
def log(msg):
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {msg}")

def curl_get(url, proxy_url=None):
    """GET via curl (lebih reliable untuk market data)"""
    proxy = proxy_url or _current_proxy
    cmd = ['curl', '-s', '--max-time', '12', '--proxy', proxy, '-k', url]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
    try:
        return json.loads(r.stdout)
    except:
        return None

# ============================================================
# MARKET SCANNER
# ============================================================
def get_balance():
    try:
        client = get_client()
        bal = client.get_balance_allowance(BalanceAllowanceParams(asset_type=AssetType.COLLATERAL, signature_type=2))
        return int(bal['balance']) / 10**6
    except Exception as e:
        log(f"Balance error: {e}")
        return 0.0

def scan_markets():
    """Scan markets dan return peluang terbaik"""
    data = curl_get('https://clob.polymarket.com/sampling-markets?limit=100')
    if not data:
        log("Failed to fetch markets")
        return []

    opportunities = []
    for m in data.get('data', []):
        if not m.get('accepting_orders') or not m.get('enable_order_book'):
            continue
        for tok in m.get('tokens', []):
            p = float(tok['price'])
            if MIN_PRICE <= p <= MAX_PRICE:
                opportunities.append({
                    'question': m['question'][:60],
                    'token_id': tok['token_id'],
                    'outcome': tok['outcome'],
                    'price': p,
                    'min_size': m.get('minimum_order_size', 5),
                })

    # Sort by closest ke 0.5 (most uncertain = most interesting)
    opportunities.sort(key=lambda x: abs(x['price'] - 0.5))
    return opportunities[:10]

# ============================================================
# ORDER MANAGEMENT
# ============================================================
open_positions = {}  # token_id -> order_id

def place_order(token_id, price, size, side='BUY'):
    """Place order dengan auto-retry"""
    for attempt in range(3):
        try:
            client = get_client()
            # Pre-cache tick size
            client._tick_size_cache = {token_id: TICK_SIZE}
            order_args = OrderArgs(token_id=token_id, price=price, size=size, side=side)
            signed = client.create_order(order_args)
            result = client.post_order(signed, OrderType.GTC)
            if result.get('success'):
                return result
            else:
                log(f"Order failed: {result}")
                if attempt < 2:
                    refresh_client()
                    time.sleep(2)
        except Exception as e:
            log(f"Order error (attempt {attempt+1}): {str(e)[:80]}")
            if attempt < 2:
                refresh_client()
                time.sleep(3)
    return None

def get_open_orders():
    try:
        client = get_client()
        orders = client.get_orders()
        return orders if isinstance(orders, list) else []
    except:
        return []

# ============================================================
# MAIN BOT LOOP
# ============================================================
def run():
    log("=" * 50)
    log("POLYMARKET AUTO BOT STARTING")
    log(f"Wallet : {PROXY_WALLET}")
    log(f"Order  : ${ORDER_SIZE} per trade")
    log(f"Scan   : every {SCAN_INTERVAL}s")
    log("=" * 50)

    # Init session
    refresh_client()
    time.sleep(2)

    cycle = 0
    while True:
        cycle += 1
        log(f"\n--- Cycle {cycle} ---")

        try:
            # Cek balance
            balance = get_balance()
            log(f"Balance: ${balance:.2f} USDC")

            if balance < ORDER_SIZE:
                log(f"Balance too low (${balance:.2f}), waiting...")
                time.sleep(SCAN_INTERVAL)
                continue

            # Cek open positions
            open_orders = get_open_orders()
            n_open = len(open_orders)
            log(f"Open orders: {n_open}/{MAX_POSITIONS}")

            if n_open >= MAX_POSITIONS:
                log("Max positions reached, waiting...")
                time.sleep(SCAN_INTERVAL)
                continue

            # Scan markets
            log("Scanning markets...")
            opps = scan_markets()
            log(f"Found {len(opps)} opportunities")

            if not opps:
                time.sleep(SCAN_INTERVAL)
                continue

            # Ambil peluang terbaik yang belum diorder
            open_token_ids = {o.get('asset_id', '') for o in open_orders}
            for opp in opps:
                if opp['token_id'] in open_token_ids:
                    continue

                price = round(opp['price'] - 0.01, 2)  # limit order sedikit di bawah market
                size = max(ORDER_SIZE, opp['min_size'])

                log(f"Ordering: {opp['question']}")
                log(f"  {opp['outcome']} @ {price} size=${size}")

                result = place_order(opp['token_id'], price, size)
                if result and result.get('success'):
                    log(f"  ✅ Order placed! ID: {result['orderID'][:20]}...")
                    open_positions[opp['token_id']] = result['orderID']
                    break
                else:
                    log(f"  ❌ Order failed, trying next...")

        except KeyboardInterrupt:
            log("\nBot stopped by user.")
            break
        except Exception as e:
            log(f"Cycle error: {e}")

        log(f"Sleeping {SCAN_INTERVAL}s...")
        time.sleep(SCAN_INTERVAL)

if __name__ == "__main__":
    run()
