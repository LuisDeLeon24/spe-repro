#!/usr/bin/env python3
"""Paired SPELL vs Codex CLI analysis + verdict for arXiv 2605.06898 Table 6 (medium effort).

Falsification rule (hackathon claim card): FALSIFIED if SPELL does not use at least
3x fewer total tokens than Codex CLI, or if SPELL solves significantly fewer tasks
(exact two-sided paired sign test on decisive pairs, p<0.05). Total tokens =
uncached + cached + cache-write input + visible + reasoning output (paper App. C.6).
"""
import argparse, csv, json
from math import comb
from pathlib import Path

PAPER = {"n": 80, "spell": {"resolved": 36, "cost": 25.72, "tokens": 6.96e6},
         "codex": {"resolved": 39, "cost": 46.96, "tokens": 51.14e6}}
TOKEN_FIELDS = ["uncached_input_tokens", "cached_input_tokens", "cache_write_input_tokens",
                "visible_output_tokens", "reasoning_output_tokens"]

def sign_test(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, p)

def load(path):
    recs = {}
    for line in Path(path).read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            recs[r["item_id"]] = r
    return recs

def tok(r):
    return sum((r.get(f) or 0) for f in TOKEN_FIELDS)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spell", required=True)
    ap.add_argument("--codex", required=True)
    ap.add_argument("--tasks-file", required=True)
    ap.add_argument("--out-dir", default="results")
    ap.add_argument("--min-tasks", type=int, default=15)
    a = ap.parse_args()
    tasks = [t for t in Path(a.tasks_file).read_text().split() if t]
    S, C = load(a.spell), load(a.codex)
    rows, both, spell_only, codex_only, neither = [], 0, 0, 0, 0
    missing = []
    for t in tasks:
        s, c = S.get(t), C.get(t)
        if s is None or c is None:
            missing.append(t)
            continue
        sp, cp = bool(s.get("correct")), bool(c.get("correct"))
        both += sp and cp; spell_only += sp and not cp; codex_only += cp and not sp; neither += not sp and not cp
        rows.append({"task_id": t,
                     "spell_resolved": int(sp), "codex_resolved": int(cp),
                     "spell_tokens": tok(s), "codex_tokens": tok(c),
                     "spell_cost_usd": round(s.get("cost_usd") or 0, 4), "codex_cost_usd": round(c.get("cost_usd") or 0, 4),
                     "spell_status": s.get("status"), "codex_status": c.get("status"),
                     "spell_error": s.get("error_type"), "codex_error": c.get("error_type")})
    n = len(rows)
    agg = lambda k: sum(r[k] for r in rows)
    st, ct = agg("spell_tokens"), agg("codex_tokens")
    sc, cc = agg("spell_cost_usd"), agg("codex_cost_usd")
    sr, cr = agg("spell_resolved"), agg("codex_resolved")
    ratio = (ct / st) if st else None
    p = sign_test(spell_only, codex_only)
    spell_err = sum(1 for r in rows if r["spell_error"]); codex_err = sum(1 for r in rows if r["codex_error"])
    reasons = []
    if n < a.min_tasks or st == 0 or ct == 0:
        verdict = "INCONCLUSIVE"; reasons.append(f"only {n} paired tasks with usage (min {a.min_tasks}) or zero token totals")
    elif ratio < 3:
        verdict = "FALSIFIED"; reasons.append(f"token ratio Codex/SPELL = {ratio:.2f}x < 3x")
    elif codex_only > spell_only and p < 0.05:
        verdict = "FALSIFIED"; reasons.append(f"SPELL solves significantly fewer tasks (sign test p={p:.3g})")
    else:
        verdict = "VERIFIED"
        reasons.append(f"token ratio {ratio:.2f}x >= 3x and no significant accuracy loss (p={p:.3g})")
        reasons.append(f"caveat: N={n} (reduced subset); the sign test has low power, so 'not significantly fewer' is weak evidence")
    summary = {
        "claim_id": "2605.06898/table-6", "subset_n": n, "population_n": 80, "missing_tasks": missing,
        "spell": {"resolved": sr, "tokens": st, "cost_usd": round(sc, 2), "errors": spell_err},
        "codex": {"resolved": cr, "tokens": ct, "cost_usd": round(cc, 2), "errors": codex_err},
        "token_ratio_codex_over_spell": ratio, "cost_ratio_codex_over_spell": (cc / sc) if sc else None,
        "paired": {"both": both, "spell_only": spell_only, "codex_only": codex_only, "neither": neither, "sign_test_p_two_sided": p},
        "paper": PAPER, "paper_token_ratio": PAPER["codex"]["tokens"] / PAPER["spell"]["tokens"],
        "verdict": verdict, "reasons": reasons,
    }
    out = Path(a.out_dir); out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    with (out / "per_task.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["task_id"]); w.writeheader(); w.writerows(rows)
    md = [f"# SPE (arXiv 2605.06898) Table 6 reproduction — {verdict}", "",
          f"Reduced subset: **{n}/80** Terminal-Bench 1.1 tasks (seeded, stratified). GPT-5.4, medium effort, 1 trial/task.", "",
          "| | Paper SPELL (80) | Paper Codex (80) | Ours SPELL | Ours Codex |", "|---|---|---|---|---|",
          f"| Resolved | 36/80 | 39/80 | {sr}/{n} | {cr}/{n} |",
          f"| Total tokens | 6.96M | 51.14M | {st/1e6:.2f}M | {ct/1e6:.2f}M |",
          f"| Cost (USD) | 25.72 | 46.96 | {sc:.2f} | {cc:.2f} |", "",
          f"Token ratio Codex/SPELL: **{ratio:.2f}x** (paper 7.35x; threshold 3x)" if ratio else "Token ratio: n/a",
          f"Paired: both {both}, SPELL-only {spell_only}, Codex-only {codex_only}, neither {neither}; exact sign test p = {p:.3g}", "",
          "Reasons:", *[f"- {r}" for r in reasons]]
    (out / "summary.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))

if __name__ == "__main__":
    main()
