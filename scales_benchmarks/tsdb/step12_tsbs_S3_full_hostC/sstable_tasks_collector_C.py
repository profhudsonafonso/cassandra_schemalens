"""Diagnostic collector (decision S12C-SSTABLE-COLLECTOR): find what makes the frozen IsolationGuard discard C2 windows.

The guard (methodology/protocolo_v1/cassandra_env.IsolationGuard via step05 cluster_env.NodeGuard) marks a window invalid if
any 15 s sample of system_views.sstable_tasks on any node is non-empty OR the sample query raises; the frozen code does
not persist the offending samples. This process repeats the same read-only query on the same node-pinned connections
(one per node, every 15 s, pinned to the monitor CPUs 22-23) and logs to logs/sstable_tasks_collector.jsonl:
  * every non-empty sample (all rows, all keyspaces) and every query error, with query latency;
  * an hourly heartbeat with sample counts and max latency.
It never writes to Cassandra. Stops when STOP_SSTABLE_COLLECTOR exists or RUN.json status is COMPLETE.

    sg docker -c "../../../.venv/bin/python sstable_tasks_collector_C.py"
"""
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from cassandra.cluster import Cluster
from cassandra.policies import WhiteListRoundRobinPolicy

HERE = Path(__file__).resolve().parent
OUT = HERE / 'logs/sstable_tasks_collector.jsonl'
STOP = HERE / 'STOP_SSTABLE_COLLECTOR'
RUN = HERE / 'runs/S3_full/RUN.json'
IPS = ['172.31.250.11', '172.31.250.12', '172.31.250.13']
Q = 'SELECT keyspace_name, table_name, kind, progress, total, unit, sstables, completion_ratio FROM system_views.sstable_tasks'
INTERVAL = 15.0


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def log(rec):
    with OUT.open('a') as f:
        f.write(json.dumps(rec, default=str) + '\n')


def connect(ip):
    c = Cluster([ip], port=9042, load_balancing_policy=WhiteListRoundRobinPolicy([ip]), connect_timeout=10)
    return c, c.connect()


def window_tag():
    try:
        m = json.loads(RUN.read_text())
        for r, x in sorted(m['repetitions'].items()):
            a = x['attempts'][-1]
            if a.get('status') == 'RUNNING':
                return {'rep': int(r), 'attempt': a['attempt'], 'progress': a.get('progress')}, m.get('status')
        return None, m.get('status')
    except Exception:  # noqa: BLE001
        return None, None


def main():
    os.sched_setaffinity(0, {22, 23})
    conns = {}
    stats = {ip: {'n': 0, 'nonempty': 0, 'errors': 0, 'max_latency_s': 0.0} for ip in IPS}
    log({'utc': now(), 'event': 'start', 'interval_s': INTERVAL, 'query': Q})
    last_hb = time.time()
    while not STOP.exists():
        t0 = time.time()
        tag, status = window_tag()
        if status == 'COMPLETE':
            break
        for ip in IPS:
            try:
                if ip not in conns:
                    conns[ip] = connect(ip)
                ts = time.time()
                rows = list(conns[ip][1].execute(Q, timeout=10))
                lat = time.time() - ts
                st = stats[ip]; st['n'] += 1; st['max_latency_s'] = max(st['max_latency_s'], round(lat, 3))
                if rows:
                    st['nonempty'] += 1
                    log({'utc': now(), 'node': ip, 'window': tag, 'latency_s': round(lat, 3),
                         'tasks': [dict(r._asdict()) for r in rows], 'loadavg1': os.getloadavg()[0]})
            except Exception as exc:  # noqa: BLE001  (node down during cold restart is expected)
                stats[ip]['errors'] += 1
                log({'utc': now(), 'node': ip, 'window': tag, 'error': repr(exc)[:400]})
                try:
                    conns.pop(ip)[0].shutdown()
                except Exception:  # noqa: BLE001
                    pass
        if time.time() - last_hb >= 3600:
            log({'utc': now(), 'event': 'heartbeat', 'window': tag, 'stats': stats}); last_hb = time.time()
        time.sleep(max(0.0, INTERVAL - (time.time() - t0)))
    log({'utc': now(), 'event': 'stop', 'stats': stats})
    for c, _ in conns.values():
        c.shutdown()


if __name__ == '__main__':
    main()
