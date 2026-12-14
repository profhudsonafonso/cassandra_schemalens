#!/bin/bash
# Cria a rede e os 3 nós exatamente como capsule/cluster/NODE_RUN_SPEC.md (máquina A). Rodar com acesso ao Docker.
set -euo pipefail
IMG=cassandra@sha256:25f6a4d5c258fa7295cb4f4ccd7d94a21e565a1040ba1c205455fc11ff8041fc
L=campaign=sl_scales_tsdb_rf3
docker network inspect sl_scales_tsdb_rf3_net >/dev/null 2>&1 || docker network create --label $L --subnet 172.31.250.0/24 --gateway 172.31.250.1 sl_scales_tsdb_rf3_net
start_node() { # name ip cpuset expected_UN
  docker volume create --label $L ${1}_data >/dev/null
  docker run -d --name $1 --label $L --network sl_scales_tsdb_rf3_net --ip $2 \
    --cpuset-cpus $3 --memory 6g --memory-swap 6g \
    -e MAX_HEAP_SIZE=2G -e HEAP_NEWSIZE=400M -e CASSANDRA_CLUSTER_NAME=sl_scales_tsdb_rf3 \
    -e CASSANDRA_SEEDS=172.31.250.11 -e CASSANDRA_ENDPOINT_SNITCH=GossipingPropertyFileSnitch -e CASSANDRA_DC=dc1 -e CASSANDRA_RACK=rack1 \
    -v ${1}_data:/var/lib/cassandra $IMG
  for i in $(seq 1 120); do
    n=$(docker exec sl_scales_tsdb_rf3_n1 nodetool status 2>/dev/null | grep -c '^UN' || true)
    [ "$n" -ge "$4" ] && { echo "$1 up: $n UN after $((i*5))s"; return 0; }
    sleep 5
  done
  echo "TIMEOUT waiting $1"; exit 1
}
start_node sl_scales_tsdb_rf3_n1 172.31.250.11 0-3 1
start_node sl_scales_tsdb_rf3_n2 172.31.250.12 4-7 2
start_node sl_scales_tsdb_rf3_n3 172.31.250.13 12-15 3
docker exec sl_scales_tsdb_rf3_n1 nodetool status
