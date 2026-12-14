#!/usr/bin/env python3
"""[Re-run copy of run_tb.py: only change = --agent-timeout arg, default 3600 = same config.]
Run SPELL and/or Codex CLI on a Terminal-Bench 1.1 subset with the paper's settings.

Wraps upstream spell-benchmarking@1c2885d5 (build_terminalbench_command +
terminalbench_records_from_run) so the agents, token accounting and pricing are
the official ones. Adds only: Codex CLI pinned to v0.120.0 (paper App. B),
600 s global test timeout (paper App. C.3.1), and per-condition JSONL output.

Paper settings (App. C.3.1): GPT-5.4, medium effort, 1 trial/task, 3600 s agent
cap, 600 s verifier cap, SPELL $5/task cap, Codex no $ cap, web disabled,
SPELL agent io-tc.agent.edn with trailing '(!extend).
"""
import argparse, json, os, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
UPSTREAM = Path(os.environ.get("SPE_UPSTREAM", HERE / "upstream")).resolve()
CALLER_CWD = Path.cwd()
sys.path.insert(0, str(UPSTREAM))
os.chdir(UPSTREAM)  # upstream paths (terminal_bench/, results/) are relative

from src.terminalbench_runner import (  # noqa: E402
    build_terminalbench_command, prepare_terminalbench_env, terminalbench_records_from_run,
)
from src.unified_results import append_jsonl  # noqa: E402

MODELS = {"spell": "openai-tc:gpt-5.4", "codex": "openai/gpt-5.4"}
CODEX_VERSION = "0.120.0"
# Spell must be v0.1.0 (setup.sh): later public releases renamed config/agents and the
# benchmark-api "agent" request key, which this harness commit still uses.

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--condition", choices=["spell", "codex"], required=True)
    ap.add_argument("--tasks-file", required=True)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--n-concurrent", type=int, default=2)
    ap.add_argument("--effort", default="medium")
    ap.add_argument("--out-dir", default=str(HERE / "results" / "raw"))
    ap.add_argument("--agent-timeout", type=int, default=3600)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    tasks = [t.strip() for t in (CALLER_CWD / a.tasks_file).read_text().split() if t.strip()]
    tb_run_id = f"{a.run_id}-{a.condition}"
    out_root = HERE / "results" / "tb_runs"
    cmd = build_terminalbench_command(
        condition=a.condition, run_id=tb_run_id, model=MODELS[a.condition],
        dataset="terminal-bench-core==0.1.1", task_ids=tasks, n_tasks=None,
        n_concurrent=a.n_concurrent, budget=5.0, cleanup=True, reasoning_effort=a.effort,
        agent_timeout_sec=a.agent_timeout,
        agent_file=None, trailing=None, trace=True, output_root=out_root,
    )
    cmd += ["--global-test-timeout-sec", "600"]
    if a.condition == "codex":
        cmd += ["-k", f"version={CODEX_VERSION}"]
    tb_bin = Path(sys.executable).parent / "tb"
    if tb_bin.exists():
        cmd[0] = str(tb_bin)
    print("CMD:", " ".join(c if "OPENAI" not in c else "<redacted>" for c in cmd), flush=True)
    if a.dry_run:
        return
    for k in ("OPENAI_API_KEY",):
        if not os.environ.get(k):
            sys.exit(f"missing {k} in environment")
    env = prepare_terminalbench_env(UPSTREAM)
    t0 = time.time()
    proc = subprocess.run(cmd, cwd=UPSTREAM, env=env)
    print(f"tb exit={proc.returncode} wall={time.time()-t0:.0f}s", flush=True)
    run_dir = out_root / tb_run_id
    records = terminalbench_records_from_run(
        run_dir=run_dir, run_id=a.run_id, condition=a.condition,
        dataset="terminal-bench-core==0.1.1", model_spec=MODELS[a.condition], name=None,
        agent_file=None, reasoning_effort=a.effort,
        host_trace_root=HERE / "results" / "traces" / a.run_id if a.condition == "spell" else None,
    )
    out = (CALLER_CWD / a.out_dir) / f"{a.run_id}_{a.condition}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()
    for r in records:
        append_jsonl(out, r)
    print(f"wrote {len(records)} records -> {out}")

if __name__ == "__main__":
    main()
