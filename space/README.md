---
title: SPE repro explainer
emoji: 🧪
colorFrom: blue
colorTo: orange
sdk: gradio
app_file: app.py
pinned: false
---

# SPE reproduction: why SPELL uses ~7x fewer tokens than Codex CLI

Interactive one-page explainer for the reproduction of arXiv 2605.06898, Table 6 (SPELL vs Codex CLI, Terminal-Bench 1.1, GPT-5.4, medium effort).
`app.py` reads every result from the local `results.json`. Choose a task or explore the full subset. Switch between **Totals** and **Shares**, then select a token type to compare its count and percentage for both agents. Tasks with missing usage from a timeout show SPELL's re-run counts alongside the original outcome.

The overall ratios and worst-case assumption stay visible as you explore. Open **Deviations from the paper** for the differences in setup.

Run locally: `pip install -r requirements.txt && python app.py`.

## Why I chose this concept, what was confusing, and how this Space explains it

_TODO (Luis): write this section in your own words._
