#!/bin/bash
# Kills the re-run if the summed proxy-logged spend reaches CAP (default 11.5 USD; the proxy hard-caps at 12).
cd /workspace/spe-repro/repo
CAP=${CAP:-11.5}
while true; do
  S=$(python3 scripts/rerun_spend.py)
  echo "$(date +%T) spend $S" >> logs/rerun/watchdog.out
  if python3 -c "import sys; sys.exit(0 if float('$S')>=float('$CAP') else 1)"; then
    echo "ABORTED at spend $S (cap $CAP)" > logs/rerun/ABORTED.txt
    pkill -f run_tb_rerun.py; pkill -f "tb run"; docker ps -q --filter name=rerun | xargs -r docker kill
    exit 0
  fi
  [ -f logs/rerun/DONE ] && exit 0
  sleep 20
done
