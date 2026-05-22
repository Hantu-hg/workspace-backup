#!/usr/bin/env python3
"""
Polymarket Bot — Paper Trading Accuracy Tracker
================================================
Cek prediksi sim bot vs hasil nyata market Polymarket.
Hitung win rate per kategori & kirim laporan ke Discord.

Usage:
    python3 accuracy_tracker.py          # run sekali
    python3 accuracy_tracker.py --summary  # tampilkan ringkasan saja
"""

import json
import os
import sys
import subprocess
import requests
from datetime import datetime

# ─── PATHS ────────────────────────────────────────────────────────────────────
BASE_DIR       = '/home/work/.openclaw/workspace/polymarket-bot'
TRACKER_FILE   = os.path.join(BASE_DIR, 'accuracy_results.jsonl')
SIM_STATE      = os.path.join(BASE_DIR, 'sim_state.json')
LEARNING_LOG   = os.path.join(BASE_DIR, 'learning_log.jsonl')
UPGRADE_LOG    = os.path.join(BASE_DIR, 'upgrade_log.md')

# ─── DISCORD ──────────────────────────────────────────────────────────────────
DISCORD_CHANNEL = '1487167221053657175'

# ─── CONSTANTS ────────────────────────────────────────────────────────────────
RESOLVED_YES_THRESHOLD = 0.95
RESOLVED_NO_THRESHOLD  = 0.05
LIVE_THRESHOLD         = 0.55   # target win rate untuk go-live


# ══════════════════════════════════════════════════════════════════════════════
# DATA LOADING
# ══════════════════════════════════════════════════════════════════════════════

def load_all_sim_orders() -> list:
    """
    Kumpulkan semua sim orders dari dua sumber:
      1. sim_state.json → posisi aktif saat ini
      2. learning_log.jsonl → riwayat ORDER yang sudah dicatat bot
    Deduplicate berdasarkan market[:50] supaya tidak double-check.
    """
    orders  = []
    seen    = set()

    # ── 1. sim_state.json ──────────────────────────────────────────────────────
    if os.path.exists(SIM_STATE):
        try:
            with open(SIM_STATE) as f:
                state = json.load(f)
            for p in state.get('sim_positions', []):
                mkey = p.get('market', '')[:50]
                if mkey in seen:
                    continue
                seen.add(mkey)
                orders.append({
                    'market'  : p.get('market', ''),
                    'rec'     : p.get('rec', ''),
                    'entry'   : float(p.get('entry', 0.5)),
                    'size'    : float(p.get('size', 5)),
                    'token_id': p.get('token_id', ''),
                    'category': p.get('category', 'UNKNOWN'),
                    'ts'      : p.get('ts', ''),
                    'source'  : 'sim_state',
                })
        except Exception as e:
            print(f"  ⚠️  Error reading sim_state.json: {e}")

    # ── 2. learning_log.jsonl ─────────────────────────────────────────────────
    if os.path.exists(LEARNING_LOG):
        try:
            with open(LEARNING_LOG) as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        e = json.loads(line)
                    except json.JSONDecodeError:
                        continue

                    if e.get('type') not in ('ORDER',):
                        continue

                    mkey = e.get('market', '')[:50]
                    if mkey in seen:
                        continue
                    seen.add(mkey)
                    orders.append({
                        'market'  : e.get('market', ''),
                        'rec'     : e.get('rec', ''),
                        'entry'   : float(e.get('yes_price', 0.5)),
                        'size'    : float(e.get('kelly_size', 5)),
                        'token_id': e.get('token_id', ''),
                        'category': e.get('category', 'UNKNOWN'),
                        'ts'      : e.get('ts', ''),
                        'source'  : 'learning_log',
                    })
        except Exception as e:
            print(f"  ⚠️  Error reading learning_log.jsonl: {e}")

    return orders


def load_existing_results() -> list:
    """Load hasil yang sudah dicatat sebelumnya di accuracy_results.jsonl."""
    results = []
    if not os.path.exists(TRACKER_FILE):
        return results
    with open(TRACKER_FILE) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                results.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return results


# ══════════════════════════════════════════════════════════════════════════════
# MARKET RESOLUTION CHECK
# ══════════════════════════════════════════════════════════════════════════════

def _check_via_clob(token_id: str):
    """
    Method 1: Cek harga terakhir via CLOB API.
    Return (resolved: bool, outcome: str|None, price: float|None)
    """
    if not token_id:
        return False, None, None
    try:
        r = requests.get(
            f'https://clob.polymarket.com/last-trade-price?token_id={token_id}',
            timeout=6,
        )
        r.raise_for_status()
        price = float(r.json().get('price', 0.5))
        if price >= RESOLVED_YES_THRESHOLD:
            return True, 'YES', price
        if price <= RESOLVED_NO_THRESHOLD:
            return True, 'NO', price
    except Exception:
        pass
    return False, None, None


def _check_via_gamma(market_question: str):
    """
    Method 2: Cek via Gamma API (closed=true markets).
    Return (resolved: bool, outcome: str|None, price: float|None)
    """
    try:
        # Ambil kata-kata bermakna (len > 3) dari pertanyaan
        words = [w for w in market_question.lower().split() if len(w) > 3][:5]
        if not words:
            return False, None, None

        query = '+'.join(words)
        r = requests.get(
            f'https://gamma-api.polymarket.com/markets'
            f'?search={query}&closed=true&limit=5',
            timeout=6,
        )
        r.raise_for_status()
        markets = r.json()

        if not isinstance(markets, list):
            return False, None, None

        for m in markets:
            q_lower = m.get('question', '').lower()
            # Minimal 3 dari 5 kata kunci cocok
            if sum(1 for w in words if w in q_lower) < 3:
                continue
            if not (m.get('closed') or m.get('resolved')):
                continue
            try:
                prices = json.loads(m.get('outcomePrices', '[0.5,0.5]'))
                yp = float(prices[0])
            except (json.JSONDecodeError, ValueError, IndexError):
                continue

            if yp >= RESOLVED_YES_THRESHOLD:
                return True, 'YES', yp
            if yp <= RESOLVED_NO_THRESHOLD:
                return True, 'NO', yp
    except Exception:
        pass
    return False, None, None


def check_resolved(token_id: str, market_question: str):
    """
    Cek apakah market sudah resolve.
    Coba CLOB dulu, fallback ke Gamma.
    Return (resolved: bool, outcome: str|None, final_price: float|None)
    """
    # Method 1: CLOB
    resolved, outcome, price = _check_via_clob(token_id)
    if resolved:
        return resolved, outcome, price

    # Method 2: Gamma
    resolved, outcome, price = _check_via_gamma(market_question)
    return resolved, outcome, price


# ══════════════════════════════════════════════════════════════════════════════
# RESULT PERSISTENCE
# ══════════════════════════════════════════════════════════════════════════════

def save_result(result: dict):
    """Append satu result ke TRACKER_FILE."""
    with open(TRACKER_FILE, 'a') as f:
        f.write(json.dumps(result) + '\n')


# ══════════════════════════════════════════════════════════════════════════════
# WIN RATE CALCULATION
# ══════════════════════════════════════════════════════════════════════════════

def calculate_win_rate(results: list | None = None) -> dict:
    """
    Hitung win rate per kategori dari accuracy_results.jsonl.
    Return dict: { category: { win_rate, wins, total, avg_pnl } }
    """
    if results is None:
        results = load_existing_results()
    if not results:
        return {}

    cats: dict = {}
    for r in results:
        cat = r.get('category', 'UNKNOWN')
        if cat not in cats:
            cats[cat] = {'total': 0, 'wins': 0, 'pnl_sum': 0.0}
        cats[cat]['total']   += 1
        cats[cat]['wins']    += 1 if r.get('correct') else 0
        cats[cat]['pnl_sum'] += float(r.get('pnl_pct', 0))

    summary = {}
    for cat, d in cats.items():
        t  = d['total']
        wr = d['wins'] / t if t > 0 else 0.0
        summary[cat] = {
            'win_rate': round(wr, 3),
            'wins'    : d['wins'],
            'total'   : t,
            'avg_pnl' : round(d['pnl_sum'] / t, 2) if t > 0 else 0.0,
        }
    return summary


def overall_stats(summary: dict) -> tuple:
    """Return (total_resolved, total_wins, overall_win_rate)."""
    total = sum(d['total'] for d in summary.values())
    wins  = sum(d['wins']  for d in summary.values())
    wr    = wins / total if total > 0 else 0.0
    return total, wins, wr


# ══════════════════════════════════════════════════════════════════════════════
# DISCORD NOTIFICATION
# ══════════════════════════════════════════════════════════════════════════════

def notify_discord(message: str):
    """Kirim pesan ke Discord via openclaw CLI (fire-and-forget)."""
    try:
        subprocess.Popen(
            [
                'python3', '-c',
                f'import subprocess; subprocess.run(['
                f'"openclaw","message","send",'
                f'"--channel","discord",'
                f'"--to","{DISCORD_CHANNEL}",'
                f'"--message",{repr(message)}'
                f'], timeout=10)',
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception as e:
        print(f"  ⚠️  Discord notify error: {e}")


# ══════════════════════════════════════════════════════════════════════════════
# MAIN ACCURACY CHECK
# ══════════════════════════════════════════════════════════════════════════════

def run_accuracy_check() -> dict:
    """
    Main function — scan semua sim orders, cek resolusi, catat hasil baru,
    hitung win rate, kirim Discord jika ada market baru yang resolve.
    Return: summary dict per kategori.
    """
    print(f"\n🔍 Accuracy Check — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print('─' * 60)

    orders   = load_all_sim_orders()
    existing = {r['market'][:50] for r in load_existing_results()}

    print(f"   📋 Total sim orders found : {len(orders)}")
    print(f"   📁 Already tracked        : {len(existing)}")
    print(f"   🔎 To check               : {len([o for o in orders if o['market'][:50] not in existing])}")
    print()

    new_results: list = []

    for order in orders:
        market = order['market']
        mkey   = market[:50]

        if mkey in existing:
            continue  # sudah pernah dicatat — skip

        token_id = order.get('token_id', '')
        print(f"   ⏳ Checking: {mkey}...")

        resolved, outcome, final_price = check_resolved(token_id, market)

        if not resolved:
            print(f"      ↳ Belum resolve")
            continue

        predicted = order['rec']
        correct   = (predicted == outcome)
        entry     = order.get('entry', 0.5)
        pnl_pct   = round(((final_price - entry) / entry * 100) if entry > 0 else 0.0, 2)

        result = {
            'ts'         : datetime.now().isoformat(),
            'market'     : market[:80],
            'category'   : order.get('category', 'UNKNOWN'),
            'predicted'  : predicted,
            'actual'     : outcome,
            'correct'    : correct,
            'entry'      : entry,
            'final_price': final_price,
            'pnl_pct'    : pnl_pct,
            'source'     : order.get('source', 'unknown'),
            'entry_ts'   : order.get('ts', ''),
        }

        save_result(result)
        new_results.append(result)
        existing.add(mkey)   # prevent double-save in same run

        icon = '✅' if correct else '❌'
        print(f"      {icon} predicted={predicted} | actual={outcome} | pnl={pnl_pct:+.1f}%")

    # ── Hitung win rate (include semua hasil, tidak hanya yang baru) ──────────
    all_results = load_existing_results()
    summary     = calculate_win_rate(all_results)
    total, wins, overall_wr = overall_stats(summary)

    # ── Print summary ─────────────────────────────────────────────────────────
    print()
    if new_results:
        new_wins = sum(1 for r in new_results if r['correct'])
        print(f"🆕 {len(new_results)} market baru resolve → "
              f"✅ {new_wins} benar | ❌ {len(new_results)-new_wins} salah")
    else:
        print('ℹ️  Tidak ada market baru yang resolve.')

    if summary:
        print()
        print('📊 Win Rate Per Kategori:')
        print(f"   {'Kategori':<20} {'Win Rate':>9}  {'W/T':>7}  {'Avg PnL':>9}")
        print(f"   {'─'*20}  {'─'*9}  {'─'*7}  {'─'*9}")
        for cat, d in sorted(summary.items()):
            bar = '🟢' if d['win_rate'] >= LIVE_THRESHOLD else '🔴'
            print(f"   {bar} {cat:<19} {d['win_rate']:>8.0%}  "
                  f"{d['wins']}/{d['total']:>3}    {d['avg_pnl']:>+8.1f}%")
        print()
        if overall_wr >= LIVE_THRESHOLD:
            print(f"🚀 OVERALL WIN RATE: {overall_wr:.0%} ({wins}/{total}) — BOT SIAP LIVE!")
        else:
            print(f"📊 OVERALL WIN RATE: {overall_wr:.0%} ({wins}/{total}) "
                  f"(target: {LIVE_THRESHOLD:.0%})")

    # ── Kirim Discord kalau ada market baru yang resolve ──────────────────────
    if new_results:
        _send_discord_report(new_results, summary, total, wins, overall_wr)

    return summary


# ══════════════════════════════════════════════════════════════════════════════
# DISCORD REPORT BUILDER
# ══════════════════════════════════════════════════════════════════════════════

def _send_discord_report(new_results: list, summary: dict,
                         total: int, wins: int, overall_wr: float):
    """Bangun dan kirim Discord message untuk market yang baru resolve."""
    new_wins = sum(1 for r in new_results if r['correct'])

    msg  = f"📊 **ACCURACY REPORT — {len(new_results)} market baru resolve!**\n"
    msg += f"✅ Benar: {new_wins} | ❌ Salah: {len(new_results)-new_wins}\n\n"

    for r in new_results:
        icon  = '✅' if r['correct'] else '❌'
        cat   = r.get('category', 'UNKNOWN')
        msg  += f"{icon} **{r['market'][:50]}**\n"
        msg  += (f"   Prediksi: `{r['predicted']}` | Hasil: `{r['actual']}` | "
                 f"PnL: `{r['pnl_pct']:+.1f}%` | _{cat}_\n\n")

    msg += "📈 **Win Rate Per Kategori:**\n"
    for cat, d in sorted(summary.items()):
        bar  = '🟢' if d['win_rate'] >= LIVE_THRESHOLD else '🔴'
        msg += (f"{bar} `{cat}`: {d['wins']}/{d['total']} "
                f"({d['win_rate']:.0%}) | avg PnL: {d['avg_pnl']:+.1f}%\n")

    msg += "\n"
    if overall_wr >= LIVE_THRESHOLD:
        msg += f"🚀 **OVERALL WIN RATE: {overall_wr:.0%} ({wins}/{total}) — BOT SIAP LIVE!**"
    else:
        msg += (f"📊 **OVERALL WIN RATE: {overall_wr:.0%} ({wins}/{total}) "
                f"(target: {LIVE_THRESHOLD:.0%})**")

    print('\n📤 Sending Discord report...')
    notify_discord(msg)


# ══════════════════════════════════════════════════════════════════════════════
# SUMMARY-ONLY MODE
# ══════════════════════════════════════════════════════════════════════════════

def print_summary_only():
    """Tampilkan win rate dari hasil yang sudah ada tanpa cek API."""
    print(f"\n📊 Accuracy Summary — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print('─' * 60)

    results = load_existing_results()
    if not results:
        print('  (Belum ada hasil yang dicatat di accuracy_results.jsonl)')
        return {}

    summary = calculate_win_rate(results)
    total, wins, overall_wr = overall_stats(summary)

    print(f"  Total resolved tracked : {total}")
    print(f"  Total wins             : {wins}")
    print()
    print(f"  {'Kategori':<20} {'Win Rate':>9}  {'W/T':>7}  {'Avg PnL':>9}")
    print(f"  {'─'*20}  {'─'*9}  {'─'*7}  {'─'*9}")
    for cat, d in sorted(summary.items()):
        bar = '🟢' if d['win_rate'] >= LIVE_THRESHOLD else '🔴'
        print(f"  {bar} {cat:<19} {d['win_rate']:>8.0%}  "
              f"{d['wins']}/{d['total']:>3}    {d['avg_pnl']:>+8.1f}%")
    print()
    if overall_wr >= LIVE_THRESHOLD:
        print(f"  🚀 OVERALL: {overall_wr:.0%} ({wins}/{total}) — BOT SIAP LIVE!")
    else:
        print(f"  📊 OVERALL: {overall_wr:.0%} ({wins}/{total}) "
              f"(target: {LIVE_THRESHOLD:.0%})")
    return summary


# ══════════════════════════════════════════════════════════════════════════════
# ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == '__main__':
    if '--summary' in sys.argv or '-s' in sys.argv:
        print_summary_only()
    else:
        summary = run_accuracy_check()
        if summary:
            print()
