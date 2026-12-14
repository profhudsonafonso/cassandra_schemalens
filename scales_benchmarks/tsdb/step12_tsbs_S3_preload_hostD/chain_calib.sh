#!/bin/bash
# D3: shards + carga Raw S3 só para calibração (D17; não enviada)
PY=/home/hudson/schemalens/cassandra_schemalens/.venv/bin/python
B=/home/hudson/schemalens/cassandra_schemalens/scales_benchmarks/tsdb/step12_tsbs_S3_preload_bundle
O=/home/hudson/schemalens/cassandra_schemalens/scales_benchmarks/tsdb/step12_tsbs_S3_preload_hostD
P=/home/hudson/schemalens/sl_painel/sl_status.py
cd $B
python3 $P set --state running --phase D3 --progress 0.03 --eta "~1h" --msg "D3: gerando 1000 shards TSBS S3 (comparados com A)" >/dev/null
echo "$(date -u +%FT%TZ) start shards" >> $O/logs/chain_calib.progress
$PY -B code/preload12.py shards --machine D > $O/logs/shards.log 2>&1 || { echo "$(date -u +%FT%TZ) shards FAILED" >> $O/logs/chain_calib.progress; touch $O/logs/chain_calib.failed; exit 1; }
echo "$(date -u +%FT%TZ) done shards" >> $O/logs/chain_calib.progress
python3 $P set --state running --phase D3 --progress 0.06 --eta "?" --msg "D3: carga Raw S3 para calibração do tempo de carga (D17; não enviada)" >/dev/null
echo "$(date -u +%FT%TZ) start load Raw" >> $O/logs/chain_calib.progress
$PY -B code/preload12.py load Raw --machine D > $O/logs/load_Raw.log 2>&1 || { echo "$(date -u +%FT%TZ) load Raw FAILED" >> $O/logs/chain_calib.progress; touch $O/logs/chain_calib.failed; exit 1; }
echo "$(date -u +%FT%TZ) done load Raw" >> $O/logs/chain_calib.progress
touch $O/logs/chain_calib.done
