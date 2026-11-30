"""Step 01 - Employees dataset and scales (offline; no Cassandra, no latency).

    python run01.py validate|canonical|derived|preflight|all      (derived = scales + nesting/disjointness + statistics, one process per scale)
Outputs (step01_dataset/): VALIDATION.json, CANONICAL_SF1_MANIFEST.json, SCALE_MANIFEST.json, NESTING_AND_DISJOINTNESS.json,
STAGE2_STATISTICS.json, STAGE2_STATISTICS.csv, TABLE_III_CHECK.csv, DISK_PREFLIGHT.json, CAPACITY_PROJECTION.csv.
Canonical SF1 data: scales_benchmarks_data/mozaffari_employees/SF1/<table>.csv.gz (outside git; SHA-256 in the manifest).
Scaled datasets are NOT stored: they are pure deterministic functions of SF1 (lib01.scaled); SCALE_MANIFEST.json records the row count and
the SHA-256 of every generated table stream, and every consumer (Step 06 loaders) must regenerate and match those hashes.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

import lib01 as L

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DATA = REPO / 'scales_benchmarks_data/mozaffari_employees'
SCALES = [('horizontal', 1)] + [('horizontal', k) for k in (2, 4, 6, 8, 10)] + [('vertical', 10)]
NAME = lambda m, k: 'SF1' if k == 1 else f'SF{k}_{m[0].upper()}'


def now():
    return datetime.now(timezone.utc).isoformat()


def dump(name, obj):
    (HERE / name).write_text(json.dumps(obj, indent=1, sort_keys=True, default=str) + '\n')


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load_sf1():
    return {t: L.parse_table(t) for t in L.DUMPS}


def validate(T):
    exp = L.expected_from_file()
    res = {t: {'records': len(T[t]), 'chained_md5': L.chained_md5(T[t], t), 'expected_records': exp[t][0], 'expected_md5': exp[t][1]} for t in T}
    for r in res.values():
        r['pass'] = r['records'] == r['expected_records'] and r['chained_md5'] == r['expected_md5']
    src = {f: sha(L.TDB / f) for fs in L.DUMPS.values() for f in fs}
    src['test_employees_md5.sql'] = sha(L.TDB / 'test_employees_md5.sql'); src['employees.sql'] = sha(L.TDB / 'employees.sql')
    import subprocess
    commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=L.TDB, capture_output=True, text=True).stdout.strip()
    out = {'utc': now(), 'source': 'https://github.com/datacharmer/test_db', 'commit': commit, 'files_sha256': src, 'tables': res,
           'total_records': sum(len(v) for v in T.values()), 'ALL_PASS': all(r['pass'] for r in res.values()),
           'method': 'official test_employees_md5.sql procedure reproduced in Python (counts + chained MD5 in the documented order); no MySQL'}
    dump('VALIDATION.json', out)
    print('VALIDATION', out['ALL_PASS'], out['total_records'])
    if not out['ALL_PASS']:
        raise SystemExit('validation failed')


def canonical(T):
    d = DATA / 'SF1'
    if d.exists():
        raise SystemExit(f'{d} exists (never overwritten)')
    d.mkdir(parents=True)
    man = {}
    for t, rows in T.items():
        p = d / f'{t}.csv.gz'
        with gzip.open(p, 'wt', newline='', compresslevel=6) as f:
            w = csv.writer(f); w.writerow(L.COLS[t]); w.writerows(rows)
        n, h = L.stream_sha(rows)
        man[t] = {'file': str(p.relative_to(REPO)), 'file_sha256': sha(p), 'rows': n, 'stream_sha256': h}
    dump('CANONICAL_SF1_MANIFEST.json', {'utc': now(), 'tables': man, 'row_order': 'test_db dump order', 'format': 'gzip CSV with header; dates ISO; sentinel 9999-01-01'})
    print('CANONICAL SF1 written', {t: v['rows'] for t, v in man.items()})


def _scale_worker(args):
    """One pass per scale (parallel): total and per-copy stream hashes, per-copy date bounds, statistics."""
    m, k = args
    T = load_sf1()
    tables, copies = {}, {}
    for t in T:
        tables[t] = dict(zip(('rows', 'stream_sha256'), L.stream_sha(L.scaled(t, T[t], m, k))))
        if m == 'horizontal':
            for c in range(k):
                rec = copies.setdefault(c, {'tables': {}, 'min_from': '9999-12-31', 'max_to_non_sentinel': '0000-01-01'})
                rows = list(L.scaled(t, T[t], m, k, [c]))
                rec['tables'][t] = L.stream_sha(rows)[1]
                if 'from_date' in L.COLS[t]:
                    ti = L.COLS[t].index('to_date')
                    rec['min_from'] = min(rec['min_from'], min(r[ti - 1] for r in rows))
                    rec['max_to_non_sentinel'] = max(rec['max_to_non_sentinel'], max((r[ti] for r in rows if r[ti] != L.SENTINEL), default='0000-01-01'))
                    if c == k - 1:
                        # last copy with its sentinel closed at the block end: what this copy becomes inside any larger SF
                        close = L.h_dates('1985-01-01', L.SENTINEL, c, c + 2)[1]
                        rec.setdefault('closed_tables', {})[t] = L.stream_sha(tuple(list(r[:ti]) + [close] + list(r[ti + 1:])) if r[ti] == L.SENTINEL else r for r in rows)[1]
                elif c == k - 1:
                    rec.setdefault('closed_tables', {})[t] = rec['tables'][t]
    st = L.stats(lambda t: L.scaled(t, T[t], m, k))
    return NAME(m, k), {'mode': m, 'factor': k, 'tables': tables, 'total_records': sum(v['rows'] for v in tables.values())}, copies, st


def scales_and_stats(T):
    import datetime as _dt
    import multiprocessing as mp
    with mp.get_context('spawn').Pool(len(SCALES)) as p:
        res = p.map(_scale_worker, SCALES)
    man = {n: x for n, x, _, _ in res}; cps = {n: c for n, _, c, _ in res}; st = {n: s for n, _, _, s in res}
    nest = []
    hs = [k for m, k in SCALES if m == 'horizontal']
    for i, a in enumerate(hs):
        for b in hs[i + 1:]:
            A, B = cps[NAME('horizontal', a)], cps[NAME('horizontal', b)]
            ok = all(A[c]['tables'] == B[c]['tables'] for c in range(a - 1)) and A[a - 1]['closed_tables'] == B[a - 1]['tables']
            nest.append({'smaller': NAME('horizontal', a), 'larger': NAME('horizontal', b), 'contained': ok,
                         'rule': 'copies 0..a-2 byte-identical; copy a-1 identical after closing its sentinel at the block end'})
    v = all(L.stream_sha(L.scaled(t, T[t], 'vertical', 10, [0]))[1] == man['SF1']['tables'][t]['stream_sha256'] for t in T)
    nest.append({'smaller': 'SF1', 'larger': 'SF10_V', 'contained': v, 'rule': 'copy 0 of the vertical scale is SF1 byte for byte'})
    disj = {}
    for k in hs[1:]:
        rows = []
        for c in range(k):
            x = cps[NAME('horizontal', k)][c]
            lo_b = (L.EPOCH + _dt.timedelta(days=c * L.DELTA_DAYS)).isoformat(); hi_b = (L.EPOCH + _dt.timedelta(days=(c + 1) * L.DELTA_DAYS)).isoformat()
            rows.append({'copy': c, 'min_from': x['min_from'], 'max_to_non_sentinel': x['max_to_non_sentinel'], 'block': [lo_b, hi_b],
                         'inside_block': x['min_from'] >= lo_b and x['max_to_non_sentinel'] <= hi_b})
        disj[NAME('horizontal', k)] = {'copies': rows, 'disjoint': all(r['inside_block'] for r in rows)}
    ids = sorted(r[0] for r in T['employees']); disj['SF10_V'] = {'emp_no_range_copy0': [ids[0], ids[-1]], 'offset': L.VOFF, 'disjoint_ids': ids[-1] < L.VOFF}
    dump('SCALE_MANIFEST.json', {'utc': now(), 'scales': man, 'per_copy_sha256_horizontal': cps, 'generator': 'lib01.scaled (pure function of SF1)',
                                 'delta_days': L.DELTA_DAYS, 'vertical_id_offset': L.VOFF})
    allok = all(x['contained'] for x in nest) and all(v.get('disjoint', v.get('disjoint_ids')) for v in disj.values())
    dump('NESTING_AND_DISJOINTNESS.json', {'nesting': nest, 'disjointness': disj, 'ALL_PASS': allok})
    print('NESTING/DISJOINT', allok, {n: x['total_records'] for n, x in man.items()})
    return st


def stats(T, res=None):
    res = res if res is not None else scales_and_stats(T)
    res['SF1']['text_widths_LBP1'] = L.text_widths(T)
    dump('STAGE2_STATISTICS.json', res)
    flat = []
    for s, x in res.items():
        for rel in ('Works', 'Manages'):
            r = x[rel]
            flat.append({'scale': s, 'relationship': rel, 'RC_D_to_E': r['RC(Departments->Employees)'], 'RC_E_to_D_participants': r['RC(Employees->Departments)_over_participants'],
                         'RC_E_to_D_all_employees': r['RC(Employees->Departments)_over_all_employees'], 'TI_relationship': r['TI(relationship)'],
                         'interval_records': r['interval_records'], 'dept_partition_rows_max': r['dept_partition_with_employee_copies']['rows_max'],
                         'dept_partition_logical_MB_max': r['dept_partition_with_employee_copies']['logical_bytes_max'] / 1e6,
                         'employees': x['Employees']['n'], 'departments': x['Departments']['n'],
                         'salary_history_mean': x['Employees']['salary_history_per_employee']['mean'], 'title_history_mean': x['Employees']['title_history_per_employee']['mean']})
    with (HERE / 'STAGE2_STATISTICS.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(flat[0])); w.writeheader(); w.writerows(flat)
    # Table III comparison (SF1). Table III values come from their data_characteristics.json (code input), not from the reported-results directory (firewall).
    dc = json.loads((REPO / 'mozaffari_temporal/source/mzf_code/mapping-strategy/inputs/employee_inputs/data_characteristics.json').read_text())
    s1 = res['SF1']
    rows = [('Works', 'Departments->Employees', float(dc['Avg((Departments,Employees), Works)']), s1['Works']['RC(Departments->Employees)']),
            ('Works', 'Employees->Departments', float(dc['Avg((Employees,Departments), Works)']), s1['Works']['RC(Employees->Departments)_over_participants']),
            ('Manages', 'Departments->Employees', float(dc['Avg((Departments,Employees), Manages)']), s1['Manages']['RC(Departments->Employees)']),
            ('Manages', 'Employees->Departments', float(dc['Avg((Employees,Departments), Manages)']), s1['Manages']['RC(Employees->Departments)_over_participants']),
            ('Works', 'TI', float(dc['AvgTempInst(Works)']), s1['Works']['TI(relationship)']), ('Manages', 'TI', float(dc['AvgTempInst(Manages)']), s1['Manages']['TI(relationship)'])]
    with (HERE / 'TABLE_III_CHECK.csv').open('w', newline='') as f:
        w = csv.writer(f); w.writerow(['relationship', 'direction', 'their_input_value', 'computed_SF1', 'rounded_computed', 'agrees_after_rounding'])
        for r in rows:
            w.writerow(list(r) + [round(r[3]), round(r[3]) == round(r[2])])
    print('TABLE_III', [(a, b, c, round(d, 3)) for a, b, c, d in rows])


def preflight(T):
    st = json.loads((HERE / 'STAGE2_STATISTICS.json').read_text())
    du = shutil.disk_usage(REPO); FACTOR = 3.0; RF = 3; CL = 3 * 8.59e9; RESERVE = 0.2 * du.total
    rows = []
    for s, x in st.items():
        base = x['Employees']['base_table_logical_bytes_total'] + x['Departments']['base_table_logical_bytes_total']
        opt = {}
        for rel, q_de, q_ed in (('Works', 'Q1', 'Q4'), ('Manages', 'Q2', 'Q3')):
            r = x[rel]
            opt[q_de] = {'den': r['dept_partition_with_employee_copies']['logical_bytes_total'], 'ref': r['reference_set_bytes']['on_department_side_total']}
            opt[q_ed] = {'den': r['employee_partition_with_department_copies']['logical_bytes_total'], 'ref': r['reference_set_bytes']['on_employee_side_total']}
        import itertools
        configs = []
        for choice in itertools.product(('ref', 'den'), repeat=4):
            lb = base + sum(opt[q][c] for q, c in zip(('Q1', 'Q2', 'Q3', 'Q4'), choice))
            configs.append(('/'.join(choice), lb))
        tot16 = sum(lb for _, lb in configs); big = max(lb for _, lb in configs)
        for arm, rf in (('A (RF3)', 3), ('R (RF1)', 1)):
            phys16 = tot16 * FACTOR * rf; peak = phys16 + big * FACTOR * rf + (CL if rf == 3 else CL / 3)
            rows.append({'scale': s, 'arm': arm, 'logical_GB_all_den': big / 1e9, 'logical_GB_all_ref': min(lb for _, lb in configs) / 1e9,
                         'logical_GB_16_configs': tot16 / 1e9, 'physical_GB_16_configs_projected': phys16 / 1e9,
                         'physical_GB_32_configs_projected': 2 * phys16 / 1e9, 'peak_GB_16_configs_with_headroom_commitlog': peak / 1e9,
                         'peak_GB_32_configs': (peak + phys16) / 1e9, 'free_GB_above_reserve': (du.free - RESERVE) / 1e9,
                         'fits_16': peak <= du.free - RESERVE, 'fits_32': peak + phys16 <= du.free - RESERVE})
    with (HERE / 'CAPACITY_PROJECTION.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    dump('DISK_PREFLIGHT.json', {'utc': now(), 'filesystem_total_GB': du.total / 1e9, 'free_GB': du.free / 1e9, 'reserve_GB (20%)': RESERVE / 1e9,
                                 'physical_factor': f'{FACTOR} x logical per replica (conservative label: PROJECTION; Cassandra overhead without compression)',
                                 'commitlog_GB_per_node': 8.59, 'compaction_headroom': '100% of the largest configuration',
                                 'measured_set_assumption': '16 Mozaffari configurations (+ up to 16 SchemaLens deployments) co-resident per scale; scales are measured one at a time',
                                 'all_scales_fit_16': all(r['fits_16'] for r in rows), 'all_scales_fit_32': all(r['fits_32'] for r in rows), 'rows': rows})
    print('PREFLIGHT free above reserve GB', round((du.free - RESERVE) / 1e9, 1))
    for r in rows:
        print(r['scale'], r['arm'], 'all-den GB', round(r['logical_GB_all_den'], 2), 'peak16', round(r['peak_GB_16_configs_with_headroom_commitlog'], 1), 'peak32', round(r['peak_GB_32_configs'], 1), r['fits_16'], r['fits_32'])


if __name__ == '__main__':
    cmd = sys.argv[1]
    T = load_sf1()
    for c in (['validate', 'canonical', 'derived', 'preflight'] if cmd == 'all' else [cmd]):
        {'validate': validate, 'canonical': canonical, 'derived': stats, 'preflight': preflight}[c](T)
