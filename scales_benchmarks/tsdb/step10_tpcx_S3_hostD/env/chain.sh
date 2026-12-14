#!/bin/bash
# Encadeamento na máquina D: chain.sh <nome> <scale:mode>... ; para na primeira falha; pausa se houver atividade externa.
STEP=/home/hudson/schemalens/cassandra_schemalens/scales_benchmarks/tsdb/step10_tpcx_S3_hostD
PY=/home/hudson/schemalens/cassandra_schemalens/.venv/bin/python
FREEZE=3fcbc92245c799db48d36a2c21683ac59d336540c87ac6fe3b87e0332aa07d19
export TPCXDL_MACHINE_ID=D TPCXDL_INBOX=/home/hudson/schemalens/inbox
name=$1; shift; cd $STEP/harness/tpcx_dl
rm -f $STEP/logs/$name.{done,failed,paused_foreign}
for job in "$@"; do
  sc=${job%%:*}; mode=${job##*:}
  # atividade externa: espera até 6x10 min; persistindo, sinaliza pausa e continua esperando (o agente avisa o usuário)
  n=0; until $STEP/env/foreign_activity_check.sh >> $STEP/logs/foreign_activity.jsonl; do
    n=$((n+1)); [ $n -eq 6 ] && tail -1 $STEP/logs/foreign_activity.jsonl > $STEP/logs/$name.paused_foreign; sleep 600; done
  rm -f $STEP/logs/$name.paused_foreign
  $PY -B freeze_bundle.py verify || { echo "freeze verify failed" > $STEP/logs/$name.failed; exit 1; }
  extra=""; [ "$mode" = campaign ] && extra="--reps 5"
  echo "$(date -u +%FT%TZ) start $sc $mode" >> $STEP/logs/$name.progress
  taskset -c 8-11 $PY -B $STEP/env/run_tpcx_dl_D.py --scale $sc --mode $mode $extra --freeze $FREEZE \
     --out $STEP/runs/${sc}_${mode} > $STEP/logs/${sc}_${mode}.log 2>&1 \
     || { echo "$sc $mode exit=$? $(tail -3 $STEP/logs/${sc}_${mode}.log | tr '\n' ' ')" > $STEP/logs/$name.failed; exit 1; }
  echo "$(date -u +%FT%TZ) done $sc $mode" >> $STEP/logs/$name.progress
done
date -u +%FT%TZ > $STEP/logs/$name.done
