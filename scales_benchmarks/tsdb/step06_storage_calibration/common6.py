"""Step 6 shared helpers: paths, frozen configuration, safety gates and consistent physical-byte measurement.

Byte metrics (identical definition everywhere in Step 6):
  * allocated_bytes : filesystem blocks actually allocated (`du -sB1`), the capacity-relevant metric;
  * apparent_bytes  : sum of file sizes (`du -sb`);
  both measured on <data_dir>/<keyspace>/<table-dir> EXCLUDING `snapshots/` and `backups/` (reported separately).
  One `du` invocation per directory, so hard-linked files are counted once.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

STEP6 = Path(__file__).resolve().parent
REPO = STEP6.parents[2]
TSDB = REPO / 'scales_benchmarks/tsdb'
STEP4 = TSDB / 'step04_single_node'
STEP5 = TSDB / 'step05_cluster'
DATA = REPO / 'scales_benchmarks_data'
TMP = DATA / 'step06_tmp'                     # Step 6-owned loading artifacts (TSBS host shards); ignored by git
sys.path.insert(0, str(STEP5 / 'cluster'))
import cluster_ctl as K  # noqa: E402  (Step 5 campaign cluster control; unchanged)

CFG = json.loads((STEP6 / 'config/calibration_config.json').read_text())
NODES = [n['name'] for n in K.CFG['nodes']]
GiB = 1024 ** 3


def now():
    return datetime.now(timezone.utc).isoformat()


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def dump(p, obj):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(obj, indent=2, sort_keys=True, default=str) + '\n')


def append_jsonl(p, obj):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    with Path(p).open('a') as f:
        f.write(json.dumps(obj, sort_keys=True, default=str) + '\n')


def read(p):
    return json.loads(Path(p).read_text())


# ------------------------------------------------------------------------------------------------ capacity / safety
def disk_state():
    """Single shared filesystem (verified in preflight): free bytes, total, reserve = max(20 GiB, 20%)."""
    st = os.statvfs(str(DATA))
    total = st.f_blocks * st.f_frsize; free = st.f_bavail * st.f_frsize
    return {'total_bytes': total, 'free_bytes': free, 'reserve_bytes': max(20 * GiB, int(0.2 * total)),
            'usable_above_reserve_bytes': free - max(20 * GiB, int(0.2 * total))}


def mem_available_bytes():
    for line in Path('/proc/meminfo').read_text().splitlines():
        if line.startswith('MemAvailable:'):
            return int(line.split()[1]) * 1024
    return None


def disk_gate(needed_bytes, log, where):
    """Abort (raise) when the projected incremental peak would cross the reserve. Logged before every load."""
    d = disk_state()
    ok = d['free_bytes'] - needed_bytes >= d['reserve_bytes']
    append_jsonl(log, {'utc': now(), 'where': where, 'needed_bytes': int(needed_bytes), **d, 'passed': ok})
    if not ok:
        raise CapacityAbort(f'{where}: projected peak {needed_bytes} would cross reserve (free {d["free_bytes"]}, reserve {d["reserve_bytes"]})')
    return d


class CapacityAbort(RuntimeError):
    """SKIPPED_CAPACITY: refusing to load because the projected peak violates the reserve."""


class SafetyAbort(RuntimeError):
    """Abort raised by the resource monitor (disk near reserve, heap pressure, OOM, client memory, cluster health)."""


def check_abort_flag(flag):
    if Path(flag).exists():
        raise SafetyAbort('monitor abort: ' + Path(flag).read_text())


# ------------------------------------------------------------------------------------------------ nodetool / measurement
def nodetool(node, *args, timeout=1800, check=True):
    return K.nodetool(node, *args, timeout=timeout, check=check)


def flush_all(keyspace):
    for n in NODES:
        nodetool(n, 'flush', keyspace)


def pending_compactions(node):
    out = nodetool(node, 'compactionstats', check=False)
    m = re.search(r'pending tasks:\s*(\d+)', out)
    active = len([l for l in out.splitlines() if re.match(r'\s*[0-9a-f-]{36}\s', l)])
    return (int(m.group(1)) if m else None), active, out


def stable_gate(keyspace, log_dir, timeout=None):
    """Declared stable-state gate: flush on every node, then on every node `pending tasks: 0` and no active
    compaction in two consecutive checks separated by `stable_gate_interval_s`. Normal compaction stays enabled;
    no major compaction is forced. Returns the measurement-time record."""
    timeout = timeout or CFG['stable_gate']['timeout_s']; iv = CFG['stable_gate']['interval_s']
    t0 = time.time(); flush_all(keyspace); flushed = time.time(); ok_streak = 0; checks = []
    while time.time() - t0 < timeout:
        st = {n: pending_compactions(n) for n in NODES}
        quiet = all(p == 0 and a == 0 for p, a, _ in st.values())
        checks.append({'utc': now(), 'per_node': {n: {'pending': p, 'active': a} for n, (p, a, _) in st.items()}, 'quiet': quiet})
        ok_streak = ok_streak + 1 if quiet else 0
        if ok_streak >= 2:
            break
        time.sleep(iv)
    else:
        raise TimeoutError(f'stable gate not reached for {keyspace}')
    for n, (_, _, raw) in st.items():
        (Path(log_dir) / f'{n}_compactionstats.txt').write_text(raw)
    return {'flush_seconds': round(flushed - t0, 1), 'compaction_wait_seconds': round(time.time() - flushed, 1),
            'gate_reached_utc': now(), 'checks': checks}


def du(node, path):
    """(allocated, apparent) bytes of a directory inside a node container; (0, 0) if absent."""
    out = K.sh(['docker', 'exec', node, 'sh', '-c', f'test -d {path} && du -sB1 {path} && du -sb {path} || true'], check=False).split()
    return (int(out[0]), int(out[2])) if len(out) >= 4 else (0, 0)


def table_dirs(node, keyspace):
    out = K.sh(['docker', 'exec', node, 'sh', '-c', f'ls -1 /var/lib/cassandra/data/{keyspace} 2>/dev/null || true'], check=False)
    return [d for d in out.split() if d]


def node_storage(node, keyspace):
    """Per-table allocated/apparent bytes (excluding snapshots/backups), snapshot bytes, commitlog bytes."""
    base = f'/var/lib/cassandra/data/{keyspace}'
    tables = {}
    for d in table_dirs(node, keyspace):
        t = d.rsplit('-', 1)[0]
        cmd = (f'cd {base}/{d} && (find . -path ./snapshots -prune -o -path ./backups -prune -o -type f -print0 | '
               'du -cB1 --files0-from=- | tail -1; find . -path ./snapshots -prune -o -path ./backups -prune -o -type f -print0 | '
               'du -cb --files0-from=- | tail -1; ls -1 *-Data.db 2>/dev/null | wc -l)')
        out = K.sh(['docker', 'exec', node, 'sh', '-c', cmd], check=False).split()
        snap = du(node, f'{base}/{d}/snapshots')
        tables[t] = {'allocated_bytes': int(out[0]) if out else 0, 'apparent_bytes': int(out[2]) if len(out) > 2 else 0,
                     'sstable_files': int(out[4]) if len(out) > 4 else 0, 'snapshot_allocated_bytes': snap[0], 'table_dir': d}
    cl = du(node, '/var/lib/cassandra/commitlog')
    return {'tables': tables, 'commitlog_allocated_bytes': cl[0], 'commitlog_apparent_bytes': cl[1],
            'keyspace_allocated_bytes': sum(v['allocated_bytes'] for v in tables.values()),
            'keyspace_apparent_bytes': sum(v['apparent_bytes'] for v in tables.values()),
            'keyspace_snapshot_allocated_bytes': sum(v['snapshot_allocated_bytes'] for v in tables.values())}


def parse_tablestats(text):
    """`nodetool tablestats <ks>` -> {table: metrics} with the fields Step 6 persists."""
    out, cur = {}, None
    fields = {'SSTable count': 'sstable_count', 'Space used (live)': 'space_used_live_bytes', 'Space used (total)': 'space_used_total_bytes',
              'SSTable Compression Ratio': 'compression_ratio', 'Number of partitions (estimate)': 'partitions_estimate',
              'Memtable cell count': 'memtable_cell_count', 'Compacted partition minimum bytes': 'partition_min_bytes',
              'Compacted partition maximum bytes': 'partition_max_bytes', 'Compacted partition mean bytes': 'partition_mean_bytes',
              'Off heap memory used (total)': 'off_heap_bytes', 'Bloom filter space used': 'bloom_filter_bytes'}
    for line in text.splitlines():
        m = re.match(r'\s*Table:\s*(\S+)', line)
        if m:
            cur = m.group(1); out[cur] = {}; continue
        if cur is None:
            continue
        m = re.match(r'\s*([^:]+):\s*(\S+)', line)
        if m and m.group(1).strip() in fields:
            v = m.group(2)
            try:
                out[cur][fields[m.group(1).strip()]] = float(v) if '.' in v else int(v)
            except ValueError:
                out[cur][fields[m.group(1).strip()]] = None
    return out


def parse_histograms(text):
    """`nodetool tablehistograms ks t` -> partition size percentiles (bytes) and cell count percentiles."""
    res = {}
    for line in text.splitlines():
        m = re.match(r'\s*(50%|75%|95%|98%|99%|Min|Max)\s+(.+)$', line)
        if m:
            cols = m.group(2).split()
            if len(cols) >= 5:
                try:
                    res[m.group(1)] = {'partition_size_bytes': float(cols[3]), 'cell_count': float(cols[4])}
                except ValueError:
                    pass
    return res
