"""FASE A3 - PROTOCOL_TSBS_DL_FREEZE.json (TSBS-DL-1.0), written once before any S2 measurement; never overwritten.

    python freeze10.py      -> PROTOCOL_TSBS_DL_FREEZE.json + PROTOCOL_TSBS_DL_FREEZE.json.sha256
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
S10 = HERE.parent
sys.path.insert(0, str(HERE))
import lib10 as L  # noqa: E402

REPO = L.REPO
OUT = S10 / 'PROTOCOL_TSBS_DL_FREEZE.json'
DEVS = {
    'D1': 'Deadline lógico por consulta (QueryPlan inteiro), censura, QCR/TR/CML e quantis limitados',
    'D2': 'Subconjunto de 8 variantes TSBS (sem regret global)',
    'D3': 'Rodadas: 6 em S2 e 3 em S3 (R2 não atingido; redução mantida e limitação declarada)',
    'D4': '(TPCx) compactação e flush da keyspace medida permitidos e registrados — não se aplica ao TSBS',
    'D5': '(TPCx) outbox em lotes — não se aplica ao TSBS',
    'D6': '(TPCx) estado semente por snapshot — não se aplica ao TSBS',
    'D7': '(TPCx) DROP de keyspaces de execuções novas — não se aplica ao TSBS',
    'D8': 'Oráculo em lotes pré-calculado por consulta e conferência pós-janela de todas as respostas (sem pré-checagem por variante)',
    'D9': 'Aquecimento de 1 rodada, sujeito ao deadline',
    'D10': 'TSBS S3 só na coorte natural (alinhada em S0–S2)',
    'D11': 'S2 (máquina A) e S3 (máquina C) em máquinas diferentes, réplicas com mesma imagem/configuração, calibração em S1',
    'D12': 'Inferência principal no nível da repetição',
}


def main():
    if OUT.exists():
        raise SystemExit('freeze exists (never overwritten)')
    dec = L.jload(S10 / 'DECISIONS.json')['decisions']; d = {x['id']: x for x in dec}
    pilot = L.jload(S10 / 'runs/pilot_S1/analysis/ANALYSIS.json')
    r1p = pilot['pilot']['R1_on_pilot']
    deadline = 60.0 if (r1p['S2']['condition_met'] or r1p['S3']['condition_met']) else 30.0
    v3 = json.loads((REPO / 'tsbs/v3_unified/PREREGISTRATION_V3.json').read_text())
    sys.path.insert(0, str(HERE)); import run10 as R
    code = {str(p.relative_to(S10)): L.sha(p) for p in sorted((S10 / 'code').glob('*.py'))}
    tests = {str(p.relative_to(S10)): L.sha(p) for p in sorted((S10 / 'tests').glob('*.py'))}
    s7 = json.loads((L.TS / 'step07_performance/manifests/PROTOCOL_FREEZE.json').read_text())
    fz = {
        'protocol_version': 'TSBS-DL-1.0', 'created_utc': L.now(), 'machine_of_freeze': 'A', 'status': 'FROZEN_BEFORE_S2',
        'variants': {a: {'label': l, 'kind': next(v['kind'] for v in v3['variants'] if v['label'] == l)} for a, l in R.ALIASES.items()},
        'variant_roles': {'ranked': ['H1', 'H2', 'H3', 'H4', 'H5', 'Raw', 'B'], 'aa_control': 'H1-AA (noise only, never ranked)'},
        'workload': {'templates': 16, 'instances_file': 'tsbs/v2_protocolo_v1/data/query_instances.json',
                     'instances_sha256': L.sha(REPO / 'tsbs/v2_protocolo_v1/data/query_instances.json'),
                     'binding': 'full-roster instances re-bound to the host inventory of the scale (step04 tsbs_instances.bind_instances)',
                     'interval_s': R.INTERVAL_S, 'class_weights': 'uniform over the 16 templates of a cohort (original decision metric)',
                     'cohorts_by_scale': {'S1_pilot': ['natural', 'aligned'], 'S2': ['natural', 'aligned'], 'S3': ['natural']},
                     'datasets': {s: {'path': str(p.relative_to(REPO))} for s, p in R.DATA.items()}},
        'schedule': {'seed_base': R.SEED_BASE, 'rng': 'random.Random(seed_base + 1000*rep + attempt)',
                     'rounds': {'S1_pilot': 6, 'S2': 6, 'S3': 3}, 'warmup_rounds': 1, 'repetitions': 5,
                     'order': 'per round: class order shuffled; per class: variant order shuffled, reversed on even rounds (frozen Step 4/5/7 schedule); '
                              'instance (round-1) mod 3; warm-up: classes in sorted order, instance 0, variants in alias order',
                     'cold_restart_per_repetition': True, 'flush_gate': True},
        'deadline': {'seconds': deadline, 'rule': 'R1', 'scope': 'whole QueryPlan: binding, every statement, every page, driver retries, client processing',
                     'clock': 'time.monotonic', 'driver_request_timeout': 'remaining logical budget (<= deadline)',
                     'server_timeouts': {'read_request_timeout': '5000ms', 'range_request_timeout': '10000ms', 'write_request_timeout': '2000ms',
                                         'request_timeout': '10000ms', 'source': 'cassandra.yaml of the nodes (capsule), unchanged, identical for every variant'},
                     'driver': {'version': '3.30.1', 'retry_policy': 'RetryPolicy (default)', 'speculative_execution': 'none', 'fetch_size': 5000,
                                'consistency': 'LOCAL_QUORUM', 'load_balancing': 'TokenAware(DCAware dc1)'},
                     'after_deadline': 'no new statement or page; outstanding work drained OFF the logical latency (client in-flight = 0, then ReadStage idle on the 3 nodes)',
                     'cpu_bound_overrun': 'client processing ending after the deadline -> timeout; overrun recorded, answer discarded'},
        'statuses': ['completed_correct', 'incorrect', 'timeout', 'error', 'infra_failure'],
        'metrics': {'QCR': '100*completed_correct/N', 'TR': '100*timeout/N', 'ER': '100*error/N', 'IR': '100*incorrect/N', 'INF': '100*infra_failure/N',
                    'CML': 'mean of min(t,T) over completed (correct or incorrect) and timeout; errors/infra carry no latency (never imputed)',
                    'quantiles': 'capped p50/p95/p99 (nearest rank); censored when >= T', 'inference': 'repetition level (D12): uniform metric per repetition; t interval (n=5); paired bootstrap over repetitions B=2000 seed 20261204; A/A floor = q95 |ln(H1/H1-AA)|',
                    'R4': 'QCR (uniform, 0.1 pp) descending, then CML ascending; new rule under budget, not the original ranking',
                    'scope': 'subset-relative metrics only; no global regret/Ibest/Inear/Pareto'},
        'oracle': {'kind': 'D8 batch oracle (code/oracle10.py), one streaming pass, bounded memory, AVG = sum/count',
                   'equivalence': {s: L.jload(S10 / f'manifests/ORACLE_EQUIVALENCE_{s}.json', {}).get('equivalent') for s in ('S0', 'S1', 'S2')},
                   'check': 'every completed response (warm-up included) compared after the window with frozen compare_values (rel 1e-9, abs 1e-8); partial answers are never successes; Cassandra answers never used as oracle'},
        'failure_rules': {'window_guard': s7['invalidation_rules_predeclared'], 'max_attempts_per_repetition': 3,
                          'invalid_window': 'discarded (kept in runs/<run>/discarded) and repeated', 'resume': 'per repetition (INTERRUPTIONS.json)',
                          'incorrect_answer': 'P2 stop (integrity)'},
        'topology': {'cluster_config': 'scales_benchmarks/tsdb/step05_cluster/config/cluster_config.json',
                     'cluster_config_sha256': L.sha(L.TS / 'step05_cluster/config/cluster_config.json'),
                     'image': 'cassandra@sha256:25f6a4d5c258fa7295cb4f4ccd7d94a21e565a1040ba1c205455fc11ff8041fc (4.1.12)',
                     'nodes': '3 containers, cpusets 0-3/4-7/12-15, 6 GiB, --memory-swap 6g (swap.max 0), heap 2G/400M, NTS dc1:3',
                     'client': 'one process, CPUs 8-11', 'monitor': 'CPUs 22-23 (monitor10 = monitor7 verbatim)'},
        'loading': {'loader': 'Step 6 bounded-memory loader (loader6) with the Step 7 loading policy (10 processes)', 'validation': 'exhaustive count + multiset digest (validate6)'},
        'versions': {'python': '3.12.3', 'cassandra_driver': '3.30.1', 'cassandra': '4.1.12'},
        'deviations': DEVS, 'deviation_ids_tsbs': 'D1;D2;D3;D8;D9;D10(S3);D11;D12',
        'decisions': {k: d[k] for k in ('R2', 'R1-PRELIM', 'D8-ORACLE', 'D1-TIMEOUTS') if k in d},
        'R1_confirmation_on_pilot': r1p, 'pilot': {'run': 'runs/pilot_S1', 'analysis_sha256': L.sha(S10 / 'runs/pilot_S1/analysis/ANALYSIS.json'),
                                                    'duration_projection': pilot['pilot']['duration_projection']},
        'code_sha256': code, 'tests_sha256': tests, 'pilot_code_sha256': L.jload(S10 / 'manifests/PILOT_CODE_SHA256.json'),
        'frozen_dependencies_sha256': s7['code_sha256'],
    }
    L.jdump(OUT, fz); h = L.sha(OUT); (S10 / 'PROTOCOL_TSBS_DL_FREEZE.json.sha256').write_text(f'{h}  PROTOCOL_TSBS_DL_FREEZE.json\n')
    print('FROZEN', h, 'deadline', deadline)


if __name__ == '__main__':
    main()
