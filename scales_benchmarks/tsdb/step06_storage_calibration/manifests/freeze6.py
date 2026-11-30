"""Freeze Step 6 BEFORE any new storage result: references (volume targets only), Step 5 predictions (copied with
hash, never refitted before error computation), configuration and code hashes. Refuses to overwrite."""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEP6 = HERE.parent
REPO = STEP6.parents[2]
STEP5 = REPO / 'scales_benchmarks/tsdb/step05_cluster'
CODE = ['common6.py', 'loader6.py', 'validate6.py', 'calibrate6.py', 'monitor6.py', 'prep6.py', 'preflight/preflight6.py',
        'config/calibration_config.json']


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def code_hashes():
    return {c: sha(STEP6 / c) for c in CODE}


def main():
    out = HERE / 'CALIBRATION_FREEZE.json'
    if out.exists():
        raise SystemExit('Step 6 calibration already frozen')
    prior = list((STEP6 / 'calibration').rglob('RESULT.json'))
    sup = sorted((HERE / 'superseded').glob('CALIBRATION_FREEZE_*.json'))
    if prior and not sup:
        raise SystemExit('storage results already exist; the first freeze must precede them')
    # an amendment re-freeze must keep references, predictions and the reference identities of the first freeze
    first = json.loads(sup[0].read_text()) if sup else None
    iot_reg = json.loads((REPO / 'iot_benchmark/v2_protocolo_v1/PREREGISTRATION_IOT_V1.json').read_text())
    refs = {
        'iot': {'deployment': 'BASELINE_ORIGINAL', 'physical_table': 'iot_reference_table', 'keyspace_shared_with': 'BASELINE_Q8_OPTIMIZED',
                'reason': 'original REF of the IoT campaign (V2 external reference, native device/time wide shape)',
                'source_artifact': 'iot_benchmark/v2_protocolo_v1/PREREGISTRATION_IOT_V1.json',
                'source_sha256': sha(REPO / 'iot_benchmark/v2_protocolo_v1/PREREGISTRATION_IOT_V1.json'),
                'verified_in_manifest': any(v['label'] == 'BASELINE_ORIGINAL' and v['kind'] == 'baseline' for v in iot_reg['variants'])},
        'tpcx': {'deployment': 'b_tpcx_logical_raw', 'reason': 'logical baseline of the TPCx campaign (single raw event table)',
                 'source_artifact': 'scales_benchmarks/tsdb/step05_cluster/benchmark/tpcx/run1_HARNESS_REGISTRATION.json',
                 'source_sha256': sha(STEP5 / 'benchmark/tpcx/run1_HARNESS_REGISTRATION.json'),
                 'verified_in_manifest': any(v['label'] == 'b_tpcx_logical_raw' and v['kind'] == 'baseline'
                                             for v in json.loads((STEP5 / 'benchmark/tpcx/run1_HARNESS_REGISTRATION.json').read_text())['variants'])},
        'tsbs': {'deployment': 'B_tsbs_series_bigint', 'reason': 'original TSBS Cassandra schema (series_bigint)',
                 'source_artifact': 'tsbs/v3_unified/PREREGISTRATION_V3.json', 'source_sha256': sha(REPO / 'tsbs/v3_unified/PREREGISTRATION_V3.json'),
                 'verified_in_manifest': any(v['label'] == 'B_tsbs_series_bigint' and v['kind'] == 'baseline'
                                             for v in json.loads((REPO / 'tsbs/v3_unified/PREREGISTRATION_V3.json').read_text())['variants'])}}
    pred = list(csv.DictReader((STEP5 / 'analysis/RF3_SCALE_STORAGE_PROJECTION.csv').open()))
    agg = list(csv.DictReader((STEP5 / 'analysis/STORAGE_AGGREGATE.csv').open()))
    frozen = {'created_utc': datetime.now(timezone.utc).isoformat(), 'status': 'FROZEN_BEFORE_ANY_STEP6_STORAGE_RESULT',
              'references': refs, 'references_role': 'volume targets for V20/V60 only; HBench membership unchanged',
              'step5_predictions': {'RF3_SCALE_STORAGE_PROJECTION.csv': {'sha256': sha(STEP5 / 'analysis/RF3_SCALE_STORAGE_PROJECTION.csv'), 'rows': pred},
                                    'STORAGE_AGGREGATE.csv': {'sha256': sha(STEP5 / 'analysis/STORAGE_AGGREGATE.csv'), 'rows': agg},
                                    'per_deployment_prediction_rule': 'predicted_bytes_step5(dep, Sk) = rf3_aggregate_physical_bytes(dep, S0, Step 5 du -sb) x factor(Sk)'},
              'config': json.loads((STEP6 / 'config/calibration_config.json').read_text()),
              'code_sha256': code_hashes(),
              'equivalence_evidence': {'file': 'correctness/LOADER_EQUIVALENCE.json',
                                       'sha256': sha(STEP6 / 'correctness/LOADER_EQUIVALENCE.json') if (STEP6 / 'correctness/LOADER_EQUIVALENCE.json').exists() else None},
              'no_latency_benchmark': True}
    if first and (first['references'] != refs or first['step5_predictions'] != frozen['step5_predictions']):
        raise SystemExit('amendment would change frozen references or predictions')
    if first:
        frozen['status'] = 'FROZEN_AMENDMENT'; frozen['first_freeze_utc'] = first['created_utc']
        frozen['results_before_this_freeze'] = sorted(str(p.relative_to(STEP6)) for p in prior)
        frozen['superseded'] = [str(p.relative_to(STEP6)) for p in sup]
    if not all(r['verified_in_manifest'] for r in refs.values()):
        raise SystemExit('reference identity not found in its manifest')
    out.write_text(json.dumps(frozen, indent=2, sort_keys=True) + '\n')
    print('STEP 6 CALIBRATION FROZEN')


if __name__ == '__main__':
    main()
