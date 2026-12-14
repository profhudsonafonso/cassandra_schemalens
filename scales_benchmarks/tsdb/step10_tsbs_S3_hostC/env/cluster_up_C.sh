#!/usr/bin/env bash
# Exact replica of capsule cluster/NODE_RUN_SPEC.md (machine A). Sequential start, seed first.
set -euo pipefail
IMG=cassandra@sha256:25f6a4d5c258fa7295cb4f4ccd7d94a21e565a1040ba1c205455fc11ff8041fc
L=campaign=sl_scales_tsdb_rf3
docker network inspect sl_scales_tsdb_rf3_net >/dev/null 2>&1 || docker network create --label $L --subnet 172.31.250.0/24 --gateway 172.31.250.1 sl_scales_tsdb_rf3_net
declare -A IP=([1]=172.31.250.11 [2]=172.31.250.12 [3]=172.31.250.13) CPU=([1]=0-3 [2]=4-7 [3]=12-15)
for i in 1 2 3; do
  n=sl_scales_tsdb_rf3_n$i
  docker volume create --label $L ${n}_data >/dev/null
  docker run -d --name $n --label $L --network sl_scales_tsdb_rf3_net --ip ${IP[$i]} \
    --cpuset-cpus ${CPU[$i]} --memory 6g --memory-swap 6g \
    -e MAX_HEAP_SIZE=2G -e HEAP_NEWSIZE=400M -e CASSANDRA_CLUSTER_NAME=sl_scales_tsdb_rf3 \
    -e CASSANDRA_SEEDS=172.31.250.11 -e CASSANDRA_ENDPOINT_SNITCH=GossipingPropertyFileSnitch -e CASSANDRA_DC=dc1 -e CASSANDRA_RACK=rack1 \
    -v ${n}_data:/var/lib/cassandra $IMG
  t0=$(date +%s)
  until [ "$(docker exec sl_scales_tsdb_rf3_n1 nodetool status 2>/dev/null | grep -c '^UN')" = "$i" ]; do
    sleep 5; [ $(( $(date +%s) - t0 )) -lt 900 ] || { echo "timeout n$i"; exit 1; }
  done
  echo "$n UN after $(( $(date +%s) - t0 )) s"
done
docker exec sl_scales_tsdb_rf3_n1 nodetool status
