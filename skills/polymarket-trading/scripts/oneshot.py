"""
One-shot order placer — minimal requests via proxy
Usage: python3 oneshot.py <proxy_url>
"""
import sys, json, subprocess, urllib3, httpx
from dotenv import load_dotenv
load_dotenv()

urllib3.disable_warnings()

if len(sys.argv) < 2:
    print("Usage: python3 oneshot.py 'http://user:pass@host:port'")
    sys.exit(1)

PROXY_URL = sys.argv[1]

# Pre-selected market token (NO on Iran war by March 31 — safe bet)
# Token: Will China invades Taiwan before GTA VI - YES @ ~0.515
TOKEN_ID = "21695138873211375451055566770107682325494206727818897067665810321709249824909"
PRICE = 0.50  # limit order
SIZE = 5.0
SIDE = "BUY"

import py_clob_client.http_helpers.helpers as helpers
from py_clob_client.client import ClobClient
from py_clob_client.constants import POLYGON
from py_clob_client.clob_types import ApiCreds, OrderArgs, OrderType
import config

print(f"Proxy: {PROXY_URL[:50]}...")
print(f"Order: BUY {SIZE} @ {PRICE} (token ...{TOKEN_ID[-8:]})")

# Setup httpx client dengan proxy
transport = httpx.HTTPTransport(proxy=PROXY_URL, verify=False, retries=2)
helpers._http_client = httpx.Client(transport=transport, verify=False, timeout=20.0)

creds = ApiCreds(api_key=config.API_KEY, api_secret=config.API_SECRET, api_passphrase=config.API_PASSPHRASE)
client = ClobClient(host=config.CLOB_HOST, key=config.PRIVATE_KEY, chain_id=POLYGON, creds=creds, signature_type=2)

# Sign order OFFLINE (tidak butuh network)
print("Signing order offline...")
order_args = OrderArgs(token_id=TOKEN_ID, price=PRICE, size=SIZE, side=SIDE)
signed = client.create_order(order_args)
print(f"Signed OK (sig_type={signed.order.signatureType})")

# POST order — satu request
print("Posting order...")
result = client.post_order(signed, OrderType.GTC)
print(f"\n{'='*50}")
print(f"RESULT: {result}")
print(f"{'='*50}")
