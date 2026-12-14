#!/usr/bin/env python3
"""Build the open artifact: one row per (task, agent) with token breakdown, cost, outcome flags.

usage: make_per_task_dataset.py OUTDIR
Sources: results/raw/main_{spell,codex}.jsonl (preregistered run), logs/rerun/usage_<task>.jsonl + results/rerun_summary.json
(re-run of the 2 SPELL timeouts, per-call proxy log), subset.json (difficulty/category), results/per_task.csv.
Adds, for the 2 re-run SPELL tasks, extra rows with run=rerun (the main-run rows keep their recorded 0 tokens).
"""
import csv, json, sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
INFRA = {"parse_error", "unknown_agent_error"}

meta = {t["task_id"]: t for t in json.loads((root / "subset.json").read_text())["tasks"]}
per = {r["task_id"]: r for r in csv.DictReader((root / "results" / "per_task.csv").open())}
rows = []

def tot(d):
    return sum(int(d.get(k) or 0) for k in ("uncached_input_tokens", "cached_input_tokens", "cache_write_input_tokens", "visible_output_tokens", "reasoning_output_tokens"))

for agent in ("spell", "codex"):
    for l in (root / "results" / "raw" / f"main_{agent}.jsonl").read_text().splitlines():
        d = json.loads(l); t = d["item_id"]; p = per[t]
        err = p[f"{agent}_error"]
        rows.append({
            "task_id": t, "agent": "SPELL" if agent == "spell" else "Codex CLI", "run": "main",
            "difficulty": meta[t]["difficulty"], "category": meta[t]["category"],
            "uncached_input_tokens": d.get("uncached_input_tokens"), "cached_input_tokens": d.get("cached_input_tokens"),
            "visible_output_tokens": d.get("visible_output_tokens"), "reasoning_output_tokens": d.get("reasoning_output_tokens"),
            "total_tokens": int(p[f"{agent}_tokens"]), "cost_usd": float(p[f"{agent}_cost_usd"] or 0),
            "resolved": p[f"{agent}_resolved"] == "1", "timeout": err == "timeout",
            "infra_failure": err in INFRA, "status": p[f"{agent}_status"], "error": err,
            "tokens_from_rerun": False,
        })

rr = json.loads((root / "results" / "rerun_summary.json").read_text())
for t, v in rr["tasks"].items():
    rows.append({
        "task_id": t, "agent": "SPELL", "run": "rerun",
        "difficulty": meta[t]["difficulty"], "category": meta[t]["category"],
        "uncached_input_tokens": v["uncached_input_tokens"], "cached_input_tokens": v["cached_input_tokens"],
        "visible_output_tokens": v["output_tokens"] - v["reasoning_tokens"], "reasoning_output_tokens": v["reasoning_tokens"],
        "total_tokens": v["tokens"], "cost_usd": v["cost_usd"],
        "resolved": bool(v["resolved"]), "timeout": "timeout" in v["outcome"], "infra_failure": False,
        "status": v["outcome"], "error": "", "tokens_from_rerun": True,
    })
rows.sort(key=lambda r: (r["task_id"], r["agent"], r["run"]))
cols = list(rows[0])
with (out / "per_task_agent.csv").open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
try:
    import pandas as pd
    df = pd.DataFrame(rows, columns=cols)
    for c in ("uncached_input_tokens", "cached_input_tokens", "visible_output_tokens", "reasoning_output_tokens"):
        df[c] = df[c].astype("Int64")
    df.to_parquet(out / "per_task_agent.parquet", index=False)
except ImportError:
    print("pyarrow not available: parquet skipped, csv written")
print(len(rows), "rows ->", out)
