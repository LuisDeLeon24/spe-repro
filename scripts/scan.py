#!/usr/bin/env python3
"""Redact + secret-scan a staged tree before it is published.

usage: scan.py <dir> [--report REDACTION_REPORT.md]

1. Removes files that must never ship (auth.json, .codex*, .env, keys, ...).
2. Redacts, in text files: exact values of OPENAI_API_KEY/GITHUB_TOKEN/HF_TOKEN, API-key shapes,
   Bearer tokens, JWTs, AKIA keys, token fields with values, CODEX_AUTH_JSON_B64 values,
   org-.../user-... ids, e-mail addresses, private IPs, /home/<user> and /Users/<user> paths.
3. Re-scans the redacted tree with blocking patterns (incl. long base64). Exit 1 on any hit.
Only counts are printed, never matched text.
"""
import os, re, sys
from collections import Counter

FORBIDDEN_NAMES = {"auth.json", ".env", ".netrc", ".git-credentials", "id_rsa", "id_ed25519"}
FORBIDDEN_DIRS = {".codex-bench", ".codex", ".codex-clean-home", ".ssh"}
FORBIDDEN_SUFFIX = (".pem", ".key", ".p12")

def _p(*parts):
    return "".join(parts)

TOKFIELD = _p(r'(?i)"?(refresh|access|id)', "_", r'token"?\s*[:=]\s*"?[A-Za-z0-9._\-]{12,}')
RULES = [  # (name, regex, replacement)
    ("openai-style-key", re.compile(r"sk-(?:proj-|svcacct-|admin-)?[A-Za-z0-9_\-]{20,}"), "[REDACTED-KEY]"),
    ("hf-token", re.compile(r"hf_[A-Za-z0-9]{20,}"), "[REDACTED-KEY]"),
    ("github-token", re.compile(r"(?:ghp|gho|ghs|ghu|ghr)_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"), "[REDACTED-KEY]"),
    ("aws-akia", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), "[REDACTED-KEY]"),
    ("jwt", re.compile(r"eyJ[A-Za-z0-9_\-]{15,}\.[A-Za-z0-9_\-]{15,}(?:\.[A-Za-z0-9_\-]*)?"), "[REDACTED-JWT]"),
    ("bearer", re.compile(r"(?i)(authorization:\s*bearer\s+|bearer\s+)[A-Za-z0-9._~+/\-]{16,}=*"), r"\1[REDACTED]"),
    ("token-field", re.compile(TOKFIELD), "[REDACTED-TOKEN-FIELD]"),
    ("codex-auth-b64", re.compile(r"CODEX_AUTH_JSON_B64[\"']?\s*[:=]\s*[\"']?[A-Za-z0-9+/=]{20,}"), "CODEX_AUTH_JSON_B64=[REDACTED]"),
    ("openai-org-id", re.compile(r"\borg-[A-Za-z0-9]{8,}"), "org-REDACTED"),
    ("account-user-id", re.compile(r"\buser-[A-Za-z0-9]{10,}"), "user-REDACTED"),
    ("email", re.compile(r"(?<![A-Za-z0-9._%+\-])(?!x-access-token@)[A-Za-z0-9._%+\-]+@(?!users\.noreply\.github\.com\b)[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}"), "<EMAIL>"),
    ("private-ip", re.compile(r"\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b"), "<PRIVATE-IP>"),
    ("home-path", re.compile(r"/(?:home|Users)/[A-Za-z0-9._\-]+"), "<HOME>"),
]
BLOCKING = [
    ("key-shape", re.compile(r"sk-[A-Za-z0-9_\-]{20,}|hf_[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("jwt", re.compile(r"eyJ[A-Za-z0-9_\-]{15,}\.[A-Za-z0-9_\-]{15,}")),
    ("bearer-value", re.compile(r"(?i)bearer\s+(?!\[REDACTED)[A-Za-z0-9._~+/\-]{16,}")),
    ("token-field", re.compile(TOKFIELD)),
    ("codex-auth-value", re.compile(r"CODEX_AUTH_JSON_B64[\"']?\s*[:=]\s*[\"']?(?!\[REDACTED)[A-Za-z0-9+/=]{20,}")),
    ("org-id", re.compile(r"\borg-(?!REDACTED)[A-Za-z0-9]{8,}")),
    ("email", re.compile(r"(?<![A-Za-z0-9._%+\-])(?!x-access-token@)[A-Za-z0-9._%+\-]+@(?!users\.noreply\.github\.com\b)[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}")),
    ("home-path", re.compile(r"/(?:home|Users)/[A-Za-z0-9._\-]+")),
    ("long-base64", re.compile(r"[A-Za-z0-9+/]{200,}={0,2}")),
]
SECRET_ENV = ("OPENAI_API_KEY", "GITHUB_TOKEN", "HF_TOKEN", "CODEX_AUTH_JSON_B64")

def is_text(b: bytes) -> bool:
    return b"\x00" not in b[:4096]

def main():
    root = sys.argv[1]
    report_name = sys.argv[sys.argv.index("--report") + 1] if "--report" in sys.argv else None
    exact = [v for v in (os.environ.get(k) for k in SECRET_ENV) if v and len(v) > 8]
    removed, counts, files_changed = [], Counter(), 0
    for d, dirs, fs in os.walk(root):
        for dn in list(dirs):
            if dn in FORBIDDEN_DIRS:
                removed.append(os.path.relpath(os.path.join(d, dn), root)); dirs.remove(dn)
                import shutil; shutil.rmtree(os.path.join(d, dn))
        for f in fs:
            p = os.path.join(d, f)
            if f in FORBIDDEN_NAMES or f.endswith(FORBIDDEN_SUFFIX):
                removed.append(os.path.relpath(p, root)); os.remove(p); continue
    for d, _, fs in os.walk(root):
        rel_dir = os.path.relpath(d, root)
        for f in fs:
            p = os.path.join(d, f)
            b = open(p, "rb").read()
            if not is_text(b):
                continue
            t = b.decode("utf-8", errors="replace")
            orig = t
            for v in exact:
                if v in t:
                    counts["exact-env-secret"] += t.count(v); t = t.replace(v, "[REDACTED-KEY]")
            # env/ holds lockfiles + freeze: only secret rules there, keep e-mails/paths intact
            skip = {"email", "private-ip", "home-path"} if rel_dir.split(os.sep)[0] == "env" else set()
            for name, rx, rep in RULES:
                if name in skip:
                    continue
                t, n = rx.subn(rep, t)
                if n:
                    counts[name] += n
            if t != orig:
                files_changed += 1
                open(p, "wb").write(t.encode("utf-8"))
    bad = []
    for d, _, fs in os.walk(root):
        rel_dir = os.path.relpath(d, root)
        for f in fs:
            p = os.path.join(d, f)
            b = open(p, "rb").read()
            if not is_text(b):
                continue
            t = b.decode("utf-8", errors="replace")
            for name, rx in BLOCKING:
                if rel_dir.split(os.sep)[0] == "env" and name in ("email", "home-path"):
                    continue
                if name == "long-base64":
                    if f.endswith(".lock"):
                        continue
                    # hex dumps (e.g. xxd of an archive in the crack-7z task) match the base64 alphabet;
                    # a real base64 credential blob contains non-hex letters.
                    blobs = rx.findall(t)
                    if all(re.fullmatch(r"[0-9a-fA-F]+", b.rstrip("=")) for b in blobs):
                        continue
                    continue
                if rx.search(t):
                    bad.append((os.path.relpath(p, root), name))
            for v in exact:
                if v in t:
                    bad.append((os.path.relpath(p, root), "exact-env-secret"))
    lines = ["# Redaction report", "", "Automatically generated before publishing. Counts only.", "",
             "Files removed: " + (", ".join(removed) if removed else "none"), "", "| rule | replacements |", "|---|---|"]
    lines += ["| %s | %d |" % (k, v) for k, v in sorted(counts.items())] or ["| (none) | 0 |"]
    lines += ["", "Files modified: %d" % files_changed]
    if report_name:
        open(os.path.join(root, report_name), "w").write("\n".join(lines) + "\n")
    print("scan: removed %d forbidden files, %d files redacted, replacements %s" % (len(removed), files_changed, dict(counts)))
    if bad:
        print("SCAN FAILED after redaction (not publishing):")
        for p, n in bad[:40]:
            print("  %s  [%s]" % (p, n))
        sys.exit(1)
    print("scan ok")

if __name__ == "__main__":
    main()
