#!/usr/bin/env python3
"""Live progress + spend for a run: python3 scripts/progress.py [run_id=main] [--budget 55]"""
import glob, json, sys
from pathlib import Path
root = Path(__file__).resolve().parents[1]
run = next((a for a in sys.argv[1:] if not a.startswith("--")), "main")
budget = float(sys.argv[sys.argv.index("--budget") + 1]) if "--budget" in sys.argv else 55.0
total_n = len((root / "subset.txt").read_text().split())
tot = 0.0
out = {}
for cond in ("spell", "codex"):
    done, res, cost, toks = 0, 0, 0.0, 0
    for rj in glob.glob(str(root / ("results/tb_runs/%s-%s/*/*/results.json" % (run, cond)))):
        d = json.loads(Path(rj).read_text())
        done += 1
        res += bool(d.get("is_resolved"))
        a = Path(rj).parent / "agent-logs" / "result.json"
        if a.exists():
            r = json.loads(a.read_text())
            cost += r.get("cost_usd") or 0
            toks += (r.get("total_input_tokens") or 0) + (r.get("total_output_tokens") or 0)
    out[cond] = (done, res, cost, toks)
    tot += cost
for c, (d, r, co, t) in out.items():
    print("%-6s done %d/%d  resolved %d  cost $%.2f  tokens %.2fM" % (c, d, total_n, r, co, t / 1e6))
print("total spend so far $%.2f" % tot)
n_done = sum(v[0] for v in out.values())
if n_done:
    proj = tot / n_done * 2 * total_n
    print("projected total $%.2f (budget $%.0f) %s" % (proj, budget, "ABORT" if proj > budget else "ok"))
