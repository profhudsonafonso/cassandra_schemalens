"""TSBS-DL-1.2 executor, machine D (Step 12-E): pilot TSBS S1 (8 Step 10 variants) and TSBS S2 full universe (26 variants).

Thin wrapper around the FROZEN Step 10 executor (step10_tsbs_deadline/code/run10.py, imported unchanged and hash-checked
against the TSBS-DL-1.0 freeze), exactly like machine A's run12.py/run12a.py. Every timed path (deadline, D8 post-window
oracle check, D9 warm-up, cold restart, flush gate, Step 7 guards, drain off the clock, seeded schedule) is the Step 10 code.
Changes, all in memory and declared in PROTOCOL_TSBS_DL_1_2_FREEZE.json:
  * machine_id D, INBOX /home/hudson/schemalens/inbox (MEASURING during every window), outputs under step12_tsbs_S2_full_hostD/;
  * D18 (from TSBS-DL-1.1a, unchanged file guard12.py): isolation guard fails a window only for activity on measured keyspaces;
  * S2 roster = the 26 labels of PREREGISTRATION_V3 (24 feasible + B + H1-AA), aliases of the TSBS-DL-1.1 freeze;
  * S2 rounds: 12 timed rounds; rounds 1-6 contain all 26 variants (principal analysis); rounds 7-12 contain only the 8 Step 10
    variants (R8 round validation and A x D replication). Implemented by ONE textual substitution in run10.window (the
    variant list of a timed round), applied with exec in run10's namespace and asserted to match exactly once;
  * labels protocol_version TSBS-DL-1.2, deviation_ids per freeze, source_campaign step12; seed base 20261219.

    python run12d.py pilot-load            # S1, 8 Step 10 variants, tag d12d01 (Step 6 loader + exhaustive validation)
    python run12d.py pilot-oracle          # Step 10 S1 oracle copied with hash check
    python run12d.py pilot-measure --freeze F   # S1 pilot, same protocol as A's pilot_S1 (6 rounds, 60 s, 5 reps, 2 cohorts)
    python run12d.py load                  # S2, 26 variants, tag e12d02 -> load_S2/LOAD.json, LOAD_TIMES.json
    python run12d.py oracle-copy           # Step 10 S2 oracle copied with hash check + key completeness
    python run12d.py measure --freeze F    # S2 campaign
"""
from __future__ import annotations

import argparse
import inspect
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

os.environ.setdefault('SL_MACHINE_ID', 'D')
os.environ.setdefault('SL_INBOX', '/home/hudson/schemalens/inbox')
HERE = Path(__file__).resolve().parent
S12 = HERE.parent
TS = S12.parent
os.environ.setdefault('SL_STATE', str(S12 / 'manifests/STATE_exec.json'))
S10 = TS / 'step10_tsbs_deadline'
sys.path.insert(0, str(S10 / 'code'))
sys.path.insert(0, str(HERE))
import lib10 as L  # noqa: E402
import run10 as R  # noqa: E402
import guard12 as G  # noqa: E402

FZ10 = S10 / 'PROTOCOL_TSBS_DL_FREEZE.json'
PROTOCOL = 'TSBS-DL-1.2'
STEP10 = {'H1': 'H_b232019d3428', 'H2': 'H_a3de37f3ff0e', 'H3': 'H_86ec1f5bf644', 'H4': 'H_b9a08f03123b', 'H5': 'H_4829284e27af',
          'Raw': 'H_4c07db3d50ba', 'B': 'B_tsbs_series_bigint', 'H1-AA': 'H_b232019d3428_aa'}
UNIVERSE = [v['label'] for v in json.loads((L.REPO / 'tsbs/v3_unified/PREREGISTRATION_V3.json').read_text())['variants']]
NEW = [l for l in UNIVERSE if l not in STEP10.values()]
ALIASES_S2 = {**STEP10, **{f'N{i:02d}': l for i, l in enumerate(NEW, 1)}}       # N01..N18 = aliases of TSBS-DL-1.1
EXT12 = set(STEP10.values())                                                    # variants measured in rounds 7-12
ROUNDS_ALL = 6
TAG_S1, TAG_S2 = 'd12d01', 'e12d02'
DEV_PILOT = 'D1;D3;D8;D9;D11;D12;D18;D19'
DEV_S2 = 'D1;D2*;D3;D8;D9;D11;D12;D14;D18;D19'
SEED_BASE = 20261219
SUB_OLD = 'order = list(LABELS); rng.shuffle(order)'
SUB_NEW = 'order = [l for l in LABELS if rnd <= ROUNDS_ALL or l in EXT12]; rng.shuffle(order)'


def configure(aliases, deviations):
    assert L.sha(S10 / 'code/run10.py') == json.loads(FZ10.read_text())['code_sha256']['code/run10.py'], 'run10.py differs from TSBS-DL-1.0 freeze'
    assert L.MACHINE_ID == 'D'
    L.PROTOCOL_VERSION = PROTOCOL
    L.DECISIONS = S12 / 'manifests/DECISIONS_exec.json'
    R.S10 = S12
    R.ABORT = S12 / 'manifests/ABORT.flag'
    R.ALIASES = dict(aliases); R.LABELS = list(aliases.values()); R.ALIAS_OF = {v: k for k, v in aliases.items()}
    R.DEVIATIONS = deviations; R.SEED_BASE = SEED_BASE
    if 'source_campaign' not in R.RAW_COLS:
        R.RAW_COLS = R.RAW_COLS + ['source_campaign']
    import csv, functools, types  # noqa: E401
    R.csv = types.SimpleNamespace(DictWriter=functools.partial(csv.DictWriter, restval='step12'), DictReader=csv.DictReader)


def patch_window_rounds():
    src = inspect.getsource(R.window)
    assert src.count(SUB_OLD) == 1, 'run10.window substitution target not found exactly once'
    R.ROUNDS_ALL = ROUNDS_ALL; R.EXT12 = EXT12
    exec(compile(src.replace(SUB_OLD, SUB_NEW), str(S10 / 'code/run10.py') + ':window[D12]', 'exec'), R.__dict__)


def copy_oracle(scale):
    src, dst = S10 / f'oracle_{scale}', S12 / f'oracle_{scale}'
    man = json.loads((src / 'ORACLE_MANIFEST.json').read_text())
    assert L.sha(src / 'EXPECTED.json.gz') == man['expected_sha256'] and L.sha(src / 'META.json.gz') == man['meta_sha256'], 'oracle hash mismatch'
    if not dst.exists():
        dst.mkdir(parents=True)
        for f in ('BOUND_INSTANCES.json', 'EXPECTED.json.gz', 'META.json.gz', 'ORACLE_MANIFEST.json'):
            shutil.copy2(src / f, dst / f)
    import oracle10 as O
    inst = json.loads((dst / 'BOUND_INSTANCES.json').read_text()); exp = O.load_gz(dst / 'EXPECTED.json.gz')
    missing = [i['instance_key'] for i in inst if i['instance_key'] not in exp]
    rec = {'utc': L.now(), 'source': str(src.relative_to(L.REPO)), 'expected_sha256': man['expected_sha256'], 'meta_sha256': man['meta_sha256'],
           'files_sha256': {f: L.sha(dst / f) for f in ('BOUND_INSTANCES.json', 'EXPECTED.json.gz', 'META.json.gz', 'ORACLE_MANIFEST.json')},
           'instances': len(inst), 'cohorts': sorted({i['cohort'] for i in inst}), 'missing_keys': missing, 'complete': not missing,
           'note': 'the oracle depends only on the data and the bound instances, not on the variant or the machine'}
    L.jdump(S12 / f'manifests/ORACLE_{scale}_REUSE.json', rec); print('ORACLE', scale, 'complete', rec['complete'], len(inst))
    return 0 if not missing else 1


def load(scale, tag, aliases, deviations):
    configure(aliases, deviations)
    R.load(scale, tag)
    lr = L.jload(S12 / f'load_{scale}/LOAD.json')
    times = {'protocol_version': PROTOCOL, 'machine_id': 'D', 'cohort_scope': 'natural+aligned', 'deviation_ids': deviations,
             'source_campaign': 'step12', 'scale': scale, 'loader': 'Step 6 bounded-memory loader (Step 7 loading policy)',
             'note': 'load_seconds = loader wall time; seconds_load_plus_validation adds flush + exhaustive validation vs Step 6', 'variants': {}}
    for ks, r in lr['keyspaces'].items():
        times['variants'][r['label']] = {'alias': R.ALIAS_OF.get(r['label']), 'keyspace': ks, 'load_seconds': r['load_seconds'],
                                         'seconds_load_plus_validation': r.get('seconds_load_plus_validation'), 'writes': r['writes'],
                                         'validation_status': r['validation_status']}
    name = 'LOAD_TIMES.json' if scale == 'S2' else f'LOAD_TIMES_{scale}.json'
    L.jdump(S12 / name, times); print(name, len(times['variants']))
    return 0 if all(v['validation_status'] == 'PASS' for v in times['variants'].values()) else 1


def check_freeze(freeze):
    fzp = Path(freeze).resolve(); fz = json.loads(fzp.read_text())
    assert fz['protocol_version'] == PROTOCOL, 'not a TSBS-DL-1.2 freeze'
    for f, h in fz['code_sha256'].items():
        assert L.sha(L.REPO / f) == h, f'{f} differs from the 1.2 freeze'
    return fzp, fz


def swap_state():
    out = {}
    for n in R.NODES:
        r = subprocess.run(['docker', 'exec', n, 'sh', '-c', 'cat /sys/fs/cgroup/memory.swap.max /sys/fs/cgroup/memory.swap.current'],
                           capture_output=True, text=True, timeout=60).stdout.split()
        out[n] = {'swap.max': r[0] if r else '?', 'swap.current': int(r[1]) if len(r) > 1 else -1}
    return out


def swap_pin(reason):
    """Restore the frozen container memory configuration (HostConfig 6g/6g -> cgroup swap.max 0); logged. Never touches data."""
    before = swap_state(); fixed = []
    for n, s in before.items():
        if s['swap.max'] != '0':
            subprocess.run(['docker', 'update', '--memory', '6g', '--memory-swap', '6g', n], capture_output=True, timeout=60); fixed.append(n)
    rec = {'utc': L.now(), 'reason': reason, 'before': before, 'reapplied': fixed, 'after': swap_state() if fixed else before}
    if fixed or reason != 'periodic':
        with (S12 / 'manifests/SWAP_PIN.jsonl').open('a') as f:
            f.write(json.dumps(rec) + '\n')
    return rec


def install_swap_guard():
    """Frozen environment requires cgroup memory.swap.max = 0 on n1-n3 (Step 7; C decision S12C-SWAPMAX-FIX). A systemd
    daemon-reload or docker restart may return it to 'max'. Re-apply after every cold restart and every 60 s (background)."""
    orig_setup = R.setup

    def setup(run_dir):                       # run10.setup() applies the cluster adapter (may rebind E.restart): wrap after it
        res = orig_setup(run_dir)
        orig = R.E.restart

        def restart(*a, **k):
            t = orig(*a, **k); swap_pin('after cold restart'); return t
        R.E.restart = restart
        return res
    R.setup = setup

    def loop():
        while True:
            time.sleep(60)
            try:
                swap_pin('periodic')
            except Exception:  # noqa: BLE001
                pass
    threading.Thread(target=loop, daemon=True).start()
    swap_pin('start')


def run(freeze, which):
    fzp, fz = check_freeze(freeze)
    spec = fz['pilot_S1'] if which == 'pilot' else fz['s2']
    configure(STEP10 if which == 'pilot' else ALIASES_S2, DEV_PILOT if which == 'pilot' else DEV_S2)
    assert L.jload(S12 / f'manifests/ORACLE_{spec["scale"]}_REUSE.json', {}).get('complete'), 'oracle not ready'
    lt = L.jload(S12 / ('LOAD_TIMES_S1.json' if which == 'pilot' else 'LOAD_TIMES.json'), {})
    assert len(lt.get('variants', {})) == len(R.LABELS) and all(v['validation_status'] == 'PASS' for v in lt['variants'].values()), 'keyspaces not loaded/validated'
    run_dir = S12 / 'runs' / spec['run']
    G.install(R.E, run_dir)                                   # D18; before run10.setup() (cluster_env.apply subclasses it)
    install_swap_guard()
    if which == 's2':
        patch_window_rounds()
    a = argparse.Namespace(scale=spec['scale'], tag=spec['tag'], rounds=spec['rounds_measured'], deadline=fz['deadline_s'], reps=spec['repetitions'],
                           cohorts=','.join(spec['cohorts']), run=spec['run'], freeze=str(fzp))
    R.measure(a)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['pilot-load', 'pilot-oracle', 'pilot-measure', 'load', 'oracle-copy', 'measure'])
    ap.add_argument('--freeze')
    x = ap.parse_args()
    sys.exit({'pilot-load': lambda: load('S1', TAG_S1, STEP10, DEV_PILOT),
              'pilot-oracle': lambda: copy_oracle('S1'),
              'pilot-measure': lambda: run(x.freeze, 'pilot'),
              'load': lambda: load('S2', TAG_S2, ALIASES_S2, DEV_S2),
              'oracle-copy': lambda: copy_oracle('S2'),
              'measure': lambda: run(x.freeze, 's2')}[x.cmd]() or 0)
