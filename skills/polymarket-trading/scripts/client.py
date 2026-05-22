"""
Polymarket CLOB Client - Handle authentication & order placement
"""
from py_clob_client.client import ClobClient
from py_clob_client.clob_types import ApiCreds, OrderArgs, OrderType, PartialCreateOrderOptions
from py_clob_client.constants import POLYGON
import config

def get_client():
    """Initialize authenticated CLOB client"""
    if not config.PRIVATE_KEY:
        raise ValueError("POLY_PRIVATE_KEY not set in .env")
    
    client = ClobClient(
        host=config.CLOB_HOST,
        key=config.PRIVATE_KEY,
        chain_id=POLYGON,
        creds=ApiCreds(
            api_key=config.API_KEY,
            api_secret=config.API_SECRET,
            api_passphrase=config.API_PASSPHRASE
        )
    )
    return client

def derive_api_credentials(private_key):
    """Derive L2 API credentials dari private key"""
    client = ClobClient(
        host=config.CLOB_HOST,
        key=private_key,
        chain_id=POLYGON,
    )
    creds = client.derive_api_key()
    return creds

def get_api_keys(client):
    """Ambil API keys yang terdaftar"""
    return client.get_api_keys()

def get_balance(client):
    """Cek USDC balance & allowance"""
    try:
        balance = client.get_balance_allowance()
        return balance
    except Exception as e:
        print(f"[Client] Error getting balance: {e}")
        return None

def place_order(client, token_id, side, price, size):
    """
    Place limit order
    side: 'BUY' atau 'SELL'
    price: 0.0 - 1.0
    size: USDC amount
    """
    try:
        order_args = OrderArgs(
            token_id=token_id,
            price=price,
            size=size,
            side=side,
        )
        signed_order = client.create_order(order_args)
        resp = client.post_order(signed_order, OrderType.GTC)
        return resp
    except Exception as e:
        print(f"[Client] Error placing order: {e}")
        return None

def cancel_order(client, order_id):
    """Cancel order by ID"""
    try:
        return client.cancel(order_id)
    except Exception as e:
        print(f"[Client] Error cancelling order: {e}")
        return None

def get_open_orders(client):
    """Ambil semua open orders"""
    try:
        return client.get_orders()
    except Exception as e:
        print(f"[Client] Error getting orders: {e}")
        return []

def get_positions(client):
    """Ambil semua trade history (posisi aktif)"""
    try:
        return client.get_trades()
    except Exception as e:
        print(f"[Client] Error getting positions: {e}")
        return []
