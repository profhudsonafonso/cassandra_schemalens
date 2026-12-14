"""Step 8D Task B - full-primary-key uniqueness, mutation-vs-live-row and value-size audit (offline, no Cassandra).

    python uniq8d.py run --scope executed [--jobs N]   # S0-S2 all benchmarks + S3 IoT/TPCx (TSBS S3 is behind a resource gate)
    python uniq8d.py tables                            # PRIMARY_KEY_UNIQUENESS_AUDIT.csv, MUTATION_VS_LIVE_ROWS.csv, VALUE_SIZE_AUDIT.csv

The frozen Step 6 unit functions (materializers, WritePlans, DDL) are replayed through AuditSession, a stricter subclass of the
Step 8A CaptureSession that
  * counts every emitted INSERT mutation per table (what Step 6 `writes_per_table` and Step 8A `physical_rows` count);
  * stores a 128-bit BLAKE2b digest of the typed FULL primary key of every mutation in a disk-friendly byte buffer, then sorts the
    digests (numpy lexsort, memory ~16 bytes/mutation) to count distinct live rows exactly up to digest collisions (p < 1e-20);
  * classifies every statement: CREATE TABLE (parsed), other DDL / reads (ignored, counted), and ANY non-INSERT mutation
    (UPDATE / DELETE / BATCH / string INSERT) as UNSUPPORTED (counted, never silently dropped);
  * records the Python type and NULL count of every bound column and recomputes the value size with the declared CQL type.
Results go to uniqueness/jobs/*.json; historical Step 8A jobs are not touched.
"""
from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
import hashlib
import importlib.util
import json
import multiprocessing as mp
import re
import sys
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
S8D = HERE.parent
TS = S8D.parent
S6 = TS / 'step06_storage_calibration'
S8 = TS / 'step08_final_analysis'
OUT = HERE / 'jobs'
_spec = importlib.util.spec_from_file_location('partition8', S8 / 'partition_analysis/partition8.py')
P8 = importlib.util.module_from_spec(_spec); sys.modules['partition8'] = P8; _spec.loader.exec_module(P8)

EXECUTED = {'iot': ['S0', 'S1', 'S2', 'S3'], 'tpcx': ['S0', 'S1', 'S2', 'S3'], 'tsbs': ['S0', 'S1', 'S2']}
GATED = {'tsbs': ['S3']}
FIXED = {'bigint': 8, 'double': 8, 'int': 4, 'float': 4, 'uuid': 16, 'date': 4, 'timestamp': 8, 'boolean': 1, 'smallint': 2}
PY_OK = {'text': (str,), 'bigint': (int,), 'int': (int,), 'double': (float, int), 'float': (float, int), 'uuid': (uuid.UUID,),
         'date': (dt.date,), 'timestamp': (dt.datetime, int), 'boolean': (bool,)}
MUTATION = re.compile(r'\s*(INSERT|UPDATE|DELETE|BEGIN\s+(UNLOGGED\s+|COUNTER\s+)?BATCH)\b', re.I)


def declared_types(ddl):
    """Robust column -> CQL type map from the column-definition part of CREATE TABLE only (before PRIMARY KEY).
    Step 8A parse_ddl also scans the PRIMARY KEY and WITH CLUSTERING ORDER clauses, so e.g. 'event_id ASC' overwrites
    event_id's type with 'asc' (confirmed defect; Step 8A byte counts do not use that map and are unaffected)."""
    body = P8.CREATE_RE.search(ddl).group(2)
    cols = re.split(r',\s*PRIMARY\s+KEY', body, flags=re.I)[0]
    out = {}
    for part in cols.split(','):
        t = part.strip().split()
        if len(t) >= 2:
            out[t[0]] = t[1].lower()
    return out


def corrected(r, ddl):
    """Exact correction of the declared-type byte total and type check for columns whose Step 8A-parsed type was wrong.
    Bytes per value differ only for fixed-size types (uuid 16 vs len(str(uuid)) 36); text-like types use the UTF-8 length either way."""
    good = declared_types(ddl); bad = {c: r['types'].get(c) for c in good if r['types'].get(c) != good[c]}
    delta = 0; mism = 0
    for c, wrong in bad.items():
        nonnull = r['emitted_mutations'] - r['null_cells'].get(c, 0); py = set(r['python_types'].get(c, []))
        if good[c] == 'uuid' and py == {'UUID'}:
            delta += (16 - 36) * nonnull
        elif good[c] in ('text', 'varchar', 'ascii') and py <= {'str', 'NoneType'}:
            pass
        elif good[c] in FIXED and py:
            raise ValueError(f'uncorrectable column {c}: {wrong} -> {good[c]} ({py})')
        okmap = {'text': {'str'}, 'bigint': {'int'}, 'double': {'float', 'int'}, 'uuid': {'UUID'}, 'date': {'date', 'Date'}}
        if not (py - {'NoneType'}) <= okmap.get(good[c], py):
            mism += nonnull
    return good, bad, r['logical_bytes_declared_type'] + delta, mism


def typed_size(cql, v):
    """Serialized value size under the DECLARED CQL type (None -> 0, i.e. no cell bytes; Cassandra writes no value)."""
    if v is None:
        return 0
    if cql in ('text', 'varchar', 'ascii'):
        return len(str(v).encode())
    return FIXED.get(cql, len(str(v)))


def ok_type(cql, v):
    if v is None:
        return True
    if type(v).__name__ == 'Date':                      # cassandra.util.Date
        return cql == 'date'
    if isinstance(v, bool) and cql != 'boolean':
        return False
    return isinstance(v, PY_OK.get(cql, (object,)))


class AuditSession(P8.CaptureSession):
    def __init__(self):
        super().__init__()
        self.mut = collections.Counter(); self.buf = collections.defaultdict(bytearray)
        self.nulls = collections.defaultdict(collections.Counter); self.pytypes = collections.defaultdict(lambda: collections.defaultdict(set))
        self.mismatch = collections.defaultdict(collections.Counter); self.b_p8 = collections.Counter(); self.b_typed = collections.Counter()
        self.ignored = collections.Counter(); self.unsupported = collections.Counter(); self.unsupported_examples = []

    def execute(self, q, params=None, *a, **k):
        if isinstance(q, str):
            if re.match(r'\s*CREATE\s+TABLE', q, re.I):
                return super().execute(q, params)
            if MUTATION.match(q):
                self.unsupported['string_mutation'] += 1; self.unsupported_examples.append(q[:160]); return []
            self.ignored[q.strip().split()[0].upper()] += 1; return []
        if not hasattr(q, 'query_string'):
            self.unsupported[type(q).__name__] += 1; self.unsupported_examples.append(repr(q)[:160]); return None
        if not P8.INSERT_RE.search(q.query_string):
            self.unsupported['prepared_non_insert'] += 1; self.unsupported_examples.append(q.query_string[:160]); return None
        m = self.meta.get(q.query_string)
        if m is None:
            g = P8.INSERT_RE.search(q.query_string); t = g.group(1).split('.')[-1]; cols = [c.strip() for c in g.group(2).split(',')]
            info = self.tables[t]
            m = (t, cols, [cols.index(c) for c in info['partition_key']], [cols.index(c) for c in info['partition_key'] + info['clustering_key']])
            self.meta[q.query_string] = m
        t, cols, _pidx, fidx = m; types = self.tables[t]['types']
        self.mut[t] += 1
        self.buf[t] += hashlib.blake2b(repr(tuple(params[i] for i in fidx)).encode(), digest_size=16).digest()
        for c, v in zip(cols, params):
            cq = types.get(c, '?')
            if v is None:
                self.nulls[t][c] += 1
            self.pytypes[t][c].add(type(v).__name__)
            if not ok_type(cq, v):
                self.mismatch[t][c] += 1
            self.b_p8[t] += P8.vsize(v); self.b_typed[t] += typed_size(cq, v)
        return None


def distinct(buf):
    import numpy as np
    if not buf:
        return 0, 0
    a = np.frombuffer(bytes(buf), dtype='<u8').reshape(-1, 2)
    o = np.lexsort((a[:, 1], a[:, 0])); s = a[o]
    dup = int(np.count_nonzero((s[1:, 0] == s[:-1, 0]) & (s[1:, 1] == s[:-1, 1])))
    return len(s) - dup, dup


def distinct_lowmem(buf):
    """Exact (up to the 128-bit digest) distinct count with ~24 bytes/mutation peak: sort only the high 64-bit word (copy),
    then confirm candidate repeats (equal high words, expected ~n^2/2^65) on the full 128 bits. Same result as distinct()."""
    import numpy as np
    if not buf:
        return 0, 0
    a = np.frombuffer(buf, dtype='<u8').reshape(-1, 2)          # zero-copy view of the bytearray
    hi = np.sort(a[:, 0])
    cand = np.unique(hi[1:][hi[1:] == hi[:-1]]); del hi
    if cand.size == 0:
        return len(a), 0
    sel = a[np.isin(a[:, 0], cand)]
    n_sel = len(sel); n_sel_distinct = len({(int(x), int(y)) for x, y in sel})
    dup = n_sel - n_sel_distinct
    return len(a) - dup, dup


def job(args):
    bench, scale, label = args
    out = OUT / f'{bench}_{scale}_{label}.json'
    if out.exists():
        return str(out)
    sys.path.insert(0, str(S6))
    import loader6 as LD
    B = LD.Bench(bench); v = {x['label']: x for x in B.variants}[label]
    cap = AuditSession(); t0 = time.time()
    if bench == 'iot' and v['kind'] == 'baseline':
        cap.execute(B.table_ddl(B.sensors))
    units = (B.tpcx_units(scale, 'seed') + B.tpcx_units(scale, 'dynamic')) if bench == 'tpcx' else getattr(B, f'{bench}_units')(scale)
    if bench == 'tpcx':
        B.M.create_keyspace(type('Cl', (), {'session': cap})(), 'offline_ks', B.comp[v['deployment_id']], B.ddl)
    for i, u in enumerate(units):
        getattr(B, f'{bench}_load_unit')(cap, v, scale, u, i == 0)
    res = {'benchmark': bench, 'scale': scale, 'deployment': label, 'seconds': round(time.time() - t0, 1),
           'ignored_statements': dict(cap.ignored), 'unsupported_statements': dict(cap.unsupported),
           'unsupported_examples': cap.unsupported_examples[:5], 'tables': {}}
    for t, info in cap.tables.items():
        d, dup = distinct_lowmem(cap.buf[t]); cap.buf[t] = bytearray()
        res['tables'][t] = {'partition_key': info['partition_key'], 'clustering_key': info['clustering_key'], 'types': info['types'],
                            'emitted_mutations': cap.mut[t], 'distinct_full_primary_keys': d, 'repeated_full_pk_mutations': dup,
                            'null_cells': dict(cap.nulls[t]), 'python_types': {c: sorted(s) for c, s in cap.pytypes[t].items()},
                            'type_mismatches': dict(cap.mismatch[t]), 'logical_bytes_step8_vsize': cap.b_p8[t],
                            'logical_bytes_declared_type': cap.b_typed[t]}
    OUT.mkdir(exist_ok=True); out.write_text(json.dumps(res, indent=1) + '\n')
    return str(out)


def run(jobs_n, scope='executed'):
    OUT.mkdir(exist_ok=True)
    ctx = mp.get_context('spawn')
    with ctx.Pool(3, maxtasksperchild=1) as p:
        labels = dict(zip(('iot', 'tpcx', 'tsbs'), p.map(P8._labels, ('iot', 'tpcx', 'tsbs'))))
    w = {'S3': 0, 'S2': 1, 'S1': 2, 'S0': 3}
    plan = EXECUTED if scope == 'executed' else GATED if scope == 'tsbs-s3' else None
    todo = sorted([(b, s, l) for b in plan for s in plan[b] for l in labels[b]], key=lambda x: (w[x[1]], x[0] != 'tsbs'))
    hist = {p.stem for p in (S8 / 'partition_analysis/jobs').glob('*.json')}
    todo = [t for t in todo if f'{t[0]}_{t[1]}_{t[2]}' in hist]                 # only deployments that exist at that scale in Step 8A
    with ctx.Pool(jobs_n, maxtasksperchild=1) as p:
        for i, r in enumerate(p.imap_unordered(job, todo), 1):
            print(i, len(todo), Path(r).name, flush=True)


def tables():
    hist = {}
    for p in (S8 / 'partition_analysis/jobs').glob('*.json'):
        j = json.loads(p.read_text()); hist[(j['benchmark'], j['scale'], j['deployment'])] = j
    s6 = P8.step6_writes()
    uq, mv, vs = [], [], []
    for p in sorted(OUT.glob('*.json')):
        j = json.loads(p.read_text()); key = (j['benchmark'], j['scale'], j['deployment'])
        h = hist[key]['tables']; w6 = s6.get(key, {})
        for t, r in j['tables'].items():
            glob_t = t in P8.GLOBAL_TABLES
            dup = r['repeated_full_pk_mutations']
            status = ('EXPECTED_MERGE_OF_PER_SHARD_PARTIAL_MAXIMA' if glob_t and dup else 'UNIQUE' if dup == 0 else 'REPEATED_FULL_PK_UPSERTS')
            uq.append({'benchmark': j['benchmark'], 'scale': j['scale'], 'deployment': j['deployment'], 'table': t,
                       'full_primary_key': '((' + ','.join(r['partition_key']) + '),' + ','.join(r['clustering_key']) + ')',
                       'emitted_mutations': r['emitted_mutations'], 'distinct_full_primary_keys': r['distinct_full_primary_keys'],
                       'repeated_full_pk_mutations': dup, 'global_table_special_handling': glob_t, 'status': status,
                       'unsupported_statements_in_job': sum(j['unsupported_statements'].values()), 'method': 'exact replay; 128-bit BLAKE2b digest sort'})
            live_hist = h[t]['physical_rows']
            mv.append({'benchmark': j['benchmark'], 'scale': j['scale'], 'deployment': j['deployment'], 'table': t,
                       'step6_writes_per_table': w6.get(t, 'NOT_RECORDED'), 'step8a_physical_rows': live_hist,
                       'emitted_mutations_8d': r['emitted_mutations'], 'distinct_live_rows_8d': r['distinct_full_primary_keys'],
                       'step8a_rows_equal_distinct_live_rows': live_hist == r['distinct_full_primary_keys'],
                       'step6_counts': 'emitted INSERT mutations (after the exact ts5 global-max merge)' if glob_t else 'emitted INSERT mutations'})
            nn = sum(r['null_cells'].values())
            good, bad, typed_corr, mism_corr = corrected(r, h[t]['ddl'])
            vs.append({'benchmark': j['benchmark'], 'scale': j['scale'], 'deployment': j['deployment'], 'table': t,
                       'declared_types': ';'.join(f'{c}:{ty}' for c, ty in sorted(good.items())),
                       'step8a_parse_ddl_type_map_errors': ';'.join(f'{c}:{w}->{good[c]}' for c, w in sorted(bad.items())) or 'none',
                       'python_types': ';'.join(f'{c}:{"|".join(ty)}' for c, ty in sorted(r['python_types'].items())),
                       'type_mismatch_cells': mism_corr, 'null_cells': nn,
                       'logical_bytes_step8_vsize': r['logical_bytes_step8_vsize'], 'logical_bytes_declared_type': typed_corr,
                       'bytes_equal': r['logical_bytes_step8_vsize'] == typed_corr,
                       'step8a_logical_bytes_total': round(h[t]['logical_payload_bytes_per_partition'].get('mean', 0) * h[t]['distinct_partitions']),
                       'note': 'global table: Step 8A keeps final rows only, 8D sums all emitted partial maxima' if glob_t else ''})
    def w(name, rows):
        with (HERE / name).open('w', newline='') as f:
            wr = csv.DictWriter(f, fieldnames=list(rows[0])); wr.writeheader(); wr.writerows(rows)
    w('PRIMARY_KEY_UNIQUENESS_AUDIT.csv', uq); w('MUTATION_VS_LIVE_ROWS.csv', mv); w('VALUE_SIZE_AUDIT.csv', vs)
    s3 = []                                                     # gated TSBS S3 replay vs Step 8A, per deployment and table
    for p in sorted(OUT.glob('tsbs_S3_*.json')):
        j = json.loads(p.read_text()); h = hist[('tsbs', 'S3', j['deployment'])]['tables']
        for t, r in j['tables'].items():
            g = t in P8.GLOBAL_TABLES; hb = h[t]['logical_payload_bytes_per_partition']; b8a = hb['mean'] * hb['n']
            s3.append({'deployment': j['deployment'], 'table': t, 'emitted_mutations': r['emitted_mutations'], 'distinct_live_rows': r['distinct_full_primary_keys'],
                       'repeated_full_pk_mutations': r['repeated_full_pk_mutations'],
                       'status': ('EXPECTED_MERGE_OF_PER_SHARD_PARTIAL_MAXIMA' if g and r['repeated_full_pk_mutations'] else 'UNIQUE' if not r['repeated_full_pk_mutations'] else 'REPEATED_FULL_PK_UPSERTS'),
                       'step8a_physical_rows': h[t]['physical_rows'], 'live_rows_equal_step8a': h[t]['physical_rows'] == r['distinct_full_primary_keys'],
                       'logical_bytes_8d_emitted': r['logical_bytes_step8_vsize'], 'logical_bytes_step8a': round(b8a),
                       'logical_bytes_equal': (abs(r['logical_bytes_step8_vsize'] - b8a) <= 1e-9 * max(1.0, b8a)) if not g else 'NOT_COMPARABLE (8D sums all partial maxima; 8A keeps final rows)',
                       'type_mismatch_cells': sum(r['type_mismatches'].values()), 'unsupported_statements': sum(j['unsupported_statements'].values()),
                       'replay_seconds': j['seconds']})
    if s3:
        w('TSBS_S3_UNIQUENESS_RESULTS.csv', s3)
        print('TSBS S3:', len({x['deployment'] for x in s3}), 'deployments,', sum(x['emitted_mutations'] for x in s3), 'mutations; repeated (non-global):',
              sum(x['status'] == 'REPEATED_FULL_PK_UPSERTS' for x in s3), '; live!=8A:', sum(not x['live_rows_equal_step8a'] for x in s3),
              '; bytes!=8A:', sum(x['logical_bytes_equal'] is False for x in s3))
    print('rows', len(uq), 'non-unique (non-global):', sum(r['status'] == 'REPEATED_FULL_PK_UPSERTS' for r in uq),
          'step8a!=live:', sum(not r['step8a_rows_equal_distinct_live_rows'] for r in mv), 'bytes!=:', sum(not r['bytes_equal'] for r in vs),
          'type mismatches:', sum(r['type_mismatch_cells'] for r in vs))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('cmd'); ap.add_argument('--jobs', type=int, default=16); ap.add_argument('--scope', default='executed')
    a = ap.parse_args()
    run(a.jobs, a.scope) if a.cmd == 'run' else tables()
