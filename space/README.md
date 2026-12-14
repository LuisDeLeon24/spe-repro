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
`app.py` reads every number from `results.json` in this folder (copy of the repo's results.json). Choose a task in the dropdown to see the token breakdown of each agent, the ratio and the outcome; the ratio, its range and the resolved counts are at the top; deviations are in a collapsed panel.

Run locally: `pip install -r requirements.txt && python app.py`.

## Why I chose this concept, what was confusing, and how this Space explains it

_TODO (Luis): write this section in your own words._
