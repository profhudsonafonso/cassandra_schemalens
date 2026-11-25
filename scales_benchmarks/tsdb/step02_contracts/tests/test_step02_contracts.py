"""SCALES_BENCHMARKS Step 2 tests (offline).  Run from the repo root:
    .venv/bin/python -m pytest scales_benchmarks/tsdb/step02_contracts/tests -q -p no:cacheprovider
"""
from __future__ import annotations

import csv
import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parents[2]
spec = importlib.util.spec_from_file_location('step02', HERE / 'run_step02_contracts.py')
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)


def j(name):
    return json.loads((HERE / name).read_text())


@pytest.fixture(scope='module')
def cat():
    return j('04_iot_query_instance_catalog.json')


# ---------------------------------------------------------------- IoT
def test_iot_has_exactly_12_frozen_classes(cat):
    pilot = json.loads((S.IOT_B / 'phase_a1/outputs/query_instances_pilot.json').read_text())
    assert cat['frozen_query_classes'] == [f'Q{i}' for i in range(1, 13)] == [q['query_id'] for q in pilot]
    assert set(cat['counts']['by_class']) == set(cat['frozen_query_classes'])
    assert set(cat['checks']['operations_in_capture']).isdisjoint({'INGESTION', 'VERIFICATION_QUERY', 'DEVICE_QUERY'})
    assert len(cat['checks']['operations_in_capture']) == 12


def test_iot_enriched_instances_preserve_structural_signatures(cat):
    for i in cat['instances']:
        recomputed = S.iot_signature(i['schemalens_query_object'], i['upstream_operation'])
        assert recomputed == i['structural_signature'] == cat['frozen_signatures'][i['query_id']]
        assert i['semantic_equivalence_status'] == 'STRUCTURAL_SIGNATURE_EQUAL_TO_FROZEN'
    assert all(r['reason'] == 'STRUCTURAL_SIGNATURE_MISMATCH' for r in cat['rejected'])


def test_iot_frozen_instance_is_instance_zero_and_byte_identical(cat):
    assert cat['checks']['round0_capture_byte_identical_to_frozen_capture']
    assert cat['checks']['round0_translated_objects_equal_frozen_query_instances_pilot']
    first = {}
    for i in cat['instances']:
        first.setdefault(i['query_id'], i)
    assert all(v['instance_id'].endswith('_I00') and v['is_frozen_v2_v3_instance'] for v in first.values())


def test_iot_target_count_or_explicit_unavailability(cat):
    plan = [r for r in csv.DictReader((HERE / '03_query_enrichment_plan.csv').open()) if r['benchmark'] == 'iot_benchmark']
    assert len(plan) == 12
    for r in plan:
        n = cat['counts']['by_class'][r['query_class']]
        assert int(r['prepared_unique_instances']) == n
        assert (n == 20 and r['status'] == 'TARGET_REACHED') or (n < 20 and r['status'] == 'UNAVAILABLE_DISTINCT_SAMPLES' and r['distinct_parameter_domain_note'])
    for q in cat['frozen_query_classes']:
        hashes = [i['parameter_hash'] for i in cat['instances'] if i['query_id'] == q]
        assert len(hashes) == len(set(hashes))


def test_iot_correctness_follow_up_declared(cat):
    assert cat['correctness_follow_up']['requires_upstream_semantic_validation'] is True
    assert all(i['requires_upstream_semantic_validation'] for i in cat['instances'])


# ---------------------------------------------------------------- TPCx
def test_tpcx_exactly_two_frozen_classes_and_no_aggregates():
    c = j('06_tpcx_query_contract.json'); k = j('08_tpcx_scale_contract.json')
    assert c['frozen_query_classes'] == k['frozen_query_classes'] == ['Q_INGEST', 'Q_READ_2_WINDOWS']
    manifest = [r['query_id'] for r in csv.DictReader((S.TPCX_F / 'inputs/workload/query_manifest.csv').open())]
    for bad in ('Q_READ_AVG', 'Q_READ_COUNT', 'Q_READ_MIN', 'Q_READ_MAX'):
        assert bad not in manifest and bad not in c['frozen_query_classes'] and bad not in k['frozen_query_classes']
    assert c['official_kit_connected'] is False


# ---------------------------------------------------------------- TSBS
def test_tsbs_exactly_16_cpu_only_templates_and_use_case_unchanged():
    f = j('05_tsbs_query_fidelity_check.json'); k = j('09_tsbs_scale_contract.json')
    step1 = json.loads((S.STEP1 / '10_step01_summary.json').read_text())['tsbs']['counts']['upstream_cpu_only_templates']
    assert len(f['templates']) == 16 and sorted(t['query_type'] for t in f['templates']) == sorted(step1)
    assert k['selected_use_case'] == 'cpu-only' and k['use_case_changed'] is False and len(k['frozen_templates']) == 16
    assert 'cpu-only' in k['official_generator']['command_template']
    assert f['recommendation']['activated'] is False
    assert k['query_instance_source'].startswith('FROZEN_PROJECT_GENERATOR')


# ---------------------------------------------------------------- protected artefacts, no execution
@pytest.fixture(scope='module')
def hashes_now():
    return S.protected_hashes()


@pytest.mark.parametrize('cat_name', ['stage7_8_code_unified_v3'])
def test_no_stage7_stage8_code_changed(hashes_now, cat_name):
    before = j('02_frozen_design_hashes_before.json')['categories'][cat_name]
    assert hashes_now[cat_name]['files'] == before['files'] and before['n_files'] > 0


def test_no_hbench_or_design_file_changed(hashes_now):
    before = j('02_frozen_design_hashes_before.json')['categories']
    for cat_name in before:
        assert hashes_now[cat_name]['aggregate_sha256'] == before[cat_name]['aggregate_sha256'], cat_name
    for b in ('iot_benchmark', 'tpcx_iot', 'tsbs'):
        assert any(k.endswith('09_hbench_v3.json') for k in before[f"{b.split('_')[0] if b != 'iot_benchmark' else 'iot'}_v3_stage7_8_and_hbench_freeze"]['files'])


def test_no_cassandra_container_started():
    """Scoped to Step 2: the container snapshot recorded at the END of Step 2 (11_*_after.json) shows no Cassandra
    container created or started during the step (later steps legitimately start their own campaign containers)."""
    after = j('11_frozen_design_hashes_after.json')['comparison']
    assert after['new_cassandra_containers'] == [] and after['newly_running_cassandra_containers'] == []


def test_no_benchmark_measurement_output_created(hashes_now):
    before = j('02_frozen_design_hashes_before.json')['categories']['measurement_outputs_must_not_grow']
    assert hashes_now['measurement_outputs_must_not_grow']['files'] == before['files']
    names = {p.name for p in HERE.rglob('*')}
    assert not names & {'raw_latencies.csv', 'raw_reads.csv', 'summaries.json', 'status.json', 'storage_tables.csv'}
    m = list(csv.DictReader((HERE / '10_cross_benchmark_scale_matrix.csv').open()))
    assert all(r['stage7_reselection'] == 'False' and r['performance_measurement'] == 'False' for r in m)


# ---------------------------------------------------------------- scale contracts
def test_s0_reproduces_current_dataset_counts():
    i, t, s = j('07_iot_scale_contract.json'), j('08_tpcx_scale_contract.json'), j('09_tsbs_scale_contract.json')
    assert i['scales']['IOT-S0']['metric_cells'] == i['s0_reproduces_current_dataset']['csv_rows'] == 54000
    assert t['scales']['TPCX-S0']['events'] == t['s0_reproduces_current_dataset']['events_function_count'] == 3780
    assert t['scales']['TPCX-S1']['events'] == t['s0_reproduces_current_dataset']['s1_events_function_count'] == 37800
    r = s['s0_reproduces_current_dataset']
    assert s['scales']['TSBS-S0']['metric_cells'] == r['data_file_series_lines_one_per_metric_cell'] == r['preregistered_metric_cells'] == 86400
    assert s['scales']['TSBS-S0']['observations'] == r['preregistered_observations'] == 8640


def test_scale_formulas_internally_consistent():
    i, t, s = j('07_iot_scale_contract.json'), j('08_tpcx_scale_contract.json'), j('09_tsbs_scale_contract.json')
    for v in i['scales'].values():
        assert v['metric_cells'] == v['DEVICE_NUMBER'] * 2 * 3000 and v['wide_rows'] == v['DEVICE_NUMBER'] * 3000
    assert [v['metric_cells'] for v in i['scales'].values()] == [54_000, 540_000, 5_400_000, 54_000_000]
    for v in t['scales'].values():
        assert v['events'] == v['stations'] * 3 * 630
        assert v['generator_supported'] == (v['stations'] <= 500)
    assert [v['events'] for v in t['scales'].values()] == [3_780, 37_800, 378_000, 3_780_000]
    assert s['points_per_host'] == 216
    for v in s['scales'].values():
        assert v['observations'] == v['scale'] * 216 and v['metric_cells'] == v['observations'] * 10
    assert [v['metric_cells'] for v in s['scales'].values()] == [86_400, 864_000, 8_640_000, 86_400_000]
    for c in (i, t, s):
        assert c['campaign_type'] == 'FROZEN_SELECTION_ROBUSTNESS' and c['stage7_reselection'] is False
        assert 'S0/S1/S2/S3 != V20/V60' in c['scale_naming']
        assert not any(k.upper().startswith(('V20', 'V60')) for k in c['scales'])


def test_fixed_semantics_preserved_in_contracts():
    i, t, s = j('07_iot_scale_contract.json'), j('08_tpcx_scale_contract.json'), j('09_tsbs_scale_contract.json')
    assert i['fixed_points_per_device'] == 3000 and i['fixed_interval']['seconds'] == 600 and i['fixed_sensor_types']['SENSOR_NUMBER'] == 2
    assert t['fixed_sensors_per_station'] == 3 and t['fixed_time_steps'] == 630 and t['padding_bytes'] == 900 and t['fixed_tick_ms'] == 1000
    assert s['fixed_interval'] == '600s' and s['fixed_duration']['hours'] == 36 and len(s['fixed_metrics']) == 10
