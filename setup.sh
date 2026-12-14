#!/usr/bin/env bash
# Prepares a Linux host (Debian/Ubuntu, sudo) to run the reproduction. Idempotent.
set -euo pipefail
cd "$(dirname "$0")"
UPSTREAM_COMMIT=1c2885d5ac99f4a320e575b989686cc8bd31154a   # lukejoconnor/spell-benchmarking
SPELL_COMMIT=a3ce161a9f83bcb713310d96c26a95ac60978399      # lukejoconnor/spell v0.1.0, the version named in the paper (App. B)

if ! command -v docker >/dev/null; then
  sudo apt-get update -qq && sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq docker.io docker-compose
fi
docker info >/dev/null 2>&1 || { (sudo nohup dockerd >/tmp/dockerd.log 2>&1 &); sleep 6; sudo chmod 666 /var/run/docker.sock; }
# On hosts whose legacy iptables FORWARD policy is DROP (seen on our sandbox VM), compose
# networks (br-*) have no egress. Allow br-* forwarding, mirroring docker0's rules:
if sudo iptables-legacy -S FORWARD 2>/dev/null | grep -q -- '-P FORWARD DROP'; then
  sudo iptables-legacy -C DOCKER-USER -i br-+ ! -o br-+ -j ACCEPT 2>/dev/null || {
    sudo iptables-legacy -I DOCKER-USER 1 -i br-+ ! -o br-+ -j ACCEPT
    sudo iptables-legacy -I DOCKER-USER 1 -o br-+ -m conntrack --ctstate RELATED,ESTABLISHED -j ACCEPT
    sudo iptables-legacy -I DOCKER-USER 1 -i br-+ -o br-+ -j ACCEPT; }
fi
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh

[ -e upstream ] || git clone -q https://github.com/lukejoconnor/spell-benchmarking upstream
git -C upstream checkout -q "$UPSTREAM_COMMIT"
[ -d spell/.git ] || git clone -q https://github.com/lukejoconnor/spell spell
git -C spell checkout -q "$SPELL_COMMIT"

(cd upstream && uv sync -q && uv pip install -q terminal-bench==0.2.18)
upstream/.venv/bin/tb datasets download -d terminal-bench-core==0.1.1 --output-dir tbdata >/dev/null
upstream/.venv/bin/tb datasets download -d terminal-bench-core==0.1.1 >/dev/null   # warm tb cache once
echo "setup ok"
