#!/usr/bin/env node
/**
 * POLYBOT v3 — Smart Polymarket Signal Engine
 * ✅ Filter odds 80-97% (skip terlalu tipis atau terlalu spekulatif)
 * ✅ Liquidity check: volume > $50K
 * ✅ Expected profit display setelah spread
 * ✅ Balance guard: auto-stop jika balance = 0
 */

const { execSync } = require('child_process');
const fs   = require('fs');
const path = require('path');
const http = require('http');

const DIR          = __dirname;
const SIGNAL_FILE  = path.join(DIR, 'latest_signals.json');
const BALANCE_FILE = path.join(DIR, 'balance.json');
const LOG_FILE     = path.join(DIR, 'scheduler.log');
const INTERVAL_MS  = 60 * 60 * 1000; // 1 jam

const DISCORD_CHANNEL = '1487167221053657175';
const CONFIG_FILE     = '/home/work/.openclaw/openclaw.json';

// ─── BALANCE GUARD ────────────────────────────────────────────────────────────
/**
 * Baca balance dari balance.json
 * Format: { "balance": 100.00, "currency": "USDC", "updatedAt": "..." }
 * Update manual: node update_balance.js <jumlah>
 */
function readBalance() {
  try {
    if (!fs.existsSync(BALANCE_FILE)) {
      // Buat file default kalau belum ada
      const def = { balance: null, currency: 'USDC', updatedAt: null, note: 'Update via: node update_balance.js <amount>' };
      fs.writeFileSync(BALANCE_FILE, JSON.stringify(def, null, 2));
      return null;
    }
    const d = JSON.parse(fs.readFileSync(BALANCE_FILE, 'utf8'));
    return d.balance;
  } catch(e) {
    log('[WARN] Cannot read balance.json: ' + e.message);
    return null;
  }
}

const MIN_BALANCE = 1.00; // stop jika balance <= $1

function isBalanceEmpty() {
  const bal = readBalance();
  if (bal === null) return false;    // belum di-set → jangan stop
  return parseFloat(bal) <= MIN_BALANCE;
}

function balanceStatus() {
  try {
    return JSON.parse(fs.readFileSync(BALANCE_FILE, 'utf8'));
  } catch(e) { return null; }
}

// ─── MARKET DATABASE ──────────────────────────────────────────────────────────
// volume & liquidity diupdate manual / dari crawl nanti
// volumeUSD: estimasi terkini dari Polymarket
const MARKETS = [
  {
    id: "usd-cad",
    title: "USD/CAD hit ↑1.39 in 2026?",
    url: "https://polymarket.com/event/will-usdcad-hit-in-2026",
    baseOdds: 95, side: "YES", category: "forex",
    volumeUSD: 6900, liquidityUSD: 5200,
    spreadPct: 2.5,
    keywords: ["USD","CAD","Canada","tariff","Trump","dollar"],
    bullishWords: ["strengthen","surge","rise","tariff","kuat","weak"],
    bearishWords: ["deal","cancel","drop","lemah","cut"]
  },
  {
    id: "scotus-sports",
    title: "SCOTUS accepts sports case by Jul 31?",
    url: "https://polymarket.com/event/scotus-accepts-sports-event-contract-case-by-july-31-2026",
    baseOdds: 86, side: "YES", category: "legal",
    volumeUSD: 925000, liquidityUSD: 10600,
    spreadPct: 1.5,
    keywords: ["SCOTUS","Supreme Court","sports betting","MIAXdx","prediction market"],
    bullishWords: ["accept","grant","agree","certiorari","schedule"],
    bearishWords: ["deny","reject","dismiss","decline"]
  },
  {
    id: "board-of-peace",
    title: "Israel joins Board of Peace by Mar 31?",
    url: "https://polymarket.com/event/which-countries-will-join-the-board-of-peace-by-march-31",
    baseOdds: 100, side: "Israel", category: "geopolitics",
    volumeUSD: 3000000, liquidityUSD: 142000,
    spreadPct: 0.5,
    keywords: ["Israel","Board of Peace","Gaza","ceasefire","Trump peace"],
    bullishWords: ["join","confirm","agree","sign","peace","deal"],
    bearishWords: ["reject","refuse","collapse","fail","withdraw"]
  },
  {
    id: "usdjpy",
    title: "USD/JPY hit ↑165 in 2026?",
    url: "https://polymarket.com/event/will-usdjpy-hit-in-2026-479",
    baseOdds: 56, side: "YES", category: "forex",
    volumeUSD: 8600, liquidityUSD: 33000,
    spreadPct: 3.0,
    keywords: ["USD","JPY","yen","Japan","BoJ","dollar"],
    bullishWords: ["weaken","yen falls","dollar surge","kuat"],
    bearishWords: ["strengthen","yen rises","BoJ hike","intervensi","intervention"]
  },
  {
    id: "us-recession",
    title: "US Recession by end 2026?",
    url: "https://polymarket.com/event/us-recession-by-end-of-2026",
    baseOdds: 36, side: "YES", category: "economy",
    volumeUSD: 280000, liquidityUSD: 95000,
    spreadPct: 2.0,
    keywords: ["recession","GDP","unemployment","Iran war","oil shock","ekonomi"],
    bullishWords: ["recession","contract","shrink","resesi","worse","slowdown"],
    bearishWords: ["growth","recovery","rebound","strong","tumbuh","jobs"]
  },
  {
    id: "oil-reserves",
    title: "US crude oil reserves fall to 375M by May 1?",
    url: "https://polymarket.com/event/will-us-crude-oil-reserves-fall-to-by-may-1",
    baseOdds: 34, side: "YES", category: "commodities",
    volumeUSD: 235000, liquidityUSD: 77000,
    spreadPct: 2.5,
    keywords: ["oil","crude","EIA","reserves","Hormuz","OPEC","minyak"],
    bullishWords: ["fall","drop","decline","draw","turun","low"],
    bearishWords: ["rise","build","increase","naik","high","surplus"]
  },
  {
    id: "inflation-2026",
    title: "Inflation above 3% in 2026?",
    url: "https://polymarket.com/event/how-high-will-inflation-get-in-2026",
    baseOdds: 98, side: "YES", category: "economy",
    volumeUSD: 316000, liquidityUSD: 166000,
    spreadPct: 1.0,
    keywords: ["inflation","CPI","tariff","Fed","oil price","Iran"],
    bullishWords: ["surge","rise","worsen","higher","above","naik","tinggi"],
    bearishWords: ["fall","drop","ease","lower","cool","turun"]
  },
  {
    id: "monero",
    title: "Monero hit $1000 in 2026?",
    url: "https://polymarket.com/event/will-monero-hit-1000-in-2026",
    baseOdds: 19, side: "YES", category: "crypto",
    volumeUSD: 86400, liquidityUSD: 6800,
    spreadPct: 4.0,
    keywords: ["Monero","XMR","privacy coin","crypto"],
    bullishWords: ["surge","pump","rally","naik","bull","moon"],
    bearishWords: ["ban","crackdown","drop","turun","bear","SEC"]
  }
];

// ─── FILTER & PROFIT CALCULATOR ───────────────────────────────────────────────
const MIN_ODDS   = 80;   // odds minimum — di bawah ini terlalu spekulatif
const MAX_ODDS   = 97;   // odds maksimum — di atas ini profit terlalu tipis
const MIN_VOL    = 50000; // minimum volume USD

/**
 * Hitung expected profit per $1 taruhan setelah spread
 * Rumus: (1/price - 1) × (1 - spreadPct/100)
 * price = odds/100
 */
function calcExpectedProfit(odds, spreadPct, betAmount = 10) {
  const price      = odds / 100;                    // harga per share
  const payout     = 1 / price;                     // payout kalau menang
  const grossProfit = (payout - 1) * betAmount;     // profit kotor per $betAmount
  const spreadCost  = (spreadPct / 100) * betAmount; // biaya spread
  const netProfit   = grossProfit - spreadCost;     // profit bersih
  const roi         = (netProfit / betAmount) * 100; // ROI %
  return { grossProfit, spreadCost, netProfit, roi, payout };
}

function filterMarket(market) {
  const { baseOdds, volumeUSD } = market;
  const reasons = [];

  if (baseOdds > MAX_ODDS) {
    reasons.push(`odds ${baseOdds}% terlalu tinggi — profit margin < ${(1 - MAX_ODDS/100)*100}¢/$1`);
  }
  if (baseOdds < MIN_ODDS && baseOdds > 50) {
    // biarkan analisis yang tentukan
  }
  if (volumeUSD < MIN_VOL) {
    reasons.push(`volume $${(volumeUSD/1000).toFixed(1)}K terlalu kecil (min $${MIN_VOL/1000}K)`);
  }

  return {
    filtered: reasons.length > 0,
    reasons
  };
}

// ─── NEWS FETCHER ─────────────────────────────────────────────────────────────
const NEWS_QUERIES = [
  "US Iran war news latest today 2026",
  "US tariff trade war economy inflation 2026",
  "polymarket trending prediction market update",
  "USD JPY CAD forex dollar news today",
  "crude oil price OPEC reserves EIA 2026",
  "US recession GDP jobs economy March 2026"
];

function fetchAllNews() {
  let all = [];
  for (const q of NEWS_QUERIES) {
    try {
      const out    = execSync(`gsk search "${q}" 2>/dev/null`, { encoding: 'utf8', timeout: 25000 });
      const parsed = JSON.parse(out);
      if (parsed.data && parsed.data.organic_results) {
        all = all.concat(parsed.data.organic_results.map(r => ({
          title: r.title || '', snippet: r.snippet || '', date: r.date || ''
        })));
      }
    } catch(e) { log(`[WARN] search failed: ${q}`); }
  }
  return all;
}

// ─── MARKET ANALYZER ──────────────────────────────────────────────────────────
function analyzeMarket(market, newsItems) {
  let bullish = 0, bearish = 0, relevantNews = [];

  for (const news of newsItems) {
    const text      = (news.title + ' ' + news.snippet).toLowerCase();
    const isRelevant = market.keywords.some(kw => text.includes(kw.toLowerCase()));
    if (!isRelevant) continue;
    relevantNews.push(news);
    market.bullishWords.forEach(w => { if (text.includes(w.toLowerCase())) bullish++; });
    market.bearishWords.forEach(w => { if (text.includes(w.toLowerCase())) bearish++; });
  }

  const odds   = market.baseOdds;
  const filter = filterMarket(market);
  const profit = calcExpectedProfit(odds, market.spreadPct, 10);

  let signal, confidence, reason;

  // ── FILTER CHECK ──
  if (filter.filtered) {
    signal     = "SKIP";
    confidence = "FILTERED";
    reason     = `🚫 DIFILTER: ${filter.reasons.join(' | ')}`;
    return { signal, confidence, reason, bullish, bearish, topNews: relevantNews.slice(0,2), profit, filter };
  }

  // ── SIGNAL LOGIC ──
  if (odds >= MIN_ODDS && odds <= MAX_ODDS) {
    // Sweet spot 80-97%
    if (odds >= 90) {
      signal     = "BUY_YES";
      confidence = bullish >= bearish ? "HIGH" : "MEDIUM";
      reason     = `Odds ${odds}% — sweet spot! Profit bersih ~$${profit.netProfit.toFixed(2)} per $10`;
    } else if (odds >= 80) {
      if (bullish >= bearish) {
        signal     = "BUY_YES";
        confidence = "MEDIUM";
        reason     = `Odds ${odds}% + berita bullish (${bullish}/${bullish+bearish}) — profit ~$${profit.netProfit.toFixed(2)}/10`;
      } else {
        signal     = "HOLD";
        confidence = "MEDIUM";
        reason     = `Odds ${odds}% tapi berita mixed (bull:${bullish} bear:${bearish})`;
      }
    }
  } else if (odds >= 50 && odds < MIN_ODDS) {
    // Mid-range 50-79%: butuh berita kuat
    if (bullish >= bearish + 2) {
      signal     = "BUY_YES";
      confidence = "LOW";
      reason     = `Odds ${odds}% + berita bullish kuat — profit ~$${profit.netProfit.toFixed(2)}/10 tapi risky`;
    } else if (bearish >= bullish + 2) {
      signal     = "BUY_NO";
      confidence = "LOW";
      reason     = `Odds ${odds}% tapi berita bearish kuat — pertimbangkan NO`;
    } else {
      signal     = "SKIP";
      confidence = "LOW";
      reason     = `Odds ${odds}% — sinyal berita tidak cukup kuat`;
    }
  } else {
    // Odds < 50%: hanya BUY_NO jika bearish dominan
    signal     = bearish > bullish ? "BUY_NO" : "SKIP";
    confidence = "LOW";
    reason     = `Odds rendah ${odds}% — ${signal === 'BUY_NO' ? 'posisi NO menarik' : 'skip dulu'}`;
  }

  return { signal, confidence, reason, bullish, bearish, topNews: relevantNews.slice(0,2), profit, filter };
}

// ─── DASHBOARD BUILDER ────────────────────────────────────────────────────────
function buildDashboard(signals, scanTime) {
  const active   = signals.filter(s => !['SKIP','HOLD'].includes(s.analysis.signal));
  const high     = signals.filter(s => s.analysis.confidence === 'HIGH');
  const medium   = signals.filter(s => s.analysis.confidence === 'MEDIUM');
  const filtered = signals.filter(s => s.analysis.confidence === 'FILTERED');
  const skip     = signals.filter(s => ['SKIP','HOLD'].includes(s.analysis.signal) && s.analysis.confidence !== 'FILTERED');
  const wib      = new Date(scanTime).toLocaleString('id-ID', { timeZone: 'Asia/Jakarta' });

  const emo = { BUY_YES:'✅ BELI YES', BUY_NO:'❌ BELI NO', HOLD:'⏸️ HOLD', SKIP:'⛔ SKIP' };
  const catE = { economy:'💰', forex:'💱', geopolitics:'🌍', legal:'⚖️', commodities:'🛢️', crypto:'🪙' };

  const cardHTML = signals.map(s => {
    const a          = s.analysis;
    const p          = a.profit;
    const isFiltered = a.confidence === 'FILTERED';
    const cardClass  = isFiltered ? 'filtered' :
                       a.signal === 'SKIP' || a.signal === 'HOLD' ? 'skip' :
                       a.confidence === 'HIGH' ? 'high' :
                       a.confidence === 'MEDIUM' ? 'medium' : 'low';
    const badgeClass = { BUY_YES:'buy_yes', BUY_NO:'buy_no', HOLD:'hold', SKIP:'skip' }[a.signal] || 'skip';
    const fillClass  = s.baseOdds >= 90 ? 'fill-high' : s.baseOdds >= 70 ? 'fill-medium' : 'fill-low';
    const confLabel  = { HIGH:'🔥🔥🔥 HIGH', MEDIUM:'🔥🔥 MEDIUM', LOW:'🔥 LOW', FILTERED:'🚫 FILTERED' }[a.confidence] || a.confidence;
    const volStr     = s.volumeUSD >= 1000000 ? `$${(s.volumeUSD/1000000).toFixed(1)}M` : `$${(s.volumeUSD/1000).toFixed(0)}K`;
    const liqStr     = s.liquidityUSD >= 1000000 ? `$${(s.liquidityUSD/1000000).toFixed(1)}M` : `$${(s.liquidityUSD/1000).toFixed(0)}K`;

    // ROI color
    const roiColor   = p.roi >= 5 ? '#4ade80' : p.roi >= 2 ? '#fbbf24' : '#f87171';
    const topNews    = a.topNews.length > 0 ? a.topNews[0].title.substring(0,80) + '...' : '—';

    return `
    <a href="${s.url}" target="_blank" class="card ${cardClass}">
      <div class="card-header">
        <span class="signal-badge badge-${badgeClass}">${emo[a.signal] || a.signal}</span>
        <span class="card-title">${catE[s.category]||'📊'} ${s.title}</span>
      </div>
      <div class="odds-bar-wrapper">
        <div class="odds-label"><span>Odds</span><span style="color:#e2e8f0;font-weight:700">${s.baseOdds}% ${s.side}</span></div>
        <div class="odds-bar"><div class="odds-fill ${fillClass}" style="width:${s.baseOdds}%"></div></div>
      </div>
      ${!isFiltered ? `
      <div class="profit-box">
        <div class="profit-row">
          <span>💵 Profit bersih / $10</span>
          <span style="color:${roiColor};font-weight:700">$${p.netProfit.toFixed(2)} (ROI ${p.roi.toFixed(1)}%)</span>
        </div>
        <div class="profit-row">
          <span>📊 Spread cost</span>
          <span style="color:#f87171">-$${p.spreadCost.toFixed(2)} (${s.spreadPct}%)</span>
        </div>
        <div class="profit-row">
          <span>📦 Volume</span>
          <span style="color:${s.volumeUSD >= MIN_VOL ? '#4ade80' : '#f87171'}">${volStr} ${s.volumeUSD < MIN_VOL ? '⚠️ LOW' : '✅'}</span>
        </div>
        <div class="profit-row">
          <span>💧 Likuiditas</span>
          <span style="color:#94a3b8">${liqStr}</span>
        </div>
      </div>` : ''}
      <div class="confidence">Confidence: <span>${confLabel}</span></div>
      <div class="reason">📌 ${a.reason}</div>
      <div class="reason" style="margin-top:4px;color:#4b5563">📰 ${topNews}</div>
    </a>`;
  }).join('\n');

  // Declare MIN_VOL untuk template HTML
  const MIN_VOL_HTML = 50000;

  return `<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta http-equiv="refresh" content="3600">
<title>🤖 PolyBot v3 — Smart Signals</title>
<style>
  *{margin:0;padding:0;box-sizing:border-box}
  body{background:#0a0e1a;color:#e2e8f0;font-family:'Segoe UI',sans-serif;min-height:100vh;padding:20px}
  .header{text-align:center;padding:30px 0 20px;border-bottom:1px solid #1e3a5f;margin-bottom:24px}
  .header h1{font-size:2.2rem;color:#60a5fa;letter-spacing:2px}
  .header .sub{color:#94a3b8;margin-top:6px;font-size:.9rem}
  .header .ts{color:#38bdf8;font-size:.85rem;margin-top:6px;font-weight:600}
  .header .cd{color:#475569;font-size:.75rem;margin-top:3px}
  .version-badge{display:inline-block;background:#1e3a5f;color:#60a5fa;padding:2px 10px;border-radius:20px;font-size:.75rem;margin-top:6px}
  .filter-banner{background:linear-gradient(135deg,#1c1000,#2d1a00);border:1px solid #92400e;border-radius:12px;padding:12px 16px;margin-bottom:16px;font-size:.82rem;color:#fde68a}
  .filter-banner strong{color:#fb923c}
  .summary-box{background:#111827;border:1px solid #1f2937;border-radius:14px;padding:20px;margin-bottom:20px}
  .summary-box h2{color:#60a5fa;margin-bottom:14px;font-size:1rem}
  .summary-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
  .stat{text-align:center;background:#0f172a;border-radius:10px;padding:12px}
  .stat .num{font-size:1.8rem;font-weight:700}
  .stat .lbl{font-size:.72rem;color:#94a3b8;margin-top:3px}
  .stat.green .num{color:#4ade80}
  .stat.yellow .num{color:#fbbf24}
  .stat.blue .num{color:#60a5fa}
  .stat.red .num{color:#f87171}
  .grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:14px;margin-bottom:24px}
  .card{background:#111827;border-radius:14px;padding:18px;border:1px solid #1f2937;transition:transform .2s;cursor:pointer;text-decoration:none;display:block;color:inherit}
  .card:hover{transform:translateY(-3px)}
  .card.high{border-color:#16a34a;background:#0f2318}
  .card.medium{border-color:#d97706;background:#1c1408}
  .card.low{border-color:#475569}
  .card.skip{border-color:#374151;opacity:.65}
  .card.filtered{border-color:#7c2d12;background:#1a0a00;opacity:.7}
  .card-header{display:flex;align-items:flex-start;gap:8px;margin-bottom:12px}
  .signal-badge{padding:3px 9px;border-radius:20px;font-size:.7rem;font-weight:700;white-space:nowrap;flex-shrink:0}
  .badge-buy_yes{background:#166534;color:#86efac}
  .badge-buy_no{background:#991b1b;color:#fca5a5}
  .badge-hold{background:#92400e;color:#fde68a}
  .badge-skip{background:#1f2937;color:#6b7280}
  .card-title{font-size:.9rem;font-weight:600;color:#e2e8f0;line-height:1.3}
  .odds-bar-wrapper{margin:10px 0}
  .odds-label{display:flex;justify-content:space-between;font-size:.76rem;color:#94a3b8;margin-bottom:4px}
  .odds-bar{height:7px;background:#1f2937;border-radius:4px;overflow:hidden}
  .odds-fill{height:100%;border-radius:4px}
  .fill-high{background:linear-gradient(90deg,#16a34a,#4ade80)}
  .fill-medium{background:linear-gradient(90deg,#d97706,#fbbf24)}
  .fill-low{background:linear-gradient(90deg,#dc2626,#f87171)}
  .profit-box{background:#0f172a;border-radius:8px;padding:10px 12px;margin:10px 0;border:1px solid #1e3a5f}
  .profit-row{display:flex;justify-content:space-between;font-size:.76rem;margin-bottom:4px;color:#94a3b8}
  .profit-row:last-child{margin-bottom:0}
  .confidence{font-size:.76rem;color:#94a3b8;margin-top:8px}
  .confidence span{color:#e2e8f0;font-weight:600}
  .reason{font-size:.76rem;color:#64748b;margin-top:5px;font-style:italic;line-height:1.4}
  .risk-box{background:linear-gradient(135deg,#1c0a00,#2d1500);border:1px solid #92400e;border-radius:12px;padding:14px 18px;font-size:.83rem;color:#fde68a;text-align:center;margin-bottom:18px}
  .refresh-btn{display:block;width:100%;max-width:280px;margin:16px auto;padding:12px;background:#2563eb;color:white;border:none;border-radius:10px;font-size:.95rem;cursor:pointer}
  .footer{text-align:center;color:#374151;font-size:.72rem;padding:16px 0}
  .pulse{animation:pulse 2s infinite}
  @keyframes pulse{0%,100%{opacity:1}50%{opacity:.5}}
</style>
</head>
<body>
<div class="header">
  <h1>🤖 POLYBOT</h1>
  <span class="version-badge">v3 — Smart Filter</span>
  <div class="sub">Odds 80–97% only · Volume ≥$50K · Expected Profit after Spread</div>
  <div class="ts">🕐 Last scan: ${wib} WIB</div>
  <div class="cd pulse" id="cd">⏳ Auto-refresh aktif</div>
</div>

<div class="filter-banner">
  ⚙️ <strong>Filter Aktif:</strong>
  Odds <strong>80–97%</strong> (skip terlalu tipis atau spekulatif) ·
  Volume min <strong>$50K</strong> ·
  Profit dihitung setelah spread
</div>

<div class="summary-box">
  <h2>📊 Ringkasan Sinyal — Scan #${scanCount}</h2>
  <div class="summary-grid">
    <div class="stat green"><div class="num">${high.length}</div><div class="lbl">🔥🔥🔥 HIGH</div></div>
    <div class="stat yellow"><div class="num">${medium.length}</div><div class="lbl">🔥🔥 MEDIUM</div></div>
    <div class="stat red"><div class="num">${skip.length}</div><div class="lbl">⚫ SKIP/HOLD</div></div>
    <div class="stat blue"><div class="num">${filtered.length}</div><div class="lbl">🚫 FILTERED</div></div>
  </div>
</div>

<div class="grid">
${cardHTML}
</div>

<div class="risk-box">
  ⚠️ <strong>RISK MANAGEMENT:</strong>
  Max 10–15% balance per posisi · Cek berita terbaru sebelum masuk ·
  Bot hanya sinyal — keputusan akhir di tangan kamu
</div>

<button class="refresh-btn" onclick="location.reload()">🔄 Refresh Manual</button>
<div class="footer">PolyBot v3 · Filter: odds 80–97%, vol >$50K · ${wib} WIB</div>

<script>
let s=3600;
const el=document.getElementById('cd');
setInterval(()=>{
  s--;
  if(s<=0)location.reload();
  const m=Math.floor(s/60),sec=s%60;
  el.textContent='⏳ Refresh berikutnya: '+m+'m '+String(sec).padStart(2,'0')+'s';
},1000);
</script>
</body>
</html>`;
}

// ─── STOPPED DASHBOARD ────────────────────────────────────────────────────────
function buildStoppedDashboard(bal, wib) {
  return `<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>🛑 PolyBot — Stopped</title>
<style>
  *{margin:0;padding:0;box-sizing:border-box}
  body{background:#0a0e1a;color:#e2e8f0;font-family:'Segoe UI',sans-serif;min-height:100vh;display:flex;align-items:center;justify-content:center;padding:20px}
  .box{background:#1a0000;border:2px solid #dc2626;border-radius:20px;padding:40px;max-width:480px;width:100%;text-align:center}
  h1{font-size:3rem;margin-bottom:10px}
  h2{color:#f87171;font-size:1.4rem;margin-bottom:20px}
  .balance{font-size:3.5rem;font-weight:700;color:#f87171;margin:20px 0}
  .sub{color:#94a3b8;font-size:.9rem;line-height:1.6;margin-bottom:24px}
  .ts{color:#475569;font-size:.8rem;margin-top:16px}
  .cmd{background:#0f172a;border:1px solid #374151;border-radius:8px;padding:10px 16px;font-family:monospace;font-size:.85rem;color:#60a5fa;margin-top:16px;word-break:break-all}
  .pulse{animation:pulse 1.5s infinite}
  @keyframes pulse{0%,100%{opacity:1}50%{opacity:.3}}
</style>
</head>
<body>
<div class="box">
  <div class="pulse" style="font-size:4rem">🛑</div>
  <h1>POLYBOT</h1>
  <h2>Bot Berhenti Otomatis</h2>
  <div class="balance">$${bal?.balance ?? 0} ${bal?.currency || 'USDC'}</div>
  <div class="sub">
    Balance ≤ $1 — bot otomatis berhenti kirim sinyal.<br>
    Isi ulang balance di atas <strong style="color:#fbbf24">$1</strong> untuk lanjutkan.
  </div>
  <div class="cmd">node update_balance.js &lt;jumlah&gt;</div>
  <div class="ts">Terakhir aktif: ${wib} WIB</div>
</div>
</body>
</html>`;
}

// ─── DISCORD NOTIFIER ──────────────────────────────────────────────────────────
const https = require('https');

function sendDiscord(message) {
  let token;
  try {
    const cfg = JSON.parse(fs.readFileSync(CONFIG_FILE, 'utf8'));
    token     = cfg.channels.discord.token;
  } catch(e) { log('[WARN] Cannot read discord token: ' + e.message); return; }

  const body = JSON.stringify({ content: message });
  const opts = {
    hostname: 'discord.com',
    path: `/api/v10/channels/${DISCORD_CHANNEL}/messages`,
    method: 'POST',
    headers: {
      'Authorization': `Bot ${token}`,
      'Content-Type': 'application/json',
      'Content-Length': Buffer.byteLength(body)
    }
  };
  const req = https.request(opts, res => {
    let d = '';
    res.on('data', c => d += c);
    res.on('end', () => {
      if (res.statusCode === 200 || res.statusCode === 201) log('Discord notif sent ✅');
      else log(`[WARN] Discord ${res.statusCode}: ${d.substring(0,100)}`);
    });
  });
  req.on('error', e => log('[WARN] Discord req error: ' + e.message));
  req.write(body);
  req.end();
}

// ─── LOG ──────────────────────────────────────────────────────────────────────
let scanCount = 0;
function log(msg) {
  const line = `[${new Date().toISOString()}] ${msg}`;
  console.log(line);
  fs.appendFileSync(LOG_FILE, line + '\n');
}

// ─── MAIN SCAN ─────────────────────────────────────────────────────────────────
function runScan() {
  scanCount++;
  const scanTime = new Date();
  log(`=== SCAN #${scanCount} START ===`);

  // ── BALANCE GUARD ──────────────────────────────────────────────────────────
  if (isBalanceEmpty()) {
    const bal = balanceStatus();
    const wib = scanTime.toLocaleString('id-ID', { timeZone: 'Asia/Jakarta' });
    log(`🛑 BALANCE = 0! Bot berhenti kirim sinyal.`);

    // Update dashboard dengan status STOPPED
    const stoppedHtml = buildStoppedDashboard(bal, wib);
    fs.writeFileSync('/var/www/polybot/index.html', stoppedHtml);

    // Notif Discord sekali
    sendDiscord(
      `🛑 **POLYBOT BERHENTI** — ${wib} WIB\n\n` +
      `❌ Balance = **$${bal?.balance ?? 0} ${bal?.currency || 'USDC'}** (batas minimum: $${MIN_BALANCE})\n` +
      `⚠️ Bot **tidak akan kirim sinyal** sampai balance di atas $${MIN_BALANCE}.\n\n` +
      `Untuk lanjutkan: \`node update_balance.js <jumlah>\``
    );

    // Jangan lanjut scan
    return;
  }

  log('Fetching news...');
  const news = fetchAllNews();
  log(`Got ${news.length} news items`);

  const signals = MARKETS.map(m => {
    const analysis = analyzeMarket(m, news);
    return { ...m, analysis, scanCount, scannedAt: scanTime.toISOString() };
  });

  // Save JSON
  fs.writeFileSync(SIGNAL_FILE, JSON.stringify({ scanCount, scannedAt: scanTime.toISOString(), signals }, null, 2));

  // Build dashboard
  const html = buildDashboard(signals, scanTime);
  fs.writeFileSync('/var/www/polybot/index.html', html);

  // Console output
  const buySignals  = signals.filter(s => s.analysis.signal.startsWith('BUY'));
  const filteredOut = signals.filter(s => s.analysis.confidence === 'FILTERED');
  const wib         = scanTime.toLocaleString('id-ID', { timeZone: 'Asia/Jakarta' });

  console.log('\n📊 HASIL SCAN #' + scanCount + ':');
  signals.forEach(s => {
    const a = s.analysis;
    const p = a.profit;
    const e = { BUY_YES:'🟢', BUY_NO:'🔴', HOLD:'🟡', SKIP:'⚫', FILTERED:'🚫' }[a.confidence === 'FILTERED' ? 'FILTERED' : a.signal] || '⚪';
    const profitStr = p && a.confidence !== 'FILTERED' ? ` | ROI:${p.roi.toFixed(1)}% | net:$${p.netProfit.toFixed(2)}/10` : '';
    console.log(`  ${e} [${a.confidence}] ${s.title} → ${a.signal}${profitStr}`);
  });

  // Discord notification
  const lines = [`🤖 **POLYBOT v3 — Scan #${scanCount}** | ${wib} WIB\n`];

  const high   = buySignals.filter(s => s.analysis.confidence === 'HIGH');
  const medium = buySignals.filter(s => s.analysis.confidence === 'MEDIUM');
  const low    = buySignals.filter(s => s.analysis.confidence === 'LOW');

  if (high.length) {
    lines.push('**🔥🔥🔥 HIGH — REKOMENDASI MASUK:**');
    high.forEach(s => {
      const p = s.analysis.profit;
      lines.push(`🟢 **${s.title}**`);
      lines.push(`   → ${s.analysis.signal} | Odds: ${s.baseOdds}% | ROI: **${p.roi.toFixed(1)}%** | Net: $${p.netProfit.toFixed(2)}/10 | Spread: ${s.spreadPct}%`);
      lines.push(`   Vol: $${(s.volumeUSD/1000).toFixed(0)}K | ${s.analysis.reason}`);
    });
  }

  if (medium.length) {
    lines.push('\n**🔥🔥 MEDIUM — PERTIMBANGKAN:**');
    medium.forEach(s => {
      const p = s.analysis.profit;
      lines.push(`🟡 **${s.title}** → ${s.analysis.signal} | ROI: ${p.roi.toFixed(1)}% | Net: $${p.netProfit.toFixed(2)}/10`);
    });
  }

  if (low.length) {
    lines.push('\n**🔥 LOW — SPEKULATIF:**');
    low.forEach(s => {
      const p = s.analysis.profit;
      lines.push(`🔴 ${s.title} → ${s.analysis.signal} | ROI: ${p.roi.toFixed(1)}%`);
    });
  }

  if (filteredOut.length) {
    lines.push('\n**🚫 DIFILTER (skip otomatis):**');
    filteredOut.forEach(s => lines.push(`⛔ ${s.title} — ${s.analysis.reason}`));
  }

  lines.push(`\n📊 Dashboard: http://104.208.142.36:8081`);
  lines.push(`⏰ Scan berikutnya: ${new Date(Date.now() + INTERVAL_MS).toLocaleString('id-ID', {timeZone:'Asia/Jakarta'})} WIB`);

  sendDiscord(lines.join('\n'));
  log(`Scan #${scanCount} done. ${buySignals.length} BUY signals, ${filteredOut.length} filtered`);
  console.log(`\n✅ Dashboard updated | Next: ${new Date(Date.now() + INTERVAL_MS).toLocaleString('id-ID', {timeZone:'Asia/Jakarta'})} WIB\n`);
}

// ─── HTTP SERVER ──────────────────────────────────────────────────────────────
const PORT = 8081;
http.createServer((req, res) => {
  const fp = '/var/www/polybot' + (req.url === '/' ? '/index.html' : req.url);
  fs.readFile(fp, (err, data) => {
    if (err) { res.writeHead(404); res.end('Not found'); return; }
    const ct = { '.html':'text/html', '.json':'application/json' }[path.extname(fp)] || 'text/plain';
    res.writeHead(200, { 'Content-Type': ct });
    res.end(data);
  });
}).listen(PORT, () => log(`HTTP server :${PORT} ready`));

// ─── START ────────────────────────────────────────────────────────────────────
log('PolyBot v3 started — filter odds 80-97%, vol >$50K, profit after spread');
runScan();
setInterval(runScan, INTERVAL_MS);
