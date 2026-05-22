"""
notify_discord.py — Kirim notifikasi Discord via openclaw CLI
=============================================================
Dipakai oleh safe_bot.py setelah sim order berhasil dicatat.
"""
import sys, subprocess

CHANNEL_ID = '1487167221053657175'


def send_discord(msg):
    """
    Kirim pesan ke Discord channel via openclaw message CLI.
    Return True kalau berhasil, False kalau gagal.
    """
    try:
        r = subprocess.run(
            ['openclaw', 'message', 'send',
             '--channel', 'discord',
             '--to', CHANNEL_ID,
             '--message', msg],
            capture_output=True, text=True, timeout=10
        )
        return r.returncode == 0
    except Exception as e:
        print(f"[notify_discord] send_discord error: {e}", file=sys.stderr)
        return False


if __name__ == '__main__':
    # Test: python3 notify_discord.py "pesan test"
    test_msg = sys.argv[1] if len(sys.argv) > 1 else "🔔 Test notif dari notify_discord.py"
    ok = send_discord(test_msg)
    print("OK" if ok else "FAIL")
