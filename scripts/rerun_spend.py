import glob, json
t = 0.0
for f in glob.glob("logs/rerun/usage_*.jsonl"):
    for l in open(f):
        try:
            t += json.loads(l).get("cost_usd", 0)
        except Exception:
            pass
print(round(t, 4))
