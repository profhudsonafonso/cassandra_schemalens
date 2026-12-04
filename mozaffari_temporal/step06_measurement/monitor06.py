"""Step 06 resource monitor (copy of scales_benchmarks step07 monitor7.py; node list from argv; adds GC pause > 5 s and node-not-UN invalidation) (separate process, CPUs 22-23) for one benchmark execution.

Every 15 s per node: cgroup v2 anon / file (page cache) / swap.current / pgmajfault / oom+oom_kill events, docker CPU and
network I/O, host free disk, host MemAvailable, client RSS. Every 60 s: nodetool info (heap), gcstats (max pause in the
interval), compactionstats (pending tasks), tpstats (dropped messages).
ABORT flag (predeclared, Step 7 freeze): swap.current > 0 (swap remediation ineffective), new OOM event, anon >= 90% of
memory.max, free disk < reserve + 10 GiB, host MemAvailable < 4 GiB. Page cache alone never aborts.

    python monitor7.py OUT_CSV ABORT_FLAG     (stops when OUT_CSV.stop exists; writes OUT_CSV.summary.json)
"""
from __future__ import annotations

import csv
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

NODES = sys.argv[3].split(",") if len(sys.argv) > 3 else []
GiB = 1024 ** 3


def sh(cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout


def cg(node):
    cid = sh(['docker', 'inspect', '-f', '{{.Id}}', node]).strip()
    return Path(f'/sys/fs/cgroup/system.slice/docker-{cid}.scope')


def cgread(p):
    st = {l.split()[0]: int(l.split()[1]) for l in (p / 'memory.stat').read_text().splitlines()}
    ev = {l.split()[0]: int(l.split()[1]) for l in (p / 'memory.events').read_text().splitlines()}
    return {'anon': st.get('anon', 0), 'file': st.get('file', 0), 'pgmajfault': st.get('pgmajfault', 0), 'swap': int((p / 'memory.swap.current').read_text()),
            'max': int((p / 'memory.max').read_text().strip()), 'oom': ev.get('oom', 0) + ev.get('oom_kill', 0)}


def client_rss():
    tot = 0
    for p in Path('/proc').iterdir():
        if p.name.isdigit():
            try:
                if b'run06.py' in (p / 'cmdline').read_bytes():
                    tot += next(int(l.split()[1]) * 1024 for l in (p / 'status').read_text().splitlines() if l.startswith('VmRSS:'))
            except (OSError, StopIteration):
                pass
    return tot


def main(out_csv, flag):
    os.sched_setaffinity(0, {22, 23})
    out_csv = Path(out_csv); stop = Path(str(out_csv) + '.stop')
    for _ in range(30):                                     # containers may still be settling right after a cold restart
        try:
            paths = {n: cg(n) for n in NODES}
            last = {n: cgread(paths[n]) for n in NODES}
            break
        except OSError:
            time.sleep(2)
    acc = {n: {'pgmajfault': 0, 'oom': 0} for n in NODES}
    base = {n: {'pgmajfault': 0, 'oom': 0} for n in NODES}
    st = os.statvfs('/'); total = st.f_blocks * st.f_frsize; reserve = max(20 * GiB, int(0.2 * total))
    slow, t_slow, w, reasons = {}, 0, None, []
    peak = {'swap_bytes': 0, 'pgmajfault_delta': 0, 'oom_delta': 0, 'gc_max_pause_ms': 0, 'heap_used_mb': 0, 'anon_bytes': 0,
            'file_cache_bytes': 0, 'client_rss_bytes': 0, 'pending_compactions': 0, 'dropped_messages': 0, 'min_free_bytes': None}
    f = out_csv.open('w', newline='')
    while not stop.exists():
        t = time.time(); s = os.statvfs('/'); free = s.f_bavail * s.f_frsize
        avail = next(int(l.split()[1]) * 1024 for l in Path('/proc/meminfo').read_text().splitlines() if l.startswith('MemAvailable:'))
        ds = {l.split('\t')[0]: l.split('\t')[1:] for l in sh(['docker', 'stats', '--no-stream', '--format', '{{.Name}}\t{{.CPUPerc}}\t{{.NetIO}}'] + NODES).splitlines() if l}
        if t - t_slow >= 60:
            t_slow = t
            for n in NODES:
                info = sh(['docker', 'exec', n, 'nodetool', 'info']); gc = sh(['docker', 'exec', n, 'nodetool', 'gcstats'])
                cs = sh(['docker', 'exec', n, 'nodetool', 'compactionstats']); tp = sh(['docker', 'exec', n, 'nodetool', 'tpstats'])
                h = re.search(r'Heap Memory \(MB\)\s*:\s*([\d.]+)', info); g = [l.split() for l in gc.splitlines() if re.match(r'\s*\d', l)]
                pend = re.search(r'pending tasks:\s*(\d+)', cs)
                dropped = sum(int(m.group(2)) for m in re.finditer(r'^(\w+)\s+(\d+)\s*$', tp.split('Message type')[-1], re.M)) if 'Message type' in tp else 0
                if g and float(g[0][1]) > 5000:
                    reasons.append(f'{n} GC max pause {g[0][1]} ms > 5000 ms')
                st = sh(['docker', 'exec', n, 'nodetool', 'status'])
                if len(re.findall(r'^UN\s', st, re.M)) != len(NODES):
                    reasons.append(f'{n} view: not all nodes UN')
                slow[n] = {'heap_used_mb': float(h.group(1)) if h else None, 'gc_max_ms': float(g[0][1]) if g else None,
                           'pending_compactions': int(pend.group(1)) if pend else None, 'dropped_messages': dropped}
        rss = client_rss(); rows = []
        for n in NODES:
            # a cold restart removes the container's cgroup while it is stopped: skip that sample, re-resolve the path,
            # and accumulate pgmajfault/oom counters across the reset (new cgroup starts from 0)
            try:
                c = cgread(paths[n])
            except OSError:
                paths[n] = cg(n); continue
            for k in ('pgmajfault', 'oom'):
                acc[n][k] += c[k] - last[n][k] if c[k] >= last[n][k] else c[k]
            last[n] = c
            c = {**c, 'pgmajfault': acc[n]['pgmajfault'], 'oom': acc[n]['oom']}
            d = ds.get(n, [None, None]); sl = slow.get(n, {})
            peak['swap_bytes'] = max(peak['swap_bytes'], c['swap']); peak['pgmajfault_delta'] = max(peak['pgmajfault_delta'], c['pgmajfault'] - base[n]['pgmajfault'])
            peak['oom_delta'] = max(peak['oom_delta'], c['oom'] - base[n]['oom']); peak['anon_bytes'] = max(peak['anon_bytes'], c['anon'])
            peak['file_cache_bytes'] = max(peak['file_cache_bytes'], c['file'])
            for k, src in (('gc_max_pause_ms', 'gc_max_ms'), ('heap_used_mb', 'heap_used_mb'), ('pending_compactions', 'pending_compactions'), ('dropped_messages', 'dropped_messages')):
                if sl.get(src) is not None:
                    peak[k] = max(peak[k], sl[src])
            if c['swap'] > 0:
                reasons.append(f'{n} swap.current {c["swap"]} > 0 (BLOCKED_SWAP_REMEDIATION)')
            if c['oom'] > base[n]['oom']:
                reasons.append(f'{n} OOM event')
            if c['anon'] >= 0.90 * c['max']:
                reasons.append(f'{n} anon {c["anon"] / c["max"]:.3f} of memory.max')
            rows.append({'timestamp': round(t, 1), 'node': n, 'anon_bytes': c['anon'], 'file_cache_bytes': c['file'], 'swap_bytes': c['swap'],
                         'pgmajfault_delta': c['pgmajfault'] - base[n]['pgmajfault'], 'oom_delta': c['oom'] - base[n]['oom'], 'cpu_pct': d[0], 'net_io': d[1],
                         'heap_used_mb': sl.get('heap_used_mb'), 'gc_max_ms_interval': sl.get('gc_max_ms'), 'pending_compactions': sl.get('pending_compactions'),
                         'dropped_messages_total': sl.get('dropped_messages'), 'host_free_disk_bytes': free, 'host_mem_available_bytes': avail,
                         'client_rss_bytes': rss})
        peak['client_rss_bytes'] = max(peak['client_rss_bytes'], rss)
        peak['min_free_bytes'] = free if peak['min_free_bytes'] is None else min(peak['min_free_bytes'], free)
        if free < reserve + 10 * GiB:
            reasons.append(f'free disk {free} < reserve + 10 GiB')
        if avail < 4 * GiB:
            reasons.append(f'host MemAvailable {avail} < 4 GiB')
        if reasons and not Path(flag).exists():
            Path(flag).write_text(json.dumps({'utc': time.time(), 'reasons': sorted(set(reasons))}))
        if not rows:
            time.sleep(5); continue
        if w is None:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader()
        w.writerows(rows); f.flush()
        time.sleep(max(0.0, 15 - (time.time() - t)))
    f.close()
    Path(str(out_csv) + '.summary.json').write_text(json.dumps({**peak, 'abort_reasons': sorted(set(reasons))}, indent=2))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])  # argv[3] = comma-separated node names
