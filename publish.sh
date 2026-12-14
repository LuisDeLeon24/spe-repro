#!/usr/bin/env bash
# Publish (PRIVATE) to GitHub LuisDeLeon24/spe-repro and, unless SKIP_HF=1, HF Space <hf-user>/spe-repro.
# Needs GITHUB_TOKEN (repo scope); HF_TOKEN (write) only for the Space. Idempotent: first run creates the repo
# (main = initial README) + branch spe-harness + PR (never merged); later runs add commits to spe-harness.
#   PUBLISH_RESULTS=0  -> publish code/docs and results/failed_runs only (no live results/logs)
#   SKIP_HF=1          -> GitHub only
#   COMMIT_MSG="..."   -> commit message
set -euo pipefail
cd "$(dirname "$0")"
: "${GITHUB_TOKEN:?}"
SKIP_HF="${SKIP_HF:-0}"; PUBLISH_RESULTS="${PUBLISH_RESULTS:-1}"
[ "$SKIP_HF" = 1 ] || : "${HF_TOKEN:?}"
unset HF_ENDPOINT    # always huggingface.co, never a mirror
GH_OWNER="${GH_OWNER:-LuisDeLeon24}"; NAME="${NAME:-spe-repro}"; BRANCH="${BRANCH:-spe-harness}"
COMMIT_MSG="${COMMIT_MSG:-SPE repro harness/results}"
STAGE="$(mktemp -d)"; WORK="$(mktemp -d)"; trap 'rm -rf "$STAGE" "$WORK"' EXIT

# 0) integrity: frozen prereg hashes + README verdict == results.json
python3 scripts/check_integrity.py

# 1) stage publishable files (no clones, no dataset, no credentials)
EXC=(--exclude upstream --exclude spell --exclude tbdata --exclude .git --exclude __pycache__ --exclude .env
     --exclude .codex-bench --exclude .codex --exclude .codex-clean-home --exclude auth.json --exclude '*.pem'
     --exclude '*.key' --exclude id_rsa --exclude .netrc --exclude .git-credentials --exclude trace_dataset --exclude 'spell_rr_*')
if [ "$PUBLISH_RESULTS" = 0 ]; then
  RES=(--include /results/ --include '/results/failed_runs/***' --exclude '/results/*' --exclude '/logs/*' --exclude /results.json)
else
  RES=()
fi
rsync -a --copy-links "${RES[@]}" "${EXC[@]}" --max-size=45m ./ "$STAGE/"
mkdir -p "$STAGE/env"
cp upstream/uv.lock "$STAGE/env/upstream-uv.lock"
uv pip freeze --python upstream/.venv/bin/python > "$STAGE/env/host-venv-freeze.txt" 2>/dev/null
printf 'spell-benchmarking %s\nspell %s\n' "$(git -C upstream rev-parse HEAD)" "$(git -C spell rev-parse HEAD)" > "$STAGE/env/pins.txt"

# 2) redact + secret scan on the staged copy (originals untouched); aborts on any leftover
python3 scripts/scan.py "$STAGE" --report REDACTION_REPORT.md

if [ "${DRY_RUN:-0}" = 1 ]; then echo "DRY_RUN: staged files:"; (cd "$STAGE" && find . -type f | sed "s#^./##" | sort | head -80; du -sh .); exit 0; fi

# 3) GitHub (private repo, PR not merged)
API=https://api.github.com; H=(-H "Authorization: Bearer $GITHUB_TOKEN" -H "Accept: application/vnd.github+json")
code=$(curl -s -o /dev/null -w '%{http_code}' "${H[@]}" "$API/repos/$GH_OWNER/$NAME")
if [ "$code" = 404 ]; then
  curl -sf "${H[@]}" -X POST "$API/user/repos" -d "{\"name\":\"$NAME\",\"private\":true,\"description\":\"Reproduction of arXiv 2605.06898 Table 6 (SPELL vs Codex CLI, Terminal-Bench 1.1)\"}" >/dev/null
  echo "created private repo $GH_OWNER/$NAME"
fi
export GIT_ASKPASS="$PWD/scripts/askpass.sh" GIT_TERMINAL_PROMPT=0
REMOTE="https://x-access-token@github.com/$GH_OWNER/$NAME.git"
if git ls-remote --exit-code "$REMOTE" refs/heads/main >/dev/null 2>&1; then
  git clone -q "$REMOTE" "$WORK/r"
else
  git init -q -b main "$WORK/r"
  printf '# spe-repro\n\nReproduction of "Self-Programmed Execution for Language-Model Agents" (arXiv 2605.06898), Table 6: SPELL vs Codex CLI on Terminal-Bench 1.1 (GPT-5.4, medium effort).\n\nThe harness, logs and verdict live in the PR branch %s until reviewed.\n' "$BRANCH" > "$WORK/r/README.md"
  git -C "$WORK/r" add README.md
  git -C "$WORK/r" -c user.name="LuisDeLeon24" -c user.email="LuisDeLeon24@users.noreply.github.com" commit -qm "Initial README"
  git -C "$WORK/r" remote add origin "$REMOTE"
  git -C "$WORK/r" push -q origin main
fi
cd "$WORK/r"
if git ls-remote --exit-code origin "refs/heads/$BRANCH" >/dev/null 2>&1; then
  git fetch -q origin "$BRANCH" && git checkout -q -B "$BRANCH" "origin/$BRANCH"
else
  git checkout -q -b "$BRANCH"
fi
find . -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +
rsync -a "$STAGE/" ./
git add -A
if ! git diff --cached --quiet; then
  git -c user.name="LuisDeLeon24" -c user.email="LuisDeLeon24@users.noreply.github.com" commit -qm "$COMMIT_MSG"
  git push -q origin "$BRANCH"
fi
echo "branch $BRANCH @ $(git rev-parse HEAD)"; echo "main @ $(git rev-parse origin/main)"
if grep -q "$GITHUB_TOKEN" .git/config 2>/dev/null; then echo "WARNING: token in .git/config"; fi
cd - >/dev/null
pr=$(curl -s "${H[@]}" "$API/repos/$GH_OWNER/$NAME/pulls?head=$GH_OWNER:$BRANCH&state=open" | python3 -c 'import sys,json;d=json.load(sys.stdin);print(d[0]["html_url"] if d else "")')
if [ -z "$pr" ]; then
  pr=$(curl -sf "${H[@]}" -X POST "$API/repos/$GH_OWNER/$NAME/pulls" \
    -d "{\"title\":\"SPE (2605.06898) Table 6 reproduction harness\",\"head\":\"$BRANCH\",\"base\":\"main\",\"body\":\"Harness, subset, logs and verdict. Do not merge until Luis reviews.\"}" \
    | python3 -c 'import sys,json;print(json.load(sys.stdin)["html_url"])')
fi
echo "GitHub PR (not merged): $pr"

# 4) Hugging Face Space (private)
if [ "$SKIP_HF" = 1 ]; then echo "SKIP_HF=1: Space not created"; exit 0; fi
uv run -q --with huggingface_hub python - "$STAGE" "$NAME" <<'PY'
import sys
from huggingface_hub import HfApi
stage, name = sys.argv[1], sys.argv[2]
api = HfApi()
user = api.whoami()["name"]
repo_id = f"{user}/{name}"
api.create_repo(repo_id, repo_type="space", space_sdk="gradio", private=True, exist_ok=True)
assert api.space_info(repo_id).private, "Space is not private; refusing to upload"
api.upload_folder(folder_path=stage, repo_id=repo_id, repo_type="space", commit_message="SPE repro: harness/results")
print(f"HF Space (private): https://huggingface.co/spaces/{repo_id}")
PY
