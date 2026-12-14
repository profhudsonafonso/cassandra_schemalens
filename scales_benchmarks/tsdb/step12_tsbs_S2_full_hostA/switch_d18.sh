#!/bin/bash
# Switch the S2 campaign to TSBS-DL-1.1a (D18) as soon as rep 1 attempt 4 (frozen guard) leaves RUNNING.
cd "$(dirname "$0")"
PY=../../../.venv/bin/python
MPID=$(pgrep -f 'code/run12[.]py measure' | head -1)
echo "$(date -Is) waiting; measure pid=$MPID"
st() { python3 -c "import json;d=json.load(open('runs/S2_full/RUN.json'));a=[x for x in d['repetitions']['1']['attempts'] if x['attempt']==4];print(a[0]['status'] if a else 'NONE')"; }
while [ "$(st)" = "RUNNING" ]; do sleep 30; done
echo "$(date -Is) rep1 attempt4 -> $(st)"
if kill -0 "$MPID" 2>/dev/null; then
  echo "$(date -Is) measure still alive (next window starting): SIGINT"; kill -INT "$MPID"
  for i in $(seq 1 60); do kill -0 "$MPID" 2>/dev/null || break; sleep 5; done
  kill -0 "$MPID" 2>/dev/null && { echo "still alive after 300 s: SIGTERM"; kill -TERM "$MPID"; sleep 30; }
fi
tail -3 logs/measure_S2_full.log
[ -e manifests/ABORT.flag ] && { echo "ABORT.flag present: not relaunching"; exit 1; }
for p in $(pgrep -f 'code/panel1[2][.]py'); do kill $p; done
rm -f /home/hudson/schemalens_inbox/MEASURING
nohup $PY code/run12a.py measure --freeze "$(pwd)/PROTOCOL_TSBS_DL_1_1a_FREEZE.json" >> logs/measure_S2_full.log 2>&1 &
sleep 5; nohup python3 code/panel12.py >> logs/panel12.log 2>&1 &
sleep 60; echo "$(date -Is) relaunched under 1.1a: $(pgrep -f 'code/run12a[.]py measure')"; tail -3 logs/measure_S2_full.log
echo SWITCH_DONE
