"""
BACKTEST ENGINE - Polymarket Historical P&L Simulator
=====================================================
Ambil data historis harga dari CLOB API, simulasikan entry di masa lalu,
hitung P&L saat ini, tampilkan win rate & total return.
"""
import subprocess, json, time, os
from datetime import datetime, timedelta
from dotenv import load_dotenv
load_dotenv()

PROXY_URL = f'http://{os.getenv("PROXY_USER")}:{os.getenv("PROXY_PASS")}@{os.getenv("PROXY_HOST")}:{os.getenv("PROXY_PORT")}'

# ─── FETCH HELPERS ────────────────────────────────────────────────────────────

def curl_get(url, use_proxy=True):
    """HTTP GET via curl, proxy dulu lalu direct fallback."""
    cmds = []
    if use_proxy:
        cmds.append(['curl', '-s', '--max-time', '20', '--proxy', PROXY_URL, '-k', url])
    cmds.append(['curl', '-s', '--max-time', '20', url])
    for cmd in cmds:
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=25)
            txt = r.stdout.strip()
            if txt and (txt.startswith('{') or txt.startswith('[')):
                return txt
        except:
            pass
    return None

def fetch_top_markets(limit=15):
    """Ambil market aktif dengan volume tertinggi."""
    url = (f"https://gamma-api.polymarket.com/markets"
           f"?active=true&closed=false&limit={limit}&order=volume24hr&ascending=false")
    txt = curl_get(url)
    if not txt:
        return []
    try:
        raw = json.loads(txt)
    except:
        return []

    markets = []
    for m in raw:
        if not m.get('acceptingOrders'):
            continue
        prices = m.get('outcomePrices', '["0.5","0.5"]')
        if isinstance(prices, str):
            try: prices = json.loads(prices)
            except: continue
        try:
            yp = float(prices[0])
            np_ = float(prices[1])
        except:
            continue

        tok_ids = m.get('clobTokenIds', '[]')
        if isinstance(tok_ids, str):
            try: tok_ids = json.loads(tok_ids)
            except: tok_ids = []
        if len(tok_ids) < 2:
            continue

        # Ambil field momentum
        one_day_chg   = m.get('oneDayPriceChange', None)
        one_week_chg  = m.get('oneWeekPriceChange', None)
        liquidity_num = float(m.get('liquidityNum', 0) or 0)
        volume24h     = float(m.get('volume24hr', 0) or 0)

        markets.append({
            'question':        m.get('question', ''),
            'yes_price':       yp,
            'no_price':        np_,
            'yes_token':       str(tok_ids[0]),
            'no_token':        str(tok_ids[1]),
            'volume24h':       volume24h,
            'liquidity_num':   liquidity_num,
            'one_day_change':  float(one_day_chg)  if one_day_chg  is not None else None,
            'one_week_change': float(one_week_chg) if one_week_chg is not None else None,
            'tick_size':       float(m.get('orderPriceMinTickSize', 0.01) or 0.01),
        })
    return markets

def fetch_price_history(token_id, interval='1d', fidelity=60):
    """
    Ambil data harga historis dari CLOB API.
    interval: '1d', '1w', '1m'
    fidelity: resolusi dalam menit (60 = 1 jam, 1440 = 1 hari)
    Return list of {'t': timestamp, 'p': price}
    """
    url = f"https://clob.polymarket.com/prices-history?market={token_id}&interval={interval}&fidelity={fidelity}"
    txt = curl_get(url)
    if not txt:
        return []
    try:
        data = json.loads(txt)
        history = data.get('history', [])
        return [{'t': h['t'], 'p': float(h['p'])} for h in history if 'p' in h and 't' in h]
    except:
        return []

def fetch_current_price(token_id, fallback=None):
    """Ambil harga terakhir dari last-trade-price."""
    url = f"https://clob.polymarket.com/last-trade-price?token_id={token_id}"
    txt = curl_get(url)
    if txt:
        try:
            return float(json.loads(txt).get('price', fallback))
        except:
            pass
    return fallback

# ─── SIMULATION LOGIC ─────────────────────────────────────────────────────────

def simulate_entry_n_days_ago(history, n_days=7):
    """
    Cari harga entry N hari yang lalu dari data historis.
    Return entry_price atau None kalau tidak cukup data.
    """
    if not history:
        return None
    now_ts = time.time()
    target_ts = now_ts - (n_days * 86400)
    # Cari titik closest ke target timestamp
    closest = None
    min_diff = float('inf')
    for h in history:
        diff = abs(h['t'] - target_ts)
        if diff < min_diff:
            min_diff = diff
            closest = h
    if closest and min_diff < 3 * 86400:  # toleransi 3 hari
        return closest['p']
    return None

def run_backtest():
    """
    Jalankan backtest pada 10 market teratas:
    1. Ambil data historis 1 minggu
    2. Simulasikan beli YES 7 hari lalu kalau harga < 0.5
       Simulasikan beli NO 7 hari lalu kalau harga >= 0.5
    3. Bandingkan vs harga sekarang → P&L
    4. Hitung win rate & total return
    """
    print("=" * 65)
    print("  BACKTEST ENGINE - Polymarket Historical Simulator")
    print(f"  Run: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 65)

    print("\n📡 Fetching top markets...")
    markets = fetch_top_markets(limit=15)
    if not markets:
        print("❌ Gagal fetch markets!")
        return

    print(f"✅ {len(markets)} markets found, running backtest on up to 10...\n")

    results = []
    tested  = 0

    for m in markets:
        if tested >= 10:
            break

        q        = m['question']
        yes_tok  = m['yes_token']
        no_tok   = m['no_token']
        curr_yes = m['yes_price']
        curr_no  = m['no_price']

        print(f"\n[{tested+1}] {q[:60]}")
        print(f"     Harga saat ini: YES={curr_yes:.3f} NO={curr_no:.3f} | "
              f"Vol={m['volume24h']:,.0f} | Liq={m['liquidity_num']:,.0f}")

        # Ambil history YES token
        history = fetch_price_history(yes_tok, interval='1w', fidelity=1440)
        if not history:
            # Coba interval berbeda
            history = fetch_price_history(yes_tok, interval='1m', fidelity=1440)

        if not history:
            print("     ⚠️  Tidak ada data historis, skip")
            continue

        print(f"     📊 History: {len(history)} candles ({history[0]['t'] if history else 'N/A'} — {history[-1]['t'] if history else 'N/A'})")

        # Simulasi: entry 7 hari lalu
        entry_price = simulate_entry_n_days_ago(history, n_days=7)
        if entry_price is None:
            # Coba 3 hari
            entry_price = simulate_entry_n_days_ago(history, n_days=3)
        if entry_price is None and len(history) >= 3:
            # Pakai candle pertama tersedia
            entry_price = history[0]['p']

        if entry_price is None:
            print("     ⚠️  Tidak bisa tentukan entry price, skip")
            continue

        # Tentukan apakah entry YES atau NO
        # Strategi sederhana: beli sisi yang underpriced (di bawah 0.5)
        if entry_price <= 0.50:
            side      = 'YES'
            token_id  = yes_tok
            exit_price = curr_yes
        else:
            # Beli NO saat harga YES tinggi
            side       = 'NO'
            token_id   = no_tok
            entry_price = 1 - entry_price   # flip ke harga NO
            exit_price  = curr_no

        ORDER_SIZE = 5.0
        cost       = entry_price * ORDER_SIZE
        current_val = exit_price * ORDER_SIZE
        pnl        = current_val - cost
        pct_return = (pnl / cost * 100) if cost > 0 else 0
        is_win     = pnl > 0

        entry_dt_str = ""
        # Cari timestamp entry
        now_ts = time.time()
        target_ts = now_ts - 7 * 86400
        for h in history:
            if abs(h['t'] - target_ts) < 3 * 86400:
                entry_dt_str = datetime.fromtimestamp(h['t'], tz=__import__('datetime').timezone.utc).strftime('%Y-%m-%d')
                break

        print(f"     🎯 Simulated entry: BUY {side} @ ${entry_price:.3f} pada {entry_dt_str}")
        print(f"     📈 Current price:   ${exit_price:.3f}")
        icon = '✅' if is_win else '❌'
        print(f"     {icon} P&L: ${pnl:+.2f} ({pct_return:+.1f}%)")

        # Momentum info
        if m['one_day_change'] is not None:
            trend = "📈" if m['one_day_change'] > 0 else "📉"
            print(f"     {trend} 1d change: {m['one_day_change']:+.3f} | 1w change: {m.get('one_week_change','N/A')}")

        results.append({
            'question':    q,
            'side':        side,
            'entry':       round(entry_price, 3),
            'exit':        round(exit_price, 3),
            'pnl':         round(pnl, 2),
            'pct_return':  round(pct_return, 1),
            'is_win':      is_win,
            'volume24h':   m['volume24h'],
        })
        tested += 1
        time.sleep(0.5)  # jangan hammer API

    # ─── SUMMARY ────────────────────────────────────────────────────────────
    if not results:
        print("\n❌ Tidak ada hasil backtest yang valid!")
        return

    wins        = sum(1 for r in results if r['is_win'])
    total_pnl   = sum(r['pnl'] for r in results)
    total_invest = len(results) * 5.0
    win_rate    = wins / len(results) * 100
    total_return = total_pnl / total_invest * 100

    print("\n" + "=" * 65)
    print("  BACKTEST SUMMARY")
    print("=" * 65)
    print(f"  Markets tested : {len(results)}")
    print(f"  Win / Loss     : {wins}W / {len(results)-wins}L")
    print(f"  Win Rate       : {win_rate:.1f}%")
    print(f"  Total invested : ${total_invest:.2f}")
    print(f"  Total P&L      : ${total_pnl:+.2f}")
    print(f"  Total return   : {total_return:+.1f}%")
    print(f"  Avg P&L/trade  : ${total_pnl/len(results):+.2f}")

    # Top winners & losers
    sorted_res = sorted(results, key=lambda x: x['pnl'], reverse=True)
    print(f"\n  🏆 Best trade:")
    b = sorted_res[0]
    print(f"     {b['question'][:55]} — {b['side']} ${b['entry']:.3f}→${b['exit']:.3f} P&L=${b['pnl']:+.2f}")

    print(f"\n  💸 Worst trade:")
    w = sorted_res[-1]
    print(f"     {w['question'][:55]} — {w['side']} ${w['entry']:.3f}→${w['exit']:.3f} P&L=${w['pnl']:+.2f}")

    # Simpan hasil ke file
    out_path = '/home/work/.openclaw/workspace/polymarket-bot/backtest_results.json'
    with open(out_path, 'w') as f:
        json.dump({
            'run_at': datetime.now().isoformat(),
            'summary': {
                'markets_tested': len(results),
                'wins': wins,
                'losses': len(results) - wins,
                'win_rate': round(win_rate, 1),
                'total_pnl': round(total_pnl, 2),
                'total_return_pct': round(total_return, 1),
            },
            'trades': results,
        }, f, indent=2)
    print(f"\n  💾 Hasil disimpan ke: {out_path}")
    print("=" * 65)

    return results


if __name__ == "__main__":
    run_backtest()
