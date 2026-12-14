"""Gradio explainer + results viewer for the SPE (arXiv 2605.06898) Table 6 reproduction.

Shows ONLY numbers that exist: paper values (labelled as such) and, once the run
finishes, measured values from results/summary.json and results/per_task.csv.
Until then the "Our reproduction" panel shows a placeholder. No invented numbers.
"""
import json
from pathlib import Path

import gradio as gr
import pandas as pd

ROOT = Path(__file__).parent
SUMMARY = ROOT / "results" / "summary.json"
PER_TASK = ROOT / "results" / "per_task.csv"

# Paper, Appendix C.6.1 Table 12 (per-task averages, Terminal-Bench 1.1, GPT-5.4 medium)
PAPER_BREAKDOWN = pd.DataFrame([
    {"system": "SPELL", "token_type": "uncached input", "k_tokens_per_task": 20},
    {"system": "SPELL", "token_type": "cached input", "k_tokens_per_task": 49},
    {"system": "SPELL", "token_type": "output", "k_tokens_per_task": 17},
    {"system": "Codex CLI", "token_type": "uncached input", "k_tokens_per_task": 48},
    {"system": "Codex CLI", "token_type": "cached input", "k_tokens_per_task": 586},
    {"system": "Codex CLI", "token_type": "output", "k_tokens_per_task": 5},
])
PAPER_TABLE6 = pd.DataFrame([
    {"system": "SPELL (GPT-5.4, medium)", "resolved": "36/80", "cost_usd": 25.72, "total_tokens_M": 6.96},
    {"system": "Codex CLI (GPT-5.4, medium)", "resolved": "39/80", "cost_usd": 46.96, "total_tokens_M": 51.14},
])

INTRO = """
# Self-Programmed Execution (SPELL) vs Codex CLI on Terminal-Bench 1.1

**Claim (arXiv 2605.06898, Table 6, medium effort):** SPELL uses ~7x fewer tokens than Codex CLI
(6.96M vs 51.14M) and costs less ($25.72 vs $46.96) while solving about as many tasks (36 vs 39 of 80).
**Falsified if** SPELL does not use at least 3x fewer tokens, or solves significantly fewer tasks
(exact paired sign test, p < 0.05).

**Why tokens and dollars disagree.** Codex CLI re-sends its growing conversation every turn, so most
of its tokens are *cached input*, billed at 1/10 of fresh input. SPELL prunes its own context
(!peek), so it sends far fewer tokens, but a larger share are fresh input and output, which cost more.
That is why a ~7x token gap becomes a <2x cost gap.
"""

def load_results():
    if not SUMMARY.exists():
        return None, None
    s = json.loads(SUMMARY.read_text())
    df = pd.read_csv(PER_TASK) if PER_TASK.exists() else None
    return s, df

def results_markdown(s):
    if s is None:
        return ("## Our reproduction\n\n"
                "> **No results yet.** The experiment has not finished; this panel stays empty "
                "until results/summary.json is produced by scripts/analyze.py. No numbers are shown "
                "until they are measured.")
    r = s["token_ratio_codex_over_spell"]
    p = s["paired"]
    n = s["subset_n"]
    lines = [
        f"## Our reproduction: **{s['verdict']}**", "",
        f"Reduced subset: **{n}/80 tasks** (seeded, difficulty-stratified). GPT-5.4, medium effort, 1 trial per task.", "",
        "| | SPELL | Codex CLI |", "|---|---|---|",
        f"| Resolved | {s['spell']['resolved']}/{n} | {s['codex']['resolved']}/{n} |",
        f"| Total tokens | {s['spell']['tokens']/1e6:.2f}M | {s['codex']['tokens']/1e6:.2f}M |",
        f"| Cost (USD) | {s['spell']['cost_usd']:.2f} | {s['codex']['cost_usd']:.2f} |", "",
        (f"**Token ratio (Codex/SPELL): {r:.2f}x** (paper 7.35x, threshold 3x). " if r else "Token ratio: n/a. ")
        + f"Paired outcomes: SPELL-only {p['spell_only']}, Codex-only {p['codex_only']}, both {p['both']}, "
        + f"neither {p['neither']}; sign test p = {p['sign_test_p_two_sided']:.3g}.", "",
    ] + [f"- {x}" for x in s["reasons"]]
    return "\n".join(lines)

with gr.Blocks(title="SPE repro: SPELL vs Codex CLI") as demo:
    gr.Markdown(INTRO)
    with gr.Row():
        with gr.Column():
            gr.Markdown("### Paper: tokens per task by type (Table 12)")
            gr.BarPlot(PAPER_BREAKDOWN, x="system", y="k_tokens_per_task", color="token_type",
                       y_title="thousand tokens per task", height=320)
        with gr.Column():
            gr.Markdown("### Paper: Table 6 (80 tasks)")
            gr.Dataframe(PAPER_TABLE6, interactive=False)
    s, df = load_results()
    gr.Markdown(results_markdown(s))
    if df is not None and len(df):
        gr.Markdown("### Per-task results (measured)")
        gr.Dataframe(df, interactive=False)

if __name__ == "__main__":
    demo.launch()
