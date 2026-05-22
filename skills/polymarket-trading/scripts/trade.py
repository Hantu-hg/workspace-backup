"""
Trade executor - pakai curl untuk semua API calls (bypass SSL proxy issue)
"""
import subprocess, json, time, hmac, hashlib, base64, os
from dotenv import load_dotenv
from eth_account import Account
from eth_account.messages import encode_defunct
from web3 import Web3
import struct

load_dotenv()

PROXY = f'http://{os.getenv("PROXY_USER")}:{os.getenv("PROXY_PASS")}@{os.getenv("PROXY_HOST")}:{os.getenv("PROXY_PORT")}'
CLOB = "https://clob.polymarket.com"
PRIVATE_KEY = os.getenv("POLY_PRIVATE_KEY")
ADDRESS = os.getenv("POLY_ADDRESS")
API_KEY = os.getenv("POLY_API_KEY")
API_SECRET = os.getenv("POLY_API_SECRET")
API_PASSPHRASE = os.getenv("POLY_API_PASSPHRASE")

def _sign_l2(ts, method, path, body=""):
    msg = ts + method.upper() + path + (body or "")
    secret = API_SECRET
    missing = len(secret) % 4
    if missing:
        secret += "=" * (4 - missing)
    try:
        key = base64.b64decode(secret + "==")
    except Exception:
        key = secret.encode()
    sig = hmac.new(key, msg.encode(), hashlib.sha256).digest()
    return base64.b64encode(sig).decode()

def curl(method, path, data=None, auth=True):
    url = CLOB + path
    cmd = ["curl", "-s", "--proxy", PROXY, "-k", "-X", method.upper()]
    cmd += ["-H", "Content-Type: application/json"]
    
    if auth:
        ts = str(int(time.time()))
        body_str = json.dumps(data) if data else ""
        sig = _sign_l2(ts, method, path, body_str)
        cmd += ["-H", f"POLY_ADDRESS: {ADDRESS}"]
        cmd += ["-H", f"POLY_SIGNATURE: {sig}"]
        cmd += ["-H", f"POLY_TIMESTAMP: {ts}"]
        cmd += ["-H", f"POLY_API_KEY: {API_KEY}"]
        cmd += ["-H", f"POLY_PASSPHRASE: {API_PASSPHRASE}"]
    
    if data:
        cmd += ["-d", json.dumps(data)]
    
    cmd.append(url)
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    try:
        return json.loads(r.stdout)
    except:
        return {"raw": r.stdout, "error": r.stderr}

def get_balance():
    """Baca balance USDC"""
    # Balance endpoint butuh signature_type=2 untuk proxy wallet
    r = curl("GET", "/balance-allowance?asset_type=COLLATERAL&signature_type=2")
    if "balance" in r:
        return int(r["balance"]) / 10**6
    return 0.0

def get_markets(limit=20):
    """Ambil markets aktif"""
    r = subprocess.run([
        "curl", "-s", "--proxy", PROXY, "-k",
        f"{CLOB}/sampling-markets?limit={limit}"
    ], capture_output=True, text=True, timeout=15)
    data = json.loads(r.stdout)
    return data.get("data", [])

def get_tick_size(token_id):
    """Ambil minimum tick size"""
    r = subprocess.run([
        "curl", "-s", "--proxy", PROXY, "-k",
        f"{CLOB}/tick-size?token_id={token_id}"
    ], capture_output=True, text=True, timeout=10)
    try:
        return float(json.loads(r.stdout).get("minimum_tick_size", 0.01))
    except:
        return 0.01

def sign_order(token_id, price, size, side):
    """Sign order menggunakan py_clob_client offline (tanpa network)"""
    from py_clob_client.order_builder.builder import OrderBuilder
    from py_clob_client.clob_types import OrderArgs
    from py_clob_client.constants import POLYGON

    tick = get_tick_size(token_id)
    
    builder = OrderBuilder(
        exchange_address="0x4bFb41d5B3570DeFd03C39a9A4D8dE6Bd8B8982E",
        neg_risk_exchange_address="0xC5d563A36AE78145C45a50134d48A1215220f80a",
        collateral_address="0x2791Bca1f2de4661ED88A30C99A7a9449Aa84174",
        conditional_address="0x4D97DCd97eC945f40cF65F87097ACe5EA0476045",
        chain_id=POLYGON,
        private_key=PRIVATE_KEY,
        signature_type=2,  # proxy wallet
    )
    
    order = builder.create_order(OrderArgs(
        token_id=token_id,
        price=price,
        size=size,
        side=side,
    ), tick)
    
    return order

def place_order(token_id, price, size, side="BUY"):
    """Place limit order via curl"""
    print(f"  Signing order: {side} {size} @ {price}...")
    
    try:
        signed = sign_order(token_id, price, size, side)
        order_dict = signed if isinstance(signed, dict) else vars(signed)
    except Exception as e:
        print(f"  Sign error: {e}")
        return None
    
    print(f"  Submitting via curl...")
    result = curl("POST", "/order", {"order": order_dict, "orderType": "GTC"})
    return result

def get_open_orders():
    return curl("GET", "/orders")

def cancel_all():
    return curl("DELETE", "/cancel-all", {})


if __name__ == "__main__":
    print("=" * 50)
    print("POLYMARKET TRADE TEST")
    print("=" * 50)
    
    bal = get_balance()
    print(f"Balance: ${bal:.2f} USDC")
    
    if bal < 5:
        print("Balance too low! Need at least $5")
        exit(1)
    
    print("\nScanning markets...")
    markets = get_markets(30)
    print(f"Found {len(markets)} markets")
    
    for m in markets:
        for tok in m.get("tokens", []):
            p = float(tok["price"])
            if 0.35 <= p <= 0.65:
                print(f"\nTarget market: {m['question'][:60]}")
                print(f"Side: {tok['outcome']} @ {p}")
                price = round(p - 0.02, 2)
                
                result = place_order(tok["token_id"], price, 5.0, "BUY")
                print(f"Result: {result}")
                exit(0)
    
    print("No suitable market found")
