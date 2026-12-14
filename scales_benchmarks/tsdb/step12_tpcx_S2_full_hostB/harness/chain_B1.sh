#!/usr/bin/env bash
# Step 12 B1: TPCx S2 complete (TPCX-DL-1.1). Gate on sudo items, verify freeze, correctness, campaign (P3 36 h).
set -uo pipefail
S=/home/hudson_sudo/Documents/schemalens/schemalens_cassandra/cassandra_schemalens/scales_benchmarks/tsdb/step12_tpcx_S2_full_hostB
V=/home/hudson_sudo/Documents/schemalens/schemalens_cassandra/cassandra_schemalens/.venv/bin/python
P="python3 /home/hudson_sudo/Documents/schemalens/schemalens_cassandra/sl_painel/sl_status.py"
cd $S/harness/tpcx_dl
asked=0
while :; do
  m=$(systemctl is-enabled sleep.target suspend.target hibernate.target hybrid-sleep.target 2>/dev/null | grep -c masked)
  e=$(cat /sys/devices/system/cpu/cpu*/cpufreq/energy_performance_preference | sort -u)
  [ "$m" = 4 ] && [ "$e" = balance_performance ] && break
  [ $asked = 0 ] && { $P set --state waiting_user --phase "B1 — TPCx S2 completo" --msg "digite a senha de sudo no terminal da máquina B (suspensão + EPP); a campanha começa sozinha depois"; asked=1; }
  sleep 60
done
echo "$(date -u +%FT%TZ) gate ok: suspend masked x4, EPP balance_performance"
$P set --state running --phase "B1 — TPCx S2 completo" --msg "verificando freeze; corretude S2 (8 variantes)"
FZ=$S/PROTOCOL_TPCX_DL_1_1_FREEZE.json
$V -B freeze_bundle.py verify || { $P set --state stopped_P2 --msg "freeze/código do TPCX-DL-1.1 mudou (P2)"; exit 2; }
FH=$(cut -d' ' -f1 $S/PROTOCOL_TPCX_DL_1_1_FREEZE.sha256)
taskset -c 23 python3 $S/harness/panel_ticker.py $S/runs/S2_correctness "B1 — corretude S2" > $S/logs/ticker_correctness.log 2>&1 &
sg docker -c "$V -B run_tpcx_dl.py --scale S2 --mode correctness --freeze $FH --out $S/runs/S2_correctness" > $S/logs/S2_correctness.log 2>&1
rc=$?; echo "correctness exit=$rc"
if [ $rc != 0 ]; then
  st=$(python3 -c "import json;print(json.load(open('$S/runs/S2_correctness/CAMPAIGN_STATE.json')).get('status',''))" 2>/dev/null)
  [ "$st" = STOPPED_P2_INCORRECT ] && $P set --state stopped_P2 --msg "resposta incorreta na corretude S2 (P2); ver logs/S2_correctness.log" || $P set --state error --msg "corretude S2 falhou (exit $rc); ver logs/S2_correctness.log"
  exit $rc
fi
taskset -c 23 $V -B monitor_html.py $S/runs/S2_campaign $S/monitor/index.html --loop > $S/logs/monitor.log 2>&1 &
taskset -c 23 python3 $S/harness/panel_ticker.py $S/runs/S2_campaign "B1 — campanha TPCx S2 (8 variantes × 5 reps)" > $S/logs/ticker_campaign.log 2>&1 &
sg docker -c "$V -B run_tpcx_dl.py --scale S2 --mode campaign --reps 5 --p3-hours 36 --freeze $FH --out $S/runs/S2_campaign" > $S/logs/S2_campaign.log 2>&1
rc=$?; echo "campaign exit=$rc"
st=$(python3 -c "import json;print(json.load(open('$S/runs/S2_campaign/CAMPAIGN_STATE.json')).get('status',''))" 2>/dev/null)
case "$st" in
  COMPLETE) $P set --state running --phase "B1 — análise S2 e R7" --progress 1 --msg "campanha S2 completa; análise e R7 a seguir";;
  STOPPED_P3) $P set --state stopped_P3 --msg "TPCx S2: duração projetada passou de 36 h (P3); ver CAMPAIGN_STATE.json p3";;
  STOPPED_P2_INCORRECT) $P set --state stopped_P2 --msg "resposta incorreta na campanha S2 (P2)";;
  *) $P set --state error --msg "campanha S2 terminou com estado '$st' (exit $rc); ver logs/S2_campaign.log";;
esac
echo "$st" > $S/logs/chain_B1.done
