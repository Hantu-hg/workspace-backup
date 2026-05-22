"""
BRAIN.py - AI-powered intelligence engine untuk Polymarket bot
Menggunakan gsk AI untuk analisis berita dan prediksi market
"""
import subprocess, json, time, os, re
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()

def gsk_analyze(prompt, image_url=None):
    """Gunakan gsk AI untuk analisis"""
    try:
        cmd = ['gsk', 'search', prompt]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return r.stdout
    except Exception as e:
        return f"Error: {e}"

def gsk_deep_search(query):
    """Deep search dengan multiple queries"""
    try:
        r = subprocess.run(['gsk', 'search', query],
            capture_output=True, text=True, timeout=30)
        return r.stdout
    except:
        return ""

def ai_analyze_market(question, yes_price, no_price):
    """
    Gunakan AI untuk analisis market Polymarket
    Return: {'recommendation': 'YES/NO/SKIP', 'confidence': 0-100, 'reasoning': str}
    """
    # Search berita terkini tentang topik ini
    search_query = f"{question} latest news 2026"
    news = gsk_deep_search(search_query)
    
    if not news or len(news) < 100:
        return {'recommendation': 'SKIP', 'confidence': 0, 'reasoning': 'No relevant news found'}
    
    # Analisis sederhana berbasis keywords
    news_lower = news.lower()
    question_lower = question.lower()
    
    # Extract key terms dari question
    key_terms = re.findall(r'\b[a-z]{4,}\b', question_lower)
    relevant_terms = [t for t in key_terms if t in news_lower]
    relevance = len(relevant_terms) / max(len(key_terms), 1)
    
    # Hitung sentiment
    bullish_words = ['confirmed', 'likely', 'probable', 'expected', 'imminent', 
                     'soon', 'will', 'positive', 'increase', 'rise', 'win']
    bearish_words = ['unlikely', 'impossible', 'denied', 'cancelled', 'failed',
                     'no chance', 'not', 'never', 'decrease', 'lose', 'delayed']
    
    bull_score = sum(1 for w in bullish_words if w in news_lower)
    bear_score = sum(1 for w in bearish_words if w in news_lower)
    
    # Nilai edge
    total = bull_score + bear_score
    if total == 0:
        bull_prob = 0.5
    else:
        bull_prob = bull_score / total
    
    # Bandingkan dengan harga market
    market_yes_prob = yes_price
    
    edge_yes = bull_prob - market_yes_prob
    edge_no  = (1 - bull_prob) - no_price
    
    confidence = int(min(abs(max(edge_yes, edge_no)) * 200, 90))
    
    if relevance < 0.2:
        return {'recommendation': 'SKIP', 'confidence': 0, 'reasoning': f'Low relevance ({relevance:.0%})'}
    
    if edge_yes > 0.05 and edge_yes > edge_no:
        return {
            'recommendation': 'YES',
            'confidence': confidence,
            'reasoning': f'News suggests YES more likely. Edge: {edge_yes:.1%}. Bullish signals: {bull_score}',
            'edge': edge_yes
        }
    elif edge_no > 0.05:
        return {
            'recommendation': 'NO',
            'confidence': confidence,
            'reasoning': f'News suggests NO more likely. Edge: {edge_no:.1%}. Bearish signals: {bear_score}',
            'edge': edge_no
        }
    else:
        return {
            'recommendation': 'SKIP',
            'confidence': confidence,
            'reasoning': f'No clear edge. Bull/Bear: {bull_score}/{bear_score}',
            'edge': 0
        }

def kelly_size(edge, odds, bankroll, max_size=10.0, kelly_fraction=0.25):
    """
    Kelly Criterion untuk optimal bet sizing
    edge: keunggulan kita (0-1)
    odds: berapa kali lipat profit jika menang
    bankroll: total modal
    """
    if edge <= 0:
        return 0
    
    # Kelly formula: f = (bp - q) / b
    p = min(0.5 + edge, 0.95)  # win probability
    q = 1 - p
    b = (1 / odds) - 1  # net profit ratio
    
    if b <= 0:
        return 0
    
    kelly = (b * p - q) / b
    kelly = max(0, min(kelly, 0.25))  # cap Kelly at 25%
    
    size = bankroll * kelly * kelly_fraction
    return min(round(size, 2), max_size)

class PerformanceTracker:
    """Track win/loss dan adjust strategy"""
    
    def __init__(self, log_file='performance.json'):
        self.log_file = log_file
        self.data = self._load()
    
    def _load(self):
        try:
            with open(self.log_file) as f:
                return json.load(f)
        except:
            return {'orders': [], 'stats': {'wins': 0, 'losses': 0, 'profit': 0.0}}
    
    def _save(self):
        with open(self.log_file, 'w') as f:
            json.dump(self.data, f, indent=2)
    
    def record_order(self, order_id, market, side, price, size, reason):
        self.data['orders'].append({
            'id': order_id,
            'market': market[:50],
            'side': side,
            'price': price,
            'size': size,
            'reason': reason,
            'timestamp': datetime.now().isoformat(),
            'status': 'open'
        })
        self._save()
    
    def record_result(self, order_id, outcome, pnl):
        for order in self.data['orders']:
            if order['id'] == order_id:
                order['status'] = 'closed'
                order['outcome'] = outcome
                order['pnl'] = pnl
        
        if pnl > 0:
            self.data['stats']['wins'] += 1
        else:
            self.data['stats']['losses'] += 1
        self.data['stats']['profit'] += pnl
        self._save()
    
    def get_stats(self):
        s = self.data['stats']
        total = s['wins'] + s['losses']
        win_rate = s['wins'] / total if total > 0 else 0
        return {
            'total': total,
            'wins': s['wins'],
            'losses': s['losses'],
            'win_rate': f"{win_rate:.1%}",
            'profit': f"${s['profit']:.2f}",
            'recent': self.data['orders'][-5:] if self.data['orders'] else []
        }
    
    def print_stats(self):
        stats = self.get_stats()
        print(f"\n{'='*40}")
        print(f"📊 PERFORMANCE STATS")
        print(f"   Total trades : {stats['total']}")
        print(f"   Win rate     : {stats['win_rate']}")
        print(f"   Total profit : {stats['profit']}")
        print(f"{'='*40}\n")

def scan_hot_markets():
    """
    Cari markets paling hot di Polymarket berdasarkan volume
    Return list market dengan AI analysis
    """
    import urllib3
    urllib3.disable_warnings()
    
    PROXY = f'http://{os.getenv("PROXY_USER")}:{os.getenv("PROXY_PASS")}@{os.getenv("PROXY_HOST")}:{os.getenv("PROXY_PORT")}'
    
    r = subprocess.run([
        'curl', '-s', '--max-time', '12', '--proxy', PROXY, '-k',
        'https://gamma-api.polymarket.com/markets?active=true&closed=false&limit=50&order=volume24hr&ascending=false'
    ], capture_output=True, text=True, timeout=15)
    
    try:
        markets = json.loads(r.stdout)
        analyzed = []
        
        for m in markets[:30]:  # top 30 by volume
            q = m.get('question', '')
            prices = m.get('outcomePrices', ['0.5', '0.5'])
            try:
                # outcomePrices bisa berupa string JSON atau list
                if isinstance(prices, str):
                    prices = json.loads(prices)
                yes_price = float(prices[0])
                no_price = float(prices[1])
            except:
                continue
            
            # Skip markets dengan harga terlalu extreme
            if yes_price < 0.05 or yes_price > 0.95:
                continue
            
            # AI analysis
            analysis = ai_analyze_market(q, yes_price, no_price)
            
            if analysis['recommendation'] != 'SKIP' and analysis['confidence'] >= 30:
                analyzed.append({
                    'question': q,
                    'yes_price': yes_price,
                    'no_price': no_price,
                    'volume24h': m.get('volume24hr', 0),
                    'slug': m.get('slug', ''),
                    'analysis': analysis
                })
                
                print(f"\n🔍 {q[:60]}")
                print(f"   YES: {yes_price:.2f} | NO: {no_price:.2f}")
                print(f"   📡 AI: {analysis['recommendation']} ({analysis['confidence']}%)")
                print(f"   📝 {analysis['reasoning'][:80]}")
        
        return analyzed
    except Exception as e:
        print(f"Market analysis error: {e}")
        return []

if __name__ == "__main__":
    print("🧠 BRAIN - AI Market Analyzer")
    print("Analyzing hot Polymarket markets...\n")
    
    markets = scan_hot_markets()
    
    print(f"\n{'='*50}")
    print(f"ANALYSIS COMPLETE: {len(markets)} actionable markets")
    
    tracker = PerformanceTracker()
    tracker.print_stats()
