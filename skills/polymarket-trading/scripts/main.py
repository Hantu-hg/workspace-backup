"""
Polymarket Trading Bot - Main Runner
"""
import time
import os
import sys
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

from market_scanner import scan_for_opportunities
from strategy import evaluate_trade_signal, format_signal_report
from risk_manager import RiskManager
import config

# Mode: 'paper' = simulasi tanpa trade nyata, 'live' = trading real
TRADING_MODE = os.getenv("TRADING_MODE", "paper")

risk_manager = RiskManager()

def log(msg):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{ts}] {msg}")

def run_scan_cycle():
    """Satu siklus scan dan analisis"""
    log("Starting market scan...")
    opportunities = scan_for_opportunities(min_edge=0.01, top_n=20)
    log(f"Found {len(opportunities)} opportunities")
    
    report = format_signal_report(opportunities)
    
    if not report or isinstance(report, str):
        log("No actionable signals found.")
        return
    
    for item in report:
        log(f"\nMARKET: {item['market']}")
        log(f"  YES: {item['yes_price']:.3f} | NO: {item['no_price']:.3f}")
        for sig in item["signals"]:
            log(f"  SIGNAL: [{sig['type']}] {sig['action']} | Edge: {sig.get('edge', 0):.4f} | Confidence: {sig['confidence']}")
            
            if TRADING_MODE == "paper":
                log(f"  [PAPER] Would execute: {sig['action']}")
            elif TRADING_MODE == "live":
                execute_trade(item, sig)

def execute_trade(market_info, signal):
    """Execute trade (live mode)"""
    try:
        from client import get_client, place_order
        
        if not config.PRIVATE_KEY:
            log("ERROR: POLY_PRIVATE_KEY not configured!")
            return
        
        client = get_client()
        
        # Determine side dan size
        side = "BUY" if "BUY" in signal["action"] else "SELL"
        size = min(config.MAX_POSITION_SIZE, 10)  # Start small: $10
        
        if not risk_manager.can_open_position(size):
            log("Risk limit reached, skipping trade")
            return
        
        log(f"[LIVE] Placing {side} order, size=${size}")
        # order = place_order(client, token_id, side, price, size)
        # log(f"Order result: {order}")
        
    except Exception as e:
        log(f"ERROR executing trade: {e}")

def check_credentials():
    """Verifikasi credentials tersedia"""
    missing = []
    if not config.API_KEY:
        missing.append("POLY_API_KEY")
    if not config.ADDRESS:
        missing.append("POLY_ADDRESS")
    if not config.PRIVATE_KEY:
        missing.append("POLY_PRIVATE_KEY")
    
    if missing:
        print(f"\n⚠️  Missing credentials: {', '.join(missing)}")
        print(f"Edit file .env dan isi credentials yang diperlukan\n")
        return False
    return True

def main():
    print("=" * 60)
    print("  POLYMARKET TRADING BOT")
    print(f"  Mode: {TRADING_MODE.upper()}")
    print(f"  Max Position: ${config.MAX_POSITION_SIZE}")
    print(f"  Max Exposure: ${config.MAX_TOTAL_EXPOSURE}")
    print("=" * 60)
    
    if TRADING_MODE == "live" and not check_credentials():
        print("Running in SCAN-ONLY mode (no credentials)")
    
    scan_interval = 60  # seconds
    
    try:
        while True:
            run_scan_cycle()
            risk_summary = risk_manager.get_summary()
            log(f"Risk Summary: {risk_summary}")
            log(f"Next scan in {scan_interval}s...")
            time.sleep(scan_interval)
    except KeyboardInterrupt:
        log("Bot stopped by user.")

if __name__ == "__main__":
    main()
