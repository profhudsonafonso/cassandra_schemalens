"""Step 6 continuous safety monitor (separate process on E-cores 22-23) for one calibration operation.

Every 15 s: host free disk + MemAvailable, docker stats (memory per node), OOMKilled/state of every node, RSS of the
loader processes. Every 60 s: `nodetool info` (heap used/max) and `nodetool gcstats` per node.
Writes ABORT flag (checked by the loader parent between units and by calibrate6 between phases) when:
  free disk < reserve + disk_margin; heap >= 97% in 3 consecutive JVM samples; cgroup ANON memory >= 90% of memory.max
  or any new oom/oom_kill event (amendment 1: docker 'MemUsage' includes reclaimable file cache and caused a false abort);
  any node OOMKilled or not running; host MemAvailable < 4 GiB. File cache and reclaim-at-limit events are diagnostics.

    python monitor6.py OUT_CSV ABORT_FLAG   (stops when OUT_CSV.stop exists; writes OUT_CSV.summary.json)
"""
from __future__ import annotations

import csv
import json
import os
import re
import sys
import time
from pathlib import Path

STEP6 = Path(__file__).resolve().parent
sys.path.insert(0, str(STEP6))
import common6 as C  # noqa: E402


def loader_rss():
    tot = 0
    for p in Path('/proc').iterdir():
        if not p.name.isdigit():
            continue
        try:
            cmd = (p / 'cmdline').read_bytes()
            if b'calibrate6.py' in cmd or b'multiprocessing' in cmd and b'spawn' in cmd:
                for l in (p / 'status').read_text().splitlines():
                    if l.startswith('VmRSS:'):
                        tot += int(l.split()[1]) * 1024
        except OSError:
            pass
    return tot


def cgroup_dir(node):
    cid = C.K.sh(['docker', 'inspect', '-f', '{{.Id}}', node], check=False).strip()
    for base in (Path('/sys/fs/cgroup/system.slice') / f'docker-{cid}.scope', Path('/sys/fs/cgroup/docker') / cid):
        if base.exists():
            return base
    return None


def cgroup_mem(node, cg):
    """anon (non-reclaimable) / file cache bytes, memory.max, OOM and reclaim-at-limit event counters."""
    st = {l.split()[0]: int(l.split()[1]) for l in (cg / 'memory.stat').read_text().splitlines()}
    ev = {l.split()[0]: int(l.split()[1]) for l in (cg / 'memory.events').read_text().splitlines()}
    mx = (cg / 'memory.max').read_text().strip()
    return {'anon': st.get('anon', 0), 'file': st.get('file', 0), 'max': int(mx) if mx.isdigit() else None,
            'oom': ev.get('oom', 0), 'oom_kill': ev.get('oom_kill', 0), 'limit_events': ev.get('max', 0)}


def mem_bytes(s):
    m = re.match(r'([\d.]+)\s*([KMG]i?B)', s.strip())
    if not m:
        return None
    return float(m.group(1)) * {'KiB': 1024, 'MiB': 1024 ** 2, 'GiB': 1024 ** 3, 'KB': 1e3, 'MB': 1e6, 'GB': 1e9}[m.group(2)]


def main(out_csv, flag):
    os.sched_setaffinity(0, {22, 23})
    S = C.CFG['safety']; out_csv = Path(out_csv); stop = Path(str(out_csv) + '.stop')
    d0 = C.disk_state(); min_free = d0['free_bytes']; heap_streak = {n: 0 for n in C.NODES}; jvm = {}; t_jvm = 0
    cgs = {n: cgroup_dir(n) for n in C.NODES}; cg0 = {n: cgroup_mem(n, cgs[n]) for n in C.NODES if cgs[n]}
    peak = {'heap_used_mb': {n: 0 for n in C.NODES}, 'container_anon_bytes': {n: 0 for n in C.NODES}, 'container_file_cache_bytes': {n: 0 for n in C.NODES},
            'container_limit_reclaim_events': {n: 0 for n in C.NODES}, 'oom_events': {n: 0 for n in C.NODES}, 'loader_rss_bytes': 0,
            'gc_max_pause_ms': {n: 0 for n in C.NODES}, 'host_mem_available_min_bytes': C.mem_available_bytes(),
            'cgroup_found': {n: bool(cgs[n]) for n in C.NODES}}
    f = out_csv.open('w', newline=''); w = None; reasons = []
    while not stop.exists():
        t = time.time(); d = C.disk_state(); min_free = min(min_free, d['free_bytes']); avail = C.mem_available_bytes()
        stats = {l.split('\t')[0]: l.split('\t')[1:] for l in C.K.sh(['docker', 'stats', '--no-stream', '--format',
                 '{{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}'] + C.NODES, check=False).splitlines() if l}
        state = {n: json.loads(C.K.sh(['docker', 'inspect', '-f', '{{json .State}}', n], check=False) or '{}') for n in C.NODES}
        if t - t_jvm >= S['jvm_interval_s']:
            t_jvm = t
            for n in C.NODES:
                info = C.nodetool(n, 'info', check=False); gc = C.nodetool(n, 'gcstats', check=False)
                h = re.search(r'Heap Memory \(MB\)\s*:\s*([\d.]+)\s*/\s*([\d.]+)', info)
                g = [l.split() for l in gc.splitlines() if re.match(r'\s*\d', l)]
                jvm[n] = {'heap_used_mb': float(h.group(1)) if h else None, 'heap_max_mb': float(h.group(2)) if h else None,
                          'gc_max_ms': float(g[0][1]) if g and len(g[0]) > 1 else None, 'gc_total_ms': float(g[0][2]) if g and len(g[0]) > 2 else None}
                if h:
                    frac = float(h.group(1)) / float(h.group(2)); heap_streak[n] = heap_streak[n] + 1 if frac >= S['heap_used_abort_fraction'] else 0
                    peak['heap_used_mb'][n] = max(peak['heap_used_mb'][n], float(h.group(1)))
                if jvm[n]['gc_max_ms']:
                    peak['gc_max_pause_ms'][n] = max(peak['gc_max_pause_ms'][n], jvm[n]['gc_max_ms'])
        rss = loader_rss(); peak['loader_rss_bytes'] = max(peak['loader_rss_bytes'], rss)
        peak['host_mem_available_min_bytes'] = min(peak['host_mem_available_min_bytes'], avail)
        rows = []
        for n in C.NODES:
            st = state.get(n, {}); cg = cgroup_mem(n, cgs[n]) if cgs[n] else None
            if st.get('OOMKilled') or st.get('Status') != 'running':
                reasons.append(f'{n} state {st.get("Status")} OOMKilled={st.get("OOMKilled")}')
            if cg:
                peak['container_anon_bytes'][n] = max(peak['container_anon_bytes'][n], cg['anon'])
                peak['container_file_cache_bytes'][n] = max(peak['container_file_cache_bytes'][n], cg['file'])
                peak['container_limit_reclaim_events'][n] = cg['limit_events'] - cg0[n]['limit_events']
                peak['oom_events'][n] = (cg['oom'] - cg0[n]['oom']) + (cg['oom_kill'] - cg0[n]['oom_kill'])
                if cg['max'] and cg['anon'] / cg['max'] >= S['anon_mem_abort_fraction']:
                    reasons.append(f'{n} anon memory {cg["anon"] / cg["max"]:.3f} of limit')
                if S.get('oom_events_abort') and peak['oom_events'][n] > 0:
                    reasons.append(f'{n} OOM events {peak["oom_events"][n]}')
            elif 'cgroup' not in ' '.join(reasons):
                reasons.append(f'{n} cgroup memory accounting not found (cannot monitor memory safely)')
            rows.append({'timestamp': round(t, 1), 'node': n, 'container_anon_bytes': cg['anon'] if cg else None,
                         'container_file_cache_bytes': cg['file'] if cg else None, 'cpu_pct': (stats.get(n, [None, None]) + [None])[1],
                         'docker_mem_usage': (stats.get(n, [None]) + [None])[0],
                         'heap_used_mb': jvm.get(n, {}).get('heap_used_mb'), 'heap_max_mb': jvm.get(n, {}).get('heap_max_mb'),
                         'gc_max_ms_interval': jvm.get(n, {}).get('gc_max_ms'), 'gc_total_ms_interval': jvm.get(n, {}).get('gc_total_ms'),
                         'host_free_disk_bytes': d['free_bytes'], 'host_mem_available_bytes': avail, 'loader_rss_bytes': rss})
        if d['free_bytes'] < d['reserve_bytes'] + S['disk_margin_bytes']:
            reasons.append(f'free disk {d["free_bytes"]} < reserve {d["reserve_bytes"]} + margin')
        if avail is not None and avail < S['host_mem_available_min_bytes']:
            reasons.append(f'host MemAvailable {avail} < minimum')
        if reasons and not Path(flag).exists():
            Path(flag).write_text(json.dumps({'utc': C.now(), 'reasons': reasons}))
        if w is None:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader()
        w.writerows(rows); f.flush()
        time.sleep(max(0.0, S['monitor_interval_s'] - (time.time() - t)))
    f.close()
    C.dump(str(out_csv) + '.summary.json', {'start_free_bytes': d0['free_bytes'], 'min_free_bytes': min_free,
                                            'peak_incremental_disk_bytes': d0['free_bytes'] - min_free, **peak, 'abort_reasons': reasons})


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
