"""Panel (v6 Section 6b): publishes machine A's Step 12 S2 campaign progress every 5 min via ~/sl_painel/sl_status.py.
Reads runs/S2_full/RUN.json only; never touches the measurement. Ends when the measure process ends.
Also applies the P3 check after repetition 1 (projected total > 120 h -> writes manifests/P3_STOP.json and the panel state)."""
import json, subprocess, time
from datetime import datetime, timezone, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
S12 = HERE.parent
RUN = S12 / 'runs/S2_full/RUN.json'
SL = Path.home() / 'sl_painel/sl_status.py'
REPS = 5
P3_H = 120.0
EST_REP_S = 16.3 * 3600       # pre-campaign projection (A0), replaced by measured windows


def ts(s):
    return datetime.fromisoformat(s)


def sl(*a):
    subprocess.run(['python3', str(SL), 'set', *a], timeout=60)


def tick():
    if not RUN.exists():
        return
    d = json.loads(RUN.read_text()); reps = d['repetitions']
    valid = [a for r in reps.values() for a in r['attempts'] if a['status'] == 'VALID']
    durs = [(ts(a['finished_utc']) - ts(a['started_utc'])).total_seconds() for a in valid]
    per = sum(durs) / len(durs) if durs else EST_REP_S
    now = datetime.now(timezone.utc); frac = 0.0; cur = ''
    for k, r in reps.items():
        if r['status'] == 'RUNNING' and r['attempts']:
            a = r['attempts'][-1]; frac = min((now - ts(a['started_utc'])).total_seconds() / per, 0.99)
            pr = a.get('progress', {}); cur = f"rep {k}/{REPS} (tentativa {a['attempt']}, rodada {pr.get('round', 0)}/{pr.get('of', 12)})"
    done = len(valid); prog = (done + frac) / REPS
    eta = (now + timedelta(seconds=(REPS - done - frac) * per)).astimezone().isoformat(timespec='minutes')
    if durs and not (S12 / 'manifests/P3_CHECK.json').exists():
        first = sorted(valid, key=lambda a: a['started_utc'])[0]
        tot_h = (ts(first['finished_utc']) - ts(first['started_utc'])).total_seconds() * REPS / 3600
        (S12 / 'manifests/P3_CHECK.json').write_text(json.dumps({'utc': now.isoformat(), 'projected_total_h': tot_h, 'ceiling_h': P3_H,
                                                                 'stop': tot_h > P3_H}, indent=1))
        if tot_h > P3_H:
            (S12 / 'manifests/ABORT.flag').write_text(f'P3: projected {tot_h:.1f} h > {P3_H} h\n')
            sl('--state', 'stopped_P3', '--msg', f'P3: duração projetada {tot_h:.0f} h > 120 h; campanha S2 parada após a rep 1'); return
    status = d.get('status', 'RUNNING')
    msg = f'{done}/{REPS} repetições válidas; {cur}' if cur else f'{done}/{REPS} repetições válidas; status {status}'
    sl('--state', 'running', '--phase', 'A1 TSBS S2 completo (medição)', '--progress', f'{prog:.3f}', '--eta', eta, '--msg', msg)


def running():
    return subprocess.run(['pgrep', '-f', 'run12a?[.]py measure'], capture_output=True).returncode == 0


if __name__ == '__main__':
    time.sleep(120)
    while True:
        try:
            tick()
        except Exception as e:  # noqa: BLE001
            print('panel tick failed:', e, flush=True)
        if not running():
            break
        time.sleep(300)
