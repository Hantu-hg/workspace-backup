"""
SMART ANALYZER v5 - AI-powered Polymarket analysis
===================================================
Upgrade v5:
- Market-implied probability anchor (skip kalau AI & market setuju <10% selisih)
- Calibration: market >50% YES → AI harus lebih kritis
- Minimum evidence threshold: >= 2 dari 3 sources harus punya signal jelas
- Scoring system 0-100 (evidence + edge + liquidity + time horizon)
- Improved Wikipedia questions (spesifik per market type)

Upgrade v5.1 (Geopolitik):
- Kalau topic == 'iran' atau 'geopolitics' → gunakan geopolitik_brain.analyze_geopolitik()
- geopolitik_brain memberikan analisis lebih dalam: event type detection, indikator spesifik

Upgrade v5.2 (Stability):
- Semua fungsi dibungkus try/except — tidak ada exception yang lolos ke atas
- Safe defaults untuk setiap fungsi kalau terjadi error
- Format string aman terhadap None values
"""
import subprocess, json, re, os
from dotenv import load_dotenv
load_dotenv()

# ── Import Event Calendar (Fitur 1 v8) ──────────────────────
try:
    from event_calendar import get_upcoming_events
    _EVENT_CALENDAR_AVAILABLE = True
except ImportError:
    _EVENT_CALENDAR_AVAILABLE = False

# ── Import OrderBook Analyzer (Fitur 2 v8) ──────────────────
try:
    from orderbook_analyzer import get_orderbook_signal
    _ORDERBOOK_AVAILABLE = True
except ImportError:
    _ORDERBOOK_AVAILABLE = False

# ── Import Geopolitik Brain ──────────────────────────────────
try:
    from geopolitik_brain import analyze_geopolitik, detect_event_type
    _GEO_BRAIN_AVAILABLE = True
except ImportError:
    _GEO_BRAIN_AVAILABLE = False

# Keyword untuk routing ke geopolitik_brain
_GEOPOLITIK_KEYWORDS = [
    'iran', 'tehran', 'hormuz', 'irgc', 'khamenei',
    'ukraine', 'russia', 'zelensky', 'putin', 'kyiv',
    'china', 'taiwan', 'beijing', 'pla', 'straits',
    'israel', 'gaza', 'hamas', 'netanyahu',
    'north korea', 'kim jong', 'pyongyang', 'dprk',
    'nato', 'war', 'ceasefire', 'regime fall', 'regime change',
    'invasion', 'sanctions', 'military enter', 'forces enter',
    'ground troops', 'coup', 'uprising', 'revolution',
]

def _is_geopolitik_topic(question):
    """Cek apakah pertanyaan adalah topik geopolitik."""
    try:
        q = (question or '').lower()
        return any(kw in q for kw in _GEOPOLITIK_KEYWORDS)
    except Exception:
        return False

NEWS_SOURCES = {
    'iran':    ['https://en.wikipedia.org/wiki/2026_Iran_war'],
    'bitcoin': ['https://en.wikipedia.org/wiki/Bitcoin'],
    'nba':     ['https://en.wikipedia.org/wiki/2025%E2%80%9326_NBA_season'],
    'default': []
}

def get_topic(question):
    try:
        q = (question or '').lower()
        if any(w in q for w in ['iran','tehran','middle east','hormuz','ceasefire']): return 'iran'
        if any(w in q for w in ['bitcoin','btc','crypto','ethereum']): return 'bitcoin'
        if any(w in q for w in ['nba','spurs','lakers','finals','basketball','cavaliers','warriors']): return 'nba'
        return 'default'
    except Exception:
        return 'default'

# ── v5: Specific Wiki question builder ─────────────────────
def build_wiki_question(question):
    """
    Buat pertanyaan Wikipedia yang lebih tajam & spesifik
    sesuai pola market question.
    """
    try:
        q = (question or '').lower()

        # Pola: "X enter Y by date" → status militer/politik terbaru
        if any(w in q for w in ['enter','invade','deploy','ground troops','forces enter']):
            return (
                f"Has the military operation entered or deployed ground forces? "
                f"What is the current military/political status? "
                f"Is there active combat, or is it still air strikes only? "
                f"Original question: {question}"
            )

        # Pola: "X win election / become president"
        if any(w in q for w in ['win election','become president','win presidency','elected']):
            return (
                f"What do the latest polls show? "
                f"What is the current probability or polling average for this candidate/outcome? "
                f"Are there major developments affecting their chances? "
                f"Original question: {question}"
            )

        # Pola: "ceasefire / deal / agreement by date"
        if any(w in q for w in ['ceasefire','peace deal','agreement','truce','negotiat']):
            return (
                f"Are there active ceasefire negotiations? "
                f"How close is a deal to being signed? "
                f"What obstacles remain? What is the latest diplomatic status? "
                f"Original question: {question}"
            )

        # Pola: "price above / below / reach X"  (crypto, oil, ekonomi)
        if any(w in q for w in ['price','above','below','reach','exceed','$','btc','oil','rate']):
            return (
                f"What is the current price level and recent trend? "
                f"What do analysts forecast for the near term? "
                f"Is it approaching or moving away from the target level? "
                f"Original question: {question}"
            )

        # Pola: "NBA / championship / season winner"
        if any(w in q for w in ['nba','championship','finals','playoff','season']):
            return (
                f"Who are the current favorites to win? "
                f"What are the current standings and playoff probabilities? "
                f"Any injuries or upsets affecting the outcome? "
                f"Original question: {question}"
            )

        # Default: tetap tanya probabilitas tapi lebih fokus
        return (
            f"Based on current events and evidence, "
            f"what is the probability this will happen: {question}? "
            f"Give a specific percentage if possible, and list key evidence for and against."
        )
    except Exception:
        return str(question or '')

def gsk_summarize(url, question):
    """Fetch summary dari URL dengan fallback ke gsk search kalau gagal"""
    try:
        r = subprocess.run(['gsk', 'summarize', url, '--question', question],
            capture_output=True, text=True, timeout=40)
        try:
            data = json.loads(r.stdout)
            answer = data.get('data', {}).get('result', '')
            if answer and len(answer) > 30:
                if 'answer:' in answer.lower():
                    idx = answer.lower().index('answer:')
                    return answer[idx+7:].strip()[:600]
                return answer[:600]
        except Exception:
            if r.stdout and len(r.stdout) > 30:
                return r.stdout[:600]
    except Exception:
        pass

    # Fallback: kalau Wikipedia gagal, coba gsk search sebagai pengganti
    try:
        r2 = subprocess.run(['gsk', 'search', f'{question} wikipedia background'],
            capture_output=True, text=True, timeout=20)
        data2 = json.loads(r2.stdout)
        results = data2.get('data', {}).get('organic_results', [])
        if results:
            snippets = ' '.join(r.get('snippet','') for r in results[:3])
            return snippets[:600]
    except Exception:
        pass
    return ""

def gsk_search_snippets(question):
    try:
        q_safe = str(question or '')
        r = subprocess.run(['gsk', 'search', f'{q_safe} news 2026'],
            capture_output=True, text=True, timeout=25)
        try:
            data = json.loads(r.stdout)
            results = data.get('data', {}).get('organic_results', [])
            return '\n'.join([
                f"{x.get('title','') or ''} — {(x.get('snippet','') or '')[:120]}"
                for x in results[:5]
            ])
        except Exception:
            return (r.stdout or '')[:800]
    except Exception:
        return ""

def get_polymarket_context(question):
    """Ambil AI context description dari Polymarket (sudah dikurasi manusia)"""
    try:
        r = subprocess.run([
            'curl', '-s', '--max-time', '10',
            'https://gamma-api.polymarket.com/markets?active=true&closed=false&limit=30&order=volume24hr&ascending=false'
        ], capture_output=True, text=True, timeout=15)
        markets = json.loads(r.stdout)
        q_lower = (question or '').lower()[:35]
        for m in markets:
            if q_lower[:20] in (m.get('question') or '').lower():
                events = m.get('events', [])
                if events:
                    ctx = events[0].get('eventMetadata', {}).get('context_description', '')
                    if ctx and len(ctx) > 50:
                        return ctx[:800]
        return ""
    except Exception:
        return ""

def parse_probability(text):
    """Parse angka probabilitas dari teks AI"""
    try:
        if not text:
            return None
        text_lower = text.lower()
        for match in re.findall(r'(\d+)\s*%', text):
            v = int(match)
            if 15 <= v <= 90:
                return v / 100
        if any(w in text_lower for w in ['near certain','almost certain','very high probability','highly likely','strongly likely']):
            return 0.80
        if any(w in text_lower for w in ['high probability','high and increasing','likely','probable','expected']):
            return 0.68
        if any(w in text_lower for w in ['moderate','possible','could','may']):
            return 0.50
        if any(w in text_lower for w in ['low probability','unlikely','improbable','doubtful']):
            return 0.28
        if any(w in text_lower for w in ['very unlikely','highly unlikely','minimal chance','very low']):
            return 0.12
        return None
    except Exception:
        return None

def sentiment_score(text):
    """Hitung bull/bear score dari teks"""
    try:
        if not text:
            return 0, 0
        t = text.lower()
        bull_kw = ['deploy','enter','advance','ground','imminent','troops','surge','win',
                   'likely','confirmed','approved','launched','attack','offensive','invasion',
                   'championship','finals','first place','leading']
        bear_kw = ['hesitance','stalled','rejected','failed','ceasefire','peace','unlikely',
                   'no deal','delay','retreat','negotiat','diplomacy','talks','agreement',
                   'eliminated','lost','defeat','last place']
        bull = sum(1 for w in bull_kw if w in t)
        bear = sum(1 for w in bear_kw if w in t)
        return bull, bear
    except Exception:
        return 0, 0

# ── Feature 1: Social Sentiment (Layer 4) ───────────────────
def get_social_sentiment(question):
    """
    Cari sentimen Twitter/Reddit via gsk search.
    Return prob 0.0-1.0 berdasarkan kata bullish vs bearish.
    """
    try:
        q_safe = str(question or '')
        query = f"{q_safe} twitter reddit sentiment 2026"
        r = subprocess.run(['gsk', 'search', query],
            capture_output=True, text=True, timeout=25)
        try:
            data = json.loads(r.stdout)
            results = data.get('data', {}).get('organic_results', [])
            text = ' '.join([
                (x.get('title', '') or '') + ' ' + (x.get('snippet', '') or '')
                for x in results[:8]
            ]).lower()
        except Exception:
            text = (r.stdout or '').lower()

        if not text or len(text) < 30:
            return None

        bullish_kw = ['surge', 'likely', 'confirmed', 'yes', ' up ', 'win', 'happening',
                      'rising', 'bullish', 'positive', 'support', 'expects', 'probable']
        bearish_kw = ['unlikely', 'no ', 'down', 'fail', 'lose', 'cancelled', 'delayed',
                      'falling', 'bearish', 'negative', 'doubts', 'improbable', 'rejected']

        bull = sum(1 for w in bullish_kw if w in text)
        bear = sum(1 for w in bearish_kw if w in text)

        if bull + bear == 0:
            return None

        prob = bull / (bull + bear)
        # Skala ke range lebih sempit (0.25-0.75) supaya tidak over-confident
        prob_scaled = 0.25 + prob * 0.50
        print(f"      🐦 Social sentiment → bull={bull} bear={bear} → {prob_scaled:.2f}")
        return round(prob_scaled, 3)
    except Exception as e:
        print(f"      ⚠️  Social sentiment error: {e}")
        return None


# ── Feature 2: Price Anomaly Detector ───────────────────────
def detect_price_anomaly(yes_price, one_day_change, one_week_change):
    """
    Deteksi anomali harga:
    - SUSPICIOUS_PUMP  : naik >5% sehari
    - SUSPICIOUS_DUMP  : turun >5% sehari
    - OVERBOUGHT       : naik >15% seminggu
    - OVERSOLD         : turun >15% seminggu
    - None             : normal
    """
    try:
        d1 = float(one_day_change) if one_day_change is not None else 0.0
        d7 = float(one_week_change) if one_week_change is not None else 0.0

        if d7 > 0.15:
            return 'OVERBOUGHT'
        if d7 < -0.15:
            return 'OVERSOLD'
        if d1 > 0.05:
            return 'SUSPICIOUS_PUMP'
        if d1 < -0.05:
            return 'SUSPICIOUS_DUMP'
        return None
    except Exception:
        return None


def kelly_size(edge, bankroll=10.0, max_size=5.0, fraction=0.25):
    """Kelly Criterion: optimal bet size"""
    try:
        if edge <= 0:
            return 0
        kelly_f = (edge / (1 - edge + 0.001)) * fraction
        size = min(bankroll * kelly_f, max_size)
        return round(max(size, 5.0), 2)
    except Exception:
        return 5.0

def apply_momentum_filter(rec: str, conf: int, edge: float,
                          one_day_change=None, one_week_change=None) -> tuple:
    """
    Sesuaikan confidence berdasarkan price momentum.
    """
    try:
        if rec == 'SKIP':
            return conf, edge, ''

        notes = []
        adj_conf = conf if conf is not None else 0
        adj_edge = edge if edge is not None else 0.0

        d1 = one_day_change
        d7 = one_week_change

        if d1 is None and d7 is None:
            return adj_conf, adj_edge, 'no_momentum_data'

        # Pastikan d1 dan d7 aman untuk format
        d1_safe = d1 if d1 is not None else 0.0
        d7_safe = d7 if d7 is not None else 0.0
        d1_str = f'{d1_safe:.3f}' if d1 is not None else 'N/A'
        d7_str = f'{d7_safe:.3f}' if d7 is not None else 'N/A'

        yes_rising  = (d1 is not None and d1 > 0.01) or (d7 is not None and d7 > 0.02)
        yes_falling = (d1 is not None and d1 < -0.01) or (d7 is not None and d7 < -0.02)

        if rec == 'YES':
            if yes_rising:
                adj_conf = min(adj_conf + 10, 95)
                adj_edge = round(adj_edge + 0.03, 4)
                notes.append(f'momentum+10%(YES↑d1={d1_str})')
            elif yes_falling:
                adj_conf = max(adj_conf - 20, 0)
                adj_edge = round(adj_edge - 0.05, 4)
                notes.append(f'momentum-20%(YES↓d1={d1_str})')  # use d1_str (safe None-proof)
        elif rec == 'NO':
            if yes_falling:
                adj_conf = min(adj_conf + 10, 95)
                adj_edge = round(adj_edge + 0.03, 4)
                notes.append(f'momentum+10%(NO↓d1={d1_str})')
            elif yes_rising:
                adj_conf = max(adj_conf - 20, 0)
                adj_edge = round(adj_edge - 0.05, 4)
                notes.append(f'momentum-20%(NO↑d1={d1_str})')  # use d1_str (safe None-proof)

        note = ' | '.join(notes) if notes else 'flat_momentum'
        return adj_conf, adj_edge, note
    except Exception as e:
        # Safe fallback: return original values
        return (conf or 0), (edge or 0.0), f'momentum_error:{e}'


# ── v5: Scoring System ──────────────────────────────────────
def compute_opportunity_score(
    num_sources_with_signal: int,
    edge: float,
    liquidity_num: float,
    days_left: int
) -> int:
    """
    Score 0-100 untuk prioritas order.

    - Evidence strength (berapa sumber setuju)  : 0-30 pts
    - Edge size (AI prob vs market)             : 0-30 pts
    - Market liquidity                          : 0-20 pts
    - Time horizon                              : 0-20 pts

    Hanya order kalau score >= 70  # dinaikkan dari 65 (win rate 30% < 40%)
    """
    try:
        # Evidence strength
        n = min(int(num_sources_with_signal or 0), 3)
        evidence_pts = {0: 0, 1: 10, 2: 22, 3: 30}.get(n, 30)

        # Edge size (cap at 0.30 → 30 pts)
        edge_safe = abs(float(edge or 0))
        edge_pts = min(int(edge_safe * 100), 30)

        # Liquidity
        liq = float(liquidity_num or 0)
        if liq >= 500_000:
            liq_pts = 20
        elif liq >= 200_000:
            liq_pts = 10
        else:
            liq_pts = 0

        # Time horizon
        dl = int(days_left or 0)
        if 7 <= dl <= 30:
            time_pts = 20
        elif 30 < dl <= 90:
            time_pts = 15
        elif dl > 90:
            time_pts = 10
        else:  # < 7 hari
            time_pts = 0

        total = evidence_pts + edge_pts + liq_pts + time_pts
        return min(total, 100)
    except Exception:
        return 0


def analyze_smart(question, yes_price, no_price,
                  one_day_change=None, one_week_change=None,
                  liquidity_num=0, days_left=30, yes_token_id=None):
    """
    Smart multi-source analysis v5.2 / v8:
    1. Estimasi probabilitas "YES" dari berbagai sumber
    2. Kalibrasi: market >50% → AI lebih kritis
    3. Skip kalau AI & market setuju (selisih <10%)
    4. Butuh minimum 2 dari 3 sumber punya signal jelas
    5. Scoring system 0-100, hanya order kalau >= 65
    6. Apply price momentum filter

    v5.1: Geopolitik topics → route ke geopolitik_brain untuk analisis lebih dalam.
    v5.2: Full try/except — tidak pernah raise exception ke caller.
    v8: + Event Calendar boost (Fitur 1) + OrderBook signal adj (Fitur 2).
    """
    try:
        # Sanitize inputs
        question = str(question or '')
        yes_price = float(yes_price or 0.5)
        no_price  = float(no_price  or 0.5)
        liquidity_num = float(liquidity_num or 0)
        days_left = int(days_left or 30)

        # ── v5.1: Route ke Geopolitik Brain ──────────────────────
        if _GEO_BRAIN_AVAILABLE and _is_geopolitik_topic(question):
            print(f"      🌍 [ROUTING] Geopolitik topic detected → geopolitik_brain")
            try:
                return analyze_geopolitik(
                    question, yes_price, no_price,
                    one_day_change=one_day_change,
                    one_week_change=one_week_change,
                    liquidity_num=liquidity_num,
                    days_left=days_left,
                )
            except Exception as geo_err:
                print(f"      ⚠️  geopolitik_brain error: {geo_err}, falling back to standard")

        topic = get_topic(question)
        sources = NEWS_SOURCES.get(topic, [])
        MIN_EDGE = 0.10

        market_implied_prob = yes_price   # anchor dari pasar
        print(f"      🔎 Topic: {topic} | market_implied={market_implied_prob:.0%}")

        prob_estimates = []
        reasoning_parts = []
        sources_with_signal = 0          # v5: hitung sumber yang punya signal jelas

        # ── Layer 1: Wikipedia AI Summary (v5: pertanyaan spesifik) ──
        try:
            for url in sources[:1]:
                wiki_question = build_wiki_question(question)
                answer = gsk_summarize(url, wiki_question)
                if answer and len(answer) > 50:
                    p = parse_probability(answer)
                    if p:
                        # v5 Kalibrasi: kalau market sudah >50%, wiki harus lebih skeptis
                        if market_implied_prob > 0.50:
                            if p > market_implied_prob:
                                p_adj = p * 0.70 + market_implied_prob * 0.30
                                print(f"      📚 Wiki → prob={p:.0%} → calibrated={p_adj:.0%} (market>{market_implied_prob:.0%}, skeptic)")
                                p = p_adj
                            else:
                                print(f"      📚 Wiki → prob={p:.0%} (bearish vs market, trusted)")
                        else:
                            print(f"      📚 Wiki → prob={p:.0%}")
                        prob_estimates.append(('wiki', p))
                        reasoning_parts.append(f"Wiki:{p:.0%}")
                        sources_with_signal += 1
                    else:
                        bull, bear = sentiment_score(answer)
                        if bull + bear > 0:
                            p_sent = bull / (bull + bear)
                            if market_implied_prob > 0.50 and p_sent > market_implied_prob:
                                p_sent = p_sent * 0.70 + market_implied_prob * 0.30
                            prob_estimates.append(('wiki_sent', p_sent))
                            reasoning_parts.append(f"WikiSent:{p_sent:.0%}(b{bull}v{bear})")
                            print(f"      📚 Wiki sentiment → bull={bull} bear={bear} → {p_sent:.0%}")
                            sources_with_signal += 1
        except Exception as wiki_err:
            print(f"      ⚠️  Wiki layer error: {wiki_err}")

        # ── Layer 2: Polymarket Curator Context ──────────────────
        try:
            ctx = get_polymarket_context(question)
            if ctx:
                p_ctx = parse_probability(ctx)
                bull, bear = sentiment_score(ctx)
                if p_ctx:
                    prob_estimates.append(('poly_ctx', p_ctx))
                    reasoning_parts.append(f"PolyCtx:{p_ctx:.0%}")
                    print(f"      📋 PolyCtx → prob={p_ctx:.0%}")
                    sources_with_signal += 1
                elif bull + bear > 0:
                    p_ctx = 0.2 + (bull / (bull + bear)) * 0.6
                    prob_estimates.append(('poly_ctx', p_ctx))
                    reasoning_parts.append(f"PolyCtxSent:{p_ctx:.0%}(b{bull}v{bear})")
                    print(f"      📋 PolyCtx sentiment → bull={bull} bear={bear} → {p_ctx:.0%}")
                    sources_with_signal += 1
        except Exception as ctx_err:
            print(f"      ⚠️  PolyCtx layer error: {ctx_err}")

        # ── Layer 3: Live News Search ─────────────────────────────
        try:
            snippets = gsk_search_snippets(question)
            if snippets:
                bull, bear = sentiment_score(snippets)
                if bull + bear > 0:
                    p_news = 0.2 + (bull / (bull + bear)) * 0.6
                    prob_estimates.append(('news', p_news))
                    reasoning_parts.append(f"News:{p_news:.0%}(b{bull}v{bear})")
                    print(f"      📰 News → bull={bull} bear={bear} → {p_news:.0%}")
                    sources_with_signal += 1
        except Exception as news_err:
            print(f"      ⚠️  News layer error: {news_err}")

        # ── Feature 2: Price Anomaly Detection ───────────────────
        anomaly = None
        try:
            anomaly = detect_price_anomaly(yes_price, one_day_change, one_week_change)
            if anomaly:
                print(f"      ⚠️  Price anomaly detected: {anomaly}")
        except Exception as anom_err:
            print(f"      ⚠️  Anomaly detection error: {anom_err}")

        # OVERBOUGHT → skip langsung sebelum kalkulasi lebih lanjut
        if anomaly == 'OVERBOUGHT':
            return {
                'rec': 'SKIP', 'conf': 0,
                'reason': f'OVERBOUGHT: 1w={one_week_change:.3f} > +15%, skip to avoid buying top',
                'score': 0, 'sources_with_signal': sources_with_signal
            }

        # ── Feature 1: Social Sentiment — Layer 4 (conditional) ──
        try:
            # Hitung std dev dari prob_estimates yang ada
            _probs = [p for _, p in prob_estimates]
            import statistics
            _inconsistent = (len(_probs) >= 2 and statistics.stdev(_probs) > 0.15)
            _need_backup = (sources_with_signal < 2)

            if _need_backup or _inconsistent:
                reason_l4 = "backup" if _need_backup else f"inconsistent(std>{statistics.stdev(_probs):.2f})"
                print(f"      🐦 [Layer 4] Social sentiment aktif ({reason_l4})...")
                p_social = get_social_sentiment(question)
                if p_social is not None:
                    prob_estimates.append(('social', p_social))
                    reasoning_parts.append(f"Social:{p_social:.0%}")
                    sources_with_signal += 1
            else:
                print(f"      🐦 [Layer 4] Social sentiment dilewati (sources={sources_with_signal}≥2, consistent)")
        except Exception as social_err:
            print(f"      ⚠️  Layer 4 social error: {social_err}")

        if not prob_estimates:
            return {
                'rec': 'SKIP', 'conf': 0,
                'reason': 'No data sources available',
                'score': 0, 'sources_with_signal': 0
            }

        # ── Minimum evidence: cukup 1 sumber kalau itu Polymarket context ──
        has_poly_ctx = any(src in ('poly_ctx',) for src, _ in prob_estimates)
        if sources_with_signal < 1 or (sources_with_signal < 2 and not has_poly_ctx):
            ai_prob_raw = sum(p for _, p in prob_estimates) / len(prob_estimates) if prob_estimates else 0.5
            return {
                'rec': 'SKIP', 'conf': 0,
                'ai_prob': ai_prob_raw,
                'reason': f"Insufficient evidence: only {sources_with_signal}/3 sources (no PolyCtx)",
                'score': 0, 'sources_with_signal': sources_with_signal
            }

        # ── Fitur 1 v8: Event Calendar boost ─────────────────────
        _event_boost_conf = 0
        _topic_category = topic.upper() if topic != 'default' else 'GEOPOLITICS'
        if _topic_category == 'iran':
            _topic_category = 'GEOPOLITICS'
        elif _topic_category == 'nba':
            _topic_category = 'SPORTS_SEASON'
        elif _topic_category == 'bitcoin':
            _topic_category = 'ECONOMICS'
        else:
            _topic_category = 'GEOPOLITICS'

        if _EVENT_CALENDAR_AVAILABLE:
            try:
                ev = get_upcoming_events(question, _topic_category)
                if ev['has_event']:
                    boost_pts = int(ev['boost'] * 100)
                    _event_boost_conf = boost_pts
                    reasoning_parts.append(f"EventCal:{ev['urgency']}")
                    print(f"      📅 Event detected ({ev['urgency']}): conf +{boost_pts}%")
                else:
                    print(f"      📅 Event Calendar: no upcoming events detected")
            except Exception as ev_err:
                print(f"      ⚠️  Event Calendar error: {ev_err}")

        # ── Weighted Average Probability ─────────────────────────
        weights = {'wiki': 0.45, 'wiki_sent': 0.35, 'poly_ctx': 0.35, 'news': 0.20, 'social': 0.25}
        total_w = sum(weights.get(src, 0.2) for src, _ in prob_estimates)
        ai_prob = sum(p * weights.get(src, 0.2) for src, p in prob_estimates) / total_w

        print(f"      🧮 Final AI prob: {ai_prob:.2f} | market={market_implied_prob:.2f} | sources_signal={sources_with_signal}/3")

        # ── v5: Skip kalau AI dan market sudah setuju (selisih <10%) ─
        diff_from_market = abs(ai_prob - market_implied_prob)
        if diff_from_market < 0.10:
            return {
                'rec': 'SKIP', 'conf': 0,
                'ai_prob': ai_prob,
                'reason': f"AI & market agree (diff={diff_from_market:.0%} < 10%), no edge",
                'score': 0, 'sources_with_signal': sources_with_signal
            }

        # ── Edge Calculation ─────────────────────────────────────
        edge_yes = ai_prob - yes_price
        edge_no  = (1 - ai_prob) - no_price

        print(f"      📊 edge_YES={edge_yes:+.2f} edge_NO={edge_no:+.2f} | min={MIN_EDGE:.0%}")

        # ── Feature 2: Apply anomaly penalty ke edge/conf ────────
        anomaly_warning = ''
        if anomaly == 'SUSPICIOUS_PUMP':
            anomaly_warning = f' ⚠️PUMP(d1={one_day_change:.3f})'
            print(f"      ⚠️  SUSPICIOUS_PUMP: confidence akan dikurangi 20%")
        elif anomaly == 'SUSPICIOUS_DUMP':
            anomaly_warning = f' ⚠️DUMP(d1={one_day_change:.3f})'

        reason = f"AI={ai_prob:.0%} mkt={market_implied_prob:.0%}{anomaly_warning} | " + " | ".join(reasoning_parts)

        # ── Fitur 2 v8: OrderBook signal adjustment ───────────────
        _ob_conf_adj = 0
        if _ORDERBOOK_AVAILABLE and yes_token_id:
            try:
                ob = get_orderbook_signal(yes_token_id, yes_price)
                _ob_conf_adj = ob['confidence_adj']
                print(f"      📊 OrderBook: {ob['signal']} adj={ob['confidence_adj']:+d} ({ob['reason']})")
            except Exception as ob_err:
                print(f"      ⚠️  OrderBook error: {ob_err}")

        # ── Decision Logic + Scoring ─────────────────────────────
        if ai_prob >= 0.55 and edge_yes >= MIN_EDGE:
            conf = min(int(edge_yes * 180 + 45), 93)
            # Feature 2 (legacy): Kurangi conf 20% kalau SUSPICIOUS_PUMP
            if anomaly == 'SUSPICIOUS_PUMP':
                conf = max(int(conf * 0.80), 0)
                print(f"      ⚠️  Conf dikurangi 20% karena SUSPICIOUS_PUMP → {conf}%")
            # v8: Apply Event Calendar boost
            if _event_boost_conf > 0:
                conf = min(conf + _event_boost_conf, 95)
                print(f"      📅 Event boost applied: conf → {conf}%")
            # v8: Apply OrderBook adj
            if _ob_conf_adj != 0:
                conf = max(min(conf + _ob_conf_adj, 95), 0)
                print(f"      📊 OrderBook adj applied: conf → {conf}%")
            size = kelly_size(edge_yes)
            score = compute_opportunity_score(sources_with_signal, edge_yes, liquidity_num, days_left)
            print(f"      🏆 Score: {score}/100 (need >=60)")
            if score < 60:
                return {
                    'rec': 'SKIP', 'conf': conf,
                    'ai_prob': ai_prob, 'score': score,
                    'reason': f"Score too low ({score}/100 < 60) | {reason}",
                    'sources_with_signal': sources_with_signal
                }
            adj_conf, adj_edge, mom_note = apply_momentum_filter(
                'YES', conf, edge_yes, one_day_change, one_week_change)
            return {
                'rec': 'YES', 'conf': adj_conf, 'edge': adj_edge,
                'ai_prob': ai_prob, 'kelly_size': size,
                'score': score, 'sources_with_signal': sources_with_signal,
                'reason': f"BUY YES score={score} | {reason} | {mom_note}"
            }

        elif ai_prob <= 0.45 and edge_no >= MIN_EDGE:
            conf = min(int(edge_no * 180 + 45), 93)
            # Feature 2 (legacy): Kurangi conf 20% kalau SUSPICIOUS_PUMP (pada NO juga)
            if anomaly == 'SUSPICIOUS_PUMP':
                conf = max(int(conf * 0.80), 0)
                print(f"      ⚠️  Conf dikurangi 20% karena SUSPICIOUS_PUMP → {conf}%")
            # v8: Apply Event Calendar boost
            if _event_boost_conf > 0:
                conf = min(conf + _event_boost_conf, 95)
                print(f"      📅 Event boost applied: conf → {conf}%")
            # v8: Apply OrderBook adj (inverted for NO: SELL signal on YES = BUY pressure on NO)
            ob_adj_no = -_ob_conf_adj  # BUY pressure on YES token → bad for NO
            if ob_adj_no != 0:
                conf = max(min(conf + ob_adj_no, 95), 0)
                print(f"      📊 OrderBook adj (NO) applied: conf → {conf}%")
            size = kelly_size(edge_no)
            score = compute_opportunity_score(sources_with_signal, edge_no, liquidity_num, days_left)
            print(f"      🏆 Score: {score}/100 (need >=60)")
            if score < 60:
                return {
                    'rec': 'SKIP', 'conf': conf,
                    'ai_prob': ai_prob, 'score': score,
                    'reason': f"Score too low ({score}/100 < 60) | {reason}",
                    'sources_with_signal': sources_with_signal
                }
            adj_conf, adj_edge, mom_note = apply_momentum_filter(
                'NO', conf, edge_no, one_day_change, one_week_change)
            return {
                'rec': 'NO', 'conf': adj_conf, 'edge': adj_edge,
                'ai_prob': ai_prob, 'kelly_size': size,
                'score': score, 'sources_with_signal': sources_with_signal,
                'reason': f"BUY NO score={score} | {reason} | {mom_note}"
            }

        else:
            best_edge = max(edge_yes, edge_no)
            conf = max(int(best_edge * 100 + 10), 0)
            return {
                'rec': 'SKIP', 'conf': conf,
                'ai_prob': ai_prob,
                'reason': f"No confident edge (AI={ai_prob:.0%}, yes_edge={edge_yes:+.1%}, no_edge={edge_no:+.1%})",
                'score': 0, 'sources_with_signal': sources_with_signal
            }

    except Exception as e:
        # Catch-all: pastikan tidak pernah crash ke caller
        print(f"      ❌ analyze_smart fatal error: {e}")
        return {
            'rec': 'SKIP', 'conf': 0,
            'reason': f'analyze_smart error: {e}',
            'score': 0, 'sources_with_signal': 0
        }


if __name__ == "__main__":
    tests = [
        ('US forces enter Iran by April 30?', 0.56, 0.44, 0.02, 0.05),
        ('US x Iran ceasefire by April 15?', 0.18, 0.82, -0.03, -0.08),
        ('Will the San Antonio Spurs win the 2026 NBA Finals?', 0.17, 0.83, 0.01, -0.02),
    ]
    for q, yp, np_, d1, d7 in tests:
        print(f"\n{'='*62}")
        print(f"Q: {q}")
        d1_str = f'{d1:+.3f}' if d1 is not None else 'N/A'
        d7_str = f'{d7:+.3f}' if d7 is not None else 'N/A'
        print(f"Market: YES={yp:.2f} NO={np_:.2f} | 1d={d1_str} 1w={d7_str}")
        r = analyze_smart(q, yp, np_, one_day_change=d1, one_week_change=d7)
        print(f"\nRESULT: {r['rec']} ({r['conf']}%) | Score={r.get('score',0)} | Sources={r.get('sources_with_signal',0)}/3 | Kelly=${r.get('kelly_size',5):.2f}")
        print(f"Reason: {r['reason'][:140]}")
