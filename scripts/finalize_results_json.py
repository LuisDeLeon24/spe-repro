#!/usr/bin/env python3
"""Augment results.json (written by make_results_json.py, preregistered keys untouched) with the data the Space reads.

Adds: paper, agents, rule, ratio_range, deviations, and (if results/rerun_summary.json exists) a separate 'rerun' block.
Nothing here changes the preregistered keys (measured, verdict, sign_test_p, ...).
"""
import csv, json, subprocess, sys
from math import comb
from pathlib import Path

root = Path(__file__).resolve().parents[1]
subprocess.run([sys.executable, str(root / "scripts" / "make_results_json.py")], check=True, stdout=subprocess.DEVNULL)
out = json.loads((root / "results.json").read_text())
s = json.loads((root / "results" / "summary.json").read_text())
rows = list(csv.DictReader((root / "results" / "per_task.csv").open()))
n = s["subset_n"]

out["paper"] = {"n": s["paper"]["n"], "spell": s["paper"]["spell"], "codex": s["paper"]["codex"],
                "token_ratio": round(s["paper_token_ratio"], 2)}
out["rule"] = {
    "min_token_ratio": 3.0, "alpha": 0.05,
    "text": ("FALSIFIED if SPELL does not use at least 3x fewer total tokens than Codex CLI, or solves significantly "
             "fewer tasks (exact two-sided paired sign test, p < 0.05). Otherwise VERIFIED (low power at N=30). "
             "INCONCLUSIVE only if fewer than 15 paired tasks or zero tokens on a side (scripts/analyze.py)."),
}
out["agents"] = {
    "codex": {"label": "Codex CLI", "resolved": s["codex"]["resolved"], "n": n, "tokens": s["codex"]["tokens"], "cost_usd": s["codex"]["cost_usd"]},
    "spell_preregistered": {"label": "SPELL (preregistered)", "resolved": s["spell"]["resolved"], "n": n,
                             "tokens": s["spell"]["tokens"], "cost_usd": s["spell"]["cost_usd"]},
}

timeouts = [r for r in rows if r["spell_error"] == "timeout"]
infra = [r for r in rows if r["spell_error"] and r["spell_error"] != "timeout" and r["codex_error"] and r["codex_error"] != "timeout"]
low = None
if timeouts:
    # worst case before the re-run: each timed-out SPELL task used as many tokens as Codex did on it
    extra = sum(int(r["codex_tokens"]) for r in timeouts)
    low = s["codex"]["tokens"] / (s["spell"]["tokens"] + extra)
out["ratio_range"] = {"low": round(low, 2) if low else None, "high": out["measured"],
                      "low_label": "worst case: timed-out SPELL tasks used as many tokens as Codex on the same tasks",
                      "high_label": "preregistered: timed-out SPELL tasks counted as 0 tokens (upper bound)"}
out["deviations"] = [
    f"{n} of {s['population_n']} tasks (seeded, difficulty-stratified subset)",
    "1 trial per task (no repeats), GPT-5.4 medium effort for both agents",
    f"{len(infra)} infrastructure failures counted as unresolved for both agents: " + ", ".join(r["task_id"] for r in infra),
    f"{len(timeouts)} SPELL agent timeouts (3600 s) whose token usage was lost by the harness and recorded as 0: " + ", ".join(r["task_id"] for r in timeouts),
    "Spell pinned to v0.1.0 (later releases are incompatible with the pinned harness commit)",
]

rp = root / "results" / "rerun_summary.json"
if rp.exists():
    rr = json.loads(rp.read_text())
    add = sum(t["tokens"] for t in rr["tasks"].values())
    tok = s["spell"]["tokens"] + add
    ratio = s["codex"]["tokens"] / tok
    p = s["paired"]["sign_test_p_two_sided"]
    if ratio < 3.0:
        verdict = "FALSIFIED"
    elif s["paired"]["codex_only"] > s["paired"]["spell_only"] and p < 0.05:
        verdict = "FALSIFIED"
    else:
        verdict = "VERIFIED"
    rr["recalculated"] = {
        "spell_tokens": tok, "codex_tokens": s["codex"]["tokens"], "token_ratio": round(ratio, 2),
        "spell_cost_usd": round(s["spell"]["cost_usd"] + sum(t["cost_usd"] for t in rr["tasks"].values()), 2),
        "sign_test_p": p, "resolved_spell": s["spell"]["resolved"], "resolved_codex": s["codex"]["resolved"],
        "verdict": verdict,
        "note": "Replaces the 0 tokens of the 2 timed-out SPELL tasks with the measured re-run tokens; the resolved column "
                "(and therefore the sign test) stays from the original run. The preregistered verdict above is unchanged.",
    }
    n_to = sum(1 for t in rr["tasks"].values() if "timeout" in t["outcome"])
    rr["caveats"] = [
        "SPELL is not deterministic: the re-run is a new execution, not the original one. "
        + ("Both tasks finished on their own this time (no 3600 s timeout), so " if n_to == 0 else "")
        + "these tokens need not equal what the original timed-out runs consumed (those ran the full 3600 s).",
        "The 2.13x worst case (timed-out tasks cost SPELL as much as Codex) still bounds the original runs; the recalculated ratio uses the re-run tokens.",
        "1 re-run per task; N=30 subset; the resolved column and sign test are unchanged from the original run.",
        "Calls that failed upstream (HTTP 599 from the proxy after 270 s) carry no usage and are not counted: " + str(sum(t["api_errors"] for t in rr["tasks"].values())) + " such calls.",
    ]
    out["rerun"] = rr
    out["agents"]["spell_recalculated"] = {"label": "SPELL (recalculated)", "resolved": s["spell"]["resolved"], "n": n,
                                          "tokens": tok, "cost_usd": rr["recalculated"]["spell_cost_usd"]}
    out["ratio_range"].update(recalculated=round(ratio, 2))
(root / "results.json").write_text(json.dumps(out, indent=2))
print("results.json updated; keys:", ", ".join(out))
