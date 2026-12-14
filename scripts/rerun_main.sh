#!/bin/bash
cd /workspace/spe-repro/repo
python3 scripts/usage_proxy.py --port 8801:logs/rerun/usage_gpt2-codegolf.jsonl --port 8802:logs/rerun/usage_super-benchmark-upet.jsonl --cap-usd 12 --cap-file logs/rerun/PROXY_CAP_HIT > logs/rerun/proxy.out 2>&1 &
sleep 2
bash scripts/rerun_watchdog.sh &
SPELL_ROOT=/workspace/spe-repro/spell_rr_a upstream/.venv/bin/python scripts/run_tb_rerun.py --condition spell --tasks-file rerun_task_a.txt --run-id rerun-a --n-concurrent 1 > logs/rerun/rerun-a.log 2>&1 &
PA=$!
sleep 30
SPELL_ROOT=/workspace/spe-repro/spell_rr_b upstream/.venv/bin/python scripts/run_tb_rerun.py --condition spell --tasks-file rerun_task_b.txt --run-id rerun-b --n-concurrent 1 > logs/rerun/rerun-b.log 2>&1 &
PB=$!
wait $PA $PB
touch logs/rerun/DONE
date +%FT%T > logs/rerun/FINISHED
