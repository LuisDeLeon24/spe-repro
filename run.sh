#!/usr/bin/env bash
# Single entry point: run SPELL and Codex CLI on the reduced subset, then analyze.
# Requires OPENAI_API_KEY. Usage:
#   ./setup.sh && ./run.sh                    # full subset (subset.txt), both agents in parallel
#   TASKS=smoke.txt RUN_ID=smoke ./run.sh     # smoke test
set -euo pipefail
cd "$(dirname "$0")"
: "${OPENAI_API_KEY:?set OPENAI_API_KEY}"
export SPELL_ROOT="$PWD/spell"
TASKS="${TASKS:-subset.txt}"
RUN_ID="${RUN_ID:-main}"
CONC="${CONC:-2}"        # tasks in flight per agent (2+2 = 4 containers, like the paper's --n-concurrent 4)
PY=upstream/.venv/bin/python
mkdir -p logs results/raw
$PY scripts/run_tb.py --condition spell --tasks-file "$TASKS" --run-id "$RUN_ID" --n-concurrent "$CONC" > "logs/${RUN_ID}_spell.log" 2>&1 &
P1=$!
sleep 30   # stagger: parallel tb processes race on the dataset cache
$PY scripts/run_tb.py --condition codex --tasks-file "$TASKS" --run-id "$RUN_ID" --n-concurrent "$CONC" > "logs/${RUN_ID}_codex.log" 2>&1 &
P2=$!
wait $P1 || echo "spell runner exited non-zero (see logs/${RUN_ID}_spell.log)"
wait $P2 || echo "codex runner exited non-zero (see logs/${RUN_ID}_codex.log)"
MIN=15; [ "$RUN_ID" = main ] || MIN=1
$PY scripts/analyze.py --spell "results/raw/${RUN_ID}_spell.jsonl" --codex "results/raw/${RUN_ID}_codex.jsonl" \
  --tasks-file "$TASKS" --out-dir "results/${RUN_ID}" --min-tasks "$MIN" | tee "logs/${RUN_ID}_analyze.log"
if [ "$RUN_ID" = main ]; then
  cp results/main/summary.json results/main/summary.md results/main/per_task.csv results/
  $PY scripts/make_results_json.py
fi
