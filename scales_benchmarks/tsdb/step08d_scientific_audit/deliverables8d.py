"""Step 8D final deliverables: PUBLICATION_CORRECTIONS.csv, REVISED_SCIENTIFIC_CLAIMS.csv, ARTIFACT_PROVENANCE.csv.

    python deliverables8d.py
Corrections and claims are curated statements; every numeric value cites the 8D artifact it comes from. ARTIFACT_PROVENANCE is
computed (sha256, producer, inputs, evidence class) for every file written by Step 8D.
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
N = {k: v.replace('\\%', '%').replace('\\,', '').replace('--', '-') for k, v in json.loads((HERE / 'publication/NUMBERS_8D.json').read_text()).items()}

CORR = [
    # id, kind, historical location, historical statement, corrected statement, evidence
    ('C01', 'VERIFIED_NUMERICAL_CORRECTION', 'step08 STEP08_REPORT.md section 8; prose8.json latency',
     'IoT: storage x 1000 / "storage grows 1,000-fold"',
     f"logical cardinality x1000 (design); measured allocated storage x{N['iot_alloc']} and live SSTable bytes x{N['iot_live']} (S0 dominated by per-SSTable/block overhead)",
     'scalability/SCALABILITY_DECOMPOSITION_REVISED.csv'),
    ('C02', 'CONFIRMED_CODE_DEFECT', 'step08 scalability_analysis/explain8.py; SCALABILITY_DECOMPOSITION.csv (TSBS rows)',
     'database_size_ratio_MEASURED_STEP6 = 10.0 for every TSBS template',
     f"10.0 is the logical host ratio; measured allocated storage ratio is {N['tsbs_alloc']} per deployment and not template-specific",
     'scalability/SCALABILITY_DECOMPOSITION_REVISED.csv'),
    ('C03', 'CONFIRMED_CODE_DEFECT', 'step08 explain8.py; SCALABILITY_DECOMPOSITION.csv',
     "query_work_ratio_cql_requests_MEASURED_STEP7 = 'x10 hosts' / 'fixed'",
     f"population ratio (definition) separated from measured CQL ratio: complete-roster templates CQL x{N['ts_full_cql']}, fixed-subset x{N['ts_fixed_cql']}",
     'scalability/SCALABILITY_DECOMPOSITION_REVISED.csv'),
    ('C04', 'CONFIRMED_CODE_DEFECT', 'step08 explain8.py (hi CQL `or 0`)', 'a missing CQL value at the upper scale would become 0',
     'no zero substitution; NA with missing_value_reason (no historical value was actually affected)', 'scalability/scal8d.py'),
    ('C05', 'VERIFIED_NUMERICAL_CORRECTION', 'step08 STEP08_REPORT.md section 3; prose8.json explain/conclusions',
     'per-station fan-out (4 -> 40 requests) explains the TPCx separation at S1',
     f"only {N['tpcx_n10']} per-series designs grow x10 in CQL per read (latency x{N['tpcx_lat10']}); the other {N['tpcx_n1']} keep CQL constant (latency x{N['tpcx_lat1']})",
     'scalability/SCALABILITY_DECOMPOSITION_REVISED.csv; preservation/TPCX_S1_CASE.csv'),
    ('C06', 'CLAIM_QUALIFICATION', 'step08 STEP08_REPORT.md Q1/Q2; prose8.json preservation',
     'regret <= 1.4% (HBench competitive)',
     f"that is EMPIRICAL HBench regret (best member chosen after measuring all); analytical rank-1 regret: TPCx {N['tpcx_r1_s0']} (S0) and {N['tpcx_r1_s1']} (S1), TSBS natural S0 {N['tsn_r1_s0']}",
     'preservation/ANALYTICAL_RANK1_REGRET.csv'),
    ('C07', 'CLAIM_QUALIFICATION', 'step08 STEP08_REPORT.md section 5', 'DStR = 1.00 in all pairs',
     'DStR counts unchanged Booleans, including criteria that are false at S0 and Sk (TPCx and TSBS natural rank-1 criteria); strict best inclusion is not one of its criteria',
     'preservation/PRESERVATION_COMPLEMENTARY.csv; preservation/METRIC_DEFINITIONS.md'),
    ('C08', 'CLAIM_QUALIFICATION', 'step08 preservation8.py / prose (kendall tau selector vs measured)', 'tau between selector score and measured metric',
     'tau of the balanced_structural_tiebreak COMPONENT over the whole viable space; the selector ranks only the analytical front; lexicographic variant added',
     'preservation/SELECTOR_ORDER_TAU.csv; preservation/SELECTOR_RANKING_PROVENANCE.md'),
    ('C09', 'CLAIM_QUALIFICATION', 'step08 NOISE_AWARE_DEFINITION.json / prose pareto', 'noise-aware rule predeclared',
     'recorded before the tolerance-aware diagnostic was computed but after the Step 7 measurements were known: retrospective diagnostic', 'pareto/PARETO_PROPERTIES_AUDIT.md'),
    ('C10', 'CLAIM_QUALIFICATION', 'step04/07 tie verdict wording ("statistically tied")', 'statistically tied with the best',
     'practically indistinguishable relative to an A/A difference (CI contains 1 OR |ln ratio| < floor); not formal equivalence; no multiplicity correction',
     'statistics/STATISTICAL_AUDIT.md'),
    ('C11', 'CLAIM_QUALIFICATION', 'step07/08 confidence intervals', 'paired stratified bootstrap 95% CI',
     f"CIs reflect within-repetition variance only; a two-stage (repetition, observation) bootstrap widens them x{N['hier_w']} (sensitivity; historical values unchanged)",
     'statistics/HIERARCHICAL_SENSITIVITY.csv'),
    ('C12', 'VERIFIED_NUMERICAL_CORRECTION', 'step08 publication (IoT HBench vs reference)', 'HBench #1 about 17% faster than the original reference',
     f"the whole difference is Q8 (share {N['q8_share']}); without Q8 the ratio is {N['q8_ratio_wo']}; vs the same reference table with the optimized Q8 plan the ratio is {N['q8_ratio_opt']}",
     'q8/Q8_CONTRIBUTION.csv; q8/Q8_EXPLANATION.md'),
    ('C13', 'OMISSION_CORRECTED', 'step08 publication (TPCx external baseline)', 'not reported',
     f"HBench rank 1 is x{N['tpcx_b_r1_s0']} (S0) and x{N['tpcx_b_r1_s1']} (S1) slower than the logical baseline; measured best ties it at S1 (ratio {N['tpcx_b_best_s1']})",
     'q8/BASELINE_COMPARISON.csv'),
    ('C14', 'OMISSION_CORRECTED', 'step08 publication partition tables', 'partition statistics at S3 only, no p95/std, per-node storage of 3 largest deployments only',
     'appendix: S0-S3 per benchmark, all statistics incl. std/p95/p99/CV, per-node storage and replica imbalance for every deployment', 'publication/schemalens_tsdb_revised_{EN,PT}.tex'),
    ('C15', 'CONFIRMED_CODE_DEFECT', 'step08 partition8.py parse_ddl', 'column type map',
     'type map polluted by PRIMARY KEY / CLUSTERING ORDER fragments (e.g. event_id -> asc); no numeric impact (sizes use Python value types)', 'uniqueness/VALUE_SIZE_AUDIT.csv'),
    ('C16', 'CONFIRMED_CODE_DEFECT', 'step08 partition8.py CaptureSession', 'non-INSERT mutations', 'string mutations silently ignored / prepared non-INSERT would fail; 0 occurred (8D counts them)',
     'uniqueness/PRIMARY_KEY_UNIQUENESS_AUDIT.csv'),
    ('C17', 'CONFIRMED_CODE_DEFECT', 'step08 run_step08.sh all; tests e08', 'integrity', '`all` did not snapshot before/after; e08 read a stored comparison; 8D guard recomputes hashes and fails nonzero',
     'integrity/integrity8d.py'),
    ('C18', 'CONFIRMED_CODE_DEFECT', 'step08 partition8.job', 'job reuse', 'jobs reused on file existence; 8D adds dataset/DDL/materializer/implementation fingerprints (156 REUSE_VALID)',
     'integrity/RECONSTRUCTION_JOB_FINGERPRINTS.csv'),
    ('C19', 'CONFIRMED_CODE_DEFECT', 'step08 pareto8.main (latent)', 'empty tolerance-aware frontier', 'would be written as UNAVAILABLE and divide by zero; not triggered; 8D reports EMPTY_FRONTIER',
     'pareto/PARETO_PROPERTIES_AUDIT.md'),
    ('C20', 'DOCUMENTATION', 'step08 partition8.py growth rule', 'CONSTANT', 'CONSTANT = no growth above the 1.5 threshold (not zero growth); pr = 1.5 with rr > 1.5 falls into CONSTANT; no transition is on a boundary',
     'partition/PARTITION_GROWTH_SENSITIVITY.csv; partition/GROWTH_RULE_BOUNDARY_AUDIT.csv'),
    ('C21', 'PUBLICATION_FIX (closure)', 'step08d revised Table 5', 'TPCx S0 comparison h_3f1449e05468/b_tpcx_logical_raw listed twice',
     'one row per comparison; role column states "HBench #2 = measured best" at S0', 'q8/BASELINE_COMPARISON.csv'),
    ('C22', 'PUBLICATION_FIX (closure)', 'step08d revised Table 6', "column 'noise incl.' sourced from rank1_in_AA_tie_set",
     "relabelled 'rank-1 within noise'; HBench-wide noise-equivalent inclusion added as a separate column", 'preservation/ANALYTICAL_RANK1_REGRET.csv; step08 PRESERVATION_AUDIT.csv'),
    ('C23', 'PUBLICATION_FIX (closure)', 'step08d revised threats paragraph', 'IoT latency is not evidence of database-size scalability',
     'IoT provides database-size scalability evidence under a fixed accessed population, not query-work scalability evidence', 'publication/prose8d.json'),
    ('C24', 'STATUS_UPDATE (closure)', 'step08d uniqueness section', 'TSBS S3 not replayed (resource gate)',
     f"TSBS S3 replayed (25 deployments, max 8 workers): {N.get('uq_s3_dup', 'n/a')} repeated full primary keys outside the global table",
     'uniqueness/TSBS_S3_UNIQUENESS_RESULTS.csv'),
]

CLAIMS = [
    # claim, status, evidence, scope
    ('The strict Pareto frontier, preservation metrics, tie sets and A/A floors of Step 7 are reproducible', 'SUPPORTED',
     f"statistics/BOOTSTRAP_REPRODUCTION.csv ({N['brep_eq']}/{N['brep_n']} equal)", 'completed scenarios'),
    ('Step 8 partition statistics count final live rows', 'SUPPORTED', f"uniqueness/*: {N['uq_dup']} repeated full PKs outside the global table", 'all benchmarks, S0-S3 (TSBS S3 in the closure replay)'),
    ('HBench contains a member practically indistinguishable from the measured best in every completed scenario', 'SUPPORTED_WITH_QUALIFICATION',
     'step08 PRESERVATION_AUDIT.csv; statistics/HIERARCHICAL_SENSITIVITY.csv', 'practical (A/A-relative), not formal equivalence; robust to the hierarchical bootstrap'),
    ('Following the analytical rank 1 alone gives near-best performance', 'NOT_SUPPORTED',
     f"TPCx analytical rank-1 regret {N['tpcx_r1_s0']} / {N['tpcx_r1_s1']}", 'TPCx; supported only for IoT'),
    ('The IoT HBench schema is faster than the reference schema', 'NOT_SUPPORTED',
     f"Q8 share {N['q8_share']}; ratio without Q8 {N['q8_ratio_wo']}; vs Q8-optimized reference {N['q8_ratio_opt']}", 'the measured gain is the Q8 access path'),
    ('IoT latency is stable while the database grows', 'SUPPORTED_WITH_QUALIFICATION', f"latency x{N['iot_lat']}; measured storage x{N['iot_alloc']}",
     'fixed queried population; not evidence of query-work scalability'),
    ('TPCx latency growth is explained by per-station fan-out', 'SUPPORTED_WITH_QUALIFICATION', 'scalability/SCALABILITY_DECOMPOSITION_REVISED.csv',
     f"only for the {N['tpcx_n10']} per-series designs; observed association, not causal proof"),
    ('TSBS latency growth follows query population (complete roster) rather than database size', 'SUPPORTED_WITH_QUALIFICATION',
     f"complete-roster latency x{N['ts_full_lat']} vs fixed-subset x{N['ts_fixed_lat']}", 'S0->S1 only'),
    ('TSBS natural zero Pareto retention is caused by measurement noise', 'NOT_SUPPORTED',
     f"pareto/PARETO_CASE_STUDY.csv: read {N['pc_read']} (within floor) but storage {N['pc_sto']}, load {N['pc_load']}", 'real storage trade-off'),
    ('Decisions are stable across scales (DStR = 1)', 'SUPPORTED_WITH_QUALIFICATION', 'preservation/PRESERVATION_COMPLEMENTARY.csv',
     'stability includes persistently negative criteria; strict best preservation TPCx 0.5, TSBS natural 0'),
    ('Large TPCx partitions degrade latency at S2/S3', 'UNSUPPORTED_UNMEASURED', 'coverage: TPCx S2 FAILED_INFRASTRUCTURE, S3 BLOCKED_RUNTIME', 'no claim allowed'),
    ('V60 is infeasible in Cassandra', 'UNSUPPORTED', 'step06 V20_V60_FEASIBILITY.csv', 'only under the declared occupancy definition, frozen universes and single SSD'),
    ('SchemaLens selects better than NoSE or Chen/QPG', 'UNSUPPORTED_NOT_EVALUATED', 'none', 'no comparative evaluation was run'),
    ('Replica storage is balanced across nodes', 'SUPPORTED_WITH_QUALIFICATION', f"partition/REPLICA_STORAGE_BALANCE.csv (max {N['bal_max']})",
     'replica-copy divergence under RF3 on 3 nodes; says nothing about primary token ownership'),
]

PRODUCER = {'integrity': 'integrity/integrity8d.py', 'manifests': 'integrity/integrity8d.py', 'uniqueness': 'uniqueness/uniq8d.py', 'scalability': 'scalability/scal8d.py',
            'preservation': 'preservation/preservation8d.py', 'statistics': 'statistics/stat8d.py', 'pareto': 'pareto/pareto8d.py', 'partition': 'partition/part8d.py',
            'q8': 'q8/q8d.py', 'publication': 'publication/build_pub8d.py (+ pdflatex)', 'step09': 'step09/runtime9.py, opt9.py, v2060_9.py'}
INPUTS = {'integrity': 'Steps 1-8 evidence folders; Step 2 protected categories; step08 partition_analysis/jobs',
          'manifests': 'Steps 1-8 evidence folders; Step 2 protected categories',
          'uniqueness': 'frozen materializers/WritePlans/DDL via step06 loader6.Bench; scales_benchmarks_data datasets; step08 partition jobs',
          'scalability': 'step06 STORAGE_AGGREGATE_SCALES.csv, calibration_config.json; step07 PERFORMANCE_BY_SCALE.csv, RAW_RECORDS_*.csv.gz',
          'preservation': 'step07 METHOD_METRICS_BY_SCALE.json, PERFORMANCE_BY_SCALE.csv; step08 PRESERVATION_AUDIT.csv; v3_unified selection traces',
          'statistics': 'step07 benchmark raw_latencies.csv / raw_reads.csv, manifests, registrations; step04 analyze.py; slstats.py; method_eval.py',
          'pareto': 'step08 pareto8.scenario_data (step07 analysis + run manifests)', 'partition': 'step08 partition_analysis CSVs; step06 STORAGE_PER_NODE_SCALES.csv',
          'q8': 'step07 benchmark/iot raw_latencies.csv, QUERY_CLASS_RESULTS.csv, METHOD_METRICS_BY_SCALE.json, tpcx raw_reads.csv',
          'publication': 'all Step 8D CSVs + step06/07/08 analysis files',
          'step09': 'step07 run manifests, RUN7.json, adapter RESTARTS.jsonl, raw files, outboxes (sizes); step06 capacity basis + df; step08 runtime estimates'}
EVID = {'integrity': 'MEASURED (hashes)', 'manifests': 'MEASURED (hashes)', 'uniqueness': 'RECONSTRUCTED (offline replay)', 'scalability': 'DERIVED (measured + logical, labelled per column)',
        'preservation': 'DERIVED from MEASURED Step 7', 'statistics': 'REPRODUCED + RETROSPECTIVE_SENSITIVITY', 'pareto': 'DERIVED + RETROSPECTIVE_SENSITIVITY',
        'partition': 'DERIVED (RECONSTRUCTED + MEASURED)', 'q8': 'DERIVED from MEASURED Step 7 raw records', 'publication': 'REPORT',
        'step09': 'PLANNING (MEASURED + DERIVED + ESTIMATE, labelled per row)'}


def w(name, head, rows):
    with (HERE / name).open('w', newline='') as f:
        wr = csv.writer(f); wr.writerow(head); wr.writerows(rows)


def main():
    w('PUBLICATION_CORRECTIONS.csv', ['id', 'kind', 'historical_location', 'historical_statement', 'corrected_statement', 'evidence'], CORR)
    w('REVISED_SCIENTIFIC_CLAIMS.csv', ['claim', 'status', 'evidence', 'scope_or_qualification'], CLAIMS)
    rows = []
    for p in sorted(HERE.rglob('*')):
        if not p.is_file() or '_views' in p.parts or '__pycache__' in p.parts or p.suffix in ('.aux', '.log', '.out') or p.name == 'ARTIFACT_PROVENANCE.csv':
            continue
        top = p.relative_to(HERE).parts[0]
        if p.suffix in ('.py', '.sh', '.json') and top not in ('manifests', 'uniqueness') and p.name not in ('NUMBERS_8D.json', 'PROVENANCE_CHECKS.json', 'stat8d_results.json', 'prose8d.json'):
            kind = 'CODE' if p.suffix in ('.py', '.sh') else 'CONFIG'
        else:
            kind = 'OUTPUT'
        if top == 'uniqueness' and p.parent.name == 'jobs':
            kind = 'OUTPUT (replay job)'
        rows.append([str(p.relative_to(HERE)), kind, hashlib.sha256(p.read_bytes()).hexdigest(), PRODUCER.get(top, 'deliverables8d.py' if p.parent == HERE else 'manual'),
                     INPUTS.get(top, 'Step 8D outputs'), EVID.get(top, 'REPORT')])
    w('ARTIFACT_PROVENANCE.csv', ['path', 'kind', 'sha256', 'producer', 'inputs', 'evidence_class'], rows)
    print('DELIVERABLES', len(CORR), 'corrections;', len(CLAIMS), 'claims;', len(rows), 'artifacts')


if __name__ == '__main__':
    main()
