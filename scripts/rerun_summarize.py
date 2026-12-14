#!/usr/bin/env python3
"""Sum the per-call proxy logs of the SPELL re-run into results/rerun_summary.json (--status done|aborted|running|stopped)."""
import argparse, json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
ap = argparse.ArgumentParser()
ap.add_argument("--status", default="done")
a = ap.parse_args()
TASKS = {"gpt2-codegolf": "rerun-a", "super-benchmark-upet": "rerun-b"}
out = {"status": a.status, "config": "tb 0.2.18, terminal-bench-core==0.1.1, Spell v0.1.0, GPT-5.4 medium, budget=5.0, agent timeout 3600 s, "
       "tokens from a host-side logging proxy (scripts/usage_proxy.py, one fsync'd JSON line per API call)", "tasks": {}}
total_cost = 0.0
for task, rid in TASKS.items():
    rows = [json.loads(l) for l in (root / "logs" / "rerun" / f"usage_{task}.jsonl").read_text().splitlines() if l.strip()]
    ok = [r for r in rows if "input_tokens" in r]
    inp = sum(r["input_tokens"] for r in ok); cached = sum(r["cached_input_tokens"] for r in ok)
    o = sum(r["output_tokens"] for r in ok); reas = sum(r["reasoning_tokens"] for r in ok)
    cost = sum(r["cost_usd"] for r in ok)
    total_cost += cost
    rec = {}
    rp = root / "results" / "raw" / f"{rid}_spell.jsonl"
    if rp.exists():
        rec = json.loads(rp.read_text().splitlines()[0])
    if rec.get("correct") is True or rec.get("status") == "resolved" and rec.get("error_type") is None and rec.get("correct"):
        outcome, resolved = "resolved", True
    elif rec.get("error_type") == "timeout":
        outcome, resolved = "timeout (3600 s)", False
    elif rec.get("error_type"):
        outcome, resolved = "error: " + str(rec["error_type"]), False
    elif rec:
        outcome, resolved = "unresolved", False
    else:
        outcome, resolved = a.status, None
    spell_rep = None
    if rec.get("uncached_input_tokens") is not None:
        spell_rep = sum(int(rec.get(k) or 0) for k in ("uncached_input_tokens", "cached_input_tokens", "cache_write_input_tokens", "visible_output_tokens", "reasoning_output_tokens"))
    out["tasks"][task] = {
        "tokens": inp + o, "uncached_input_tokens": inp - cached, "cached_input_tokens": cached, "output_tokens": o, "reasoning_tokens": reas,
        "cost_usd": round(cost, 4), "api_calls": len(rows), "api_errors": len(rows) - len(ok),
        "outcome": outcome, "resolved": resolved,
        "spell_self_reported_tokens": spell_rep,
        "wall_s": round(rec["latency_ms"] / 1000) if rec.get("latency_ms") else None,
    }
out["total_spend_usd"] = round(total_cost, 4)
(root / "results").mkdir(exist_ok=True)
(root / "results" / "rerun_summary.json").write_text(json.dumps(out, indent=2))
print(json.dumps(out, indent=2))
