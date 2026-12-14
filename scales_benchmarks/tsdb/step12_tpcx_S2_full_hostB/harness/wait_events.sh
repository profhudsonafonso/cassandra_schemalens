#!/bin/bash
# Waits (5-min polling) for: A's TSBS S3 preload bundle or D's TPCx S3 results in B's INBOX. Heartbeat on the panel.
BASE=/home/hudson_sudo/Documents/schemalens/schemalens_cassandra; IN=$BASE/inbox; P="python3 $BASE/sl_painel/sl_status.py"
D=hudson@150.162.57.169
while true; do
  ev=""
  ls $IN/tsbs_S3_preload_bundle_*.tar.READY >/dev/null 2>&1 && ev="$ev preload_bundle"
  [ -e $IN/step12_tpcx_S3_full_hostD_results.tar.READY ] && ev="$ev D_results"
  dstat=$(ssh -o BatchMode=yes -o ConnectTimeout=10 $D 'python3 -c "
import json
s=json.load(open(\"/home/hudson/schemalens/cassandra_schemalens/scales_benchmarks/tsdb/step12_tpcx_S3_full_hostD/runs/S3_campaign/CAMPAIGN_STATE.json\"))
print(s.get(\"status\"), sum(r.get(\"status\")==\"DONE\" for r in s[\"runs\"].values()))
" 2>/dev/null; ls /home/hudson/schemalens/cassandra_schemalens/scales_benchmarks/tsdb/step12_tpcx_S3_full_hostD/outbound/*results*.tar 2>/dev/null | head -1' 2>/dev/null | tr '\n' ' ')
  echo "$(date -u +%FT%TZ) events=[$ev] D=[$dstat]"
  if [ -n "$ev" ]; then echo "EVENT:$ev"; exit 0; fi
  $P set --state waiting_file --phase "B2 — pré-carga TSBS S3" --progress 0 \
     --msg "B1 concluída; aguardando pacote de pré-carga de A (tsbs_S3_preload_bundle_*.tar.READY) e resultados TPCx S3 de D (D: ${dstat:-?}/40)" >/dev/null 2>&1
  sleep 300
done
