---
title: SPE repro - SPELL vs Codex CLI (Terminal-Bench 1.1)
emoji: 🧪
colorFrom: indigo
colorTo: gray
sdk: gradio
sdk_version: 6.33.0
app_file: app.py
pinned: false
tags:
  - neurips-2026
  - reproducibility
  - arxiv:2605.06898
  - explainer
---

# Reproduction: Self-Programmed Execution for Language-Model Agents (arXiv 2605.06898), Table 6

**Status: main run finished 2026-12-14 12:25 GT (30 tasks, both agents). Verdict: VERIFIED.** Nothing in this repo reports a number that was not measured.

## Claim

Table 6 (Terminal-Bench 1.1, 80 tasks, GPT-5.4, medium reasoning effort):

| System | Resolved | Cost | Total tokens |
|---|---|---|---|
| SPELL (default, `'(!extend)`) | 36/80 | $25.72 | 6.96M |
| Codex CLI v0.120.0 | 39/80 | $46.96 | 51.14M |

**Falsified if** SPELL does not use at least 3x fewer total tokens than Codex CLI, or solves significantly fewer tasks (exact two-sided paired sign test on decisive tasks, p < 0.05).

## Verdict

**Verdict: VERIFIED** (preregistered rule in scripts/analyze.py; measured on the reduced 30-task subset).

| | Paper SPELL (80) | Paper Codex (80) | Ours SPELL (30) | Ours Codex (30) |
|---|---|---|---|---|
| Resolved | 36/80 | 39/80 | 12/30 | 14/30 |
| Total tokens | 6.96M | 51.14M | 2.35M | 18.51M |
| Cost (USD) | 25.72 | 46.96 | 7.09 | 18.14 |

Token ratio Codex/SPELL = **7.86x** (paper 7.35x, threshold 3x). Paired outcomes: both 12, SPELL-only 0, Codex-only 2, neither 16; exact two-sided sign test p = 0.5. Cost ratio 2.56x. Full output: results/summary.md, results/per_task.csv, results.json.

Caveats on these numbers:

- N = 30 of 80 (reduced subset); the sign test has low power, so "not significantly fewer" is weak evidence of parity.
- **SPELL token usage was not recorded for its two agent timeouts** (gpt2-codegolf, super-benchmark-upet; 3600 s cap, killed before SPELL wrote usage). Those runs did consume tokens, so the SPELL total (2.35M) is an undercount and 7.86x is an upper bound on the ratio. See AMENDMENTS.md.
- cron-broken-network (parse_error: the verifier could not install uv because DNS failed inside the test container) and qemu-alpine-ssh (image build failed: Debian bullseye security packages returned 404) failed for **both** agents before/without usable agent output; counted as unresolved for both, as the paper does with errors.

## Re-run of the 2 SPELL timeouts (amendment, separate from the verdict above)

The verdict above is the preregistered one and is unchanged. After the main run, Luis approved re-running the two SPELL tasks whose usage was lost at the 3600 s cap, this time logging every API call. Same config: tb 0.2.18, terminal-bench-core==0.1.1, Spell v0.1.0, GPT-5.4 medium, budget 5.0, agent timeout 3600 s, the two tasks in parallel. Logging: Spell's base URL points at a host-side proxy (scripts/usage_proxy.py, patch in rerun/spell_proxy_base_url.patch) that appends one fsync'd JSON line per call to logs/rerun/usage_<task>.jsonl, so usage survives a kill. Validated before launch on hello-world: proxy totals = Spell's own summary (13,656 tokens, $0.0308), and the log kept the call of a run cut at a 25 s timeout. Spend cap 12 USD (proxy hard cap + watchdog); actual spend 1.02 USD.

| Task | Outcome this time | Total tokens | Cost (USD) | API calls (failed) | Wall |
|---|---|---|---|---|---|
| gpt2-codegolf | unresolved (finished by itself, no timeout) | 55,243 | 0.27 | 9 (3) | 20 min |
| super-benchmark-upet | unresolved (finished by itself, no timeout) | 347,850 | 0.75 | 21 (0) | 12 min |

Neither task resolved this time (separate data point; the resolved column of the main run is unchanged: SPELL 12/30, Codex 14/30).

**Recalculated** (0 tokens of the two tasks replaced by the measured ones; resolved column and sign test from the original run): SPELL 2,757,827 tokens ($8.11) vs Codex 18,514,384 => **6.71x**, sign test p = 0.5, verdict by the rule (ratio >= 3x and sign test): **VERIFIED**. Ratio range across the analyses: 6.71x (re-run tokens) to 7.86x (preregistered, 0 tokens); the worst case before the re-run was 2.13x.

Launch note: the first two launch attempts failed within seconds with no API spend (run ids with uppercase letters are invalid docker compose project names); logs in logs/rerun/failed_launch1 and failed_launch2. The third launch is the one reported.

Caveats:
- SPELL is not deterministic: the re-run is a new execution, not the original one. Both tasks finished on their own this time (no 3600 s timeout), so these tokens need not equal what the original timed-out runs consumed (those ran the full 3600 s).
- The 2.13x worst case (timed-out tasks cost SPELL as much as Codex) still bounds the original runs; the recalculated ratio uses the re-run tokens.
- 1 re-run per task; N=30 subset; the resolved column and sign test are unchanged from the original run.
- Calls that failed upstream (HTTP 599 from the proxy after 270 s) carry no usage and are not counted: 3 such calls.

## What we run (and how it differs from the paper)

Official code: [lukejoconnor/spell-benchmarking](https://github.com/lukejoconnor/spell-benchmarking) @ `1c2885d5` and [lukejoconnor/spell](https://github.com/lukejoconnor/spell) @ `v0.1.0` (`a3ce161`, the version named in the paper's App. B). `scripts/run_tb.py` calls the upstream `build_terminalbench_command` and `terminalbench_records_from_run`, so agents, token accounting and pricing are the official ones.

Same as the paper (App. C.3.1): `terminal-bench-core==0.1.1`, 1 trial per task, Docker, GPT-5.4 at medium effort for both agents, 3600 s agent cap, 600 s verifier cap, $5/task cap for SPELL only, web search disabled, SPELL agent `io-tc.agent.edn` with trailing `'(!extend)`, Codex CLI pinned to v0.120.0.

Deviations:

1. **Reduced subset (main limitation).** We run **30 of 80 tasks** (`subset.txt`), chosen by `scripts/select_subset.py` with seed 20261214, stratified by task difficulty (easy 5, medium 16, hard 9). The 5 tasks that ended in `test_timeout` for **both** systems at every effort in the paper (Table 10: build-initramfs-qemu, swe-bench-astropy-1/2, swe-bench-fsspec, swe-bench-langcodes) are excluded because they are unscorable for both and only add cost. Reason: time budget of a single day (hackathon deadline).
2. **Low statistical power.** With N = 30 the paired sign test can only detect large accuracy gaps; a "not significantly fewer" result is weak evidence of parity. The token-ratio criterion is much less affected by N.
3. **Hardware / concurrency.** One 8 vCPU / 15 GB Linux VM with local Docker, SPELL and Codex running at the same time with 2 tasks in flight each (paper: e2-standard-8 VMs, 4 tasks in flight, one system at a time). This can change wall-clock-bound outcomes (timeouts) but not token accounting.
4. **Model snapshot.** We call `gpt-5.4` through the OpenAI API today (Dec 2026); the paper ran earlier in 2026, so the served snapshot may differ.
5. **terminal-bench** CLI 0.2.18 (paper does not pin a version).

## How to run

```bash
./setup.sh                                   # docker, uv, upstream @1c2885d5, spell @v0.1.0, tb 0.2.18, dataset
export OPENAI_API_KEY=...                    # never committed
TASKS=smoke.txt RUN_ID=smoke ./run.sh        # 2-task smoke test, both agents
./run.sh                                     # full 30-task subset -> results/summary.{json,md}, results.json
python app.py                                # local viewer
```

Outputs: `results/raw/*.jsonl` (one record per task and agent, with token breakdown, cost, pass/fail), `results/tb_runs/` (full Terminal-Bench logs per task), `results/traces/` (SPELL traces), `logs/` (runner output), `results/summary.*`, `results/per_task.csv`, `results.json`.

Total tokens = uncached input + cached input + cache-write input + visible output + reasoning output (paper App. C.6).

## Failed runs

Everything that did not count is kept, not deleted:

- results/failed_runs/smoke-429/: the 2-task smoke (hello-world, fibonacci-server) run on 2026-12-14 ~09:42-09:51 GT with a first OpenAI key on the **free tier** (10,000 tokens/min for gpt-5.4). Both agents hit HTTP 429 mid-run and tasks were recorded as unknown_agent_error (SPELL hello-world passed its tests before the error). The result of this smoke is not part of the verdict. Cause: rate limit of the API key, not the method.
- Any task in the main run that ends in error or timeout is kept in results/tb_runs and counted as unresolved, as in the paper.

## Integrity

- PREREGISTRATION.md + PREREG.sha256: claim, falsification rule, subset and analysis code were frozen (SHA-256) before any main-run result was read. The preregistration was written ~2 minutes after the run launched, and the frozen files predate the launch. Changes would be listed in AMENDMENTS.md.
- publish.sh runs scripts/check_integrity.py (hashes unchanged; README verdict == results.json verdict) and scripts/scan.py (removes auth.json/.codex*/.env/keys; redacts API-key shapes, Bearer tokens, JWTs, org-/user- ids, e-mails, private IPs and home paths; fails on any leftover or long base64 blob) before anything leaves the machine. The redaction counts are published in REDACTION_REPORT.md.
- scripts/export_traces.py builds a redacted agent-trace dataset folder (tag format:agent-traces) from the SPELL traces and Codex/SPELL agent logs. It does not upload unless run with --upload.
- The session trace of the AI agent that wrote this harness is not included here; it has to be exported from that agent's own session file.

## Build entry: Explainer

`app.py` is a single-page Gradio explainer: why a ~7x token gap is only a <2x cost gap (cached input is billed at 1/10), with the paper's per-task token breakdown (Table 12) next to our measured per-task tokens, cost and pass/fail for both agents. Before results exist it shows an explicit placeholder.

### Why I chose this concept

_TODO (Luis): in your own words, why this concept, what was confusing about it, and how the Space explains it._

## Environment

`upstream/uv.lock` (pinned upstream env), terminal-bench 0.2.18, Docker 26.1.5, Codex CLI 0.120.0 (installed inside each task container), Spell v0.1.0 (Clojure, installed inside each task container), Space: `requirements.txt`.
