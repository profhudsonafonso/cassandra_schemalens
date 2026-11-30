"""SCALES_BENCHMARKS Step 3 tests. Unit tests use tiny fixtures (no S2/S3 generation).
    .venv/bin/python -m pytest scales_benchmarks/tsdb/step03_datasets/tests -q -p no:cacheprovider
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import lib_step03 as L  # noqa: E402


def j(n):
    p = HERE / n
    return json.loads(p.read_text()) if p.exists() else None


# ------------------------------------------------------------------ formulas
def test_scale_formulas_match_step2_contracts():
    c = {k: json.loads((REPO / 'scales_benchmarks/tsdb/step02_contracts' / f).read_text())
         for k, f in (('iot', '07_iot_scale_contract.json'), ('tpcx', '08_tpcx_scale_contract.json'), ('tsbs', '09_tsbs_scale_contract.json'))}
    assert [L.iot_cells(v['DEVICE_NUMBER']) for v in c['iot']['scales'].values()] == [v['metric_cells'] for v in c['iot']['scales'].values()]
    assert [L.tpcx_events(v['stations']) for v in c['tpcx']['scales'].values()] == [v['events'] for v in c['tpcx']['scales'].values()]
    assert [L.tsbs_cells(v['scale']) for v in c['tsbs']['scales'].values()] == [v['metric_cells'] for v in c['tsbs']['scales'].values()]
    assert L.iot_cells(90) == 540_000 and L.tsbs_cells(40_000) == 86_400_000 and L.tpcx_events(500) == 945_000


def test_tpcx_native_500_station_limit():
    assert L.tpcx_executable_stations(2000) == 500 and L.tpcx_executable_stations(200) == 200
    sys.path.insert(0, str(REPO / 'tpcx_iot/v2_protocolo_v1/frozen_design'))
    from methodology.tpcx_iot.stage9 import experiment as E9
    assert len(E9.events(stations=500, sensors=3, steps=1, pad_bytes=0)) == 1500
    with pytest.raises(ValueError):
        E9.events(stations=501, sensors=3, steps=1, pad_bytes=0)
    ci = j('01_contract_integrity.json')
    if ci:
        adj = ci['tpcx_scale_contract_adjustment']
        assert adj == {**adj, 'original_requested_S3': 2000, 'executable_S3': 500, 'reason': 'FROZEN_GENERATOR_NATIVE_LIMIT'}


# ------------------------------------------------------------------ manifests
def test_manifest_hashing_is_stable_and_content_sensitive(tmp_path):
    (tmp_path / 'b').mkdir(); (tmp_path / 'a.txt').write_text('x'); (tmp_path / 'b/c.txt').write_text('y')
    h1, n, size = L.write_manifest(tmp_path)
    assert n == 2 and size == 2 and (tmp_path / 'MANIFEST.sha256').read_text().splitlines()[0].endswith('  a.txt')
    assert L.write_manifest(tmp_path)[0] == h1
    (tmp_path / 'b/c.txt').write_text('z')
    assert L.write_manifest(tmp_path)[0] != h1


# ------------------------------------------------------------------ nested comparisons (fixtures)
def _iot_fixture(root, devices, tweak=None):
    for d in devices:
        (root / d).mkdir(parents=True)
        rows = ['Sensor,s_0,s_1'] + [f'{1000 + 600 * k},{k}.5,{k}.5' for k in range(3)]
        if tweak and d == tweak:
            rows[2] = '1600,9.9,9.9'
        (root / d / 'BigBatch_0.csv').write_text('\n'.join(rows) + '\n')


def test_iot_nested_hash_ignores_new_devices_and_detects_changes(tmp_path):
    _iot_fixture(tmp_path / 's0', ['d_0', 'd_1']); _iot_fixture(tmp_path / 's1', ['d_0', 'd_1', 'd_2', 'd_3'])
    _iot_fixture(tmp_path / 'bad', ['d_0', 'd_1', 'd_2'], tweak='d_1')
    nest = {'d_0', 'd_1'}
    p0, p1, pb = (L.iot_profile(tmp_path / x, nest, 600) for x in ('s0', 's1', 'bad'))
    assert p0['nested_hash'] == p1['nested_hash'] and p1['devices'] == 4 and p1['metric_cells'] == 24 and p1['interval_ok']
    assert pb['nested_hash'] != p0['nested_hash']


def _tsbs_fixture(path, hosts, tweak=False):
    with gzip.open(path, 'wt') as f:
        for t in (0, 600):
            for h in hosts:
                for m in L.TSBS_METRICS:
                    v = '9.0' if (tweak and h == 'host_1' and m == 'usage_user' and t == 600) else '1.0'
                    f.write(f'series_double,cpu,hostname={h},region=r,datacenter=d,rack=1,os=o,arch=a,team=t,service=1,service_version=0,'
                            f'service_environment=e,{m},2020-01-01,{t},{v}\n')


def test_tsbs_nested_hash(tmp_path):
    _tsbs_fixture(tmp_path / 'a.gz', ['host_0', 'host_1']); _tsbs_fixture(tmp_path / 'b.gz', ['host_0', 'host_1', 'host_2'])
    _tsbs_fixture(tmp_path / 'c.gz', ['host_0', 'host_1', 'host_2'], tweak=True)
    n = {'host_0', 'host_1'}
    a, b, c = (L.tsbs_profile(tmp_path / x, n) for x in ('a.gz', 'b.gz', 'c.gz'))
    assert a['nested_hash'] == b['nested_hash'] and b['hosts'] == 3 and b['metric_cells'] == 60
    assert c['nested_hash'] != a['nested_hash']


def test_tpcx_nested_with_frozen_generator(tmp_path):
    sys.path.insert(0, str(REPO / 'tpcx_iot/v2_protocolo_v1/frozen_design'))
    from methodology.tpcx_iot.stage9 import experiment as E9
    L.tpcx_write(E9.events, tmp_path / 's0.gz', 2, steps=12)
    L.tpcx_write(E9.events, tmp_path / 's1.gz', 5, steps=12)
    a, b = L.tpcx_profile(tmp_path / 's0.gz', {'ST000', 'ST001'}), L.tpcx_profile(tmp_path / 's1.gz', {'ST000', 'ST001'})
    assert a['nested_hash'] == b['nested_hash'] and b['events'] == 5 * 3 * 12 and b['padding_lengths'] == [900]


# ------------------------------------------------------------------ real Step 3 results
@pytest.mark.parametrize('name,bench', [('04_iot_nested_validation.json', 'iot'), ('06_tpcx_nested_validation.json', 'tpcx'),
                                        ('08_tsbs_nested_validation.json', 'tsbs')])
def test_generated_scales_counts_nested_and_query_compatibility(name, bench):
    v = j(name)
    if v is None:
        pytest.skip('validate phase not run yet')
    gen = {k: s for k, s in v['scales'].items() if s.get('status') == 'VALIDATED'}
    assert gen
    for k, s in gen.items():
        assert all(s['count_checks'].values()), (bench, k, s['count_checks'])
        assert s['query_compatibility']['status'] == 'PASS', (bench, k)
        if bench != 'tsbs':
            assert s['NESTED_SCALE'] == 'PASS', (bench, k)


def test_iot_q1_sensitivity_metadata_keeps_i00_primary():
    v = j('04_iot_nested_validation.json')
    if v is None:
        pytest.skip('validate phase not run yet')
    q = v['q1_sensitivity']
    assert 'Q1_I00' in q['Q1_PRIMARY_SET'] and 'Q1_I00' not in q['Q1_NONEMPTY_DIAGNOSTIC_SET']
    assert q['Q1_I00']['kept_unchanged'] and q['benchmark_run'] is False and v['query_instances']['regenerated'] is False


def test_tpcx_cardinality_growth_is_proportional_to_stations():
    v = j('06_tpcx_nested_validation.json')
    if v is None:
        pytest.skip('validate phase not run yet')
    for s in v['scales'].values():
        if s.get('status') == 'VALIDATED':
            assert s['query_compatibility']['cardinality_proportional_to_stations'] and s['query_compatibility']['file_counts_equal_oracle']


# ------------------------------------------------------------------ guards
def test_no_protected_artifact_mutation():
    b = j('11_protected_hashes_before.json')
    import importlib.util
    spec = importlib.util.spec_from_file_location('s2', REPO / 'scales_benchmarks/tsdb/step02_contracts/run_step02_contracts.py')
    S2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(S2)
    now = S2.protected_hashes()
    for k, v in b['categories'].items():
        assert now[k]['aggregate_sha256'] == v['aggregate_sha256'], k


def test_no_cassandra_container_started():
    """Scoped to Step 3: the snapshot recorded at the END of Step 3 (12_protected_hashes_after.json) shows no Cassandra
    container created or started during the step (Step 4 legitimately starts its own campaign containers)."""
    after = j('12_protected_hashes_after.json')['comparison']
    assert after['new_cassandra_containers'] == [] and after['newly_running_cassandra_containers'] == []


def test_no_latency_output_generated():
    bad = {'raw_latencies.csv', 'raw_reads.csv', 'summaries.json', 'latency.csv'}
    for root in (HERE, REPO / 'scales_benchmarks_data'):
        if root.exists():
            assert not {p.name for p in root.rglob('*')} & bad
    for n in ('13_step03_summary.json', '10_cross_scale_validation.csv', '09_dataset_storage_summary.csv'):
        p = HERE / n
        if p.exists():
            t = p.read_text().lower()
            assert 'p95' not in t and 'p99' not in t and 'latency_ms' not in t and 'throughput' not in t
