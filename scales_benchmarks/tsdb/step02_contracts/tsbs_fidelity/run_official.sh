#!/usr/bin/env bash
# Runs the OFFICIAL tsbs_generate_queries @ 8323e59c (cpu-only) in a disposable golang container (no Cassandra,
# no data generation) and decodes the queries to JSON. Also copies the upstream query-construction sources as evidence.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMMIT=8323e59c74027b108f4ad5ec5d3e498b0101a02e
mkdir -p "$HERE/official_raw" "$HERE/upstream_src"
docker run --rm --cpuset-cpus 16-23 -v "$HERE":/out golang:1.22.5 bash -c "
set -e
go install github.com/timescale/tsbs/cmd/tsbs_generate_queries@$COMMIT >/dev/null 2>&1
mkdir /w && cd /w && go mod init dec >/dev/null 2>&1 && go get github.com/timescale/tsbs@$COMMIT >/dev/null 2>&1
cp /out/decode_queries.go . && go get github.com/timescale/tsbs/pkg/query@$COMMIT >/dev/null 2>&1 && go mod tidy >/dev/null 2>&1 && go build -o /tmp/dec .
: > /out/official_raw/failures.txt
for fmt in timescaledb cassandra; do
 for q in single-groupby-1-1-1 single-groupby-1-1-12 single-groupby-1-8-1 single-groupby-5-1-1 single-groupby-5-1-12 single-groupby-5-8-1 cpu-max-all-1 cpu-max-all-8 cpu-max-all-32-24 double-groupby-1 double-groupby-5 double-groupby-all high-cpu-all high-cpu-1 lastpoint groupby-orderby-limit; do
  if tsbs_generate_queries --use-case=cpu-only --seed=20261118 --scale=40 --timestamp-start=2020-01-01T00:00:00Z --timestamp-end=2020-01-02T12:00:00Z --queries=20 --query-type=\$q --format=\$fmt > /tmp/q.gob 2>/tmp/err; then
    /tmp/dec \$fmt /tmp/q.gob > /out/official_raw/\${fmt}__\$q.jsonl
  else echo \"\$fmt \$q: \$(tail -1 /tmp/err)\" >> /out/official_raw/failures.txt; fi
 done
done
M=\$(go list -m -f '{{.Dir}}' github.com/timescale/tsbs)
for f in cmd/tsbs_generate_queries/uses/devops/common.go cmd/tsbs_generate_queries/uses/devops/single_groupby.go cmd/tsbs_generate_queries/uses/devops/max_all_cpu.go cmd/tsbs_generate_queries/uses/devops/groupby.go cmd/tsbs_generate_queries/uses/devops/high_cpu.go cmd/tsbs_generate_queries/uses/devops/lastpoint.go cmd/tsbs_generate_queries/uses/devops/groupby_orderby_limit.go cmd/tsbs_generate_queries/databases/timescaledb/devops.go cmd/tsbs_generate_queries/databases/cassandra/devops.go internal/utils/time_interval.go pkg/data/usecases/devops/cpu.go pkg/data/usecases/devops/cpu_only_generate_data.go pkg/data/usecases/common/simulator.go; do
  [ -f \$M/\$f ] && cp \$M/\$f /out/upstream_src/\$(echo \$f | tr / _) || echo \"missing \$f\" >> /out/official_raw/failures.txt
done
go version > /out/official_raw/go_version.txt
chown -R $(id -u):$(id -g) /out/official_raw /out/upstream_src
"
cat "$HERE/official_raw/failures.txt"; ls "$HERE/official_raw" | wc -l
