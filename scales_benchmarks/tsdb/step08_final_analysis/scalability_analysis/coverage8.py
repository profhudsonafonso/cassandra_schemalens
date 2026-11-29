"""Definitive experimental coverage matrix (Steps 4-7), recounting timed records from the raw files.

    python coverage8.py  -> scalability_analysis/COVERAGE_MATRIX.csv
Statuses: COMPLETE_MEASURED_UNIVERSE | FAILED_INFRASTRUCTURE | BLOCKED_RUNTIME | STORAGE_ONLY | NOT_EXECUTED.
Missing performance measurements are never estimated here.
"""
import csv, glob, json
from pathlib import Path

HERE = Path(__file__).resolve().parent; TS = HERE.parents[1]; S7 = TS / 'step07_performance'; S6 = TS / 'step06_storage_calibration'
EXPECTED = {'iot': (6, 412200), 'tpcx': (12, 7200), 'tsbs': (26, 49920)}


def complete(d):
    best = None
    for m in sorted(glob.glob(str(d / 'run*_RUN7.json'))):
        r = json.loads(Path(m).read_text())
        if r['status'] == 'COMPLETE':
            best = (Path(m).name.split('_')[0], r)
    return best


def recount(b, d, name):
    raw = d / name / ('raw_reads.csv' if b == 'tpcx' else 'raw_latencies.csv')
    if b == 'iot' and not raw.exists():
        import gzip
        return None
    rows = list(csv.DictReader(raw.open()))
    return len(rows), len({r['variant'] for r in rows}), all(r['oracle_ok'] == 'True' for r in rows)


def main():
    s6 = {(r['benchmark'], r['scale']) for r in csv.DictReader((S6 / 'analysis/STORAGE_AGGREGATE_SCALES.csv').open())}
    fz = json.loads((S7 / 'manifests/PROTOCOL_FREEZE.json').read_text())
    out = []
    for b in ('iot', 'tpcx', 'tsbs'):
        for s in ('S0', 'S1', 'S2', 'S3'):
            d = S7 / (f'benchmark/tsbs/{s}-N' if b == 'tsbs' else f'benchmark/{b}/{s}')
            c = complete(d); row = {'benchmark': b, 'scale': s + ('-N' if b == 'tsbs' else ''),
                                    'storage_status_step6': 'MEASURED (39-deployment universe, exhaustive read-back)' if (b, s) in s6 else 'NOT_EXECUTED'}
            if c:
                n, nv, ok = recount(b, d, c[0])
                row.update({'performance_status': 'COMPLETE_MEASURED_UNIVERSE', 'variants': nv, 'timed_records_recounted': n, 'oracle_ok_all': ok,
                            'expected_timed_records': EXPECTED[b][1], 'count_exact': n == EXPECTED[b][1] and nv == EXPECTED[b][0], 'run_id': c[1]['run_id'],
                            'cohorts': 'natural + aligned' if b == 'tsbs' else ''})
            else:
                blocked = fz['scope']['blocked'].get(b, {}).get(s)
                last = sorted(glob.glob(str(d / 'run*_RUN7.json')))
                st = json.loads(Path(last[-1]).read_text())['status'] if last else None
                status = 'FAILED_INFRASTRUCTURE' if st == 'FAILED_INFRASTRUCTURE' else ('BLOCKED_RUNTIME' if blocked else 'NOT_EXECUTED')
                row.update({'performance_status': status, 'reason': blocked or (json.loads(Path(last[-1]).read_text()).get('error') if last else ''),
                            'evidence_dimension': 'STORAGE_ONLY' if (b, s) in s6 else 'NONE', 'timed_records_recounted': 0})
            out.append(row)
    keys = []
    for r in out:
        keys += [k for k in r if k not in keys]
    with (HERE / 'COVERAGE_MATRIX.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(out)
    for r in out:
        print(r['benchmark'], r['scale'], r['performance_status'], r.get('timed_records_recounted'), r.get('count_exact', ''), r.get('evidence_dimension', ''))


if __name__ == '__main__':
    main()
