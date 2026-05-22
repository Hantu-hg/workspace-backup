"""
Polymarket Auto Bot - Full Production Version
Proxy: Lumiproxy JP (persistent, no session needed)
"""
import time, subprocess, json, urllib3, httpx, os
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()
urllib3.disable_warnings()

PROXY_URL    = f'http://{os.getenv("PROXY_USER")}:{os.getenv("PROXY_PASS")}@{os.getenv("PROXY_HOST")}:{os.getenv("PROXY_PORT")}'
PROXY_WALLET = '0x2755CA84807BAeDFb1D3E4839B04E6b7cC93A0F2'
ORDER_SIZE   = 5.0
MAX_ORDERS   = 2       # max simultaneous positions
SCAN_SLEEP   = 120     # detik antara scan (2 menit)

import py_clob_client.http_helpers.helpers as helpers
from py_clob_client.client import ClobClient
from py_clob_client.constants import POLYGON
from py_clob_client.clob_types import ApiCreds, OrderArgs, OrderType, BalanceAllowanceParams, AssetType
import config

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)

def init_client():
    transport = httpx.HTTPTransport(proxy=PROXY_URL, verify=False, retries=3)
    helpers._http_client = httpx.Client(transport=transport, verify=False, timeout=20.0)
    creds = ApiCreds(api_key=config.API_KEY, api_secret=config.API_SECRET, api_passphrase=config.API_PASSPHRASE)
    return ClobClient(host=config.CLOB_HOST, key=config.PRIVATE_KEY, chain_id=POLYGON,
                      creds=creds, signature_type=2, funder=PROXY_WALLET)

def get_balance(client):
    bal = client.get_balance_allowance(BalanceAllowanceParams(asset_type=AssetType.COLLATERAL, signature_type=2))
    return int(bal['balance']) / 10**6

def get_markets():
    r = subprocess.run(['curl','-s','--max-time','12','--proxy',PROXY_URL,'-k',
        'https://clob.polymarket.com/sampling-markets?limit=100'],
        capture_output=True, text=True, timeout=15)
    return json.loads(r.stdout).get('data', [])

def get_open_orders(client):
    try:
        orders = client.get_orders()
        return orders if isinstance(orders, list) else []
    except:
        return []

def find_opportunity(markets, open_token_ids):
    for m in markets:
        if not m.get('accepting_orders'): continue
        for tok in m.get('tokens', []):
            p = float(tok['price'])
            if 0.35 <= p <= 0.65 and tok['token_id'] not in open_token_ids:
                return m, tok, p
    return None, None, None

def place_order(client, token_id, price, size):
    client._tick_size_cache = {token_id: 0.01}
    signed = client.create_order(OrderArgs(token_id=token_id, price=price, size=size, side='BUY'))
    return client.post_order(signed, OrderType.GTC)

def main():
    log("=" * 55)
    log("  POLYMARKET AUTO BOT - LUMIPROXY JP")
    log(f"  Proxy  : {PROXY_URL[:45]}...")
    log(f"  Wallet : {PROXY_WALLET}")
    log(f"  Size   : ${ORDER_SIZE} per order")
    log(f"  Max    : {MAX_ORDERS} positions")
    log("=" * 55)

    client = init_client()
    log("Client initialized ✅")

    cycle = 0
    while True:
        cycle += 1
        log(f"\n--- Cycle {cycle} ---")

        try:
            # Balance check
            balance = get_balance(client)
            log(f"Balance: ${balance:.2f} USDC")

            if balance < ORDER_SIZE:
                log("⚠️  Balance too low, waiting...")
                time.sleep(SCAN_SLEEP)
                continue

            # Open orders check
            open_orders = get_open_orders(client)
            open_token_ids = {o.get('asset_id','') for o in open_orders}
            log(f"Open orders: {len(open_orders)}/{MAX_ORDERS}")

            if len(open_orders) >= MAX_ORDERS:
                log("Max positions reached, waiting...")
                time.sleep(SCAN_SLEEP)
                continue

            # Scan markets
            log("Scanning markets...")
            markets = get_markets()
            log(f"Found {len(markets)} markets")

            m, tok, p = find_opportunity(markets, open_token_ids)
            if not m:
                log("No opportunity found")
                time.sleep(SCAN_SLEEP)
                continue

            # Place order
            price = round(p - 0.01, 2)
            log(f"📊 {m['question'][:50]}")
            log(f"   BUY {tok['outcome']} @ {price} size=${ORDER_SIZE}")

            result = place_order(client, tok['token_id'], price, ORDER_SIZE)
            if result.get('success'):
                log(f"✅ ORDER PLACED! ID: {result['orderID'][:25]}...")
            else:
                log(f"❌ Order failed: {result}")

        except KeyboardInterrupt:
            log("\n🛑 Bot stopped.")
            break
        except Exception as e:
            log(f"❌ Error: {e}")
            # Re-init client on error
            try:
                client = init_client()
            except:
                pass

        log(f"💤 Sleeping {SCAN_SLEEP}s...")
        time.sleep(SCAN_SLEEP)

if __name__ == "__main__":
    main()
