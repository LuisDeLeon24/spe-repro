"""Gradio Space for the SPE (arXiv 2605.06898, Table 6) reproduction: SPELL vs Codex CLI on Terminal-Bench 1.1.

Every number shown is read from results.json (written by scripts/make_results_json.py + scripts/finalize_results_json.py).
Nothing is hardcoded; if results.json is missing the page says so instead of inventing values.
"""
import json
import os
from pathlib import Path

import gradio as gr
import pandas as pd

RESULTS = Path(os.environ.get("RESULTS_JSON", Path(__file__).parent / "results.json"))

EXPLAINER_PLACEHOLDER = (
    "_Explainer placeholder: Luis writes this section (what SPELL is, why tokens and dollars disagree, "
    "what to take away from this reproduction). Left intentionally empty._"
)


def load():
    if not RESULTS.exists():
        return None
    return json.loads(RESULTS.read_text())


def x(v):
    return f"{v:.2f}x"


def headline_md(r):
    if r is None:
        return "# SPE reproduction\n\n> **No results yet.** results.json is missing, so nothing is shown."
    rr = r.get("rerun")
    rec = (rr or {}).get("recalculated")
    rng = r["ratio_range"]
    lines = [
        f"# SPELL vs Codex CLI: do ~{r["reported"]:.0f}x fewer tokens hold up?",
        f"Claim (arXiv 2605.06898, Table 6): Codex CLI / SPELL total tokens = **{x(r['reported'])}** "
        f"on {r['paper']['n']} Terminal-Bench 1.1 tasks. We re-ran **{r['subset']}**.",
        "",
        "| | Token ratio (Codex / SPELL) | Verdict |",
        "|---|---|---|",
        f"| Paper | {x(r['reported'])} | n/a |",
        f"| **Preregistered result** (2 SPELL timeouts counted as 0 tokens, so an upper bound) | **{x(r['measured'])}** | **{r['verdict']}** (sign test p = {r['sign_test_p']:g}) |",
    ]
    if rec:
        lines.append(f"| **Re-run: real tokens of those 2 tasks** | **{x(rec['token_ratio'])}** | **{rec['verdict']}** (sign test p = {rec['sign_test_p']:g}, resolved column from original run) |")
    elif rng.get("low"):
        lines.append(f"| Worst case if the 2 timed-out tasks cost SPELL as much as Codex | {x(rng['low'])} | re-run pending |")
    if rec:
        lo, hi = sorted([rec["token_ratio"], r["measured"]])
        lines += ["", f"**Ratio range: {x(lo)} to {x(hi)}** (recalculated vs preregistered; worst case before the re-run was {x(rng['low'])})."]
    else:
        lines += ["", f"**Ratio range so far: {x(rng['low'])} to {x(rng['high'])}** (worst case vs preregistered upper bound); the re-run of the 2 timed-out tasks narrows it."]
    return "\n".join(lines)


def points_df(r):
    rows = []
    for key, a in r["agents"].items():
        rows.append({"agent": a["label"], "total tokens (millions)": a["tokens"] / 1e6, "tasks resolved": a["resolved"]})
    return pd.DataFrame(rows)


def rule_md(r):
    return "### Rule (preregistered)\n\n" + r["rule"]["text"] + (
        f"\n\nThresholds: ratio >= {r['rule']['min_token_ratio']:g}x, alpha = {r['rule']['alpha']:g}.")


def deviations_md(r):
    return "### Deviations from the paper setup\n\n" + "\n".join(f"- {d}" for d in r["deviations"])


def rerun_md(r):
    rr = r.get("rerun")
    if not rr:
        return ("### Re-run of the 2 SPELL timeouts\n\nPending: the two timed-out SPELL tasks are being re-run with per-call "
                "token logging; this section fills in from results.json when they finish.")
    lines = ["### Re-run of the 2 SPELL timeouts (separate data point)", "",
             f"Status: **{rr['status']}**. Tokens come from a logging proxy that records every API call, so they survive a timeout.", "",
             "| Task | Outcome | Total tokens | Cost (USD) | Resolved this time |", "|---|---|---|---|---|"]
    for t, d in rr["tasks"].items():
        lines.append(f"| {t} | {d['outcome']} | {d['tokens']:,} | {d['cost_usd']:.2f} | {d['resolved']} |")
    if rr.get("recalculated"):
        c = rr["recalculated"]
        lines += [""] + [f"- {c_}" for c_ in rr.get("caveats", [])]
        lines += ["", f"SPELL total tokens recalculated: {c['spell_tokens']:,} vs Codex {c['codex_tokens']:,} => **{x(c['token_ratio'])}**. {c['note']}"]
    return "\n".join(lines)


def build():
    r = load()
    with gr.Blocks(title="SPE repro: SPELL vs Codex CLI") as demo:
        gr.Markdown(headline_md(r))
        if r is None:
            return demo
        df = points_df(r)
        gr.ScatterPlot(df, x="total tokens (millions)", y="tasks resolved", color="agent",
                       x_title="total tokens (millions, lower is better)",
                       y_title=f"tasks resolved of {r['agents']['codex']['n']}",
                       x_lim=[0, float(df["total tokens (millions)"].max()) * 1.15],
                       y_lim=[0, r["agents"]["codex"]["n"]], height=320, title="Tokens vs tasks resolved, per agent")
        with gr.Row():
            with gr.Column():
                gr.Markdown(rule_md(r))
            with gr.Column():
                gr.Markdown(deviations_md(r))
        gr.Markdown(rerun_md(r))
        gr.Markdown("### Explainer\n\n" + EXPLAINER_PLACEHOLDER)
    return demo


demo = build()

if __name__ == "__main__":
    demo.launch()
