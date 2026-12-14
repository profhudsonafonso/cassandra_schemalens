#!/bin/bash
# FASE E0: copia read-only da maquina A para D (rsync --partial, retomavel; A instavel -> tenta a cada 10 min, sem limite).
A=hudson@150.162.57.138
AR=/home/hudson/Documents/schemalens_cassandra/cassandra_schemalens
DST=/home/hudson/schemalens/from_A
PANEL="python3 /home/hudson/schemalens/sl_painel/sl_status.py set"
LOG=$(dirname "$0")/e0_copy.log
SSH="ssh -o BatchMode=yes -o ConnectTimeout=15 -o ServerAliveInterval=30 -o ServerAliveCountMax=4"
ITEMS=(
 "repo|scales_benchmarks_data/tsbs/S1|"
 "repo|scales_benchmarks_data/tsbs/S2|"
 "repo|scales_benchmarks/tsdb/step10_tsbs_deadline|"
 "repo|scales_benchmarks/tsdb/step07_performance|--exclude=/benchmark/ --exclude=/correctness/"
 "repo|scales_benchmarks/tsdb/step08_final_analysis|"
 "repo|scales_benchmarks/tsdb/step08d_scientific_audit|"
 "repo|scales_benchmarks/tsdb/step11_unified_analysis|"
 "repo|scales_benchmarks/tsdb/step10_tpcx_S2_hostB|"
 "repo|scales_benchmarks/tsdb/step10_tsbs_S3_hostC|"
 "repo|scales_benchmarks/tsdb/step12_tpcx_S2_full_hostB|"
 "repo|scales_benchmarks/tsdb/step12_tpcx_final_report|"
 "repo|scales_benchmarks/tsdb/step12_tsbs_S3_preload_bundle|"
 "repo|prompts_S2_S3|"
 "repo|STATE.json|"
 "home|tsbs_dl_bundle_20261204|"
 "home|schemalens_inbox/step12_tpcx_FINAL_REPORT.tar|"
 "home|schemalens_inbox/step12_tpcx_FINAL_REPORT.tar.sha256|"
 "repo|scales_benchmarks/tsdb/step12_tsbs_S2_full_hostA|"
)
log(){ echo "$(date -u +%FT%TZ) $*" | tee -a "$LOG"; }
n=${#ITEMS[@]}
while :; do
  fails=0; i=0
  for it in "${ITEMS[@]}"; do
    i=$((i+1)); IFS='|' read -r kind rel opts <<<"$it"
    if [ "$kind" = repo ]; then src="$AR/$rel"; dst="$DST/repo/$rel"; else src="/home/hudson/$rel"; dst="$DST/home/$rel"; fi
    [ -e "$DST/.done/$kind/$rel" ] && continue
    $PANEL --state running --phase E0 --progress $(python3 -c "print(round(($i-1)/$n,3))") --msg "E0: copiando da A ($i/$n): $rel" >/dev/null
    mkdir -p "$(dirname "$dst")"
    if [ -d "$dst" ] || $SSH $A "test -d '$src'"; then s="$src/"; d="$dst/"; mkdir -p "$dst"; else s="$src"; d="$dst"; fi
    log "rsync $kind:$rel"
    if rsync -a --partial --partial-dir=.rsync-partial --timeout=120 $opts -e "$SSH" "$A:$s" "$d" >>"$LOG" 2>&1; then
      mkdir -p "$(dirname "$DST/.done/$kind/$rel")"; touch "$DST/.done/$kind/$rel"; log "OK $rel"
    else
      fails=$((fails+1)); log "FAIL $rel (rc=$?)"; break
    fi
  done
  if [ $fails -eq 0 ]; then log "ALL_COPIED"; exit 0; fi
  $PANEL --state waiting_file --phase E0 --msg "E0: maquina A fora do ar ou rsync falhou; nova tentativa em 10 min (retoma de onde parou)" >/dev/null
  sleep 600
done
