"""Step 6 preparation (offline, no Cassandra):

    python prep6.py integrity     # SHA-256 manifests + logical counts of every dataset used  -> correctness/DATASET_INTEGRITY.json
    python prep6.py shards        # TSBS host shards (40 hosts) from the S3 master            -> manifests/TSBS_SHARDS.json
    python prep6.py equivalence   # unit-wise frozen execution == one-shot frozen execution    -> correctness/LOADER_EQUIVALENCE.json

Shards: one pass over the S3-N master (= S3 master); line k goes to shard host_index // 40 in original order. Shard
union of shards [0, n/40) must equal, as a multiset of lines, the nested file S0-N / S1-N / S2-N recovered in Step 4.
"""
from __future__ import annotations

import collections
import gzip
import hashlib
import json
import multiprocessing as mp
import os
import sys
from pathlib import Path

STEP6 = Path(__file__).resolve().parent
sys.path.insert(0, str(STEP6))
import common6 as C  # noqa: E402

MOD = 2 ** 256
MASTER = C.read(C.STEP4 / 'recovery/TSBS_MASTER_MANIFEST.json')
NESTED = {s: C.REPO / MASTER['subsets'][f'{s}-N']['double_path'] for s in ('S0', 'S1', 'S2', 'S3')}


def line_digest(lines):
    d, n = 0, 0
    for l in lines:
        d = (d + int.from_bytes(hashlib.sha256(l.encode()).digest(), 'big')) % MOD; n += 1
    return n, format(d, 'x')


def gz_lines(p):
    with gzip.open(p, 'rt', encoding='utf-8') as f:
        for l in f:
            if l.strip():
                yield l if l.endswith('\n') else l + '\n'


# ------------------------------------------------------------------------------------------------ integrity
def manifest_check(dataset_dir):
    """Verify every entry of MANIFEST.sha256 in a Step 3/4 dataset directory."""
    man = Path(dataset_dir) / 'MANIFEST.sha256'
    res = []
    for line in man.read_text().splitlines():
        if not line.strip():
            continue
        h, name = line.split(None, 1); name = name.strip().lstrip('*')
        p = Path(dataset_dir) / name
        res.append({'file': name, 'expected': h, 'ok': p.exists() and C.sha(p) == h})
    return {'manifest': str(man.relative_to(C.REPO)), 'files': len(res), 'all_ok': all(r['ok'] for r in res),
            'failures': [r['file'] for r in res if not r['ok']][:10]}


def integrity():
    sys.path.insert(0, str(C.TSDB / 'step03_datasets')); import lib_step03 as L3  # noqa: E402
    step3 = {r['benchmark'] + r['scale']: r for r in __import__('csv').DictReader((C.TSDB / 'step03_datasets/10_cross_scale_validation.csv').open())}
    nested4 = C.read(C.STEP4 / 'recovery/TSBS_NESTED_VALIDATION.json')
    compat4 = C.read(C.STEP4 / 'recovery/TSBS_QUERY_COMPATIBILITY.json')
    out = {'created_utc': C.now(), 'iot': {}, 'tpcx': {}, 'tsbs': {}}
    for s in ('S1', 'S2', 'S3'):
        out['iot'][s] = {**manifest_check(C.DATA / f'iot/{s}/dataset'),
                         'devices_present': len([p for p in (C.DATA / f'iot/{s}/dataset/native_data').iterdir() if p.is_dir()]),
                         'devices_expected': C.CFG['scales']['iot'][s]['devices'],
                         'step3_cross_scale': step3.get('iot' + s, {}).get('count_match')}
    for s in ('S0', 'S1', 'S2', 'S3'):
        out['tpcx'][s] = {**manifest_check(C.DATA / f'tpcx/{s}/dataset'), 'events_expected': C.CFG['scales']['tpcx'][s]['events'],
                          'stations_expected': C.CFG['scales']['tpcx'][s]['stations'], 'step3_cross_scale': step3.get('tpcx' + s, {}).get('count_match')}
    for s, p in NESTED.items():
        sub = MASTER['subsets'][f'{s}-N']
        out['tsbs'][s] = {'file': str(p.relative_to(C.REPO)), 'expected_sha256': sub['double_sha256'], 'all_ok': C.sha(p) == sub['double_sha256'],
                          'hosts': sub['hosts'], 'hosts_expected': C.CFG['scales']['tsbs'][s]['hosts'], 'adapted_lines': sub.get('adapted_lines'),
                          'population': 'S3 master (S3-N)' if s == 'S3' else f'{s}-N (Step 4 recovery from the S3 master)'}
    out['tsbs']['step4_nested_validation'] = {'NESTED_RECOVERY': nested4['NESTED_RECOVERY'], 'all_counts_match': nested4['all_counts_match'],
                                              'all_adjacent_equal': nested4['all_adjacent_equal']}
    out['tsbs']['step4_query_compatibility'] = compat4['status']
    out['iot']['nested_step3'] = {k: v.get('NESTED_SCALE') for k, v in C.read(C.TSDB / 'step03_datasets/04_iot_nested_validation.json')['scales'].items()}
    out['tpcx']['nested_step3'] = {k: v.get('NESTED_SCALE') for k, v in C.read(C.TSDB / 'step03_datasets/06_tpcx_nested_validation.json')['scales'].items()}
    out['iot']['query_instances'] = '229 catalog instances; all reference only d_0..d_8 (present at every scale)'
    out['status'] = 'PASS' if all(out[b][s]['all_ok'] for b in ('iot', 'tpcx', 'tsbs') for s in out[b] if s.startswith('S')) and \
        all(out[b][s]['devices_present' if b == 'iot' else 'all_ok'] == (out[b][s]['devices_expected'] if b == 'iot' else True)
            for b in ('iot',) for s in ('S1', 'S2', 'S3')) and nested4['NESTED_RECOVERY'] == 'PASS' and compat4['status'] == 'PASS' and \
        all(v == 'PASS' for v in out['iot']['nested_step3'].values()) and all(v == 'PASS' for v in out['tpcx']['nested_step3'].values()) else 'FAIL'
    C.dump(STEP6 / 'correctness/DATASET_INTEGRITY.json', out)
    print('INTEGRITY', out['status'])


# ------------------------------------------------------------------------------------------------ shards
def shards():
    """Single pass over the S3 master; counts and multiset digests per shard; then verify nested equalities."""
    out_dir = C.TMP / 'tsbs_shards'; out_dir.mkdir(parents=True, exist_ok=True)
    k = C.CFG['tsbs_shard_hosts']; nsh = C.CFG['scales']['tsbs']['S3']['hosts'] // k
    if (C.STEP6 / 'manifests/TSBS_SHARDS.json').exists():
        raise SystemExit('shards already built (manifest exists)')
    fh = [gzip.open(out_dir / f'shard_{i:04d}.txt.gz', 'wt', compresslevel=1, encoding='utf-8') for i in range(nsh)]
    dig = [0] * nsh; cnt = [0] * nsh
    for l in gz_lines(NESTED['S3']):
        h = int(l.split(',', 3)[2].split('=', 1)[1].split('_')[1]); i = h // k
        fh[i].write(l); cnt[i] += 1; dig[i] = (dig[i] + int.from_bytes(hashlib.sha256(l.encode()).digest(), 'big')) % MOD
    for f in fh:
        f.close()
    man = {'created_utc': C.now(), 'source': str(NESTED['S3'].relative_to(C.REPO)), 'source_sha256': C.sha(NESTED['S3']),
           'shard_hosts': k, 'shards': nsh, 'lines_per_shard_expected': k * 2160,
           'shard_lines': cnt, 'shard_digest': [format(d, 'x') for d in dig],
           'shard_file_sha256': [C.sha(out_dir / f'shard_{i:04d}.txt.gz') for i in range(nsh)],
           'all_shards_full': all(c == k * 2160 for c in cnt)}
    man['nested_equality'] = {}
    for s in ('S0', 'S1', 'S2'):
        n = C.CFG['scales']['tsbs'][s]['hosts'] // k
        ln, ld = line_digest(gz_lines(NESTED[s]))
        sd = sum(int(x, 16) for x in man['shard_digest'][:n]) % MOD
        man['nested_equality'][s] = {'nested_file_lines': ln, 'shard_lines': sum(cnt[:n]), 'equal_multiset': ld == format(sd, 'x') and ln == sum(cnt[:n])}
    man['status'] = 'PASS' if man['all_shards_full'] and all(v['equal_multiset'] for v in man['nested_equality'].values()) else 'FAIL'
    C.dump(C.STEP6 / 'manifests/TSBS_SHARDS.json', man)
    print('SHARDS', man['status'], man['nested_equality'])


# ------------------------------------------------------------------------------------------------ offline equivalence
class FakeStmt:
    def __init__(self, q):
        self.query_string = q; self.query_id = hashlib.sha1(q.encode()).digest()


class Capture:
    """Driver-free session: records every write as (table, row digest); DDL/system queries are no-ops."""

    def __init__(self, divert=None):
        import loader6 as LD
        self.LD = LD; self.keyspace = 'offline_ks'; self.count = collections.Counter(); self.digest = collections.Counter()
        self.divert = divert or {}; self.keyspace_target = 'offline_ks'

    def connect(self, *a, **k):
        return self

    def shutdown(self):
        pass

    def set_keyspace(self, ks):
        self.keyspace = ks

    def prepare(self, q):
        return FakeStmt(q)

    def execute(self, q, params=None, *a, **k):
        if isinstance(q, str):
            return []
        g = self.LD.INSERT_RE.search(q.query_string); t = g.group(1).split('.')[-1]; cols = [c.strip() for c in g.group(2).split(',')]
        if t in self.divert:
            self.divert[t](cols, params); return None
        self.count[t] += 1
        self.digest[t] = (self.digest[t] + self.LD.row_hash(t, cols, params, collections.defaultdict(lambda: None))) % MOD


def _equiv_one(args):
    bench, scale, label = args
    import loader6 as LD
    B = LD.Bench(bench); v = next(x for x in B.variants if x['label'] == label)
    one = Capture()
    if bench == 'iot':
        rows = [r for d in B.iot_units(scale) for r in B.iot_rows(scale, d)]
        (B.load_wide(one, rows, B.sensors, 'iot_reference_table', False) if v['kind'] == 'baseline'
         else B._materialize(one, B.covers[v['base']], rows, B.sensors, B.policy))
    elif bench == 'tsbs':
        ds = B.load_cpu_dataset(NESTED[scale], max_observations=10 ** 6)          # offline bound only
        B.M.load_variant(one, 'offline_ks', v, B.deps, B.writes, ds, lambda **k: None)
    else:
        h = B.comp[v['deployment_id']]; w = C.CFG['tpcx_workload']
        cl = type('X', (), {})(); cl.session = one; cl.prepared = {}; cl.get_prepared = lambda q: FakeStmt(q)
        for e in B.X.events(stations=C.CFG['scales']['tpcx'][scale]['stations'], sensors=w['sensors'], steps=w['seed_steps'] + w['dynamic_steps'],
                            tick_ms=w['tick_ms'], pad_bytes=w['pad_bytes']):                  # frozen generator, in memory
            for t in h['tables']:
                B.X.CassandraClient.execute_write(cl, B.writes[t], e)
    gm = {t: LD.GlobalMax(p) for t, p in getattr(B, 'global_tables', {}).items()}
    uni = Capture(divert=gm)
    if bench == 'tpcx':
        units = B.tpcx_units(scale, 'seed') + B.tpcx_units(scale, 'dynamic')
    else:
        units = getattr(B, f'{bench}_units')(scale)
    for u in units:
        getattr(B, f'{bench}_load_unit')(uni, v, scale, u, True)
    for t, g in gm.items():                                                  # exact global merge, written once
        plan = B.global_tables[t]
        for row in g.rows.values():
            uni.divert = {}; uni.execute(FakeStmt(plan['write_cql']), tuple(row[c] for c in plan['column_order']))
    same = dict(one.count) == dict(uni.count) and dict(one.digest) == dict(uni.digest)
    return {'benchmark': bench, 'scale': scale, 'deployment': label, 'rows_one_shot': dict(one.count), 'rows_unitwise': dict(uni.count),
            'digest_equal': dict(one.digest) == dict(uni.digest), 'equivalent': same}


def _labels(bench):
    import loader6 as LD
    return [v['label'] for v in LD.Bench(bench).variants]


def equivalence():
    # each benchmark's frozen harness is a module called `measure`: one fresh process per task avoids import collisions
    os.sched_setaffinity(0, set(range(16, 22)))
    ctx = mp.get_context('spawn')
    with ctx.Pool(3, maxtasksperchild=1) as pool:
        labels = dict(zip(('iot', 'tpcx', 'tsbs'), pool.map(_labels, ('iot', 'tpcx', 'tsbs'))))
    jobs = [(b, s, l) for b in ('iot', 'tpcx', 'tsbs') for l in labels[b] for s in ('S0', 'S1')]
    with ctx.Pool(6, maxtasksperchild=1) as pool:
        res = pool.map(_equiv_one, jobs, chunksize=1)
    out = {'created_utc': C.now(), 'method': 'driver-free capture of every write; one-shot frozen loader over the whole scale vs unit-wise '
                                             'frozen loader + exact global-max merge; per-table row counts and multiset digests must be equal',
           'tpcx_note': 'one-shot side uses the frozen in-memory generator events(); unit side streams the Step 3 file, so equality also '
                        'proves file == frozen generator', 'results': res, 'status': 'PASS' if all(r['equivalent'] for r in res) else 'FAIL'}
    C.dump(STEP6 / 'correctness/LOADER_EQUIVALENCE.json', out)
    print('EQUIVALENCE', out['status'], sum(r['equivalent'] for r in res), '/', len(res))


if __name__ == '__main__':
    {'integrity': integrity, 'shards': shards, 'equivalence': equivalence}[sys.argv[1]]()
