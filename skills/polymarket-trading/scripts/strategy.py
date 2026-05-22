"""
Trading Strategy - Value Betting based on market mispricing
"""
import requests
from config import MIN_EDGE, MAX_POSITION_SIZE

def get_external_probability(question):
    """
    Estimasi probabilitas dari sumber eksternal
    Dalam produksi: bisa integrate dengan news API, model ML, dll
    Untuk sekarang: placeholder logic
    """
    # TODO: Integrate dengan:
    # - News sentiment analysis
    # - Historical data
    # - External prediction models
    return None

def calculate_kelly_size(edge, odds, bankroll, fraction=0.25):
    """
    Kelly Criterion untuk optimal position sizing
    fraction: fraction of Kelly (0.25 = quarter Kelly, lebih konservatif)
    """
    if edge <= 0:
        return 0
    
    # Kelly formula: f = (bp - q) / b
    # b = odds - 1, p = win probability, q = 1 - p
    p = odds  # implied probability
    q = 1 - p
    b = (1 / odds) - 1  # profit ratio
    
    if b <= 0:
        return 0
    
    kelly = (b * p - q) / b
    kelly = max(0, kelly)
    
    # Apply fraction & cap
    size = min(bankroll * kelly * fraction, MAX_POSITION_SIZE)
    return round(size, 2)

def evaluate_trade_signal(market_analysis, external_prob=None):
    """
    Evaluasi apakah ada sinyal trading yang valid
    Returns: dict dengan signal details atau None
    """
    yes_price = market_analysis["yes_price"]
    no_price = market_analysis["no_price"]
    
    signals = []
    
    # Strategy 1: Pure mispricing (total implied != 1.0)
    total = yes_price + no_price
    if total < 0.98:  # Underpriced total - ada value
        # Beli keduanya dan profit dari spread
        signals.append({
            "type": "ARBITRAGE",
            "action": "BUY_BOTH",
            "edge": 1.0 - total,
            "confidence": "HIGH"
        })
    
    # Strategy 2: Extreme mispricing on one side
    if external_prob:
        yes_edge = external_prob - yes_price
        no_edge = (1 - external_prob) - no_price
        
        if yes_edge >= MIN_EDGE:
            signals.append({
                "type": "VALUE_BET",
                "action": "BUY_YES",
                "token_side": "YES",
                "market_price": yes_price,
                "true_prob": external_prob,
                "edge": yes_edge,
                "confidence": "MEDIUM"
            })
        
        if no_edge >= MIN_EDGE:
            signals.append({
                "type": "VALUE_BET",
                "action": "BUY_NO",
                "token_side": "NO",
                "market_price": no_price,
                "true_prob": 1 - external_prob,
                "edge": no_edge,
                "confidence": "MEDIUM"
            })
    
    # Strategy 3: High volume + significant edge (crowd wisdom deviation)
    volume = float(market_analysis.get("volume24hr", 0) or 0)
    edge = market_analysis["edge"]
    
    if volume > 50000 and edge > 0.05:
        # High-volume market dengan mispricing besar = rare opportunity
        signals.append({
            "type": "HIGH_VALUE",
            "action": "INVESTIGATE",
            "edge": edge,
            "volume": volume,
            "confidence": "REVIEW_NEEDED"
        })
    
    return signals if signals else None

def format_signal_report(opportunities):
    """Format laporan sinyal untuk display"""
    if not opportunities:
        return "No significant opportunities found."
    
    report = []
    for opp in opportunities:
        signals = evaluate_trade_signal(opp)
        if signals:
            report.append({
                "market": opp["question"],
                "yes_price": opp["yes_price"],
                "no_price": opp["no_price"],
                "signals": signals,
                "volume24hr": opp["volume24hr"]
            })
    
    return report
