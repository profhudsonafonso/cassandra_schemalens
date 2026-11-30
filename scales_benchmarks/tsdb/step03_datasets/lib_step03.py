"""SCALES_BENCHMARKS Step 3 - reusable, unit-testable pieces (formulas, hashing, streaming parsers, nested checks).
No Cassandra, no timing of queries. Generation time is recorded only as operational metadata."""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import os
from collections import defaultdict
from pathlib import Path

GiB = 1024 ** 3
TSBS_METRICS = ('usage_user', 'usage_system', 'usage_idle', 'usage_nice', 'usage_iowait', 'usage_irq', 'usage_softirq',
                'usage_steal', 'usage_guest', 'usage_guest_nice')
TPCX_NATIVE_MAX_STATIONS = 500           # frozen guard in stage9.experiment.events / stage91.cli


# ----------------------------------------------------------------------------------------- formulas (Step 2 contracts)
def iot_cells(devices, sensors=2, points=3000):
    return devices * sensors * points


def tpcx_events(stations, sensors=3, steps=630):
    return stations * sensors * steps


def tsbs_cells(hosts, points=216, metrics=10):
    return hosts * points * metrics


def tpcx_executable_stations(requested):
    """Executable-scale correction: never bypass the frozen generator guard."""
    return min(requested, TPCX_NATIVE_MAX_STATIONS)


# ----------------------------------------------------------------------------------------- hashing / manifests
def sha_file(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''):
            h.update(c)
    return h.hexdigest()


def write_manifest(root):
    """MANIFEST.sha256 with stable sorted relative paths; returns (dataset_hash, n_files, bytes)."""
    root = Path(root)
    lines, total, n = [], 0, 0
    for p in sorted(x for x in root.rglob('*') if x.is_file() and x.name != 'MANIFEST.sha256'):
        r = p.relative_to(root).as_posix()
        lines.append(f'{sha_file(p)}  {r}'); total += p.stat().st_size; n += 1
    text = '\n'.join(lines) + '\n'
    (root / 'MANIFEST.sha256').write_text(text)
    return hashlib.sha256(text.encode()).hexdigest(), n, total


class TupleHasher:
    """Order-independent hash of normalized logical tuples (sorted per key bucket at the end)."""

    def __init__(self):
        self.rows = []

    def add(self, t):
        self.rows.append('\x1f'.join(map(str, t)))

    def digest(self):
        h = hashlib.sha256()
        for r in sorted(self.rows):
            h.update(r.encode()); h.update(b'\n')
        return h.hexdigest(), len(self.rows)


# ----------------------------------------------------------------------------------------- disk
def disk(path):
    st = os.statvfs(path)
    total = st.f_blocks * st.f_frsize
    free = st.f_bavail * st.f_frsize
    return {'path': str(path), 'total_bytes': total, 'free_bytes': free, 'used_bytes': total - st.f_bfree * st.f_frsize,
            'min_free_after_rule_bytes': max(20 * GiB, int(0.2 * total))}


def preflight_ok(d, estimated_bytes):
    return d['free_bytes'] - estimated_bytes >= d['min_free_after_rule_bytes']


# ----------------------------------------------------------------------------------------- IoT native (generateDataMode)
def iot_stream(native_dir, devices=None):
    """Yield (device, sensor, ts, value_float) from official BigBatch_*.csv (same rules as frozen read_native)."""
    native_dir = Path(native_dir)
    devs = sorted(p.name for p in native_dir.iterdir() if p.is_dir()) if devices is None else devices
    for d in devs:
        seen = {}
        for path in sorted((native_dir / d).glob('BigBatch_*.csv'), key=lambda p: int(p.stem.split('_')[1])):
            header = None
            with path.open(newline='') as f:
                for parts in csv.reader(f):
                    if not parts:
                        continue
                    if parts[0] == 'Sensor':
                        header = parts[1:]; continue
                    ts = int(parts[0])
                    for s, v in zip(header, parts[1:]):
                        if v == '':
                            continue
                        fv = float(v); k = (s, ts)
                        if k in seen:
                            if seen[k] != fv:
                                raise ValueError(f'conflicting duplicate {d} {k}')
                            continue
                        seen[k] = fv
                        yield d, s, ts, fv


def iot_profile(native_dir, nested_devices, expected_step_ms):
    """One pass: counts, horizon, interval, nested-entity tuple hash."""
    per_dev = defaultdict(lambda: defaultdict(list))
    hasher = TupleHasher(); cells = 0; sensors = set()
    for d, s, ts, v in iot_stream(native_dir):
        cells += 1; sensors.add(s)
        per_dev[d][s].append(ts)
        if d in nested_devices:
            hasher.add((d, s, ts, repr(v)))
    pts, intervals, tmin, tmax = set(), set(), None, None
    for d, by_s in per_dev.items():
        for s, ts in by_s.items():
            ts.sort(); pts.add(len(ts))
            tmin = ts[0] if tmin is None else min(tmin, ts[0]); tmax = ts[-1] if tmax is None else max(tmax, ts[-1])
            intervals.update(b - a for a, b in zip(ts, ts[1:]))
    nh, nn = hasher.digest()
    return {'devices': len(per_dev), 'sensors': sorted(sensors), 'points_per_device_sensor': sorted(pts), 'metric_cells': cells,
            'timestamp_min': tmin, 'timestamp_max': tmax, 'intervals_ms': sorted(intervals),
            'interval_ok': intervals == {expected_step_ms}, 'device_names': sorted(per_dev),
            'nested_hash': nh, 'nested_tuples': nn}


def iot_reference_from_csv(csv_path, nested_devices):
    h = TupleHasher()
    with Path(csv_path).open() as f:
        for r in csv.DictReader(f):
            if r['device_id'] in nested_devices:
                h.add((r['device_id'], r['sensor_name'], int(r['timestamp']), repr(float(r['value_double']))))
    return h.digest()


# ----------------------------------------------------------------------------------------- TSBS
def tsbs_parse(line):
    p = line.rstrip('\n').split(',')
    host = p[2].split('=', 1)[1]
    return p[0], host, ','.join(p[3:12]), p[12], int(p[14]), p[15]


def tsbs_profile(gz_path, nested_hosts):
    hosts, metrics, ts_set, cells, kinds = set(), set(), set(), 0, set()
    per_host = defaultdict(int); hasher = TupleHasher(); tags = {}
    with gzip.open(gz_path, 'rt') as f:
        for line in f:
            kind, host, tag, metric, ts, val = tsbs_parse(line)
            cells += 1; hosts.add(host); metrics.add(metric); ts_set.add(ts); kinds.add(kind); per_host[host] += 1
            if host in nested_hosts:
                hasher.add((host, ts, metric, val))
                if tags.setdefault(host, tag) != tag:
                    raise ValueError(f'tag set changes for {host}')
    tl = sorted(ts_set)
    nh, nn = hasher.digest()
    return {'hosts': len(hosts), 'metrics': sorted(metrics), 'metric_cells': cells, 'observations': cells // max(1, len(metrics)),
            'timestamps': len(tl), 'timestamp_min': tl[0], 'timestamp_max': tl[-1], 'intervals_ns': sorted({b - a for a, b in zip(tl, tl[1:])}),
            'cells_per_host': sorted(set(per_host.values())), 'line_types': sorted(kinds), 'host_names': hosts,
            'nested_hash': nh, 'nested_tuples': nn, 'nested_tags_sha256': hashlib.sha256(json.dumps(tags, sort_keys=True).encode()).hexdigest()}


def tsbs_adapt(src_gz, dst_gz):
    """Byte-for-byte the frozen tsbs_v1/freeze.py::adapt_types rule (series_bigint -> series_double, lossless)."""
    n = 0
    with gzip.open(src_gz, 'rt') as src, gzip.open(dst_gz, 'wt', compresslevel=6) as dst:
        for line in src:
            p = line.rstrip('\n').split(',')
            if p[0] != 'series_bigint' or p[1] != 'cpu':
                raise ValueError('unexpected generator line type: ' + p[0])
            v = int(p[-1]); p[0] = 'series_double'; p[-1] = repr(float(v))
            if float(p[-1]) != v:
                raise ValueError('lossy conversion')
            dst.write(','.join(p) + '\n'); n += 1
    return n


def gz_content_sha(path):
    h = hashlib.sha256(); n = 0
    with gzip.open(path, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''):
            h.update(c); n += len(c)
    return h.hexdigest(), n


# ----------------------------------------------------------------------------------------- TPCx
TPCX_FIELDS = ('driver_system_id', 'sensor_name', 'event_ts', 'event_id', 'sensor_reading', 'padding', 'source_record_id')


def tpcx_write(events_fn, out_gz, stations, sensors=3, steps=630, tick_ms=1000, pad_bytes=900, chunk=10):
    """Stream the frozen in-memory generator to gzip CSV in step chunks (events() iterates step-major, so the
    concatenation of chunks equals events(steps=630)). Returns (events, uncompressed_bytes)."""
    n = raw = 0
    with gzip.open(out_gz, 'wt', compresslevel=6, newline='') as f:
        w = csv.writer(f); w.writerow(TPCX_FIELDS)
        for first in range(0, steps, chunk):
            for e in events_fn(stations=stations, sensors=sensors, steps=min(chunk, steps - first), first_step=first,
                               tick_ms=tick_ms, pad_bytes=pad_bytes):
                row = [e['driver_system_id'], e['sensor_name'], e['event_ts'], str(e['event_id']), repr(e['sensor_reading']),
                       e['padding'], e.get('source_record_id', '')]
                w.writerow(row); n += 1; raw += sum(len(str(x)) for x in row) + len(row)
    return n, raw


def tpcx_profile(gz_path, nested_stations):
    stations, sensors, ts, pad, n = set(), set(), set(), set(), 0
    hasher = TupleHasher(); counts = defaultdict(int)
    with gzip.open(gz_path, 'rt', newline='') as f:
        r = csv.reader(f); header = next(r)
        assert tuple(header) == TPCX_FIELDS
        for st, se, t, eid, v, p, src in r:
            n += 1; stations.add(st); sensors.add(se); ts.add(int(t)); pad.add(len(p)); counts[(se, int(t))] += 1
            if st in nested_stations:
                hasher.add((st, se, int(t), eid, v, hashlib.sha256(p.encode()).hexdigest()))
    tl = sorted(ts); nh, nn = hasher.digest()
    return {'events': n, 'stations': len(stations), 'station_names': stations, 'sensors': sorted(sensors), 'time_steps': len(tl),
            'timestamp_min': tl[0], 'timestamp_max': tl[-1], 'intervals_ms': sorted({b - a for a, b in zip(tl, tl[1:])}),
            'padding_lengths': sorted(pad), 'nested_hash': nh, 'nested_tuples': nn, 'rows_by_sensor_ts': counts}


def tsbs_nested_divergence(ref_gz, gz, hosts):
    """Diagnostic when NESTED_SCALE fails: share of identical (host, ts, metric, value) tuples and first divergent epoch."""
    def load(p):
        d = {}
        with gzip.open(p, 'rt') as f:
            for line in f:
                _, h, _, m, ts, v = tsbs_parse(line)
                if h in hosts:
                    d[(h, ts, m)] = v
        return d
    a, b = load(ref_gz), load(gz)
    ts = sorted({k[1] for k in a})
    equal = sum(a[k] == b.get(k) for k in a)
    diff_ts = [i for i, t in enumerate(ts) if any(a[(h, t, m)] != b.get((h, t, m)) for h in hosts for m in TSBS_METRICS)]
    return {'tuples': len(a), 'identical_tuples': equal, 'identical_pct': round(100 * equal / len(a), 3),
            'first_epoch_identical': not diff_ts or diff_ts[0] > 0, 'first_divergent_epoch_index': diff_ts[0] if diff_ts else None,
            'divergent_epochs': len(diff_ts), 'epochs': len(ts)}
