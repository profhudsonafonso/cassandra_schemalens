#!/bin/bash
# Confere sha256 de cada arquivo copiado (A vs D). Read-only em A.
A=hudson@150.162.57.138; AR=/home/hudson/Documents/schemalens_cassandra/cassandra_schemalens; DST=/home/hudson/schemalens/from_A
SSH="ssh -o BatchMode=yes -o ConnectTimeout=15 -o ServerAliveInterval=30"
OUT=$(dirname "$(readlink -f "$0")"); cd $DST/repo
until $SSH $A "cd $AR && find scales_benchmarks_data/tsbs/S1 scales_benchmarks_data/tsbs/S2 scales_benchmarks/tsdb/step10_tsbs_deadline scales_benchmarks/tsdb/step08_final_analysis scales_benchmarks/tsdb/step08d_scientific_audit scales_benchmarks/tsdb/step11_unified_analysis scales_benchmarks/tsdb/step10_tpcx_S2_hostB scales_benchmarks/tsdb/step10_tsbs_S3_hostC scales_benchmarks/tsdb/step12_tpcx_S2_full_hostB scales_benchmarks/tsdb/step12_tpcx_final_report scales_benchmarks/tsdb/step12_tsbs_S3_preload_bundle scales_benchmarks/tsdb/step12_tsbs_S2_full_hostA prompts_S2_S3 STATE.json -type f -print0 | sort -z | xargs -0 sha256sum; find scales_benchmarks/tsdb/step07_performance -path '*/benchmark' -prune -o -path '*/correctness' -prune -o -type f -print0 | sort -z | xargs -0 sha256sum; cd /home/hudson && find tsbs_dl_bundle_20261204 -type f -print0 | sort -z | xargs -0 sha256sum | sed 's#  #  ../home/#'; sha256sum schemalens_inbox/step12_tpcx_FINAL_REPORT.tar* | sed 's#  #  ../home/#'" > $OUT/A_side.sha256.tmp; do echo "A fora; retry 10 min"; sleep 600; done
mv $OUT/A_side.sha256.tmp $OUT/A_side.sha256
sha256sum -c $OUT/A_side.sha256 > $OUT/verify_D.txt 2>&1; echo "rc=$?" >> $OUT/verify_D.txt
grep -vc ': OK$' $OUT/verify_D.txt; wc -l $OUT/A_side.sha256
