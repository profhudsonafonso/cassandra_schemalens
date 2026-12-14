"""Panel updater (v6 Section 6b): every 120 s reads CAMPAIGN_STATE.json of a run dir and sets progress/ETA on the panel.

    python3 panel_ticker.py RUN_DIR "PHASE LABEL" [--total-runs N]
Stops when the campaign status is final. Not part of the frozen harness (reads files only)."""
import json, subprocess, sys, time
from datetime import datetime, timedelta, timezone
from pathlib import Path

PANEL = '/home/hudson_sudo/Documents/schemalens/schemalens_cassandra/sl_painel/sl_status.py'
run, label = Path(sys.argv[1]), sys.argv[2]
FINAL = ('COMPLETE', 'FAILED_INFRASTRUCTURE', 'STOPPED_P2_INCORRECT', 'STOPPED_P3')
while True:
    try:
        st = json.loads((run / 'CAMPAIGN_STATE.json').read_text())
        runs = st.get('runs', {}); total = st['reps'] * len(st['labels'])
        done = [r for r in runs.values() if r.get('status') == 'DONE' and r['window_guard']['passed']]
        seeds = [s for s in st.get('seeds', {}).values() if s.get('status') == 'DONE']
        durs = [sum(r['phases'].values()) for r in done]
        restart = sum(x['seconds'] for x in st.get('restarts', [])) / max(1, len(st.get('restarts', [])))
        eta = None
        if durs:
            left = (total - len(done)) * (sum(durs) / len(durs)) + (st['reps'] - len(st.get('restarts', []))) * restart
            eta = (datetime.now(timezone.utc) + timedelta(seconds=left)).astimezone().strftime('%Y-%m-%dT%H:%M')
        prog = (len(done) + 0.5 * len(seeds) / max(1, len(st['labels']))) / (total + 0.5)
        msg = f"{len(seeds)}/{len(st['labels'])} sementes; {len(done)}/{total} execuções válidas"
        last = st.get('last_error')
        args = ['python3', PANEL, 'set', '--state', 'running', '--phase', label, '--progress', f'{min(prog, 1):.3f}', '--msg', msg]
        if eta:
            args += ['--eta', eta]
        if st.get('status') in FINAL:
            subprocess.run(args[:4] + ['running', '--phase', label, '--progress', '1' if st['status'] == 'COMPLETE' else f'{prog:.3f}',
                                       '--msg', f"{label}: {st['status']}"], check=False)
            break
        subprocess.run(args, check=False)
    except FileNotFoundError:
        pass
    except Exception as exc:  # noqa: BLE001
        print('ticker error', exc, flush=True)
    time.sleep(120)
