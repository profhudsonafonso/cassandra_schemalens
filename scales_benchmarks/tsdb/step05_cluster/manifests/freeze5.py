"""Freeze the Step 5D protocol BEFORE any RF3 latency is observed (refuses to overwrite).
Everything not listed under `differences_vs_step4` is inherited unchanged from Step 4 PROTOCOL_FREEZE.json."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEP5 = HERE.parent
REPO = STEP5.parents[2]
STEP4 = REPO / 'scales_benchmarks/tsdb/step04_single_node'
CODE = [STEP5 / f for f in ('cluster_env.py', 'run5.py', 'telemetry.py', 'cluster/cluster_ctl.py', 'config/cluster_config.json')] + \
       [STEP4 / f for f in ('common_s4.py', 'tsbs_instances.py', 'benchmark/run_iot.py', 'benchmark/run_tpcx.py', 'benchmark/run_tsbs.py')]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def code_hashes():
    return {str(p.relative_to(REPO)): sha(p) for p in CODE}


def main():
    out = HERE / 'PROTOCOL_FREEZE.json'
    if out.exists():
        raise SystemExit('Step 5 protocol already frozen')
    s4 = json.loads((STEP4 / 'manifests/PROTOCOL_FREEZE.json').read_text())
    cfg = json.loads((STEP5 / 'config/cluster_config.json').read_text())
    frozen = {
        'created_utc': datetime.now(timezone.utc).isoformat(), 'status': 'FROZEN_BEFORE_ANY_RF3_LATENCY',
        'inherits': {'file': 'scales_benchmarks/tsdb/step04_single_node/manifests/PROTOCOL_FREEZE.json', 'sha256': sha(STEP4 / 'manifests/PROTOCOL_FREEZE.json'),
                     'iot': s4['iot'], 'tpcx': s4['tpcx'], 'tsbs': s4['tsbs_nested']},
        'differences_vs_step4': {
            'topology': '3 nodes (single host, SINGLE_HOST_MULTI_CONTAINER), NetworkTopologyStrategy dc1:3 (RF3) instead of 1 node SimpleStrategy RF1',
            'consistency': 'LOCAL_QUORUM read/write (unchanged policy; now 2 of 3 replicas)',
            'driver': 'contact points = 3 node IPs; TokenAwarePolicy(DCAwareRoundRobinPolicy(dc1)); same client process/threads/concurrency as Step 4',
            'cold_restart': 'nodetool drain on every node -> docker stop -t 60 all nodes -> start seed n1 -> start n2,n3 -> wait all UN in every view, '
                            'native transport on all, single schema version (cluster_ctl.cold_restart)',
            'flush_and_gates': 'nodetool flush / compaction wait / flush gate executed on every node; isolation guard per node',
            'storage_capture': 'tablestats and du per node (aggregate = sum over replicas)',
            'telemetry': 'separate process on CPUs 22-23, 15 s samples (docker stats, CQL system_views), nodetool info/tpstats every 300 s',
            'outputs': 'new paths under step05_cluster (no Step 4 output is touched)'},
        'unchanged': ['5 repetitions', 'warm-up counts', 'measured rounds', 'query schedules and seeds', 'counterbalanced order',
                      'uniform IoT class weighting', 'TSBS natural cohort as decision cohort', 'TPCx concurrent ingestion and 2 read threads',
                      'oracle checks of every timed response', 'A/A controls', 'bootstrap (B=2000)', 'compaction policy (Cassandra default, not disabled)'],
        'cache_limitation': 'the OS page cache is not dropped between repetitions (same as Step 4); three nodes share one host page cache',
        'comparison_sets': {'iot': '3 V3 viable + 2 references + A/A (Step 4 identities)', 'tpcx': '9 V3 viable + logical baseline + 2 A/A',
                            'tsbs': '24 V3 viable + series_bigint + A/A, on S0-NESTED'},
        'execution_order': 'one benchmark at a time: iot -> tpcx -> tsbs',
        'cluster': {'image': cfg['image'], 'nodes': [{k: n[k] for k in ('name', 'ip', 'cpuset', 'memory', 'heap')} for n in cfg['nodes']]},
        'code_sha256': code_hashes(),
    }
    out.write_text(json.dumps(frozen, indent=2, sort_keys=True) + '\n')
    print('STEP 5 PROTOCOL FROZEN')


if __name__ == '__main__':
    main()
