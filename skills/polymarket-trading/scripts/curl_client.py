"""
Curl-based Polymarket client - bypass SSL proxy issues
Semua request via curl yang sudah terbukti bisa HTTPS
"""
import subprocess, json, time, hmac, hashlib, base64, os
from dotenv import load_dotenv
load_dotenv()

PROXY = f'http://{os.getenv("PROXY_USER")}:{os.getenv("PROXY_PASS")}@{os.getenv("PROXY_HOST")}:{os.getenv("PROXY_PORT")}'
CLOB_HOST = "https://clob.polymarket.com"
API_KEY = os.getenv("POLY_API_KEY")
API_SECRET = os.getenv("POLY_API_SECRET")
API_PASSPHRASE = os.getenv("POLY_API_PASSPHRASE")
ADDRESS = os.getenv("POLY_ADDRESS")

def _sign(ts, method, path, body=""):
    msg = ts + method.upper() + path + (body or "")
    secret = API_SECRET
    # fix base64 padding
    missing = len(secret) % 4
    if missing:
        secret += "=" * (4 - missing)
    try:
        key = base64.b64decode(secret)
    except Exception:
        key = API_SECRET.encode()
    sig = hmac.new(key, msg.encode(), hashlib.sha256).digest()
    return base64.b64encode(sig).decode()

def _auth_headers(method, path, body=""):
    ts = str(int(time.time()))
    sig = _sign(ts, method, path, body)
    return {
        "POLY_ADDRESS": ADDRESS,
        "POLY_SIGNATURE": sig,
        "POLY_TIMESTAMP": ts,
        "POLY_API_KEY": API_KEY,
        "POLY_PASSPHRASE": API_PASSPHRASE,
    }

def curl_get(path, auth=False):
    url = CLOB_HOST + path
    cmd = ["curl", "-s", "--proxy", PROXY, "-k"]
    if auth:
        headers = _auth_headers("GET", path)
        for k, v in headers.items():
            cmd += ["-H", f"{k}: {v}"]
    cmd.append(url)
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    try:
        return json.loads(r.stdout)
    except:
        return {"error": r.stdout or r.stderr}

def curl_post(path, data, auth=True):
    url = CLOB_HOST + path
    body_str = json.dumps(data)
    cmd = ["curl", "-s", "--proxy", PROXY, "-k", "-X", "POST"]
    cmd += ["-H", "Content-Type: application/json"]
    if auth:
        headers = _auth_headers("POST", path, body_str)
        for k, v in headers.items():
            cmd += ["-H", f"{k}: {v}"]
    cmd += ["-d", body_str, url]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    try:
        return json.loads(r.stdout)
    except:
        return {"error": r.stdout or r.stderr}

def get_markets(limit=10):
    r = curl_get(f"/sampling-markets?limit={limit}")
    return r.get("data", [])

def get_orderbook(token_id):
    return curl_get(f"/book?token_id={token_id}")

def get_balance():
    r = curl_get("/balance-allowance?asset_type=COLLATERAL&signature_type=0", auth=True)
    if "balance" in r:
        return int(r["balance"]) / 10**6
    return 0.0

def get_open_orders():
    r = curl_get("/orders", auth=True)
    return r if isinstance(r, list) else []

def cancel_all_orders():
    return curl_post("/cancel-all", {})

if __name__ == "__main__":
    print("Testing curl client...")
    
    # Test markets
    markets = get_markets(5)
    print(f"Markets: {len(markets)}")
    for m in markets[:3]:
        q = m.get("question", "")[:55]
        for tok in m.get("tokens", []):
            print(f"  {q} | {tok['outcome']}: {tok['price']}")
        break

    # Test balance
    bal = get_balance()
    print(f"Balance: ${bal:.2f} USDC")

    # Test open orders
    orders = get_open_orders()
    print(f"Open orders: {len(orders)}")
