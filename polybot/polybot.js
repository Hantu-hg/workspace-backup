#!/usr/bin/env node
/**
 * POLYBOT - Smart Polymarket Signal Bot
 * Scans news → analyzes → outputs trading signals for Polymarket
 */

const { execSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const LOG_FILE = path.join(__dirname, 'signals.log');
const SIGNAL_FILE = path.join(__dirname, 'latest_signals.json');

// ─── MARKET DATABASE ─────────────────────────────────────────────────────────
const MARKETS = [
  {
    id: "inflation-2026",
    title: "Inflation above 3% in 2026?",
    url: "https://polymarket.com/event/how-high-will-inflation-get-in-2026",
    currentOdds: 98,
    side: "YES",
    keywords: ["inflation", "CPI", "tariff", "tarif", "harga", "Fed", "Federal Reserve", "Iran war", "oil price"],
    signal: null,
    category: "economy"
  },
  {
    id: "usd-cad-2026",
    title: "USD/CAD hit ↑1.39 in 2026?",
    url: "https://polymarket.com/event/will-usdcad-hit-in-2026",
    currentOdds: 95,
    side: "YES",
    keywords: ["USD", "CAD", "Canada", "tariff", "Trump", "dollar", "dolar"],
    signal: null,
    category: "forex"
  },
  {
    id: "us-recession-2026",
    title: "US Recession by end 2026?",
    url: "https://polymarket.com/event/us-recession-by-end-of-2026",
    currentOdds: 36,
    side: "YES",
    keywords: ["recession", "resesi", "GDP", "unemployment", "Iran war", "oil shock", "ekonomi"],
    signal: null,
    category: "economy"
  },
  {
    id: "scotus-sports-2026",
    title: "SCOTUS accepts sports event contract case by July 31?",
    url: "https://polymarket.com/event/scotus-accepts-sports-event-contract-case-by-july-31-2026",
    currentOdds: 86,
    side: "YES",
    keywords: ["SCOTUS", "Supreme Court", "sports betting", "prediction market", "MIAXdx"],
    signal: null,
    category: "legal"
  },
  {
    id: "usdjpy-2026",
    title: "USD/JPY hit ↑165 in 2026?",
    url: "https://polymarket.com/event/will-usdjpy-hit-in-2026-479",
    currentOdds: 56,
    side: "YES",
    keywords: ["USD", "JPY", "yen", "Japan", "BoJ", "Bank of Japan", "dollar", "dolar"],
    signal: null,
    category: "forex"
  },
  {
    id: "board-of-peace",
    title: "Which countries join Board of Peace by Mar 31?",
    url: "https://polymarket.com/event/which-countries-will-join-the-board-of-peace-by-march-31",
    currentOdds: 100,
    side: "Israel",
    keywords: ["Board of Peace", "Gaza", "ceasefire", "gencatan senjata", "Israel", "Palestine", "Trump peace"],
    signal: null,
    category: "geopolitics"
  },
  {
    id: "oil-reserves",
    title: "US crude oil reserves fall to 375M by May 1?",
    url: "https://polymarket.com/event/will-us-crude-oil-reserves-fall-to-by-may-1",
    currentOdds: 34,
    side: "YES",
    keywords: ["oil", "minyak", "crude", "EIA", "reserves", "cadangan", "Strait of Hormuz", "OPEC"],
    signal: null,
    category: "commodities"
  },
  {
    id: "monero-1000",
    title: "Will Monero hit $1000 in 2026?",
    url: "https://polymarket.com/event/will-monero-hit-1000-in-2026",
    currentOdds: 19,
    side: "YES",
    keywords: ["Monero", "XMR", "crypto", "privacy coin", "darknet", "SEC"],
    signal: null,
    category: "crypto"
  }
];

// ─── NEWS SCANNER ─────────────────────────────────────────────────────────────
function fetchNews(topic) {
  try {
    const result = execSync(`gsk search "${topic} latest news March 2026" 2>/dev/null`, {
      encoding: 'utf8',
      timeout: 30000
    });
    const parsed = JSON.parse(result);
    if (parsed.data && parsed.data.organic_results) {
      return parsed.data.organic_results.map(r => ({
        title: r.title || '',
        snippet: r.snippet || '',
        date: r.date || ''
      }));
    }
  } catch (e) {}
  return [];
}

// ─── SIGNAL ANALYZER ─────────────────────────────────────────────────────────
function analyzeMarket(market, newsItems) {
  let bullishSignals = 0;
  let bearishSignals = 0;
  let relevantNews = [];

  // Check news for keywords
  for (const news of newsItems) {
    const text = (news.title + ' ' + news.snippet).toLowerCase();
    let isRelevant = false;

    for (const kw of market.keywords) {
      if (text.includes(kw.toLowerCase())) {
        isRelevant = true;
        break;
      }
    }

    if (isRelevant) {
      relevantNews.push(news);

      // Simple sentiment: positive words = bullish for YES
      const bullishWords = ['surge', 'rise', 'increase', 'high', 'confirm', 'approve', 'accept', 'join', 'naik', 'tinggi'];
      const bearishWords = ['fall', 'drop', 'decline', 'reject', 'deny', 'ceasefire', 'peace deal', 'turun', 'rendah'];

      for (const w of bullishWords) {
        if (text.includes(w)) bullishSignals++;
      }
      for (const w of bearishWords) {
        if (text.includes(w)) bearishSignals++;
      }
    }
  }

  // Determine signal
  let signal, confidence, reason;
  const odds = market.currentOdds;

  if (odds >= 85) {
    signal = "BUY_YES";
    confidence = "HIGH";
    reason = `Odds sangat tinggi (${odds}%) - news support kuat`;
  } else if (odds >= 60) {
    if (bullishSignals > bearishSignals) {
      signal = "BUY_YES";
      confidence = "MEDIUM";
      reason = `Odds ${odds}% + ${bullishSignals} bullish signals dari berita`;
    } else {
      signal = "HOLD";
      confidence = "LOW";
      reason = `Odds ${odds}% tapi sinyal berita mixed`;
    }
  } else if (odds >= 40) {
    if (bullishSignals > bearishSignals + 2) {
      signal = "BUY_YES";
      confidence = "LOW";
      reason = `Odds rendah (${odds}%) tapi berita bullish kuat`;
    } else {
      signal = "SKIP";
      confidence = "LOW";
      reason = `Odds ${odds}% - risiko terlalu tinggi`;
    }
  } else {
    signal = "BUY_NO";
    confidence = bullishSignals < bearishSignals ? "MEDIUM" : "LOW";
    reason = `Odds rendah (${odds}%) - pertimbangkan posisi NO`;
  }

  return {
    signal,
    confidence,
    reason,
    relevantNewsCount: relevantNews.length,
    topNews: relevantNews.slice(0, 2)
  };
}

// ─── EMOJI HELPERS ────────────────────────────────────────────────────────────
function signalEmoji(signal) {
  const map = { BUY_YES: '🟢', BUY_NO: '🔴', HOLD: '🟡', SKIP: '⚫' };
  return map[signal] || '⚪';
}

function confidenceEmoji(conf) {
  const map = { HIGH: '🔥🔥🔥', MEDIUM: '🔥🔥', LOW: '🔥' };
  return map[conf] || '❓';
}

function categoryEmoji(cat) {
  const map = {
    economy: '💰', forex: '💱', geopolitics: '🌍',
    legal: '⚖️', commodities: '🛢️', crypto: '🪙'
  };
  return map[cat] || '📊';
}

// ─── MAIN RUNNER ──────────────────────────────────────────────────────────────
async function runPolybot() {
  const timestamp = new Date().toISOString();
  console.log(`\n${'═'.repeat(60)}`);
  console.log(`🤖 POLYBOT SIGNAL SCANNER — ${new Date().toLocaleString('id-ID', { timeZone: 'Asia/Jakarta' })} WIB`);
  console.log(`${'═'.repeat(60)}\n`);

  // Fetch global news once
  console.log('📰 Scanning berita global...');
  const globalNews = fetchNews("geopolitics economy Iran war US tariff crypto March 2026");
  console.log(`   → ${globalNews.length} artikel ditemukan\n`);

  const results = [];

  // Analyze each market
  for (const market of MARKETS) {
    const analysis = analyzeMarket(market, globalNews);
    market.signal = analysis;

    results.push({
      ...market,
      analysisTime: timestamp
    });

    const emoji = signalEmoji(analysis.signal);
    const conf = confidenceEmoji(analysis.confidence);

    console.log(`${emoji} ${categoryEmoji(market.category)} ${market.title}`);
    console.log(`   Signal  : ${analysis.signal} ${conf}`);
    console.log(`   Odds    : ${market.currentOdds}% (${market.side})`);
    console.log(`   Alasan  : ${analysis.reason}`);
    if (analysis.topNews.length > 0) {
      console.log(`   Berita  : "${analysis.topNews[0].title.substring(0, 70)}..."`);
    }
    console.log();
  }

  // Summary
  const buys = results.filter(r => r.signal.signal.startsWith('BUY'));
  const highConf = buys.filter(r => r.signal.confidence === 'HIGH');
  const medConf = buys.filter(r => r.signal.confidence === 'MEDIUM');

  console.log('═'.repeat(60));
  console.log('📊 RINGKASAN SINYAL');
  console.log('═'.repeat(60));
  console.log(`🔥🔥🔥 HIGH CONFIDENCE (${highConf.length} market):`);
  highConf.forEach(m => console.log(`   → ${m.title} [${m.signal.signal}]`));
  console.log(`\n🔥🔥 MEDIUM CONFIDENCE (${medConf.length} market):`);
  medConf.forEach(m => console.log(`   → ${m.title} [${m.signal.signal}]`));
  console.log('\n⚠️  Risk management: max 10-15% balance per posisi!');
  console.log('═'.repeat(60));

  // Save results
  fs.writeFileSync(SIGNAL_FILE, JSON.stringify({ timestamp, signals: results }, null, 2));

  // Append to log
  const logEntry = `[${timestamp}] Scan complete. ${buys.length} BUY signals (${highConf.length} HIGH)\n`;
  fs.appendFileSync(LOG_FILE, logEntry);

  console.log(`\n✅ Hasil disimpan ke: ${SIGNAL_FILE}`);
  return results;
}

// Run
runPolybot().catch(console.error);
