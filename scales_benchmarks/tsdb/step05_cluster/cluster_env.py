"""Step 5 execution adapter: runs the UNCHANGED frozen/Step-4 harnesses against the 3-node RF3 cluster.

Isolated from the protected methodology; everything is an in-memory patch applied by run5.py:
  * driver: every Cluster() built by a harness connects to the three node IPs (port 9042) with
    TokenAwarePolicy(DCAwareRoundRobinPolicy('dc1')) and LOCAL_QUORUM on the default execution profile; the first
    connect of each Cluster must discover 3 UP hosts (no silent single-coordinator execution);
  * schema: CREATE KEYSPACE statements issued by the harnesses (SimpleStrategy RF=1 in the frozen code) are rewritten to
    NetworkTopologyStrategy {'dc1': 3}; every rewrite is logged;
  * cassandra_env: start_container -> verify the healthy campaign cluster (no container is created); restart -> declared
    cold restart of all three nodes; flush / wait_compactions / flush_gate -> on every node; tablestats -> per-node parse,
    aggregate returned (bytes summed over replicas, partitions = max per node), per-node detail logged;
    IsolationGuard -> one guard per node on a node-pinned connection; physical storage -> du per node.
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

STEP5 = Path(__file__).resolve().parent
sys.path.insert(0, str(STEP5 / 'cluster'))
import cluster_ctl as K  # noqa: E402

CFG = K.CFG
IPS = [n['ip'] for n in CFG['nodes']]
NAMES = [n['name'] for n in CFG['nodes']]
STATE = {'log_dir': None, 'driver_logged': False}


def _log(name, obj):
    if STATE['log_dir']:
        with (Path(STATE['log_dir']) / name).open('a') as f:
            f.write(json.dumps(obj, default=str, sort_keys=True) + '\n')


def patch_driver(log_dir):
    import cassandra
    import cassandra.cluster as CC
    from cassandra import ConsistencyLevel
    from cassandra.cluster import EXEC_PROFILE_DEFAULT, ExecutionProfile
    from cassandra.policies import DCAwareRoundRobinPolicy, TokenAwarePolicy
    STATE['log_dir'] = str(log_dir); Path(log_dir).mkdir(parents=True, exist_ok=True)
    orig_init, orig_connect, orig_exec = CC.Cluster.__init__, CC.Cluster.connect, CC.Session.execute

    def init(self, contact_points=None, port=9042, *a, **k):
        if k.pop('_s5_raw', False):                          # node-pinned admin/guard connections
            return orig_init(self, contact_points, port, *a, **k)
        for legacy in ('load_balancing_policy', 'default_retry_policy'):
            k.pop(legacy, None)
        prof = ExecutionProfile(load_balancing_policy=TokenAwarePolicy(DCAwareRoundRobinPolicy(local_dc=CFG['datacenter'])),
                                consistency_level=ConsistencyLevel.LOCAL_QUORUM)
        eps = dict(k.pop('execution_profiles', None) or {}); eps[EXEC_PROFILE_DEFAULT] = prof
        orig_init(self, list(IPS), CFG['native_port'], *a, execution_profiles=eps, **k)
        self._s5_managed = True

    def connect(self, *a, **k):
        s = orig_connect(self, *a, **k)
        if getattr(self, '_s5_managed', False):
            up = sorted(h.address for h in self.metadata.all_hosts() if h.is_up)
            if len(up) != 3:
                raise RuntimeError(f'driver discovered {up}; refusing to run with fewer than 3 coordinators')
            if not STATE['driver_logged']:
                prof = self.profile_manager.profiles[EXEC_PROFILE_DEFAULT]
                _log('DRIVER_CONFIGURATION.jsonl', {
                    'contact_points': list(self.contact_points), 'discovered_hosts': up,
                    'host_dc_rack': {h.address: [h.datacenter, h.rack] for h in self.metadata.all_hosts()},
                    'local_dc': CFG['datacenter'], 'load_balancing_policy': 'TokenAwarePolicy(DCAwareRoundRobinPolicy(local_dc=dc1))',
                    'read_consistency': ConsistencyLevel.value_to_name[prof.consistency_level],
                    'write_consistency': ConsistencyLevel.value_to_name[prof.consistency_level],
                    'driver_version': cassandra.__version__, 'protocol_version': self.protocol_version,
                    'connection_pool_settings': 'driver defaults (protocol v5: 1 connection per host; no client-side concurrency change vs Step 4)'})
                STATE['driver_logged'] = True
        return s

    def execute(self, query, *a, **k):
        if isinstance(query, str) and re.match(r'\s*CREATE\s+KEYSPACE', query, re.I) and getattr(self.cluster, '_s5_managed', False):
            new = re.sub(r"WITH\s+replication\s*=\s*\{[^}]*\}", "WITH replication = {'class':'NetworkTopologyStrategy','dc1':3}", query, flags=re.I)
            _log('KEYSPACE_REWRITES.jsonl', {'original': query, 'rewritten': new})
            query = new
        return orig_exec(self, query, *a, **k)
    CC.Cluster.__init__, CC.Cluster.connect, CC.Session.execute = init, connect, execute

    # Legacy Session setters are forbidden by the driver once execution profiles are used. The frozen TPCx harness sets
    # session.default_timeout = 30 (Step 4 legacy mode honoured it): map it onto the default profile's request_timeout
    # (identical effect). A legacy consistency setter would weaken LOCAL_QUORUM: it is logged and NOT applied.
    orig_timeout, orig_cl = CC.Session.default_timeout, CC.Session.default_consistency_level

    def set_timeout(self, v):
        if getattr(self.cluster, '_s5_managed', False):
            self.cluster.profile_manager.profiles[EXEC_PROFILE_DEFAULT].request_timeout = v
            _log('LEGACY_SETTERS.jsonl', {'setter': 'default_timeout', 'value': v, 'applied_as': 'default profile request_timeout'})
        else:
            orig_timeout.fset(self, v)

    def set_cl(self, v):
        if getattr(self.cluster, '_s5_managed', False):
            _log('LEGACY_SETTERS.jsonl', {'setter': 'default_consistency_level', 'value': v, 'applied_as': 'IGNORED (LOCAL_QUORUM kept)'})
        else:
            orig_cl.fset(self, v)
    CC.Session.default_timeout = property(orig_timeout.fget, set_timeout)
    CC.Session.default_consistency_level = property(orig_cl.fget, set_cl)
    CC.Cluster._s5_patched = True


def cluster_physical_storage(container, keyspaces):
    """Per-node du of each keyspace + commitlog; returned aggregate keeps the Step 4 schema (sum over replicas)."""
    out = {'per_node': {}, 'keyspaces': {}, 'commitlog_bytes': 0, 'data_dir_total_bytes': 0}
    for n in NAMES:
        pn = {'keyspaces': {}}
        for ks in keyspaces:
            r = K.sh(['docker', 'exec', n, 'du', '-sb', f'/var/lib/cassandra/data/{ks}'], check=False)
            pn['keyspaces'][ks] = int(r.split()[0]) if r else None
        pn['commitlog_bytes'] = int(K.sh(['docker', 'exec', n, 'du', '-sb', '/var/lib/cassandra/commitlog']).split()[0])
        pn['data_dir_total_bytes'] = int(K.sh(['docker', 'exec', n, 'du', '-sb', '/var/lib/cassandra/data']).split()[0])
        pn['compactionstats'] = K.nodetool(n, 'compactionstats', check=False).strip()[-1500:]
        out['per_node'][n] = pn
    for ks in keyspaces:
        vals = [out['per_node'][n]['keyspaces'][ks] for n in NAMES]
        out['keyspaces'][ks] = sum(v for v in vals if v) if all(vals) else None
    out['commitlog_bytes'] = sum(out['per_node'][n]['commitlog_bytes'] for n in NAMES)
    out['data_dir_total_bytes'] = sum(out['per_node'][n]['data_dir_total_bytes'] for n in NAMES)
    out['container'] = 'cluster:' + ','.join(NAMES)
    return out


def apply(E, C4, abort_flag):
    """Patch the shared cassandra_env module object (used by every harness) and Step 4 common physical storage."""
    orig_ts = E.tablestats
    orig_guard = E.IsolationGuard

    def start_container(name, port, proto):
        K.wait_healthy()
        v = K.verify()
        if v['status'] != 'PASS':
            raise RuntimeError('campaign cluster not healthy')

    def preflight(name, port, extra=None):
        p = E._s5_orig_preflight(NAMES[0], port, extra)
        p['cluster'] = {n: E._s5_orig_preflight(n, port)['image_id'] for n in NAMES}
        p['cluster_nodes'] = NAMES; p['container'] = 'cluster:' + ','.join(NAMES)
        return p

    def restart(name, port):
        if Path(abort_flag).exists():
            raise SystemExit('ABORT: disk monitor raised ' + Path(abort_flag).read_text())
        st = K.cold_restart(); _log('RESTARTS.jsonl', st)
        return st['total_s']

    def flush(name, keyspaces):
        for n in NAMES:
            for ks in keyspaces:
                K.nodetool(n, 'flush', ks)

    def wait_compactions(name, timeout=600):
        t0 = time.time()
        for n in NAMES:
            E._s5_orig_wait(n, timeout)
        return time.time() - t0

    def tablestats(name, keyspaces):
        per = {n: orig_ts(n, keyspaces) for n in NAMES}
        _log('TABLESTATS_PER_NODE.jsonl', {'keyspaces': keyspaces, 'per_node': {n: {f'{k[0]}.{k[1]}': v for k, v in d.items()} for n, d in per.items()}})
        agg = {}
        for n, d in per.items():
            for key, v in d.items():
                a = agg.setdefault(key, {k: 0 for k in v})
                for k, x in v.items():
                    a[k] = max(a[k], x) if k in ('number_of_partitions', 'compacted_partition_mean_bytes', 'compacted_partition_max_bytes') else a[k] + x
        return agg

    def flush_gate(name, keyspaces):
        # Same criterion as cassandra_env.flush_gate, evaluated on EACH node with that node's own tablestats
        # (the original calls the module-level tablestats, which is the aggregated version after patching).
        res = {}
        for n in NAMES:
            st = orig_ts(n, keyspaces)
            if not st:
                raise AssertionError(f'flush gate: no tables found on {n}')
            bad = {f'{k[0]}.{k[1]}': v for k, v in st.items() if v['sstable_count'] < 1 or v['memtable_cell_count'] != 0}
            res[n] = {'passed': not bad, 'tables': len(st), 'violations': bad, 'detail': {f'{k[0]}.{k[1]}': v for k, v in st.items()}}
        return {'passed': all(r['passed'] for r in res.values()), 'tables': sum(r['tables'] for r in res.values()),
                'violations': {f'{n}:{k}': v for n, r in res.items() for k, v in r['violations'].items()},
                'detail': {n: r['detail'] for n, r in res.items()}}

    class NodeGuard(orig_guard):
        def __init__(self, ip, port, keyspaces, interval=15.0):
            super().__init__(port, keyspaces, interval); self.ip = ip

        def __enter__(self):
            from cassandra.cluster import Cluster
            from cassandra.policies import WhiteListRoundRobinPolicy
            import threading
            self.cluster = Cluster([self.ip], port=CFG['native_port'], load_balancing_policy=WhiteListRoundRobinPolicy([self.ip]), _s5_raw=True)
            self.session = self.cluster.connect()
            self.hist_before = self._history(self.session); self.t0 = time.time()
            self.thread = threading.Thread(target=self._run, daemon=True); self.thread.start()
            return self

    class ClusterGuard:
        def __init__(self, port, keyspaces, interval=15.0):
            self.guards = [NodeGuard(ip, port, keyspaces, interval) for ip in IPS]

        def __enter__(self):
            for g in self.guards:
                g.__enter__()
            return self

        def __exit__(self, *exc):
            for g in self.guards:
                g.__exit__(*exc)
            return False

        def report(self):
            r = {ip: g.report() for ip, g in zip(IPS, self.guards)}
            return {'passed': all(x['passed'] for x in r.values()), 'per_node': r,
                    'samples': sum(x['samples'] for x in r.values()), 'window_seconds': max(x['window_seconds'] for x in r.values()),
                    'compaction_history_new_rows': sum(x['compaction_history_new_rows'] for x in r.values())}

    E._s5_orig_preflight, E._s5_orig_wait = E.preflight, E.wait_compactions
    E.start_container, E.preflight, E.restart, E.flush = start_container, preflight, restart, flush
    E.wait_compactions, E.tablestats, E.flush_gate, E.IsolationGuard = wait_compactions, tablestats, flush_gate, ClusterGuard
    E.wait_ready = lambda name, port, timeout=300: K.wait_healthy()
    C4.physical_storage = cluster_physical_storage
