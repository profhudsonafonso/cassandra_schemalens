#!/usr/bin/env bash
# Step 12 (machine B) repository hash manifest: every file of the working tree EXCEPT .git/, .venv/ and the three Step 12
# folders this machine may write. Steps 1-11 (including step10_tpcx_S2_hostB) are protected. usage: repo_hashes.sh OUT
set -euo pipefail
cd /home/hudson_sudo/Documents/schemalens/schemalens_cassandra/cassandra_schemalens
T=./scales_benchmarks/tsdb
find . -path ./.git -prune -o -path ./.venv -prune -o -path "$T/step12_tpcx_S2_full_hostB" -prune -o -path "$T/step12_tsbs_S3_preload_hostB" -prune \
  -o -path "$T/step12_tpcx_final_report" -prune -o -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > "$1"
echo "files=$(wc -l < "$1") head=$(git rev-parse HEAD)"
