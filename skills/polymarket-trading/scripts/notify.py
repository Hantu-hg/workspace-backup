"""
Notifier untuk Genius Bot - Discord via openclaw CLI
"""
import subprocess, json

DISCORD_CHANNEL = "1487167221053657175"  # Trading notifications channel


def send_wa(message: str) -> bool:
    """
    Kirim notifikasi ke Discord channel via openclaw CLI.
    Nama fungsi dipertahankan agar kompatibel dengan kode yang sudah ada.
    """
    try:
        result = subprocess.run(
            [
                'openclaw', 'message', 'send',
                '--channel', 'discord',
                '--target', DISCORD_CHANNEL,
                '--message', message
            ],
            capture_output=True, text=True, timeout=15
        )
        return result.returncode == 0
    except Exception:
        return False


# Alias
send_discord = send_wa


def notify_order_placed(market, side, price, size, order_id, confidence=None):
    msg = f"""🎯 **ORDER PLACED!**

📊 Market: {market[:60]}
💼 Side: {side}
💰 Price: {price:.2f} | Size: ${size:.2f}
🆔 ID: ...{order_id[-10:]}"""
    if confidence is not None:
        msg += f"\n🧠 AI Confidence: {confidence}%"
    send_wa(msg)


def notify_mega_news_decision(market, execute, confidence, reasoning):
    """Kirim hasil MEGA_NEWS gate ke Discord."""
    icon = "✅" if execute else "⏭️"
    msg = f"""{icon} **MEGA_NEWS DECISION**

📊 Market: {market[:60]}
🧠 Confidence: {confidence}%
📝 Reasoning: {reasoning[:200]}"""
    send_wa(msg)


def notify_balance_low(balance):
    msg = f"""⚠️ **BALANCE RENDAH!**

💰 Balance: ${balance:.2f} USDC
⚡ Bot membutuhkan top-up untuk lanjut trading.

Deposit ke: 0x2755CA84807BAeDFb1D3E4839B04E6b7cC93A0F2"""
    send_wa(msg)


def notify_error(error_msg):
    msg = f"""❌ **BOT ERROR**

{error_msg[:200]}

Bot akan coba restart otomatis."""
    send_wa(msg)


def notify_daily_report(balance, total_trades, win_rate, profit):
    msg = f"""📊 **DAILY REPORT - Genius Bot**

💰 Balance: ${balance:.2f} USDC
📈 Total trades: {total_trades}
✅ Win rate: {win_rate}
💵 Total profit: {profit}

Bot tetap aktif 24/7 🤖"""
    send_wa(msg)


def notify_hot_markets(hot_markets: list):
    """Notif daftar hot markets dari world_events."""
    if not hot_markets:
        return
    lines = [f"🔥 **HOT MARKETS** (top {min(5, len(hot_markets))}):\n"]
    for i, m in enumerate(hot_markets[:5], 1):
        lines.append(
            f"{i}. [{m.get('trend_label','')}] {m['question'][:55]}\n"
            f"   YES: {m['yes_price']:.2f} | Vol: ${m.get('volume24h',0):,.0f}"
        )
    send_wa("\n".join(lines))
