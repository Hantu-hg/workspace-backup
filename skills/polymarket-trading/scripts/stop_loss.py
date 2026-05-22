"""
Stop Loss Manager - Auto cancel stale orders & protect capital
"""
import subprocess, json, time, urllib3, httpx
from datetime import datetime, timedelta
from dotenv import load_dotenv
load_dotenv()
urllib3.disable_warnings()

import py_clob_client.http_helpers.helpers as helpers
from py_clob_client.client import ClobClient
from py_clob_client.constants import POLYGON
from py_clob_client.clob_types import ApiCreds
import config, os

PROXY_URL    = f'http://{os.getenv("PROXY_USER")}:{os.getenv("PROXY_PASS")}@{os.getenv("PROXY_HOST")}:{os.getenv("PROXY_PORT")}'
PROXY_WALLET = '0x2755CA84807BAeDFb1D3E4839B04E6b7cC93A0F2'

# Settings
MAX_ORDER_AGE_HOURS = 6    # cancel order yang tidak filled setelah 6 jam
STOP_LOSS_PCT       = 0.5  # stop loss 50% (jual kalau harga turun 50%)
MIN_PRICE_TO_KEEP   = 0.05 # cancel kalau probability turun di bawah 5%

def init_client():
    transport = httpx.HTTPTransport(proxy=PROXY_URL, verify=False, retries=3)
    helpers._http_client = httpx.Client(transport=transport, verify=False, timeout=20.0)
    creds = ApiCreds(api_key=config.API_KEY, api_secret=config.API_SECRET, api_passphrase=config.API_PASSPHRASE)
    from py_clob_client.clob_types import BalanceAllowanceParams
    return ClobClient(host=config.CLOB_HOST, key=config.PRIVATE_KEY, chain_id=POLYGON,
                      creds=creds, signature_type=2, funder=PROXY_WALLET)

def get_open_orders(client):
    try:
        orders = client.get_orders()
        return orders if isinstance(orders, list) else []
    except Exception as e:
        print(f"Error fetching orders: {e}")
        return []

def cancel_order(client, order_id):
    try:
        result = client.cancel(order_id)
        return result
    except Exception as e:
        print(f"Error cancelling {order_id}: {e}")
        return None

def get_current_price(token_id):
    """Ambil harga terkini via curl"""
    try:
        r = subprocess.run([
            'curl', '-s', '--max-time', '8', '--proxy', PROXY_URL, '-k',
            f'https://clob.polymarket.com/last-trade-price?token_id={token_id}'
        ], capture_output=True, text=True, timeout=10)
        data = json.loads(r.stdout)
        return float(data.get('price', 0.5))
    except:
        return None

def check_and_cleanup(client):
    """
    Cek semua open orders dan:
    1. Cancel order yang terlalu lama tidak filled (stale)
    2. Cancel order yang price-nya sudah drop drastis
    """
    orders = get_open_orders(client)
    
    if not orders:
        print("No open orders to check")
        return []
    
    cancelled = []
    now = datetime.now()
    
    print(f"\n{'='*45}")
    print(f"🔍 STOP LOSS CHECK - {now.strftime('%H:%M:%S')}")
    print(f"   Checking {len(orders)} open orders...")
    print(f"{'='*45}")
    
    for order in orders:
        order_id = order.get('id', '')
        token_id = order.get('asset_id', '')
        order_price = float(order.get('price', 0))
        size_matched = float(order.get('size_matched', 0))
        size_original = float(order.get('original_size', order.get('size', 0)))
        
        # Parse timestamp
        created_at = order.get('created_at', '')
        
        reasons_to_cancel = []
        
        # Check 1: Usia order (stale orders)
        if created_at:
            try:
                # Convert timestamp
                if isinstance(created_at, (int, float)):
                    order_time = datetime.fromtimestamp(created_at / 1000)
                else:
                    order_time = datetime.fromisoformat(str(created_at).replace('Z', ''))
                
                age_hours = (now - order_time).total_seconds() / 3600
                
                if age_hours > MAX_ORDER_AGE_HOURS:
                    reasons_to_cancel.append(f"Stale ({age_hours:.1f}h old)")
            except:
                pass
        
        # Check 2: Current market price vs order price
        if token_id:
            current_price = get_current_price(token_id)
            if current_price is not None:
                # Kalau harga pasar sudah sangat jauh dari order kita
                if current_price < MIN_PRICE_TO_KEEP:
                    reasons_to_cancel.append(f"Price too low ({current_price:.3f})")
                
                # Kalau harga turun > 50% dari entry
                if order_price > 0 and current_price < order_price * (1 - STOP_LOSS_PCT):
                    reasons_to_cancel.append(f"Stop loss hit ({current_price:.3f} < {order_price * 0.5:.3f})")
        
        if reasons_to_cancel:
            print(f"\n  ⚠️  Order {order_id[:20]}...")
            print(f"     Reason: {', '.join(reasons_to_cancel)}")
            result = cancel_order(client, order_id)
            if result:
                print(f"     ✅ Cancelled!")
                cancelled.append(order_id)
            else:
                print(f"     ❌ Cancel failed")
        else:
            filled_pct = (size_matched / size_original * 100) if size_original > 0 else 0
            print(f"  ✓ Order {order_id[:20]}... ({filled_pct:.0f}% filled)")
    
    print(f"\n  Summary: {len(cancelled)}/{len(orders)} cancelled")
    return cancelled

def run_monitor(interval=300):
    """Jalankan stop loss monitor secara continuous"""
    print("🛡️  Stop Loss Monitor started")
    print(f"   Max age: {MAX_ORDER_AGE_HOURS}h | Stop loss: {STOP_LOSS_PCT*100:.0f}%")
    
    client = init_client()
    
    while True:
        try:
            cancelled = check_and_cleanup(client)
            if cancelled:
                # Kirim notif WhatsApp
                from notify import send_wa
                send_wa(f"🛡️ *STOP LOSS TRIGGERED*\n\n{len(cancelled)} order(s) cancelled\nBot melindungi modal kamu!")
        except Exception as e:
            print(f"Monitor error: {e}")
        
        time.sleep(interval)

if __name__ == "__main__":
    client = init_client()
    check_and_cleanup(client)
