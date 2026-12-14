#!/usr/bin/env python3
"""Pre-publish integrity checks on the working repo (before staging/redaction).

1. PREREG.sha256: the preregistration, subset and analysis code are unchanged since they were frozen.
2. If results.json exists: README verdict, results.json verdict and results/summary.json verdict must be identical.
   If it does not exist: README must still say PENDING (no verdict claimed without data).
"""
import hashlib, json, re, sys
from pathlib import Path
root = Path(__file__).resolve().parents[1]
ok = True
def fail(msg):
    global ok
    ok = False
    print("INTEGRITY FAIL:", msg)

hf = root / "PREREG.sha256"
if not hf.exists():
    fail("PREREG.sha256 missing")
else:
    for line in hf.read_text().splitlines():
        if not line.strip():
            continue
        digest, name = line.split(None, 1)
        name = name.strip().lstrip("*")
        p = root / name
        if not p.exists():
            fail("missing frozen file " + name)
        elif hashlib.sha256(p.read_bytes()).hexdigest() != digest:
            fail("frozen file changed since preregistration: " + name + " (record it in AMENDMENTS.md and re-freeze deliberately)")

readme = (root / "README.md").read_text()
m = re.search(r"\*\*Verdict:\s*(VERIFIED|FALSIFIED|INCONCLUSIVE|PENDING)\b", readme)
rj = root / "results.json"
sj = root / "results" / "summary.json"
if not m:
    fail("README has no '**Verdict: ...**' line")
elif rj.exists():
    v = json.loads(rj.read_text())["verdict"]
    if m.group(1) != v:
        fail("README verdict %s != results.json verdict %s" % (m.group(1), v))
    if sj.exists() and json.loads(sj.read_text())["verdict"] != v:
        fail("results/summary.json verdict differs from results.json")
else:
    if m.group(1) != "PENDING":
        fail("README claims %s but there is no results.json" % m.group(1))
print("integrity ok" if ok else "integrity FAILED")
sys.exit(0 if ok else 1)
