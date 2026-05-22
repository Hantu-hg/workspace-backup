"""
SAFE BOT v6 - Polymarket Trading Bot (Learning Edition)
========================================================
Upgrade dari v5:
  1. Bot SELALU scan & analisa semua market meski slots=0
     - Bedakan: "analisa" (selalu jalan) vs "order" (hanya kalau ada slot)
     - Bot terus belajar meski posisi penuh

  2. Auto-save daily learning ke daily_learning.jsonl
     - 1 baris per hari: total_analyses, orders, skips, skip_rate, avg_score, avg_conf
     - Deteksi hari berganti → simpan otomatis

  3. Market watchlist (watchlist.json)
     - Simpan market menarik yang di-skip karena no_slot (bukan conf rendah)
     - Kalau slot kosong → prioritaskan market di watchlist yang masih aktif

  4. Fix duplicate order
     - Cek sim_state.json & watchlist sebelum order
     - Skip kalau sudah ada di sim_positions

  5. smart_analyzer v5 terintegrasi (scoring system + calibrasi)
"""

import time, json, os, subprocess
from datetime import datetime, date
from dotenv import load_dotenv
load_dotenv()

# ── Import Self-Learner (Fitur 3 v8) ─────────────────────────
try:
    import self_learner
    _SELF_LEARNER_AVAILABLE = True
except ImportError:
    _SELF_LEARNER_AVAILABLE = False

# ── Import Accuracy Tracker (Fitur v9) ────────────────────────
try:
    import accuracy_tracker
    _ACCURACY_TRACKER_AVAILABLE = True
except ImportError:
    _ACCURACY_TRACKER_AVAILABLE = False

# ─── CONFIG ───────────────────────────────────────────────
SIMULATION_MODE    = True    # ← ubah ke False saat live
MAX_POSITIONS      = 5
MIN_BALANCE        = 6.0
ORDER_SIZE         = 5.0     # default, bisa dioverride oleh kelly sizing
MIN_ORDER_SIZE     = 5.0     # minimum $5 per order
MAX_ORDER_SIZE     = 8.0     # cap $8 per order
MIN_CONFIDENCE     = 68      # default (override per kategori) — dinaikkan dari 60 (win rate 30% < 40%)
MIN_PRICE          = 0.15    # skip market < 15% (terlalu berisiko)
MAX_PRICE          = 0.80    # skip market > 80% (hampir resolved, upside kecil)
MIN_VOLUME_24H     = 300_000 # minimum volume harian $300k
MIN_LIQUIDITY      = 100_000 # prioritaskan liquidityNum > 100k
MAX_VOL_DROP_24H   = 0.50    # skip kalau volume turun > 50% vs kemarin
MIN_DAYS_TO_EXPIRY = 7       # skip market expire < 7 hari
SCAN_INTERVAL      = 180     # 3 menit
COOLDOWN_SECS      = 7200    # 2 jam cooldown per market
LOG_FILE           = '/home/work/.openclaw/workspace/polymarket-bot/safe_bot_v3.jsonl'
LEARNING_LOG_FILE  = '/home/work/.openclaw/workspace/polymarket-bot/learning_log.jsonl'
DAILY_LEARNING_FILE= '/home/work/.openclaw/workspace/polymarket-bot/daily_learning.jsonl'
WATCHLIST_FILE     = '/home/work/.openclaw/workspace/polymarket-bot/watchlist.json'
SIM_STATE_FILE     = '/home/work/.openclaw/workspace/polymarket-bot/sim_state.json'
PROXY_URL          = f'http://{os.getenv("PROXY_USER")}:{os.getenv("PROXY_PASS")}@{os.getenv("PROXY_HOST")}:{os.getenv("PROXY_PORT")}'

# ─── MARKET CATEGORIES ────────────────────────────────────
# weight: koefisien prediktabilitas (1.2x = lebih bisa diprediksi via berita)
# min_conf: threshold confidence minimum per kategori
CATEGORIES = {
    'GEOPOLITICS':  {'weight': 1.2, 'min_conf': 55,   # cukup 55% untuk geopolitik
                     'keywords': ['iran','ukraine','russia','china','taiwan','israel',
                                  'gaza','middle east','nato','war','military','troops',
                                  'sanctions','tehran','beijing','kremlin','hormuz',
                                  'north korea','ceasefire','invasion']},
    'POLITICS':     {'weight': 1.0, 'min_conf': 60,   # cukup 60% untuk politik
                     'keywords': ['election','president','senate','congress','vote',
                                  'democrat','republican','prime minister','chancellor',
                                  'parliament','poll','candidate','campaign','ballot']},
    'ECONOMICS':    {'weight': 0.9, 'min_conf': 65,   # 65% untuk ekonomi
                     'keywords': ['bitcoin','btc','crypto','oil','fed','rate','interest',
                                  'gdp','inflation','recession','market','stock','nasdaq',
                                  'ethereum','gold','dollar','euro','yuan','yen']},
    'SPORTS_SEASON':{'weight': 0.5, 'min_conf': 78,   # auto-upgrade 2026-04-08: 80→78 (skip rate 100%)
                     'keywords': ['nba','nfl','mlb','nhl','world cup','champions league',
                                  'finals','playoff','championship','super bowl',
                                  'stanley cup','world series']},
}

def classify_market(question):
    """Klasifikasikan market ke salah satu kategori"""
    q = question.lower()
    for cat, cfg in CATEGORIES.items():
        if any(kw in q for kw in cfg['keywords']):
            return cat
    return 'POLITICS'  # default

# ─── LOG ──────────────────────────────────────────────────
def log(msg):
    ts = datetime.now().strftime('%H:%M:%S')
    print(f"[{ts}] {msg}", flush=True)

def log_event(etype, data):
    entry = {'ts': datetime.now().isoformat(), 'type': etype, **data}
    with open(LOG_FILE, 'a') as f:
        f.write(json.dumps(entry) + '\n')
    log(f"[{etype}] {json.dumps(data)[:120]}")

# ─── LEARNING LOG ─────────────────────────────────────────
def learning_log(entry_type, data):
    """Tulis ke learning_log.jsonl untuk analisis post-hoc"""
    entry = {
        'ts':   datetime.now().isoformat(),
        'type': entry_type,
        **data
    }
    with open(LEARNING_LOG_FILE, 'a') as f:
        f.write(json.dumps(entry) + '\n')

def learning_log_skip(market, yes_price, category, reason, ai_prob=None, score=None, conf=None):
    """Catat keputusan SKIP dengan alasan"""
    learning_log('SKIP', {
        'market':   market[:80],
        'yes_price': yes_price,
        'category': category,
        'reason':   reason[:120],
        'ai_prob':  ai_prob,
        'score':    score,
        'conf':     conf,
    })

def learning_log_order(market, rec, yes_price, conf, edge, score,
                       category, ai_prob, kelly_size, days_left):
    """Catat ORDER dengan detail lengkap"""
    learning_log('ORDER', {
        'market':    market[:80],
        'rec':       rec,
        'yes_price': yes_price,
        'conf':      conf,
        'edge':      round(edge, 4) if edge else None,
        'score':     score,
        'category':  category,
        'ai_prob':   round(ai_prob, 3) if ai_prob else None,
        'kelly_size':kelly_size,
        'days_left': days_left,
    })

# ─── DAILY LEARNING SAVE ──────────────────────────────────
_daily_stats = {
    'date': str(date.today()),
    'total_analyses': 0,
    'orders': 0,
    'skips': 0,
    'scores': [],
    'confs': [],
    'skip_reasons': [],
}

def _update_daily_stats(entry_type, score=None, conf=None, reason=None):
    """Update in-memory daily stats; auto-save saat hari berganti."""
    global _daily_stats
    today_str = str(date.today())

    # Hari berganti → flush dulu hari sebelumnya
    if _daily_stats['date'] != today_str:
        _flush_daily_learning()
        _daily_stats = {
            'date': today_str,
            'total_analyses': 0,
            'orders': 0,
            'skips': 0,
            'scores': [],
            'confs': [],
            'skip_reasons': [],
        }

    _daily_stats['total_analyses'] += 1
    if entry_type == 'ORDER':
        _daily_stats['orders'] += 1
    else:
        _daily_stats['skips'] += 1
        if reason:
            _daily_stats['skip_reasons'].append(reason[:60])

    if score is not None:
        _daily_stats['scores'].append(score)
    if conf is not None:
        _daily_stats['confs'].append(conf)

def _flush_daily_learning():
    """Simpan 1 baris ringkasan ke daily_learning.jsonl."""
    s = _daily_stats
    total = s['total_analyses'] or 1
    skip_rate = round(s['skips'] / total * 100, 1)
    avg_score = round(sum(s['scores']) / len(s['scores']), 1) if s['scores'] else 0
    avg_conf  = round(sum(s['confs'])  / len(s['confs']),  1) if s['confs']  else 0

    # Top skip reason
    if s['skip_reasons']:
        from collections import Counter
        top_reason = Counter(s['skip_reasons']).most_common(1)[0][0]
    else:
        top_reason = 'none'

    row = {
        'date':            s['date'],
        'total_analyses':  s['total_analyses'],
        'orders':          s['orders'],
        'skips':           s['skips'],
        'skip_rate':       skip_rate,
        'avg_score':       avg_score,
        'avg_conf':        avg_conf,
        'top_skip_reason': top_reason,
        'notes':           'auto-generated',
    }
    try:
        with open(DAILY_LEARNING_FILE, 'a') as f:
            f.write(json.dumps(row) + '\n')
        log(f"📅 Daily learning saved: {s['date']} | analyses={s['total_analyses']} orders={s['orders']} skips={s['skips']} skip_rate={skip_rate}%")
    except Exception as e:
        log(f"⚠️ Gagal save daily learning: {e}")

# ─── WATCHLIST ────────────────────────────────────────────
def load_watchlist():
    """Load watchlist dari file, return list."""
    if os.path.exists(WATCHLIST_FILE):
        try:
            with open(WATCHLIST_FILE) as f:
                return json.load(f)
        except:
            pass
    return []

def save_watchlist(wl):
    """Simpan watchlist ke file."""
    try:
        with open(WATCHLIST_FILE, 'w') as f:
            json.dump(wl, f, indent=2)
    except Exception as e:
        log(f"⚠️ Gagal save watchlist: {e}")

def add_to_watchlist(market, rec, score, conf, reason='no_slot'):
    """Tambahkan market menarik ke watchlist (hanya yang di-skip karena no_slot)."""
    wl = load_watchlist()
    # Hindari duplikat
    for item in wl:
        if item.get('market', '')[:60] == market[:60]:
            # Update entry yang sudah ada (refresh timestamp)
            item['rec']        = rec
            item['score']      = score
            item['conf']       = conf
            item['skipped_at'] = datetime.now().isoformat()
            item['reason']     = reason
            save_watchlist(wl)
            return
    wl.append({
        'market':     market,
        'rec':        rec,
        'score':      score,
        'conf':       conf,
        'skipped_at': datetime.now().isoformat(),
        'reason':     reason,
    })
    save_watchlist(wl)
    log(f"📌 Watchlist +1: {market[:55]} | {rec} score={score} conf={conf}%")

def remove_from_watchlist(market):
    """Hapus market dari watchlist (sudah diorder atau tidak relevan)."""
    wl = load_watchlist()
    wl = [x for x in wl if x.get('market', '')[:60] != market[:60]]
    save_watchlist(wl)

def get_watchlist_priority(candidates, sim_positions, open_orders):
    """
    Kembalikan list candidates yang ada di watchlist supaya diprioritaskan duluan.
    Candidates yang tidak di watchlist ditempatkan di belakang.
    """
    wl = load_watchlist()
    if not wl:
        return candidates

    wl_markets = {x['market'][:60] for x in wl}
    in_wl   = [c for c in candidates if c['question'][:60] in wl_markets]
    not_wl  = [c for c in candidates if c['question'][:60] not in wl_markets]
    if in_wl:
        log(f"📌 Watchlist priority: {len(in_wl)} market diprioritaskan")
    return in_wl + not_wl

# ── Feature 3: Correlation Tracker ────────────────────────
_CORR_GROUPS = {
    'iran':      ['iran', 'tehran', 'hormuz', 'persian'],
    'ukraine':   ['ukraine', 'russia', 'moscow', 'kyiv'],
    'trump':     ['trump'],
    'harris':    ['harris'],
    'newsom':    ['newsom'],
    'biden':     ['biden'],
    'vance':     ['vance'],
}

def check_correlation(new_market, sim_positions):
    """
    Cek apakah new_market berkorelasi dengan posisi yang sudah ada.
    Return True kalau sudah ada >= 2 posisi dengan keyword grup yang sama.
    """
    try:
        q_new = (new_market or '').lower()
        for group_name, keywords in _CORR_GROUPS.items():
            # Apakah market baru masuk grup ini?
            if not any(kw in q_new for kw in keywords):
                continue
            # Hitung berapa posisi sudah ada di grup yang sama
            count = sum(
                1 for p in sim_positions
                if any(kw in p.get('market', '').lower() for kw in keywords)
            )
            if count >= 2:
                log(f"⚠️ Correlated market [{group_name}] — {count} posisi sudah ada")
                return True
        return False
    except Exception as e:
        log(f"⚠️ check_correlation error: {e}")
        return False


def check_resolved_positions(sim_positions):
    """
    Cek sim_positions yang market-nya hampir resolved
    (yes_price >= 0.95 → YES resolved, yes_price <= 0.05 → NO resolved).
    Feature 4: Stop loss — kalau current_price < entry * 0.60 → close.
    Catat di learning_log dan cetak hasilnya.
    Kembalikan list posisi yang belum resolved.
    """
    remaining = []
    for p in sim_positions:
        token_id = p.get('token_id', '')
        curr = get_current_price(token_id, p['entry'])
        entry = p['entry']

        # Hampir resolved?
        resolved_yes = curr >= 0.95
        resolved_no  = curr <= 0.05

        # ── Feature 4: Stop Loss ────────────────────────────
        stop_loss_triggered = (
            not resolved_yes and not resolved_no and
            entry > 0 and curr < entry * 0.60
        )

        if stop_loss_triggered:
            pct_loss = (curr - entry) / entry * 100
            log(f"🛑 STOP LOSS: {p['market'][:50]} closed at {curr:.3f} "
                f"(entry {entry:.3f}, loss {pct_loss:.1f}%)")
            learning_log('STOP_LOSS', {
                'market':      p['market'][:80],
                'entry_price': entry,
                'stop_price':  round(curr, 3),
                'loss_pct':    round(pct_loss, 1),
                'rec':         p['rec'],
                'entry_ts':    p.get('ts', ''),
            })
            # Hapus dari sim_positions (tidak di-append ke remaining)
            continue

        if resolved_yes or resolved_no:
            resolution   = 'YES' if resolved_yes else 'NO'
            bot_predicted = p['rec']
            correct       = (resolution == bot_predicted)
            icon          = '✅' if correct else '❌'

            log(f"📚 LEARNED: {p['market'][:50]} resolved {resolution} — "
                f"bot predicted {bot_predicted} {icon}")

            learning_log('RESOLVED', {
                'market':        p['market'][:80],
                'resolved':      resolution,
                'bot_predicted': bot_predicted,
                'correct':       correct,
                'entry_price':   entry,
                'final_price':   round(curr, 3),
                'entry_ts':      p.get('ts', ''),
            })

            # ── Fitur 3 v8: Self-Learner record resolution ───────
            if _SELF_LEARNER_AVAILABLE:
                try:
                    cat = p.get('category', 'POLITICS')
                    self_learner.record_resolution(
                        market=p['market'],
                        category=cat,
                        predicted_rec=bot_predicted,
                        actual_outcome=resolution,
                        entry_price=entry,
                        exit_price=round(curr, 3),
                    )
                except Exception as sl_err:
                    log(f"   ⚠️  self_learner.record_resolution error: {sl_err}")

            # ── Fitur v9: Accuracy Tracker — run async ────────────
            try:
                subprocess.Popen(
                    ['python3',
                     '/home/work/.openclaw/workspace/polymarket-bot/accuracy_tracker.py'],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                log("   📊 accuracy_tracker triggered (background)")
            except Exception as at_err:
                log(f"   ⚠️  accuracy_tracker trigger error: {at_err}")
        else:
            remaining.append(p)

    return remaining

# ─── CLIENT ───────────────────────────────────────────────
def make_client():
    import httpx, config
    import py_clob_client.http_helpers.helpers as helpers
    from py_clob_client.client import ClobClient
    from py_clob_client.constants import POLYGON
    from py_clob_client.clob_types import ApiCreds
    transport = httpx.HTTPTransport(proxy=PROXY_URL, verify=False, retries=3)
    helpers._http_client = httpx.Client(transport=transport, verify=False, timeout=30.0)
    creds = ApiCreds(api_key=config.API_KEY, api_secret=config.API_SECRET,
                     api_passphrase=config.API_PASSPHRASE)
    return ClobClient(host=config.CLOB_HOST, key=config.PRIVATE_KEY,
                      chain_id=POLYGON, creds=creds, signature_type=2,
                      funder='0x2755CA84807BAeDFb1D3E4839B04E6b7cC93A0F2')

def get_balance(client):
    try:
        from order_engine import get_balance as oe_bal
        return oe_bal(client)
    except:
        return 0.0

def get_open_orders(client):
    try:
        o = client.get_orders()
        return o if isinstance(o, list) else []
    except:
        return []

# ─── FETCH MARKETS ────────────────────────────────────────
def fetch_markets():
    # Coba dengan proxy dulu, fallback ke direct
    for cmd in [
        ['curl', '-s', '--max-time', '15', '--proxy', PROXY_URL, '-k',
         'https://gamma-api.polymarket.com/markets?active=true&closed=false&limit=50&order=volume24hr&ascending=false'],
        ['curl', '-s', '--max-time', '15',
         'https://gamma-api.polymarket.com/markets?active=true&closed=false&limit=50&order=volume24hr&ascending=false'],
    ]:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        if r.stdout.strip().startswith('['):
            break
    try:
        raw = json.loads(r.stdout)
    except:
        return []

    today = date.today()
    out = []
    skipped_price = skipped_vol = skipped_liq = skipped_drop = skipped_exp = 0

    for m in raw:
        prices = m.get('outcomePrices', '["0.5","0.5"]')
        if isinstance(prices, str):
            try: prices = json.loads(prices)
            except: continue
        try:
            yp = float(prices[0])
            np_ = float(prices[1])
        except:
            continue

        # ── Filter 1: Harga ketat (skip >80% = hampir resolved) ──
        if yp < MIN_PRICE or yp > MAX_PRICE:
            skipped_price += 1
            continue

        # ── Filter 2: Volume minimum ──
        vol = float(m.get('volume24hr', 0))
        if vol < MIN_VOLUME_24H:
            skipped_vol += 1
            continue

        # ── Filter 3: Expiry ──
        end_str = m.get('endDateIso', m.get('endDate', ''))[:10]
        try:
            days = (datetime.strptime(end_str, '%Y-%m-%d').date() - today).days
            if days < MIN_DAYS_TO_EXPIRY:
                skipped_exp += 1
                continue
        except:
            days = 999

        # ── Field tambahan: liquidityNum & momentum ──
        liquidity_num    = float(m.get('liquidityNum', 0) or 0)
        one_day_change   = m.get('oneDayPriceChange', None)
        one_week_change  = m.get('oneWeekPriceChange', None)
        volume_1d_ago    = float(m.get('oneDayVolume', 0) or 0)

        # ── Filter 4: Volume turun >50% (market sekarat) ──
        if volume_1d_ago > 0 and vol < volume_1d_ago * (1 - MAX_VOL_DROP_24H):
            skipped_drop += 1
            continue

        # ── Filter 5: Skip sport games harian (NBA, NFL, MLB, dll) ──
        q = m.get('question', '').lower()
        sport_patterns = [
            ' vs. ', ' vs ', 'spread:', 'over/under', 'moneyline',
            'total points', 'first quarter', 'halftime',
            # Blacklist: format "league: team vs team" seperti IPL
            'indian premier league:', 'ipl:', 'premier league:',
            'bundesliga:', 'serie a:', 'ligue 1:', 'la liga:',
        ]
        # Juga skip kalau nama tim NBA/sport dikenal
        nba_teams = ['lakers','warriors','spurs','cavaliers','celtics','nuggets',
                     'heat','bucks','sixers','suns','mavericks','clippers',
                     'knicks','nets','bulls','thunder','trail blazers','timberwolves',
                     'pelicans','jazz','grizzlies','rockets','raptors','pacers',
                     'hawks','wizards','pistons','hornets','magic','kings']
        # Blacklist: cricket teams (IPL)
        cricket_teams = ['kolkata knight riders', 'sunrisers hyderabad', 'mumbai indians',
                         'chennai super kings', 'royal challengers', 'delhi capitals',
                         'punjab kings', 'rajasthan royals', 'lucknow super giants',
                         'gujarat titans']
        is_daily_sport = (
            any(p in q for p in sport_patterns) or
            any(t in q for t in cricket_teams) or
            (any(t in q for t in nba_teams) and days <= 3)
        )
        if is_daily_sport:
            continue

        # Parse token IDs
        tok_ids = m.get('clobTokenIds', '[]')
        if isinstance(tok_ids, str):
            try: tok_ids = json.loads(tok_ids)
            except: tok_ids = []
        yes_tok = tok_ids[0] if len(tok_ids) > 0 else None
        no_tok  = tok_ids[1] if len(tok_ids) > 1 else None
        tick    = float(m.get('orderPriceMinTickSize', 0.01))

        mq = m.get('question', '')
        cat = classify_market(mq)

        out.append({
            'question':       mq,
            'yes_price':      yp, 'no_price': np_,
            'volume24h':      vol, 'days_left': days,
            'end_date':       end_str,
            'yes_token':      yes_tok, 'no_token': no_tok, 'tick_size': tick,
            'liquidity_num':  liquidity_num,
            'one_day_change': float(one_day_change)  if one_day_change  is not None else None,
            'one_week_change':float(one_week_change) if one_week_change is not None else None,
            'category':       cat,
        })

    log(f"   Filtered out: {skipped_price} price, {skipped_vol} volume, "
        f"{skipped_exp} expiry, {skipped_drop} vol-drop")

    # Sort: prioritaskan liquidity tinggi (>100k), lalu volume
    def sort_key(x):
        liq_boost = 2 if x['liquidity_num'] >= MIN_LIQUIDITY else 1
        return x['volume24h'] * liq_boost

    return sorted(out, key=sort_key, reverse=True)

def enrich_tokens(candidates):
    """Ambil token_id dari clobTokenIds langsung di data market"""
    enriched = []
    for c in candidates:
        # Data sudah ada dari fetch_markets (clobTokenIds)
        if c.get('yes_token') and c.get('no_token'):
            enriched.append(c)
            continue
        # Fallback: coba order_engine
        try:
            from order_engine import fetch_active_markets
            mdata = fetch_active_markets(limit=100)
            tmap = {m['question'][:35]: m for m in mdata}
            key = c['question'][:35]
            if key in tmap:
                c['yes_token'] = tmap[key].get('yes_token')
                c['no_token']  = tmap[key].get('no_token')
                c['tick_size'] = tmap[key].get('tick_size', 0.01)
                if c['yes_token']:
                    enriched.append(c)
        except:
            pass
    return enriched

# ─── AI ANALYSIS — MULTI SOURCE ───────────────────────────
def gsk_search(query):
    try:
        r = subprocess.run(['gsk', 'search', query],
            capture_output=True, text=True, timeout=25)
        return r.stdout.lower()
    except:
        return ""

def analyze_market(question, yes_price, no_price,
                   one_day_change=None, one_week_change=None):
    """Smart AI analysis via smart_analyzer (Wikipedia + Search + edge + momentum)"""
    try:
        from smart_analyzer import analyze_smart
        return analyze_smart(question, yes_price, no_price,
                             one_day_change=one_day_change,
                             one_week_change=one_week_change)
    except Exception as e:
        log(f"Smart analyzer error: {e}, falling back to basic")
        # Fallback basic
        news = gsk_search(f"{question} latest 2026")
        if not news or len(news) < 80:
            return {'rec': 'SKIP', 'conf': 0, 'reason': 'No news'}
        bull = sum(1 for w in ['likely','confirmed','will','expected','imminent'] if w in news.lower())
        bear = sum(1 for w in ['unlikely','cancelled','failed','denied','never'] if w in news.lower())
        total = bull + bear or 1
        prob = bull / total
        edge_yes = prob - yes_price
        edge_no  = (1 - prob) - no_price
        if edge_yes > 0.08:
            return {'rec': 'YES', 'conf': min(int(edge_yes*200+40),90), 'reason': f'Fallback bull={bull} bear={bear}'}
        elif edge_no > 0.08:
            return {'rec': 'NO',  'conf': min(int(edge_no*200+40),90),  'reason': f'Fallback bull={bull} bear={bear}'}
        return {'rec': 'SKIP', 'conf': 0, 'reason': 'No edge'}

# ─── CURRENT PRICE ────────────────────────────────────────
def get_current_price(token_id, fallback=0):
    r = subprocess.run(['curl','-s','--max-time','6','--proxy',PROXY_URL,'-k',
        f'https://clob.polymarket.com/last-trade-price?token_id={token_id}'],
        capture_output=True, text=True, timeout=8)
    try:
        return float(json.loads(r.stdout).get('price', fallback))
    except:
        return fallback

# ─── ORDER ────────────────────────────────────────────────
def place_order_safe(client, token_id, price, size, tick_size=0.01):
    order_price = round(price - tick_size, 3)
    if order_price <= 0:
        return {'success': False, 'error': 'price <= 0'}

    if SIMULATION_MODE:
        log_event('SIM_ORDER', {
            'token': token_id[:20], 'price': order_price,
            'size': size, 'note': 'SIMULATION'
        })
        return {'success': True, 'sim': True, 'orderID': 'SIM-' + token_id[:10]}

    try:
        from py_clob_client.clob_types import OrderArgs, OrderType
        client._tick_size_cache = {token_id: tick_size}
        args = OrderArgs(token_id=token_id, price=order_price, size=size, side='BUY')
        signed = client.create_order(args)
        result = client.post_order(signed, OrderType.GTC)
        result['success'] = True
        log_event('REAL_ORDER', {
            'token': token_id[:20], 'price': order_price,
            'size': size, 'order_id': result.get('orderID','')[:20]
        })
        return result
    except Exception as e:
        log_event('ORDER_ERROR', {'error': str(e)})
        return {'success': False, 'error': str(e)}

# ─── MONITOR POSISI ───────────────────────────────────────
def monitor_positions(client, open_orders, sim_positions):
    """Pantau semua posisi — real dan simulasi"""
    if not open_orders and not sim_positions:
        return

    log("\n📋 === MONITOR POSISI ===")

    # Real orders
    for o in open_orders:
        tid     = o.get('asset_id', '')
        entry   = float(o.get('price', 0))
        size    = float(o.get('original_size', 0))
        matched = float(o.get('size_matched', 0))
        outcome = o.get('outcome', '?')
        curr    = get_current_price(tid, entry)
        pct     = (curr - entry) / entry * 100 if entry > 0 else 0
        icon    = '📈' if pct >= 0 else '📉'
        fill    = f'filled {matched}/{size}' if matched > 0 else 'unfilled'
        log(f"   {icon} REAL {outcome} entry=${entry:.3f} now=${curr:.3f} ({pct:+.1f}%) {fill}")
        log_event('MONITOR_REAL', {'outcome': outcome, 'entry': entry,
                                    'current': curr, 'pct': round(pct, 1),
                                    'size': size, 'matched': matched})

    # Sim positions
    total_inv = total_pnl = 0
    if sim_positions:
        log(f"   ── Sim portfolio ({len(sim_positions)} posisi) ──")
        for p in sim_positions:
            curr = get_current_price(p.get('token_id', ''), p['entry'])
            pct  = (curr - p['entry']) / p['entry'] * 100 if p['entry'] > 0 else 0
            pnl  = p['size'] * pct / 100
            icon = '📈' if pct >= 0 else '📉'
            log(f"   {icon} SIM {p['rec']} {p['market'][:40]}")
            log(f"       entry=${p['entry']:.3f} now=${curr:.3f} ({pct:+.1f}%) PnL=${pnl:+.2f}")
            total_inv += p['size']
            total_pnl += pnl

        if total_inv > 0:
            log(f"   ─────────────────────────────────────────")
            pct_total = total_pnl / total_inv * 100
            icon = '🟢' if total_pnl >= 0 else '🔴'
            log(f"   {icon} Total: invested=${total_inv:.2f} | P&L=${total_pnl:+.2f} ({pct_total:+.1f}%)")
            log_event('SIM_SUMMARY', {
                'positions': len(sim_positions),
                'invested': total_inv,
                'pnl': round(total_pnl, 2),
                'pct': round(pct_total, 1)
            })

# ─── MAIN ─────────────────────────────────────────────────
def main():
    mode_label = "🔵 SIMULATION" if SIMULATION_MODE else "🔴 LIVE TRADING"
    log(f"{'='*58}")
    log(f"  SAFE BOT v6 | {mode_label} | ALWAYS LEARNING")
    log(f"  Max posisi  : {MAX_POSITIONS} | Order: ${MIN_ORDER_SIZE}-${MAX_ORDER_SIZE}")
    log(f"  Price range : {MIN_PRICE}-{MAX_PRICE} | Min vol: ${MIN_VOLUME_24H:,.0f}/day")
    log(f"  Min liq     : ${MIN_LIQUIDITY:,.0f} | Vol drop skip: {MAX_VOL_DROP_24H:.0%}")
    log(f"  Categories  : GEO≥55% | POL≥60% | ECO≥65% | SPORT≥70%")
    log(f"  Score min   : 65/100 | Evidence: 2+/3 sources")
    log(f"  Min expiry  : {MIN_DAYS_TO_EXPIRY} hari | Cooldown: {COOLDOWN_SECS//3600}h/market")
    log(f"{'='*58}")

    if SIMULATION_MODE:
        log("⚠️  SIMULATION — Tidak ada uang yang dipakai!")

    # ── Fitur 3 v8: Apply learned thresholds dari self_learner ──
    if _SELF_LEARNER_AVAILABLE:
        try:
            learned = self_learner.get_learned_thresholds()
            for cat, data in learned.items():
                if cat in CATEGORIES and data.get('total', 0) >= 5:
                    old_conf = CATEGORIES[cat]['min_conf']
                    new_conf = data['min_conf']
                    if old_conf != new_conf:
                        CATEGORIES[cat]['min_conf'] = new_conf
                        log(f"🧠 Self-learn override [{cat}]: min_conf {old_conf}% → {new_conf}% (win_rate={data.get('win_rate',0):.0%})")
            self_learner.print_learning_report()
        except Exception as sl_init_err:
            log(f"⚠️  Self-learner init error: {sl_init_err}")

    # Import performance tracker
    try:
        import performance_tracker as pt
        use_tracker = True
        log("✅ Performance tracker aktif")
    except Exception as e:
        log(f"⚠️  Performance tracker tidak tersedia: {e}")
        use_tracker = False

    try:
        client = make_client()
        log("✅ Client connected")
    except Exception as e:
        log(f"❌ Client error: {e}")
        return

    # ── Load sim_positions dari file supaya tidak hilang saat restart ──
    def load_sim_state():
        if os.path.exists(SIM_STATE_FILE):
            try:
                with open(SIM_STATE_FILE) as f:
                    state = json.load(f)
                    positions = state.get('sim_positions', [])
                    cooldowns = {k: v for k, v in state.get('market_cooldown', {}).items()}
                    log(f"   📂 Loaded {len(positions)} sim positions dari state file")
                    return positions, cooldowns
            except Exception as e:
                log(f"   ⚠️ Gagal load sim state: {e}")
        return [], {}

    def save_sim_state(positions, cooldowns):
        try:
            with open(SIM_STATE_FILE, 'w') as f:
                json.dump({'sim_positions': positions, 'market_cooldown': cooldowns,
                           'saved_at': datetime.now().isoformat()}, f, indent=2)
        except Exception as e:
            log(f"   ⚠️ Gagal save sim state: {e}")

    sim_positions, market_cooldown = load_sim_state()
    cycle = 0

    total_errors = 0
    while True:
      try:
        cycle += 1
        log(f"\n{'─'*50}")
        log(f"🔄 Cycle {cycle} | {datetime.now().strftime('%d/%m %H:%M')}")
        # Health check tiap 10 cycle
        if cycle % 10 == 0:
            log(f"🏥 Health: cycle={cycle} | errors={total_errors} | uptime OK")

        # ── Fitur 3 v8: Self-learning report tiap 20 cycle ──────
        if cycle % 20 == 0 and _SELF_LEARNER_AVAILABLE:
            try:
                self_learner.print_learning_report()
            except Exception as sl_rep_err:
                log(f"⚠️  self_learner report error: {sl_rep_err}")

        # Tick performance tracker
        if use_tracker:
            try:
                pt.tick_cycle()
            except:
                pass

        # ── v5: Cek sim positions yang hampir resolved ────────
        if sim_positions:
            sim_positions = check_resolved_positions(sim_positions)

        # Balance
        try:
            bal = get_balance(client)
        except:
            bal = 0
        log(f"💰 Balance: ${bal:.2f} USDC")

        # Open orders
        open_orders = get_open_orders(client)
        log(f"📋 Open orders: {len(open_orders)}/{MAX_POSITIONS}")

        # Update harga sim positions di tracker
        if use_tracker and sim_positions:
            for p in sim_positions:
                try:
                    curr = get_current_price(p.get('token_id',''), p['entry'])
                    pt.update_price(p['token_id'], curr)
                except:
                    pass

        # Monitor semua posisi
        monitor_positions(client, open_orders, sim_positions)

        # Print performance summary tiap 10 cycle
        if use_tracker:
            try:
                pt.print_summary()
            except:
                pass

        # Hitung sisa balance untuk reserve
        total_allocated = (len(open_orders) + len(sim_positions)) * MAX_ORDER_SIZE
        reserve = bal - total_allocated if not SIMULATION_MODE else 999

        # Cek slot tersedia
        slots = MAX_POSITIONS - len(open_orders) - len(sim_positions)
        can_order = (slots > 0)
        if not can_order:
            log(f"⏸️  Posisi penuh ({MAX_POSITIONS}/{MAX_POSITIONS}) — ANALISA terus, order diblokir")
        else:
            log(f"   Slots available: {slots} | Reserve: ${reserve:.2f}")

        if not SIMULATION_MODE and bal < MIN_BALANCE:
            log(f"⏸️  Balance ${bal:.2f} < ${MIN_BALANCE} minimum — ANALISA terus, order diblokir")
            can_order = False

        # Scan & filter market
        log(f"\n🔍 Scanning markets...")
        log(f"   Filter: >${MIN_VOLUME_24H:,.0f} vol, {MIN_PRICE}-{MAX_PRICE} price, "
            f">{MIN_DAYS_TO_EXPIRY}d, skip vol-drop>{MAX_VOL_DROP_24H:.0%}")
        candidates = fetch_markets()
        candidates = enrich_tokens(candidates)
        log(f"   {len(candidates)} kandidat lolos filter")

        if not candidates:
            log("   Tidak ada kandidat, skip cycle")
            time.sleep(SCAN_INTERVAL)
            continue

        placed = 0
        # Prioritaskan GEOPOLITICS > POLITICS > ECONOMICS > SPORTS_SEASON
        priority = {'GEOPOLITICS': 0, 'POLITICS': 1, 'ECONOMICS': 2, 'SPORTS_SEASON': 3}
        candidates_sorted = sorted(candidates[:20], key=lambda x: priority.get(x.get('category','POLITICS'), 1))

        # v6: Kalau ada slot → prioritaskan watchlist dulu
        if can_order:
            candidates_sorted = get_watchlist_priority(candidates_sorted, sim_positions, open_orders)

        for m in candidates_sorted:
            q   = m['question']
            yp  = m['yes_price']
            np_ = m['no_price']
            mkey = q[:40]
            d1   = m.get('one_day_change')
            d7   = m.get('one_week_change')
            liq  = m.get('liquidity_num', 0)
            cat  = m.get('category', 'POLITICS')
            cat_cfg     = CATEGORIES.get(cat, CATEGORIES['POLITICS'])
            cat_min_conf = cat_cfg['min_conf']
            cat_weight   = cat_cfg['weight']

            # Skip SPORTS_SEASON kalau volume < 1 juta (tidak worth it)
            if cat == 'SPORTS_SEASON' and m.get('volume24h', 0) < 1_000_000:
                log(f"\n   🏆 Skip sport (vol rendah): {q[:50]}")
                continue

            # Cek cooldown (hanya untuk keputusan order, bukan analisa)
            in_cooldown = (time.time() - market_cooldown.get(mkey, 0) < COOLDOWN_SECS)
            if in_cooldown and can_order:
                mins_left = int((COOLDOWN_SECS - (time.time() - market_cooldown[mkey])) / 60)
                log(f"\n   ⏳ {q[:45]} — cooldown {mins_left}m")
                continue

            # ── v6: Cek duplikat — sim_positions & open_orders ──
            in_real = any(
                o.get('asset_id','') in [m.get('yes_token',''), m.get('no_token','')]
                for o in open_orders
            )
            in_sim = any(p['market'][:40] == mkey for p in sim_positions)
            already_have = in_real or in_sim

            if already_have:
                log(f"\n   ⏭️  {q[:45]} — sudah ada posisi, skip order")
                continue  # jangan analisa ulang market yang sudah dipegang

            liq_tag = f"💎liq=${liq:,.0f}" if liq >= MIN_LIQUIDITY else f"liq=${liq:,.0f}"
            d1_tag  = f"d1={d1:+.3f}" if d1 is not None else "d1=N/A"
            cat_icon = {'GEOPOLITICS':'🌍','POLITICS':'🗳️','ECONOMICS':'💹','SPORTS_SEASON':'🏆'}.get(cat,'📌')
            slot_tag = f"[SLOT={slots}]" if can_order else "[NO-SLOT, BELAJAR]"
            log(f"\n   📊 {slot_tag} {q[:55]}")
            log(f"      {cat_icon} [{cat}] wt={cat_weight}x conf≥{cat_min_conf}%")
            log(f"      YES={yp:.3f} NO={np_:.3f} | vol=${m['volume24h']:,.0f} | {liq_tag} | {d1_tag} | {m['days_left']}d left")

            # Multi-source AI analysis + momentum + scoring (v5/v6/v8)
            log(f"      🧠 Analyzing (3 sources + scoring + calibration + v8 PRO)...")
            from smart_analyzer import analyze_smart
            ana = analyze_smart(
                q, yp, np_,
                one_day_change=d1, one_week_change=d7,
                liquidity_num=liq, days_left=m['days_left'],
                yes_token_id=m.get('yes_token'),
            )
            rec    = ana['rec']
            conf   = ana['conf']
            reason = ana['reason']
            score  = ana.get('score', 0)
            ai_prob = ana.get('ai_prob', None)

            # Apply category weight ke confidence
            if rec != 'SKIP' and cat_weight != 1.0:
                conf_adj = min(int(conf * cat_weight), 95)
                log(f"      ⚖️  Category weight {cat_weight}x: conf {conf}% → {conf_adj}%")
                conf = conf_adj

            log(f"      → {rec} ({conf}%) score={score}/100 | {reason[:80]}")
            log_event('ANALYSIS', {
                'market': q[:60], 'yes_price': yp, 'days': m['days_left'],
                'rec': rec, 'conf': conf, 'reason': reason[:80],
                'liquidity': liq, 'd1_change': d1,
                'category': cat, 'score': score,
            })

            # v6: Update daily stats (selalu, terlepas dari slot)
            _update_daily_stats(
                entry_type='SKIP' if (rec == 'SKIP' or conf < cat_min_conf) else 'ORDER',
                score=score, conf=conf,
                reason=reason[:60] if rec == 'SKIP' else None
            )

            # v5/v6: Cek confidence threshold per kategori
            if rec == 'SKIP' or conf < cat_min_conf:
                skip_reason = reason if rec == 'SKIP' else f"conf {conf}% < cat_min {cat_min_conf}%"
                log(f"      ⏭️  Skip ({rec}, conf={conf}% < {cat_min_conf}% [{cat}])")
                learning_log_skip(q, yp, cat, skip_reason, ai_prob=ai_prob, score=score, conf=conf)
                if can_order:
                    market_cooldown[mkey] = time.time()
                    save_sim_state(sim_positions, market_cooldown)
                continue

            # Kualitas bagus — cek apakah bisa order
            if not can_order:
                # Tidak bisa order karena slots penuh → masuk watchlist
                log(f"      📌 Bagus (score={score} conf={conf}%) tapi NO SLOT → watchlist")
                add_to_watchlist(q, rec, score, conf, reason='no_slot')
                learning_log_skip(q, yp, cat, f"no_slot score={score} conf={conf}%",
                                  ai_prob=ai_prob, score=score, conf=conf)
                continue

            # Pilih token & harga
            token_id = m['yes_token'] if rec == 'YES' else m['no_token']
            price    = yp if rec == 'YES' else np_

            if not token_id:
                log("      ⏭️  No token, skip")
                learning_log_skip(q, yp, cat, "no_token_id", ai_prob=ai_prob, score=score, conf=conf)
                continue

            # ── Better Position Sizing ──────────────────────────
            kelly = ana.get('kelly_size', ORDER_SIZE)
            order_size = max(MIN_ORDER_SIZE, min(MAX_ORDER_SIZE, kelly))

            # ── Feature 3: Correlation check — kurangi size 50% ──
            if check_correlation(q, sim_positions):
                order_size = max(MIN_ORDER_SIZE, order_size * 0.50)
                log(f"⚠️ Correlated market — size reduced 50% → ${order_size:.2f}")
            if not SIMULATION_MODE:
                order_size = min(order_size, max(0, bal - MIN_BALANCE))
                if order_size < MIN_ORDER_SIZE:
                    log(f"      ⏭️  Insufficient balance untuk order (bal=${bal:.2f})")
                    add_to_watchlist(q, rec, score, conf, reason='no_slot')
                    continue
            order_size = round(order_size, 2)

            log(f"      🎯 ORDER: {rec} @ ${price:.3f} | conf={conf}% | score={score}/100 | kelly=${kelly:.2f} → size=${order_size}")

            result = place_order_safe(client, token_id, price, order_size, m['tick_size'])
            market_cooldown[mkey] = time.time()

            if result.get('success'):
                placed += 1
                # Kalau berhasil order → hapus dari watchlist
                remove_from_watchlist(q)
                entry = round(price - m['tick_size'], 3)

                # v5/v6: Learning log — catat order
                learning_log_order(
                    market=q, rec=rec, yes_price=yp, conf=conf,
                    edge=ana.get('edge', 0), score=score, category=cat,
                    ai_prob=ai_prob, kelly_size=order_size, days_left=m['days_left']
                )

                if result.get('sim'):
                    sim_positions.append({
                        'market': q, 'rec': rec,
                        'entry': entry,
                        'size': order_size, 'token_id': token_id,
                        'ts': datetime.now().isoformat(),
                        'category': cat,
                    })
                    save_sim_state(sim_positions, market_cooldown)
                    log(f"      🔵 SIM position recorded (${order_size}) [{cat}]")

                    # ── Feature 5: Discord notification ──────────────
                    try:
                        _discord_msg = (
                            f"🎯 **SIM ORDER BARU!**\n"
                            f"📊 {q[:50]}\n"
                            f"{rec} @ ${price:.3f} | conf={conf}% | score={score}/100\n"
                            f"🏷️ {cat}"
                        )
                        import subprocess as _sp
                        _sp.Popen([
                            'python3', '-c',
                            f'import sys; sys.path.insert(0,"/home/work/.openclaw/workspace/polymarket-bot"); '
                            f'from notify_discord import send_discord; send_discord({repr(_discord_msg)})'
                        ])
                    except Exception as _disc_err:
                        log(f"      ⚠️ Discord notif error: {_disc_err}")
                    if use_tracker:
                        try:
                            pt.record_entry(
                                market=q, rec=rec,
                                entry_price=entry,
                                size=order_size,
                                token_id=token_id,
                                confidence=conf,
                                edge=ana.get('edge', 0.0)
                            )
                        except Exception as e:
                            log(f"      ⚠️  Tracker error: {e}")
                else:
                    log(f"      ✅ LIVE ORDER: {result.get('orderID','')[:25]}...")

                # Sudah cukup order untuk cycle ini
                if placed >= slots:
                    log(f"\n   Slot terisi ({placed}/{slots}), lanjut scan untuk belajar...")
                    can_order = False  # tidak bisa order lagi, tapi scan terus
            else:
                log(f"      ❌ Failed: {result.get('error','')[:50]}")

        if placed == 0:
            log(f"\n   No orders this cycle")

        log(f"\n💤 Next scan in {SCAN_INTERVAL}s...")
        time.sleep(SCAN_INTERVAL)

      except Exception as e_cycle:
        total_errors += 1
        log(f"⚠️ Cycle error #{total_errors}: {e_cycle} — lanjut cycle berikutnya")
        time.sleep(SCAN_INTERVAL)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        log("\n🛑 Stopped manually")
    except Exception as e:
        log(f"\n❌ Fatal: {e}")
        import traceback; traceback.print_exc()
