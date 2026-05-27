#!/usr/bin/env node
/**
 * Update balance PolyBot
 * Usage:
 *   node update_balance.js 100        → set balance $100
 *   node update_balance.js 0          → set balance 0 (bot akan stop)
 *   node update_balance.js +50        → tambah $50 ke balance
 *   node update_balance.js -20        → kurangi $20 dari balance
 *   node update_balance.js status     → lihat balance sekarang
 */

const fs   = require('fs');
const path = require('path');

const BALANCE_FILE = path.join(__dirname, 'balance.json');

function readBalance() {
  try {
    if (!fs.existsSync(BALANCE_FILE)) return { balance: 0, currency: 'USDC', updatedAt: null };
    return JSON.parse(fs.readFileSync(BALANCE_FILE, 'utf8'));
  } catch(e) { return { balance: 0, currency: 'USDC', updatedAt: null }; }
}

function saveBalance(amount) {
  const data = {
    balance: parseFloat(amount.toFixed(2)),
    currency: 'USDC',
    updatedAt: new Date().toISOString(),
    updatedAtWIB: new Date().toLocaleString('id-ID', { timeZone: 'Asia/Jakarta' }) + ' WIB',
    note: 'Update via: node update_balance.js <amount>'
  };
  fs.writeFileSync(BALANCE_FILE, JSON.stringify(data, null, 2));
  return data;
}

const arg = process.argv[2];

if (!arg || arg === 'status') {
  const d = readBalance();
  console.log('\n💰 BALANCE STATUS:');
  console.log(`   Balance  : $${d.balance} ${d.currency}`);
  console.log(`   Updated  : ${d.updatedAtWIB || d.updatedAt || 'belum di-set'}`);
  if (d.balance <= 1) {
    console.log(`   Status   : 🛑 STOP — Balance ≤ $1, bot tidak kirim sinyal`);
  } else {
    console.log(`   Status   : ✅ AKTIF — Bot kirim sinyal normal`);
  }
  console.log();
  process.exit(0);
}

const current = readBalance();
let newBalance;

if (arg.startsWith('+')) {
  const add  = parseFloat(arg.substring(1));
  newBalance = (current.balance || 0) + add;
  console.log(`➕ Tambah $${add} → balance baru: $${newBalance}`);
} else if (arg.startsWith('-')) {
  const sub  = parseFloat(arg.substring(1));
  newBalance = (current.balance || 0) - sub;
  console.log(`➖ Kurangi $${sub} → balance baru: $${newBalance}`);
} else {
  newBalance = parseFloat(arg);
  console.log(`📝 Set balance: $${newBalance}`);
}

if (isNaN(newBalance)) {
  console.error('❌ Input tidak valid. Contoh: node update_balance.js 100');
  process.exit(1);
}

if (newBalance < 0) newBalance = 0;

const saved = saveBalance(newBalance);
console.log(`\n✅ Balance disimpan:`);
console.log(`   $${saved.balance} ${saved.currency}`);
console.log(`   Updated: ${saved.updatedAtWIB}`);

if (newBalance <= 1) {
  console.log(`\n🛑 Balance ≤ $1 → Bot akan STOP kirim sinyal otomatis`);
} else {
  console.log(`\n✅ Bot AKTIF — akan lanjut kirim sinyal`);
}
