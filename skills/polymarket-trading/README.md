# 🤖 Polymarket Trading Bot Skill

**Bot trading profesional untuk Polymarket prediction markets**

## 🎯 Cara Pakai di Claw Baru

### Option 1: Clone Skill (Paling Mudah)

```bash
# Di Claw baru, copy skill ini
cp -r ~/.openclaw/workspace/skills/polymarket-trading ~/.openclaw/workspace/skills/

# Baca SKILL.md untuk setup lengkap
cat ~/.openclaw/workspace/skills/polymarket-trading/SKILL.md
```

### Option 2: Setup dari Nol

1. **Minta Claw buat bot:**
   ```
   "Bro setup Polymarket trading bot pakai skill polymarket-trading"
   ```

2. **Claw akan otomatis:**
   - Copy files dari `skills/polymarket-trading/scripts/` ke workspace
   - Setup PM2 auto-start
   - Setup cron jobs (daily report, auto-upgrade, accuracy check)
   - Configure Discord notifications

3. **Kamu tinggal:**
   - Deposit USDC ke wallet (setelah proven ≥55% win rate)
   - Ubah `SIMULATION_MODE = False` (with permission)
   - Monitor via Discord

## 📁 Isi Skill

```
polymarket-trading/
├── SKILL.md              # Setup instructions lengkap
├── README.md             # File ini
├── scripts/              # Semua bot Python files
│   ├── safe_bot.py      # Main bot
│   ├── smart_analyzer.py
│   ├── accuracy_tracker.py
│   └── ... (40 files)
└── references/
    └── upgrade_log.md    # Change history
```

## 🚀 Fitur Bot

- ✅ 4-Layer AI Analysis
- ✅ Risk Management (Stop Loss + Correlation)
- ✅ Self-Learning Win Rate Tracker
- ✅ Event Calendar + Order Book Analysis
- ✅ Accuracy Tracker + Auto-upgrade
- ✅ Discord Real-time Notifications

## 🔒 Safety Rules

Bot SELALU start dengan `SIMULATION_MODE = True` sampai proven profitable (≥55% win rate, ≥10 resolved markets).

## 📚 Documentation

Full setup guide ada di `SKILL.md` — baca itu untuk instruksi lengkap!

---

**Built:** April 2026  
**Version:** v8 (Production)  
**Author:** Genspark Claw AI Assistant  
**License:** Personal use only
