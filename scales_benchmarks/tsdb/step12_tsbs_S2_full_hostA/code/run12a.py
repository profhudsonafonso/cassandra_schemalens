"""TSBS-DL-1.1a executor, machine A, S2 (Step 12). Identical to run12.measure (frozen run10 underneath, same configuration,
same run directory runs/S2_full, resume path of run10) plus deviation D18 (guard12.py): the isolation guard fails a window only
for activity on the measured keyspaces or sampler errors; the frozen verdict is kept per window. Declared before any window
under it was measured; applies uniformly to every remaining window of the campaign.

    python run12a.py measure --freeze <PROTOCOL_TSBS_DL_1_1a_FREEZE.json>
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run12 as RW  # noqa: E402
import guard12 as G  # noqa: E402

L, R, S12 = RW.L, RW.R, RW.S12
FZ11 = S12 / 'PROTOCOL_TSBS_DL_1_1_FREEZE.json'
DEVIATIONS12A = RW.DEVIATIONS12 + ';D18'


def measure(freeze):
    fzp = Path(freeze).resolve(); fz = json.loads(fzp.read_text())
    assert fz['protocol_amendment'] == 'TSBS-DL-1.1a' and fz['base_freeze']['sha256'] == L.sha(FZ11), 'base freeze mismatch'
    for f in ('code/run12a.py', 'code/guard12.py', 'code/run12.py'):
        assert fz['code_sha256'][f] == L.sha(S12 / f), f'{f} differs from the 1.1a freeze'
    RW.configure()
    R.DEVIATIONS = DEVIATIONS12A
    run_dir = S12 / 'runs' / fz['s2']['run']
    G.install(R.E, run_dir)                                   # before run10.setup() (cluster_env.apply subclasses it)
    man_p = run_dir / 'RUN.json'; man = L.jload(man_p, {})
    if man:
        hist = man.setdefault('protocol_freeze_history', [])
        if man.get('protocol_freeze') and man['protocol_freeze'] not in [h.get('freeze') for h in hist]:
            hist.append({'freeze': man['protocol_freeze'], 'until_utc': L.now(), 'guard': 'frozen Step 7 guard'})
        hist.append({'freeze': {'path': str(fzp.relative_to(L.REPO)), 'sha256': L.sha(fzp)}, 'from_utc': L.now(), 'guard': 'D18 (guard12.py)'})
        L.jdump(man_p, man)
    s2 = fz['s2']
    a = argparse.Namespace(scale='S2', tag=RW.TAG_NEW, rounds=s2['rounds_measured'], deadline=fz['deadline_s'], reps=s2['repetitions'],
                           cohorts=','.join(s2['cohorts']), run=s2['run'], freeze=str(fzp))
    R.measure(a)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('cmd', choices=['measure']); ap.add_argument('--freeze', required=True)
    x = ap.parse_args(); sys.exit(measure(x.freeze) or 0)
