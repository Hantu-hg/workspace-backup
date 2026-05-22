"""
PROFIT TAKER - Auto exit posisi yang sudah profit
================================================
Logic:
  - Track semua order yang FILL (size_matched > 0)
  - Kalau harga naik >= TAKE_PROFIT_PCT dari entry → jual (place SELL order)
  - Kalau harga turun >= STOP_LOSS_PCT dari entry  → cut loss
  - Kalau sudah 90% resolved (harga >= 0.90) → take profit sekarang
  - Log semua P&L ke performance.json
"""
import subprocess, json, time, os, urllib3, httpx
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()
urllib3.disable_warnings()

import py_clob_client.http_helpers.helpers as helpers
from py_clob_client.client import ClobClient
from py_clob_client.constants import POLYGON
from py_clob_client.clob_types import ApiCreds, OrderArgs, OrderType
import config

PROXY_URL    = f'http://{os.getenv("PROXY_USER")}:{os.getenv("PROXY_PASS")}@{os.getenv("PROXY_HOST")}:{os.getenv("PROXY_PORT")}'
PROXY_WALLET = '0x2755CA84807BAeDFb1D3E4839B04E6b7cC93A0F2'
PERF_FILE    = '/home/work/.openclaw/workspace/polymarket-bot/performance.json'

# ── Profit/Loss thresholds ──
TAKE_PROFIT_PCT  = 0.40   # take profit kalau harga naik 40% dari entry
                           # contoh: beli @ 0.30 → jual @ 0.42
STOP_LOSS_PCT    = 0.40   # stop loss kalau harga turun 40% dari entry
                           # contoh: beli @ 0.30 → cut @ 0.18
NEAR_RESOLVE_PCT = 0.88   # kalau harga >= 0.88 → almost certain win, take profit
MIN_PROFIT_USD   = 0.50   # minimum profit $0.50 sebelum take profit


def _make_client():
    transport = httpx.HTTPTransport(proxy=PROXY_URL, verify=False, retries=5)
    helpers._http_client = httpx.Client(transport=transport, verify=False, timeout=30.0)
    creds = ApiCreds(api_key=config.API_KEY, api_secret=config.API_SECRET,
                     api_passphrase=config.API_PASSPHRASE)
    return ClobClient(host=config.CLOB_HOST, key=config.PRIVATE_KEY, chain_id=POLYGON,
                      creds=creds, signature_type=2, funder=PROXY_WALLET)


def _get_price(token_id: str) -> float:
    """Ambil last trade price via curl."""
    r = subprocess.run(
        ['curl', '-s', '--max-time', '8', '--proxy', PROXY_URL, '-k',
         f'https://clob.polymarket.com/last-trade-price?token_id={token_id}'],
        capture_output=True, text=True, timeout=10
    )
    try:
        return float(json.loads(r.stdout).get('price', 0))
    except:
        return 0.0


def _get_best_bid(token_id: str) -> float:
    """Ambil best bid dari orderbook untuk exit price terbaik."""
    r = subprocess.run(
        ['curl', '-s', '--max-time', '8', '--proxy', PROXY_URL, '-k',
         f'https://clob.polymarket.com/book?token_id={token_id}'],
        capture_output=True, text=True, timeout=10
    )
    try:
        book = json.loads(r.stdout)
        bids = book.get('bids', [])
        if bids:
            return float(bids[0]['price'])
    except:
        pass
    return 0.0


def load_perf() -> dict:
    try:
        with open(PERF_FILE) as f:
            return json.load(f)
    except:
        return {'orders': [], 'stats': {'wins': 0, 'losses': 0, 'profit': 0.0}}


def save_perf(data: dict):
    with open(PERF_FILE, 'w') as f:
        json.dump(data, f, indent=2)


def record_pnl(order_id: str, pnl: float, exit_price: float, reason: str):
    """Update performance.json dengan hasil trade."""
    perf = load_perf()
    for o in perf['orders']:
        if o.get('id', o.get('order_id','')) == order_id:
            o['status']     = 'closed'
            o['pnl']        = round(pnl, 4)
            o['exit_price'] = exit_price
            o['exit_reason']= reason
            o['closed_at']  = datetime.now().isoformat()
            break
    else:
        # Tambah kalau tidak ketemu
        perf['orders'].append({
            'id': order_id, 'pnl': round(pnl, 4),
            'exit_price': exit_price, 'exit_reason': reason,
            'status': 'closed', 'closed_at': datetime.now().isoformat()
        })

    if pnl > 0:
        perf['stats']['wins'] = perf['stats'].get('wins', 0) + 1
    else:
        perf['stats']['losses'] = perf['stats'].get('losses', 0) + 1
    perf['stats']['profit'] = round(perf['stats'].get('profit', 0.0) + pnl, 4)
    save_perf(perf)


def place_sell(client, token_id: str, size: float, price: float) -> dict:
    """Place SELL order untuk exit posisi."""
    try:
        client._tick_size_cache = {token_id: 0.01}
        order_args = OrderArgs(token_id=token_id, price=round(price, 2),
                               size=round(size, 2), side='SELL')
        signed = client.create_order(order_args)
        return client.post_order(signed, OrderType.GTC)
    except Exception as e:
        return {'success': False, 'error': str(e)}


def check_and_exit(client=None, notify_fn=None, verbose=True) -> list:
    """
    Cek semua open orders, exit yang sudah memenuhi kriteria profit/loss.
    Return list of exit actions taken.
    """
    if client is None:
        client = _make_client()

    try:
        orders = client.get_orders()
        if not isinstance(orders, list):
            return []
    except:
        return []

    exits = []

    if verbose:
        print(f"\n{'='*55}")
        print(f"  💰 PROFIT TAKER CHECK — {datetime.now().strftime('%H:%M:%S')}")
        print(f"  {len(orders)} open orders")
        print(f"{'='*55}")

    for order in orders:
        oid          = order.get('id', '')
        token_id     = order.get('asset_id', '')
        entry_price  = float(order.get('price', 0))
        size_orig    = float(order.get('original_size', order.get('size', 0)))
        size_matched = float(order.get('size_matched', 0))
        status       = order.get('status', '')
        outcome      = order.get('outcome', '')

        if not token_id or entry_price == 0:
            continue

        # Ambil harga terkini
        current_price = _get_price(token_id)
        if current_price == 0:
            continue

        # Kalau belum ada yang fill sama sekali, skip profit-taking
        # (masih limit order, belum jadi posisi)
        if size_matched == 0:
            pct_change = (current_price - entry_price) / entry_price if entry_price > 0 else 0
            if verbose:
                icon = "📈" if pct_change >= 0 else "📉"
                print(f"  {icon} [{outcome:3s}] entry={entry_price:.3f} "
                      f"now={current_price:.3f} ({pct_change:+.1%}) — unfilled limit")
            continue

        # Hitung P&L kalau exit sekarang
        filled_size  = size_matched
        current_val  = filled_size * current_price
        entry_val    = filled_size * entry_price
        unrealized   = current_val - entry_val
        pct_change   = (current_price - entry_price) / entry_price if entry_price > 0 else 0

        if verbose:
            icon = "📈" if unrealized >= 0 else "📉"
            print(f"\n  {icon} [{outcome:3s}] entry={entry_price:.3f} now={current_price:.3f} "
                  f"({pct_change:+.1%}) unrealized=${unrealized:+.2f}")

        exit_reason = None

        # ── Take Profit conditions ──
        if current_price >= NEAR_RESOLVE_PCT:
            exit_reason = f"near-resolution ({current_price:.2f} >= {NEAR_RESOLVE_PCT})"
        elif pct_change >= TAKE_PROFIT_PCT and unrealized >= MIN_PROFIT_USD:
            exit_reason = f"take-profit ({pct_change:+.1%} gain, +${unrealized:.2f})"

        # ── Stop Loss condition ──
        elif pct_change <= -STOP_LOSS_PCT:
            exit_reason = f"stop-loss ({pct_change:+.1%}, -${abs(unrealized):.2f})"

        if exit_reason:
            if verbose:
                print(f"    🎯 EXIT: {exit_reason}")

            # Best bid untuk exit
            bid = _get_best_bid(token_id)
            exit_price = bid if bid > 0 else current_price * 0.98

            result = place_sell(client, token_id, filled_size, exit_price)

            if result.get('success'):
                pnl = filled_size * (exit_price - entry_price)
                record_pnl(oid, pnl, exit_price, exit_reason)
                exits.append({
                    'order_id': oid,
                    'reason':   exit_reason,
                    'pnl':      round(pnl, 4),
                    'exit_price': exit_price
                })
                if verbose:
                    icon = "✅" if pnl > 0 else "❌"
                    print(f"    {icon} SOLD @ {exit_price:.3f} | P&L: ${pnl:+.2f}")
                if notify_fn:
                    icon = "✅" if pnl > 0 else "❌"
                    notify_fn(
                        f"{icon} **{'PROFIT TAKEN' if pnl>0 else 'STOP LOSS'}**\n\n"
                        f"📊 {outcome} @ {exit_price:.3f}\n"
                        f"💵 P&L: **${pnl:+.2f}**\n"
                        f"📝 Reason: {exit_reason}"
                    )
            else:
                if verbose:
                    print(f"    ❌ SELL failed: {result.get('error','')[:60]}")

    if verbose:
        if exits:
            total_pnl = sum(e['pnl'] for e in exits)
            print(f"\n  📊 Exited {len(exits)} positions | Total P&L: ${total_pnl:+.2f}")
        else:
            print(f"\n  ✓ No exits triggered")

    return exits


# ── Standalone runner ──
if __name__ == "__main__":
    from notify import send_wa
    client = _make_client()
    exits = check_and_exit(client, notify_fn=send_wa, verbose=True)
    print(f"\nExits: {exits}")
