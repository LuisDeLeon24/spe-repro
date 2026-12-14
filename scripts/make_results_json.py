#!/usr/bin/env python3
"""Write the hackathon's recommended results.json from results/summary.json."""
import json
from pathlib import Path
root = Path(__file__).resolve().parents[1]
s = json.loads((root / "results" / "summary.json").read_text())
r = s["token_ratio_codex_over_spell"]
out = {
    "claim_id": "2605.06898/table-6",
    "metric": "total-token ratio Codex CLI / SPELL (Terminal-Bench 1.1, GPT-5.4, medium effort)",
    "reported": round(s["paper_token_ratio"], 2),
    "measured": round(r, 2) if r else None,
    "threshold": 3.0,
    "reported_resolved": {"spell": "36/80", "codex": "39/80"},
    "measured_resolved": {"spell": f"{s['spell']['resolved']}/{s['subset_n']}", "codex": f"{s['codex']['resolved']}/{s['subset_n']}"},
    "reported_cost_usd": {"spell": 25.72, "codex": 46.96},
    "measured_cost_usd": {"spell": s["spell"]["cost_usd"], "codex": s["codex"]["cost_usd"]},
    "sign_test_p": s["paired"]["sign_test_p_two_sided"],
    "subset": f"{s['subset_n']} of 80 tasks (reduced, seed 20261214, difficulty-stratified)",
    "verdict": s["verdict"],
    "entrypoint": "run.sh",
    "hardware": "1x Linux VM, 8 vCPU / 15 GB RAM, local Docker 26.1",
}
(root / "results.json").write_text(json.dumps(out, indent=2))
print(json.dumps(out, indent=2))
