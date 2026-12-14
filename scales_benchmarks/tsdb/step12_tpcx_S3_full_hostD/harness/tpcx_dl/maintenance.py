"""D4: natural maintenance of the MEASURED keyspace (flushes, compactions) is allowed and recorded per window; everything
else stays blocked exactly as in Step 7.

Window admission (TPCX-DL-1.0, predeclared):
  PASS requires: no compaction task / compaction_history row of ANY OTHER non-system keyspace during the window (no
  maintenance of previous experiments), swap.current = 0 on every node, no new OOM/oom_kill event, no JVM pause > 5 s
  (Cassandra GCInspector / local pause), all 3 nodes UN at the end, no other campaign container running, no sampling error.
  Compactions and flushes of the measured keyspace (and of Cassandra system keyspaces) do NOT invalidate the window.
Telemetry recorded per window and per node: compaction tasks sampled (kind, keyspace.table, progress), new
compaction_history rows of the measured keyspace (count, bytes_in, bytes_out, duration from the log), flushes of the measured
keyspace from system.log (count, bytes), pending compactions (backlog), SSTable count and live bytes (tablestats before/after),
cgroup CPU usage (cpu.stat usage_usec delta), memory.current peak sampled, io.stat bytes delta, GC pauses (count, total,
max) from GCInspector.
"""
from __future__ import annotations

import os
import re
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

SYSTEM_KS = {'system', 'system_schema', 'system_auth', 'system_distributed', 'system_traces', 'system_views', 'system_virtual_schema'}


def _sh(cmd, timeout=120):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout


def cgroup_dir(node):
    cid = _sh(['docker', 'inspect', '-f', '{{.Id}}', node]).strip()
    return Path(f'/sys/fs/cgroup/system.slice/docker-{cid}.scope')


def cgroup_snapshot(node):
    p = cgroup_dir(node)
    ev = {l.split()[0]: int(l.split()[1]) for l in (p / 'memory.events').read_text().splitlines()}
    cpu = {l.split()[0]: int(l.split()[1]) for l in (p / 'cpu.stat').read_text().splitlines()}
    rb = wb = 0
    for l in (p / 'io.stat').read_text().splitlines():
        for kv in l.split()[1:]:
            k, v = kv.split('=')
            rb += int(v) if k == 'rbytes' else 0; wb += int(v) if k == 'wbytes' else 0
    return {'swap': int((p / 'memory.swap.current').read_text()), 'oom': ev.get('oom', 0) + ev.get('oom_kill', 0),
            'cpu_usage_usec': cpu.get('usage_usec', 0), 'memory_current': int((p / 'memory.current').read_text()),
            'io_rbytes': rb, 'io_wbytes': wb}


def log_since(node, t0, pattern):
    out = _sh(['docker', 'exec', node, 'sh', '-c', f"grep -E '{pattern}' /var/log/cassandra/system.log | tail -5000"])
    res = []
    for l in out.splitlines():
        m = re.search(r'(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}),(\d{3})', l)
        if m and datetime.strptime(m.group(1), '%Y-%m-%d %H:%M:%S').replace(tzinfo=timezone.utc).timestamp() + int(m.group(2)) / 1000 >= t0:
            res.append(l)
    return res


def gc_pauses(node, t0):
    p = []
    for l in log_since(node, t0, 'GCInspector|local pause'):
        ms = re.search(r'GC in (\d+)ms', l); ns = re.search(r'local pause of (\d+)ns', l)
        p.append(int(ms.group(1)) if ms else (int(ns.group(1)) / 1e6 if ns else 0))
    return p


def flushes(node, t0, ks):
    """'Completed flushing <path>/<ks>/<table>-<id>/...-Data.db (<size>)' lines of the measured keyspace."""
    n, b = 0, 0.0
    for l in log_since(node, t0, 'Completed flushing'):
        if f'/data/{ks}/' not in l:
            continue
        n += 1
        m = re.search(r'\(([\d.]+)\s*([KMG]?i?B)', l)
        if m:
            b += float(m.group(1)) * {'B': 1, 'KiB': 1024, 'MiB': 1024 ** 2, 'GiB': 1024 ** 3, 'KB': 1e3, 'MB': 1e6, 'GB': 1e9}.get(m.group(2), 1)
    return n, int(b)


class MaintenanceGuard:
    """One sampler per node (node-pinned connection, as the Step 5 NodeGuard) + host-side cgroup/log telemetry."""

    def __init__(self, ips, names, measured_ks, interval=15.0, other_campaign_containers=()):
        self.ips, self.names, self.ks, self.interval = ips, names, measured_ks, interval
        self.others = list(other_campaign_containers)
        self.samples = {n: [] for n in names}; self._stop = threading.Event()

    def _hist(self, s):
        rows = list(s.execute('SELECT keyspace_name, columnfamily_name, compacted_at, bytes_in, bytes_out FROM system.compaction_history'))
        return {(r.keyspace_name, r.columnfamily_name, str(r.compacted_at), r.bytes_in, r.bytes_out) for r in rows}

    def __enter__(self):
        from cassandra.cluster import Cluster
        from cassandra.policies import WhiteListRoundRobinPolicy
        self.t0 = time.time(); self.cg0 = {n: cgroup_snapshot(n) for n in self.names}
        self.conns = {}
        for ip, n in zip(self.ips, self.names):
            c = Cluster([ip], port=9042, load_balancing_policy=WhiteListRoundRobinPolicy([ip]), _s5_raw=True)
            self.conns[n] = (c, c.connect())
        self.h0 = {n: self._hist(s) for n, (c, s) in self.conns.items()}
        self.mem_peak = {n: self.cg0[n]['memory_current'] for n in self.names}
        self.th = threading.Thread(target=self._run, daemon=True); self.th.start()
        return self

    def _sample(self):
        for n, (c, s) in self.conns.items():
            try:
                rows = list(s.execute('SELECT keyspace_name, table_name, kind, progress, total, unit FROM system_views.sstable_tasks'))
                pend = _sh(['docker', 'exec', n, 'nodetool', 'compactionstats'], 60)
                m = re.search(r'pending tasks:\s*(\d+)', pend)
                self.samples[n].append({'t': round(time.time() - self.t0, 1),
                                        'tasks': [f'{r.keyspace_name}.{r.table_name}:{r.kind}:{r.progress}/{r.total}{r.unit}' for r in rows],
                                        'other_ks_tasks': [f'{r.keyspace_name}.{r.table_name}:{r.kind}' for r in rows
                                                           if r.keyspace_name != self.ks and r.keyspace_name not in SYSTEM_KS],
                                        'pending': int(m.group(1)) if m else None})
                self.mem_peak[n] = max(self.mem_peak[n], int((cgroup_dir(n) / 'memory.current').read_text()))
            except Exception as exc:                                           # noqa: BLE001
                self.samples[n].append({'t': round(time.time() - self.t0, 1), 'error': str(exc)[:200]})

    def _run(self):
        while not self._stop.wait(self.interval):
            self._sample()

    def __exit__(self, *exc):
        self._stop.set(); self.th.join(); self._sample()
        self.h1 = {n: self._hist(s) for n, (c, s) in self.conns.items()}
        for c, s in self.conns.values():
            c.shutdown()
        self.t1 = time.time()
        return False

    def report(self, status_map):
        cg1 = {n: cgroup_snapshot(n) for n in self.names}
        per = {}; other_hist = []; other_tasks = []; errors = []
        for n in self.names:
            new = self.h1[n] - self.h0[n]
            mine = [x for x in new if x[0] == self.ks]
            other = [x for x in new if x[0] != self.ks and x[0] not in SYSTEM_KS]
            other_hist += [(n,) + x for x in other]
            other_tasks += [(n, s['t'], s['other_ks_tasks']) for s in self.samples[n] if s.get('other_ks_tasks')]
            errors += [(n, s) for s in self.samples[n] if s.get('error')]
            gcs = gc_pauses(n, self.t0); fl = flushes(n, self.t0, self.ks)
            per[n] = {'compactions_measured_ks': len(mine), 'compaction_bytes_in': sum(x[3] or 0 for x in mine),
                      'compaction_bytes_out': sum(x[4] or 0 for x in mine),
                      'compaction_sampled_active': sum(1 for s in self.samples[n] if any(t.startswith(self.ks + '.') for t in s.get('tasks', []))),
                      'flushes_measured_ks': fl[0], 'flush_bytes': fl[1],
                      'pending_compactions_max': max((s.get('pending') or 0 for s in self.samples[n]), default=0),
                      'gc_pauses_n': len(gcs), 'gc_pause_total_ms': round(sum(gcs), 1), 'gc_pause_max_ms': max(gcs, default=0),
                      'cpu_seconds': round((cg1[n]['cpu_usage_usec'] - self.cg0[n]['cpu_usage_usec']) / 1e6, 2),
                      'memory_peak_bytes': self.mem_peak[n], 'io_read_bytes': cg1[n]['io_rbytes'] - self.cg0[n]['io_rbytes'],
                      'io_write_bytes': cg1[n]['io_wbytes'] - self.cg0[n]['io_wbytes'],
                      'swap_current': cg1[n]['swap'], 'oom_new': cg1[n]['oom'] - self.cg0[n]['oom'], 'samples': len(self.samples[n])}
        running = set(_sh(['docker', 'ps', '--format', '{{.Names}}']).split())
        others_up = sorted(running & set(self.others))
        checks = {'no_other_keyspace_compaction': not other_hist and not other_tasks,
                  'swap_zero': all(p['swap_current'] == 0 for p in per.values()),
                  'no_oom_event': all(p['oom_new'] == 0 for p in per.values()),
                  'no_jvm_pause_over_5s': all(p['gc_pause_max_ms'] <= 5000 for p in per.values()),
                  'all_UN': all(set(v.values()) == {'UN'} and len(v) == 3 for v in status_map.values()),
                  'no_other_campaign_container': not others_up, 'no_sampling_error': not errors}
        maint = {'compactions_measured_ks': sum(p['compactions_measured_ks'] for p in per.values()),
                 'flushes_measured_ks': sum(p['flushes_measured_ks'] for p in per.values()),
                 'compaction_active_in_window': any(p['compaction_sampled_active'] or p['compactions_measured_ks'] for p in per.values())}
        return {'passed': all(checks.values()), 'rule': 'D4 (TPCX-DL-1.1, unchanged from 1.0)', 'checks': checks, 'maintenance': maint, 'per_node': per,
                'other_keyspace_history': [list(map(str, x)) for x in other_hist][:20], 'other_keyspace_tasks': other_tasks[:20],
                'sampling_errors': [str(e)[:200] for e in errors][:10], 'other_campaign_containers_up': others_up,
                'window_seconds': round(self.t1 - self.t0, 1), 'interval_s': self.interval,
                'samples': {n: self.samples[n] for n in self.names}}
