# Amendments to the preregistration

No change to the subset, the analysis code or the verdict rule. Disclosure only.

- 2026-12-14 ~12:35 GT: after the run, we found that SPELL's token/cost usage is recorded as 0 for its two agent-timeout tasks (gpt2-codegolf, super-benchmark-upet). The harness kills SPELL at the 3600 s cap before it emits its usage summary, and no trace was extracted. The preregistered analysis counts these as 0 tokens, so the reported SPELL token total is an undercount and the 7.86x ratio is an upper bound. We did not re-run or estimate the missing usage. Even if each timed-out SPELL task had used as many tokens as Codex did on the same task (3.90M and 2.43M), the ratio would be about 18.51M / (2.35M + 6.33M) = 2.1x, so the direction of the bias matters; the true ratio lies somewhere between. This is reported as a limitation, not corrected.
