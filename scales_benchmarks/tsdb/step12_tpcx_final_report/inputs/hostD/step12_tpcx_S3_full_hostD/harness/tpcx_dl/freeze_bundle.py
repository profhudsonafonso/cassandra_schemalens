"""Step 12 B0: freeze TPCX-DL-1.1 (PROTOCOL_TPCX_DL_1_1_FREEZE.json + .sha256) and the code bundle for machine D.

    python -B freeze_bundle.py freeze   # writes the freeze in the step folder
    python -B freeze_bundle.py bundle   # outbound/tpcx_dl_1_1_code_bundle_<date>.tar (code + freeze + SHA256SUMS + instructions)
    python -B freeze_bundle.py verify   # freeze hash + every code file hash (fails if any frozen file changed)

TPCX-DL-1.1 = TPCX-DL-1.0 + D2* (complete universe) + D13 (reuse of Step 10 measurements, anchors re-measured, rule R7);
rules R7, R9, R10 (prompts_universo_completo_v7.md Section 5). Everything else unchanged from the 1.0 freeze
(step10_tpcx_S2_hostB/PROTOCOL_TPCX_DL_FREEZE.json, sha256 3fcbc922...).
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import env_setup as ES  # noqa: E402
import dl_core as D  # noqa: E402

HERE = Path(__file__).resolve().parent
STEP = ES.STEPDIR
NAME = 'PROTOCOL_TPCX_DL_1_1_FREEZE.json'
CODE = sorted([p for p in HERE.glob('*.py')] + [p for p in (HERE / 'tests').glob('*.py')])
FREEZE_1_0 = {'path': 'scales_benchmarks/tsdb/step10_tpcx_S2_hostB/PROTOCOL_TPCX_DL_FREEZE.json',
              'sha256': '3fcbc92245c799db48d36a2c21683ac59d336540c87ac6fe3b87e0332aa07d19'}
UNIVERSE = [  # PREREGISTRATION_TPCX_V1.json order (Step 7 freeze); kind / Step 7 HBench / analytic rank
    ('h_119222012d4e', 'viable', True, 1), ('h_3f1449e05468', 'viable', True, 4), ('h_6745757bf865', 'viable', False, None),
    ('h_aba788b8e7b7', 'viable', False, None), ('h_977291c72920', 'viable', False, None), ('h_6276d5b68197', 'viable', False, None),
    ('h_bdd6bbdce69f', 'viable', False, None), ('h_b4bea9150d2e', 'viable', False, None), ('h_a9983e2318a9', 'viable', False, None),
    ('b_tpcx_logical_raw', 'external_reference', False, None), ('h_119222012d4e_aa', 'aa_replica', False, None),
    ('b_tpcx_logical_raw_aa', 'aa_replica', False, None)]
STEP10 = ['h_119222012d4e', 'h_3f1449e05468', 'h_bdd6bbdce69f', 'b_tpcx_logical_raw', 'h_119222012d4e_aa', 'b_tpcx_logical_raw_aa']
R7_REFERENCE = {   # Step 10 values (same machine, same scale, TPCX-DL-1.0): pooled CML (ms) and the cell A/A floor
    'S2': {'machine': 'B', 'source': 'step10_tpcx_S2_hostB/analysis/SUMMARY_BY_SCALE_VARIANT.csv + AA_FLOOR.csv',
           'CML_ms': {'h_3f1449e05468': 28.518, 'b_tpcx_logical_raw': 26.942}, 'aa_floor_pct': 2.3756},
    'S3': {'machine': 'D', 'source': 'step10_tpcx_S3_hostD/analysis/tables/T1_METRICS_BY_SCALE_VARIANT.csv + ANALYSIS_D4.json',
           'CML_ms': {'h_3f1449e05468': 68.736289115, 'b_tpcx_logical_raw': 66.849351333}, 'aa_floor_pct': 1.8513}}


def sha(p):
    return D.sha256_file(p)


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':')).encode()


def freeze():
    for sc, r in R7_REFERENCE.items():
        r['threshold_pct'] = max(r['aa_floor_pct'], 3.0)
    fz = {
        'protocol_version': D.PROTOCOL_VERSION, 'deviation_ids': D.DEVIATION_IDS, 'frozen_on_machine': 'B',
        'created_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'based_on': {'TPCX-DL-1.0': FREEZE_1_0, 'unchanged_from_1_0': ['workload', 'seeds and order rule', 'deadline 10 s and its scope',
                     'statuses and metrics', 'R4 ranking', 'failure rules', 'D4 maintenance rule', 'D5', 'D6', 'D7', 'topology', 'versions']},
        'universe': {'source': 'tpcx_iot/v2_protocolo_v1/PREREGISTRATION_TPCX_V1.json (Step 7 freeze), 12 variants per scale',
                     'variants': [{'label': l, 'kind': k, 'in_hbench_step7': hb, 'hbench_analytic_rank': rk,
                                   'measured_step10': {'S2_machine_B': l in STEP10, 'S3_machine_D': l in STEP10},
                                   'measured_step12': l in ES.VARIANTS} for l, k, hb, rk in UNIVERSE],
                     'viable_universe_for_global_metrics': [l for l, k, _, _ in UNIVERSE if k == 'viable'],
                     'hbench': ['h_119222012d4e', 'h_3f1449e05468'], 'hbench_analytic_rank1': 'h_119222012d4e',
                     'external_reference': 'b_tpcx_logical_raw (reported, not part of the 9-deployment universe)',
                     'aa_replicas': 'noise floor only'},
        'campaign': {'variants': ES.VARIANTS, 'new': [l for l in ES.VARIANTS if l not in ES.ANCHORS], 'anchors': ES.ANCHORS,
                     'scales': {'S2': 'machine B', 'S3': 'machine D'}, 'repetitions': 5, 'read_logical_deadline_s': 10.0,
                     'order': 'per repetition: cold restart of the 3 nodes, then the 8 variants in the frozen counterbalanced order '
                              '(Random(20261125+pair).shuffle; reversed on even reps)',
                     'correctness': 'frozen smoke (40 bench steps, 12 reads, 2 warm-ups), 1 rep, all 8 variants, before the campaign',
                     'P3_ceiling_hours': {'S2': 36, 'S3': 60}, 'P3_rule': 'after repetition 1: elapsed + (reps-1) x repetition-1 wall time > ceiling -> stop'},
        'workload': {'frozen': 'unchanged from TPCX-DL-1.0', 'stations': ES.STATIONS, 'sensors': 3, 'seed_steps': 130, 'bench_steps': 500,
                     'read_operations': 120, 'read_threads': 2, 'warmup_reads': 10,
                     'schedule_sha256': '0d0ab9404d42d943160dd0cea44cd81473e079e8e442e78546f347cc3f11328e'},
        'R7': {'anchors': ES.ANCHORS, 'statistic': 'ratio of pooled CML (new anchor / Step 10 same machine and scale)',
               'pass': '|ratio - 1| <= max(Step 10 cell A/A floor, 3%) for each anchor', 'reference': R7_REFERENCE,
               'both_pass': 'reuse the Step 10 measurements of h_119222012d4e, h_bdd6bbdce69f, h_119222012d4e_aa, b_tpcx_logical_raw_aa',
               'any_fails': 'automatically re-measure (same protocol, 5 reps) every reused variant of that scale, without stopping; record it',
               'anchor_values_in_universe': 'primary: the Step 12 measurement (same campaign as the new variants); sensitivity: Step 10 values'},
        'R9': {'best': 'R4 order (max QCR, then min CML) over the 9 viable deployments',
               'regret': 'CML(best HBench member by R4) / CML(best of the universe) - 1; report the QCR difference when QCRs differ',
               'Ibest_strict': 'measured best (point estimate) is in HBench', 'Ibest_AA': 'some HBench member is in the tie set of the best',
               'Inear': 'some HBench member within 5% of the best CML', 'rank1_tied': 'HBench analytic rank 1 (h_119222012d4e) is in the tie set',
               'top3': 'some HBench member among the 3 best by R4',
               'tie': 'per-repetition criterion: the 95% t interval of the CML ratio against the best contains 1 '
                      '(paired by repetition index within one campaign; Welch t on ln run-CML when the two variants come from different campaigns)'},
        'R10': {'objectives': {'read': 'pooled CML (ms)', 'storage': 'live bytes of the measured keyspace (nodetool tablestats, one node; RF3 full replicas)',
                               'write': 'ingest_seconds (mean of 5 repetitions)'},
                'strict': 'Pareto set over the 9 viable deployments, all objectives minimised, strict dominance',
                'tolerance': 'a eps-dominates b iff a_o <= b_o(1+eps_o) for all o and a_o(1+eps_o) < b_o for some o',
                'eps': {'read': 'A/A floor of the cell (Step 10 construction)', 'storage': 0.02,
                        'write': 'p95 across variants of the coefficient of variation of ingest_seconds over 5 repetitions (Step 8 TPCx rule)'},
                'retention': '|HBench in Pareto| / |Pareto|'},
        'R6': 'never impute latency; never change the deadline after seeing results',
        'deviations': {'D1': 'logical deadline 10 s (unchanged)', 'D2*': 'complete universe; D2 no longer applies',
                       'D4': 'unchanged', 'D5': 'unchanged', 'D6': 'unchanged', 'D7': 'unchanged', 'D11': 'S2 on B, S3 on D (unchanged)',
                       'D12': 'unchanged', 'D13': 'reuse of Step 10 variants (same machine, scale, protocol) with 2 anchors re-measured (R7)',
                       'not_applicable_to_TPCx': ['D3', 'D8', 'D9', 'D10', 'D14', 'D15', 'D16', 'D17']},
        'record_columns': ['protocol_version', 'machine_id', 'cohort_scope', 'deviation_ids', 'source_campaign'],
        'code_changes_vs_1_0': ['dl_core: version labels', 'env_setup: 8-variant list + anchors', 'run_tpcx_dl: 8 variants, source_campaign column, P3 check after rep 1',
                                'maintenance: rule label', 'tests: new variants added (28 unit + live D6/D7 on the 8 variants, PASS on B)',
                                'freeze_bundle: 1.1 freeze', 'calibrate_r5 removed (Step 10 B2 only)'],
        'code_sha256': {str(p.relative_to(HERE)): sha(p) for p in CODE},
    }
    (STEP / NAME).write_text(json.dumps(fz, indent=1, sort_keys=True) + '\n')
    h = hashlib.sha256(canonical(fz)).hexdigest()
    (STEP / (NAME.replace('.json', '.sha256'))).write_text(f'{h}  canonical({NAME}, sort_keys, compact)\n')
    print('FREEZE', h)
    return h


def verify_freeze(step=STEP):
    fz = json.loads((step / NAME).read_text())
    h = hashlib.sha256(canonical(fz)).hexdigest()
    assert (step / NAME.replace('.json', '.sha256')).read_text().split()[0] == h, 'freeze hash mismatch'
    bad = {k: v for k, v in fz['code_sha256'].items() if sha(HERE / k) != v}
    assert not bad, f'code changed after freeze: {bad}'
    print('VERIFY_OK', h)
    return h


INSTRUCTIONS = """# Código TPCX-DL-1.1 — instruções para a máquina D (Step 12, TPCx S3 completo)

1. `sha256sum -c SHA256SUMS` dentro da pasta extraída.
2. Confira o freeze: sha256 do JSON canônico (`json.dumps(obj, sort_keys=True, separators=(',', ':'))`) de
   `PROTOCOL_TPCX_DL_1_1_FREEZE.json` = `{h}` (o mesmo valor do arquivo `.sha256` e do `.READY` na INBOX).
3. Copie `code/` SEM ALTERAÇÕES para `<BASE>/cassandra_schemalens/scales_benchmarks/tsdb/step12_tpcx_S3_full_hostD/harness/tpcx_dl/`
   e o freeze (`.json` e `.sha256`) para `step12_tpcx_S3_full_hostD/`. A pasta de saída é derivada da localização do código.
   Valores da máquina pelo ambiente: `export TPCXDL_MACHINE_ID=D TPCXDL_INBOX=/home/hudson/schemalens/inbox`.
   `python -B freeze_bundle.py verify` falha se algum arquivo mudar.
4. Testes: `python -B -m pytest -q -p no:cacheprovider tests/test_unit_dl.py` (offline, 28) e
   `python -B tests/test_integration_d6_d7.py` (cluster vivo, 8 variantes). Falha -> P2.
5. S3: `--scale S3 --mode correctness`, depois `--scale S3 --mode campaign --reps 5 --p3-hours 60 --freeze <caminho absoluto>`.
   R7 (âncoras H2 e baseline contra o Step 10 de D): referência e limite no freeze (`R7.reference.S3`).
"""


def bundle():
    h = verify_freeze()
    date = datetime.now(timezone.utc).strftime('%Y%m%d')
    out = STEP / 'outbound'; out.mkdir(exist_ok=True)
    name = f'tpcx_dl_1_1_code_bundle_{date}'; stage = out / name
    if stage.exists():
        shutil.rmtree(stage)
    for p in CODE:
        dst = stage / 'code' / p.relative_to(HERE); dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(p, dst)
    for f in (NAME, NAME.replace('.json', '.sha256')):
        shutil.copy2(STEP / f, stage / f)
    (stage / 'INSTRUCTIONS_D.md').write_text(INSTRUCTIONS.format(h=h))
    sums = subprocess.run(['bash', '-c', f'cd {stage} && find . -type f ! -name SHA256SUMS | LC_ALL=C sort | xargs sha256sum'],
                          capture_output=True, text=True, check=True).stdout
    (stage / 'SHA256SUMS').write_text(sums)
    tar = out / f'{name}.tar'
    with tarfile.open(tar, 'w') as t:
        t.add(stage, arcname=name)
    print('BUNDLE', tar, D.sha256_file(tar))
    return tar


if __name__ == '__main__':
    {'freeze': freeze, 'bundle': bundle, 'verify': verify_freeze}[sys.argv[1]]()
