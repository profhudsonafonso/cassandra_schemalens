"""TSBS-DL-1.1 executor, machine C, TSBS S3 full universe, both cohorts (Step 12, FASE C2).

Thin wrapper around the FROZEN Step 10 executor as installed on C (step10_tsbs_S3_hostC/code/run10.py, imported unchanged and
hash-checked against frozen_step10_code_sha256 of PROTOCOL_TSBS_DL_1_1_FREEZE.json). Every timed path (D1 deadline, D8
post-window oracle check, D9 warm-up, Step 7 guards, cold restart, flush gate, frozen schedule algorithm, drain off the clock,
INBOX/MEASURING during each window, resume per repetition, invalid window repeated up to 3 attempts) is the Step 10 code.
Same pattern as machine A's frozen run12.py (S2). Only module-level configuration is redirected, in memory:
  * outputs   -> step12_tsbs_S3_full_hostC/ (runs/, oracle_S3/, monitor/, manifests/ABORT.flag);
  * variants  -> the 26 universe variants of the 1.1 freeze, freeze order (aliases H1..H5, N01..N18, Raw, B, H1-AA);
  * keyspaces -> the 8 Step 10 variants reuse the Step 10 S3 keyspaces on C (tag c10b3a, content-validated, D13/D15);
                 the 18 new ones are the Step 12 keyspaces (tag e12b3a, loaded on C or imported from B/D, validated);
  * labels    -> protocol_version TSBS-DL-1.1, deviation_ids of freeze s3, extra raw column source_campaign = step12;
  * seed      -> SEED_BASE 20261212 (Step 12 campaign seed, as A; the schedule algorithm is unchanged);
  * run       -> --scale S3 --rounds 3 --deadline 60 --reps 5 --cohorts natural,aligned (all from the freeze).

    python run12_C.py oracle-copy        # Step 10 oracle_S3 (natural + aligned, 96 instances) copied with hash check
    python run12_C.py measure            # campaign; re-entrant per repetition
"""
from __future__ import annotations

import argparse
import csv
import functools
import json
import shutil
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
TS = HERE.parent
S10C = TS / 'step10_tsbs_S3_hostC'
sys.path.insert(0, str(S10C / 'code'))
import lib10 as L  # noqa: E402
import run10 as R  # noqa: E402

FREEZE = TS / 'step12_tsbs_S3_preload_bundle/PROTOCOL_TSBS_DL_1_1_FREEZE.json'
FREEZE_SHA = '303541327f97bf4eba9cbcda3f1cca30c15b22d2dd0c05a1f8336a00ebe80575'
FZ = json.loads(FREEZE.read_text())
STEP10 = dict(R.ALIASES)                                    # 8 aliases measured in Step 10 (frozen run10 list)
ALIASES12 = {v['alias']: v['label'] for v in FZ['universe']['variants']}   # 26, freeze order
TAG_NEW, TAG_S10 = FZ['s3']['keyspace_tag'], 'c10b3a'
SEED_BASE12 = 20261212
RUN = 'S3_full'


def configure():
    assert L.sha(FREEZE) == FREEZE_SHA, 'freeze 1.1 hash mismatch'
    for f in ('run10.py', 'lib10.py', 'deadline10.py', 'oracle10.py', 'metrics10.py', 'monitor10.py'):
        assert L.sha(S10C / 'code' / f) == FZ['frozen_step10_code_sha256'][f'code/{f}'], f'{f} differs from TSBS-DL-1.0 freeze'
    assert L.MACHINE_ID == 'C', 'SL_MACHINE_ID=C required'
    assert len(ALIASES12) == 26 and set(STEP10.values()) <= set(ALIASES12.values())
    L.PROTOCOL_VERSION = FZ['protocol_version']
    L.DECISIONS = HERE / 'DECISIONS_run12.json'
    R.S10 = HERE
    R.ABORT = HERE / 'manifests/ABORT.flag'
    R.ALIASES = dict(ALIASES12); R.LABELS = list(ALIASES12.values()); R.ALIAS_OF = {v: k for k, v in ALIASES12.items()}
    R.DEVIATIONS = FZ['s3']['deviation_ids']; R.SEED_BASE = SEED_BASE12
    R.RAW_COLS = R.RAW_COLS + ['source_campaign']
    R.csv = types.SimpleNamespace(DictWriter=functools.partial(csv.DictWriter, restval='step12'), DictReader=csv.DictReader)
    s10 = set(STEP10.values())
    R.ks_names = lambda tag: {l: R.M.ks_name(TAG_S10 if l in s10 else TAG_NEW, l) for l in R.LABELS}
    orig_setup = R.setup

    def setup(run_dir):                       # decision S12C-SWAPMAX-FIX: frozen swap.max = 0 verified after every cold restart
        out = orig_setup(run_dir)
        import common12 as K
        o = R.E.restart
        if not getattr(o, '_swap_guarded', False):
            def restart(name, port):
                t = o(name, port)
                g = K.swap_guard()
                if any(v['swap.current'] for v in g['nodes'].values()):
                    raise RuntimeError('swap.current > 0 right after cold restart: ' + json.dumps(g))
                return t
            restart._swap_guarded = True
            R.E.restart = restart
        return out
    R.setup = setup


def oracle_copy():
    src, dst = S10C / 'oracle_S3', HERE / 'oracle_S3'
    man = json.loads((src / 'ORACLE_MANIFEST.json').read_text())
    assert L.sha(src / 'EXPECTED.json.gz') == man['expected_sha256'] == '053420e7a538513dc219b783d5296e2b8d3cd1748ec74d5fa92dd704b23bf4a9'
    assert L.sha(src / 'META.json.gz') == man['meta_sha256'] == '5fcfc793b92bd62198fa7b47eba3eb5a4e85a1bb246f32b03fd2fd91bea3f3fd'
    if dst.exists():
        raise SystemExit('oracle_S3 already copied')
    dst.mkdir(parents=True)
    files = ('BOUND_INSTANCES.json', 'EXPECTED.json.gz', 'META.json.gz', 'ORACLE_MANIFEST.json')
    for f in files:
        shutil.copy2(src / f, dst / f)
    import oracle10 as O
    inst = json.loads((dst / 'BOUND_INSTANCES.json').read_text()); exp = O.load_gz(dst / 'EXPECTED.json.gz')
    missing = [i['instance_key'] for i in inst if i['instance_key'] not in exp]
    rec = {'utc': L.now(), 'protocol_version': FZ['protocol_version'], 'machine_id': 'C', 'source': str(src.relative_to(L.REPO)),
           'expected_sha256': man['expected_sha256'], 'meta_sha256': man['meta_sha256'], 'data_sha256': man['data_sha256'],
           'files_sha256': {f: L.sha(dst / f) for f in files}, 'instances': len(inst),
           'per_cohort': {c: sum(1 for i in inst if i['cohort'] == c) for c in ('natural', 'aligned')},
           'missing_keys': missing, 'complete': not missing,
           'note': 'Step 10 C oracle (oracle10 batch, bounded memory) already holds both cohorts (48 natural + 48 aligned '
                   'instances); it depends only on the data and the bound instances, not on the variant; no key added'}
    L.jdump(HERE / 'manifests/ORACLE_S3_REUSE.json', rec); print('ORACLE reuse complete', rec['complete'], len(inst), rec['per_cohort'])
    return 0 if not missing else 1


def measure():
    configure()
    pres = L.jload(HERE / 'PRESENT.json', {})
    assert pres.get('n') == 26 and all(v.get('validation') == 'PASS' for v in pres['variants'].values()), 'C1 not complete'
    names = R.ks_names(TAG_NEW)
    assert {l: pres['variants'][l]['keyspace'] for l in R.LABELS} == names, 'keyspace map != PRESENT.json'
    assert L.jload(HERE / 'manifests/ORACLE_S3_REUSE.json', {}).get('complete'), 'oracle not ready'
    s3 = FZ['s3']
    a = argparse.Namespace(scale='S3', tag=TAG_NEW, rounds=s3['rounds_measured'], deadline=FZ['deadline_s'], reps=s3['repetitions'],
                           cohorts=','.join(s3['cohorts']), run=RUN, freeze=str(FREEZE))
    R.measure(a)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['oracle-copy', 'measure', 'configure-check'])
    x = ap.parse_args()
    if x.cmd == 'configure-check':
        configure(); print('OK', len(R.LABELS), R.DEVIATIONS, R.SEED_BASE, list(R.ks_names(TAG_NEW).items())[:2], list(R.ks_names(TAG_NEW).items())[-3:])
        sys.exit(0)
    sys.exit({'oracle-copy': oracle_copy, 'measure': measure}[x.cmd]() or 0)
