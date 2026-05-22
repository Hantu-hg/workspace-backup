## 2026-04-08 — UPGRADE v9 (ACCURACY TRACKER)

### Paper Trading Accuracy Tracker

| # | Fitur | File | Detail |
|---|-------|------|--------|
| 1 | **Accuracy Tracker** | `accuracy_tracker.py` | Scan semua sim_positions dari `sim_state.json` & `learning_log.jsonl`. Cek resolusi via CLOB API (`last-trade-price`) + fallback Gamma API. Hitung win rate per kategori + avg PnL. Kirim laporan Discord otomatis kalau ada market baru yang resolve. |
| 2 | **Cron Job Harian** | `crontab` | Auto-run `accuracy_tracker.py` setiap hari jam 09:00 WIB (02:00 UTC). Output di-append ke `accuracy_tracker.log`. |
| 3 | **Integrasi safe_bot.py** | `safe_bot.py` | Di `check_resolved_positions()`: setelah market resolve, trigger `accuracy_tracker.py` via `subprocess.Popen` (async/background). |

### File Baru
- `accuracy_tracker.py` — main tracker (dual-source load, dual-method resolve check, per-category win rate)
- `accuracy_results.jsonl` — hasil per market (dibuat otomatis saat ada market yang resolve)
- `accuracy_tracker.log` — log output dari cron job harian

### Perubahan safe_bot.py
| Bagian | Perubahan |
|--------|-----------|
| Import | + `try: import accuracy_tracker` (flag `_ACCURACY_TRACKER_AVAILABLE`) |
| `check_resolved_positions()` | + trigger `accuracy_tracker.py` via subprocess setelah tiap market resolve |

### Cara Pakai
```bash
# Run manual
python3 accuracy_tracker.py

# Lihat ringkasan saja (tanpa cek API)
python3 accuracy_tracker.py --summary

# Lihat log cron
tail -f accuracy_tracker.log
```

### Status
- ✅ `python3 accuracy_tracker.py` — 5 market dicek, API call berhasil
- ✅ `python3 -c "import safe_bot; print(safe_bot._ACCURACY_TRACKER_AVAILABLE)"` → True
- ✅ Cron job terpasang: `0 2 * * *` (09:00 WIB)
- ✅ `SIMULATION_MODE = True` tidak diubah

---

| 2026-04-04 | Tidak ada perubahan threshold | Skip rate 82.3% (51/62) — dalam rentang normal 50-85%, tidak memenuhi syarat adjustment. Order rate 17.7% (11 orders). |
| 2026-04-05 | Tidak ada perubahan threshold | Skip rate 81.0% (85/105) — dalam rentang normal 50-85%, tidak memenuhi syarat adjustment. Order rate 19.0% (20 orders). |
| 2026-04-06 | Tidak ada perubahan threshold | Skip rate 81.8% (99/121) — dalam rentang normal 50-85%, tidak memenuhi syarat adjustment. Order rate 18.2% (22 orders). |

| 2026-04-07 05:00 JST | Tidak ada perubahan threshold | Skip rate 81.8% (200 entry terakhir: 99 skip, 22 order) — di antara 50%-85%, threshold tetap. pm2 restart safe-bot dilakukan. |

## 2026-04-08 — UPGRADE v8 (PRO LEVEL)

### 3 Fitur Baru

| # | Fitur | File | Detail |
|---|-------|------|--------|
| 1 | **Global Event Calendar** | `event_calendar.py` | Deteksi event besar (geopolitik/politik/ekonomi) dalam 48-72 jam ke depan via `gsk search`. Urgency: HIGH (+15 conf), MEDIUM (+8 conf), LOW (+3 conf). Terintegrasi ke `analyze_smart()` — boost conf sebelum decision logic. |
| 2 | **Order Book Analysis** | `orderbook_analyzer.py` | Fetch CLOB order book dari `clob.polymarket.com/book`. Hitung bid/ask ratio & spread. Strong bid pressure (>65%) + tight spread (<0.03): +10 conf BUY. Strong ask pressure (<35%): -10 conf. Pass `yes_token_id` ke `analyze_smart()` sebagai param baru. |
| 3 | **Self-Learning Win Rate Tracker** | `self_learner.py` | Catat setiap resolusi market ke `resolved_markets.jsonl`. Auto-adjust threshold per kategori: win rate <40% → +3 conf threshold, >65% → -2 threshold. Threshold disimpan di `learned_thresholds.json`. Override `CATEGORIES` min_conf di startup. Report tiap 20 cycle. |

### Perubahan File

| File | Perubahan |
|------|-----------|
| `smart_analyzer.py` | + import `event_calendar`, `orderbook_analyzer`; + param `yes_token_id=None`; + Event Calendar boost sebelum weighted avg; + OrderBook adj di decision logic YES/NO; fix bug `d1:.3f` → `d1_str` di `apply_momentum_filter` |
| `safe_bot.py` | + import `self_learner`; + `record_resolution()` di `check_resolved_positions()`; + learned threshold override di startup; + print_learning_report tiap 20 cycle; + pass `yes_token_id` ke `analyze_smart()` |

### Status
- ✅ `python3 -c "import smart_analyzer, safe_bot, event_calendar, orderbook_analyzer, self_learner; print('All v8 OK')"`
- ✅ PM2 online, bot berjalan normal (cycle 1 sukses)
- ✅ Self-Learning report muncul di startup
- ✅ Bug pre-existing `apply_momentum_filter` (d1=None format) ikut di-fix

---

## 2026-04-07 19:30 JST — UPGRADE v6 (Learning Edition)

### Perubahan safe_bot.py v5 → v6

| # | Fitur | Detail |
|---|-------|--------|
| 1 | **Always Scan** | Bot SELALU scan & analisa semua market meski `slots=0`. Flag `can_order` membedakan "analisa" (selalu) vs "order" (hanya kalau slot tersedia). Bot tidak berhenti di `continue` ketika posisi penuh — lanjut analisa untuk belajar. |
| 2 | **Daily Learning Auto-Save** | File baru: `daily_learning.jsonl` — 1 baris JSON per hari berisi `total_analyses, orders, skips, skip_rate, avg_score, avg_conf, top_skip_reason`. Disimpan otomatis setiap kali hari berganti (deteksi via `date.today()`). Fungsi: `_update_daily_stats()`, `_flush_daily_learning()`. |
| 3 | **Market Watchlist** | File baru: `watchlist.json` — bot menyimpan market bagus yang di-skip karena `no_slot` (bukan karena confidence rendah). Saat slot kosong, market di watchlist diprioritaskan (`get_watchlist_priority()`). Entry dihapus dari watchlist setelah order berhasil (`remove_from_watchlist()`). |
| 4 | **Fix Duplicate Order** | Cek `sim_positions` sebelum order menggunakan `mkey = q[:40]`. Market yang sudah ada posisi di-skip langsung tanpa analisa ulang. Juga cek `open_orders` (real). |
| 5 | **Watchlist Priority** | Saat `can_order=True`, candidates di-reorder supaya watchlist markets tampil duluan sebelum yang baru. |
| 6 | **File Baru** | `daily_learning.jsonl`, `watchlist.json` dibuat. Konstanta path: `DAILY_LEARNING_FILE`, `WATCHLIST_FILE`, `SIM_STATE_FILE` dipindah ke level module. |

### Status setelah upgrade
- `pm2 restart safe-bot` berhasil
- Bot v6 jalan dengan banner `SAFE BOT v6 | 🔵 SIMULATION | ALWAYS LEARNING`
- Slot: 3 tersedia (2 posisi aktif dari 5 max)
- Duplikat check bekerja: skip `US x Iran ceasefire by April 30?` dan `Gavin Newsom` yang sudah di posisi
- `SIMULATION_MODE = True` tidak diubah

---

## 2026-04-08 01:30 JST — UPGRADE v6.5 (5 Fitur Baru)

### Perubahan smart_analyzer.py

| # | Fitur | Detail |
|---|-------|--------|
| 1 | **Social Sentiment Layer 4** | Fungsi `get_social_sentiment(question)` — query gsk search: `"{question} twitter reddit sentiment 2026"`. Parse bullish (surge, likely, confirmed, yes, up, win, happening...) vs bearish (unlikely, no, down, fail, lose, cancelled, delayed...). Return prob 0.25–0.75. Aktif kalau sources_with_signal < 2 ATAU std dev prob > 0.15. Weight = 0.25 di weighted average. |
| 2 | **Price Anomaly Detector** | Fungsi `detect_price_anomaly(yes_price, d1, d7)`. Return: `SUSPICIOUS_PUMP` (d1>5%), `SUSPICIOUS_DUMP` (d1<-5%), `OVERBOUGHT` (d7>15%) → skip langsung, `OVERSOLD` (d7<-15%). Di `analyze_smart()`: OVERBOUGHT → return SKIP; SUSPICIOUS_PUMP → conf dikurangi 20%. |

### Perubahan safe_bot.py

| # | Fitur | Detail |
|---|-------|--------|
| 3 | **Correlation Tracker** | Fungsi `check_correlation(new_market, sim_positions)`. 7 grup: iran, ukraine, trump, harris, newsom, biden, vance. Kalau ≥ 2 posisi di grup sama → return True. Di main loop: kalau correlated → size * 0.50. Log: `"⚠️ Correlated market — size reduced 50%"`. |
| 4 | **Stop Loss Auto-Close** | Di `check_resolved_positions()`: kalau `current < entry * 0.60` (loss >40%) → close sim position, log `"🛑 STOP LOSS"`, catat ke learning_log sebagai `type='STOP_LOSS'`, hapus dari sim_positions. |
| 5 | **Discord Notifikasi** | File baru `notify_discord.py` (fungsi `send_discord()` via `openclaw message send --channel discord --to 1487167221053657175`). Di safe_bot.py, setelah sim order dicatat → `subprocess.Popen` kirim notif format: `🎯 SIM ORDER BARU! / 📊 {market} / {rec} @ {price} / conf / score / category`. |

### File Baru
- `notify_discord.py` — Discord notification wrapper via openclaw CLI

### Status setelah upgrade v6.5
- `python3 -c "import smart_analyzer, safe_bot; print('All OK')"` → **All OK**
- `pm2 restart safe-bot` → **online** (pid 763035)
- Bot jalan normal, 4 kandidat diproses, no crash baru
- `SIMULATION_MODE = True` tidak diubah

| 2026-04-08 05:00 JST | Turunkan SPORTS_SEASON min_conf 80→78 (safe_bot.py) dan 70→68 (self_learner.py) | Skip rate SPORTS_SEASON = 100% (41/41 skip, 0 order sepanjang sejarah). Self_learner override aktif dengan default 70% sementara smart_analyzer menghasilkan conf 66% — selalu di bawah threshold. Turunkan 2 poin sesuai aturan auto-upgrade. Juga clear __pycache__ stale yang menyebabkan TypeError d1=None di pm2. Bot online ✅. |
