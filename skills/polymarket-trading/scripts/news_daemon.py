"""
NEWS DAEMON - Background process yang scan berita global tiap 30 menit
Jalan terpisah dari genius_bot, tulis ke news_cache.json
genius_bot tinggal baca cache → tidak perlu scan tiap cycle
"""
import time, json, subprocess
from datetime import datetime
from pathlib import Path
from news_brain import run_full_scan, print_dashboard, CACHE_FILE
from notify import send_wa

SCAN_INTERVAL = 1800   # 30 menit
NOTIFY_INTERVAL = 3    # notif Discord tiap 3x scan (1.5 jam)

def log(msg):
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)

def build_discord_summary(report: dict) -> str:
    """Buat ringkasan intelligence untuk Discord."""
    ts    = report.get("timestamp", "?")
    n_q   = report.get("queries_run", 0)
    n_top = report.get("topics_detected", 0)
    tops  = report.get("top_topics", [])

    lines = [
        f"📡 **GLOBAL NEWS INTELLIGENCE UPDATE**",
        f"🕐 {ts} | {n_q} queries | {n_top} topics detected",
        "",
        "**🏆 Top Trending Topics:**",
    ]
    for t in tops[:8]:
        icon = "📈" if t["sentiment"] == "bullish" else ("📉" if t["sentiment"] == "bearish" else "➖")
        mentions = t.get("mentions", 0)
        conf     = t.get("confidence", 0)
        bar      = "█" * min(mentions, 8)
        lines.append(f"{icon} **{t['tag']}** `{bar}` {t['sentiment']} | conf={conf}%")

    lines.append("")
    lines.append("🤖 genius-bot akan pakai data ini untuk trading signals.")
    return "\n".join(lines)


def main():
    log("=" * 60)
    log("  📡 NEWS DAEMON - Global Intelligence Scanner")
    log(f"  Scan interval: {SCAN_INTERVAL//60} menit")
    log(f"  Queries per scan: 44")
    log(f"  Cache: {CACHE_FILE}")
    log("=" * 60)

    scan_count = 0

    while True:
        scan_count += 1
        log(f"\n🔄 Scan #{scan_count} dimulai...")

        try:
            report = run_full_scan(verbose=True)
            print_dashboard(report)
            log(f"✅ Scan #{scan_count} selesai — {report.get('topics_detected',0)} topics")

            # Notif Discord tiap beberapa scan
            if scan_count % NOTIFY_INTERVAL == 1:
                summary = build_discord_summary(report)
                send_wa(summary)
                log("📨 Intelligence report dikirim ke Discord")

        except Exception as e:
            log(f"❌ Scan error: {e}")
            import traceback
            traceback.print_exc()

        log(f"💤 Scan berikutnya dalam {SCAN_INTERVAL//60} menit...")
        time.sleep(SCAN_INTERVAL)


if __name__ == "__main__":
    main()
