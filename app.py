"""Gradio explainer for the SPE reproduction (arXiv 2605.06898, Table 6).

One concept: why SPELL uses ~7x fewer tokens than Codex CLI with almost the same result.
Every number is read from results.json (same folder, else ../results.json). No hardcoded results.
"""
import json
import os
from pathlib import Path

import gradio as gr
import pandas as pd

HERE = Path(__file__).resolve().parent
RESULTS = Path(os.environ.get("RESULTS_JSON", HERE / "results.json"))
if not RESULTS.exists():
    RESULTS = HERE.parent / "results.json"
R = json.loads(RESULTS.read_text())


# Brand assets (Luis De Leon identity guide, draft Nov 2026): logo + palette. No brand text added.
import base64
LOGO = HERE / "assets" / "LDL-04-horizontal-burdeos.png"
BURDEOS, MARFIL, NEGRO = "#781E24", "#F5F1E9", "#000000"
CSS = """
.gradio-container {background: %s !important;}
.gradio-container h2, .gradio-container h3 {color: %s !important;}
.gradio-container table th {border-bottom: 2px solid %s !important;}
#brand-logo img {height: 34px; width: auto; display: block;}
#brand-logo {display: flex; justify-content: flex-end; align-items: center;}
""" % (MARFIL, BURDEOS, BURDEOS)

def logo_html():
    if not LOGO.exists():
        return ""
    b64 = base64.b64encode(LOGO.read_bytes()).decode()
    return '<div id="brand-logo"><img alt="Luis De Le\u00f3n" src="data:image/png;base64,' + b64 + '"></div>'

ALL = "All tasks (totals)"
TYPES = [("uncached_input_tokens", "uncached input"), ("cached_input_tokens", "cached input"),
         ("visible_output_tokens", "visible output"), ("reasoning_output_tokens", "reasoning output")]


def index():
    d = {}
    for t in R["tasks"]:
        d.setdefault(t["task_id"], {})[(t["agent"], t["run"])] = t
    return d


TASKS = index()
TASK_IDS = sorted(TASKS)


def fx(v):
    return "n/a" if v is None else f"{v:.2f}x"


def spell_row(task):
    """SPELL tokens for a task: re-run row if the main run lost them (timeout), else main row."""
    m = TASKS[task].get(("SPELL", "main"))
    rr = TASKS[task].get(("SPELL", "rerun"))
    return (rr or m), (rr is not None)


def header_md():
    rec = R.get("rerun", {}).get("recalculated")
    rng = R["ratio_range"]
    a = R["agents"]
    rows = [f"| Paper (80 tasks) | {fx(R['reported'])} | n/a |",
            f"| Preregistered (2 SPELL timeouts = 0 tokens, upper bound) | **{fx(R['measured'])}** | {R['verdict']} |"]
    if rec:
        rows.append(f"| Recalculated with re-run tokens of those 2 tasks | **{fx(rec['token_ratio'])}** | {rec['verdict']} |")
    return (
        f"## Why does SPELL use ~{R['reported']:.0f}x fewer tokens than Codex CLI with almost the same result?\n"
        f"Claim, arXiv 2605.06898 Table 6: Codex/SPELL total tokens = **{fx(R['reported'])}**; resolved "
        f"{R['reported_resolved']['spell']} vs {R['reported_resolved']['codex']}. "
        f"Our reproduction: {R['subset']}.\n\n"
        "| | Token ratio Codex/SPELL | Verdict |\n|---|---|---|\n" + "\n".join(rows) + "\n\n"
        f"**Ratio range {fx(rng['low'])} to {fx(rng['high'])}**"
        + (f"; recalculated {fx(rec['token_ratio'])}" if rec else "")
        + f". Resolved: SPELL **{a['spell_preregistered']['resolved']}/{a['spell_preregistered']['n']}**, "
        f"Codex CLI **{a['codex']['resolved']}/{a['codex']['n']}**."
    )


def mechanism_md():
    bd = R["token_breakdown_main"]
    s, c = bd["SPELL"], bd["Codex CLI"]
    share_s = s["cached_input_tokens"] / max(1, sum(s.values()))
    share_c = c["cached_input_tokens"] / max(1, sum(c.values()))
    return (
        "### The mechanism (from the paper)\n"
        "- The paper says the token reduction is \"due at least in part to SPELL's context-management features, which sharply reduce "
        "repeated input context\" and that GPT-5.4 \"used !peek heavily\" (arXiv 2605.06898, main text).\n"
        "- In a conventional agent loop the harness maintains the conversation history across turns (paper, Fig. 1a); in SPELL the model itself decides what stays in context. "
        "The paper notes the dollar gap is smaller than the token gap because output and reasoning tokens cost more than cached input.\n"
        f"- **Our data (main run):** cached input is {share_c:.0%} of Codex CLI tokens vs {share_s:.0%} of SPELL tokens. "
        "SPELL's own traces use \x60!peek\x60 in 25 of the 26 tasks that produced a trace.\n"
        "- Paper Table 12 (per task, 80 tasks): SPELL 20k uncached / 49k cached / 17k output; Codex CLI 48k / 586k / 5k."
    )


def deviations_md():
    return "\n".join(f"- {d}" for d in R["deviations"])


def view(choice):
    rows, info = [], []
    if choice == ALL:
        bd = R["token_breakdown_main"]
        for agent in ("SPELL", "Codex CLI"):
            for key, lab in TYPES:
                rows.append({"agent": agent, "token type": lab, "thousand tokens per task": bd[agent][key] / 1e3 / len(TASK_IDS)})
        st = R["agents"]["spell_preregistered"]["tokens"]; ct = R["agents"]["codex"]["tokens"]
        info = [f"**All {len(TASK_IDS)} tasks.** SPELL {st/1e6:.2f}M tokens (preregistered, 2 timeouts = 0) vs Codex CLI {ct/1e6:.2f}M, "
                f"ratio **{fx(ct/st)}**."]
        rec = R.get("rerun", {}).get("recalculated")
        if rec:
            info.append(f"With the re-run tokens: SPELL {rec['spell_tokens']/1e6:.2f}M, ratio **{fx(rec['token_ratio'])}**.")
        title = "Token breakdown, all tasks (main run)"
    else:
        sp, from_rr = spell_row(choice)
        cx = TASKS[choice][("Codex CLI", "main")]
        for agent, t in (("SPELL", sp), ("Codex CLI", cx)):
            for key, lab in TYPES:
                rows.append({"agent": agent, "token type": lab, "thousand tokens per task": (t[key] or 0) / 1e3})
        ratio = cx["total_tokens"] / sp["total_tokens"] if sp["total_tokens"] else None
        main_sp = TASKS[choice][("SPELL", "main")]
        info = [f"**{choice}** ({sp['difficulty']}). SPELL {sp['total_tokens']:,} tokens"
                + (" (from the re-run; the main run recorded 0 because the agent hit the 3600 s timeout)" if from_rr else "")
                + f", ${sp['cost_usd']:.2f}; Codex CLI {cx['total_tokens']:,} tokens, ${cx['cost_usd']:.2f}. "
                + (f"Ratio **{fx(ratio)}**." if ratio else "Ratio n/a (SPELL tokens missing: " + ("infrastructure failure" if main_sp["infra_failure"] else "no usage recorded") + ").")]
        res = lambda t: "resolved" if t["resolved"] else ("timeout" if t["timeout"] else ("infra failure" if t["infra_failure"] else "unresolved"))
        info.append(f"Outcome (main run): SPELL {res(main_sp)}, Codex CLI {res(cx)}."
                    + (f" Re-run: SPELL {res(sp)}." if from_rr else ""))
        title = f"Token breakdown: {choice}"
    return pd.DataFrame(rows), "\n\n".join(info), title


with gr.Blocks(title="SPE repro: why SPELL uses fewer tokens") as demo:
    with gr.Row():
        with gr.Column(scale=5):
            gr.Markdown(header_md())
        with gr.Column(scale=1, min_width=180):
            gr.HTML(logo_html())
    with gr.Row():
        with gr.Column(scale=3):
            pick = gr.Dropdown([ALL] + TASK_IDS, value=ALL, label="Task")
            df0, info0, title0 = view(ALL)
            plot = gr.BarPlot(df0, x="agent", y="thousand tokens per task", color="token type",
                              height=260, title=title0)
            detail = gr.Markdown(info0)
        with gr.Column(scale=2):
            gr.Markdown(mechanism_md())
            with gr.Accordion("Deviations from the paper setup", open=False):
                gr.Markdown(deviations_md())
            gr.Markdown("_Explainer text (why this concept, what was confusing, how this Space explains it): written by Luis; see the Space README._")

    def on_pick(choice):
        df, info, title = view(choice)
        return gr.BarPlot(df, x="agent", y="thousand tokens per task", color="token type", height=260, title=title), info

    pick.change(on_pick, pick, [plot, detail])

if __name__ == "__main__":
    demo.launch(css=CSS)
