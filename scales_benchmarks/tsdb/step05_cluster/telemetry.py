"""Step 5 resource telemetry (runs as a separate process pinned to monitoring CPUs 22-23).

Every 15 s (cheap, host-side or one CQL query per node):
  docker stats per node (CPU %, memory, net RX/TX, block read/write), host loadavg/CPU/memory/disk free and
  /proc/diskstats of the physical device, per-node system_views.thread_pools (Read/Mutation pending/completed) and
  system_views.sstable_tasks (pending/active compactions). MutationStage appears only after the first
write since a restart (lazy registration), so it is empty in read-only windows. Native-Transport-Requests = coordinator load.
Every 300 s (spawns a JVM inside each node, so deliberately rare): nodetool info (heap) and nodetool tpstats
(dropped messages / timeouts).
Safe abort: if host free disk < reserve, writes the ABORT flag checked before every repetition.

    python telemetry.py OUT_CSV ABORT_FLAG   (stops when OUT_CSV.stop exists)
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

STEP5 = Path(__file__).resolve().parent
sys.path.insert(0, str(STEP5 / 'cluster'))
import cluster_ctl as K  # noqa: E402

NAMES = [n['name'] for n in K.CFG['nodes']]; IPS = [n['ip'] for n in K.CFG['nodes']]


def sessions():
    from cassandra.cluster import Cluster
    from cassandra.policies import WhiteListRoundRobinPolicy
    out = {}
    for n, ip in zip(NAMES, IPS):
        c = Cluster([ip], port=9042, load_balancing_policy=WhiteListRoundRobinPolicy([ip])); out[n] = (c, c.connect())
    return out


def diskstats():
    for line in Path('/proc/diskstats').read_text().splitlines():
        p = line.split()
        if p[2] == 'nvme0n1':
            return int(p[5]) * 512, int(p[9]) * 512
    return None, None


def main(out_csv, abort_flag):
    os.sched_setaffinity(0, set(K.CFG['monitoring_cpu_affinity']))
    out_csv = Path(out_csv); stop = Path(str(out_csv) + '.stop')
    st = os.statvfs('/'); total = st.f_blocks * st.f_frsize; reserve = max(20 * 1024 ** 3, int(0.2 * total))
    sess = sessions(); n_sample = 0; slow = {}; overhead = {'docker_stats_s': 0.0, 'cql_s': 0.0, 'nodetool_s': 0.0}
    f = out_csv.open('a', newline=''); w = None
    while not stop.exists():
        t = time.time(); rows = []
        t1 = time.time()
        ds = {l.split('\t')[0]: l.split('\t')[1:] for l in K.sh(['docker', 'stats', '--no-stream', '--format',
                                                                  '{{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.NetIO}}\t{{.BlockIO}}'] + NAMES, check=False).splitlines() if l}
        overhead['docker_stats_s'] += time.time() - t1
        if n_sample % 20 == 0:                                      # every 300 s
            t1 = time.time()
            for n in NAMES:
                info = K.nodetool(n, 'info', check=False); tp = K.nodetool(n, 'tpstats', check=False)
                heap = re.search(r'Heap Memory \(MB\)\s*:\s*([\d.]+)\s*/\s*([\d.]+)', info)
                dropped = sum(int(m.group(2)) for m in re.finditer(r'^(\w+)\s+(\d+)\s*$', tp.split('Message type')[-1], re.M)) if 'Message type' in tp else None
                slow[n] = {'heap_used_mb': float(heap.group(1)) if heap else None, 'heap_max_mb': float(heap.group(2)) if heap else None,
                           'dropped_messages_total': dropped, 'slow_sample_utc': time.time()}
            overhead['nodetool_s'] += time.time() - t1
        rd, wr = diskstats(); s = os.statvfs('/'); free = s.f_bavail * s.f_frsize
        la = os.getloadavg()
        for n in NAMES:
            t1 = time.time()
            try:
                tps = {r.name: r for r in sess[n][1].execute('SELECT name, pending_tasks, active_tasks, completed_tasks FROM system_views.thread_pools')}
                comp = list(sess[n][1].execute('SELECT keyspace_name FROM system_views.sstable_tasks'))
                pend_comp = len(comp)
            except Exception:
                tps, pend_comp = {}, None
            overhead['cql_s'] += time.time() - t1
            d = ds.get(n, [None] * 4)
            g = lambda pool, col: getattr(tps[pool], col) if pool in tps else None
            rows.append({'timestamp': round(t, 1), 'node_id': n, 'cpu_pct': d[0], 'mem_usage': d[1], 'net_rx_tx': d[2], 'block_read_write': d[3],
                         'heap_used_mb': slow.get(n, {}).get('heap_used_mb'), 'active_or_pending_compactions': pend_comp,
                         'read_completed': g('ReadStage', 'completed_tasks'), 'read_pending': g('ReadStage', 'pending_tasks'),
                         'mutation_completed': g('MutationStage', 'completed_tasks'), 'mutation_pending': g('MutationStage', 'pending_tasks'),
                         'native_requests_completed': g('Native-Transport-Requests', 'completed_tasks'),
                         'dropped_messages_total': slow.get(n, {}).get('dropped_messages_total'),
                         'host_loadavg1': la[0], 'host_disk_free_bytes': free, 'host_nvme_read_bytes': rd, 'host_nvme_write_bytes': wr,
                         'monitor_overhead_s_cumulative': round(sum(overhead.values()), 2)})
        if free < reserve:
            Path(abort_flag).write_text(json.dumps({'free_bytes': free, 'reserve_bytes': reserve, 'utc': time.time()}))
        if w is None:
            w = csv.DictWriter(f, fieldnames=list(rows[0]));
            if out_csv.stat().st_size == 0:
                w.writeheader()
        w.writerows(rows); f.flush(); n_sample += 1
        time.sleep(max(0.0, 15 - (time.time() - t)))
    f.close()
    for c, _ in sess.values():
        c.shutdown()
    Path(str(out_csv) + '.overhead.json').write_text(json.dumps({'samples': n_sample, 'interval_s': 15, 'slow_interval_s': 300, **overhead}, indent=2))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
