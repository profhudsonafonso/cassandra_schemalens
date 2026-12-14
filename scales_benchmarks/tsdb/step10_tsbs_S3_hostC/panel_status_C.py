"""Machine C: publishes the real campaign state to the SchemaLens panel (sl_painel/STATUS.json, read by machine A).
Read-only on the campaign: it only reads runs/<run>/RUN.json and calls sl_status.py set every 60 s. Ends when the run ends.
    python panel_status_C.py S3_C
"""
import json, subprocess, sys, time, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
SL = Path('/home/hudson/Documents/schemalens/sl_painel/sl_status.py')
RUN = sys.argv[1] if len(sys.argv) > 1 else 'S3_C'
WIN_S = 11522.6 + 480           # mean of observed S3 windows (cold restart..oracle check) incl. overhead; refined as windows finish


def put(**kw):
    args = [sys.executable, str(SL), 'set']
    for k, v in kw.items():
        args += [f'--{k}', str(v)]
    subprocess.run(args, capture_output=True, timeout=30)


while True:
    try:
        m = json.loads((HERE / 'runs' / RUN / 'RUN.json').read_text())
    except Exception:
        time.sleep(60); continue
    reps = int(m.get('reps', 5)); R = int(m.get('rounds', 3))
    reps_d = m.get('repetitions', {})
    valid = sum(1 for r in reps_d.values() if r.get('status') == 'VALID')
    atts = [a for r in reps_d.values() for a in r.get('attempts', [])]
    discarded = sum(1 for a in atts if a.get('status') == 'DISCARDED_GUARD')
    done_w = [a['timers_s']['window'] + a['timers_s'].get('cold_restart', 0) + a['timers_s'].get('oracle_check', 0) + 120
              for a in atts if a.get('timers_s', {}).get('window')]
    win_s = sum(done_w) / len(done_w) if done_w else WIN_S
    cur = next((a for a in reversed(atts) if a.get('status') == 'RUNNING'), None)
    frac = 0.0; desc = ''
    if cur:
        rep_now = next(k for k, r in reps_d.items() if cur in r.get('attempts', []))
        started = datetime.datetime.fromisoformat(cur['started_utc'])
        el = (datetime.datetime.now(datetime.timezone.utc) - started).total_seconds()
        frac = min(el / win_s, 0.99)
        pr = cur.get('progress') or {}
        desc = f"rep {rep_now}/{reps} tentativa {cur['attempt']}" + (f", rodada {pr.get('round')}/{R}" if pr.get('round') else ', aquecimento')
    progress = (valid + frac) / reps
    eta = (datetime.datetime.now().astimezone() + datetime.timedelta(seconds=(reps - valid - frac) * win_s)).isoformat(timespec='minutes')
    st = m.get('status')
    note = f"{valid}/{reps} janelas válidas; {discarded} descartada(s) pelo guard de isolamento (repetidas pela regra)"
    if st == 'COMPLETE':
        put(state='running', phase='C4 análise TSBS S3', progress=1.0, msg=f'medição S3 concluída: {note}'); break
    if st in ('FAILED', 'INTERRUPTED'):
        put(state='error', phase='C3 medição TSBS S3 (coorte natural)', progress=round(progress, 3),
            msg=f"campanha {st}: {str(m.get('error', ''))[:160]}"); break
    put(state='running', phase='C3 medição TSBS S3 (coorte natural, D10)', progress=round(progress, 3), eta=eta,
        msg=f'medindo: {desc}; {note}', detail='3 rodadas, 5 reps, deadline 60 s; MEASURING ativo durante as janelas')
    time.sleep(60)
