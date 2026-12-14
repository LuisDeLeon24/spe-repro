#!/usr/bin/env python3
"""Build a redacted agent-trace dataset folder from the experiment runs.

usage: python3 scripts/export_traces.py [--out trace_dataset] [--upload --repo-id USER/NAME]

Collects, per task and agent: SPELL traces (results/traces), agent stdout/stderr, the tb command file and
result.json (token/cost accounting), plus the failed runs. Runs scripts/scan.py on the folder (redaction +
blocking scan) and writes a dataset card tagged format:agent-traces.
NOTHING is uploaded unless --upload is passed (and HF_TOKEN is set). Uploads are private unless --public.
NOTE: this exports the traces of the benchmarked agents (SPELL, Codex CLI). The session file of the AI agent
that built the harness must be exported separately from that agent.
"""
import argparse, os, shutil, subprocess, sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
ap = argparse.ArgumentParser()
ap.add_argument("--out", default=str(root / "trace_dataset"))
ap.add_argument("--upload", action="store_true")
ap.add_argument("--repo-id")
ap.add_argument("--public", action="store_true")
a = ap.parse_args()
out = Path(a.out)
if out.exists():
    shutil.rmtree(out)
out.mkdir(parents=True)

KEEP = {"stdout.txt", "stderr.txt", "result.json", "commands.txt", "results.json"}
n = 0
for tb in sorted((root / "results").glob("**/tb_runs/*")):
    rel = tb.relative_to(root / "results")
    for f in tb.rglob("*"):
        if f.is_file() and (f.name in KEEP or f.suffix == ".log" and f.parent.name == "sessions") and ".cast" not in f.name:
            dst = out / "runs" / rel / f.relative_to(tb)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dst); n += 1
for tr in [root / "results" / "traces", root / "results" / "failed_runs"]:
    if tr.exists():
        for f in tr.rglob("*"):
            if f.is_file() and "tb_runs" not in f.parts:
                dst = out / "traces" / f.relative_to(root / "results")
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, dst); n += 1
(out / "README.md").write_text("""---
tags:
  - format:agent-traces
  - neurips-2026
  - arxiv:2605.06898
license: cc-by-4.0
---
# Agent traces: SPE (arXiv 2605.06898) Table 6 reproduction

Traces and logs of the two benchmarked agents (SPELL, Codex CLI v0.120.0; GPT-5.4, medium effort) on a reduced
30-task Terminal-Bench 1.1 subset, including failed runs (results of the free-tier smoke are under traces/failed_runs).
Redacted automatically (API-key shapes, Bearer tokens, JWTs, org/user ids, e-mails, home paths); see REDACTION_REPORT.md.
Code, results and verdict: the reproduction repo/Space (spe-repro).
This is not the session log of the coding agent that built the harness.
""")
print("collected", n, "files ->", out)
rc = subprocess.call([sys.executable, str(root / "scripts" / "scan.py"), str(out), "--report", "REDACTION_REPORT.md"])
if rc != 0:
    sys.exit(rc)
if a.upload:
    if not (a.repo_id and os.environ.get("HF_TOKEN")):
        sys.exit("--upload needs --repo-id and HF_TOKEN")
    os.environ.pop("HF_ENDPOINT", None)
    from huggingface_hub import HfApi
    api = HfApi()
    api.create_repo(a.repo_id, repo_type="dataset", private=not a.public, exist_ok=True)
    api.upload_folder(folder_path=str(out), repo_id=a.repo_id, repo_type="dataset", commit_message="agent traces (redacted)")
    print("uploaded", a.repo_id, "(public)" if a.public else "(private)")
else:
    print("dry run: not uploaded (pass --upload --repo-id USER/NAME)")
