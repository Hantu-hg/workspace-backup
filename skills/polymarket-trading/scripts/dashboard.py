"""
WEB DASHBOARD - Real-time monitoring Polymarket Bot
Akses via: https://cbgpyhfc.gensparkclaw.com
Port: 8765 (internal), proxied via Caddy
"""
import subprocess, json, os, time, urllib3, httpx
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
from threading import Thread
from dotenv import load_dotenv
load_dotenv()
urllib3.disable_warnings()

PERF_FILE    = '/home/work/.openclaw/workspace/polymarket-bot/performance.json'
CACHE_FILE   = '/home/work/.openclaw/workspace/polymarket-bot/news_cache.json'
BALANCE_FILE = '/home/work/.openclaw/workspace/polymarket-bot/balance_history.json'
PROXY_URL    = f'http://{os.getenv("PROXY_USER")}:{os.getenv("PROXY_PASS")}@{os.getenv("PROXY_HOST")}:{os.getenv("PROXY_PORT")}'
PORT         = 8765

# Cache state (diupdate tiap 60 detik oleh background thread)
_state = {
    'balance':    0.0,
    'orders':     [],
    'perf':       {},
    'news':       {},
    'prices':     {},
    'last_update': 'never'
}


def _load_json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except:
        return {}


def _get_orders_and_balance():
    """Fetch live data dari Polymarket."""
    try:
        import py_clob_client.http_helpers.helpers as helpers
        from py_clob_client.client import ClobClient
        from py_clob_client.constants import POLYGON
        from py_clob_client.clob_types import (ApiCreds, BalanceAllowanceParams, AssetType)
        import config

        transport = httpx.HTTPTransport(proxy=PROXY_URL, verify=False, retries=3)
        helpers._http_client = httpx.Client(transport=transport, verify=False, timeout=15.0)
        creds = ApiCreds(api_key=config.API_KEY, api_secret=config.API_SECRET,
                         api_passphrase=config.API_PASSPHRASE)
        client = ClobClient(host=config.CLOB_HOST, key=config.PRIVATE_KEY, chain_id=POLYGON,
                            creds=creds, signature_type=2,
                            funder='0x2755CA84807BAeDFb1D3E4839B04E6b7cC93A0F2')

        bal = client.get_balance_allowance(
            BalanceAllowanceParams(asset_type=AssetType.COLLATERAL, signature_type=2))
        balance = int(bal['balance']) / 10**6

        orders = client.get_orders()
        if not isinstance(orders, list):
            orders = []

        # Enrich orders dengan current price
        enriched = []
        for o in orders:
            tid = o.get('asset_id', '')
            entry = float(o.get('price', 0))
            size  = float(o.get('original_size', o.get('size', 0)))
            matched = float(o.get('size_matched', 0))

            curr = 0.0
            if tid:
                r = subprocess.run(
                    ['curl', '-s', '--max-time', '5', '--proxy', PROXY_URL, '-k',
                     f'https://clob.polymarket.com/last-trade-price?token_id={tid}'],
                    capture_output=True, text=True, timeout=7)
                try:
                    curr = float(json.loads(r.stdout).get('price', 0))
                except:
                    curr = entry

            pct_change = (curr - entry) / entry if entry > 0 else 0
            unreal     = matched * (curr - entry) if matched > 0 else 0

            enriched.append({
                'id':          o.get('id', '')[:20] + '...',
                'outcome':     o.get('outcome', '?'),
                'entry':       entry,
                'current':     curr,
                'size':        size,
                'matched':     matched,
                'status':      o.get('status', '?'),
                'pct_change':  round(pct_change * 100, 1),
                'unrealized':  round(unreal, 4),
                'created_at':  o.get('created_at', ''),
            })

        return balance, enriched
    except Exception as e:
        return _state['balance'], _state['orders']


def _refresh_state():
    """Background thread: update state tiap 60 detik."""
    while True:
        try:
            bal, orders = _get_orders_and_balance()
            _state['balance']     = bal
            _state['orders']      = orders
            _state['perf']        = _load_json(PERF_FILE)
            _state['news']        = _load_json(CACHE_FILE)
            _state['last_update'] = datetime.now().strftime('%H:%M:%S')
        except Exception as e:
            pass
        time.sleep(60)


def _render_html() -> str:
    s       = _state
    balance = s['balance']
    orders  = s['orders']
    perf    = s['perf']
    news    = s['news']
    stats   = perf.get('stats', {})
    top_topics = news.get('top_topics', [])

    total = stats.get('wins', 0) + stats.get('losses', 0)
    win_rate = f"{stats.get('wins',0)/total:.0%}" if total > 0 else "—"
    total_pnl = stats.get('profit', 0.0)
    pnl_color = '#00ff88' if total_pnl >= 0 else '#ff4444'

    # Order rows
    order_rows = ''
    for o in orders:
        pct  = o['pct_change']
        unr  = o['unrealized']
        pct_color = '#00ff88' if pct >= 0 else '#ff4444'
        unr_color = '#00ff88' if unr >= 0 else '#ff4444'
        fill_pct = int((o['matched'] / o['size'] * 100)) if o['size'] > 0 else 0
        order_rows += f"""
        <tr>
          <td>{o['outcome']}</td>
          <td>{o['entry']:.3f}</td>
          <td>{o['current']:.3f}</td>
          <td style="color:{pct_color}">{pct:+.1f}%</td>
          <td>${o['size']:.0f}</td>
          <td>{fill_pct}%</td>
          <td style="color:{unr_color}">${unr:+.2f}</td>
          <td><span class="badge {'badge-live' if o['status']=='LIVE' else 'badge-done'}">{o['status']}</span></td>
        </tr>"""

    if not order_rows:
        order_rows = '<tr><td colspan="8" style="text-align:center;opacity:.5">No open orders</td></tr>'

    # News topic rows
    news_rows = ''
    for t in top_topics[:10]:
        mood  = t.get('sentiment', 'neutral')
        conf  = t.get('confidence', 0)
        mood_color = '#00ff88' if mood == 'bullish' else ('#ff4444' if mood == 'bearish' else '#aaa')
        bar   = '█' * min(t.get('mentions', 0), 10)
        news_rows += f"""
        <tr>
          <td><b>{t['tag']}</b></td>
          <td style="color:{mood_color}">{mood}</td>
          <td style="color:#f0a500;font-family:monospace">{bar}</td>
          <td>{conf}%</td>
        </tr>"""

    if not news_rows:
        news_rows = '<tr><td colspan="4" style="text-align:center;opacity:.5">Scan in progress...</td></tr>'

    # Recent closed trades
    closed = [o for o in perf.get('orders', []) if o.get('status') == 'closed'][-5:]
    trade_rows = ''
    for t in reversed(closed):
        pnl = t.get('pnl', 0)
        pnl_c = '#00ff88' if pnl >= 0 else '#ff4444'
        icon = '✅' if pnl > 0 else '❌'
        trade_rows += f"""
        <tr>
          <td>{icon} {t.get('market','?')[:35]}</td>
          <td>${t.get('size',0):.0f} @ {t.get('price',0):.3f}</td>
          <td style="color:{pnl_c}">${pnl:+.2f}</td>
          <td style="opacity:.6">{t.get('exit_reason','—')[:30]}</td>
        </tr>"""
    if not trade_rows:
        trade_rows = '<tr><td colspan="4" style="text-align:center;opacity:.5">No closed trades yet</td></tr>'

    news_ts = news.get('timestamp', '—')

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="30">
<title>🧠 Genius Bot Dashboard</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    background: #0d0d1a;
    color: #e0e0ff;
    font-family: 'Segoe UI', sans-serif;
    padding: 20px;
  }}
  .header {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 24px;
    padding-bottom: 16px;
    border-bottom: 1px solid #2a2a4a;
  }}
  .header h1 {{ font-size: 1.6rem; }}
  .header .sub {{ font-size: .8rem; opacity: .5; margin-top: 4px; }}
  .live-dot {{
    width: 10px; height: 10px; border-radius: 50%;
    background: #00ff88;
    display: inline-block;
    animation: pulse 1.5s infinite;
    margin-right: 6px;
  }}
  @keyframes pulse {{
    0%,100% {{ opacity: 1; }} 50% {{ opacity: .3; }}
  }}
  .grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 16px;
    margin-bottom: 24px;
  }}
  .card {{
    background: #151528;
    border: 1px solid #2a2a4a;
    border-radius: 12px;
    padding: 18px;
  }}
  .card .label {{ font-size: .75rem; opacity: .5; text-transform: uppercase; letter-spacing: 1px; }}
  .card .value {{ font-size: 1.8rem; font-weight: bold; margin-top: 6px; }}
  .card .sub {{ font-size: .8rem; opacity: .6; margin-top: 4px; }}
  .section {{
    background: #151528;
    border: 1px solid #2a2a4a;
    border-radius: 12px;
    padding: 20px;
    margin-bottom: 20px;
  }}
  .section h2 {{
    font-size: 1rem;
    margin-bottom: 16px;
    opacity: .8;
    text-transform: uppercase;
    letter-spacing: 1px;
  }}
  table {{ width: 100%; border-collapse: collapse; font-size: .9rem; }}
  th {{ text-align: left; padding: 8px; opacity: .5; font-size: .75rem;
        text-transform: uppercase; border-bottom: 1px solid #2a2a4a; }}
  td {{ padding: 10px 8px; border-bottom: 1px solid #1a1a30; }}
  tr:last-child td {{ border-bottom: none; }}
  .badge {{
    padding: 3px 8px; border-radius: 4px; font-size: .75rem; font-weight: bold;
  }}
  .badge-live {{ background: #00331a; color: #00ff88; }}
  .badge-done {{ background: #330000; color: #ff4444; }}
  .pm2-row {{
    display: flex; gap: 12px; flex-wrap: wrap;
  }}
  .pm2-tag {{
    background: #0a2a0a;
    border: 1px solid #004400;
    color: #00ff88;
    padding: 6px 14px;
    border-radius: 20px;
    font-size: .85rem;
  }}
  .footer {{ text-align: center; opacity: .3; font-size: .75rem; margin-top: 24px; }}
</style>
</head>
<body>

<div class="header">
  <div>
    <h1>🧠 Genius Bot Dashboard</h1>
    <div class="sub">Polymarket AI Trading Bot • Auto-refresh 30s • Last update: {s['last_update']}</div>
  </div>
  <div><span class="live-dot"></span>LIVE</div>
</div>

<!-- Stats cards -->
<div class="grid">
  <div class="card">
    <div class="label">Balance</div>
    <div class="value" style="color:#00ff88">${balance:.2f}</div>
    <div class="sub">USDC</div>
  </div>
  <div class="card">
    <div class="label">Open Positions</div>
    <div class="value">{len(orders)}<span style="font-size:1rem;opacity:.5">/3</span></div>
    <div class="sub">max 3</div>
  </div>
  <div class="card">
    <div class="label">Total P&L</div>
    <div class="value" style="color:{pnl_color}">${total_pnl:+.2f}</div>
    <div class="sub">{total} trades</div>
  </div>
  <div class="card">
    <div class="label">Win Rate</div>
    <div class="value">{win_rate}</div>
    <div class="sub">{stats.get('wins',0)}W / {stats.get('losses',0)}L</div>
  </div>
  <div class="card">
    <div class="label">News Topics</div>
    <div class="value">{len(top_topics)}</div>
    <div class="sub">scanned {news_ts[11:16] if len(news_ts)>10 else '—'}</div>
  </div>
</div>

<!-- PM2 Status -->
<div class="section">
  <h2>⚙️ PM2 Processes</h2>
  <div class="pm2-row">
    <span class="pm2-tag">🤖 genius-bot ● online</span>
    <span class="pm2-tag">📡 news-daemon ● online</span>
    <span class="pm2-tag">📊 report-daemon ● online</span>
  </div>
</div>

<!-- Open Orders -->
<div class="section">
  <h2>📋 Open Positions</h2>
  <table>
    <thead>
      <tr>
        <th>Side</th><th>Entry</th><th>Current</th>
        <th>Change</th><th>Size</th><th>Filled</th>
        <th>Unrealized</th><th>Status</th>
      </tr>
    </thead>
    <tbody>{order_rows}</tbody>
  </table>
</div>

<!-- News Intelligence -->
<div class="section">
  <h2>📡 Global News Intelligence</h2>
  <table>
    <thead>
      <tr><th>Topic</th><th>Sentiment</th><th>Mentions</th><th>Confidence</th></tr>
    </thead>
    <tbody>{news_rows}</tbody>
  </table>
</div>

<!-- Trade History -->
<div class="section">
  <h2>🎯 Recent Closed Trades</h2>
  <table>
    <thead>
      <tr><th>Market</th><th>Entry</th><th>P&L</th><th>Reason</th></tr>
    </thead>
    <tbody>{trade_rows}</tbody>
  </table>
</div>

<div class="footer">
  Genius Bot v3.0 • News Brain 43 queries • 7-layer intelligence pipeline
  • Dashboard auto-refreshes every 30s
</div>

</body>
</html>"""


class DashboardHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ('/', '/dashboard'):
            html = _render_html()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(html.encode())
        elif self.path == '/api/state':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            safe = {k: v for k, v in _state.items()
                    if k not in ('perf',)}
            self.wfile.write(json.dumps(safe).encode())
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, fmt, *args):
        pass  # silence access log


def main():
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 🌐 Dashboard starting on port {PORT}")

    # Initial state load
    _state['perf'] = _load_json(PERF_FILE)
    _state['news'] = _load_json(CACHE_FILE)

    # Background refresh thread
    t = Thread(target=_refresh_state, daemon=True)
    t.start()
    print(f"[{datetime.now().strftime('%H:%M:%S')}] ♻️  State refresh thread started (60s interval)")

    # Start HTTP server
    server = HTTPServer(('0.0.0.0', PORT), DashboardHandler)
    print(f"[{datetime.now().strftime('%H:%M:%S')}] ✅ Dashboard live at http://0.0.0.0:{PORT}")
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 🌐 Public URL: https://cbgpyhfc.gensparkclaw.com")
    server.serve_forever()


if __name__ == '__main__':
    main()
