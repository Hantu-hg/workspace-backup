import json

with open('./volume_anomalies.jsonl') as f:
    lines = f.readlines()

anomalies = [json.loads(l) for l in lines if l.strip()]

high_spike = sorted(anomalies, key=lambda x: float(x.get('spike_ratio', x.get('ratio', 0))), reverse=True)[:10]
print('=== Top 10 Highest Volume Spike Anomalies ===')
for a in high_spike:
    market = str(a.get('market_question', a.get('question', '?')))[:70]
    spike = a.get('spike_ratio', a.get('ratio', '?'))
    ts = a.get('timestamp', a.get('collected_at', '?'))
    print('Market: ' + market)
    print('  Spike: ' + str(spike) + 'x | Time: ' + str(ts))
    print()