"""Step 4A - TSBS nested-scale recovery from the official S3 master population.

The official tsbs_generate_data advances every host from one global math/rand stream, so independent runs with
different --scale do not preserve host values (Step 3, NESTED_SCALE = FAIL). Here the already generated OFFICIAL S3
output (40 000 hosts, commit 8323e59c, seed 20261117) is the MASTER population, and S0-N/S1-N/S2-N are its first
40/400/4 000 hosts selected by NUMERIC host id. Every selected line is copied byte-for-byte (no re-generation, no
re-formatting); the double-typed loader file is produced with the frozen lossless adapter.
Classification: OFFICIAL_GENERATOR_DERIVED_NESTED_SUBSETS (not native `--scale=N` executions).

    python tsbs_recovery.py extract     # streaming extraction + manifest
    python tsbs_recovery.py validate    # nested invariants, counts, compatibility (streaming, low RAM)
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEP = HERE.parent
REPO = STEP.parents[2]
sys.path.insert(0, str(REPO / 'scales_benchmarks/tsdb/step03_datasets'))
import lib_step03 as L  # noqa: E402

DATA = REPO / 'scales_benchmarks_data'
MASTER_DIR = DATA / 'tsbs/S3/dataset'
MASTER_RAW = MASTER_DIR / 'tsbs_cpu_only_cassandra.txt.gz'
MASTER_DOUBLE = MASTER_DIR / 'tsbs_cpu_only_cassandra_double.txt.gz'
OUT = DATA / 'tsbs_nested'
SCALES = {'S0-N': 40, 'S1-N': 400, 'S2-N': 4000, 'S3-N': 40000}
HOST_RE = re.compile(r'^hostname=host_(\d+)$')
HIST_DOUBLE = REPO / 'tsbs/v2_protocolo_v1/data/tsbs_cpu_only_cassandra_double.txt.gz'


def now():
    return datetime.now(timezone.utc).isoformat()


def host_id(line):
    """Numeric host id from the 3rd CSV field ('hostname=host_<n>'); raises on any malformed identity."""
    f = line.split(',', 3)[2]
    m = HOST_RE.match(f)
    if not m:
        raise ValueError('invalid host identity field: ' + f)
    return int(m.group(1))


def paths(sid):
    if sid == 'S3-N':
        return MASTER_RAW, MASTER_DOUBLE
    d = OUT / sid
    return d / 'tsbs_cpu_only_cassandra.txt.gz', d / 'tsbs_cpu_only_cassandra_double.txt.gz'


def extract():
    """One streaming pass over the master raw file; S3-N is the master itself (not copied)."""
    outs = {}
    for sid, n in SCALES.items():
        if sid == 'S3-N':
            continue
        raw, _ = paths(sid)
        if raw.exists():
            raise SystemExit(f'{raw} exists; refusing to overwrite')
        raw.parent.mkdir(parents=True, exist_ok=True)
        outs[sid] = (n, gzip.open(raw, 'wt', compresslevel=6))
    lines = 0
    with gzip.open(MASTER_RAW, 'rt') as src:
        for line in src:
            h = host_id(line); lines += 1
            for n, f in outs.values():
                if h < n:
                    f.write(line)
    for _, f in outs.values():
        f.close()
    adapted = {}
    for sid in outs:
        raw, dbl = paths(sid)
        adapted[sid] = L.tsbs_adapt(raw, dbl)
    prereg = json.loads((REPO / 'tsbs/v2_protocolo_v1/PREREGISTRATION_TSBS_V1.json').read_text())['data']['generator']
    step3 = json.loads((REPO / 'scales_benchmarks/tsdb/step03_datasets/07_tsbs_generation_manifest.json').read_text())['scales']['S3']
    man = {
        'created_utc': now(), 'classification': 'OFFICIAL_GENERATOR_DERIVED_NESTED_SUBSETS',
        'not_claimed': 'the smaller datasets are NOT independent native executions of tsbs_generate_data --scale=N',
        'source_generator': 'timescale/tsbs tsbs_generate_data (official, unmodified)', 'upstream_commit': '8323e59c74027b108f4ad5ec5d3e498b0101a02e',
        'seed': prereg['seed'], 'generation_parameters': {**prereg, 'scale': 40000},
        'master_generation_record': {k: step3.get(k) for k in ('command', 'started_at', 'finished_at', 'elapsed_seconds', 'dataset_manifest_sha256')},
        'master_dataset_path': str(MASTER_RAW.relative_to(REPO)), 'master_dataset_sha256': L.sha_file(MASTER_RAW),
        'master_double_path': str(MASTER_DOUBLE.relative_to(REPO)), 'master_double_sha256': L.sha_file(MASTER_DOUBLE),
        'master_lines': lines, 'selection_rule': 'host numeric id < N (hostname=host_<n>), preserving master line order; lines copied byte-for-byte',
        'type_adapter': 'series_bigint -> series_double, identical rule to tsbs_v1/freeze.py::adapt_types',
        'subsets': {sid: {'hosts': n, 'raw_path': str(paths(sid)[0].relative_to(REPO)), 'raw_sha256': L.sha_file(paths(sid)[0]),
                          'double_path': str(paths(sid)[1].relative_to(REPO)), 'double_sha256': L.sha_file(paths(sid)[1]),
                          'adapted_lines': adapted.get(sid)} for sid, n in SCALES.items()},
        'extraction_implementation_sha256': L.sha_file(Path(__file__)), 'lib_step03_sha256': L.sha_file(Path(L.__file__)),
    }
    (HERE / 'TSBS_MASTER_MANIFEST.json').write_text(json.dumps(man, indent=2, sort_keys=True) + '\n')
    print('EXTRACTED', {k: v['adapted_lines'] for k, v in man['subsets'].items()})


def scan(path, limits):
    """Streaming pass: per-limit order-preserving sequence hash of normalized tuples (host, ts, metric, value, tags),
    counts, host inventory checks. RAM ~ O(hosts)."""
    hashes = {n: hashlib.sha256() for n in limits}; counts = {n: 0 for n in limits}
    tags, cells_per_host, metrics, ts_set = {}, defaultdict(int), set(), set()
    with gzip.open(path, 'rt') as f:
        for line in f:
            kind, host, tag, metric, ts, val = L.tsbs_parse(line)
            hid = host_id(line)
            if f'host_{hid}' != host:
                raise ValueError('host id mismatch ' + host)
            if tags.setdefault(hid, tag) != tag:
                raise ValueError(f'host {host} has two tag sets')
            cells_per_host[hid] += 1; metrics.add(metric); ts_set.add(ts)
            rec = f'{host}\x1f{ts}\x1f{metric}\x1f{val}\x1f{tag}\n'.encode()
            for n in limits:
                if hid < n:
                    hashes[n].update(rec); counts[n] += 1
    ids = sorted(cells_per_host)
    return {'hashes': {n: h.hexdigest() for n, h in hashes.items()}, 'counts': counts, 'hosts': len(ids),
            'host_ids_contiguous_from_0': ids == list(range(len(ids))), 'cells_per_host': sorted(set(cells_per_host.values())),
            'metrics': sorted(metrics), 'timestamps': len(ts_set), 'ts_min': min(ts_set), 'ts_max': max(ts_set),
            'tags_sha256': hashlib.sha256(json.dumps(sorted(tags.items())).encode()).hexdigest()}


def validate():
    limits = list(SCALES.values())
    res = {}
    for sid, n in SCALES.items():
        res[sid] = scan(paths(sid)[1], [x for x in limits if x <= n])
    order = list(SCALES)
    adjacent = []
    for a, b in zip(order, order[1:]):
        na = SCALES[a]
        adjacent.append({'smaller': a, 'larger': b, 'shared_hosts': na,
                         'smaller_full_hash': res[a]['hashes'][na], 'larger_restricted_hash': res[b]['hashes'][na],
                         'tuples': res[a]['counts'][na], 'equal': res[a]['hashes'][na] == res[b]['hashes'][na]
                         and res[a]['counts'][na] == res[b]['counts'][na]})
    expected = {sid: L.tsbs_cells(n) for sid, n in SCALES.items()}
    rows = [{'dataset': sid, 'hosts': res[sid]['hosts'], 'expected_hosts': SCALES[sid], 'metric_cells': res[sid]['counts'][SCALES[sid]],
             'expected_metric_cells': expected[sid], 'timestamps': res[sid]['timestamps'], 'metrics': len(res[sid]['metrics']),
             'cells_per_host': ';'.join(map(str, res[sid]['cells_per_host'])), 'host_ids_contiguous_from_0': res[sid]['host_ids_contiguous_from_0'],
             'count_match': res[sid]['counts'][SCALES[sid]] == expected[sid] and res[sid]['hosts'] == SCALES[sid]} for sid in order]
    with (HERE / 'TSBS_NESTED_COUNTS.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    hist = scan(HIST_DOUBLE, [40])
    out = {'created_utc': now(), 'tuple': '(host, timestamp, metric, value, tags) in master line order (sequence hash; subsets preserve order)',
           'adjacent_invariants': adjacent, 'all_adjacent_equal': all(a['equal'] for a in adjacent),
           'counts': rows, 'all_counts_match': all(r['count_match'] for r in rows),
           'per_dataset': {sid: {k: v for k, v in r.items() if k != 'hashes'} | {'hashes': r['hashes']} for sid, r in res.items()},
           'historical_s0_vs_s0_nested': {'S0-HISTORICAL_hash': hist['hashes'][40], 'S0-NESTED_hash': res['S0-N']['hashes'][40],
                                          'identical': hist['hashes'][40] == res['S0-N']['hashes'][40],
                                          'same_tag_sets': hist['tags_sha256'] == res['S0-N']['tags_sha256'],
                                          'note': 'expected to differ in values (global RNG); both populations kept separately identifiable'},
           'NESTED_RECOVERY': 'PASS' if all(a['equal'] for a in adjacent) and all(r['count_match'] for r in rows) else 'FAIL'}
    (HERE / 'TSBS_NESTED_VALIDATION.json').write_text(json.dumps(out, indent=2, sort_keys=True, default=str) + '\n')
    print('NESTED_RECOVERY', out['NESTED_RECOVERY'], [(a['smaller'], a['larger'], a['equal']) for a in adjacent])


def compat():
    """16 templates / 96 instance keys preserved; host-subset hosts exist in every subset; all-host rosters are
    rebound to each dataset inventory (no hidden fixed 40-host list); windows inside the 36 h horizon."""
    sys.path.insert(0, str(STEP))
    from tsbs_instances import bind_instances
    v = json.loads((HERE / 'TSBS_NESTED_VALIDATION.json').read_text())
    inst = json.loads((REPO / 'tsbs/v2_protocolo_v1/data/query_instances.json').read_text())
    out = {'created_utc': now(), 'templates': len({i['query_id'] for i in inst}), 'instance_keys': len(inst),
           'query_generator': 'frozen project generator (data/query_instances.json); upstream generator NOT switched', 'datasets': {}}
    for sid, n in SCALES.items():
        pd = v['per_dataset'][sid]
        if not pd['host_ids_contiguous_from_0'] or pd['hosts'] != n:
            raise SystemExit(f'{sid}: unexpected inventory')
        bound, rep = bind_instances(inst, [f'host_{k}' for k in range(n)])
        lo, hi = pd['ts_min'], pd['ts_max'] + 600_000_000_000
        win = all(lo <= b['params'].get('start_ns', lo) and b['params'].get('end_ns', hi) <= hi for b in bound)
        all_rosters = {len(b['params']['hostnames']) for b in bound if b['params'].get('complete_host_roster')}
        out['datasets'][sid] = {**rep, 'windows_inside_horizon': win, 'all_host_roster_sizes': sorted(all_rosters),
                                'status': 'PASS' if rep['compatible'] and win and all_rosters == {n} else 'FAIL'}
    out['status'] = 'PASS' if all(d['status'] == 'PASS' for d in out['datasets'].values()) else 'FAIL'
    (HERE / 'TSBS_QUERY_COMPATIBILITY.json').write_text(json.dumps(out, indent=2, sort_keys=True) + '\n')
    print('TSBS_QUERY_COMPATIBILITY', out['status'], {k: (d['all_host_instances_rebound'], d['host_subset_instances']) for k, d in out['datasets'].items()})


if __name__ == '__main__':
    {'extract': extract, 'validate': validate, 'compat': compat}[sys.argv[1]]()
