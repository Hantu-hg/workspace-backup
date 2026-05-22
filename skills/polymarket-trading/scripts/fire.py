"""
fire.py - Ultra minimal one-shot order via Blurpath JP proxy
Usage: python3 fire.py <blurpath_session_url>

Pre-caches tick_size offline to minimize network requests.
"""
import sys, urllib3, httpx, os
from dotenv import load_dotenv
load_dotenv()
urllib3.disable_warnings()

if len(sys.argv) < 2:
    print("Usage: python3 fire.py 'http://user:pass@host:port'")
    sys.exit(1)

PROXY_URL = sys.argv[1]
PROXY_WALLET = '0x2755CA84807BAeDFb1D3E4839B04E6b7cC93A0F2'

# Token: Will China invades Taiwan before GTA VI - YES
TOKEN_ID = "21695138873211375451055566770107682325494206727818897067665810321709249824909"
PRICE = 0.50
SIZE  = 5.0
SIDE  = "BUY"
TICK  = 0.01  # pre-cached tick size (standard)

print(f"Proxy  : {PROXY_URL[:60]}...")
print(f"Order  : {SIDE} {SIZE} @ {PRICE} token=...{TOKEN_ID[-8:]}")
print(f"Wallet : {PROXY_WALLET}")

# Patch httpx
import py_clob_client.http_helpers.helpers as helpers
transport = httpx.HTTPTransport(proxy=PROXY_URL, verify=False, retries=1)
client_httpx = httpx.Client(transport=transport, verify=False, timeout=20.0)
helpers._http_client = client_httpx

from py_clob_client.client import ClobClient
from py_clob_client.constants import POLYGON
from py_clob_client.clob_types import ApiCreds, OrderArgs, OrderType
import config

creds = ApiCreds(
    api_key=config.API_KEY,
    api_secret=config.API_SECRET,
    api_passphrase=config.API_PASSPHRASE
)

client = ClobClient(
    host=config.CLOB_HOST,
    key=config.PRIVATE_KEY,
    chain_id=POLYGON,
    creds=creds,
    signature_type=2,
    funder=PROXY_WALLET
)

# Pre-cache tick size to avoid network call
client._tick_size_cache = {TOKEN_ID: TICK}

print("Signing order (offline)...")
order_args = OrderArgs(token_id=TOKEN_ID, price=PRICE, size=SIZE, side=SIDE)
signed = client.create_order(order_args)
print(f"Signed  : sig_type={signed.order.signatureType} ✓")

print("Posting order...")
result = client.post_order(signed, OrderType.GTC)

print(f"\n{'='*50}")
print(f"RESULT: {result}")
print(f"{'='*50}")
