"""Parse the official tsbs_generate_queries output (timescaledb SQL, decoded from gob) into structural fields.
Writes official_queries.json used by run_step02_contracts.py build."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
METRICS = ['usage_user', 'usage_system', 'usage_idle', 'usage_nice', 'usage_iowait', 'usage_irq', 'usage_softirq', 'usage_steal',
           'usage_guest', 'usage_guest_nice']
BUCKET = {'60 seconds': '1 minute', '3600 seconds': '1 hour'}


def ts(s):
    s = s.replace(' +0000', '')
    return datetime.strptime(s, '%Y-%m-%d %H:%M:%S.%f') if '.' in s else datetime.strptime(s, '%Y-%m-%d %H:%M:%S')


def parse(qtype, sql):
    hosts = re.findall(r"'(host_\d+)'", sql)
    m = re.search(r"time >= '([^']+)' AND time < '([^']+)'", sql)
    start, end = (ts(m.group(1)), ts(m.group(2))) if m else (None, None)
    aggs = re.findall(r'\b(max|avg)\((usage_\w+)\)', sql)
    if 'SELECT *' in sql or 'SELECT DISTINCT ON' in sql:
        metrics, agg = METRICS[:], None
    else:
        metrics = [a[1] for a in aggs]; agg = aggs[0][0] if aggs else None
    b = re.search(r"time_bucket\('([^']+)'", sql)
    pred = re.search(r'(usage_user > [\d.]+)', sql)
    ol = re.search(r'(ORDER BY minute DESC\s+LIMIT \d+)', sql)
    return {'hosts': hosts, 'metrics': metrics, 'aggregation': agg, 'bucket': BUCKET.get(b.group(1)) if b else None,
            'window_hours': (end - start).total_seconds() / 3600 if start else None,
            'start': start.isoformat() if start else None, 'end': end.isoformat() if end else None,
            'upper_bound_only': ("time < '" in sql and m is None),
            'predicate': pred.group(1) if pred else None, 'order_limit': ' '.join(ol.group(1).split()) if ol else None,
            'start_alignment': None if start is None else ('SUBSECOND' if start.microsecond else 'WHOLE_SECOND')}


def main():
    queries = []
    for f in sorted((HERE / 'official_raw').glob('timescaledb__*.jsonl')):
        qtype = f.stem.split('__', 1)[1]
        for i, line in enumerate(f.read_text().splitlines()):
            q = json.loads(line)
            queries.append({'query_type': qtype, 'index': i, 'sql': q['sql'], 'label': q['label'], 'parsed': parse(qtype, q['sql'])})
    cass = {}
    for f in sorted((HERE / 'official_raw').glob('cassandra__*.jsonl')):
        cass[f.stem.split('__', 1)[1]] = sum(1 for _ in f.open())
    failures = (HERE / 'official_raw/failures.txt').read_text().strip().splitlines()
    out = {'run': {'generator': 'tsbs_generate_queries', 'commit': '8323e59c74027b108f4ad5ec5d3e498b0101a02e',
                   'command': 'tsbs_generate_queries --use-case=cpu-only --seed=20261118 --scale=40 --timestamp-start=2020-01-01T00:00:00Z '
                              '--timestamp-end=2020-01-02T12:00:00Z --queries=20 --query-type=<T> --format=<timescaledb|cassandra>',
                   'environment': 'disposable golang:1.22.5 container (no Cassandra; --rm)',
                   'go_version': (HERE / 'official_raw/go_version.txt').read_text().strip(),
                   'canonical_format_for_semantics': 'timescaledb (complete SQL text for all 16 types)',
                   'cassandra_format_counts': cass, 'failures': failures,
                   'raw_sha256': {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted((HERE / 'official_raw').glob('*.jsonl'))}},
           'queries': queries}
    (HERE / 'official_queries.json').write_text(json.dumps(out, indent=1) + '\n')
    print(len(queries), 'official queries parsed; cassandra-format types:', len(cass), 'failures:', failures)


if __name__ == '__main__':
    main()
