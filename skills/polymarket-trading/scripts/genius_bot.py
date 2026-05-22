"""
GENIUS BOT - Polymarket AI Trading Bot
Fitur:
- AI news analysis (gsk)
- MEGA_NEWS multi-source intelligence gate
- NEWS BRAIN: global scan 44 queries, 30+ topik, cache 30 menit
- Kelly Criterion sizing
- Performance tracking
- Hot market scanner (world_events.py)
- Auto risk management
"""
import time, subprocess, json, urllib3, httpx, os
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()
urllib3.disable_warnings()

from brain import ai_analyze_market, kelly_size, PerformanceTracker, scan_hot_markets
from notify import (notify_order_placed, notify_balance_low, notify_error,
                    notify_daily_report, notify_mega_news_decision, notify_hot_markets,
                    send_wa)
from twitter_monitor import scan_all_topics, get_top_signals
from stop_loss import check_and_cleanup
from mega_news import should_trade as mega_news_gate
from world_events import get_hot_markets
from news_brain import get_all_signals, cache_age_minutes
from order_engine import (make_client as oe_make_client, fetch_active_markets,
                          place_order as oe_place_order, get_balance as oe_get_balance,
                          get_open_orders as oe_get_open_orders)
from position_manager import (auto_close_stale, full_position_check,
                               mark_ordered, is_duplicate, consensus_boost)
from profit_taker import check_and_exit as profit_take

PROXY_URL    = f'http://{os.getenv("PROXY_USER")}:{os.getenv("PROXY_PASS")}@{os.getenv("PROXY_HOST")}:{os.getenv("PROXY_PORT")}'
PROXY_WALLET = '0x2755CA84807BAeDFb1D3E4839B04E6b7cC93A0F2'

# Risk settings
MIN_ORDER    = 5.0    # minimum order $5
MAX_ORDER    = 15.0   # maximum order $15
MAX_EXPOSURE = 45.0   # max total exposure (3 × $15)
MIN_CONF     = 30     # minimum AI confidence %
MEGA_NEWS_MIN_CONF = 40  # minimum MEGA_NEWS confidence to execute order
SCAN_INTERVAL = 180   # scan tiap 3 menit
MAX_POSITIONS = 5     # max open orders
WORLD_EVENTS_INTERVAL = 3600  # scan world events tiap 1 jam
STOPLOSS_INTERVAL = 1800      # stop loss check tiap 30 menit

import py_clob_client.http_helpers.helpers as helpers
from py_clob_client.client import ClobClient
from py_clob_client.constants import POLYGON
from py_clob_client.clob_types import ApiCreds, OrderArgs, OrderType, BalanceAllowanceParams, AssetType
import config

tracker = PerformanceTracker('/home/work/.openclaw/workspace/polymarket-bot/performance.json')

def log(msg):
    ts = datetime.now().strftime('%H:%M:%S')
    print(f"[{ts}] {msg}", flush=True)

def init_client():
    """Init client - pakai order_engine.make_client() yang lebih robust."""
    return oe_make_client()

def get_balance(client):
    return oe_get_balance(client)

def get_open_orders(client):
    return oe_get_open_orders(client)

def get_gamma_markets():
    """Ambil markets dari gamma-api dengan parsing yang benar (via order_engine)."""
    return fetch_active_markets(limit=100)

def find_token_for_market(gamma_markets, slug, recommendation):
    """
    Cari token_id dari gamma markets (order_engine format).
    gamma_markets: list of dicts dengan yes_token, no_token, yes_price, no_price
    """
    rec = recommendation.upper()
    for m in gamma_markets:
        if slug in m.get('slug', '') or slug[:20] in m.get('question','').lower():
            if rec == 'YES':
                return {
                    'token_id': m['yes_token'],
                    'price': m['yes_price'],
                    'outcome': 'YES'
                }
            elif rec == 'NO':
                return {
                    'token_id': m['no_token'],
                    'price': m['no_price'],
                    'outcome': 'NO'
                }
    return None

def place_smart_order(client, token_id, price, size, market_name, reason, tick_size=0.01):
    """Place order via order_engine dan record ke tracker."""
    result = oe_place_order(
        client=client,
        token_id=token_id,
        price=price,
        size=size,
        tick_size=tick_size,
        side='BUY'
    )

    if result.get('success'):
        tracker.record_order(
            order_id=result['orderID'],
            market=market_name,
            side='BUY',
            price=price,
            size=size,
            reason=reason
        )
    return result

def main():
    log("=" * 60)
    log("  🧠 GENIUS BOT - AI-POWERED POLYMARKET TRADER")
    log(f"  Proxy   : Lumiproxy JP (SoftBank residential)")
    log(f"  Wallet  : {PROXY_WALLET[:20]}...")
    log(f"  Min conf: {MIN_CONF}% | MEGA_NEWS gate: {MEGA_NEWS_MIN_CONF}% | Max pos: {MAX_POSITIONS}")
    log(f"  Kelly   : auto-sizing | Max: ${MAX_ORDER}")
    log(f"  Modules : mega_news.py ✅ | world_events.py ✅")
    log("=" * 60)

    client = init_client()
    log("✅ Client initialized")

    cycle = 0
    last_scan = 0
    last_twitter_scan = 0
    last_stoploss_check = 0
    last_world_events_scan = 0
    twitter_signals = []
    hot_markets_cache = []

    while True:
        cycle += 1
        now = time.time()
        
        log(f"\n{'─'*50}")
        log(f"🔄 Cycle {cycle}")

        try:
            # Balance
            balance = get_balance(client)
            log(f"💰 Balance: ${balance:.2f} USDC")

            if balance < MIN_ORDER:
                log("⚠️  Balance too low!")
                notify_balance_low(balance)
                time.sleep(SCAN_INTERVAL)
                continue

            # Open orders
            open_orders = get_open_orders(client)
            open_token_ids = {o.get('asset_id','') for o in open_orders}
            log(f"📋 Open positions: {len(open_orders)}/{MAX_POSITIONS}")
            
            # Print stats tiap 10 cycle
            if cycle % 10 == 1:
                tracker.print_stats()

            if len(open_orders) >= MAX_POSITIONS:
                log("Max positions reached, monitoring...")
                time.sleep(SCAN_INTERVAL)
                continue

            # ── PROFIT TAKER + AUTO CLOSE (tiap 30 menit) ──
            if now - last_stoploss_check > STOPLOSS_INTERVAL:
                log("💰 Running profit taker + auto-close...")
                try:
                    # 1. Profit taking / stop loss exit
                    exits = profit_take(client, notify_fn=send_wa, verbose=False)
                    if exits:
                        total_pnl = sum(e['pnl'] for e in exits)
                        log(f"💰 {len(exits)} exits | P&L: ${total_pnl:+.2f}")

                    # 2. Auto-close stale unfilled orders
                    cancelled = auto_close_stale(client, open_orders, notify_fn=send_wa)
                    if cancelled:
                        log(f"🛡️  Auto-closed {len(cancelled)} stale orders")

                    open_orders = get_open_orders(client)  # refresh
                    last_stoploss_check = now
                except Exception as e:
                    log(f"Profit-taker error: {e}")

            # ── TWITTER SCAN (tiap 10 menit) ──
            if now - last_twitter_scan > 600:
                log("🐦 Scanning Twitter/news for breaking signals...")
                try:
                    raw_signals = scan_all_topics()
                    twitter_signals = get_top_signals(raw_signals)
                    last_twitter_scan = now
                    if twitter_signals:
                        log(f"⚡ {len(twitter_signals)} Twitter signals!")
                        for s in twitter_signals[:2]:
                            log(f"   {s['market_action']} (+{s['confidence_boost']}%)")
                        # Kirim notif Discord kalau ada signal kuat
                        if twitter_signals[0]['confidence_boost'] >= 25:
                            send_wa(f"⚡ **BREAKING SIGNAL!**\n\n{twitter_signals[0]['market_action']}\nConfidence boost: +{twitter_signals[0]['confidence_boost']}%\n\nBot sedang analisis...")
                except Exception as e:
                    log(f"Twitter scan error: {e}")

            # ── WORLD EVENTS SCAN (tiap 1 jam) ──
            if now - last_world_events_scan > WORLD_EVENTS_INTERVAL or cycle == 1:
                log("🌍 Running World Events scan...")
                try:
                    hot_markets_cache = get_hot_markets(limit=10)
                    last_world_events_scan = now
                    if hot_markets_cache:
                        log(f"🔥 {len(hot_markets_cache)} hot markets from world news")
                        for m in hot_markets_cache[:3]:
                            log(f"   [{m.get('trend_label','')}] {m['question'][:50]}")
                        notify_hot_markets(hot_markets_cache)
                    else:
                        log("🌍 No hot markets matched")
                except Exception as e:
                    log(f"World events scan error: {e}")

            # ── NEWS BRAIN STATUS ──
            nb_age = cache_age_minutes()
            if nb_age < 60:
                nb_signals = get_all_signals()
                if nb_signals:
                    log(f"📡 News Brain cache: {nb_age:.0f} min ago | "
                        f"Top: [{nb_signals[0]['tag']}] {nb_signals[0]['sentiment']} conf={nb_signals[0].get('confidence',0)}%")
            else:
                log(f"📡 News Brain cache stale ({nb_age:.0f} min) — daemon running separately")

            # AI Market Scan
            if now - last_scan > SCAN_INTERVAL or cycle == 1:
                log("🧠 Running AI market analysis...")
                analyzed = scan_hot_markets()
                last_scan = now

                # ── BOOST dari News Brain ──
                # Kalau news_brain punya signal untuk topik ini, boost confidence
                try:
                    nb_all = get_all_signals()
                    for m in analyzed:
                        q_lower = m['question'].lower()
                        for sig in nb_all:
                            tag_kw = sig['tag'].lower()
                            if tag_kw in q_lower:
                                boost = sig.get('confidence', 0) // 5  # max +19 poin
                                m['analysis']['confidence'] = min(
                                    m['analysis']['confidence'] + boost, 95
                                )
                                m['analysis']['reasoning'] += (
                                    f" [NewsBrain: {sig['tag']} {sig['sentiment']} +{boost}%]"
                                )
                                break
                except Exception as e:
                    log(f"NewsBrain boost error: {e}")

                log(f"✅ Found {len(analyzed)} opportunities (with NewsBrain boost)")
            else:
                analyzed = []

            if not analyzed:
                log("No AI signals, waiting...")
                time.sleep(SCAN_INTERVAL)
                continue

            # Get markets for token matching (pakai order_engine - parsing yang benar)
            gamma_markets = get_gamma_markets()
            log(f"📦 Loaded {len(gamma_markets)} tradeable markets")

            # Process best opportunity
            placed = False
            for market in analyzed:
                analysis = market['analysis']
                
                if analysis['confidence'] < MIN_CONF:
                    continue
                
                recommendation = analysis['recommendation']  # YES or NO
                edge = analysis.get('edge', 0.05)
                
                # Find token via order_engine format
                tok = find_token_for_market(gamma_markets, market['slug'], recommendation)
                if not tok:
                    # Fallback: cari berdasarkan keyword question
                    q_lower = market['question'][:40].lower()
                    for gm in gamma_markets:
                        if q_lower[:20] in gm.get('question','').lower():
                            tok = {
                                'token_id': gm['yes_token'] if recommendation == 'YES' else gm['no_token'],
                                'price': gm['yes_price'] if recommendation == 'YES' else gm['no_price'],
                                'outcome': recommendation,
                                'tick_size': gm.get('tick_size', 0.01)
                            }
                            break

                if not tok:
                    log(f"⚠️  Token not found for: {market['question'][:40]}")
                    continue

                # #4 Anti-duplicate check (hanya skip kalau ada open order aktif di market ini)
                already_open = any(
                    o.get('asset_id') == tok['token_id'] and o.get('status') == 'LIVE'
                    for o in open_orders
                )
                if already_open:
                    log(f"⏭️  Already have open order: {market['question'][:40]}")
                    continue

                price = float(tok['price'])

                # #9 Consensus boost (3 query berbeda)
                log(f"   🗳️  Running consensus check...")
                try:
                    c_boost = consensus_boost(market['question'], recommendation)
                    if c_boost > 0:
                        analysis['confidence'] = min(analysis['confidence'] + c_boost, 95)
                        log(f"   Consensus boost: +{c_boost}% → conf={analysis['confidence']}%")
                except Exception as e:
                    log(f"   Consensus error: {e}")

                # Kelly sizing
                size = kelly_size(
                    edge=edge,
                    odds=price,
                    bankroll=balance,
                    max_size=MAX_ORDER
                )
                size = max(size, MIN_ORDER)

                if size > balance:
                    log(f"⚠️  Size ${size:.2f} > balance ${balance:.2f}")
                    size = balance * 0.8

                log(f"\n🎯 OPPORTUNITY FOUND!")
                log(f"   Market     : {market['question'][:55]}")
                log(f"   AI signal  : {recommendation} ({analysis['confidence']}% confidence)")
                log(f"   Reasoning  : {analysis['reasoning'][:60]}")
                log(f"   Price      : {price:.3f}")
                log(f"   Kelly size : ${size:.2f}")

                # #1 #2 #3 #7 #8 #10 Full position check
                log(f"   🔬 Running full position check...")
                end_date = market.get('end_date', market.get('endDate', ''))
                try:
                    pos_check = full_position_check(
                        token_id=tok['token_id'],
                        question=market['question'],
                        recommendation=recommendation,
                        end_date=end_date,
                        open_orders=open_orders,
                        base_confidence=analysis['confidence'],
                        verbose=False
                    )
                    if not pos_check['ok']:
                        log(f"   ⏭️  Position check SKIP: {pos_check['reason']}")
                        continue
                    # Apply adjusted confidence
                    analysis['confidence'] = pos_check['confidence']
                    log(f"   ✅ Position check PASS: {pos_check['reason'][:60]}")
                except Exception as e:
                    log(f"   ⚠️  Position check error: {e}")

                # ── MEGA_NEWS GATE ── cek multi-source news sebelum execute
                log(f"   🔍 Running MEGA_NEWS gate...")
                try:
                    mega = mega_news_gate(
                        market_question=market['question'],
                        recommendation=recommendation,
                        min_confidence=MEGA_NEWS_MIN_CONF,
                        verbose=False
                    )
                    log(f"   MEGA_NEWS: confidence={mega['confidence']}% execute={mega['execute']}")
                    log(f"   Reason   : {mega['reasoning'][:80]}")
                    # Send decision to Discord
                    notify_mega_news_decision(
                        market=market['question'],
                        execute=mega['execute'],
                        confidence=mega['confidence'],
                        reasoning=mega['reasoning']
                    )
                    if not mega['execute']:
                        log(f"   ⏭️  MEGA_NEWS gate: SKIP (confidence {mega['confidence']}% < {MEGA_NEWS_MIN_CONF}%)")
                        continue
                    log(f"   ✅ MEGA_NEWS gate: PASS — proceeding to order")
                except Exception as e:
                    log(f"   ⚠️  MEGA_NEWS error (proceeding anyway): {e}")

                tick_size = tok.get('tick_size', 0.01)
                order_price = round(price - tick_size, 3)
                result = place_smart_order(
                    client, tok['token_id'], order_price, size,
                    market['question'],
                    analysis['reasoning'],
                    tick_size=tick_size
                )
                
                if result.get('success'):
                    log(f"✅ ORDER PLACED!")
                    log(f"   ID: {result['orderID'][:30]}...")
                    log(f"   ${size:.2f} @ {order_price}")
                    # Anti-duplicate: mark sebagai sudah diorder
                    mark_ordered(tok['token_id'])
                    # Kirim notif Discord
                    notify_order_placed(
                        market=market['question'],
                        side=recommendation,
                        price=order_price,
                        size=size,
                        order_id=result['orderID'],
                        confidence=analysis['confidence']
                    )
                    placed = True
                    break
                else:
                    log(f"❌ Order failed: {result}")

            if not placed:
                log("No order placed this cycle")

        except KeyboardInterrupt:
            log("\n🛑 Genius Bot stopped.")
            tracker.print_stats()
            break
        except Exception as e:
            log(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()
            try:
                client = init_client()
            except:
                pass

        log(f"💤 Next analysis in {SCAN_INTERVAL}s...")
        time.sleep(SCAN_INTERVAL)

if __name__ == "__main__":
    main()
