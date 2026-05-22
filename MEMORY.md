
## Polymarket Data Insights (2026-05-08 06:02 WIB)

### Whale Trades Besar
- **BUY Yes @ 0.04991 | $1,034** — "Will next PM of Hungary be István Kapitány?" (market_id: 567564) — taruhan spekulatif besar di pasar low-probability
- **BUY Yes @ 0.999 | $1,028** — "Will Bitcoin hit $150k by June 30, 2026?" (market_id: 573655) — beli YES di harga hampir 1 (near-certain bet)

### Volume Anomalies Terbesar (spike_ratio tertinggi ~30x)
- **US x Iran peace deal by May 8** — vol24h $640k, yes_price=0.0335 (STRONG_INTEREST) — lonjakan volume besar di deadline sangat dekat
- **US x Iran peace deal by May 13** — vol24h $195k, yes=0.155 — spread volume di beberapa tanggal deadline
- **US x Iran peace deal by May 11** — vol24h $90k, yes=0.105
- **Bitcoin $150k by June 30** — vol24h $5.8M, spike=11x, total $15.7M — market terbesar aktif
- **Hungary PM István Kapitány** — vol24h $3.7M, spike=5.5x — aktivitas tinggi di pasar politik
- **RC Strasbourg Alsace win May 7** — vol24h $3.9M, spike=30x, yes=0.0005 — anomali ekstrem, kemungkinan pasar sudah resolve NO

### Tema Besar
- **US-Iran deal** sedang menjadi fokus utama pasar Polymarket (multiple deadline markets aktif semua)
- **Bitcoin price markets** tetap volume tertinggi
- **Pasar olahraga** (baseball, esports) banyak spike 30x tapi volume relatif kecil

### File Stats
- whale_trades.jsonl: 2,227 rows (0.63MB)
- volume_anomalies.jsonl: 6,659 rows (1.76MB)
- market_activity.jsonl: 1,320 rows (0.29MB)

## Mega Data Collector Run - 2026-05-15 10:02 UTC

### Summary
- New records collected: 124
- Total files: 9.62 MB new data
- Duration: normal run

### Whale Trades (6 new)
- Recent batch: BUY on outcome Down, size ~$461
- Markets: Gina Raimondo 2028 Dem nomination, Elon Musk tweet count (100-119), Strait of Hormuz
- All recent trades by same trader (0xbe5776...), BUY side, same tx_hash pattern
- Note: `amount_usd` not populated in schema, actual USD = size × price

### Volume Anomalies (48 new)
Top spikes detected:
1. **SF Giants vs. Dodgers** - 29.1x spike ratio, $186K in 24h (STRONG_INTEREST)
2. **Pistons vs. Cavaliers** - 27.0x spike ratio, $203K in 24h (STRONG_INTEREST)
3. **Greece x Turkey military** - 5.7x spike ratio, $201K in 24h (STRONG_INTEREST) at low price 0.0425

### Collection Stats
- orderbook: 40 records | whale_trades: 6 | anomalies: 48 | activity: 30
- orderbook_data.jsonl: 1.88MB (5340 rows)
- whale_trades.jsonl: 2.01MB (7152 rows)
- volume_anomalies.jsonl: 4.86MB (18477 rows)
- market_activity.jsonl: 0.87MB (4019 rows)
