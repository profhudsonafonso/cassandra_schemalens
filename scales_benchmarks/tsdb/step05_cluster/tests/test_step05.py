"""Step 5 tests. Unit/static tests read only files; tests marked INTEGRATION assert on evidence produced by live
cluster executions (they fail, never silently pass, when that evidence is missing).

    .venv/bin/python -m pytest scales_benchmarks/tsdb/step05_cluster/tests -q
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

import pytest

STEP5 = Path(__file__).resolve().parents[1]
REPO = STEP5.parents[2]
STEP4 = REPO / 'scales_benchmarks/tsdb/step04_single_node'
CFG = json.loads((STEP5 / 'config/cluster_config.json').read_text())
integration = pytest.mark.integration


def j(p):
    return json.loads((STEP5 / p).read_text())


def rng(s):
    a, b = s.split('-'); return set(range(int(a), int(b) + 1))


# ----------------------------------------------------------------------------------------------- unit / static
def test_01_cluster_config_three_nodes_same_image_rf3():
    assert len(CFG['nodes']) == 3 and len({n['ip'] for n in CFG['nodes']}) == 3
    assert CFG['image'] == 'cassandra@sha256:25f6a4d5c258fa7295cb4f4ccd7d94a21e565a1040ba1c205455fc11ff8041fc'
    assert CFG['replication'] == {'class': 'NetworkTopologyStrategy', 'dc1': 3}
    assert CFG['consistency'] == {'read': 'LOCAL_QUORUM', 'write': 'LOCAL_QUORUM'}
    assert all(n['memory'] == '6g' and n['heap'] == '2G' for n in CFG['nodes'])


def test_02_no_cpu_overlap_between_nodes_client_and_monitor():
    sets = [rng(n['cpuset']) for n in CFG['nodes']] + [set(CFG['client_cpu_affinity']), set(CFG['monitoring_cpu_affinity'])]
    for i in range(len(sets)):
        for k in range(i + 1, len(sets)):
            assert not sets[i] & sets[k]
    assert all(len(rng(n['cpuset'])) == 4 for n in CFG['nodes'])


def test_03_preflight_files_and_environment_classification():
    hw = j('preflight/HARDWARE_PREFLIGHT.json'); dk = j('preflight/DISK_PREFLIGHT.json')
    for k in ('resource_policy', 'per_node_cpu', 'per_node_ram', 'per_node_heap', 'aggregate_cluster_resources', 'client_resources', 'resource_overlap'):
        assert k in hw
    assert hw['resource_overlap']['none'] and dk['independent_physical_capacity'] is False
    assert dk['unique_filesystem_count'] == 1 and dk['status'] == 'PASS'


def test_04_keyspace_rewrite_regex():
    q = "CREATE KEYSPACE x WITH replication = {'class':'SimpleStrategy','replication_factor':1}"
    new = re.sub(r"WITH\s+replication\s*=\s*\{[^}]*\}", "WITH replication = {'class':'NetworkTopologyStrategy','dc1':3}", q, flags=re.I)
    assert new.endswith("{'class':'NetworkTopologyStrategy','dc1':3}") and 'SimpleStrategy' not in new


def test_05_cleanup_requires_confirm_and_label():
    src = (STEP5 / 'cluster/cluster_ctl.py').read_text()
    assert "'--confirm' not in sys.argv" in src and "labels.get('campaign') != CFG['campaign_label']" in src
    assert 'prune' not in src and 'rm -rf' not in src


def test_06_protocol_frozen_and_inherits_step4():
    fz = j('manifests/PROTOCOL_FREEZE.json'); s4 = json.loads((STEP4 / 'manifests/PROTOCOL_FREEZE.json').read_text())
    assert fz['status'].startswith('FROZEN') and fz['inherits']['iot'] == s4['iot'] and fz['inherits']['tpcx'] == s4['tpcx']
    assert fz['inherits']['tsbs'] == s4['tsbs_nested']


def test_07_protected_hashes_unchanged():
    a = j('manifests/PROTECTED_HASHES_AFTER.json')
    assert a['comparison']['identical'], a['comparison']['changed']


# ----------------------------------------------------------------------------------------------- integration (live evidence)
@integration
def test_08_cluster_validation_pass():
    v = j('cluster/CLUSTER_VALIDATION.json')
    assert v['status'] == 'PASS' and all(v['checks'].values()) and v['environment_class'] == 'SINGLE_HOST_MULTI_CONTAINER'
    assert v['independent_physical_hosts'] is False and v['shared_physical_storage'] is True


@integration
def test_09_replication_three_distinct_replicas():
    r = j('cluster/REPLICATION_VALIDATION.json')
    assert r['status'] == 'PASS' and all(len(set(e)) == 3 for e in r['endpoints'].values())


@integration
def test_10_driver_three_hosts_local_quorum_every_run():
    logs = list(STEP5.glob('**/*_adapter_logs/DRIVER_CONFIGURATION.jsonl'))
    assert logs
    for p in logs:
        d = json.loads(p.read_text().splitlines()[0])
        assert len(d['discovered_hosts']) == 3 and d['read_consistency'] == d['write_consistency'] == 'LOCAL_QUORUM'
        assert 'TokenAware' in d['load_balancing_policy'] and d['local_dc'] == 'dc1'


@integration
def test_11_all_benchmark_keyspaces_rf3():
    for p in STEP5.glob('**/*_adapter_logs/KEYSPACE_REWRITES.jsonl'):
        for line in p.read_text().splitlines():
            assert "'NetworkTopologyStrategy','dc1':3" in json.loads(line)['rewritten']
    legacy = [json.loads(l) for p in STEP5.glob('**/*_adapter_logs/LEGACY_SETTERS.jsonl') for l in p.read_text().splitlines()]
    assert all(x['setter'] != 'default_consistency_level' or x['applied_as'].startswith('IGNORED') for x in legacy)


@integration
def test_12_correctness_gate_pass_all_benchmarks():
    g = json.loads((STEP5 / 'correctness/CORRECTNESS_GATE.json').read_text())
    assert all(g[b]['gate'] == 'PASS' for b in ('iot', 'tpcx', 'tsbs'))


@integration
def test_13_benchmarks_complete_with_storage_and_projection():
    for p in ('benchmark/iot/run1', 'benchmark/tpcx/run1', 'benchmark/tsbs/nested_run1'):
        st = json.loads((STEP5 / p / 'status.json').read_text())
        assert st.get('phase') in ('done', 'complete', 'finished') or st.get('status') == 'COMPLETE', (p, st.get('phase'))
    rows = list(csv.DictReader((STEP5 / 'analysis/STORAGE_PER_NODE.csv').open()))
    assert {r['node'] for r in rows} == {n['name'] for n in CFG['nodes']}
    proj = list(csv.DictReader((STEP5 / 'analysis/RF3_SCALE_STORAGE_PROJECTION.csv').open()))
    assert all(r['label'] == ('MEASURED' if r['scale'] == 'S0' else 'EXTRAPOLATION_FROM_MEASURED_S0_RF3') for r in proj)
