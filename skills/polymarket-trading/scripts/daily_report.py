"""
DAILY REPORT + BALANCE ALERT - #5 #6
Kirim laporan harian ke Discord jam 08.00 dan alert kalau balance drop > 20%
Jalan sebagai PM2 process terpisah: report-daemon
"""
import time, json, os, subprocess, urllib3, httpx
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()
urllib3.disable_warnings()

from notify import send_wa
from order_engine import make_client, get_balance, get_open_orders

REPORT_HOUR      = 8      # jam 08.00 pagi
BALANCE_ALERT_PCT = 0.20  # alert kalau balance drop > 20% dalam 1 hari
CHECK_INTERVAL   = 300    # cek tiap 5 menit
BALANCE_FILE     = '/home/work/.openclaw/workspace/polymarket-bot/balance_history.json'
PERF_FILE        = '/home/work/.openclaw/workspace/polymarket-bot/performance.json'


def load_balance_history() -> list:
    try:
        with open(BALANCE_FILE) as f:
            return json.load(f)
    except:
        return []


def save_balance_history(history: list):
    with open(BALANCE_FILE, 'w') as f:
        json.dump(history[-288:], f)  # keep 24 jam (tiap 5 menit = 288 records)


def record_balance(balance: float):
    history = load_balance_history()
    history.append({
        'balance': balance,
        'time': datetime.now().isoformat()
    })
    save_balance_history(history)


def load_perf() -> dict:
    try:
        with open(PERF_FILE) as f:
            return json.load(f)
    except:
        return {'orders': [], 'stats': {'wins': 0, 'losses': 0, 'profit': 0.0}}


def build_daily_report(balance: float, open_orders: list) -> str:
    perf = load_perf()
    stats = perf.get('stats', {})
    orders = perf.get('orders', [])

    total = stats.get('wins', 0) + stats.get('losses', 0)
    win_rate = f"{stats.get('wins',0)/total:.0%}" if total > 0 else "N/A"
    profit = stats.get('profit', 0.0)

    # Orders dari 24 jam terakhir
    today = datetime.now().strftime('%Y-%m-%d')
    today_orders = [o for o in orders if o.get('timestamp', '').startswith(today)]

    # Balance history untuk cek perubahan
    history = load_balance_history()
    balance_24h_ago = history[0]['balance'] if history else balance
    balance_change = balance - balance_24h_ago
    change_icon = "📈" if balance_change >= 0 else "📉"

    # Recent orders
    recent_lines = []
    for o in orders[-5:]:
        status = o.get('status', 'open')
        pnl    = o.get('pnl', 0)
        icon   = "✅" if pnl > 0 else ("❌" if pnl < 0 else "⏳")
        recent_lines.append(
            f"{icon} {o.get('market','?')[:35]} | ${o.get('size',0):.0f} @ {o.get('price',0):.2f}"
        )

    report = f"""📊 **DAILY REPORT - Genius Bot**
━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🕐 {datetime.now().strftime('%Y-%m-%d %H:%M')} JST

💰 **Balance:** ${balance:.2f} USDC
{change_icon} **24h Change:** ${balance_change:+.2f} USDC

📈 **Performance:**
• Total trades: {total}
• Today's trades: {len(today_orders)}
• Win rate: {win_rate}
• Total P&L: ${profit:+.2f}

📋 **Open Positions:** {len(open_orders)}/3

🎯 **Recent Orders:**
{chr(10).join(recent_lines) if recent_lines else '  (none yet)'}

🤖 Genius Bot tetap aktif 24/7
📡 News Daemon: scanning 43 queries/30min"""

    return report


def check_balance_alert(balance: float, notify: bool = True) -> bool:
    """Cek apakah balance drop > 20% dari 24 jam lalu. Return True kalau alert."""
    history = load_balance_history()
    if len(history) < 12:  # belum cukup data (< 1 jam)
        return False

    # Cari balance 24 jam lalu
    balance_24h = None
    now = datetime.now()
    for entry in reversed(history):
        try:
            t = datetime.fromisoformat(entry['time'])
            if (now - t).total_seconds() >= 86400:
                balance_24h = entry['balance']
                break
        except:
            pass

    if balance_24h is None or balance_24h == 0:
        return False

    drop_pct = (balance_24h - balance) / balance_24h
    if drop_pct >= BALANCE_ALERT_PCT:
        if notify:
            send_wa(
                f"⚠️ **BALANCE ALERT!**\n\n"
                f"Balance drop **{drop_pct:.0%}** dalam 24 jam!\n"
                f"• 24h lalu: ${balance_24h:.2f}\n"
                f"• Sekarang: ${balance:.2f}\n"
                f"• Drop: ${balance_24h - balance:.2f}\n\n"
                f"Bot tetap jalan tapi monitor trading ya!"
            )
        return True
    return False


def log(msg):
    ts = datetime.now().strftime('%H:%M:%S')
    print(f"[{ts}] {msg}", flush=True)


def main():
    log("=" * 55)
    log("  📊 REPORT DAEMON - Daily Report + Balance Alert")
    log(f"  Report time: {REPORT_HOUR:02d}:00 | Alert threshold: {BALANCE_ALERT_PCT:.0%}")
    log(f"  Check interval: {CHECK_INTERVAL}s")
    log("=" * 55)

    last_report_date = None
    client = make_client()

    while True:
        try:
            now = datetime.now()

            # Refresh client tiap jam
            if now.minute == 0:
                try:
                    client = make_client()
                except:
                    pass

            # Get balance
            try:
                balance = get_balance(client)
                open_orders = get_open_orders(client)
            except Exception as e:
                log(f"Balance fetch error: {e}")
                time.sleep(CHECK_INTERVAL)
                continue

            # Record balance history
            record_balance(balance)
            log(f"💰 Balance: ${balance:.2f} | Orders: {len(open_orders)}")

            # #6 Balance drop alert
            alerted = check_balance_alert(balance, notify=True)
            if alerted:
                log("⚠️  Balance alert triggered!")

            # #5 Daily report jam 08.00
            today = now.strftime('%Y-%m-%d')
            if now.hour == REPORT_HOUR and last_report_date != today:
                log("📊 Sending daily report...")
                report = build_daily_report(balance, open_orders)
                send_wa(report)
                last_report_date = today
                log("✅ Daily report sent!")

        except Exception as e:
            log(f"Report daemon error: {e}")

        time.sleep(CHECK_INTERVAL)


if __name__ == "__main__":
    main()
