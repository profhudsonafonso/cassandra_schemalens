"""B2: freeze TPCX-DL-1.0 (PROTOCOL_TPCX_DL_FREEZE.json + sha256) and build the TPCx code bundle for machine D.

    python -B freeze_bundle.py freeze   # after calibrate_r5.py (reads calibration/R3_DECISION.json)
    python -B freeze_bundle.py bundle   # tpcx_dl_bundle_<date>.tar + SHA256SUMS in outbound/
"""
from __future__ import annotations

import hashlib
import io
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
CODE = sorted([p for p in HERE.glob('*.py')] + [p for p in (HERE / 'tests').glob('*.py')])


def sha(p):
    return D.sha256_file(p)


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':')).encode()


def freeze():
    r3 = json.loads((STEP / 'calibration/R3_DECISION.json').read_text())
    reps = r3['decision']['R3_repetitions']
    env = json.loads((STEP / 'env/ENV_FINGERPRINT_B.json').read_text())
    fz = {
        'protocol_version': D.PROTOCOL_VERSION, 'benchmark': 'TPCx-IoT research adaptation (frozen V2 harness)', 'frozen_on_machine': 'B',
        'created_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'variants': {'H1': 'h_119222012d4e', 'H2': 'h_3f1449e05468', 'S1_internal_winner': 'h_bdd6bbdce69f', 'baseline': 'b_tpcx_logical_raw',
                     'H1-AA': 'h_119222012d4e_aa', 'baseline-AA': 'b_tpcx_logical_raw_aa', 'order_source': 'PREREGISTRATION_TPCX_V1.json order',
                     'ranked_candidates': ['h_119222012d4e', 'h_3f1449e05468', 'h_bdd6bbdce69f', 'b_tpcx_logical_raw'], 'aa_role': 'noise floor only'},
        'workload': {'frozen': 'tpcx_v1/common_paths.py WORKLOAD with stations of the scale (run7 STATIONS)', 'stations': ES.STATIONS,
                     'sensors': 3, 'seed_steps': 130, 'bench_steps': 500, 'read_operations': 120, 'read_threads': 2, 'tick_ms': 1000,
                     'pad_bytes': 900, 'warmup_reads': 10, 'schedule_sha256': json.loads((STEP / 'runs/S1_campaign/CAMPAIGN_STATE.json').read_text())['schedule_sha256'],
                     'correctness_mode': 'frozen smoke (40 bench steps, 12 reads, 2 warm-ups), 1 rep, all variants, before each campaign'},
        'seeds': {'measurement_seed_base': 20261125, 'order_rule': 'Random(seed+pair).shuffle(labels); reversed on even reps (frozen measure.py)',
                  'bootstrap_seed': 20261124},
        'deadline': {'read_logical_deadline_s': 10.0, 'scope': 'whole QueryPlan: bind, every CQL request, every page, row materialisation, frozen merge',
                     'clock': 'time.perf_counter_ns (monotonic)', 'per_request_driver_timeout': 'remaining budget', 'no_new_work_after_deadline': True,
                     'drain': 'outside logical latency, recorded', 'ingestion_limited': False,
                     'server_timeouts_unchanged': {'read_request_timeout': '5000ms', 'range_request_timeout': '10000ms', 'request_timeout': '10000ms'},
                     'warmup_reads': 'deadline-bounded'},
        'repetitions': reps, 'R3': r3['decision'],
        'statuses': list(D.STATUSES),
        'metrics': {'QCR': '100*completed_correct/N', 'TR': '100*timeout/N', 'error_rate': True, 'incorrect_rate': True,
                    'CML': 'mean(min(t,T)) over completed_correct+timeout; error/incorrect/infra excluded and reported separately',
                    'quantiles': 'p50/p95/p99 nearest-rank of capped values, flagged censored when >= T', 'ingestion': 'events/s of the full planned workload'},
        'R4_ranking': 'QCR desc, then CML asc (new empirical rule under budget, declared before S2; not the original ranking)',
        'failure_rules': {'incorrect_answer': 'P2 stop', 'timeout': 'result (R6), never retried', 'error': 'recorded, not imputed',
                          'window_invalid': 'discarded and repeated, max 3 attempts, else FAILED_INFRASTRUCTURE',
                          'seed_or_restore_identity_failure': 'abort', 'audit_failure': 'abort (P2)'},
        'maintenance_rule_D4': {'allowed_and_recorded': 'flush and compaction of the measured keyspace (and system keyspaces)',
                                'blocked': ['compaction of any other non-system keyspace', 'swap.current > 0', 'new OOM event', 'JVM pause > 5 s',
                                            'node not UN', 'other campaign containers running', 'sampling error'],
                                'telemetry': ['compactions count/bytes', 'flushes count/bytes', 'pending tasks', 'SSTables', 'CPU s', 'memory peak',
                                              'I/O bytes', 'GC pauses']},
        'deviations': {'D1': 'logical deadline 10 s', 'D2': '6 variants (no global regret)', 'D4': 'maintenance of measured keyspace allowed + recorded',
                       'D5': 'outbox written in batches (identical Cassandra mutations; ingestion ev/s not comparable with Step 7)',
                       'D6': 'seed state restored from a per-variant snapshot (hash), nodetool import --copy-data', 'D7': 'DROP of completed run keyspaces after hash and audit',
                       'D11': 'S2/S3 on replica machines B/D with calibration S0/S1', 'D12': 'inference at repetition level',
                       'not_applicable_to_TPCx': {'D3': 'TSBS rounds', 'D8': 'TSBS oracle', 'D9': 'TSBS warm-up', 'D10': 'TSBS cohort'}},
        'deviation_ids': D.DEVIATION_IDS,
        'order': 'per repetition: cold restart of 3 nodes, then the 6 variants in the counterbalanced order; seed snapshots built once per scale',
        'topology': {'class': 'SINGLE_HOST_MULTI_CONTAINER', 'nodes': 3, 'rf': 'NTS dc1:3', 'consistency': 'LOCAL_QUORUM',
                     'cpusets': ['0-3', '4-7', '12-15'], 'client_cpus': [8, 9, 10, 11], 'monitor_cpus': [22, 23], 'memory': '6g, memory-swap 6g (swap.max=0)', 'heap': '2G/400M'},
        'versions': {'cassandra': env['cassandra_release_version'], 'image_digest': env['image']['ref'], 'node_java': env['node_java'],
                     'python': env['python']['version'], 'cassandra_driver': env['python']['cassandra_driver'], 'repo_head': env['repo_head']},
        'code_sha256': {str(p.relative_to(STEP)): sha(p) for p in CODE},
        'calibration_reference': 'calibration/CALIBRATION_R5.json (machine B S0/S1 vs machine A Step 7)'}
    body = canonical(fz)
    (STEP / 'PROTOCOL_TPCX_DL_FREEZE.json').write_text(json.dumps(fz, indent=1, sort_keys=True) + '\n')
    h = hashlib.sha256(body).hexdigest()
    (STEP / 'PROTOCOL_TPCX_DL_FREEZE.sha256').write_text(f'{h}  canonical(PROTOCOL_TPCX_DL_FREEZE.json, sort_keys, compact)\n')
    print('FREEZE', h, 'reps', reps)
    return h


def verify_freeze():
    fz = json.loads((STEP / 'PROTOCOL_TPCX_DL_FREEZE.json').read_text())
    h = hashlib.sha256(canonical(fz)).hexdigest()
    assert (STEP / 'PROTOCOL_TPCX_DL_FREEZE.sha256').read_text().split()[0] == h
    bad = {k: v for k, v in fz['code_sha256'].items() if sha(STEP / k) != v}
    assert not bad, f'code changed after freeze: {bad}'
    return h


def bundle():
    h = verify_freeze()
    date = datetime.now(timezone.utc).strftime('%Y%m%d')
    out = STEP / 'outbound'; out.mkdir(exist_ok=True)
    name = f'tpcx_dl_bundle_{date}'
    stage = out / name
    if stage.exists():
        shutil.rmtree(stage)
    (stage / 'code').mkdir(parents=True)
    for p in CODE:
        dst = stage / 'code' / p.relative_to(HERE); dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(p, dst)
    shutil.copy2(STEP / 'harness/chain_B2.sh', stage / 'code/chain_B2_example.sh')
    for f in ('PROTOCOL_TPCX_DL_FREEZE.json', 'PROTOCOL_TPCX_DL_FREEZE.sha256'):
        shutil.copy2(STEP / f, stage / f)
    (stage / 'results_machine_B').mkdir()
    for sc in ('S0', 'S1'):
        for kind in ('correctness', 'campaign'):
            src = STEP / 'runs' / f'{sc}_{kind}'; dst = stage / 'results_machine_B' / f'{sc}_{kind}'; dst.mkdir()
            for f in ('CAMPAIGN_STATE.json', 'RAW_RECORDS_tpcx_dl.csv', 'DISCARDED_RECORDS_tpcx_dl.csv', 'INTERRUPTIONS.json', 'events.jsonl'):
                if (src / f).exists():
                    shutil.copy2(src / f, dst / f)
    shutil.copytree(STEP / 'calibration', stage / 'results_machine_B/calibration')
    shutil.copy2(STEP / 'env/ENV_FINGERPRINT_B.json', stage / 'ENV_FINGERPRINT_B.json')
    shutil.copy2(STEP / 'env/ENV_PARITY_REPORT.md', stage / 'ENV_PARITY_REPORT_B.md')
    (stage / 'INSTRUCTIONS_D.md').write_text(INSTRUCTIONS.format(h=h))
    sums = subprocess.run(['bash', '-c', f'cd {stage} && find . -type f ! -name SHA256SUMS | LC_ALL=C sort | xargs sha256sum'], capture_output=True, text=True, check=True).stdout
    (stage / 'SHA256SUMS').write_text(sums)
    tar = out / f'{name}.tar'
    with tarfile.open(tar, 'w') as t:
        t.add(stage, arcname=name)
    print('BUNDLE', tar, D.sha256_file(tar))
    return tar


INSTRUCTIONS = """# Pacote de código TPCx (TPCX-DL-1.0) — instruções para a máquina D

1. Confira `sha256sum -c SHA256SUMS` dentro da pasta extraída.
2. Copie `code/` SEM ALTERAÇÕES para `<BASE>/cassandra_schemalens/scales_benchmarks/tsdb/step10_tpcx_S3_hostD/harness/tpcx_dl/`
   (a pasta de saída é derivada da localização do código). Os valores da máquina vêm do ambiente:
   `export TPCXDL_MACHINE_ID=D TPCXDL_INBOX=/home/hudson/schemalens/inbox`. O freeze lista o sha256 de cada arquivo:
   `python -B freeze_bundle.py verify` falha se algum arquivo mudar (o verify procura o freeze na pasta step10 de D).
3. Testes: `python -B -m pytest -q -p no:cacheprovider tests/test_unit_dl.py` (offline, 16) e
   `python -B tests/test_integration_d6_d7.py` (cluster vivo). Falha -> P2.
4. Confirme o hash do freeze: sha256 do JSON canônico (`json.dumps(sort_keys=True, separators=(',',':'))`) = `{h}`.
5. Calibração R5: rode S0 e S1 (`--mode correctness` e depois `--mode campaign --reps <freeze.repetitions>`) e compare com
   `results_machine_B/` (`calibrate_r5.py` aceita qualquer pasta de execuções).
6. S3: `--scale S3 --mode correctness`, depois `--scale S3 --mode campaign --reps <freeze.repetitions>`.
"""

if __name__ == '__main__':
    {'freeze': freeze, 'bundle': bundle, 'verify': verify_freeze}[sys.argv[1]]()
