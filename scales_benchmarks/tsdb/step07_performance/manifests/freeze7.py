"""Freeze the Step 7 protocol BEFORE any Step 7 latency is observed (refuses to overwrite)."""
from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEP7 = HERE.parent
REPO = STEP7.parents[2]
S4 = REPO / 'scales_benchmarks/tsdb/step04_single_node'
S5 = REPO / 'scales_benchmarks/tsdb/step05_cluster'
S6 = REPO / 'scales_benchmarks/tsdb/step06_storage_calibration'
CODE = [STEP7 / 'run7.py', STEP7 / 'monitor7.py', S5 / 'cluster_env.py', S5 / 'cluster/cluster_ctl.py', S5 / 'config/cluster_config.json',
        S6 / 'loader6.py', S6 / 'validate6.py', S6 / 'common6.py', S6 / 'config/calibration_config.json',
        S4 / 'common_s4.py', S4 / 'tsbs_instances.py', S4 / 'benchmark/run_iot.py', S4 / 'benchmark/run_tpcx.py', S4 / 'benchmark/run_tsbs.py']
SCOPE = {'iot': ['S0', 'S1', 'S2', 'S3'], 'tpcx': ['S0', 'S1', 'S2'], 'tsbs': ['S0', 'S1']}
BLOCKED = {'tpcx': {'S3': 'BLOCKED_RUNTIME (user decision; frozen protocol ~62 h, ~88 GB outbox)'},
           'tsbs': {'S2': 'BLOCKED_RUNTIME (user decision; frozen protocol lower bound ~127 h)', 'S3': 'BLOCKED_RUNTIME (lower bound ~1 270 h)'}}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def code_hashes():
    return {str(p.relative_to(REPO)): sha(p) for p in CODE}


def main():
    out = HERE / 'PROTOCOL_FREEZE.json'
    sup = sorted((HERE / 'superseded').glob('PROTOCOL_FREEZE_*.json'))
    if out.exists():
        raise SystemExit('Step 7 protocol already frozen (move it to manifests/superseded/ with a REASON file to amend)')
    prior = sorted(str(p.relative_to(STEP7)) for p in (STEP7 / 'benchmark').rglob('raw_*.csv'))
    if prior and not sup:
        raise SystemExit('latency outputs already exist; the first freeze must precede them')
    sw = json.loads((STEP7 / 'preflight/SWAP_VERIFICATION.json').read_text())
    if sw['status'] != 'SWAP_REMEDIATION_VERIFIED':
        raise SystemExit('BLOCKED_SWAP_REMEDIATION')
    agg = [r for r in csv.DictReader((S6 / 'analysis/STORAGE_AGGREGATE_SCALES.csv').open()) if r['phase'] in ('after_load', 'after_ingestion')]
    gate = {b: {s: int(2 * max(float(r['aggregate_allocated_bytes']) for r in agg if r['benchmark'] == b and r['scale'] == s) + 24 * 1024 ** 3)
                for s in ('S0', 'S1', 'S2', 'S3')} for b in ('iot', 'tpcx', 'tsbs')}
    tags = {b: {s: {m: f'a7{"cb"[i]}{ "0123"[k]}{["0", "1", "2"][j]}{"ab"[i]}' for i, m in enumerate(('correctness', 'benchmark'))}
                for k, s in enumerate(('S0', 'S1', 'S2', 'S3'))} for j, b in enumerate(('iot', 'tpcx', 'tsbs'))}
    s4 = json.loads((S4 / 'manifests/PROTOCOL_FREEZE.json').read_text())
    frozen = {
        'created_utc': datetime.now(timezone.utc).isoformat(), 'status': 'FROZEN_BEFORE_ANY_STEP7_LATENCY',
        'inherits': {'file': 'scales_benchmarks/tsdb/step04_single_node/manifests/PROTOCOL_FREEZE.json', 'sha256': sha(S4 / 'manifests/PROTOCOL_FREEZE.json'),
                     'iot': s4['iot'], 'tpcx': s4['tpcx'], 'tsbs': s4['tsbs_nested'],
                     'step5_differences': 'scales_benchmarks/tsdb/step05_cluster/manifests/PROTOCOL_FREEZE.json (3-node RF3 adapter)'},
        'scope': {'measured': SCOPE, 'blocked': BLOCKED, 'decisions': 'manifests/USER_DECISIONS.json'},
        'environment': {'cluster': 'Step 5 cluster, SINGLE_HOST_MULTI_CONTAINER, 4.1.12 pinned digest, NTS dc1:3, LOCAL_QUORUM',
                        'swap': 'container memory-swap = memory = 6 GiB (verified swap.max = 0, swap.current = 0); host unchanged',
                        'cpus': 'nodes 0-3/4-7/12-15; benchmark client 8-11; monitor 22-23', 'heap': '2 GiB per node (unchanged)'},
        'loading_policy': {'workers': 10, 'worker_cpus': [8, 9, 10, 11, 16, 17, 18, 19, 20, 21],
                           'applies_to': 'IoT and TSBS materialization at ALL scales including the new S0 control (Step 6 loader; '
                                         'Step 5 loaded synchronously inside the harness: declared difference)',
                           'validation': 'exhaustive row count + multiset digest of every keyspace before any measurement'},
        'measurement_client': {'policy': 'Step 5 unchanged: one client process on CPUs 8-11; IoT/TSBS sequential queries; TPCx 2 read threads '
                                         'concurrent with the frozen synchronous ingestion (persist_all/persist_step with SQLite outbox)',
                               'loading_parallelism_is_not_benchmark_concurrency': True},
        'isolation_policy': 'all variants of one (benchmark, scale) loaded together, then measured in the frozen interleaved counterbalanced '
                            'blocks (as in Step 5); one benchmark-scale at a time; same policy for the new S0 control',
        'measurement_boundaries': {'iot': 'M.execute (CQL + all pages + client reconstruction); oracle comparison outside',
                                   'tsbs': 'bind_read_requests + all requests/pages + execute_mock_rows; comparison outside',
                                   'tpcx': 'read_probe (all requests/pages + merge); expected_rows_from_watermark outside; ingestion seconds as in Step 5'},
        'invalidation_rules_predeclared': ['isolation guard (compaction in the window) as in Steps 4/5',
                                           'any node swap.current > 0', 'any new OOM/oom_kill event', 'any JVM pause > 5 s in the window (GCInspector)',
                                           'any node not UN at the end of the window',
                                           'invalid window -> discarded and repeated (harness: max 3 attempts) -> else FAILED_INFRASTRUCTURE',
                                           'slow executions are never discarded; timeouts recorded separately, never as latencies'],
        'correctness_gate': {'iot': 'correctness mode: 229 instances x 6 variants vs source oracle (d_0..d_8); every timed result re-checked',
                             'tpcx': 'frozen smoke mode at the scale (12 variants, every read vs closed-form oracle, material audit <= 50k events)',
                             'tsbs': 'correctness mode: 1 repetition, harness pre-check of all 96 instance keys (36 full-roster re-bound to the actual '
                                     'host inventory) x 26 variants vs the independent in-memory Oracle + 1 checked round'},
        'execution_order': 'S0 control -> S1 -> S2 -> S3; within a scale iot -> tpcx -> tsbs; correctness before benchmark; a failed gate blocks the scenario',
        'seeds_and_schedules': 'Step 4 measurement seeds and counterbalanced schedules reused unchanged (identical schedules across scales)',
        'run_tags': tags, 'disk_gate_bytes': gate,
        'identifiers': {'historical_s0': 'RF3_S0_STEP05_HISTORICAL', 'new_s0': 'RF3_S0_STEP07_CONTROL (primary for cross-scale comparisons)'},
        'code_sha256': code_hashes()}
    if sup:                                           # amendment: everything except code hashes must equal the first freeze
        first = json.loads(sup[0].read_text())
        for k in ('scope', 'loading_policy', 'measurement_client', 'invalidation_rules_predeclared', 'run_tags', 'disk_gate_bytes', 'inherits', 'measurement_boundaries'):
            if first[k] != frozen[k]:
                raise SystemExit(f'amendment would change frozen field {k}')
        frozen['status'] = 'FROZEN_AMENDMENT'; frozen['first_freeze_utc'] = first['created_utc']
        frozen['superseded'] = [str(p.relative_to(STEP7)) for p in sup]; frozen['latency_outputs_before_this_freeze'] = prior
    out.write_text(json.dumps(frozen, indent=2, sort_keys=True) + '\n')
    print('STEP 7 PROTOCOL FROZEN')


if __name__ == '__main__':
    main()
