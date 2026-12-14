"""Step 8D regression tests (offline). Unit tests use synthetic inputs; evidence tests check the produced audit files.

    .venv/bin/python -m pytest scales_benchmarks/tsdb/step08d_scientific_audit/tests -q
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import math
import re
import sys
from pathlib import Path

import pytest

S8D = Path(__file__).resolve().parents[1]
TS = S8D.parent
REPO = TS.parents[1]
sys.path.insert(0, str(TS / 'step08_final_analysis/pareto_analysis'))


def mod(name, path):
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); sys.modules[name] = m; s.loader.exec_module(m); return m


def rcsv(p):
    with (S8D / p).open() as f:
        return list(csv.DictReader(f))


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ------------------------------------------------------------------------------------------------ A: integrity
def test_a01_current_protected_hashes_match_before_manifest():
    b = json.loads((S8D / 'manifests/HASHES_BEFORE_8D.json').read_text())['categories']
    for cat in ('iot_frozen_design_stage3_6', 'tpcx_frozen_design_stage3_6', 'tsbs_frozen_design_stage3_6', 'iot_v3_stage7_8_and_hbench_freeze',
                'tpcx_v3_stage7_8_and_hbench_freeze', 'tsbs_v3_stage7_8_and_hbench_freeze', 'stage7_8_code_unified_v3'):
        for f, h in b[cat]['files'].items():
            assert sha(REPO / f) == h, f
    ev = b['evidence_step07_performance']['files']
    for f in [k for k in ev if k.endswith(('raw_latencies.csv', 'raw_reads.csv', 'METHOD_METRICS_BY_SCALE.json'))]:
        assert sha(REPO / f) == ev[f], f


def test_a02_after_manifest_identical_and_exclusions_documented():
    a = json.loads((S8D / 'manifests/HASHES_AFTER_8D.json').read_text())
    assert a['comparison']['identical'], a['comparison']['changed']
    assert set(a['excluded']['dir_names']) >= {'outboxes', '_views', '__pycache__'} and a['head'] and 'working_tree_status' in a


def test_a03_reconstruction_jobs_fingerprinted():
    r = rcsv('integrity/RECONSTRUCTION_JOB_FINGERPRINTS.csv')
    assert len(r) == 156 and all(x['reuse_status'] == 'REUSE_VALID' for x in r)
    for x in r[:20]:
        assert sha(TS / 'step08_final_analysis/partition_analysis/jobs' / x['job']) == x['job_sha256']
        assert x['dataset_fingerprint'] and x['ddl_fingerprint'] and x['materializer_fingerprint'] and x['reconstruction_implementation_fingerprint']


def test_a04_historical_hash_verification_all_match():
    r = rcsv('integrity/HISTORICAL_HASH_VERIFICATION.csv')
    assert len(r) > 7000 and all(x['status'] == 'MATCH' for x in r)


# ------------------------------------------------------------------------------------------------ B: uniqueness
def test_b01_audit_session_detects_repeats_and_unsupported_statements():
    U = mod('uniq8d', S8D / 'uniqueness/uniq8d.py')
    c = U.AuditSession(); c.execute('CREATE TABLE t (a text, b bigint, c double, PRIMARY KEY ((a), b))')
    st = c.prepare('INSERT INTO t (a, b, c) VALUES (?, ?, ?)')
    for args in (('x', 1, 1.0), ('x', 2, None), ('x', 1, 3.0)):
        c.execute(st, args)
    c.execute('UPDATE t SET c = 1 WHERE a = %s', ('x',)); c.execute(c.prepare('DELETE FROM t WHERE a = ?'), ('x',))
    d, dup = U.distinct(c.buf['t'])
    assert c.mut['t'] == 3 and d == 2 and dup == 1 and c.nulls['t']['c'] == 1
    assert c.unsupported['string_mutation'] == 1 and c.unsupported['prepared_non_insert'] == 1


def test_b02_typed_size_and_type_check():
    U = mod('uniq8d', S8D / 'uniqueness/uniq8d.py')
    import datetime, uuid
    assert U.typed_size('text', 'ab\u00e7') == 4 and U.typed_size('bigint', 5) == 8 and U.typed_size('date', datetime.date(2024, 1, 1)) == 4
    assert U.typed_size('uuid', uuid.uuid4()) == 16 and U.typed_size('double', None) == 0
    assert U.ok_type('double', 1) and not U.ok_type('bigint', 1.5) and not U.ok_type('text', 3) and not U.ok_type('bigint', True)


def test_b02b_robust_declared_types_vs_step8a_parser():
    U = mod('uniq8d', S8D / 'uniqueness/uniq8d.py')
    ddl = ('CREATE TABLE IF NOT EXISTS t (driver_system_id text, sensor_name text, event_ts bigint, event_id uuid, '
           'PRIMARY KEY ((sensor_name), event_ts, driver_system_id, event_id)) WITH CLUSTERING ORDER BY (event_ts ASC, driver_system_id ASC, event_id ASC);')
    assert U.declared_types(ddl) == {'driver_system_id': 'text', 'sensor_name': 'text', 'event_ts': 'bigint', 'event_id': 'uuid'}
    assert U.P8.parse_ddl(ddl)[3].get('event_id') != 'uuid'                       # documented Step 8A defect (no numeric impact)


def test_b03_no_repeated_full_primary_keys_and_live_rows_equal_step8a():
    uq = rcsv('uniqueness/PRIMARY_KEY_UNIQUENESS_AUDIT.csv'); mv = rcsv('uniqueness/MUTATION_VS_LIVE_ROWS.csv')
    assert uq and not [r for r in uq if r['status'] == 'REPEATED_FULL_PK_UPSERTS']
    assert all(r['status'] in ('UNIQUE', 'EXPECTED_MERGE_OF_PER_SHARD_PARTIAL_MAXIMA') for r in uq)
    assert all(r['global_table_special_handling'] == 'True' for r in uq if r['status'].startswith('EXPECTED'))
    assert all(r['step8a_rows_equal_distinct_live_rows'] == 'True' for r in mv)
    assert all(r['unsupported_statements_in_job'] == '0' for r in uq)
    scopes = {(r['benchmark'], r['scale']) for r in uq}
    assert {(b, sc) for b in ('iot', 'tpcx', 'tsbs') for sc in ('S0', 'S1', 'S2', 'S3')} == scopes          # complete after the gated TSBS S3 replay


def test_b04_value_sizes_match_declared_types():
    for r in rcsv('uniqueness/VALUE_SIZE_AUDIT.csv'):
        assert r['type_mismatch_cells'] == '0', r
        if 'global' not in r['note']:
            assert r['bytes_equal'] == 'True', r


# ------------------------------------------------------------------------------------------------ C: provenance and units
NUMERIC = ['logical_cardinality_ratio_entities', 'physical_storage_ratio_allocated', 'physical_storage_ratio_live_sstable', 'query_population_ratio',
           'cql_request_ratio', 'rows_ratio', 'latency_ratio']


def test_c01_revised_decomposition_numeric_or_explained():
    rows = rcsv('scalability/SCALABILITY_DECOMPOSITION_REVISED.csv')
    assert {r['record_level'] for r in rows} == {'DEPLOYMENT', 'QUERY_TEMPLATE'}
    for r in rows:
        for c in NUMERIC:
            v = r[c]
            if v == 'NA':
                key = {'physical_storage_ratio_allocated': 'physical_storage', 'physical_storage_ratio_live_sstable': 'physical_storage',
                       'query_population_ratio': 'query_population', 'rows_ratio': 'rows', 'cql_request_ratio': 'cql_requests'}.get(c, c)
                assert key in r['missing_value_reason'], (c, r)
            else:
                float(v)                                     # never a symbolic string such as 'x10 hosts' or 'fixed'
            assert v != '0' or c == 'rows_ratio'


def test_c02_logical_scale_is_not_reported_as_measured_storage():
    rows = [r for r in rcsv('scalability/SCALABILITY_DECOMPOSITION_REVISED.csv') if r['record_level'] == 'DEPLOYMENT']
    iot = [r for r in rows if r['benchmark'] == 'iot' and r['to_scale'] == 'S3' and r['physical_storage_ratio_allocated'] != 'NA']
    assert all(float(r['logical_cardinality_ratio_entities']) == 1000 and abs(float(r['physical_storage_ratio_allocated']) - 1000) > 1 for r in iot)
    assert all('MEASURED_STEP6' in r['physical_storage_evidence'] for r in iot) and all('LOGICAL_DESIGN' in r['logical_cardinality_evidence'] for r in rows)
    tmpl = [r for r in rcsv('scalability/SCALABILITY_DECOMPOSITION_REVISED.csv') if r['record_level'] == 'QUERY_TEMPLATE']
    assert all(r['physical_storage_ratio_allocated'] == 'NA' for r in tmpl)
    assert all(r['query_population_evidence'] == 'QUERY_DEFINITION' and 'MEASURED_STEP7' in r['cql_request_evidence'] for r in tmpl)


# ------------------------------------------------------------------------------------------------ D/E: metrics and statistics
def test_d01_complementary_metrics_only_over_measured_scales_and_dstr_documented():
    c = {r['scenario']: r for r in rcsv('preservation/PRESERVATION_COMPLEMENTARY.csv')}
    assert c['iot']['n_measured_scales'] == '4' and all(c[k]['n_measured_scales'] == '2' for k in ('tpcx', 'tsbs_natural', 'tsbs_aligned'))
    assert float(c['tpcx']['cross_scale_strict_best_preservation']) == 0.5 and float(c['tsbs_natural']['cross_scale_strict_best_preservation']) == 0.0
    assert 'analytical_rank1_accuracy' in c['tpcx']['DStR_criteria_stable_because_persistently_false']
    md = (S8D / 'preservation/METRIC_DEFINITIONS.md').read_text()
    assert 'DStR' in md and 'DSR' in md and 'persistent' in md.lower()


def test_d02_analytical_rank1_regret_vs_empirical():
    r = {(x['scenario'], x['scale']): x for x in rcsv('preservation/ANALYTICAL_RANK1_REGRET.csv')}
    assert len(r) == 10
    for x in r.values():
        assert float(x['analytical_rank1_regret']) >= float(x['empirical_hbench_regret']) - 1e-12
        assert math.isclose(float(x['empirical_hbench_regret']), float(x['historical_regret_step7']), abs_tol=1e-12)
    assert float(r[('tpcx', 'S1')]['analytical_rank1_regret']) > 1.0
    checks = json.loads((S8D / 'preservation/PROVENANCE_CHECKS.json').read_text())
    assert all(c['space_equals_complete_v3_deployments'] and c['no_baseline_or_aa_in_space'] and c['hbench_equals_preregistered_ranked']
               and c['hbench_order_is_ascending_tiebreak_within_selected'] for c in checks.values())


def test_e01_bootstrap_reproduces_historical_exactly():
    r = rcsv('statistics/BOOTSTRAP_REPRODUCTION.csv')
    assert len(r) > 500 and all(x['equal'] == 'True' for x in r)


def test_e02_sensitivity_labelled_and_inventory_complete():
    s = rcsv('statistics/HIERARCHICAL_SENSITIVITY.csv')
    assert len(s) == 10 and all(x['label'].startswith('RETROSPECTIVE_SENSITIVITY') for x in s)
    for x in rcsv('statistics/STATISTICAL_UNIT_INVENTORY.csv'):
        assert x['duplicate_pairing_cells'] == '0' and x['missing_cells_vs_full_grid'] == '0' and x['repetitions'] == '5'


# ------------------------------------------------------------------------------------------------ F: Pareto edge cases
def test_f01_pareto_edge_cases():
    import pareto8 as P8
    ME = P8.ME; e = {'read': 0.1, 'storage': 0.1, 'write': 0.1}
    a = {'read': 1.0, 'storage': 1.0, 'write': 1.0}
    assert not P8.eps_dom(a, dict(a), e) and ME.measured_pareto({'a': a, 'b': dict(a)}) == ['a', 'b']          # equality: no dominance
    z = {'read': 0.0, 'storage': 0.0, 'write': 0.0}
    assert not P8.eps_dom(z, dict(z), e) and P8.eps_dom(z, {'read': 0.0, 'storage': 1.0, 'write': 0.0}, e)      # zero values, no division
    with pytest.raises(TypeError):
        P8.eps_dom({'read': None, 'storage': 1, 'write': 1}, a, e)                                            # missing values are not silently ignored
    with pytest.raises(TypeError):
        ME.measured_pareto({'a': {'read': None, 'storage': 1, 'write': 1}, 'b': a})


def test_f02_reciprocal_impossible_nontransitive_and_cyclic():
    import pareto8 as P8
    e = {'read': 0.1, 'storage': 0.1, 'write': 0.0}
    P = lambda r, s: {'read': r, 'storage': s, 'write': 1.0}
    a, b, c = P(1.0, 1.19), P(1.2, 1.09), P(1.4, 1.0)
    assert P8.eps_dom(a, b, e) and P8.eps_dom(b, c, e) and not P8.eps_dom(a, c, e)                          # non-transitive
    for x, y in ((a, b), (b, c)):
        assert not (P8.eps_dom(x, y, e) and P8.eps_dom(y, x, e))                                            # never reciprocal
    e3 = {'read': 0.1, 'storage': 0.1, 'write': 0.1}
    x, y, z = {'read': 1.0, 'storage': 1.05, 'write': 1.11}, {'read': 1.11, 'storage': 1.0, 'write': 1.05}, {'read': 1.06, 'storage': 1.11, 'write': 1.0}
    assert P8.eps_dom(x, y, e3) and P8.eps_dom(y, z, e3) and P8.eps_dom(z, x, e3)                            # 3-cycle
    D = mod('pareto8d', S8D / 'pareto/pareto8d.py')
    assert D.eps_front({'x': x, 'y': y, 'z': z}, e3) == []                                                  # empty tolerance-aware frontier
    sens = rcsv('pareto/PARETO_SENSITIVITY_REVISED.csv')
    assert all(r['frontier'] != '' for r in sens)
    k0 = {(r['scenario'], r['scale']): r for r in sens if r['tolerance_variant'] == 'all_objectives' and r['eps_multiplier_k'] == '0.0'}
    strict = {(r['scenario'], r['scale']): r for r in csv.DictReader((TS / 'step08_final_analysis/pareto_analysis/STRICT_FRONTIER.csv').open())}
    assert all(k0[k]['frontier'] == strict[k]['frontier'] for k in strict)                                  # k=0 reproduces strict Pareto


# ------------------------------------------------------------------------------------------------ G: partitions and replicas
def test_g01_replica_balance_formula_and_zero_handling():
    for r in rcsv('partition/REPLICA_STORAGE_BALANCE.csv'):
        mn, mx = int(r['allocated_min']), int(r['allocated_max'])
        if mn > 0:
            assert math.isclose(float(r['allocated_imbalance']), (mx - mn) / mn)
        else:
            assert r['allocated_imbalance'] in ('0.0', 'UNDEFINED_ZERO_MIN')
        assert 'not primary token ownership' in r['interpretation']


def test_g02_growth_rule_matches_historical():
    G = mod('part8d', S8D / 'partition/part8d.py')
    assert G.rule(10, 1) == 'MORE_PARTITIONS' and G.rule(1, 10) == 'LARGER_PARTITIONS' and G.rule(10, 10) == 'BOTH' and G.rule(1.2, 1.2) == 'CONSTANT'
    assert G.rule(1.5, 3) == 'CONSTANT'                                           # documented boundary behaviour of the historical rule
    for r in rcsv('partition/PARTITION_GROWTH_SENSITIVITY.csv'):
        assert G.rule(float(r['partition_count_ratio']), float(r['mean_rows_per_partition_ratio'])) == r['historical_class_t1.5']


# ------------------------------------------------------------------------------------------------ H/I/J
def test_h01_q8_plans_traced_and_oracle_equivalent():
    r = rcsv('q8/Q8_PLAN_COMPARISON.csv')
    assert all(x['oracle_equivalent_all'] == 'True' and x['null_fallbacks'] == '0' for x in r)
    base = [x for x in r if x['variant'] == 'BASELINE_ORIGINAL']
    assert all(x['physical_plan'] == 'BASELINE_FULL_OR_RANGE' and float(x['client_consumed_rows_per_query']) == 3000 for x in base)


def test_i01_missing_performance_and_bilingual_numbers():
    pat = re.compile(r'(?<![A-Za-z])-?\d+(?:(?:\\,|,)\d+)*(?:\.\d+)?')     # a comma counts only as a thousands separator before a digit
    def nums(lang):
        t = (S8D / f'publication/schemalens_tsdb_revised_{lang}.tex').read_text()
        return sorted(pat.findall(re.sub(r'\\(caption|label)\{[^}]*\}', '', t)))
    assert nums('EN') == nums('PT')
    en = (S8D / 'publication/schemalens_tsdb_revised_EN.tex').read_text()
    assert 'FAILED\\_INFRASTRUCTURE' in en and 'BLOCKED\\_RUNTIME' in en and 'UNAVAILABLE' in en
    for lang in ('EN', 'PT'):
        assert (S8D / f'publication/schemalens_tsdb_revised_{lang}_standalone.pdf').exists()


def test_j01_no_new_performance_execution():
    assert not list(S8D.rglob('raw_latencies.csv')) and not list(S8D.rglob('raw_reads.csv'))
    for p in S8D.rglob('*.py'):
        if 'tests' in p.parts:
            continue
        src = p.read_text()
        assert 'cassandra.cluster' not in src and 'docker ' not in src and 'run7.py' not in src, p


# ------------------------------------------------------------------------------------------------ closure (TSBS S3) and Step 9 planning
def test_s01_lowmem_distinct_equals_reference():
    U = mod('uniq8d', S8D / 'uniqueness/uniq8d.py')
    import random
    rnd = random.Random(7)
    for _ in range(3):
        buf = bytearray()
        for k in (rnd.randrange(3000) for _ in range(6000)):
            buf += hashlib.blake2b(str(k).encode(), digest_size=16).digest()
        assert U.distinct(buf) == U.distinct_lowmem(buf)
    b = bytearray(b'\x01' * 8 + b'\x02' * 8 + b'\x01' * 8 + b'\x03' * 8 + b'\x01' * 8 + b'\x02' * 8)    # equal high words, different low words
    assert U.distinct_lowmem(b) == (2, 1)


def test_s02_tsbs_s3_uniqueness_results():
    r = rcsv('uniqueness/TSBS_S3_UNIQUENESS_RESULTS.csv')
    assert len({x['deployment'] for x in r}) == 25
    assert not [x for x in r if x['status'] == 'REPEATED_FULL_PK_UPSERTS']
    assert all(x['live_rows_equal_step8a'] == 'True' and x['type_mismatch_cells'] == '0' and x['unsupported_statements'] == '0' for x in r)
    assert all(x['logical_bytes_equal'] in ('True',) or x['logical_bytes_equal'].startswith('NOT_COMPARABLE') for x in r)
    assert all(x['logical_bytes_equal'].startswith('NOT_COMPARABLE') == (x['table'] == 'ts5_cpu_global_max_minute') for x in r)
    mon = rcsv('uniqueness/S3_MONITOR.csv')
    assert mon and min(float(m['mem_available_gb']) for m in mon) > 4 and max(float(m['swap_used_gb']) for m in mon) == 0


def test_k01_runtime_decomposition_labels():
    r = rcsv('step09/STEP09_RUNTIME_DECOMPOSITION.csv')
    assert {x['evidence'] for x in r} <= {'MEASURED', 'DERIVED_RESIDUAL', 'ESTIMATE', 'NOT_RECORDED', 'CONCURRENT'}
    assert all(x['seconds'] == '' for x in r if x['evidence'] == 'NOT_RECORDED')
    assert {'tpcx_S0', 'tpcx_S1', 'tpcx_S2', 'tsbs_S0', 'tsbs_S1'} <= {x['scenario'] for x in r}
    s1 = {x['component']: x for x in r if x['scenario'] == 'tsbs_S1' and x['run'].startswith('benchmark')}
    parts = sum(float(s1[c]['seconds']) for c in ('materialization_load', 'restart_drain_stop_healthy', 'measured_query_execution', 'warmup',
                                                  'client_overhead_in_window', 'oracle_precheck_all_routes', 'residual_untimed'))
    assert math.isclose(parts, float(s1['wall_total']['seconds']), rel_tol=1e-3)                    # components close the measured wall time


def test_k02_options_and_v20_v60():
    o = rcsv('step09/STEP09_OPTIMIZATION_OPTIONS.csv')
    assert len(o) == 7 and all(x['preserves_full_frozen_universe'] == 'YES' and x['label'].startswith('ESTIMATE') for x in o)
    v = rcsv('step09/STEP09_V20_V60_OPTIONS.csv')
    assert {x['option'][0] for x in v} == set('ABCDE')
    assert not [x for x in v if x['option'][0] in 'ABC' and x['status'] == 'FEASIBLE']            # real data growth to V20/V60: never feasible
    assert all(x['real_data_growth'] == 'False' for x in v if x['option'][0] in 'DE')
    for f in ('STEP09_V20_V60_REASSESSMENT.md', 'STEP09_EXPERIMENTAL_EXECUTION_PLAN.md'):
        assert (S8D / 'step09' / f).exists()


def test_p01_publication_corrections():
    b = rcsv('q8/BASELINE_COMPARISON.csv')
    keys = [(x['benchmark'], x['scale'], x['comparison']) for x in b]
    assert len(keys) == len(set(keys))                                                              # no duplicated TPCx S0 comparison
    assert any(x['role_of_a'] == 'HBench #2 = measured best' for x in b if x['benchmark'] == 'tpcx' and x['scale'] == 'S0')
    for lang, h1, h2 in (('EN', 'rank-1 within noise', 'HBench noise incl.'), ('PT', 'rank 1 no ruído', 'incl. HBench no ruído')):
        t = (S8D / f'publication/schemalens_tsdb_revised_{lang}.tex').read_text()
        assert h1 in t and h2 in t
    en = (S8D / 'publication/schemalens_tsdb_revised_EN.tex').read_text()
    assert 'not query-work scalability evidence' in en and 'not evidence of database-size scalability' not in en
    assert 'TSBS S3 was not replayed' not in en
    assert 'step01_audit: 1 failed, 11 passed' in (S8D / 'tests/TEST_RESULTS.txt').read_text()      # documented historical Step 1 failure preserved
