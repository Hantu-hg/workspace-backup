"""
Global Event Calendar — deteksi event besar dalam 48-72 jam ke depan
yang bisa mempengaruhi market geopolitik/politik
"""
import subprocess, json
from datetime import datetime, timedelta

GEOPOLITIK_KEYWORDS = [
    'UN security council', 'ceasefire deadline', 'nuclear talks',
    'peace negotiation', 'military ultimatum', 'sanctions deadline',
    'diplomatic summit', 'G7 meeting', 'NATO summit', 'IAEA inspection',
    'US Iran talks', 'ukraine peace', 'middle east summit'
]

POLITIK_KEYWORDS = [
    'election day', 'primary election', 'debate scheduled',
    'congress vote', 'senate vote', 'supreme court ruling',
    'polling day', 'electoral college', 'inauguration'
]

EKONOMI_KEYWORDS = [
    'fed rate decision', 'FOMC meeting', 'CPI release',
    'jobs report', 'GDP release', 'central bank meeting',
    'interest rate announcement', 'inflation data'
]

def get_upcoming_events(question, category='GEOPOLITICS'):
    """
    Cari event penting dalam 48-72 jam yang relevan dengan question.
    Return: {'has_event': bool, 'event_desc': str, 'urgency': 'HIGH'|'MEDIUM'|'LOW', 'boost': float}
    """
    try:
        keywords = {
            'GEOPOLITICS': GEOPOLITIK_KEYWORDS,
            'POLITICS': POLITIK_KEYWORDS,
            'ECONOMICS': EKONOMI_KEYWORDS
        }.get(category, GEOPOLITIK_KEYWORDS)

        # Search for upcoming events
        query = f"{question} upcoming event deadline scheduled next 48 hours 72 hours 2026"
        r = subprocess.run(['gsk', 'search', query], capture_output=True, text=True, timeout=20)
        data = json.loads(r.stdout)
        results = data.get('data', {}).get('organic_results', [])

        snippets = ' '.join(r.get('snippet', '') + ' ' + r.get('title', '') for r in results[:5]).lower()

        # Hitung urgency
        urgent_words = ['today', 'tomorrow', 'tonight', 'hours', '24h', '48h', 'imminent', 'deadline', 'scheduled']
        medium_words = ['this week', 'next week', 'upcoming', 'planned', 'expected']

        urgent_count = sum(1 for w in urgent_words if w in snippets)
        medium_count = sum(1 for w in medium_words if w in snippets)

        keyword_hit = any(kw.lower() in snippets for kw in keywords)

        if urgent_count >= 2 and keyword_hit:
            return {'has_event': True, 'event_desc': snippets[:200], 'urgency': 'HIGH', 'boost': 0.15}
        elif (urgent_count >= 1 or medium_count >= 2) and keyword_hit:
            return {'has_event': True, 'event_desc': snippets[:200], 'urgency': 'MEDIUM', 'boost': 0.08}
        elif keyword_hit:
            return {'has_event': True, 'event_desc': snippets[:200], 'urgency': 'LOW', 'boost': 0.03}
        else:
            return {'has_event': False, 'event_desc': '', 'urgency': 'NONE', 'boost': 0.0}
    except Exception as e:
        return {'has_event': False, 'event_desc': '', 'urgency': 'NONE', 'boost': 0.0}
