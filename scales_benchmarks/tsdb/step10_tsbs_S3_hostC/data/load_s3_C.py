"""Machine C, FASE C1 - TSBS S3 (S3-N, 40 000 hosts) load of the 8 frozen-subset variants with the Step 6 bounded-memory
loader, set up EXACTLY as Step 7 run7.py sets it up for TSBS (no frozen file is modified; all patches in memory):
  * cluster_env.patch_driver once (3 contact points, TokenAware(DCAware dc1), LOCAL_QUORUM, NTS dc1:3 rewrite), then no-op;
  * Step 7 loading policy from step07 PROTOCOL_FREEZE.json (10 processes, CPUs 8-11 + 16-21);
  * parent first-unit loader bound to the FROZEN measure.load_variant (as run7 does);
  * Step 7 disk gate (disk_gate_bytes tsbs S3) before every load; monitor7.py (CPUs 22-23) with its own ABORT flag;
  * nodetool flush of the keyspace on every node, then validate6.exhaustive (row count + multiset digest of every table).
Keyspaces: measure.ks_name(RUN_TAG, label) with RUN_TAG 'c10b3a' (machine C, step 10, benchmark S3, attempt a).
Outputs only under step10_tsbs_S3_hostC/data/ (manifests) and scales_benchmarks_data/step06_tmp (shards, git-ignored).

    python load_s3_C.py shards            # one pass over the S3 master double file -> 1000 shards of 40 hosts (Step 6 rule)
    python load_s3_C.py load [LABEL ...]  # load + exhaustive validation (resumable: skips variants already PASS)
"""
from __future__ import annotations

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
REPO = HERE.parents[3]
T = REPO / 'scales_benchmarks/tsdb'
S4, S5, S6, S7 = T / 'step04_single_node', T / 'step05_cluster', T / 'step06_storage_calibration', T / 'step07_performance'
for p in (S6, S5, S4, S4 / 'benchmark', REPO / 'methodology/protocolo_v1'):
    sys.path.insert(0, str(p))
TS = REPO / 'tsbs/v2_protocolo_v1'
for p in (TS / 'frozen_design', TS / 'tsbs_v1'):
    sys.path.insert(0, str(p))

RUN_TAG = 'c10b3a'
SCALE = 'S3'
HOSTS = 40000
LABELS = {'H1': 'H_b232019d3428', 'H2': 'H_a3de37f3ff0e', 'H3': 'H_86ec1f5bf644', 'H4': 'H_b9a08f03123b', 'H5': 'H_4829284e27af',
          'Raw': 'H_4c07db3d50ba', 'B': 'B_tsbs_series_bigint', 'H1-AA': 'H_b232019d3428_aa'}
LOADS = HERE / 'LOAD_S3_C.json'
ABORT = HERE / 'ABORT.flag'
LOGS = HERE / 'load_logs'
MOD = 2 ** 256


def now():
    return datetime.now(timezone.utc).isoformat()


def atomic_dump(p, obj):
    tmp = Path(str(p) + '.tmp'); tmp.write_text(json.dumps(obj, indent=2, sort_keys=True, default=str) + '\n'); os.replace(tmp, p)


# ------------------------------------------------------------------------------------------------ shards (prep6.shards rule)
def shards():
    import common6 as C
    prep = importlib.import_module('prep6')
    out_dir = C.TMP / 'tsbs_shards'
    man_p = HERE / 'TSBS_SHARDS_C.json'
    if man_p.exists():
        raise SystemExit('shards already built (manifest exists)')
    out_dir.mkdir(parents=True, exist_ok=True)
    k = C.CFG['tsbs_shard_hosts']; nsh = C.CFG['scales']['tsbs']['S3']['hosts'] // k
    fh = [gzip.open(out_dir / f'shard_{i:04d}.txt.gz', 'wt', compresslevel=1, encoding='utf-8') for i in range(nsh)]
    dig = [0] * nsh; cnt = [0] * nsh
    for l in prep.gz_lines(prep.NESTED['S3']):                       # identical loop to prep6.shards()
        h = int(l.split(',', 3)[2].split('=', 1)[1].split('_')[1]); i = h // k
        fh[i].write(l); cnt[i] += 1; dig[i] = (dig[i] + int.from_bytes(hashlib.sha256(l.encode()).digest(), 'big')) % MOD
    for f in fh:
        f.close()
    ref = json.loads((S6 / 'manifests/TSBS_SHARDS.json').read_text())   # machine A (Step 6) shard manifest
    man = {'created_utc': now(), 'source': str(prep.NESTED['S3'].relative_to(REPO)), 'source_sha256': C.sha(prep.NESTED['S3']),
           'shard_hosts': k, 'shards': nsh, 'shard_lines': cnt, 'shard_digest': [format(d, 'x') for d in dig],
           'all_shards_full': all(c == k * 2160 for c in cnt)}
    man['source_sha256_equal_A'] = man['source_sha256'] == ref['source_sha256']
    man['shard_lines_equal_A'] = man['shard_lines'] == ref['shard_lines']
    man['shard_digest_equal_A'] = man['shard_digest'] == ref['shard_digest']
    man['status'] = 'PASS' if man['all_shards_full'] and man['shard_lines_equal_A'] and man['shard_digest_equal_A'] else 'FAIL'
    atomic_dump(man_p, man)
    print('SHARDS', man['status'], {k_: man[k_] for k_ in ('source_sha256_equal_A', 'shard_lines_equal_A', 'shard_digest_equal_A', 'all_shards_full')})


# ------------------------------------------------------------------------------------------------ load (run7 TSBS setup)
def setup():
    import cluster_env as KE
    import common_s4 as C4
    import cassandra_env as E
    import loader6 as LD
    import validate6 as V6
    LOGS.mkdir(parents=True, exist_ok=True)
    KE.patch_driver(LOGS); KE.patch_driver = lambda *a, **k: None   # same idempotence fix as run7
    fz = json.loads((S7 / 'manifests/PROTOCOL_FREEZE.json').read_text())
    pol = fz['loading_policy']
    LD.workers_for = lambda scale: {'workers': pol['workers'], 'worker_cpus': pol['worker_cpus']}
    dsm = importlib.import_module('methodology.tsbs.stage9.dataset'); orig_lcd = dsm.load_cpu_dataset
    dsm.load_cpu_dataset = lambda path, max_observations: orig_lcd(path, max_observations=max(max_observations, HOSTS * 216 + 1))
    M = importlib.import_module('measure')
    frozen_load_variant = M.load_variant

    def tsbs_load_unit(self, proxy, v, scale, shard, first):         # identical to run7's binding
        ds_ = self.load_cpu_dataset(LD.C.TMP / f'tsbs_shards/shard_{shard:04d}.txt.gz', max_observations=50000)
        return frozen_load_variant(proxy, proxy.keyspace_target, v, self.deps, self.writes, ds_, lambda **k: None)['physical_writes']
    LD.Bench.tsbs_load_unit = tsbs_load_unit
    v3 = json.loads((REPO / 'tsbs/v3_unified/PREREGISTRATION_V3.json').read_text())
    byl = {v['label']: v for v in v3['variants']}
    return KE, C4, LD, V6, M, fz, byl


def load(selected):
    KE, C4, LD, V6, M, fz, byl = setup()
    st = json.loads(LOADS.read_text()) if LOADS.exists() else {'run_tag': RUN_TAG, 'scale': SCALE, 'variants': {}}
    sh = json.loads((HERE / 'TSBS_SHARDS_C.json').read_text())
    if sh['status'] != 'PASS':
        raise SystemExit('shards not PASS')
    mon_csv = HERE / f'monitor_load_{time.strftime("%Y%m%dT%H%M%S")}.csv'
    mon = subprocess.Popen(['taskset', '-c', '22,23', sys.executable, str(S7 / 'monitor7.py'), str(mon_csv), str(ABORT)],
                           stdout=subprocess.DEVNULL, stderr=open(str(mon_csv) + '.err', 'w'))
    try:
        for alias in selected:
            label = LABELS[alias]; v = byl[label]; ks = M.ks_name(RUN_TAG, label)
            if st['variants'].get(alias, {}).get('validation_status') == 'PASS':
                print('skip (already PASS)', alias, ks, flush=True); continue
            if ABORT.exists():
                raise SystemExit('ABORT flag present: ' + ABORT.read_text())
            gate = C4.disk_gate(int(fz['disk_gate_bytes']['tsbs'][SCALE]), HERE / 'disk_checks.jsonl', f'before load {ks}')
            rec = {'alias': alias, 'label': label, 'keyspace': ks, 'started_utc': now(), 'disk_gate': gate, 'status': 'LOADING'}
            st['variants'][alias] = rec; atomic_dump(LOADS, st)
            t0 = time.time()
            ld = LD.load_deployment('tsbs', v, SCALE, ks, LOGS, flag=str(ABORT))
            for n in KE.NAMES:
                KE.K.nodetool(n, 'flush', ks)
            ex = V6.exhaustive(ks, ld, LOGS, SCALE)
            rec.update({'load_seconds': ld['seconds'], 'writes': sum(ld['writes_per_table'].values()), 'writes_per_table': ld['writes_per_table'],
                        'digest_per_table': ld['digest_per_table'], 'retries': ld['retries'], 'global_merged_rows': ld['global_merged_rows'],
                        'client_peak_rss_bytes_per_worker': ld['client_peak_rss_bytes_per_worker'],
                        'exhaustive_validation': ex, 'validation_status': ex['status'], 'seconds_total': round(time.time() - t0, 1),
                        'finished_utc': now(), 'status': 'LOADED_VALIDATED' if ex['status'] == 'PASS' else 'VALIDATION_FAILED'})
            atomic_dump(LOADS, st)
            print('LOADED', alias, ks, ex['status'], rec['writes'], rec['seconds_total'], 's', flush=True)
            if ex['status'] != 'PASS':
                raise SystemExit(f'content validation failed for {ks} (P2)')
    finally:
        Path(str(mon_csv) + '.stop').touch()
        try:
            mon.wait(timeout=180)
        except Exception:                                               # noqa: BLE001
            mon.kill()


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'shards':
        shards()
    elif cmd == 'load':
        load(sys.argv[2:] or list(LABELS))
