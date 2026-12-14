# SPE (arXiv 2605.06898) Table 6 reproduction — VERIFIED

Reduced subset: **30/80** Terminal-Bench 1.1 tasks (seeded, stratified). GPT-5.4, medium effort, 1 trial/task.

| | Paper SPELL (80) | Paper Codex (80) | Ours SPELL | Ours Codex |
|---|---|---|---|---|
| Resolved | 36/80 | 39/80 | 12/30 | 14/30 |
| Total tokens | 6.96M | 51.14M | 2.35M | 18.51M |
| Cost (USD) | 25.72 | 46.96 | 7.09 | 18.14 |

Token ratio Codex/SPELL: **7.86x** (paper 7.35x; threshold 3x)
Paired: both 12, SPELL-only 0, Codex-only 2, neither 16; exact sign test p = 0.5

Reasons:
- token ratio 7.86x >= 3x and no significant accuracy loss (p=0.5)
- caveat: N=30 (reduced subset); the sign test has low power, so 'not significantly fewer' is weak evidence
