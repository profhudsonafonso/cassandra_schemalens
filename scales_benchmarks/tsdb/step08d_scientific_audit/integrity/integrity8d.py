"""Step 8D Task A - integrity guard and reproducibility audit (offline; writes only under step08d_scientific_audit/).

    python integrity8d.py before            # snapshot -> manifests/HASHES_BEFORE_8D.json (refuses to overwrite)
    python integrity8d.py check             # recompute and compare with BEFORE without writing (pre-run gate); exit 1 on change
    python integrity8d.py after             # recompute, compare with BEFORE -> manifests/HASHES_AFTER_8D.json; exit 1 on any change
    python integrity8d.py verify-historical # recompute current hashes and compare with the historical Step 8 BEFORE manifest
    python integrity8d.py fingerprints      # fingerprints of the reused Step 8A reconstruction jobs -> integrity/RECONSTRUCTION_JOB_FINGERPRINTS.csv

Protected set: Step 2 methodology categories (TS0-TS8, M1-M5, Stage 3 activation, CandidateSpecs, QueryPlans, WritePlans, Stage 7/8 V3,
Pareto outputs, HBench, DDL, historical measurement outputs) + every file of the Steps 1-8 evidence folders. Exclusions are explicit
(EXCLUDED) and listed in every manifest. Historical manifests are never overwritten.
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
S8D = HERE.parent
TS = S8D.parent
REPO = TS.parents[1]
EVID = ['step01_audit', 'step02_contracts', 'step03_datasets', 'step04_single_node', 'step05_cluster', 'step06_storage_calibration',
        'step07_performance', 'step08_final_analysis']
EXCLUDED = {'dir_names': ['__pycache__', '.pytest_cache', 'outboxes', '_views'],
            'suffixes': ['.aux', '.log', '.out', '.tmp', '.pyc'],
            'reason': 'operational ledgers (TPCx outboxes, hashed in step07 manifests/BENCHMARK_OUTPUTS_SHA256.json), generated symlink views, '
                      'interpreter caches and LaTeX build by-products'}
_s = importlib.util.spec_from_file_location('s2', TS / 'step02_contracts/run_step02_contracts.py')
S2 = importlib.util.module_from_spec(_s); _s.loader.exec_module(S2)


def now():
    return datetime.now(timezone.utc).isoformat()


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            h.update(b)
    return h.hexdigest()


def git(*a):
    return subprocess.run(['git', *a], capture_output=True, text=True, cwd=REPO).stdout


def excluded(p):
    return any(d in p.parts for d in EXCLUDED['dir_names']) or p.suffix in EXCLUDED['suffixes']


def snapshot():
    tracked = set(git('ls-files').splitlines())
    cats = S2.protected_hashes()
    for e in EVID:
        files = {}
        for p in sorted((TS / e).rglob('*')):
            if p.is_file() and not excluded(p):
                rel = str(p.relative_to(REPO)); files[rel] = sha(p)
        cats[f'evidence_{e}'] = {'n_files': len(files), 'aggregate_sha256': S2.sha_obj(files), 'files': files,
                                 'untracked_local': sorted(f for f in files if f not in tracked)}
    return {'utc': now(), 'head': git('rev-parse', 'HEAD').strip(), 'branch': git('branch', '--show-current').strip(),
            'working_tree_status': git('status', '--porcelain').splitlines(), 'excluded': EXCLUDED, 'categories': cats}


def compare(a, b):
    ch = {}
    for k in set(a) | set(b):
        fa, fb = a.get(k, {}).get('files', {}), b.get(k, {}).get('files', {})
        diff = sorted(f for f in set(fa) | set(fb) if fa.get(f) != fb.get(f))
        if diff:
            ch[k] = diff
    return ch


def before():
    out = S8D / 'manifests/HASHES_BEFORE_8D.json'
    if out.exists():
        raise SystemExit('HASHES_BEFORE_8D.json exists (never overwritten); run `after` or remove it deliberately')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(snapshot(), indent=1, sort_keys=True) + '\n'); print('BEFORE recorded')


def after():
    b = json.loads((S8D / 'manifests/HASHES_BEFORE_8D.json').read_text())
    a = snapshot(); a['comparison'] = {'changed': compare(b['categories'], a['categories'])}
    a['comparison']['identical'] = not a['comparison']['changed']
    (S8D / 'manifests/HASHES_AFTER_8D.json').write_text(json.dumps(a, indent=1, sort_keys=True) + '\n')
    print('AFTER identical:', a['comparison']['identical'], {k: len(v) for k, v in a['comparison']['changed'].items()})
    sys.exit(0 if a['comparison']['identical'] else 1)


def check():
    """Pre-run gate: recompute current hashes and compare with HASHES_BEFORE_8D.json without writing; exit 1 on any change."""
    b = json.loads((S8D / 'manifests/HASHES_BEFORE_8D.json').read_text())
    ch = compare(b['categories'], snapshot()['categories'])
    print('CHECK identical:', not ch, {k: len(v) for k, v in ch.items()})
    sys.exit(0 if not ch else 1)


def verify_historical():
    """Independent recomputation vs the historical Step 8 BEFORE manifest (files present in both)."""
    hist = json.loads((TS / 'step08_final_analysis/manifests/PROTECTED_HASHES_BEFORE.json').read_text())['categories']
    cur = snapshot()['categories']; rows = []
    for cat, h in hist.items():
        for f, hv in h['files'].items():
            p = REPO / f
            cv = sha(p) if p.exists() else None
            rows.append({'category': cat, 'file': f, 'historical_sha256': hv, 'current_sha256': cv,
                         'status': 'MATCH' if cv == hv else ('MISSING' if cv is None else 'CHANGED')})
    with (HERE / 'HISTORICAL_HASH_VERIFICATION.csv').open('w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    bad = [r for r in rows if r['status'] != 'MATCH']
    added = {k: v['n_files'] for k, v in cur.items() if k not in hist}
    print('HISTORICAL', len(rows), 'files;', len(bad), 'not matching; categories added since Step 8:', added)
    sys.exit(0 if not bad else 1)


def fingerprints():
    """Associate every reused Step 8A job with dataset, DDL, materializer and implementation fingerprints."""
    S8 = TS / 'step08_final_analysis'; S6 = TS / 'step06_storage_calibration'; DATA = REPO / 'scales_benchmarks_data'
    # the reconstruction implementation is fingerprinted as the whole partition8.py source (job/CaptureSession/stats/vsize/parse_ddl)
    impl = sha(S8 / 'partition_analysis/partition8.py')
    mats = {'common': [S6 / 'loader6.py', S6 / 'common6.py'],
            'iot': [REPO / 'iot_benchmark/v2_protocolo_v1/frozen_design_B/iot_pipeline/stage9.py',
                    REPO / 'iot_benchmark/v2_protocolo_v1/frozen_design_B/iot_pipeline/reference_baseline.py',
                    REPO / 'iot_benchmark/v2_protocolo_v1/frozen_design_B/SchemaLens_V4_Rev2_Confirmatory/v4_rev2/runtime_helpers.py'],
            'tpcx': [REPO / 'tpcx_iot/v2_protocolo_v1/frozen_design/methodology/tpcx_iot/stage9/experiment.py',
                     REPO / 'tpcx_iot/v2_protocolo_v1/frozen_design/methodology/tpcx_iot/stage6/materializer.py', REPO / 'tpcx_iot/v2_protocolo_v1/tpcx_v1/measure.py'],
            'tsbs': [REPO / 'tsbs/v2_protocolo_v1/frozen_design/methodology/tsbs/stage6/materializer.py',
                     REPO / 'tsbs/v2_protocolo_v1/frozen_design/methodology/tsbs/stage6/cassandra_executor.py', REPO / 'tsbs/v2_protocolo_v1/tsbs_v1/measure.py',
                     REPO / 'tsbs/v2_protocolo_v1/frozen_design/methodology/tsbs/stage9/dataset.py']}
    mat_fp = {b: hashlib.sha256(''.join(sha(p) for p in mats['common'] + mats[b]).encode()).hexdigest() for b in ('iot', 'tpcx', 'tsbs')}
    hist = json.loads((S8 / 'manifests/PROTECTED_HASHES_BEFORE.json').read_text())['categories']
    hist_files = {f: h for c in hist.values() for f, h in c['files'].items()}
    mat_unchanged = {b: all(hist_files.get(str(p.relative_to(REPO)), sha(p)) == sha(p) for p in mats['common'] + mats[b]) for b in mat_fp}
    shards = json.loads((S6 / 'manifests/TSBS_SHARDS.json').read_text())
    ds = {}
    for s in ('S0', 'S1', 'S2', 'S3'):
        ds[('iot', s)] = sha(DATA / f'iot/{s}/dataset/MANIFEST.sha256') if s != 'S0' else 'frozen S0 CSV (Step 4; protected category iot_frozen_design_stage3_6)'
        ds[('tpcx', s)] = sha(DATA / f'tpcx/{s}/dataset/MANIFEST.sha256')
        n = {'S0': 1, 'S1': 10, 'S2': 100, 'S3': 1000}[s]
        ds[('tsbs', s)] = hashlib.sha256(''.join(shards['shard_file_sha256'][:n]).encode()).hexdigest()
    rows = []
    for p in sorted((S8 / 'partition_analysis/jobs').glob('*.json')):
        j = json.loads(p.read_text())
        ddl = hashlib.sha256(''.join(sorted(t['ddl'] for t in j['tables'].values())).encode()).hexdigest()
        rows.append({'job': p.name, 'benchmark': j['benchmark'], 'scale': j['scale'], 'deployment': j['deployment'], 'job_sha256': sha(p),
                     'dataset_fingerprint': ds[(j['benchmark'], j['scale'])], 'ddl_fingerprint': ddl, 'materializer_fingerprint': mat_fp[j['benchmark']],
                     'materializer_unchanged_since_step8_before_snapshot': mat_unchanged[j['benchmark']], 'reconstruction_implementation_fingerprint': impl,
                     'reuse_status': 'REUSE_VALID' if mat_unchanged[j['benchmark']] else 'REUSE_INVALID_MATERIALIZER_CHANGED'})
    with (HERE / 'RECONSTRUCTION_JOB_FINGERPRINTS.csv').open('w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print('FINGERPRINTS', len(rows), 'jobs;', sum(r['reuse_status'] == 'REUSE_VALID' for r in rows), 'REUSE_VALID')


if __name__ == '__main__':
    {'before': before, 'check': check, 'after': after, 'verify-historical': verify_historical, 'fingerprints': fingerprints}[sys.argv[1]]()
