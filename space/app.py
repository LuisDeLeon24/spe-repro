"""Interactive Gradio explainer for the SPE reproduction."""

import base64
import json
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
TYPES = {
    "cached_input_tokens": "Cached input",
    "uncached_input_tokens": "Uncached input",
    "visible_output_tokens": "Visible output",
    "reasoning_output_tokens": "Reasoning output",
}


def read(name):
    return (HERE / name).read_text(encoding="utf-8")


def ratio(value):
    return f"{value:.2f}×" if value is not None else "Unavailable"


def outcome(row):
    if row["infra_failure"]:
        return "Infrastructure failure"
    if row["timeout"]:
        return "Timeout"
    return "Solved" if row["resolved"] else "Unsolved"


def chart_options(results):
    """Keep main-run outcomes even when a task's only token counts are from a re-run."""
    agents = results["agents"]
    totals = results["token_breakdown_main"]
    codex, spell = agents["codex"], agents["spell_preregistered"]
    indexed = {}
    for row in results["tasks"]:
        indexed.setdefault(row["task_id"], {})[row["agent"], row["run"]] = row

    def series(counts, status):
        return {"counts": [counts[key] for key in TYPES], "status": status}

    def option(label, cx, sp, multiple, note):
        view = {"series": [cx, sp], "ratio": ratio(multiple), "note": note}
        return f'<option data-view="{escape(json.dumps(view))}">{escape(label)}</option>'

    yield option(
        f"All {codex['n']} tasks",
        series(totals["Codex CLI"], f"{codex['resolved']}/{codex['n']} solved"),
        series(totals["SPELL"], f"{spell['resolved']}/{spell['n']} solved"),
        results["measured"],
        "Preregistered totals",
    )
    for name, runs in sorted(indexed.items()):
        cx = runs["Codex CLI", "main"]
        main = runs["SPELL", "main"]
        sp = runs.get(("SPELL", "rerun"), main) if main["timeout"] else main
        multiple = cx["total_tokens"] / sp["total_tokens"] if sp["total_tokens"] else None
        note = main["difficulty"].capitalize()
        if sp is not main:
            note = f"SPELL tokens from re-run ({outcome(sp).lower()})"
        elif multiple is None:
            note = "No usage recorded"
        yield option(name, series(cx, outcome(cx)), series(sp, outcome(main)), multiple, note)


def page(results):
    logo = base64.b64encode((HERE / "assets/LDL-04-horizontal-burdeos.png").read_bytes()).decode()
    paper_id, table = results["claim_id"].split("/")
    benchmark, model, effort = results["metric"].partition("(")[2].rstrip(")").split(", ")
    paper = results["paper"]
    solved = results["reported_resolved"]
    bounds = results["ratio_range"]
    totals = results["token_breakdown_main"]
    cx, sp = totals["Codex CLI"], totals["SPELL"]
    cached_gap = cx["cached_input_tokens"] - sp["cached_input_tokens"]
    share = cached_gap / (sum(cx.values()) - sum(sp.values()))
    timeouts = [
        row for row in results["tasks"]
        if row["agent"] == "SPELL" and row["run"] == "main" and row["timeout"]
    ]
    legend = "".join(
        f'<button type="button" data-key="{key}" aria-pressed="false"><i></i>{label}</button>'
        for key, label in TYPES.items()
    )
    segments = "".join(f'<i data-key="{key}"></i>' for key in TYPES)
    rows = "".join(
        f"""<div class="agent">
          <div class="line"><strong>{agent}</strong><span class="status"></span><b></b></div>
          <div class="track" role="img">{segments}</div>
        </div>"""
        for agent in ("Codex CLI", "SPELL")
    )
    deviations = "".join(f"<li>{escape(item)}</li>" for item in results["deviations"])
    return f"""
    <article id="spe" lang="en">
      <header>
        <img alt="Luis De León" src="data:image/png;base64,{logo}">
        <span class="kicker">SPE reproduction</span>
        <a href="https://arxiv.org/abs/{escape(paper_id)}" target="_blank" rel="noopener">
          arXiv {escape(paper_id)} · {escape(table.replace('-', ' ').title())}
          <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
            <path d="M3 13 13 3M4 3h9v9" stroke="currentColor" stroke-width="1.6"/>
          </svg>
        </a>
      </header>

      <section class="intro">
        <h1>Why does SPELL use <em>~{results['reported']:.0f}× fewer tokens?</em></h1>
        <p>In the paper, SPELL solved <strong>{escape(solved['spell'])}</strong> tasks and Codex CLI solved
          <strong>{escape(solved['codex'])}</strong> on {escape(benchmark)}.
          Both used {escape(model)} at {escape(effort)}.</p>
      </section>

      <div class="comparison">
        <section class="chart" aria-label="Reproduction results">
          <div class="controls">
            <h2>Token breakdown</h2>
            <div class="mode" role="group" aria-label="Bar scale">
              <button type="button" aria-pressed="true">Totals</button>
              <button type="button" aria-pressed="false">Shares</button>
            </div>
            <label class="picker">
              <select aria-label="Reproduction task">{"".join(chart_options(results))}</select>
            </label>
          </div>
          <div class="context" aria-live="polite"></div>
          <div class="bars">{rows}</div>
          <div class="legend" role="group" aria-label="Inspect a token type">{legend}</div>
          <div class="readout" aria-live="polite"></div>
        </section>

        <aside>
          <h2>Less repeated input</h2>
          {read("assets/peek.svg")}
          <p>With <code>!peek</code>, SPELL can read a file for one turn.
            Later turns keep the call without repeating the file contents.
            The paper reports that {escape(model)} used <code>!peek</code> often
            and credits context management for part of the savings.</p>
          <p class="finding">In our main run, the difference in cached input accounts for
            <strong>{share:.0%} of the token gap.</strong></p>
        </aside>
      </div>

      <section class="summary" aria-label="Overall token ratios">
        <div class="summary-heading">
          <h2>Token ratio</h2><span>Codex CLI ÷ SPELL</span>
          <details>
            <summary>Deviations from the paper</summary>
            <ul>{deviations}</ul>
          </details>
        </div>
        <div class="ratios">
          <div>
            <h3>Paper</h3>
            <b>{ratio(results['reported'])}</b>
            <p>{paper['codex']['tokens']/1e6:.2f}M vs {paper['spell']['tokens']/1e6:.2f}M tokens across
              {paper['n']} tasks.</p>
          </div>
          <div>
            <h3>Preregistered</h3>
            <b>{ratio(results['measured'])}</b>
            <p>Upper bound. The {len(timeouts)} SPELL timeouts count as {sum(t["total_tokens"] for t in timeouts)} tokens.</p>
          </div>
          <div>
            <h3>Recalculated</h3>
            <b>{ratio(results['rerun']['recalculated']['token_ratio'])}</b>
            <p>A separate re-run supplies the missing counts. Original outcomes stay fixed.</p>
          </div>
          <div>
            <h3>Reproduction range</h3>
            <b>{ratio(bounds['low'])}–{ratio(bounds['high'])}</b>
            <p>Worst case assumes SPELL used as many tokens as Codex CLI on the timed-out tasks.</p>
          </div>
        </div>
      </section>
    </article>
    """


def build_demo():
    import gradio as gr

    with gr.Blocks(title="SPE | Why SPELL uses fewer tokens", fill_width=True) as demo:
        gr.HTML(
            value=page(json.loads(read("results.json"))),
            js_on_load=read("chart.js"),
            apply_default_css=False,
            padding=False,
        )
    return demo


if __name__ == "__main__":
    build_demo().launch(css=read("style.css"), footer_links=[])
