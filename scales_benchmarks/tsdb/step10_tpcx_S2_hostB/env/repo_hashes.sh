#!/usr/bin/env bash
# Repository hash manifest: every git-tracked file + every untracked/ignored file of the working tree, EXCLUDING .venv/
# and scales_benchmarks/tsdb/step10_tpcx_S2_hostB/ (the only folder this campaign may write). usage: repo_hashes.sh OUT
set -euo pipefail
cd /home/hudson_sudo/Documents/schemalens/schemalens_cassandra/cassandra_schemalens
S=scales_benchmarks/tsdb/step10_tpcx_S2_hostB
find . -path ./.git -prune -o -path ./.venv -prune -o -path "./$S" -prune -o -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > "$1"
echo "files=$(wc -l < "$1") head=$(git rev-parse HEAD) status_lines=$(git status --porcelain | grep -v "$S" | wc -l)"
