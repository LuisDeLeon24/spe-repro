#!/usr/bin/env bash
# Publish (PRIVATE) to GitHub LuisDeLeon24/spe-repro and HF Space <hf-user>/spe-repro.
# Needs GITHUB_TOKEN (repo scope) and HF_TOKEN (write) in the environment. Idempotent:
# first run creates repo (main = initial README), branch spe-harness + PR (not merged),
# and the private Space; later runs push new commits to spe-harness and re-upload the Space.
set -euo pipefail
cd "$(dirname "$0")"
: "${GITHUB_TOKEN:?}" ; : "${HF_TOKEN:?}"
unset HF_ENDPOINT    # always huggingface.co, never a mirror
GH_OWNER="${GH_OWNER:-LuisDeLeon24}"; NAME="${NAME:-spe-repro}"; BRANCH="${BRANCH:-spe-harness}"
STAGE="$(mktemp -d)"; WORK="$(mktemp -d)"; trap 'rm -rf "$STAGE" "$WORK"' EXIT

# 1) stage publishable files (no upstream/spell clones, no dataset, no secrets)
rsync -a --copy-links --exclude upstream --exclude spell --exclude tbdata --exclude '.git' \
  --exclude '__pycache__' --exclude '.env' --max-size=45m ./ "$STAGE/"
mkdir -p "$STAGE/env"
cp upstream/uv.lock "$STAGE/env/upstream-uv.lock"
uv pip freeze --python upstream/.venv/bin/python > "$STAGE/env/host-venv-freeze.txt"
printf 'spell-benchmarking %s\nspell %s\n' "$(git -C upstream rev-parse HEAD)" "$(git -C spell rev-parse HEAD)" > "$STAGE/env/pins.txt"

# 2) secret scan: abort on any key-looking string or the literal token values
python3 - "$STAGE" <<'PY'
import os, re, sys
root = sys.argv[1]
vals = [os.environ.get(k) for k in ("OPENAI_API_KEY", "GITHUB_TOKEN", "HF_TOKEN")]
vals = [v for v in vals if v and len(v) > 8]
pat = re.compile(rb"(sk-(proj-)?[A-Za-z0-9_\-]{20,}|hf_[A-Za-z0-9]{30,}|ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})")
bad = []
for d, _, fs in os.walk(root):
    for f in fs:
        p = os.path.join(d, f)
        try: b = open(p, "rb").read()
        except Exception: continue
        if pat.search(b) or any(v.encode() in b for v in vals):
            bad.append(os.path.relpath(p, root))
if bad:
    print("SECRET SCAN FAILED, not publishing:", *bad[:20], sep="\n  "); sys.exit(1)
print("secret scan ok")
PY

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
  git -c user.name="LuisDeLeon24" -c user.email="LuisDeLeon24@users.noreply.github.com" commit -qm "SPE repro harness/results"
  git push -q origin "$BRANCH"
fi
cd - >/dev/null
pr=$(curl -s "${H[@]}" "$API/repos/$GH_OWNER/$NAME/pulls?head=$GH_OWNER:$BRANCH&state=open" | python3 -c 'import sys,json;d=json.load(sys.stdin);print(d[0]["html_url"] if d else "")')
if [ -z "$pr" ]; then
  pr=$(curl -sf "${H[@]}" -X POST "$API/repos/$GH_OWNER/$NAME/pulls" \
    -d "{\"title\":\"SPE (2605.06898) Table 6 reproduction harness\",\"head\":\"$BRANCH\",\"base\":\"main\",\"body\":\"Harness, subset, logs and verdict. Do not merge until Luis reviews.\"}" \
    | python3 -c 'import sys,json;print(json.load(sys.stdin)["html_url"])')
fi
echo "GitHub PR: $pr"

# 4) Hugging Face Space (private)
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
