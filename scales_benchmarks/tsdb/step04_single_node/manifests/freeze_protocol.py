"""Freeze the Step 4C execution protocol BEFORE any latency is observed (refuses to overwrite).

    python freeze_protocol.py
Every later benchmark command verifies that the harness code still matches these hashes.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEP = HERE.parent
sys.path.insert(0, str(STEP))
import common_s4 as C  # noqa: E402

HARNESS_FILES = ['common_s4.py', 'tsbs_instances.py', 'benchmark/run_iot.py', 'benchmark/run_tpcx.py', 'benchmark/run_tsbs.py',
                 'preflight/preflight.py']


def harness_hashes():
    return {f: C.S2.sha(STEP / f) for f in HARNESS_FILES}


def main():
    out = HERE / 'PROTOCOL_FREEZE.json'
    if out.exists():
        raise SystemExit('PROTOCOL_FREEZE.json exists; the protocol is frozen once')
    proto = C.read(C.PROTOCOL_DIR / 'protocol_v1.json')
    tsbs_v3 = C.read(C.REPO / 'tsbs/v3_unified/PREREGISTRATION_V3.json')
    hb = tsbs_v3['hbench_v3_ranked']
    hist_set = [v['label'] for v in tsbs_v3['variants'] if v.get('v3_deployment_id') in hb and v['kind'] == 'cover'] + ['B_tsbs_series_bigint',
                                                                                                                          tsbs_v3['aa_pairs'][0][1]]
    iot_ops = 229 * 6 * (10 + 60)
    frozen = {
        'created_utc': C.now(), 'status': 'FROZEN_BEFORE_ANY_STEP4_LATENCY', 'protocol_file_sha256': C.S2.sha(C.PROTOCOL_DIR / 'protocol_v1.json'),
        'cassandra_image': proto['environment']['cassandra_image'], 'cassandra_version': proto['environment']['cassandra_release_version'],
        'topology': {'nodes': 1, 'replication': "SimpleStrategy RF=1"}, 'consistency': {'reads_writes': C.CONSISTENCY,
                     'historical': 'driver default LOCAL_ONE (V2/V3); with RF=1 both need exactly one replica, declared as a protocol difference'},
        'dataset_matrix': {'iot': 'S0', 'tpcx': 'S0', 'tsbs': 'S0-NESTED (main) + S0-HISTORICAL (separate population-sensitivity run)'},
        'iot': {'container': 'sl_s4_iot_s0_bench', 'port': 9181, 'repetitions': proto['repetitions']['repetitions'],
                'warmup_per_instance_variant': proto['repetitions']['warmup_per_query_variant_per_repetition'],
                'timed_rounds_per_instance_variant': proto['repetitions']['timed_rounds_per_query_variant_per_repetition'],
                'measurement_seed_base': 20261124, 'instances': 229, 'deployments': 6,
                'expected_operations_per_repetition': iot_ops, 'expected_timed_operations_total': 229 * 6 * 60 * 5,
                'rounds_decision': 'NO ADJUSTMENT: the V2 protocol (10 warm-ups + 60 rounds) is applied PER INSTANCE; estimated ~10 min/repetition '
                                   'from the V2 mean execution time (6.1 ms); decided before observing any Step 4 latency',
                'decision_metric': 'uniform-class workload mean = mean of the 12 class means (class mean = mean over the class instances); '
                                   'pooled-instance mean reported as diagnostic; Q1 with/without Q1_I00 as sensitivity'},
        'tpcx': {'container': 'sl_s4_tpcx_s0', 'port': 9182, 'run_tag': 'a40c11', 'measurement_seed_base': 20261124 + 1,
                 'variants': 'the 12 V2 variants (9 V3-viable deployments + logical baseline + 2 A/A replicas)',
                 'workload': 'unchanged frozen WORKLOAD (2 x 3 sensors, 130 + 500 steps, 120 reads, 2 read threads, watermark semantics)',
                 'repetitions': proto['repetitions']['repetitions'], 'state_isolation': 'fresh keyspace per (repetition, variant, attempt)'},
        'tsbs_nested': {'container': 'sl_s4_tsbs_nested', 'port': 9183, 'run_tag': '4c5e01', 'measurement_seed_base': 20261124 + 2,
                        'variants': 'the 26 V3 variants (24 V3-viable + series_bigint baseline + A/A of rank 1)',
                        'warmup': tsbs_v3['warmup'], 'rounds': tsbs_v3['rounds'], 'repetitions': proto['repetitions']['repetitions'],
                        'deviation': 'TSBS declared deviation of V2/V3 kept (2 warm-ups + 12 rounds per repetition)',
                        'decision_cohort': 'natural (primary); aligned reported as separate condition'},
        'tsbs_historical_comparison': {'container': 'sl_s4_tsbs_hist', 'port': 9184, 'run_tag': '4c5e02', 'measurement_seed_base': 20261124 + 3,
                                       'predeclared_variants': hist_set, 'population': 'S0-HISTORICAL (tsbs/v2_protocolo_v1/data)',
                                       'paired_against': 'the same labels inside the S0-NESTED run', 'separate_results': True},
        'harness_sha256': harness_hashes(),
    }
    C.dump(out, frozen)
    print('PROTOCOL FROZEN', hist_set)


if __name__ == '__main__':
    main()
