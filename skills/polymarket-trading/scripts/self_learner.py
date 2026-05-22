"""
Self-Learning Win Rate Tracker
Bot otomatis track prediksi vs hasil nyata dan adjust threshold
"""
import json, os
from datetime import datetime

RESOLVED_FILE = '/home/work/.openclaw/workspace/polymarket-bot/resolved_markets.jsonl'
THRESHOLD_FILE = '/home/work/.openclaw/workspace/polymarket-bot/learned_thresholds.json'

DEFAULT_THRESHOLDS = {
    'GEOPOLITICS': {'min_conf': 55, 'min_score': 60, 'win_rate': 0.0, 'total': 0, 'wins': 0},
    'POLITICS':    {'min_conf': 60, 'min_score': 60, 'win_rate': 0.0, 'total': 0, 'wins': 0},
    'ECONOMICS':   {'min_conf': 65, 'min_score': 60, 'win_rate': 0.0, 'total': 0, 'wins': 0},
    'SPORTS_SEASON':{'min_conf': 68, 'min_score': 60, 'win_rate': 0.0, 'total': 0, 'wins': 0},
}

def load_thresholds():
    if os.path.exists(THRESHOLD_FILE):
        try:
            with open(THRESHOLD_FILE) as f:
                return json.load(f)
        except:
            pass
    return DEFAULT_THRESHOLDS.copy()

def save_thresholds(thresholds):
    with open(THRESHOLD_FILE, 'w') as f:
        json.dump(thresholds, f, indent=2)

def record_resolution(market, category, predicted_rec, actual_outcome, entry_price, exit_price):
    """
    Catat hasil resolusi market.
    predicted_rec: 'YES' atau 'NO'
    actual_outcome: 'YES' atau 'NO'
    """
    correct = (predicted_rec == actual_outcome)
    pnl_pct = (exit_price - entry_price) / entry_price * 100 if entry_price > 0 else 0

    record = {
        'ts': datetime.now().isoformat(),
        'market': market[:80],
        'category': category,
        'predicted': predicted_rec,
        'actual': actual_outcome,
        'correct': correct,
        'entry': entry_price,
        'exit': exit_price,
        'pnl_pct': round(pnl_pct, 2)
    }

    with open(RESOLVED_FILE, 'a') as f:
        f.write(json.dumps(record) + '\n')

    # Update thresholds
    auto_adjust_thresholds(category, correct)
    return correct

def auto_adjust_thresholds(category, correct):
    """
    Otomatis adjust threshold berdasarkan win rate.
    - Win rate < 40% setelah 5+ trades → naikkan threshold 3 poin
    - Win rate > 65% setelah 5+ trades → turunkan threshold 2 poin (lebih agresif)
    - Win rate 40-65% → tidak ada perubahan
    """
    thresholds = load_thresholds()
    cat = thresholds.get(category, DEFAULT_THRESHOLDS.get(category, {}).copy())

    cat['total'] = cat.get('total', 0) + 1
    if correct:
        cat['wins'] = cat.get('wins', 0) + 1

    if cat['total'] >= 5:
        win_rate = cat['wins'] / cat['total']
        cat['win_rate'] = round(win_rate, 3)

        old_conf = cat['min_conf']
        if win_rate < 0.40:
            cat['min_conf'] = min(cat['min_conf'] + 3, 85)
            action = f"WIN RATE {win_rate:.0%} < 40% → raised threshold to {cat['min_conf']}%"
        elif win_rate > 0.65:
            cat['min_conf'] = max(cat['min_conf'] - 2, 45)
            action = f"WIN RATE {win_rate:.0%} > 65% → lowered threshold to {cat['min_conf']}%"
        else:
            action = f"WIN RATE {win_rate:.0%} normal → no change"

        print(f"🧠 SELF-LEARN [{category}]: {action}")

    thresholds[category] = cat
    save_thresholds(thresholds)

def get_learned_thresholds():
    """Return thresholds yang sudah di-adjust oleh self-learning"""
    return load_thresholds()

def print_learning_report():
    """Print laporan lengkap self-learning"""
    thresholds = load_thresholds()
    print("🧠 === SELF-LEARNING REPORT ===")
    for cat, data in thresholds.items():
        total = data.get('total', 0)
        wins = data.get('wins', 0)
        wr = data.get('win_rate', 0)
        conf = data.get('min_conf', 0)
        print(f"  {cat}: {wins}/{total} wins ({wr:.0%}) | threshold={conf}%")
