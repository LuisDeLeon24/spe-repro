---
license: mit
task_categories:
  - other
tags:
  - terminal-bench
  - agents
  - token-usage
  - reproduction
pretty_name: SPE repro, per-task per-agent results
configs:
  - config_name: default
    data_files:
      - split: train
        path: per_task_agent.parquet
---

# SPE repro: per-task, per-agent results (SPELL vs Codex CLI)

Open artifact of a reproduction of **arXiv 2605.06898 (Self-Programmed Execution), Table 6**: SPELL vs Codex CLI on Terminal-Bench 1.1, GPT-5.4, medium reasoning effort.
Code, logs and verdict: https://github.com/LuisDeLeon24/spe-repro (branch `spe-harness`).

## Origin

- Main run (`run=main`): 30 of the 80 Terminal-Bench 1.1 tasks, seeded (20261214) and difficulty-stratified (easy 5, medium 16, hard 9), excluding 5 tasks with a shared test timeout. 1 trial per task and agent.
- Re-run (`run=rerun`): the 2 SPELL tasks that hit the 3600 s agent timeout in the main run (gpt2-codegolf, super-benchmark-upet). The harness lost their usage (recorded as 0 tokens), so they were re-run with per-call token logging by a host-side proxy.
- Harness: spell-benchmarking @1c2885d5, terminal-bench 0.2.18, `terminal-bench-core==0.1.1`, Spell v0.1.0, Codex CLI 0.120.0, GPT-5.4 medium effort, SPELL budget $5/task, agent timeout 3600 s, verifier timeout 600 s.

## Files

- `per_task_agent.parquet` and `per_task_agent.csv`: same table, 62 rows = 30 tasks x 2 agents (main run) + 2 SPELL re-run rows.
- `results.json`: aggregate results, preregistered verdict and the separate re-run block.

## Columns

| Column | Meaning |
|---|---|
| task_id | Terminal-Bench task |
| agent | SPELL or Codex CLI |
| run | main (preregistered run) or rerun |
| difficulty, category | from the Terminal-Bench task metadata / subset stratification |
| uncached_input_tokens, cached_input_tokens, visible_output_tokens, reasoning_output_tokens | token breakdown; empty when no usage was recorded |
| total_tokens | sum of all token types (uncached + cached input + visible + reasoning output) |
| cost_usd | API cost reconstructed from the token breakdown with the harness price table |
| resolved | verifier passed |
| timeout | agent hit the 3600 s cap |
| infra_failure | failed for infrastructure reasons before/without agent usage (cron-broken-network, qemu-alpine-ssh; both agents) |
| status, error | Terminal-Bench status and failure mode |
| tokens_from_rerun | true only for the 2 SPELL re-run rows |

## Amendment: re-run of the 2 SPELL timeouts

In the main run SPELL's usage for gpt2-codegolf and super-benchmark-upet was recorded as 0 because the harness killed SPELL at the cap before it wrote its usage summary. Those main-run rows are kept unchanged (total_tokens 0, timeout true). The re-run rows hold the measured tokens: gpt2-codegolf 55,243 tokens ($0.27) and super-benchmark-upet 347,850 tokens ($0.75); neither resolved, and both finished on their own (no timeout).
Preregistered result: ratio Codex/SPELL 7.86x, VERIFIED. Replacing the two 0s with the re-run tokens: 6.71x, VERIFIED by the same rule (ratio >= 3x, paired sign test p = 0.5; resolved column from the main run).

## Limitations

- 30 of 80 tasks, 1 trial; the sign test has low power.
- SPELL is not deterministic: the re-run is a new execution and need not equal what the original timed-out runs consumed (those ran the full 3600 s). The worst case, if those runs had used as many tokens as Codex on the same tasks, is 2.13x.
- 3 upstream API calls failed in the gpt2-codegolf re-run and carry no usage, so they are not counted.
- The 2 infrastructure failures have no token usage (0) and are counted unresolved for both agents.
- Spell pinned to v0.1.0 because later releases are incompatible with the pinned harness commit.
