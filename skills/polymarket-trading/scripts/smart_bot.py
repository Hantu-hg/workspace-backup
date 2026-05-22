"""
Polymarket Smart Bot - News-Informed Auto Trader
Gabungan: market scanner + news analysis + auto trading
"""
import time, subprocess, json, urllib3, httpx, os
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()
urllib3.disable_warnings()

PROXY_URL    = f'http://{os.getenv("PROXY_USER")}:{os.getenv("PROXY_PASS")}@{os.getenv("PROXY_HOST")}:{os.getenv("PROXY_PORT")}'
PROXY_WALLET = '0x2755CA84807BAeDFb1D3E4839B04E6b7cC93A0F2'
ORDER_SIZE   = 5.0
MAX_ORDERS   = 2
NEWS_INTERVAL = 300   # scan berita tiap 5 menit
TRADE_INTERVAL = 120  # cek order tiap 2 menit
MIN_CONFIDENCE = 40   # min confidence % untuk news-based trade

import py_clob_client.http_helpers.helpers as helpers
from py_clob_client.client import ClobClient
from py_clob_client.constants import POLYGON
from py_clob_client.clob_types import ApiCreds, OrderArgs, OrderType, BalanceAllowanceParams, AssetType
import config
from news_scanner import scan_all_news, get_trading_signals, TOPICS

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

def place_order(client, token_id, price, size):
    client._tick_size_cache = {token_id: 0.01}
    signed = client.create_order(OrderArgs(token_id=token_id, price=price, size=size, side='BUY'))
    return client.post_order(signed, OrderType.GTC)

def find_best_opportunity(markets, open_token_ids, news_signals=None):
    """
    Priority:
    1. News-backed signal dengan confidence tinggi
    2. Market dengan price mendekati 0.5 (paling uncertain)
    """
    # Prioritas 1: News signals
    if news_signals:
        for sig in news_signals:
            if sig['confidence'] >= MIN_CONFIDENCE and sig['token_id'] not in open_token_ids:
                # Verifikasi token masih ada di market
                for m in markets:
                    for tok in m.get('tokens', []):
                        if tok['token_id'] == sig['token_id']:
                            log(f"📰 News signal: {sig['reason']}")
                            log(f"   Confidence: {sig['confidence']}%")
                            return m, tok, float(tok['price'])
    
    # Prioritas 2: Most uncertain market (price dekat 0.5)
    best = None
    best_score = 999
    for m in markets:
        if not m.get('accepting_orders'): continue
        for tok in m.get('tokens', []):
            p = float(tok['price'])
            if 0.35 <= p <= 0.65 and tok['token_id'] not in open_token_ids:
                score = abs(p - 0.5)
                if score < best_score:
                    best_score = score
                    best = (m, tok, p)
    
    return best if best else (None, None, None)

def main():
    log("=" * 60)
    log("  POLYMARKET SMART BOT - NEWS-INFORMED TRADER")
    log(f"  Proxy   : Lumiproxy JP")
    log(f"  Wallet  : {PROXY_WALLET[:20]}...")
    log(f"  Size    : ${ORDER_SIZE} per order | Max: {MAX_ORDERS}")
    log(f"  News    : scan every {NEWS_INTERVAL//60} min")
    log(f"  Min conf: {MIN_CONFIDENCE}%")
    log("=" * 60)

    client = init_client()
    log("✅ Client initialized")

    news_results = None
    last_news_scan = 0
    cycle = 0

    while True:
        cycle += 1
        log(f"\n{'─'*40}")
        log(f"Cycle {cycle}")

        try:
            # ── NEWS SCAN (tiap 5 menit) ──
            now = time.time()
            if now - last_news_scan > NEWS_INTERVAL:
                log("📰 Running news scan...")
                try:
                    news_results = scan_all_news()
                    last_news_scan = now
                    log("✅ News scan complete")
                except Exception as e:
                    log(f"⚠️  News scan error: {e}")

            # ── BALANCE ──
            balance = get_balance(client)
            log(f"💰 Balance: ${balance:.2f}")

            if balance < ORDER_SIZE:
                log("⚠️  Insufficient balance")
                time.sleep(TRADE_INTERVAL)
                continue

            # ── OPEN ORDERS ──
            open_orders = get_open_orders(client)
            open_token_ids = {o.get('asset_id','') for o in open_orders}
            log(f"📋 Open: {len(open_orders)}/{MAX_ORDERS}")

            if len(open_orders) >= MAX_ORDERS:
                log("Max positions, waiting...")
                time.sleep(TRADE_INTERVAL)
                continue

            # ── MARKETS ──
            log("🔍 Scanning markets...")
            markets = get_markets()
            
            # ── GET SIGNALS ──
            news_signals = []
            if news_results:
                news_signals = get_trading_signals(news_results, markets)
                if news_signals:
                    log(f"📡 {len(news_signals)} news signals available")

            # ── FIND OPPORTUNITY ──
            m, tok, p = find_best_opportunity(markets, open_token_ids, news_signals)

            if not m:
                log("No opportunity found")
                time.sleep(TRADE_INTERVAL)
                continue

            # ── PLACE ORDER ──
            price = round(p - 0.01, 2)
            log(f"🎯 {m['question'][:50]}")
            log(f"   BUY {tok['outcome']} @ {price} size=${ORDER_SIZE}")

            result = place_order(client, tok['token_id'], price, ORDER_SIZE)
            if result.get('success'):
                log(f"✅ ORDER PLACED! {result['orderID'][:25]}...")
            else:
                log(f"❌ Failed: {result}")

        except KeyboardInterrupt:
            log("🛑 Bot stopped.")
            break
        except Exception as e:
            log(f"❌ Error: {e}")
            try:
                client = init_client()
            except:
                pass

        log(f"💤 Next cycle in {TRADE_INTERVAL}s")
        time.sleep(TRADE_INTERVAL)

if __name__ == "__main__":
    main()
