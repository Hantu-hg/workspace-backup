"""
GEOPOLITIK BRAIN - Deep Geopolitical Analysis Engine
=====================================================
Khusus untuk analisis event geopolitik yang lebih dalam dari smart_analyzer.py biasa.

Event Types:
- WAR_ESCALATION   : troop deployment, invasion, offensive
- CEASEFIRE        : peace talks, negotiations, deal close
- REGIME_CHANGE    : protests, military defection, leadership crisis
- SANCTIONS        : economic pressure, trade restrictions
- DIPLOMACY        : negotiations, summit, agreement

Author: Upgraded from smart_analyzer.py
"""
import subprocess, json, re, os

# ── Indikator per Event Type ─────────────────────────────────

INDICATORS = {
    'WAR_ESCALATION': {
        'bullish': [
            'troop deployment', 'ground troops', 'invasion', 'offensive',
            'ultimatum expired', 'forces enter', 'entered', 'boots on ground',
            'ground invasion', 'land forces', 'incursion', 'military operation',
            'attack launched', 'strike', 'bombing campaign', 'air strikes',
            'marines deployed', 'amphibious', 'border crossing', 'troops advance',
            'war declared', 'mobilization', 'full scale', 'escalation', 'siege',
            'gunfire', 'combat', 'engagements', 'casualt', 'airstrike',
        ],
        'bearish': [
            'negotiations', 'ceasefire talks', 'diplomatic progress', 'de-escalation',
            'pulled back', 'withdrawn', 'retreat', 'peace talks', 'mediation',
            'diplomatic', 'no ground forces', 'only air', 'air campaign only',
            'limited to air', 'no invasion', 'stands down', 'delayed', 'paused',
            'halt', 'suspended', 'off the table', 'cooling off', 'restraint',
            'no ground troops', 'demilitarized', 'disengagement',
        ],
        'wiki_queries': [
            "Has the military operation entered or deployed ground forces?",
            "What is the current status of military operations? Active ground combat or air strikes only?",
            "Has there been ground troop deployment or invasion? Latest military developments?",
        ],
        'gsk_queries': [
            "US military forces ground troops deployment 2026",
            "Iran war ground invasion military operation latest news",
            "troop deployment offensive operations news 2026",
        ],
    },

    'CEASEFIRE': {
        'bullish': [
            'talks ongoing', 'mediator involved', 'both sides at table', 'deal close',
            'agreement imminent', 'signed', 'agreed', 'framework', 'progress',
            'breakthrough', 'ceasefire agreed', 'truce declared', 'peace deal',
            'hostilities ceased', 'halt in fighting', 'negotiations advancing',
            'parties agree', 'draft agreement', 'final stages', 'near deal',
            'mediation successful', 'both sides willing', 'positive signals',
        ],
        'bearish': [
            'rejected', 'walked out', 'escalation', 'new attacks', 'preconditions',
            'demands unmet', 'breakdown', 'talks collapsed', 'no deal', 'failed',
            'offensive resumed', 'violations', 'stalled', 'deadlocked', 'impasse',
            'refuses to negotiate', 'preconditions unrealistic', 'broke down',
            'parties not talking', 'back to fighting', 'truce broken', 'violated',
        ],
        'wiki_queries': [
            "Are there active ceasefire negotiations? How close is a deal?",
            "What is the status of peace talks? What obstacles remain?",
            "Has a ceasefire or truce been agreed upon? Latest diplomatic status?",
        ],
        'gsk_queries': [
            "ceasefire negotiations peace deal talks 2026",
            "Iran US ceasefire truce agreement status latest",
            "peace talks mediator diplomatic progress 2026",
        ],
    },

    'REGIME_CHANGE': {
        'bullish': [
            'protests', 'military defection', 'leadership crisis', 'economic collapse',
            'coup', 'overthrow', 'resignation', 'fled', 'arrested', 'removed',
            'massive protests', 'revolution', 'uprising', 'defections', 'generals defect',
            'losing control', 'unable to govern', 'power vacuum', 'unstable',
            'international pressure', 'sanctions crippling', 'regime weakening',
            'opposition gains', 'mass arrests', 'crackdown backfire', 'fuel shortage',
        ],
        'bearish': [
            'regime stable', 'crackdown successful', 'international support',
            'protests suppressed', 'military loyal', 'security forces intact',
            'economy recovering', 'opposition weak', 'no significant unrest',
            'government controls', 'dissent crushed', 'arrests of leaders',
            'foreign support', 'allies backing', 'consolidating power', 'firm grip',
        ],
        'wiki_queries': [
            "Is the current regime facing serious instability? Any defections or coups?",
            "What is the political stability of the government? Any leadership crisis?",
            "Are there significant protests or military defections threatening the regime?",
        ],
        'gsk_queries': [
            "regime change coup protest instability 2026",
            "Iran regime fall collapse opposition 2026",
            "government instability leadership crisis defection 2026",
        ],
    },

    'SANCTIONS': {
        'bullish': [
            'sanctions imposed', 'new sanctions', 'sanctions expanded', 'embargo',
            'oil embargo', 'banking restrictions', 'swift blocked', 'asset freeze',
            'trade ban', 'economic pressure', 'sanctions tightened', 'financial cutoff',
            'export controls', 'technology ban', 'sanctions bite', 'economy crippled',
            'currency collapse', 'inflation sanctions', 'isolated',
        ],
        'bearish': [
            'sanctions lifted', 'sanctions eased', 'sanctions waived', 'deal reached',
            'exemptions granted', 'sanctions relief', 'waivers issued', 'thaw',
            'sanctions removed', 'nuclear deal', 'compliance verified', 'unfreezing',
            'economic normalization', 'sanctions suspended', 'partial relief',
        ],
        'wiki_queries': [
            "What is the current status of sanctions? Are they being expanded or lifted?",
            "Have new sanctions been imposed or existing ones expanded?",
            "What economic sanctions are in place and what is their current status?",
        ],
        'gsk_queries': [
            "sanctions imposed expanded economic pressure 2026",
            "Iran US sanctions oil embargo banking 2026",
            "trade ban economic restrictions financial sanctions news 2026",
        ],
    },

    'DIPLOMACY': {
        'bullish': [
            'agreement signed', 'deal reached', 'summit successful', 'normalized',
            'diplomatic relations', 'ambassador appointed', 'talks productive',
            'joint statement', 'framework agreed', 'progress made', 'breakthrough',
            'cooperation agreement', 'memorandum signed', 'peace achieved',
            'summit held', 'negotiations concluded', 'diplomatic victory',
        ],
        'bearish': [
            'talks failed', 'negotiations collapsed', 'no agreement', 'breakdown',
            'diplomatic crisis', 'expelled ambassador', 'severed ties', 'sanctions',
            'deteriorating relations', 'hostile rhetoric', 'no progress',
            'walkout', 'preconditions rejected', 'deadlock', 'impasse',
            'recall ambassador', 'downgraded relations', 'warning issued',
        ],
        'wiki_queries': [
            "What is the current diplomatic status? Any agreements or breakdowns?",
            "Are diplomatic negotiations progressing? Any recent agreements or failures?",
            "What are the latest diplomatic developments? Agreement signed or talks failed?",
        ],
        'gsk_queries': [
            "diplomatic negotiations agreement summit 2026",
            "Iran US diplomacy talks agreement latest news 2026",
            "diplomatic progress deal framework negotiations 2026",
        ],
    },
}

# ── Event Type Detection ─────────────────────────────────────

def detect_event_type(question):
    """
    Deteksi jenis event geopolitik dari pertanyaan market.
    Returns: str event type
    """
    q = question.lower()

    # WAR_ESCALATION patterns
    if any(w in q for w in [
        'forces enter', 'invade', 'invasion', 'ground troops', 'deploy troops',
        'military enter', 'boots on ground', 'attack', 'strike', 'offensive',
        'war start', 'conflict escalate', 'troops cross',
    ]):
        return 'WAR_ESCALATION'

    # CEASEFIRE patterns
    if any(w in q for w in [
        'ceasefire', 'cease fire', 'truce', 'peace deal', 'peace agreement',
        'end fighting', 'stop fighting', 'hostilities end', 'armistice',
    ]):
        return 'CEASEFIRE'

    # REGIME_CHANGE patterns
    if any(w in q for w in [
        'regime fall', 'fall of', 'overthrow', 'coup', 'resign', 'removed from power',
        'collapse', 'regime change', 'government fall', 'leader ousted',
        'revolution', 'uprising succeed',
    ]):
        return 'REGIME_CHANGE'

    # SANCTIONS patterns
    if any(w in q for w in [
        'sanction', 'embargo', 'ban', 'restriction', 'swift', 'asset freeze',
        'trade war', 'tariff', 'export control',
    ]):
        return 'SANCTIONS'

    # DIPLOMACY patterns
    if any(w in q for w in [
        'diplomacy', 'diplomatic', 'agreement', 'deal', 'summit', 'negotiate',
        'talks', 'accord', 'normalization', 'treaty',
    ]):
        return 'DIPLOMACY'

    # Default: fallback ke WAR_ESCALATION untuk geopolitik umum
    return 'WAR_ESCALATION'


# ── Data Fetchers ────────────────────────────────────────────

def gsk_summarize_geo(url, question, timeout=45):
    """Fetch Wikipedia summary dengan pertanyaan spesifik."""
    try:
        r = subprocess.run(
            ['gsk', 'summarize', url, '--question', question],
            capture_output=True, text=True, timeout=timeout
        )
        try:
            data = json.loads(r.stdout)
            answer = data.get('data', {}).get('result', '')
            if 'answer:' in answer.lower():
                idx = answer.lower().index('answer:')
                return answer[idx+7:].strip()[:800]
            return answer[:800]
        except:
            return r.stdout[:800]
    except Exception as e:
        return ""


def gsk_search_geo(query, timeout=30):
    """Fetch news snippets via gsk search."""
    try:
        r = subprocess.run(
            ['gsk', 'search', query],
            capture_output=True, text=True, timeout=timeout
        )
        try:
            data = json.loads(r.stdout)
            results = data.get('data', {}).get('organic_results', [])
            snippets = []
            for x in results[:6]:
                title = x.get('title', '')
                snippet = x.get('snippet', '')[:150]
                snippets.append(f"{title} — {snippet}")
            return '\n'.join(snippets)
        except:
            return r.stdout[:1000]
    except:
        return ""


def get_polymarket_context_geo(question, timeout=15):
    """Ambil context description dari Polymarket gamma-api."""
    try:
        r = subprocess.run([
            'curl', '-s', '--max-time', '10',
            'https://gamma-api.polymarket.com/markets?active=true&closed=false&limit=50&order=volume24hr&ascending=false'
        ], capture_output=True, text=True, timeout=timeout)
        markets = json.loads(r.stdout)
        q_lower = question.lower()

        # Coba match lebih fleksibel
        for m in markets:
            mq = m.get('question', '').lower()
            # Cek apakah ada overlap kata kunci signifikan
            q_words = set(q_lower.split())
            mq_words = set(mq.split())
            # Minimal 3 kata yang sama (exclude stop words)
            stop = {'the', 'a', 'an', 'by', 'in', 'of', 'to', 'will', 'is', 'are', 'or', '?'}
            overlap = (q_words - stop) & (mq_words - stop)
            if len(overlap) >= 3:
                events = m.get('events', [])
                if events:
                    ctx = events[0].get('eventMetadata', {}).get('context_description', '')
                    if ctx and len(ctx) > 50:
                        return ctx[:1000]
        return ""
    except:
        return ""


def get_wikipedia_url_for_event(question):
    """Pilih Wikipedia URL yang tepat berdasarkan konten pertanyaan."""
    q = question.lower()

    if any(w in q for w in ['iran', 'tehran', 'hormuz', 'irgc', 'khamenei']):
        return 'https://en.wikipedia.org/wiki/2026_Iran_war'

    if any(w in q for w in ['ukraine', 'russia', 'zelensky', 'putin', 'kyiv', 'moscow']):
        return 'https://en.wikipedia.org/wiki/Russian_invasion_of_Ukraine'

    if any(w in q for w in ['china', 'taiwan', 'beijing', 'pla', 'straits']):
        return 'https://en.wikipedia.org/wiki/Taiwan_Strait'

    if any(w in q for w in ['israel', 'gaza', 'hamas', 'west bank', 'netanyahu']):
        return 'https://en.wikipedia.org/wiki/2023_Israel%E2%80%93Hamas_war'

    if any(w in q for w in ['north korea', 'kim jong', 'pyongyang', 'dprk']):
        return 'https://en.wikipedia.org/wiki/North_Korea'

    # Fallback: coba cari wiki yang relevan berdasarkan event type
    return None


# ── Probability & Sentiment Parsers ─────────────────────────

def parse_probability_geo(text):
    """
    Parse probabilitas dari teks.
    Lebih hati-hati untuk geopolitik (hindari false confidence).
    """
    text_lower = text.lower()

    # Cari persentase eksplisit (range 10-90%)
    for match in re.findall(r'(\d+)\s*%', text):
        v = int(match)
        if 10 <= v <= 90:
            return v / 100

    # Phrase mapping
    if any(w in text_lower for w in ['near certain', 'almost certain', 'extremely likely', 'highly likely']):
        return 0.82
    if any(w in text_lower for w in ['very likely', 'strongly likely', 'high probability']):
        return 0.72
    if any(w in text_lower for w in ['likely', 'probable', 'expected', 'anticipated']):
        return 0.62
    if any(w in text_lower for w in ['uncertain', 'unclear', 'possible', 'could go either way']):
        return 0.50
    if any(w in text_lower for w in ['unlikely', 'improbable', 'doubtful', 'low probability']):
        return 0.28
    if any(w in text_lower for w in ['very unlikely', 'highly unlikely', 'minimal chance', 'very low']):
        return 0.12
    if any(w in text_lower for w in ['near impossible', 'almost no chance', 'extremely unlikely']):
        return 0.05

    return None


def sentiment_score_geo(text, event_type):
    """
    Hitung bull/bear berdasarkan indikator SPESIFIK untuk event type.
    """
    t = text.lower()
    indicators = INDICATORS.get(event_type, INDICATORS['WAR_ESCALATION'])

    bull_kw = indicators['bullish']
    bear_kw = indicators['bearish']

    bull = sum(1 for w in bull_kw if w in t)
    bear = sum(1 for w in bear_kw if w in t)
    return bull, bear


# ── Scoring Logic ────────────────────────────────────────────

def compute_geo_score(sources_with_signal, edge, liq=0, days_left=30):
    """Scoring 0-100 untuk peluang geopolitik."""
    # Evidence
    evidence_pts = {0: 0, 1: 10, 2: 22, 3: 30, 4: 35}.get(min(sources_with_signal, 4), 35)

    # Edge size
    edge_pts = min(int(abs(edge) * 100), 30)

    # Liquidity
    if liq >= 500_000:
        liq_pts = 20
    elif liq >= 200_000:
        liq_pts = 15
    elif liq >= 50_000:
        liq_pts = 5
    else:
        liq_pts = 0

    # Time horizon
    if 7 <= days_left <= 30:
        time_pts = 20
    elif 30 < days_left <= 90:
        time_pts = 15
    elif days_left > 90:
        time_pts = 10
    else:
        time_pts = 0

    return min(evidence_pts + edge_pts + liq_pts + time_pts, 100)


# ── Main Analysis Function ───────────────────────────────────

def analyze_geopolitik(question, yes_price, no_price,
                       one_day_change=None, one_week_change=None,
                       liquidity_num=0, days_left=30):
    """
    Analisis geopolitik mendalam.

    Args:
        question    : Market question string
        yes_price   : Current YES price (0-1)
        no_price    : Current NO price (0-1)
        one_day_change  : 1-day price change (optional)
        one_week_change : 7-day price change (optional)
        liquidity_num   : Market liquidity in USD
        days_left   : Days until market resolution

    Returns:
        dict: {
            'rec'         : 'YES' | 'NO' | 'SKIP',
            'conf'        : int (0-100),
            'ai_prob'     : float (0-1),
            'edge'        : float,
            'event_type'  : str,
            'key_signals' : list[str],
            'reason'      : str,
            'score'       : int (0-100),
        }
    """
    MIN_EDGE = 0.10
    event_type = detect_event_type(question)
    market_implied_prob = yes_price

    print(f"      🌍 [GEO] Event type: {event_type} | market={market_implied_prob:.0%}")

    prob_estimates = []
    reasoning_parts = []
    key_signals = []
    sources_with_signal = 0

    indicators = INDICATORS[event_type]

    # ── Layer 1: Wikipedia (event-spesifik) ──────────────────
    wiki_url = get_wikipedia_url_for_event(question)
    if wiki_url:
        # Pilih query Wikipedia yang paling relevan untuk event type
        wiki_q = indicators['wiki_queries'][0]
        wiki_q_full = f"{wiki_q} Original question: {question}"
        answer = gsk_summarize_geo(wiki_url, wiki_q_full)
        if answer and len(answer) > 50:
            p = parse_probability_geo(answer)
            if p:
                # Kalibrasi: kalau market >55%, wiki harus lebih skeptis
                if market_implied_prob > 0.55 and p > market_implied_prob:
                    p_adj = p * 0.65 + market_implied_prob * 0.35
                    print(f"      📚 [GEO] Wiki → {p:.0%} → calibrated {p_adj:.0%} (skeptic vs market {market_implied_prob:.0%})")
                    p = p_adj
                else:
                    print(f"      📚 [GEO] Wiki → {p:.0%}")
                prob_estimates.append(('wiki', p))
                reasoning_parts.append(f"Wiki:{p:.0%}")
                key_signals.append(f"Wikipedia: {p:.0%} probability")
                sources_with_signal += 1
            else:
                bull, bear = sentiment_score_geo(answer, event_type)
                if bull + bear > 0:
                    p_sent = bull / (bull + bear)
                    if market_implied_prob > 0.55 and p_sent > market_implied_prob:
                        p_sent = p_sent * 0.65 + market_implied_prob * 0.35
                    prob_estimates.append(('wiki_sent', p_sent))
                    reasoning_parts.append(f"WikiSent:{p_sent:.0%}(b{bull}v{bear})")
                    key_signals.append(f"Wikipedia sentiment: {bull} bullish, {bear} bearish")
                    print(f"      📚 [GEO] Wiki sentiment → bull={bull} bear={bear} → {p_sent:.0%}")
                    sources_with_signal += 1

    # ── Layer 2: Polymarket Context ───────────────────────────
    ctx = get_polymarket_context_geo(question)
    if ctx:
        p_ctx = parse_probability_geo(ctx)
        bull, bear = sentiment_score_geo(ctx, event_type)
        if p_ctx:
            prob_estimates.append(('poly_ctx', p_ctx))
            reasoning_parts.append(f"PolyCtx:{p_ctx:.0%}")
            key_signals.append(f"Polymarket context: {p_ctx:.0%}")
            print(f"      📋 [GEO] PolyCtx → {p_ctx:.0%}")
            sources_with_signal += 1
        elif bull + bear > 0:
            p_ctx_sent = 0.2 + (bull / (bull + bear)) * 0.6
            prob_estimates.append(('poly_ctx', p_ctx_sent))
            reasoning_parts.append(f"PolyCtxSent:{p_ctx_sent:.0%}(b{bull}v{bear})")
            key_signals.append(f"Polymarket sentiment: {bull} bullish, {bear} bearish")
            print(f"      📋 [GEO] PolyCtx sentiment → bull={bull} bear={bear} → {p_ctx_sent:.0%}")
            sources_with_signal += 1

    # ── Layer 3: GSK Search (query spesifik event type) ───────
    for gsk_query in indicators['gsk_queries'][:2]:  # max 2 queries
        snippets = gsk_search_geo(gsk_query)
        if snippets and len(snippets) > 30:
            bull, bear = sentiment_score_geo(snippets, event_type)
            if bull + bear > 0:
                p_news = 0.2 + (bull / (bull + bear)) * 0.6
                prob_estimates.append(('news', p_news))
                reasoning_parts.append(f"News({gsk_query[:20]}..): {p_news:.0%}(b{bull}v{bear})")
                key_signals.append(f"News search '{gsk_query[:30]}': {bull} bullish, {bear} bearish")
                print(f"      📰 [GEO] News → bull={bull} bear={bear} → {p_news:.0%}")
                sources_with_signal += 1
                break  # Cukup satu news layer

    # ── Fallback jika tidak ada data ─────────────────────────
    if not prob_estimates:
        # Coba query yang lebih umum
        generic_query = f"{question} latest news 2026"
        snippets = gsk_search_geo(generic_query)
        if snippets and len(snippets) > 30:
            bull, bear = sentiment_score_geo(snippets, event_type)
            if bull + bear > 0:
                p_news = 0.2 + (bull / (bull + bear)) * 0.6
                prob_estimates.append(('news_generic', p_news))
                reasoning_parts.append(f"GenericNews:{p_news:.0%}(b{bull}v{bear})")
                key_signals.append(f"Generic news: {bull} bullish, {bear} bearish")
                sources_with_signal += 1

    if not prob_estimates:
        return {
            'rec': 'SKIP', 'conf': 0,
            'ai_prob': market_implied_prob,
            'edge': 0,
            'event_type': event_type,
            'key_signals': [],
            'score': 0,
            'reason': 'No data sources available for geopolitical analysis',
            'sources_with_signal': 0,
        }

    # ── Cek evidence threshold ────────────────────────────────
    has_poly_ctx = any(src == 'poly_ctx' for src, _ in prob_estimates)
    if sources_with_signal < 1 or (sources_with_signal < 2 and not has_poly_ctx):
        ai_prob_raw = sum(p for _, p in prob_estimates) / len(prob_estimates)
        return {
            'rec': 'SKIP', 'conf': 0,
            'ai_prob': ai_prob_raw,
            'edge': 0,
            'event_type': event_type,
            'key_signals': key_signals,
            'score': 0,
            'reason': f"Insufficient evidence: {sources_with_signal}/3 sources, no PolyCtx",
            'sources_with_signal': sources_with_signal,
        }

    # ── Weighted Average ──────────────────────────────────────
    weights = {
        'wiki': 0.45,
        'wiki_sent': 0.35,
        'poly_ctx': 0.35,
        'news': 0.22,
        'news_generic': 0.15,
    }
    total_w = sum(weights.get(src, 0.2) for src, _ in prob_estimates)
    ai_prob = sum(p * weights.get(src, 0.2) for src, p in prob_estimates) / total_w

    print(f"      🧮 [GEO] ai_prob={ai_prob:.2f} market={market_implied_prob:.2f} "
          f"sources={sources_with_signal} event={event_type}")

    # ── Skip kalau AI dan market sudah setuju ─────────────────
    diff = abs(ai_prob - market_implied_prob)
    if diff < 0.10:
        return {
            'rec': 'SKIP', 'conf': 0,
            'ai_prob': ai_prob,
            'edge': 0,
            'event_type': event_type,
            'key_signals': key_signals,
            'score': 0,
            'reason': f"[GEO] AI & market agree (diff={diff:.0%} < 10%), no edge",
            'sources_with_signal': sources_with_signal,
        }

    # ── Edge & Scoring ────────────────────────────────────────
    edge_yes = ai_prob - yes_price
    edge_no  = (1 - ai_prob) - no_price

    print(f"      📊 [GEO] edge_YES={edge_yes:+.2f} edge_NO={edge_no:+.2f}")

    base_reason = (
        f"[GEO:{event_type}] AI={ai_prob:.0%} mkt={market_implied_prob:.0%} | "
        + " | ".join(reasoning_parts)
    )

    # ── YES signal ────────────────────────────────────────────
    if ai_prob >= 0.55 and edge_yes >= MIN_EDGE:
        conf = min(int(edge_yes * 180 + 45), 92)
        score = compute_geo_score(sources_with_signal, edge_yes, liquidity_num, days_left)
        print(f"      🏆 [GEO] Score: {score}/100 (need >=60)")

        if score < 60:
            return {
                'rec': 'SKIP', 'conf': conf,
                'ai_prob': ai_prob, 'edge': edge_yes,
                'event_type': event_type,
                'key_signals': key_signals,
                'score': score,
                'reason': f"Score too low ({score} < 60) | {base_reason}",
                'sources_with_signal': sources_with_signal,
            }

        # Momentum adjustment
        adj_conf, adj_edge = _apply_geo_momentum(
            'YES', conf, edge_yes, one_day_change, one_week_change)

        return {
            'rec': 'YES', 'conf': adj_conf, 'edge': adj_edge,
            'ai_prob': ai_prob, 'kelly_size': _kelly(adj_edge),
            'event_type': event_type,
            'key_signals': key_signals,
            'score': score,
            'reason': f"BUY YES score={score} | {base_reason}",
            'sources_with_signal': sources_with_signal,
        }

    # ── NO signal ─────────────────────────────────────────────
    elif ai_prob <= 0.45 and edge_no >= MIN_EDGE:
        conf = min(int(edge_no * 180 + 45), 92)
        score = compute_geo_score(sources_with_signal, edge_no, liquidity_num, days_left)
        print(f"      🏆 [GEO] Score: {score}/100 (need >=60)")

        if score < 60:
            return {
                'rec': 'SKIP', 'conf': conf,
                'ai_prob': ai_prob, 'edge': edge_no,
                'event_type': event_type,
                'key_signals': key_signals,
                'score': score,
                'reason': f"Score too low ({score} < 60) | {base_reason}",
                'sources_with_signal': sources_with_signal,
            }

        adj_conf, adj_edge = _apply_geo_momentum(
            'NO', conf, edge_no, one_day_change, one_week_change)

        return {
            'rec': 'NO', 'conf': adj_conf, 'edge': adj_edge,
            'ai_prob': ai_prob, 'kelly_size': _kelly(adj_edge),
            'event_type': event_type,
            'key_signals': key_signals,
            'score': score,
            'reason': f"BUY NO score={score} | {base_reason}",
            'sources_with_signal': sources_with_signal,
        }

    # ── No confident edge ─────────────────────────────────────
    else:
        return {
            'rec': 'SKIP', 'conf': 0,
            'ai_prob': ai_prob,
            'edge': max(edge_yes, edge_no),
            'event_type': event_type,
            'key_signals': key_signals,
            'score': 0,
            'reason': (
                f"[GEO:{event_type}] No confident edge "
                f"(AI={ai_prob:.0%}, yes_edge={edge_yes:+.1%}, no_edge={edge_no:+.1%})"
            ),
            'sources_with_signal': sources_with_signal,
        }


# ── Helpers ──────────────────────────────────────────────────

def _apply_geo_momentum(rec, conf, edge, d1, d7):
    """Sesuaikan conf & edge berdasarkan price momentum."""
    if d1 is None and d7 is None:
        return conf, edge

    yes_rising  = (d1 is not None and d1 > 0.01) or (d7 is not None and d7 > 0.02)
    yes_falling = (d1 is not None and d1 < -0.01) or (d7 is not None and d7 < -0.02)

    if rec == 'YES':
        if yes_rising:
            return min(conf + 8, 92), round(edge + 0.025, 4)
        elif yes_falling:
            return max(conf - 15, 0), round(edge - 0.04, 4)
    elif rec == 'NO':
        if yes_falling:
            return min(conf + 8, 92), round(edge + 0.025, 4)
        elif yes_rising:
            return max(conf - 15, 0), round(edge - 0.04, 4)

    return conf, edge


def _kelly(edge, bankroll=10.0, max_size=5.0, fraction=0.25):
    """Kelly Criterion sizing."""
    if edge <= 0:
        return 5.0
    kelly_f = (edge / (1 - edge + 0.001)) * fraction
    size = min(bankroll * kelly_f, max_size)
    return round(max(size, 5.0), 2)


def get_geopolitik_context(question):
    """
    Wrapper untuk mendapatkan semua konteks geopolitik yang tersedia.
    Fetch dari: Polymarket event metadata, gsk search, Wikipedia.

    Returns:
        dict: {
            'event_type'     : str,
            'wiki_url'       : str or None,
            'poly_context'   : str,
            'news_snippets'  : str,
            'wiki_summary'   : str,
        }
    """
    event_type = detect_event_type(question)
    indicators = INDICATORS[event_type]

    wiki_url = get_wikipedia_url_for_event(question)
    wiki_summary = ""
    if wiki_url:
        wiki_q = indicators['wiki_queries'][0] + f" Original: {question}"
        wiki_summary = gsk_summarize_geo(wiki_url, wiki_q)

    poly_context = get_polymarket_context_geo(question)

    # News dengan query paling relevan
    news_snippets = gsk_search_geo(indicators['gsk_queries'][0])

    return {
        'event_type':   event_type,
        'wiki_url':     wiki_url,
        'poly_context': poly_context,
        'news_snippets': news_snippets,
        'wiki_summary': wiki_summary,
    }


# ── Quick Test ───────────────────────────────────────────────

if __name__ == "__main__":
    tests = [
        ("US forces enter Iran by April 30?", 0.56, 0.44),
        ("US x Iran ceasefire by April 30?", 0.35, 0.65),
        ("Will the Iranian regime fall by April 30?", 0.03, 0.97),
    ]
    for q, yp, np_ in tests:
        print(f"\n{'='*65}")
        print(f"Q: {q}")
        et = detect_event_type(q)
        print(f"Event Type: {et}")
        ctx = get_geopolitik_context(q)
        print(f"Wiki URL: {ctx['wiki_url']}")
        print(f"Poly Context (first 100): {ctx['poly_context'][:100] if ctx['poly_context'] else 'N/A'}")
        r = analyze_geopolitik(q, yp, np_, days_left=27)
        print(f"\nRESULT: {r['rec']} ({r.get('conf',0)}%) | AI={r.get('ai_prob',0):.0%} | "
              f"Score={r.get('score',0)} | Event={r.get('event_type','?')}")
        print(f"Reason: {r['reason'][:160]}")
        print(f"Key Signals: {r.get('key_signals', [])}")
