"""Step 5C correctness gate on the live RF3 cluster (no Step 4 result is copied as RF3 evidence).

    python correctness5.py gate
Inputs (produced by run5.py --mode correctness):
  iot_run/iot_correctness_rows.csv   229 instances x 6 deployments vs source oracle (INTERNAL; upstream IoTDB BLOCKED)
  tpcx_smoke/                        frozen V2 harness smoke on RF3: oracle on every read + material audit of every table
  tsbs_live/                         harness oracle pre-check of every (variant, instance) on S0-NESTED loaded at RF3
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEP5 = HERE.parent
REPO = STEP5.parents[2]
STEP4 = REPO / 'scales_benchmarks/tsdb/step04_single_node'
FIELDS = ['benchmark', 'dataset', 'deployment', 'v3_deployment_id', 'query_class', 'instance_id', 'expected_result_hash',
          'actual_result_hash', 'expected_rows', 'actual_rows', 'plan_id', 'semantic_validation_status', 'correctness_verdict', 'error', 'note']


def rcsv(p):
    with Path(p).open() as f:
        return list(csv.DictReader(f))


def gate():
    rows = []
    iot = rcsv(HERE / 'iot_run/iot_correctness_rows.csv')
    for r in iot:
        r['dataset'] = 'S0 (RF3 cluster)'
    rows += iot
    tm = json.loads((HERE / 'tpcx_smoke/manifest.json').read_text())
    treads = rcsv(HERE / 'tpcx_smoke/raw_reads.csv')
    for r in treads:
        rows.append({'benchmark': 'tpcx', 'dataset': 'S0 (RF3 cluster, smoke workload: 40 bench steps, 12 reads)', 'deployment': r['variant'],
                     'query_class': 'Q_READ_2_WINDOWS', 'instance_id': f"read_{r['query_index']}_step{r['watermark_step']}",
                     'actual_rows': r['result_rows'], 'semantic_validation_status': 'INDEPENDENT_ORACLE (live comparison by the harness)',
                     'correctness_verdict': 'PASS' if r['oracle_ok'] == 'True' else 'FAIL', 'note': f"completed_during_ingestion={r['completed_during_ingestion']}"})
    audits = {r['variant']: r['audit_status'] for r in tm['runs']}
    sm = json.loads((HERE / 'tsbs_live/manifest.json').read_text()) if (HERE / 'tsbs_live/manifest.json').exists() else {}
    sreg = json.loads((HERE / 'tsbs_live_HARNESS_REGISTRATION.json').read_text()) if (HERE / 'tsbs_live_HARNESS_REGISTRATION.json').exists() else {}
    for v in sreg.get('variants', []):
        rows.append({'benchmark': 'tsbs', 'dataset': 'S0-NESTED (RF3 cluster)', 'deployment': v['label'], 'v3_deployment_id': v.get('v3_deployment_id'),
                     'query_class': 'all 16 templates x 2 cohorts', 'instance_id': '96 instance keys',
                     'semantic_validation_status': 'INDEPENDENT_ORACLE recomputed on S0-NESTED; harness pre-check raises on any mismatch',
                     'correctness_verdict': 'PASS' if sm.get('status') == 'COMPLETE' else 'NOT_RUN_OR_FAILED'})
    with (HERE / 'QUERY_CORRECTNESS.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction='ignore'); w.writeheader(); w.writerows(rows)
    g = {
        'iot': {'checked': len(iot), 'failures': sum(r['correctness_verdict'] != 'PASS' for r in iot),
                'gate': 'PASS' if len(iot) == 229 * 6 and all(r['correctness_verdict'] == 'PASS' for r in iot) else 'FAIL',
                'scope': 'live RF3 Cassandra vs INTERNAL source oracle; upstream IoTDB validation BLOCKED (accepted in Step 4)'},
        'tpcx': {'checked_reads': len(treads), 'variants': sorted(audits), 'material_audit': audits,
                 'gate': 'PASS' if tm.get('status') == 'COMPLETE' and all(r['oracle_ok'] == 'True' for r in treads) and len(audits) == 12
                 and all(a.startswith('PASS') for a in audits.values()) else 'FAIL',
                 'scope': 'frozen V2 smoke workload on RF3: every read vs independent oracle while ingesting; every physical table audited '
                          '(maintenance/visibility contract); watermark advances only after the step writes return at LOCAL_QUORUM'},
        'tsbs': {'variants': len(sreg.get('variants', [])), 'instances': 96, 'precheck_complete': sm.get('status') == 'COMPLETE',
                 'flush_gate_passed': all(r.get('flush_gate', {}).get('passed') for r in sm.get('repetitions', [])) if sm else False,
                 'gate': 'PASS' if sm.get('status') == 'COMPLETE' and len(sreg.get('variants', [])) == 26 else 'FAIL',
                 'scope': 'every (variant, instance) answered from RF3 cluster equals the independent oracle on S0-NESTED (harness pre-check); '
                          'Step 4 offline route-guard validation (TS5/TS6 only on aligned instances) applies unchanged'},
        'created_utc': __import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat(),
        'policy': 'only PASS benchmarks may enter 5D; every timed response is again checked by the harness'}
    (HERE / 'CORRECTNESS_GATE.json').write_text(json.dumps(g, indent=2, sort_keys=True) + '\n')
    up = json.loads((STEP4 / 'correctness/UPSTREAM_FIDELITY_STATUS.json').read_text())
    up['step5_note'] = 'unchanged in Step 5; iot remains BLOCKED_UPSTREAM_SEMANTIC_VALIDATION'
    (HERE / 'UPSTREAM_FIDELITY_STATUS.json').write_text(json.dumps(up, indent=2) + '\n')
    (HERE / 'ORACLE_COMPARISON.json').write_text(json.dumps({b: {k: v for k, v in g[b].items() if k != 'material_audit'} for b in ('iot', 'tpcx', 'tsbs')},
                                                            indent=2) + '\n')
    print('GATE', {b: g[b]['gate'] for b in ('iot', 'tpcx', 'tsbs')})


if __name__ == '__main__':
    gate()
