"""
PERFORMANCE TRACKER - Polymarket Sim Trade Analytics
=====================================================
Track setiap sim order, hitung statistik kinerja:
- Win rate, average profit, max drawdown, Sharpe ratio
- Simpan ke performance_v2.json
- Print summary tiap 10 cycle
"""
import json, os, math
from datetime import datetime

PERF_FILE = '/home/work/.openclaw/workspace/polymarket-bot/performance_v2.json'

# ─── DATA LAYER ───────────────────────────────────────────────────────────────

def _load():
    """Load data performa dari disk."""
    if os.path.exists(PERF_FILE):
        try:
            with open(PERF_FILE) as f:
                return json.load(f)
        except:
            pass
    return {
        'trades': [],          # list posisi sim
        'cycle_count': 0,
        'last_updated': None,
    }

def _save(data):
    """Simpan data performa ke disk."""
    data['last_updated'] = datetime.now().isoformat()
    with open(PERF_FILE, 'w') as f:
        json.dump(data, f, indent=2)

# ─── TRADE MANAGEMENT ─────────────────────────────────────────────────────────

def record_entry(market: str, rec: str, entry_price: float, size: float,
                 token_id: str, confidence: int = 0, edge: float = 0.0):
    """
    Catat posisi sim baru yang baru dimasukkan.
    status: 'open' | 'closed_win' | 'closed_loss'
    """
    data = _load()
    trade = {
        'id':          len(data['trades']) + 1,
        'market':      market[:60],
        'rec':         rec,               # YES / NO
        'entry_price': round(entry_price, 4),
        'size':        round(size, 2),
        'token_id':    token_id,
        'confidence':  confidence,
        'edge':        round(edge, 4),
        'entry_ts':    datetime.now().isoformat(),
        'current_price': entry_price,
        'pnl':         0.0,
        'pnl_pct':     0.0,
        'status':      'open',
        'exit_price':  None,
        'exit_ts':     None,
    }
    data['trades'].append(trade)
    _save(data)
    return trade['id']

def update_price(token_id: str, current_price: float):
    """Update harga terkini untuk semua posisi open dengan token_id ini."""
    data = _load()
    updated = False
    for t in data['trades']:
        if t['token_id'] == token_id and t['status'] == 'open':
            t['current_price'] = round(current_price, 4)
            invested = t['entry_price'] * t['size']
            curr_val = current_price * t['size']
            t['pnl']     = round(curr_val - invested, 4)
            t['pnl_pct'] = round((t['pnl'] / invested * 100) if invested > 0 else 0, 2)
            updated = True
    if updated:
        _save(data)

def close_trade(token_id: str, exit_price: float, reason: str = ''):
    """Tutup posisi (mark sebagai closed)."""
    data = _load()
    for t in data['trades']:
        if t['token_id'] == token_id and t['status'] == 'open':
            invested = t['entry_price'] * t['size']
            curr_val = exit_price * t['size']
            pnl = curr_val - invested
            t['exit_price']   = round(exit_price, 4)
            t['current_price'] = round(exit_price, 4)
            t['pnl']           = round(pnl, 4)
            t['pnl_pct']       = round((pnl / invested * 100) if invested > 0 else 0, 2)
            t['status']        = 'closed_win' if pnl >= 0 else 'closed_loss'
            t['exit_ts']       = datetime.now().isoformat()
            t['close_reason']  = reason
    _save(data)

def tick_cycle():
    """Increment cycle counter, return cycle number."""
    data = _load()
    data['cycle_count'] += 1
    _save(data)
    return data['cycle_count']

# ─── ANALYTICS ────────────────────────────────────────────────────────────────

def _calc_stats(trades):
    """Hitung statistik dari daftar trade."""
    if not trades:
        return {}

    closed   = [t for t in trades if t['status'].startswith('closed')]
    open_pos = [t for t in trades if t['status'] == 'open']

    wins   = [t for t in closed if t['status'] == 'closed_win']
    losses = [t for t in closed if t['status'] == 'closed_loss']

    total_pnl    = sum(t['pnl'] for t in trades)
    total_invest = sum(t['entry_price'] * t['size'] for t in trades)
    win_rate     = (len(wins) / len(closed) * 100) if closed else 0

    avg_win  = (sum(t['pnl'] for t in wins)   / len(wins))   if wins   else 0
    avg_loss = (sum(t['pnl'] for t in losses) / len(losses)) if losses else 0

    # Max drawdown: peak → trough kumulatif
    cumulative_pnls = []
    cum = 0
    for t in trades:
        cum += t['pnl']
        cumulative_pnls.append(cum)

    peak       = 0
    max_dd     = 0
    for val in cumulative_pnls:
        if val > peak:
            peak = val
        dd = peak - val
        if dd > max_dd:
            max_dd = dd

    # Sharpe ratio sederhana (annualized, risk-free=0)
    pnl_list = [t['pnl'] for t in trades]
    if len(pnl_list) > 1:
        mean_pnl = sum(pnl_list) / len(pnl_list)
        variance = sum((p - mean_pnl) ** 2 for p in pnl_list) / (len(pnl_list) - 1)
        std_pnl  = math.sqrt(variance) if variance > 0 else 0
        sharpe   = (mean_pnl / std_pnl) * math.sqrt(252) if std_pnl > 0 else 0
    else:
        sharpe = 0

    return {
        'total_trades':   len(trades),
        'open_positions': len(open_pos),
        'closed_trades':  len(closed),
        'wins':           len(wins),
        'losses':         len(losses),
        'win_rate':       round(win_rate, 1),
        'total_pnl':      round(total_pnl, 2),
        'total_invested': round(total_invest, 2),
        'total_return_pct': round((total_pnl / total_invest * 100) if total_invest > 0 else 0, 1),
        'avg_win':        round(avg_win, 2),
        'avg_loss':       round(avg_loss, 2),
        'max_drawdown':   round(max_dd, 2),
        'sharpe_ratio':   round(sharpe, 2),
    }

def get_summary():
    """Return dict statistik kinerja keseluruhan."""
    data   = _load()
    trades = data.get('trades', [])
    stats  = _calc_stats(trades)
    stats['cycle_count'] = data.get('cycle_count', 0)
    return stats

def get_open_positions():
    """Return list posisi yang masih terbuka."""
    data = _load()
    return [t for t in data.get('trades', []) if t['status'] == 'open']

def print_summary(force=False):
    """
    Print performance summary.
    Otomatis: tiap 10 cycle. Force: selalu print.
    """
    data  = _load()
    cycle = data.get('cycle_count', 0)

    if not force and (cycle % 10 != 0 or cycle == 0):
        return

    stats  = _calc_stats(data.get('trades', []))
    trades = data.get('trades', [])

    print("\n" + "═" * 58)
    print(f"  📊 PERFORMANCE TRACKER — Cycle #{cycle}")
    print("═" * 58)

    if not stats:
        print("  Belum ada data trade.")
        print("═" * 58)
        return

    print(f"  Total trades   : {stats['total_trades']} ({stats['open_positions']} open, {stats['closed_trades']} closed)")
    print(f"  Win / Loss     : {stats['wins']}W / {stats['losses']}L  → Win rate {stats['win_rate']:.1f}%")
    print(f"  Total invested : ${stats['total_invested']:.2f}")
    pnl_icon = '🟢' if stats['total_pnl'] >= 0 else '🔴'
    print(f"  {pnl_icon} Total P&L    : ${stats['total_pnl']:+.2f}  ({stats['total_return_pct']:+.1f}%)")
    print(f"  Avg win        : ${stats['avg_win']:+.2f} | Avg loss: ${stats['avg_loss']:+.2f}")
    print(f"  Max drawdown   : ${stats['max_drawdown']:.2f}")
    print(f"  Sharpe ratio   : {stats['sharpe_ratio']:.2f}")

    # Open positions
    open_pos = [t for t in trades if t['status'] == 'open']
    if open_pos:
        print(f"\n  📋 Open positions:")
        for p in open_pos:
            pnl_icon2 = '📈' if p['pnl'] >= 0 else '📉'
            print(f"     {pnl_icon2} {p['rec']} {p['market'][:38]}")
            print(f"        entry=${p['entry_price']:.3f} now=${p['current_price']:.3f} "
                  f"P&L=${p['pnl']:+.2f} ({p['pnl_pct']:+.1f}%)")

    # Last 3 closed
    closed = [t for t in trades if t['status'].startswith('closed')][-3:]
    if closed:
        print(f"\n  🗃️  Recent closed:")
        for c in closed:
            ico = '✅' if c['status'] == 'closed_win' else '❌'
            print(f"     {ico} {c['rec']} {c['market'][:38]}")
            print(f"        ${c['entry_price']:.3f}→${c.get('exit_price',0):.3f} "
                  f"P&L=${c['pnl']:+.2f} | {c.get('close_reason','')[:30]}")

    print("═" * 58)


# ─── DEMO / STANDALONE ────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("Performance Tracker — Demo Mode")
    print("Memuat data dari:", PERF_FILE)
    stats = get_summary()
    if not stats.get('total_trades'):
        print("Belum ada trade. Pakai record_entry() untuk mulai tracking.")
    else:
        print_summary(force=True)
        print(f"\nFull stats: {json.dumps(stats, indent=2)}")
