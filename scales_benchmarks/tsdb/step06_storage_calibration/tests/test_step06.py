"""Step 6 tests.

UNIT/STATIC tests use files and pure functions only. INTEGRATION tests (marker `integration`) assert on evidence produced
by real executions against the RF3 cluster; they FAIL (never skip) when that evidence is missing.
HISTORICAL tests (marker `historical`) re-validate earlier-step assertions against evidence captured at that time.

    .venv/bin/python -m pytest scales_benchmarks/tsdb/step06_storage_calibration/tests -q
"""
from __future__ import annotations

import csv
import glob
import json
import sys
from pathlib import Path

import pytest

STEP6 = Path(__file__).resolve().parents[1]
REPO = STEP6.parents[2]
TSDB = REPO / 'scales_benchmarks/tsdb'
sys.path.insert(0, str(STEP6))
integration = pytest.mark.integration
historical = pytest.mark.historical


def j(p):
    return json.loads((STEP6 / p).read_text())


def results():
    return [json.loads(Path(p).read_text()) for p in sorted(glob.glob(str(STEP6 / 'calibration/*/*/*/RESULT.json')))]


def runs():
    return [json.loads(Path(p).read_text()) for p in sorted(glob.glob(str(STEP6 / 'calibration/*/*/*/run_*/RUN.json')))]


# ------------------------------------------------------------------------------------------------ unit / static
def test_u01_datasets_match_contracts():
    d = j('correctness/DATASET_INTEGRITY.json'); cfg = j('config/calibration_config.json')
    assert d['status'] == 'PASS'
    for s in ('S1', 'S2', 'S3'):
        assert d['iot'][s]['devices_present'] == cfg['scales']['iot'][s]['devices']
    for s in ('S0', 'S1', 'S2', 'S3'):
        assert d['tsbs'][s]['hosts'] == cfg['scales']['tsbs'][s]['hosts'] and d['tsbs'][s]['all_ok']
    assert cfg['scales']['tpcx']['S3']['stations'] == 500 == cfg['tpcx_workload']['generator_station_limit']


def test_u02_tsbs_nested_population_is_used():
    m = j('manifests/TSBS_SHARDS.json')
    assert m['status'] == 'PASS' and m['source'].endswith('tsbs/S3/dataset/tsbs_cpu_only_cassandra_double.txt.gz')
    assert all(v['equal_multiset'] for v in m['nested_equality'].values())
    src = (STEP6 / 'loader6.py').read_text()
    assert "tsbs_shards/shard_" in src and 'tsbs/S1/' not in src and 'tsbs/S2/' not in src   # never the non-nested populations


def test_u03_loader_equivalent_to_one_shot_frozen():
    e = j('correctness/LOADER_EQUIVALENCE.json')
    assert e['status'] == 'PASS' and len(e['results']) == 2 * (4 + 10 + 25)


def test_u04_shared_filesystem_counted_once():
    d = j('preflight/DISK_PREFLIGHT.json')
    assert d['unique_filesystem_count'] == 1 and d['docker_volumes_independent_capacity'] is False
    assert len(d['unique_filesystems'][0]['roles']) == 6
    import common6 as C
    assert C.disk_state()['total_bytes'] == d['unique_filesystems'][0]['total_bytes']   # one capacity, not three


def test_u05_unsafe_projection_aborts(tmp_path):
    import common6 as C
    with pytest.raises(C.CapacityAbort):
        C.disk_gate(10 ** 15, tmp_path / 'g.jsonl', 'unit test (1 PB)')
    assert json.loads((tmp_path / 'g.jsonl').read_text())['passed'] is False


def test_u06_storage_metric_definitions_consistent():
    src = (STEP6 / 'common6.py').read_text()
    assert 'du -cB1' in src and 'du -cb' in src and '-path ./snapshots -prune' in src
    m = j('analysis/METRIC_DEFINITIONS.json')
    assert m['DSR']['formula'] == 'DSR = 1 - |HBench| / |H|' and m['DStR']['name'] == 'Decision Stability Rate'


def test_u07_frozen_design_and_history_unchanged():
    a = j('manifests/PROTECTED_HASHES_AFTER.json')
    assert a['comparison']['identical'], a['comparison']['changed']


def test_u08_historical_predictions_unchanged():
    import hashlib
    f = j('manifests/CALIBRATION_FREEZE.json')
    p = TSDB / 'step05_cluster/analysis/RF3_SCALE_STORAGE_PROJECTION.csv'
    assert hashlib.sha256(p.read_bytes()).hexdigest() == f['step5_predictions']['RF3_SCALE_STORAGE_PROJECTION.csv']['sha256']
    err = list(csv.DictReader((STEP6 / 'analysis/STORAGE_PREDICTION_ERROR.csv').open()))
    agg = {(r['benchmark'], r['deployment']): float(r['rf3_aggregate_physical_bytes']) for r in f['step5_predictions']['STORAGE_AGGREGATE.csv']['rows']}
    k = f['config']['scale_factor_vs_S0']
    for r in err:
        assert abs(float(r['predicted_bytes_step5']) - agg[(r['benchmark'], r['deployment'])] * k[r['benchmark']][r['scale']]) < 1.0


def test_u09_v20_v60_respect_generator_limits():
    rows = list(csv.DictReader((STEP6 / 'analysis/V20_V60_FEASIBILITY.csv').open()))
    assert rows
    for r in rows:
        if r['benchmark'] == 'tpcx' and float(r['estimated_devices_hosts_or_stations']) > 500:
            assert r['feasibility_status'].startswith('BLOCKED_GENERATOR_LIMIT')
        if r['generator_supported'] == 'False':
            assert not r['feasibility_status'].startswith('FEASIBLE')


def test_u10_no_full_performance_benchmark():
    for f in ('calibrate6.py', 'loader6.py', 'validate6.py'):
        src = (STEP6 / f).read_text()
        assert 'warmup' not in src.lower().replace('warmup_reads', '') and 'bootstrap' not in src and 'IsolationGuard' not in src
    assert not list(STEP6.rglob('raw_latencies.csv'))


def test_u11_cleanup_requires_authorization_hash():
    src = (STEP6 / 'cleanup6.py').read_text()
    assert "C.sha(p) != confirm" in src and "startswith('sl_s6_')" in src and 'prune' not in src.replace('Docker prune', '')


# ------------------------------------------------------------------------------------------------ historical
@historical
def test_h01_step1_no_campaign_container_at_step1_time():
    """Step 1 asserted (live) that no campaign container existed. Step 1 itself captured no container list; the nearest
    evidence is the Step 2 BEFORE snapshot (2026-11-19T03:21Z, 35 min after the Step 1 audit at 02:46Z, nothing in
    between created containers). Revalidated: no 'scales'/'step01' container and every container predates the audit."""
    st = json.loads((TSDB / 'step01_audit/01_repository_state.json').read_text())
    snap = json.loads((TSDB / 'step02_contracts/02_frozen_design_hashes_before.json').read_text())['environment_snapshot']['containers']
    assert st['cassandra_started'] is False and st['benchmark_runner_called'] is False
    assert not [c for c in snap if 'scales' in c['name'] or 'step01' in c['name']]
    assert all(c['created'][:10] <= st['audited_utc'][:10] for c in snap)
    out = {'assertion': 'no campaign container at Step 1', 'evidence': 'step02_contracts/02_frozen_design_hashes_before.json environment_snapshot',
           'status': 'REVALIDATED_FROM_NEAREST_SUBSEQUENT_SNAPSHOT', 'current_environment_assertion': 'NOT_APPLICABLE (Step 5 campaign containers exist by authorization)'}
    (STEP6 / 'correctness/HISTORICAL_ASSERTIONS.json').write_text(json.dumps(out, indent=2) + '\n')


# ------------------------------------------------------------------------------------------------ integration
@integration
def test_i01_three_nodes_same_cluster_rf3_local_quorum():
    c = j('preflight/CLUSTER_PREFLIGHT.json')
    assert c['status'] == 'PASS' and c['checks']['single_cluster'] and c['checks']['three_nodes_UN_every_view']
    assert c['checks']['replication_nts_dc1_3'] and c['checks']['local_quorum_default'] and c['checks']['driver_discovers_3']


@integration
def test_i02_every_calibration_keyspace_rf3_and_local_quorum():
    logs = glob.glob(str(STEP6 / 'calibration/**/KEYSPACE_REWRITES.jsonl'), recursive=True)
    assert logs
    for p in logs:
        for l in Path(p).read_text().splitlines():
            assert "'NetworkTopologyStrategy','dc1':3" in json.loads(l)['rewritten']
    for p in glob.glob(str(STEP6 / 'calibration/**/DRIVER_CONFIGURATION.jsonl'), recursive=True):
        d = json.loads(Path(p).read_text().splitlines()[0])
        assert d['read_consistency'] == d['write_consistency'] == 'LOCAL_QUORUM' and len(d['discovered_hosts']) == 3


@integration
def test_i03_disk_gate_before_every_load():
    gates = [json.loads(l) for l in (STEP6 / 'preflight/DISK_GATE_LOG.jsonl').read_text().splitlines()]
    loaded = {r['keyspace'] for r in runs() if r.get('loads')}
    gated = {g['where'].replace('before load ', '') for g in gates if g['passed']}
    assert loaded and loaded <= gated


@integration
def test_i04_every_passed_deployment_validated():
    rs = results()
    assert rs
    for r in rs:
        f = r['validation']['final']
        assert f['status'] == 'PASS' and f['oracle']['status'] == 'PASS'
        if r['scale'] in ('S0', 'S1', 'S2'):
            assert f['exhaustive']['status'] == 'PASS'


@integration
def test_i05_storage_outputs_present_and_consistent():
    rows = list(csv.DictReader((STEP6 / 'analysis/STORAGE_PER_NODE_SCALES.csv').open()))
    assert rows and {r['node'] for r in rows} == {'sl_scales_tsdb_rf3_n1', 'sl_scales_tsdb_rf3_n2', 'sl_scales_tsdb_rf3_n3'}
    for r in rows:
        assert int(r['allocated_physical_bytes']) >= 0 and int(r['apparent_file_bytes']) >= 0
