"""TSBS-DL-1.1 S3 preload helper (Step 12, D15/D17) for machines B, C and D. Installed from tsbs_S3_preload_bundle_<date>.tar
into <repo>/scales_benchmarks/tsdb/step12_tsbs_S3_preload_bundle/. It loads TSBS S3 variants EXACTLY as Step 7 run7.py and the
Step 10 machine-C loader (step10_tsbs_S3_hostC/data/load_s3_C.py) do: Step 6 bounded-memory loader bound to the frozen
measure.load_variant, Step 7 loading policy, Step 7 disk gate, flush on every node, exhaustive validation (validate6: row count +
order-independent multiset digest of every table). No frozen file is modified; all patches are in memory.

Validation: one exhaustive scan of every keyspace against the INDEPENDENT reference computed
on machine A in Step 6 (reference/STEP6_S3_REFERENCE.json: rows, digest and columns per table for every variant). Step 10 loads
on machine C matched this reference for all 8 variants.

    python preload12.py check                         # bundle self-check: frozen repo files == bundle hashes, dataset sha
    python preload12.py shards                        # S3 master double file -> 1000 shards of 40 hosts; compared with machine A
    python preload12.py load --machine B LABEL [...]  # load + validate (loader digest AND Step 6 reference) -> LOAD_TIMES.json
    python preload12.py validate --machine C LABEL    # validate an imported keyspace against the Step 6 reference (C, after import)
    python preload12.py ddl LABEL                     # print the frozen DDL of LABEL for keyspace ks_name(TAG, LABEL)

Keyspace names: measure.ks_name('e12b3a', label) on every machine (same name in B, C and D, so snapshots import 1:1).
Outputs: <repo>/scales_benchmarks/tsdb/step12_tsbs_S3_preload_host<machine>/ (LOAD_TIMES.json, logs, validation records).
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import importlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUNDLE = HERE.parent
REPO = BUNDLE.parents[2]
T = REPO / 'scales_benchmarks/tsdb'
S4, S5, S6, S7 = T / 'step04_single_node', T / 'step05_cluster', T / 'step06_storage_calibration', T / 'step07_performance'
for p in (S6, S5, S4, S4 / 'benchmark', REPO / 'methodology/protocolo_v1'):
    sys.path.insert(0, str(p))
TSV = REPO / 'tsbs/v2_protocolo_v1'
for p in (TSV / 'frozen_design', TSV / 'tsbs_v1'):
    sys.path.insert(0, str(p))

FREEZE = json.loads((BUNDLE / 'PROTOCOL_TSBS_DL_1_1_FREEZE.json').read_text())
TAG = FREEZE['s3']['keyspace_tag']
SCALE = 'S3'
HOSTS = 40000
REF = json.loads((BUNDLE / 'reference/STEP6_S3_REFERENCE.json').read_text())
MOD = 2 ** 256


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            h.update(b)
    return h.hexdigest()


def dump(p, obj):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(p) + '.tmp'); tmp.write_text(json.dumps(obj, indent=1, sort_keys=True, default=str) + '\n'); os.replace(tmp, p)


def outdir(machine):
    return T / f'step12_tsbs_S3_preload_host{machine}'


# ---------------------------------------------------------------- self-check
def check():
    exp = json.loads((BUNDLE / 'reference/REPO_FILES_SHA256.json').read_text())
    bad = {k: v for k, v in exp.items() if not (REPO / k).exists() or sha(REPO / k) != v}
    ds = REPO / FREEZE['s3']['dataset']['path']
    res = {'utc': now(), 'repo_files_checked': len(exp), 'repo_files_mismatch': sorted(bad),
           'dataset_present': ds.exists(), 'dataset_sha256_ok': ds.exists() and sha(ds) == FREEZE['s3']['dataset']['sha256']}
    res['passed'] = not bad and res['dataset_sha256_ok']
    print(json.dumps(res, indent=1))
    return 0 if res['passed'] else 1


# ---------------------------------------------------------------- shards (identical loop to prep6.shards / load_s3_C.shards)
def shards(machine):
    import common6 as C
    prep = importlib.import_module('prep6')
    out_dir = C.TMP / 'tsbs_shards'
    man_p = outdir(machine) / 'TSBS_SHARDS.json'
    if man_p.exists() and json.loads(man_p.read_text()).get('status') == 'PASS':
        print('shards already PASS'); return 0
    out_dir.mkdir(parents=True, exist_ok=True)
    k = C.CFG['tsbs_shard_hosts']; nsh = C.CFG['scales']['tsbs']['S3']['hosts'] // k
    fh = [gzip.open(out_dir / f'shard_{i:04d}.txt.gz', 'wt', compresslevel=1, encoding='utf-8') for i in range(nsh)]
    dig = [0] * nsh; cnt = [0] * nsh
    for line in prep.gz_lines(prep.NESTED['S3']):
        h = int(line.split(',', 3)[2].split('=', 1)[1].split('_')[1]); i = h // k
        fh[i].write(line); cnt[i] += 1; dig[i] = (dig[i] + int.from_bytes(hashlib.sha256(line.encode()).digest(), 'big')) % MOD
    for f in fh:
        f.close()
    ref = json.loads((BUNDLE / 'reference/TSBS_SHARDS_A.json').read_text())
    man = {'created_utc': now(), 'machine_id': machine, 'source': str(prep.NESTED['S3'].relative_to(REPO)), 'source_sha256': C.sha(prep.NESTED['S3']),
           'shard_hosts': k, 'shards': nsh, 'shard_lines': cnt, 'shard_digest': [format(d, 'x') for d in dig],
           'all_shards_full': all(c == k * 2160 for c in cnt)}
    man['source_sha256_equal_A'] = man['source_sha256'] == ref['source_sha256']
    man['shard_lines_equal_A'] = man['shard_lines'] == ref['shard_lines']
    man['shard_digest_equal_A'] = man['shard_digest'] == ref['shard_digest']
    man['status'] = 'PASS' if man['all_shards_full'] and man['shard_lines_equal_A'] and man['shard_digest_equal_A'] else 'FAIL'
    dump(man_p, man); print('SHARDS', man['status'])
    return 0 if man['status'] == 'PASS' else 1


# ---------------------------------------------------------------- loader setup (run7 TSBS binding, as load_s3_C.py)
def setup(logs):
    import cluster_env as KE
    import common_s4 as C4
    import cassandra_env as E  # noqa: F401
    import loader6 as LD
    import validate6 as V6
    logs.mkdir(parents=True, exist_ok=True)
    KE.patch_driver(logs); KE.patch_driver = lambda *a, **k: None
    fz = json.loads((S7 / 'manifests/PROTOCOL_FREEZE.json').read_text())
    pol = fz['loading_policy']
    LD.workers_for = lambda scale: {'workers': pol['workers'], 'worker_cpus': pol['worker_cpus']}
    dsm = importlib.import_module('methodology.tsbs.stage9.dataset'); orig_lcd = dsm.load_cpu_dataset
    dsm.load_cpu_dataset = lambda path, max_observations: orig_lcd(path, max_observations=max(max_observations, HOSTS * 216 + 1))
    M = importlib.import_module('measure')
    frozen_load_variant = M.load_variant

    def tsbs_load_unit(self, proxy, v, scale, shard, first):
        ds_ = self.load_cpu_dataset(LD.C.TMP / f'tsbs_shards/shard_{shard:04d}.txt.gz', max_observations=50000)
        return frozen_load_variant(proxy, proxy.keyspace_target, v, self.deps, self.writes, ds_, lambda **k: None)['physical_writes']
    LD.Bench.tsbs_load_unit = tsbs_load_unit
    v3 = json.loads((REPO / 'tsbs/v3_unified/PREREGISTRATION_V3.json').read_text())
    byl = {v['label']: v for v in v3['variants']}
    return KE, C4, LD, V6, M, fz, byl


def ref_for(label):
    r = REF['variants'][label.replace('_aa', '')]
    return {'writes_per_table': r['writes_per_table'], 'digest_per_table': r['digest_per_table'], 'columns_per_table': r['columns_per_table']}


def label_of(x):
    roster = {v['label'] for v in json.loads((REPO / 'tsbs/v3_unified/PREREGISTRATION_V3.json').read_text())['variants']}
    al = FREEZE['universe']['aliases']
    lab = al.get(x, x)
    if lab not in roster:
        raise SystemExit(f'unknown variant {x}')
    return lab


def load(machine, labels):
    out = outdir(machine); logs = out / 'load_logs'; abort = out / 'ABORT.flag'
    KE, C4, LD, V6, M, fz, byl = setup(logs)
    sh = out / 'TSBS_SHARDS.json'
    if not sh.exists() or json.loads(sh.read_text())['status'] != 'PASS':
        raise SystemExit('run "preload12.py shards" first (shards not PASS)')
    lt_p = out / 'LOAD_TIMES.json'
    st = json.loads(lt_p.read_text()) if lt_p.exists() else {
        'protocol_version': FREEZE['protocol_version'], 'machine_id': machine, 'cohort_scope': 'natural+aligned',
        'deviation_ids': FREEZE['s3']['deviation_ids'], 'source_campaign': 'step12', 'scale': SCALE, 'keyspace_tag': TAG,
        'loader': 'Step 6 bounded-memory loader, Step 7 loading policy (run7 TSBS binding)', 'variants': {}}
    os.sched_setaffinity(0, set(fz['loading_policy']['worker_cpus']) | {8, 9, 10, 11})
    KE.K.wait_healthy()
    mon_csv = out / f'monitor_load_{time.strftime("%Y%m%dT%H%M%S")}.csv'
    mon = subprocess.Popen(['taskset', '-c', '22,23', sys.executable, str(S7 / 'monitor7.py'), str(mon_csv), str(abort)],
                           stdout=subprocess.DEVNULL, stderr=open(str(mon_csv) + '.err', 'w'))
    rc = 0
    try:
        for x in labels:
            label = label_of(x); v = byl[label]; ks = M.ks_name(TAG, label)
            if st['variants'].get(label, {}).get('status') == 'LOADED_VALIDATED':
                print('skip (already validated)', label, flush=True); continue
            if abort.exists():
                raise SystemExit('ABORT flag present: ' + abort.read_text())
            gate = C4.disk_gate(int(fz['disk_gate_bytes']['tsbs'][SCALE]), out / 'disk_checks.jsonl', f'before load {ks}')
            rec = {'label': label, 'keyspace': ks, 'machine_id': machine, 'started_utc': now(), 'disk_gate': gate, 'status': 'LOADING'}
            st['variants'][label] = rec; dump(lt_p, st)
            t0 = time.time()
            ld = LD.load_deployment('tsbs', v, SCALE, ks, logs, flag=str(abort))
            t_load = time.time() - t0
            for n in KE.NAMES:
                KE.K.nodetool(n, 'flush', ks)
            ex6 = V6.exhaustive(ks, ref_for(label), logs, SCALE)     # one scan, against the independent Step 6 reference
            r6 = ref_for(label)
            loader_eq = ld['digest_per_table'] == r6['digest_per_table'] and ld['writes_per_table'] == r6['writes_per_table']
            ex = {'status': 'PASS' if loader_eq else 'FAIL'}           # loader digests (computed while writing) == reference
            ok = ex['status'] == 'PASS' and ex6['status'] == 'PASS'
            rec.update({'load_seconds': ld['seconds'], 'load_wall_seconds': round(t_load, 1), 'writes': sum(ld['writes_per_table'].values()),
                        'writes_per_table': ld['writes_per_table'], 'digest_per_table': ld['digest_per_table'], 'retries': ld['retries'],
                        'loader_digest_equals_step6': ex['status'], 'validation_step6_reference': ex6['status'],
                        'per_table_step6': {t: {k: y[k] for k in ('rows_read', 'rows_written', 'count_equal', 'digest_equal')} for t, y in ex6['per_table'].items()},
                        'seconds_total': round(time.time() - t0, 1), 'finished_utc': now(),
                        'status': 'LOADED_VALIDATED' if ok else 'VALIDATION_FAILED'})
            dump(lt_p, st)
            print('LOADED', label, ks, rec['status'], rec['writes'], rec['load_seconds'], 's', flush=True)
            if not ok:
                rc = 2; break
    finally:
        Path(str(mon_csv) + '.stop').touch()
        try:
            mon.wait(timeout=180)
        except Exception:                                               # noqa: BLE001
            mon.kill()
    return rc


def validate(machine, x):
    label = label_of(x); out = outdir(machine); logs = out / 'validate_logs'
    KE, C4, LD, V6, M, fz, byl = setup(logs)
    ks = M.ks_name(TAG, label)
    t0 = time.time(); ex = V6.exhaustive(ks, ref_for(label), logs, SCALE)
    p = out / 'IMPORT_VALIDATION.json'
    st = json.loads(p.read_text()) if p.exists() else {'protocol_version': FREEZE['protocol_version'], 'machine_id': machine, 'variants': {}}
    st['variants'][label] = {'keyspace': ks, 'status': ex['status'], 'utc': now(), 'scan_seconds': round(time.time() - t0, 1),
                             'reference': 'Step 6 S3 (machine A)',
                             'per_table': {t: {k: y[k] for k in ('rows_read', 'rows_written', 'count_equal', 'digest_equal')} for t, y in ex['per_table'].items()}}
    dump(p, st); print('VALIDATE', label, ks, ex['status'])
    return 0 if ex['status'] == 'PASS' else 1


def ddl(x):
    label = label_of(x)
    import measure as M
    txt = (BUNDLE / 'ddl' / f'{label}.cql').read_text()
    print(txt.replace('__KEYSPACE__', M.ks_name(TAG, label)))
    return 0


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['check', 'shards', 'load', 'validate', 'ddl'])
    ap.add_argument('--machine', default=os.environ.get('SL_MACHINE_ID'))
    ap.add_argument('labels', nargs='*')
    a = ap.parse_args()
    if a.cmd in ('shards', 'load', 'validate') and a.machine not in ('A', 'B', 'C', 'D'):
        raise SystemExit('--machine A|B|C|D required')
    sys.exit({'check': check, 'shards': lambda: shards(a.machine), 'load': lambda: load(a.machine, a.labels),
              'validate': lambda: validate(a.machine, a.labels[0]), 'ddl': lambda: ddl(a.labels[0])}[a.cmd]())
