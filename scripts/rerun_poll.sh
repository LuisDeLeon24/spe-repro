#!/bin/bash
cd /workspace/spe-repro/repo
while true; do
  sleep 600
  echo "$(date +%T) spend $(python3 scripts/rerun_spend.py) calls A=$(wc -l < logs/rerun/usage_gpt2-codegolf.jsonl) B=$(wc -l < logs/rerun/usage_super-benchmark-upet.jsonl) containers=$(docker ps -q | wc -l)" >> logs/rerun/poll.out
  [ -f logs/rerun/DONE ] && { echo POLL_FINISHED >> logs/rerun/poll.out; exit 0; }
done
