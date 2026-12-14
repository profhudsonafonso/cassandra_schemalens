#!/usr/bin/env bash
# Exact replica of NODE_RUN_SPEC.md (machine A capsule). Sequential start: n1 (seed) -> UN, n2 -> UN, n3 -> UN.
set -euo pipefail
IMG=cassandra@sha256:25f6a4d5c258fa7295cb4f4ccd7d94a21e565a1040ba1c205455fc11ff8041fc
docker network create --label campaign=sl_scales_tsdb_rf3 --subnet 172.31.250.0/24 --gateway 172.31.250.1 sl_scales_tsdb_rf3_net
wait_un() { local n=$1; for i in $(seq 1 120); do c=$(docker exec sl_scales_tsdb_rf3_n1 nodetool status 2>/dev/null | grep -c '^UN' || true); [ "$c" -ge "$n" ] && { echo "$n node(s) UN after $((i*5))s"; return 0; }; sleep 5; done; echo "TIMEOUT waiting $n UN"; exit 1; }
for spec in "1 0-3 172.31.250.11" "2 4-7 172.31.250.12" "3 12-15 172.31.250.13"; do
  set -- $spec
  docker volume create --label campaign=sl_scales_tsdb_rf3 sl_scales_tsdb_rf3_n$1_data
  docker run -d --name sl_scales_tsdb_rf3_n$1 --label campaign=sl_scales_tsdb_rf3 --network sl_scales_tsdb_rf3_net --ip $3 \
    --cpuset-cpus $2 --memory 6g --memory-swap 6g \
    -e MAX_HEAP_SIZE=2G -e HEAP_NEWSIZE=400M -e CASSANDRA_CLUSTER_NAME=sl_scales_tsdb_rf3 \
    -e CASSANDRA_SEEDS=172.31.250.11 -e CASSANDRA_ENDPOINT_SNITCH=GossipingPropertyFileSnitch -e CASSANDRA_DC=dc1 -e CASSANDRA_RACK=rack1 \
    -v sl_scales_tsdb_rf3_n$1_data:/var/lib/cassandra $IMG
  wait_un $1
done
docker exec sl_scales_tsdb_rf3_n1 nodetool status
