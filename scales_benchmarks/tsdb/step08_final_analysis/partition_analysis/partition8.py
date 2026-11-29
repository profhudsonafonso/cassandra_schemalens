"""Step 8A - offline physical partition distribution of every (benchmark, scale, deployment, table).

    python partition8.py run [--jobs N]      # reconstruct all 156 deployment-scales (39 physical deployments x S0-S3)
    python partition8.py tables              # build the partition_analysis/*.csv outputs from the per-job JSON results

Method (bounded memory, no Cassandra): the Step 6 loader's unit functions (frozen materializers, WritePlans, physical row
mappings, frozen DDL) are executed unit by unit on the validated datasets through a driver-free CaptureSession that
  * records every CREATE TABLE actually executed by the frozen code and parses PRIMARY KEY ((partition), clustering);
  * for each physical row, increments rows[partition key] and logical_bytes[partition key];
  * for the single cross-host table (TSBS ts5_global_max_minute), keeps the set of final primary keys (per-shard partial
    maxima are merged exactly, as in Step 6), so rows are not double counted.
Totals are validated against the Step 6 per-table write counts (exact equality required).

Byte semantics: `logical_payload_bytes` = sum of the serialized value sizes of the cells written (text UTF-8 length, bigint 8,
double 8, int 4, date 4, uuid 16, NULL 0) - an uncompressed payload estimate WITHOUT Cassandra row/cell overhead or
compression; it is NOT a physical byte count. Cassandra partition-size estimates come from Step 6 tablestats / tablehistograms
(estimates); allocated bytes per table and node come from Step 6 du measurements. Exact compressed per-partition physical bytes
are UNAVAILABLE (Cassandra does not expose them; the keyspaces were removed in Step 7).
Quantiles: nearest-rank (p-th percentile = value at rank ceil(p/100 * n) of the sorted per-partition values).
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import math
import multiprocessing as mp
import os
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEP8 = HERE.parent
REPO = STEP8.parents[2]
S6 = REPO / 'scales_benchmarks/tsdb/step06_storage_calibration'
OUT = HERE / 'jobs'
SCALES = ['S0', 'S1', 'S2', 'S3']
GLOBAL_TABLES = {'ts5_cpu_global_max_minute'}
TEMPORAL = re.compile(r'(bucket|day|hour|minute|window|_ms$|_ns$|date|time)', re.I)
INSERT_RE = re.compile(r'INSERT\s+INTO\s+([A-Za-z_][\w.]*)\s*\(([^)]*)\)', re.I)
CREATE_RE = re.compile(r'CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([A-Za-z_][\w.]*)\s*\((.*)\)', re.I | re.S)


def parse_ddl(ddl):
    m = CREATE_RE.search(ddl)
    table = m.group(1).split('.')[-1]; body = m.group(2)
    pk = re.search(r'PRIMARY\s+KEY\s*\((.*?)\)\s*\)?\s*(?:WITH|$)', body + ')', re.I | re.S)
    inner = re.search(r'PRIMARY\s+KEY\s*\(\s*(\((.*?)\)|[^,)]+)\s*(?:,(.*?))?\)', body, re.I | re.S)
    if inner.group(2) is not None:
        part = [c.strip() for c in inner.group(2).split(',')]
    else:
        part = [inner.group(1).strip()]
    clus = [c.strip() for c in (inner.group(3) or '').split(',') if c.strip()]
    types = {}
    for line in body.split(','):
        t = line.strip().split()
        if len(t) >= 2 and not t[0].upper().startswith('PRIMARY') and t[0] not in ('(',):
            types[t[0].strip('(')] = t[1].strip(')').lower()
    return table, part, clus, types


def vsize(v):
    if v is None:
        return 0
    if isinstance(v, bool):
        return 1
    if isinstance(v, int):
        return 8
    if isinstance(v, float):
        return 8
    if isinstance(v, str):
        return len(v.encode())
    s = type(v).__name__
    return 16 if s == 'UUID' else 4 if s == 'date' else len(str(v))


class FakeStmt:
    def __init__(self, q):
        self.query_string = q; self.query_id = hash(q)


class CaptureSession:
    """Driver-free stand-in for the frozen loaders: counts physical rows per partition key."""

    def __init__(self):
        self.keyspace = 'offline_ks'; self.keyspace_target = 'offline_ks'
        self.ddl, self.tables = {}, {}
        self.rows = collections.defaultdict(collections.Counter); self.lbytes = collections.defaultdict(collections.Counter)
        self.global_keys = collections.defaultdict(dict); self.meta = {}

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
            if re.match(r'\s*CREATE\s+TABLE', q, re.I):
                t, part, clus, types = parse_ddl(q)
                if t not in self.tables:
                    self.tables[t] = {'partition_key': part, 'clustering_key': clus, 'types': types}; self.ddl[t] = q.strip()
            return []
        m = self.meta.get(q.query_string)
        if m is None:
            g = INSERT_RE.search(q.query_string); t = g.group(1).split('.')[-1]; cols = [c.strip() for c in g.group(2).split(',')]
            info = self.tables[t]; m = (t, cols, [cols.index(c) for c in info['partition_key']],
                                         [cols.index(c) for c in info['partition_key'] + info['clustering_key']])
            self.meta[q.query_string] = m
        t, cols, pidx, fidx = m
        pk = tuple(str(params[i]) for i in pidx)
        if t in GLOBAL_TABLES:                               # final rows = distinct full primary keys (partial maxima merged)
            self.global_keys[t][tuple(str(params[i]) for i in fidx)] = (pk, sum(vsize(v) for v in params)); return None
        self.rows[t][pk] += 1; self.lbytes[t][pk] += sum(vsize(v) for v in params)


def stats(values):
    v = sorted(values); n = len(v)
    if not n:
        return {}
    mean = sum(v) / n; sd = math.sqrt(sum((x - mean) ** 2 for x in v) / n)
    q = lambda p: v[max(0, min(n - 1, math.ceil(p / 100 * n) - 1))]
    return {'n': n, 'min': v[0], 'max': v[-1], 'mean': mean, 'std_pop': sd, 'p50': q(50), 'p95': q(95), 'p99': q(99), 'cv': sd / mean if mean else None}


def job(args):
    bench, scale, label = args
    out = OUT / f'{bench}_{scale}_{label}.json'
    if out.exists():
        return str(out)
    sys.path.insert(0, str(S6))
    import loader6 as LD
    B = LD.Bench(bench)
    vs = {v['label']: v for v in B.variants}; v = vs[label]
    cap = CaptureSession(); t0 = time.time()
    if bench == 'iot' and v['kind'] == 'baseline':
        cap.execute(B.table_ddl(B.sensors))
    units = (B.tpcx_units(scale, 'seed') + B.tpcx_units(scale, 'dynamic')) if bench == 'tpcx' else getattr(B, f'{bench}_units')(scale)
    if bench == 'tpcx':                                     # frozen create_keyspace executes the DDL
        B.M.create_keyspace(type('Cl', (), {'session': cap})(), 'offline_ks', B.comp[v['deployment_id']], B.ddl)
    for i, u in enumerate(units):
        getattr(B, f'{bench}_load_unit')(cap, v, scale, u, i == 0)
    res = {'benchmark': bench, 'scale': scale, 'deployment': label, 'kind': v['kind'], 'seconds': round(time.time() - t0, 1), 'tables': {}}
    for t, info in cap.tables.items():
        if t in GLOBAL_TABLES:
            rows = collections.Counter(); lb = collections.Counter()
            for pk, sz in cap.global_keys[t].values():
                rows[pk] += 1; lb[pk] += sz
        else:
            rows, lb = cap.rows[t], cap.lbytes[t]
        part = info['partition_key']
        temporal = [c for c in part if TEMPORAL.search(c)]; entity = [c for c in part if c not in temporal]
        ti = [part.index(c) for c in temporal]
        buckets = {tuple(k[i] for i in ti) for k in rows} if temporal else None
        combos = {k for k in rows} if temporal and entity else None
        if t == 'baseline_series_bigint':                    # original TSBS key 'cpu,<tags>#<metric>#<YYYY-MM-DD>': day embedded in series_id
            temporal = ['series_id (embedded #YYYY-MM-DD day suffix)']; entity = ['series_id (embedded host tags + metric)']
            buckets = {k[0].rsplit('#', 1)[-1] for k in rows}; combos = set(rows)
        rs = stats(list(rows.values())); bs = stats(list(lb.values()))
        res['tables'][t] = {'partition_key': part, 'clustering_key': info['clustering_key'], 'temporal_bucket_columns': temporal,
                            'entity_columns': entity, 'ddl': cap.ddl[t], 'physical_rows': sum(rows.values()), 'distinct_partitions': len(rows),
                            'distinct_temporal_buckets': len(buckets) if buckets is not None else 'NOT_APPLICABLE',
                            'distinct_entity_bucket_combinations': len(combos) if combos is not None else 'NOT_APPLICABLE',
                            'rows_per_partition': rs, 'logical_payload_bytes_per_partition': bs,
                            'top_partitions_by_rows': [[list(k), c] for k, c in rows.most_common(3)]}
    out.write_text(json.dumps(res, indent=1, default=str) + '\n')
    return str(out)


def run(jobs_n):
    OUT.mkdir(exist_ok=True)
    sys.path.insert(0, str(S6))
    labels = {}
    ctx = mp.get_context('spawn')
    with ctx.Pool(3, maxtasksperchild=1) as p:          # each benchmark harness is a module named `measure`: one process per benchmark
        for b, ls in zip(('iot', 'tpcx', 'tsbs'), p.map(_labels, ('iot', 'tpcx', 'tsbs'))):
            labels[b] = ls
    weight = {'S3': 0, 'S2': 1, 'S1': 2, 'S0': 3}
    todo = sorted([(b, s, l) for b in labels for s in SCALES for l in labels[b]], key=lambda x: (weight[x[1]], x[0] != 'tsbs'))
    with ctx.Pool(jobs_n, maxtasksperchild=1) as p:
        for i, r in enumerate(p.imap_unordered(job, todo), 1):
            print(i, len(todo), Path(r).name, flush=True)


def _labels(b):
    sys.path.insert(0, str(S6))
    import loader6 as LD
    return [v['label'] for v in LD.Bench(b).variants]


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('cmd'); ap.add_argument('--jobs', type=int, default=16)
    a = ap.parse_args()
    if a.cmd == 'run':
        run(a.jobs)


# ------------------------------------------------------------------------------------------------ output tables
def record_type(table):
    t = table.lower()
    for pre, kind in (('ts0', 'raw metric cell row'), ('ts1', 'raw metric cell row (bucketed)'), ('ts2', 'wide row (one row per entity x timestamp)'),
                      ('ts3', 'raw event row (sensor x time bucket partition)'), ('ts4', 'latest-value row'), ('ts5', 'rollup aggregation record'),
                      ('ts6', 'dimension aggregation record'), ('baseline_series', 'raw metric cell row (original TSBS series)'),
                      ('b_tpcx', 'raw event row (logical baseline)'), ('iot_reference', 'wide row (reference device x timestamp)')):
        if t.startswith(pre):
            return kind
    return 'physical row'


def wcsv(name, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with (HERE / name).open('w', newline='') as f:
        import csv as _csv
        w = _csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


def step6_writes():
    """Step 6 per-table physical write counts (PASS results) for validation of the reconstruction."""
    out = {}
    for p in glob.glob(str(S6 / 'calibration/*/*/*/RESULT.json')):
        r = json.loads(Path(p).read_text()); w = collections.Counter()
        for ld in r['loads'].values():
            w.update(ld['writes_per_table'])
        out[(r['benchmark'], r['scale'], r['deployment'])] = dict(w)
    return out


def tables():
    import csv as _csv
    import hashlib
    sw = step6_writes()
    pt = {(r['benchmark'], r['scale'], r['deployment'], r['table'], r['node']): r for r in _csv.DictReader((S6 / 'analysis/STORAGE_PER_TABLE_SCALES.csv').open())
          if r['phase'] in ('after_load', 'after_ingestion')}
    inv, buck, rowst, bytest, large, summ, valid = [], [], [], [], [], [], []
    res = [json.loads(Path(p).read_text()) for p in sorted(glob.glob(str(OUT / '*.json')))]
    for r in res:
        b, s, d = r['benchmark'], r['scale'], r['deployment']; tot_rows = tot_parts = 0; maxrows = 0
        for t, x in sorted(r['tables'].items()):
            key = dict(benchmark=b, scale=s, deployment=d, table=t)
            if s == 'S0':
                inv.append({'benchmark': b, 'deployment': d, 'table': t, 'record_type': record_type(t), 'partition_key': ','.join(x['partition_key']),
                            'clustering_key': ','.join(x['clustering_key']), 'temporal_bucket_columns': ','.join(x['temporal_bucket_columns']) or 'NOT_APPLICABLE',
                            'entity_columns': ','.join(x['entity_columns']), 'ddl_sha256': hashlib.sha256(x['ddl'].encode()).hexdigest(), 'ddl': ' '.join(x['ddl'].split())})
            buck.append({**key, 'distinct_temporal_buckets': x['distinct_temporal_buckets'], 'distinct_entity_bucket_combinations': x['distinct_entity_bucket_combinations'],
                         'distinct_partition_keys': x['distinct_partitions'], 'temporal_bucket_columns': ','.join(x['temporal_bucket_columns']) or 'NOT_APPLICABLE'})
            rs = x['rows_per_partition']
            rowst.append({**key, 'record_type': record_type(t), 'physical_rows': x['physical_rows'], 'distinct_partitions': x['distinct_partitions'],
                          **{f'rows_per_partition_{k2}': rs.get(k2) for k2 in ('mean', 'min', 'max', 'std_pop', 'p50', 'p95', 'p99', 'cv')},
                          'quantile_convention': 'nearest-rank'})
            bs = x['logical_payload_bytes_per_partition']
            nodes = [pt.get((b, s, d, t, n)) for n in ('sl_scales_tsdb_rf3_n1', 'sl_scales_tsdb_rf3_n2', 'sl_scales_tsdb_rf3_n3')]
            nodes = [n for n in nodes if n]
            est = lambda f: max(float(n[f]) for n in nodes if n.get(f) not in ('', None)) if nodes and any(n.get(f) not in ('', None) for n in nodes) else 'UNAVAILABLE'
            bytest.append({**key, **{f'logical_payload_bytes_{k2}': bs.get(k2) for k2 in ('mean', 'min', 'max', 'std_pop', 'p50', 'p95', 'p99', 'cv')},
                           'logical_semantics': 'reconstructed uncompressed cell payload (no Cassandra overhead, no compression)',
                           'cassandra_estimate_partition_mean_bytes_max_node': est('partition_mean_bytes'),
                           'cassandra_estimate_partition_max_bytes_max_node': est('partition_max_bytes'),
                           'cassandra_histogram_p50_bytes': est('partition_p50_bytes'), 'cassandra_histogram_p95_bytes': est('partition_p95_bytes'),
                           'cassandra_histogram_p99_bytes': est('partition_p99_bytes'),
                           'allocated_table_bytes_per_node': ';'.join(str(n['allocated_bytes']) for n in nodes) if nodes else 'UNAVAILABLE',
                           'exact_physical_bytes_per_partition': 'UNAVAILABLE'})
            for thr, lab in ((10 * 2 ** 20, '>10MiB'), (100 * 2 ** 20, '>100MiB')):
                if (bs.get('max') or 0) > thr or (isinstance(est('partition_max_bytes'), float) and est('partition_max_bytes') > thr):
                    large.append({**key, 'threshold': lab, 'logical_payload_max_bytes': bs.get('max'), 'cassandra_estimate_max_bytes': est('partition_max_bytes'),
                                  'rows_in_largest_partition': rs.get('max'), 'partitions': x['distinct_partitions'], 'top_partitions': json.dumps(x['top_partitions_by_rows'])})
            s6 = sw.get((b, s, d), {}).get(t)
            valid.append({**key, 'reconstructed_rows': x['physical_rows'], 'step6_rows_written': s6, 'equal': s6 == x['physical_rows']})
            tot_rows += x['physical_rows']; tot_parts += x['distinct_partitions']; maxrows = max(maxrows, rs.get('max') or 0)
        agg = [n for n in _csv.DictReader((S6 / 'analysis/STORAGE_AGGREGATE_SCALES.csv').open()) if n['benchmark'] == b and n['scale'] == s and n['deployment'] == d
               and n['phase'] in ('after_load', 'after_ingestion')]
        summ.append({'benchmark': b, 'scale': s, 'deployment': d, 'tables': len(r['tables']), 'physical_rows': tot_rows, 'distinct_partitions': tot_parts,
                     'max_rows_in_a_partition': maxrows, 'aggregate_allocated_bytes_step6': agg[0]['aggregate_allocated_bytes'] if agg else 'UNAVAILABLE',
                     'allocated_bytes_per_node_step6': f"{agg[0]['per_node_allocated_min']}-{agg[0]['per_node_allocated_max']}" if agg else 'UNAVAILABLE',
                     'reconstruction_seconds': r['seconds']})
    order = {'S0': 0, 'S1': 1, 'S2': 2, 'S3': 3}
    growth = []
    by = collections.defaultdict(dict)
    for x in rowst:
        by[(x['benchmark'], x['deployment'], x['table'])][x['scale']] = x
    for (b, d, t), sc in sorted(by.items()):
        ss = sorted(sc, key=order.get)
        for a, c in zip(ss, ss[1:]):
            pr = sc[c]['distinct_partitions'] / sc[a]['distinct_partitions']; rr = sc[c]['rows_per_partition_mean'] / sc[a]['rows_per_partition_mean']
            growth.append({'benchmark': b, 'deployment': d, 'table': t, 'from': a, 'to': c, 'partition_count_ratio': pr, 'mean_rows_per_partition_ratio': rr,
                           'rows_ratio': sc[c]['physical_rows'] / sc[a]['physical_rows'],
                           'growth_mode': 'MORE_PARTITIONS' if pr > 1.5 and rr < 1.5 else 'LARGER_PARTITIONS' if rr > 1.5 and pr < 1.5 else 'BOTH' if pr > 1.5 else 'CONSTANT'})
    pn = [{'benchmark': n['benchmark'], 'scale': n['scale'], 'deployment': n['deployment'], 'node': n['node'], 'allocated_physical_bytes': n['allocated_physical_bytes'],
           'apparent_file_bytes': n['apparent_file_bytes'], 'partition_count_estimate': n['partition_count_estimate'], 'max_partition_bytes_estimate': n['max_partition_bytes'],
           'sstable_count': n['sstable_count'], 'note': 'RF3 on 3 nodes: every node holds one full replica'}
          for n in _csv.DictReader((S6 / 'analysis/STORAGE_PER_NODE_SCALES.csv').open()) if n['phase'] in ('after_load', 'after_ingestion')]
    avail = [{'metric': m, 'status': st_, 'source': src} for m, st_, src in (
        ('distinct occupied temporal buckets', 'EXACT_RECONSTRUCTED', 'frozen materializers + frozen DDL (NOT_APPLICABLE when no temporal bucket in the partition key)'),
        ('distinct entity-bucket combinations', 'EXACT_RECONSTRUCTED', 'idem'), ('distinct complete partition keys', 'EXACT_RECONSTRUCTED', 'idem'),
        ('total physical records', 'EXACT_RECONSTRUCTED + VALIDATED', 'equal to Step 6 rows written (exhaustive read-back in Step 6)'),
        ('records per partition (mean/min/max/std/p50/p95/p99/CV)', 'EXACT_RECONSTRUCTED', 'nearest-rank quantiles; population std'),
        ('logical payload bytes per partition', 'RECONSTRUCTED_ESTIMATE', 'uncompressed cell payload; no Cassandra overhead or compression'),
        ('Cassandra partition size (mean/max)', 'CASSANDRA_ESTIMATE', 'Step 6 nodetool tablestats (compacted partition bytes)'),
        ('partition size percentiles', 'CASSANDRA_HISTOGRAM_ESTIMATE', 'Step 6 nodetool tablehistograms'),
        ('allocated table bytes per node', 'MEASURED', 'Step 6 du -B1 per table directory and node'),
        ('exact compressed physical bytes per partition', 'UNAVAILABLE', 'not exposed by Cassandra; Step 6 keyspaces removed in Step 7'))]
    for name, data in (('METRIC_AVAILABILITY.csv', avail), ('PARTITION_KEY_INVENTORY.csv', inv), ('BUCKET_DISTRIBUTION.csv', buck),
                       ('PARTITION_ROW_STATISTICS.csv', rowst), ('PARTITION_BYTE_STATISTICS.csv', bytest), ('LARGE_PARTITION_STATISTICS.csv', large),
                       ('PER_NODE_DISTRIBUTION.csv', pn), ('DEPLOYMENT_SCALE_SUMMARY.csv', summ), ('CROSS_SCALE_PARTITION_GROWTH.csv', growth),
                       ('RECONSTRUCTION_VALIDATION.csv', valid)):
        wcsv(name, data)
    print('TABLES', len(res), 'deployment-scales;', 'validation all equal:', all(v['equal'] for v in valid), sum(not v['equal'] for v in valid), 'mismatches')


if __name__ == '__main__' and sys.argv[1] == 'tables':
    tables()
