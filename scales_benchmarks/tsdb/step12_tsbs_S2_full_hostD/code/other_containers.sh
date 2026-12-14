#!/bin/bash
# registra a CPU/memoria dos containers que nao sao do SchemaLens (main-server-*) a cada 5 min durante as medicoes de D
OUT=$(dirname "$0")/../manifests/OTHER_CONTAINERS.jsonl
while true; do
  docker stats --no-stream --format '{"name":"{{.Name}}","cpu":"{{.CPUPerc}}","mem":"{{.MemUsage}}"}' | grep -v sl_scales | sed "s/^/{\"utc\":\"$(date -u +%FT%TZ)\",\"s\":/; s/$/}/" >> "$OUT"
  sleep 300
done
