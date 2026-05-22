"""
ORDER ENGINE - Robust order placement untuk Polymarket
Fixes:
  - outcomePrices adalah string JSON, bukan list → parse dulu
  - clobTokenIds sama, harus di-parse dulu
  - get_tick_size pakai cache manual, bukan API call
  - Retry logic SSL error
"""
import os, subprocess, json, time, urllib3, httpx
urllib3.disable_warnings()
from dotenv import load_dotenv
load_dotenv()

import py_clob_client.http_helpers.helpers as helpers
from py_clob_client.client import ClobClient
from py_clob_client.constants import POLYGON
from py_clob_client.clob_types import ApiCreds, OrderArgs, OrderType, BalanceAllowanceParams, AssetType
import config

PROXY_WALLET = '0x2755CA84807BAeDFb1D3E4839B04E6b7cC93A0F2'
PROXY_URL    = f'http://{os.getenv("PROXY_USER")}:{os.getenv("PROXY_PASS")}@{os.getenv("PROXY_HOST")}:{os.getenv("PROXY_PORT")}'


def _parse_json_field(val):
    """Parse field yang bisa string JSON atau list."""
    if isinstance(val, list):
        return val
    if isinstance(val, str):
        try:
            # Coba langsung
            return json.loads(val)
        except:
            # Truncated: coba tutup manual
            try:
                fixed = val.rstrip(',') + ']'
                return json.loads(fixed)
            except:
                # Extract angka saja
                import re
                nums = re.findall(r'"(\d+)"', val)
                return nums if nums else []
    return []


def make_client():
    """Init ClobClient dengan proxy."""
    transport = httpx.HTTPTransport(proxy=PROXY_URL, verify=False, retries=5)
    helpers._http_client = httpx.Client(transport=transport, verify=False, timeout=30.0)
    creds = ApiCreds(
        api_key=config.API_KEY,
        api_secret=config.API_SECRET,
        api_passphrase=config.API_PASSPHRASE
    )
    return ClobClient(
        host=config.CLOB_HOST,
        key=config.PRIVATE_KEY,
        chain_id=POLYGON,
        creds=creds,
        signature_type=2,
        funder=PROXY_WALLET
    )


def get_balance(client) -> float:
    """Return balance USDC."""
    for attempt in range(3):
        try:
            bal = client.get_balance_allowance(
                BalanceAllowanceParams(asset_type=AssetType.COLLATERAL, signature_type=2)
            )
            return int(bal['balance']) / 10**6
        except Exception as e:
            if attempt < 2:
                time.sleep(5)
            else:
                raise e


def get_open_orders(client) -> list:
    try:
        orders = client.get_orders()
        return orders if isinstance(orders, list) else []
    except:
        return []


def fetch_active_markets(limit: int = 200) -> list:
    """
    Fetch active markets dari gamma-api dengan parsing yang benar.
    Return list of dicts dengan yes_price, no_price, yes_token, no_token.
    """
    url = (
        f"https://gamma-api.polymarket.com/markets"
        f"?active=true&closed=false&limit={limit}&order=volume24hr&ascending=false"
    )
    r = subprocess.run(
        ['curl', '-s', '--max-time', '15', '--proxy', PROXY_URL, '-k', url],
        capture_output=True, text=True, timeout=20
    )
    try:
        markets_raw = json.loads(r.stdout)
    except:
        return []

    results = []
    for m in markets_raw:
        if not m.get('acceptingOrders'):
            continue

        # Parse outcomePrices (STRING JSON!)
        prices = _parse_json_field(m.get('outcomePrices', '[]'))
        try:
            yes_p = float(prices[0])
            no_p  = float(prices[1]) if len(prices) > 1 else 1 - yes_p
        except:
            continue

        # Parse clobTokenIds (STRING JSON!)
        token_ids = _parse_json_field(m.get('clobTokenIds', '[]'))
        if len(token_ids) < 2:
            continue

        results.append({
            'question':   m.get('question', ''),
            'slug':       m.get('slug', ''),
            'yes_price':  yes_p,
            'no_price':   no_p,
            'yes_token':  str(token_ids[0]),
            'no_token':   str(token_ids[1]),
            'volume24h':  float(m.get('volume24hr', 0) or 0),
            'min_order':  float(m.get('orderMinSize', 5) or 5),
            'tick_size':  float(m.get('orderPriceMinTickSize', 0.01) or 0.01),
            'best_bid':   m.get('bestBid'),
            'best_ask':   m.get('bestAsk'),
            'outcomes':   _parse_json_field(m.get('outcomes', '["Yes","No"]')),
        })

    return results


def find_best_market(markets: list, min_yes: float = 0.15, max_yes: float = 0.85) -> dict | None:
    """Cari market terbaik untuk test order: volume tinggi, harga tidak extreme."""
    candidates = [
        m for m in markets
        if min_yes <= m['yes_price'] <= max_yes
        and m['volume24h'] > 5000
    ]
    if not candidates:
        # Longgarkan filter
        candidates = [
            m for m in markets
            if 0.05 <= m['yes_price'] <= 0.95
            and m['volume24h'] > 1000
        ]
    if not candidates:
        return None
    candidates.sort(key=lambda x: x['volume24h'], reverse=True)
    return candidates[0]


def place_order(client, token_id: str, price: float, size: float,
                tick_size: float = 0.01, side: str = 'BUY',
                max_retries: int = 3) -> dict:
    """
    Place GTC limit order dengan retry logic.
    Inject tick_size ke cache agar tidak perlu API call.
    """
    # Inject tick_size ke cache
    client._tick_size_cache = {token_id: tick_size}

    order_args = OrderArgs(
        token_id=token_id,
        price=round(price, 3),
        size=round(size, 2),
        side=side
    )

    for attempt in range(max_retries):
        try:
            signed = client.create_order(order_args)
            result = client.post_order(signed, OrderType.GTC)
            return result
        except Exception as e:
            err = str(e)
            if attempt < max_retries - 1:
                wait = 5 * (attempt + 1)
                print(f"  Attempt {attempt+1} failed: {err[:80]} — retry in {wait}s")
                time.sleep(wait)
                # Reinit client on SSL error
                if 'SSL' in err or 'EOF' in err or 'Connect' in err:
                    try:
                        client = make_client()
                        client._tick_size_cache = {token_id: tick_size}
                    except:
                        pass
            else:
                return {'success': False, 'error': err}

    return {'success': False, 'error': 'Max retries exceeded'}


def test_order_5usd() -> dict:
    """
    Test end-to-end: cari market bagus, place $5 GTC limit order.
    Return result dict.
    """
    print("=" * 60)
    print("  ORDER ENGINE - Test $5 Order")
    print("=" * 60)

    client = make_client()
    print("✅ Client initialized")

    # Balance check
    balance = get_balance(client)
    print(f"💰 Balance: ${balance:.2f} USDC")
    if balance < 5.0:
        return {'success': False, 'error': f'Balance too low: ${balance:.2f}'}

    # Existing orders
    open_orders = get_open_orders(client)
    print(f"📋 Open orders: {len(open_orders)}")

    # Fetch markets
    print("\n🔍 Fetching active markets...")
    markets = fetch_active_markets(limit=100)
    print(f"✅ Parsed {len(markets)} markets with valid tokens")

    # Price distribution
    prices = [m['yes_price'] for m in markets]
    if prices:
        tradeable = [p for p in prices if 0.15 <= p <= 0.85]
        print(f"📊 Price range: {min(prices):.3f} - {max(prices):.3f}")
        print(f"   Tradeable (0.15-0.85): {len(tradeable)}/{len(prices)}")

    # Find best market
    target = find_best_market(markets, min_yes=0.15, max_yes=0.85)
    if not target:
        # Try any market
        if markets:
            target = sorted(markets, key=lambda x: x['volume24h'], reverse=True)[0]
        else:
            return {'success': False, 'error': 'No markets available'}

    print(f"\n🎯 Target market:")
    print(f"   Q     : {target['question'][:65]}")
    print(f"   YES   : {target['yes_price']:.3f} | NO: {target['no_price']:.3f}")
    print(f"   Bid   : {target['best_bid']} | Ask: {target['best_ask']}")
    print(f"   Vol24h: ${target['volume24h']:,.0f}")
    print(f"   Token : {target['yes_token'][:40]}...")
    print(f"   Min   : ${target['min_order']} | Tick: {target['tick_size']}")

    # Pilih side berdasarkan harga: beli YES kalau yes_price < 0.5, else NO
    if target['yes_price'] <= 0.50:
        token_id = target['yes_token']
        market_price = target['yes_price']
        side_name = 'YES'
    else:
        token_id = target['no_token']
        market_price = target['no_price']
        side_name = 'NO'

    # Bid sedikit di bawah market (safe limit order)
    bid_price = round(market_price - target['tick_size'], 3)
    bid_price = max(bid_price, target['tick_size'])
    size = max(5.0, target['min_order'])

    print(f"\n📝 Order params:")
    print(f"   Side  : BUY {side_name}")
    print(f"   Price : {bid_price:.3f} (market: {market_price:.3f})")
    print(f"   Size  : ${size:.2f}")
    print(f"   Type  : GTC limit")

    # Place order
    print(f"\n🚀 Placing order...")
    result = place_order(
        client=client,
        token_id=token_id,
        price=bid_price,
        size=size,
        tick_size=target['tick_size'],
        side='BUY'
    )

    print(f"\n{'✅' if result.get('success') else '❌'} Result: {result}")

    return {
        'success': result.get('success', False),
        'market': target['question'],
        'side': side_name,
        'price': bid_price,
        'size': size,
        'order_id': result.get('orderID', ''),
        'raw': result
    }


if __name__ == "__main__":
    result = test_order_5usd()
    print("\n" + "=" * 60)
    if result['success']:
        print(f"🎉 ORDER PLACED SUCCESSFULLY!")
        print(f"   Market  : {result['market'][:60]}")
        print(f"   Side    : {result['side']}")
        print(f"   Price   : {result['price']}")
        print(f"   Size    : ${result['size']}")
        print(f"   Order ID: {result['order_id'][:40]}...")
    else:
        print(f"❌ Order failed: {result.get('raw', result)}")
