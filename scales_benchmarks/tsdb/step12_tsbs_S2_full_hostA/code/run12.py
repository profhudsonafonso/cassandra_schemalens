"""TSBS-DL-1.1 executor, machine A, TSBS S2 full universe (Step 12, FASE A1). Thin wrapper around the FROZEN Step 10
executor (step10_tsbs_deadline/code/run10.py, imported unchanged and hash-checked against the TSBS-DL-1.0 freeze): every
timed path (deadline, D8 post-window oracle check, D9 warm-up, guards, cold restart, flush gate, frozen schedule algorithm,
drain off the clock) is the Step 10 code. Only module-level configuration is redirected, in memory:
  * outputs  -> step12_tsbs_S2_full_hostA/ (runs/, load_S2/, oracle_S2/, monitor/, DECISIONS.json, ABORT.flag);
  * variants -> the 20 measured variants of TSBS-DL-1.1 S2 (18 new feasible + anchors H1 and Raw), alias order frozen;
  * keyspaces -> new variants under tag e12a02; anchors H1/Raw reuse the Step 10 S2 keyspaces (tag d10a02), validated first;
  * labels  -> protocol_version TSBS-DL-1.1, deviation_ids D1;D2*;D3;D8;D9;D11;D12;D13;D14, source_campaign step12;
  * seed    -> SEED_BASE 20261212 (new campaign; the schedule algorithm is unchanged).

    python run12.py validate-reused             # Step 10 S2 keyspaces (d10a02, 8 variants) vs Step 6 S2 reference digests
    python run12.py load                        # 18 new S2 variants (Step 6 loader + exhaustive validation) -> load_S2/, LOAD_TIMES.json
    python run12.py crosscheck-new              # new keyspaces' loader digests vs Step 6 S2 reference digests (no scan)
    python run12.py oracle-copy                 # Step 10 S2 oracle copied with hash check + key completeness check
    python run12.py measure --freeze <PROTOCOL_TSBS_DL_1_1_FREEZE.json>   # campaign (12 rounds, 2 cohorts, 5 reps, 60 s)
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
S12 = HERE.parent
TS = S12.parent
S10 = TS / 'step10_tsbs_deadline'
sys.path.insert(0, str(S10 / 'code'))
import lib10 as L  # noqa: E402
import run10 as R  # noqa: E402

FZ10 = S10 / 'PROTOCOL_TSBS_DL_FREEZE.json'
S6REF = TS / 'step06_storage_calibration/calibration/tsbs'

# ---------------------------------------------------------------- universe (Step 7 roster = PREREGISTRATION_V3, 26 labels)
STEP10 = dict(R.ALIASES)                                   # 8 labels measured in Step 10 (aliases H1..H5, Raw, B, H1-AA)
UNIVERSE = [v['label'] for v in json.loads((L.REPO / 'tsbs/v3_unified/PREREGISTRATION_V3.json').read_text())['variants']]
NEW = [l for l in UNIVERSE if l not in STEP10.values()]    # 18 feasible covers not measured in Step 10
ANCHORS = {'H1': STEP10['H1'], 'Raw': STEP10['Raw']}
ALIASES12 = {**ANCHORS, **{f'N{i:02d}': l for i, l in enumerate(NEW, 1)}}   # N01..N18 in PREREGISTRATION order
TAG_NEW, TAG_S10 = 'e12a02', 'd10a02'
DEVIATIONS12 = 'D1;D2*;D3;D8;D9;D11;D12;D13;D14'
SEED_BASE12 = 20261212
PROTOCOL12 = 'TSBS-DL-1.1'


def configure():
    """Redirect the frozen run10 module to Step 12 (in memory only)."""
    assert L.sha(S10 / 'code/run10.py') == json.loads(FZ10.read_text())['code_sha256']['code/run10.py'], 'run10.py differs from TSBS-DL-1.0 freeze'
    L.PROTOCOL_VERSION = PROTOCOL12
    L.DECISIONS = S12 / 'DECISIONS.json'
    R.S10 = S12
    R.ABORT = S12 / 'manifests/ABORT.flag'
    R.ALIASES = dict(ALIASES12); R.LABELS = list(ALIASES12.values()); R.ALIAS_OF = {v: k for k, v in ALIASES12.items()}
    R.DEVIATIONS = DEVIATIONS12; R.SEED_BASE = SEED_BASE12
    R.RAW_COLS = R.RAW_COLS + ['source_campaign']
    R.csv = types.SimpleNamespace(DictWriter=functools.partial(csv.DictWriter, restval='step12'), DictReader=csv.DictReader)
    R.ks_names = lambda tag: {l: R.M.ks_name(TAG_S10 if l in ANCHORS.values() else TAG_NEW, l) for l in R.LABELS}


def s6ref(scale, label):
    r = json.loads((S6REF / scale / label.replace('_aa', '') / 'RESULT.json').read_text())['loads']['load']
    return {k: r[k] for k in ('writes_per_table', 'digest_per_table', 'columns_per_table')}


def validate_vs_step6(pairs, out_name, tag):
    """Exhaustive scan (count + order-independent multiset digest, validate6) of each keyspace against the Step 6 S2 reference."""
    configure(); out = S12 / 'manifests'; logs, fz = R.setup(out / 'validate_logs')
    import os
    os.sched_setaffinity(0, {8, 9, 10, 11}); R.KE.K.wait_healthy()
    rec = {'utc': L.now(), 'scale': 'S2', 'tag': tag, 'reference': 'Step 6 S2 RESULT.json (loads.load digests, machine A)', 'keyspaces': {}}
    for alias, label in pairs.items():
        ks = R.M.ks_name(tag, label)
        ex = R.V6.exhaustive(ks, s6ref('S2', label), logs, 'S2')
        rec['keyspaces'][alias] = {'keyspace': ks, 'label': label, 'status': ex['status'],
                                   'per_table': {t: {k: x[k] for k in ('rows_read', 'rows_written', 'count_equal', 'digest_equal')} for t, x in ex['per_table'].items()}}
        L.jdump(out / out_name, rec); print('validated', alias, ks, ex['status'], flush=True)
    rec['all_pass'] = all(v['status'] == 'PASS' for v in rec['keyspaces'].values()); L.jdump(out / out_name, rec)
    print(out_name, 'all_pass', rec['all_pass'])
    return 0 if rec['all_pass'] else 1


def validate_reused():
    return validate_vs_step6(STEP10, 'REUSED_VALIDATION_S2.json', TAG_S10)


def crosscheck_new():
    return validate_vs_step6({a: l for a, l in ALIASES12.items() if l in NEW}, 'NEW_LOAD_CROSSCHECK_S2.json', TAG_NEW)


def load():
    configure()
    R.ALIASES = {a: l for a, l in ALIASES12.items() if l in NEW}; R.LABELS = list(R.ALIASES.values())
    R.ALIAS_OF = {v: k for k, v in R.ALIASES.items()}
    R.ks_names = lambda tag: {l: R.M.ks_name(TAG_NEW, l) for l in R.LABELS}
    R.load('S2', TAG_NEW)
    lr = L.jload(S12 / 'load_S2/LOAD.json')
    times = {'protocol_version': PROTOCOL12, 'machine_id': 'A', 'cohort_scope': 'natural+aligned', 'deviation_ids': DEVIATIONS12,
             'source_campaign': 'step12', 'scale': 'S2', 'loader': 'Step 6 bounded-memory loader (Step 7 loading policy, 10 processes)',
             'note': 'load_seconds = loader wall time; seconds_load_plus_validation adds flush + exhaustive validation', 'variants': {}}
    for ks, r in lr['keyspaces'].items():
        times['variants'][r['label']] = {'alias': R.ALIAS_OF.get(r['label']), 'keyspace': ks, 'load_seconds': r['load_seconds'],
                                         'seconds_load_plus_validation': r.get('seconds_load_plus_validation'), 'writes': r['writes'],
                                         'validation_status': r['validation_status']}
    s10 = L.jload(S10 / 'load_S2/LOAD.json')                 # Step 10 load times of the 8 reused/anchor variants (same machine, same loader)
    for ks, r in s10['keyspaces'].items():
        times['variants'][r['label']] = {'alias': STEP10_ALIAS_OF[r['label']], 'keyspace': ks, 'load_seconds': r['load_seconds'],
                                         'seconds_load_plus_validation': r.get('seconds_load_plus_validation'), 'writes': r['writes'],
                                         'validation_status': r['validation_status'], 'source_campaign': 'step10'}
    L.jdump(S12 / 'LOAD_TIMES.json', times); print('LOAD_TIMES', len(times['variants']))


STEP10_ALIAS_OF = {v: k for k, v in STEP10.items()}


def oracle_copy():
    src, dst = S10 / 'oracle_S2', S12 / 'oracle_S2'
    man = json.loads((src / 'ORACLE_MANIFEST.json').read_text())
    assert L.sha(src / 'EXPECTED.json.gz') == man['expected_sha256'] and L.sha(src / 'META.json.gz') == man['meta_sha256'], 'Step 10 oracle hash mismatch'
    if dst.exists():
        raise SystemExit('oracle_S2 already copied')
    dst.mkdir(parents=True)
    for f in ('BOUND_INSTANCES.json', 'EXPECTED.json.gz', 'META.json.gz', 'ORACLE_MANIFEST.json'):
        shutil.copy2(src / f, dst / f)
    import oracle10 as O
    inst = json.loads((dst / 'BOUND_INSTANCES.json').read_text()); exp = O.load_gz(dst / 'EXPECTED.json.gz')
    missing = [i['instance_key'] for i in inst if i['instance_key'] not in exp]
    rec = {'utc': L.now(), 'source': str(src.relative_to(L.REPO)), 'expected_sha256': man['expected_sha256'], 'meta_sha256': man['meta_sha256'],
           'files_sha256': {f: L.sha(dst / f) for f in ('BOUND_INSTANCES.json', 'EXPECTED.json.gz', 'META.json.gz', 'ORACLE_MANIFEST.json')},
           'instances': len(inst), 'cohorts': sorted({i['cohort'] for i in inst}), 'missing_keys': missing, 'complete': not missing,
           'note': 'the oracle depends only on the data and the bound instances, not on the variant; no key added'}
    L.jdump(S12 / 'manifests/ORACLE_S2_REUSE.json', rec); print('ORACLE reuse complete', rec['complete'], len(inst))
    return 0 if not missing else 1


def measure(freeze):
    configure()
    fz = json.loads(Path(freeze).read_text())
    assert fz['protocol_version'] == PROTOCOL12 and fz['code_sha256']['code/run12.py'] == L.sha(HERE / 'run12.py'), 'freeze/code mismatch'
    assert L.jload(S12 / 'manifests/REUSED_VALIDATION_S2.json', {}).get('all_pass'), 'reused keyspaces not validated'
    assert L.jload(S12 / 'manifests/ORACLE_S2_REUSE.json', {}).get('complete'), 'oracle not ready'
    s2 = fz['s2']
    a = argparse.Namespace(scale='S2', tag=TAG_NEW, rounds=s2['rounds_measured'], deadline=fz['deadline_s'], reps=s2['repetitions'],
                           cohorts=','.join(s2['cohorts']), run=s2['run'], freeze=str(Path(freeze).resolve()))
    R.measure(a)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['validate-reused', 'load', 'crosscheck-new', 'oracle-copy', 'measure'])
    ap.add_argument('--freeze')
    x = ap.parse_args()
    sys.exit({'validate-reused': validate_reused, 'load': load, 'crosscheck-new': crosscheck_new, 'oracle-copy': oracle_copy,
              'measure': lambda: measure(x.freeze)}[x.cmd]() or 0)
