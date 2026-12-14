"""D8 - bounded-memory batch oracle for TSBS cpu-only (independent of the Cassandra path and of methodology/tsbs/stage5).

One streaming pass over the native TSBS data file (gzip lines, the 10 metric lines of a point are consecutive and are
assembled in a small buffer) computes the expected answer of EVERY instance at once with per-instance accumulators,
plus the metadata the baseline executor needs (series ids, start/last timestamps, host inventory). Memory is bounded by
the accumulators (= size of the answers), never by the dataset. Semantics are those of the frozen independent oracle
(tsbs/v2_protocolo_v1/tsbs_v1/oracle.py, 16 TSBS templates); AVG is computed from sum and count (never mean of means).

    python oracle10.py precompute --data FILE --instances BOUND.json --out EXPECTED.json.gz [--meta META.json.gz]
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import re
import time
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

METRICS = ("usage_user", "usage_system", "usage_idle", "usage_nice", "usage_iowait",
           "usage_irq", "usage_softirq", "usage_steal", "usage_guest", "usage_guest_nice")
NS_MIN = 60_000_000_000
NS_HOUR = 3_600_000_000_000
NS_DAY = 86_400_000_000_000
SPEC = {'Q01': ('single', 1), 'Q02': ('single', 1), 'Q03': ('single', 1), 'Q04': ('single', 5), 'Q05': ('single', 5),
        'Q06': ('single', 5), 'Q07': ('maxall', 10), 'Q08': ('maxall', 10), 'Q09': ('maxall', 10),
        'Q10': ('double', 1), 'Q11': ('double', 5), 'Q12': ('double', 10), 'Q13': ('high', 10), 'Q14': ('high', 10),
        'Q15': ('lastpoint', 10), 'Q16': ('toprollup', 1)}


# ------------------------------------------------------------------ streaming reader (same validation rules as the frozen reader)
def stream_points(path, meta=None):
    """Yield complete 10-metric points {'hostname', 'timestamp_ns', <metrics>} in file order; optional meta dict is filled."""
    opener = gzip.open if str(path).endswith('.gz') else open
    buf = {}; digest = hashlib.sha256(); lines = 0
    series = {} if meta is not None else None; host_tags = {}; start = last = None
    with opener(path, 'rt', encoding='utf-8') as fh:
        for lines, raw in enumerate(fh, 1):
            digest.update(raw.encode('utf-8'))
            line = raw.strip()
            if not line or line.startswith('#'):
                continue
            p = line.split(',')
            if len(p) != 16 or p[0:2] != ['series_double', 'cpu']:
                raise ValueError(f'line {lines}: unsupported TSBS CPU format')
            tag_items = tuple(p[2:-4]); host = None
            for pair in tag_items:
                k, _, v = pair.partition('=')
                if k == 'hostname':
                    host = v
            if not host:
                raise ValueError(f'line {lines}: missing hostname')
            if host_tags.setdefault(host, tag_items) != tag_items:
                raise ValueError(f'line {lines}: inconsistent host tags')
            metric, day, ns_text, val_text = p[-4:]
            t = int(ns_text); val = float(val_text)
            if metric not in METRICS or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', day) or not math.isfinite(val) or t < 0:
                raise ValueError(f'line {lines}: invalid field/date/value')
            if day != (date(1970, 1, 1) + timedelta(days=t // NS_DAY)).isoformat():
                raise ValueError(f'line {lines}: day/timestamp mismatch')
            if series is not None:
                key = (host, metric, day); pk = ','.join(p[1:-4]) + '#' + metric + '#' + day
                if series.setdefault(key, pk) != pk:
                    raise ValueError(f'line {lines}: conflicting series id')
            rec = buf.setdefault((host, t), {'hostname': host, 'timestamp_ns': t})
            if metric in rec and rec[metric] != val:
                raise ValueError(f'line {lines}: conflicting duplicate metric')
            rec[metric] = val
            if len(rec) == 12:
                del buf[(host, t)]
                start = t if start is None or t < start else start; last = t if last is None or t > last else last
                yield rec
    if buf:
        raise ValueError(f'{len(buf)} incomplete 10-metric records at end of file')
    if meta is not None:
        meta.update({'source_sha256': digest.hexdigest(), 'source_lines': lines, 'start_ns': start, 'last_ns': last,
                     'hostnames': sorted(host_tags, key=lambda h: int(h.split('_', 1)[1])), 'series_ids': series})


# ------------------------------------------------------------------ per-instance accumulators
class Acc:
    def __init__(self, inst):
        self.qid = inst['query_id']; self.kind, mc = SPEC[self.qid]; self.ms = METRICS[:mc]
        p = inst['params']; self.lo = p.get('start_ns'); self.hi = p.get('end_ns')
        self.hosts = frozenset(p['hostnames']); self.state = {}
        if self.kind == 'double':
            self.n = defaultdict(int)

    def window(self, t):
        if self.kind == 'lastpoint':
            return True
        if self.kind == 'toprollup':
            return t < self.hi
        return self.lo <= t < self.hi

    def add(self, e):
        k = self.kind; t = e['timestamp_ns']
        if k in ('single', 'maxall'):
            b = (t // (NS_MIN if k == 'single' else NS_HOUR)) * (NS_MIN if k == 'single' else NS_HOUR)
            cur = self.state.get(b)
            if cur is None:
                self.state[b] = {m: e[m] for m in self.ms}
            else:
                for m in self.ms:
                    if e[m] > cur[m]:
                        cur[m] = e[m]
        elif k == 'double':
            key = ((t // NS_HOUR) * NS_HOUR, e['hostname'])
            acc = self.state.get(key)
            if acc is None:
                acc = self.state[key] = [0.0] * len(self.ms)
            for i, m in enumerate(self.ms):
                acc[i] += e[m]
            self.n[key] += 1
        elif k == 'high':
            if e['usage_user'] > 90.0:
                self.state[(t, e['hostname'])] = {'hostname': e['hostname'], 'timestamp_ns': t, **{m: e[m] for m in METRICS}}
        elif k == 'lastpoint':
            cur = self.state.get(e['hostname'])
            if cur is None or t > cur['timestamp_ns']:
                self.state[e['hostname']] = {'hostname': e['hostname'], 'timestamp_ns': t, **{m: e[m] for m in METRICS}}
        elif k == 'toprollup':
            b = (t // NS_MIN) * NS_MIN
            if b not in self.state or e['usage_user'] > self.state[b]:
                self.state[b] = e['usage_user']

    def answer(self):
        k = self.kind
        if k in ('single', 'maxall'):
            return [{'bucket_ns': b, **{f'max_{m}': v[m] for m in self.ms}} for b, v in sorted(self.state.items())]
        if k == 'double':
            return [{'bucket_ns': b, 'hostname': h, **{f'avg_{m}': self.state[(b, h)][i] / self.n[(b, h)] for i, m in enumerate(self.ms)}}
                    for (b, h) in sorted(self.state)]
        if k == 'high':
            return [self.state[key] for key in sorted(self.state)]
        if k == 'lastpoint':
            return [self.state[h] for h in sorted(self.state)]
        if k == 'toprollup':
            return [{'bucket_ns': b, 'max_usage_user': v} for b, v in sorted(self.state.items(), reverse=True)[:5]]
        raise ValueError(k)


def precompute(data, instances, with_meta=True, progress=None):
    """One pass: {instance_key: answer} (+ meta). Host -> accumulator index keeps the inner loop proportional to matches."""
    accs = {i['instance_key']: Acc(i) for i in instances}
    by_host = defaultdict(list); everyone = []
    universe = None
    for key, a in accs.items():
        if len(a.hosts) > 64:
            everyone.append(a)              # full-roster accumulators: host membership checked per event
        else:
            for h in a.hosts:
                by_host[h].append(a)
    meta = {} if with_meta else None; n = 0; t0 = time.time()
    for e in stream_points(data, meta):
        h = e['hostname']; t = e['timestamp_ns']; n += 1
        for a in by_host.get(h, ()):
            if a.window(t):
                a.add(e)
        for a in everyone:
            if h in a.hosts and a.window(t):
                a.add(e)
        if progress and n % 1_000_000 == 0:
            progress(n, time.time() - t0)
    out = {k: a.answer() for k, a in accs.items()}
    if meta is not None:
        meta['observations'] = n; meta['seconds'] = round(time.time() - t0, 1)
    return out, meta


def dump_gz(p, obj):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(p, 'wt', compresslevel=6) as fh:
        json.dump(obj, fh, sort_keys=True, separators=(',', ':'))


def load_gz(p):
    with gzip.open(p, 'rt') as fh:
        return json.load(fh)


def meta_for_json(meta):
    m = dict(meta); m['series_ids'] = [[h, mt, d, s] for (h, mt, d), s in sorted(meta['series_ids'].items())]
    return m


def meta_from_json(m):
    m = dict(m); m['series_ids'] = {(h, mt, d): s for h, mt, d, s in m['series_ids']}
    return m


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest='cmd', required=True)
    pc = sub.add_parser('precompute'); pc.add_argument('--data', required=True); pc.add_argument('--instances', required=True)
    pc.add_argument('--out', required=True); pc.add_argument('--meta')
    a = ap.parse_args()
    inst = json.loads(Path(a.instances).read_text())
    ans, meta = precompute(a.data, inst, progress=lambda n, s: print(f'{n} points {s:.0f} s', flush=True))
    dump_gz(a.out, ans)
    if a.meta:
        dump_gz(a.meta, meta_for_json(meta))
    print('instances', len(ans), 'points', meta['observations'], 'seconds', meta['seconds'])
