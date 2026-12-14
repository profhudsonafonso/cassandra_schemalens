"""Painel SchemaLens: publica o estado da máquina A (fase A4, campanha S2) a cada 5 min via ~/sl_painel/sl_status.py.
Só lê runs/S2/RUN.json; não toca na medição. Termina sozinho quando a medição S2 acaba."""
import json, subprocess, time
from datetime import datetime, timezone, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = HERE / 'runs/S2/RUN.json'
SL = Path.home() / 'sl_painel/sl_status.py'
REPS = 5


def ts(s):
    return datetime.fromisoformat(s)


def tick():
    d = json.loads(RUN.read_text()); reps = d['repetitions']
    valid = [a for r in reps.values() for a in r['attempts'] if a['status'] == 'VALID']
    durs = [(ts(a['finished_utc']) - ts(a['started_utc'])).total_seconds() for a in valid]
    per = sum(durs) / len(durs) if durs else 13000.0
    now = datetime.now(timezone.utc); frac_cur = 0.0; cur = ''
    for k, r in reps.items():
        if r['status'] == 'RUNNING':
            a = r['attempts'][-1]; el = (now - ts(a['started_utc'])).total_seconds()
            frac_cur = min(el / per, 0.99); cur = f'rep {k}/{REPS} (tentativa {a["attempt"]})'
    done = len(valid); prog = (done + frac_cur) / REPS
    eta = (now + timedelta(seconds=(REPS - done - frac_cur) * per)).astimezone().isoformat(timespec='minutes')
    status = d.get('status', 'RUNNING')
    st = 'done' if status == 'COMPLETE' else 'running'
    msg = f'{done}/{REPS} repetições válidas; {cur}' if cur else f'{done}/{REPS} repetições válidas; status {status}'
    subprocess.run(['python3', str(SL), 'set', '--state', st, '--phase', 'A4 TSBS S2 (medição)',
                    '--progress', f'{prog:.3f}', '--eta', eta, '--msg', msg], timeout=60)


def running():
    return subprocess.run(['pgrep', '-f', 'run10.py measure --scale S2'], capture_output=True).returncode == 0


if __name__ == '__main__':
    while True:
        try:
            tick()
        except Exception as e:  # noqa: BLE001  o painel nunca interfere na campanha
            print('panel tick failed:', e, flush=True)
        if not running():
            break
        time.sleep(300)
