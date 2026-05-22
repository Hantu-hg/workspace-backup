# Polymarket Trading Bot — Professional Algo Trading System

## Deskripsi
Bot trading otomatis untuk Polymarket prediction markets dengan:
- 4-Layer AI Analysis (Wikipedia + Context + News + Social)
- Risk Management (Anomaly Detection + Correlation + Stop Loss)
- Self-Learning Win Rate Tracker
- Event Calendar + Order Book Analysis
- Accuracy Tracker + Auto-upgrade

## Kapan Pakai Skill Ini
- User minta bot trading Polymarket
- User mau passive income dari prediction markets
- User butuh algo trading system yang pintar

## File Structure
```
polymarket-bot/
├── safe_bot.py              # Main bot (SIMULATION_MODE)
├── smart_analyzer.py        # 4-layer AI analysis
├── accuracy_tracker.py      # Win rate tracker
├── event_calendar.py        # Global event detection
├── orderbook_analyzer.py    # CLOB bid/ask analysis
├── self_learner.py          # Auto-adjust thresholds
├── geopolitik_brain.py      # Geopolitical specialist
├── notify_discord.py        # Discord notifications
├── performance_tracker.py   # P&L tracking
├── sim_state.json           # Persistent state
├── learning_log.jsonl       # All analyses
├── accuracy_results.jsonl   # Prediction results
└── upgrade_log.md           # Change history
```

## Setup Instructions

### 1. Install Dependencies
```bash
pip3 install py-clob-client requests
```

### 2. Setup Polymarket API
```bash
# Buat wallet Polymarket
# Get private key
# Export:
export POLY_PRIVATE_KEY="0x..."
export POLY_WALLET_ADDRESS="0x..."
```

### 3. Copy Bot Files
```bash
cd ~/.openclaw/workspace
git clone <repo-url> polymarket-bot  # atau copy manual
cd polymarket-bot
```

### 4. Configure Bot
Edit `safe_bot.py`:
```python
SIMULATION_MODE = True  # WAJIB True sampai proven
MAX_POSITIONS = 5
SCAN_INTERVAL = 180  # 3 minutes
```

### 5. Start Bot
```bash
pm2 start safe_bot.py --name polymarket-bot --interpreter python3
pm2 save
```

### 6. Setup Cron Jobs
```bash
# Daily report (08:00 local time)
openclaw cron add \
  --name "polymarket-daily-report" \
  --cron "0 8 * * *" \
  --message "Buat laporan harian Polymarket bot di /home/work/.openclaw/workspace/polymarket-bot/ dan kirim ke Discord"

# Auto-upgrade (03:00 local time)
openclaw cron add \
  --name "polymarket-auto-upgrade" \
  --cron "0 3 * * *" \
  --message "Auto-upgrade Polymarket bot berdasarkan learning data hari ini"

# Accuracy check (09:00 local time)
openclaw cron add \
  --name "polymarket-accuracy-check" \
  --cron "0 9 * * *" \
  --message "Jalankan accuracy_tracker.py dan kirim hasil ke Discord"
```

## Configuration Options

### Categories & Thresholds
```python
CATEGORIES = {
    'GEOPOLITICS': {'min_conf': 55, 'min_score': 60},
    'POLITICS': {'min_conf': 60, 'min_score': 60},
    'ECONOMICS': {'min_conf': 65, 'min_score': 60},
    'SPORTS_SEASON': {'min_conf': 70, 'min_score': 60},
}
```

### Risk Management
```python
STOP_LOSS_THRESHOLD = 0.60  # -40%
CORRELATION_SIZE_REDUCE = 0.5  # 50%
OVERBOUGHT_THRESHOLD = 0.15  # 15% 1w gain
SUSPICIOUS_PUMP_THRESHOLD = 0.05  # 5% 1d gain
```

## Safety Rules

### NEVER Change These Without User Permission:
- `SIMULATION_MODE = True` → False requires ≥55% win rate proven
- `MAX_POSITIONS` → affects risk exposure
- Category thresholds → auto-adjusted by self-learner

### Always Keep:
- Stop loss active
- Correlation check active
- Anomaly detection active
- Discord notifications active

## Monitoring

### Check Bot Status
```bash
pm2 status polymarket-bot
pm2 logs polymarket-bot --lines 50
```

### Check Accuracy
```bash
cd ~/.openclaw/workspace/polymarket-bot
python3 accuracy_tracker.py
```

### Check Learning Data
```bash
# Analyses count
wc -l learning_log.jsonl

# Win rate
cat accuracy_results.jsonl | python3 -c "
import sys, json
results = [json.loads(l) for l in sys.stdin]
wins = sum(1 for r in results if r['correct'])
print(f'Win Rate: {wins}/{len(results)} ({wins/len(results)*100:.0f}%)')
"
```

## Go-Live Checklist

Before changing `SIMULATION_MODE = False`:
- [ ] ≥30 days simulation data
- [ ] ≥10 resolved markets tracked
- [ ] Win rate ≥55% overall
- [ ] Win rate ≥50% per major category
- [ ] Zero crashes for 7+ days
- [ ] User deposited USDC to wallet
- [ ] User explicitly approved go-live

## Troubleshooting

### Bot crashes on startup
```bash
# Check imports
python3 -c "import safe_bot, smart_analyzer"

# Clear cache
find ~/.openclaw/workspace/polymarket-bot -name "*.pyc" -delete
find ~/.openclaw/workspace/polymarket-bot -name "__pycache__" -type d -exec rm -rf {} +

# Restart
pm2 restart polymarket-bot
```

### No markets analyzed
- Check `SCAN_INTERVAL` not too high
- Check Polymarket API accessible: `curl https://gamma-api.polymarket.com/markets`
- Check gsk CLI working: `gsk search test`

### Accuracy tracker not running
- Check cron: `crontab -l | grep accuracy`
- Test manual: `python3 accuracy_tracker.py`
- Check Discord webhook configured

## Advanced: Customization

### Add New Category
Edit `safe_bot.py`:
```python
CATEGORIES['CRYPTO'] = {'min_conf': 65, 'min_score': 65}
```

### Adjust AI Weights
Edit `smart_analyzer.py`:
```python
LAYER_WEIGHTS = {
    'wikipedia': 0.30,
    'context': 0.25,
    'news': 0.25,
    'social': 0.20,
}
```

### Add New Event Source
Edit `event_calendar.py` — add keywords to `EVENT_KEYWORDS`

## Credits
Built by: Genspark Claw AI Assistant
Date: April 2026
Version: v8 (Production)
License: For personal use by owner only

---

**IMPORTANT:** This is a trading bot. Always start with SIMULATION_MODE=True and only go live after proving profitability. Never invest more than you can afford to lose.
