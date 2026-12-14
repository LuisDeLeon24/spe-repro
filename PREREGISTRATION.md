# Preregistration (frozen; hashes in PREREG.sha256)

Written 2026-12-14 about 10:05 GT (UTC-6). The main run was launched at 09:59 GT, so **this file was written ~6 minutes after launch and before any main-run result was read or analysed**. The frozen code and subset files were not modified after 09:09 GT (file mtimes: subset.txt/subset.json/select_subset.py/analyze.py 08:55, run_tb.py 09:09). The smoke run (2 tasks, free-tier rate limit) is kept under results/failed_runs and is not part of the result.

**Claim.** arXiv 2605.06898, Table 6, Terminal-Bench 1.1 (terminal-bench-core==0.1.1), GPT-5.4, medium effort: SPELL 6.96M tokens / $25.72 / 36 of 80 vs Codex CLI 51.14M tokens / $46.96 / 39 of 80.

**Falsified if** (hackathon claim card): SPELL does not use at least 3x fewer total tokens than Codex CLI, or SPELL solves significantly fewer tasks (exact two-sided paired sign test over decisive tasks, p < 0.05).

**Design.** 30 of 80 tasks, seed 20261214, proportional allocation over difficulty (easy 5, medium 16, hard 9), excluding the 5 tasks that hit test_timeout for both systems in the paper (Table 10). One trial per task, both agents on the same tasks. Total tokens = uncached + cached + cache-write input + visible + reasoning output. Errors and timeouts count as unresolved (paper convention).

**Verdict rule (scripts/analyze.py).** INCONCLUSIVE if fewer than 15 paired tasks or zero tokens for either side; else FALSIFIED if token ratio (Codex/SPELL) < 3; else FALSIFIED if Codex-only wins exceed SPELL-only wins with p < 0.05; else VERIFIED (with the low-power caveat).

**Budget rule.** Abort the main run if projected spend exceeds $55.

Amendments, if any, go in AMENDMENTS.md with a time, never here.
