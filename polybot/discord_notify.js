#!/usr/bin/env node
/**
 * Discord Notifier — kirim sinyal PolyBot ke Discord #general
 */

const https   = require('https');
const fs      = require('fs');
const path    = require('path');

const DIR          = __dirname;
const PENDING_FILE = path.join(DIR, '.discord_notif_pending.txt');
const CHANNEL_ID   = '1487167221053657175';
const CONFIG_FILE  = '/home/work/.openclaw/openclaw.json';

if (!fs.existsSync(PENDING_FILE)) {
  process.exit(0);
}

const message = fs.readFileSync(PENDING_FILE, 'utf8').trim();
if (!message) process.exit(0);

// Read token from openclaw config
let token;
try {
  const cfg = JSON.parse(fs.readFileSync(CONFIG_FILE, 'utf8'));
  token = cfg.channels.discord.token;
} catch(e) {
  console.error('[discord_notify] Cannot read token:', e.message);
  process.exit(1);
}

// Send via Discord REST API
const body = JSON.stringify({ content: message });
const opts = {
  hostname: 'discord.com',
  path: `/api/v10/channels/${CHANNEL_ID}/messages`,
  method: 'POST',
  headers: {
    'Authorization': `Bot ${token}`,
    'Content-Type': 'application/json',
    'Content-Length': Buffer.byteLength(body)
  }
};

const req = https.request(opts, res => {
  let data = '';
  res.on('data', c => data += c);
  res.on('end', () => {
    if (res.statusCode === 200 || res.statusCode === 201) {
      console.log('[discord_notify] ✅ Sent!');
      try { fs.unlinkSync(PENDING_FILE); } catch(e) {}
    } else {
      console.error(`[discord_notify] Error ${res.statusCode}: ${data}`);
    }
  });
});
req.on('error', e => console.error('[discord_notify] Request error:', e.message));
req.write(body);
req.end();
