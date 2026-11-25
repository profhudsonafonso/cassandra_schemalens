"""Step 4 preflight: disk identity/capacity (deduplicated by device) and improved RF1/RF3 capacity projections.

    python preflight.py disk                 # DISK_PREFLIGHT.json
    python preflight.py capacity             # CAPACITY_PROJECTION_RF1_RF3.csv + CAPACITY_SUMMARY_PT.md
    python preflight.py check <bytes>        # gate used before every deployment load / repetition (exit 3 if unsafe)

Projections are ESTIMATES (labelled) until Step 4C measures Cassandra storage; S1-S3 are extrapolations.
"""
from __future__ import annotations

import csv
import gzip
import json
import os
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEP = HERE.parent
REPO = STEP.parents[2]
DATA = REPO / 'scales_benchmarks_data'
GiB = 1024 ** 3
LABEL = 'ESTIMATE_UNTIL_PHYSICALLY_MEASURED'
SCALE_FACTOR = {'iot': {'S0': 1, 'S1': 10, 'S2': 100, 'S3': 1000},
                'tpcx': {'S0': 1, 'S1': 10, 'S2': 100, 'S3': 250},           # S3 = 500 stations (native limit)
                'tsbs': {'S0': 1, 'S1': 10, 'S2': 100, 'S3': 1000}}
COMPACTION_HEADROOM = 1.0       # STCS may temporarily need up to the size of the compacting SSTables again (planning factor)
COMMITLOG_PEAK = 8 * GiB        # Cassandra 4.1 default commitlog_total_space upper bound (min(8 GiB, 1/4 volume))


def now():
    return datetime.now(timezone.utc).isoformat()


def reserve(total):
    return max(20 * GiB, int(0.2 * total))


def fs_of(path):
    p = Path(path)
    while True:                       # nearest existing AND readable ancestor (Docker's root dir is root-only)
        try:
            if p.exists():
                os.statvfs(p); break
        except PermissionError:
            pass
        p = p.parent
    st = os.statvfs(p)
    src = subprocess.run(['df', '--output=source,target', str(p)], capture_output=True, text=True).stdout.splitlines()[-1].split()
    return {'path': str(path), 'resolved': str(p), 'st_dev': os.stat(p).st_dev, 'device': src[0], 'mount': src[1],
            'total_bytes': st.f_blocks * st.f_frsize, 'free_bytes': st.f_bavail * st.f_frsize}


def docker_root():
    r = subprocess.run(['docker', 'info', '--format', '{{.DockerRootDir}}'], capture_output=True, text=True)
    return r.stdout.strip() or '/var/lib/docker'


def disk():
    roles = {'dataset_root': DATA, 'docker_root_dir': docker_root(),
             'cassandra_data_volume': docker_root() + '/volumes (anonymous volume of the cassandra image; no bind mounts in protocol v1)',
             'commitlog': docker_root() + '/volumes (same anonymous volume, /var/lib/cassandra/commitlog)',
             'temporary_files': '/tmp', 'benchmark_outputs': STEP}
    entries = {}
    for role, p in roles.items():
        path = str(p).split(' (')[0]
        e = fs_of(path); e['note'] = str(p)[len(path):].strip(' ()') or None
        entries[role] = e
    uniq = {}
    for role, e in entries.items():
        u = uniq.setdefault((e['st_dev'], e['device']), {'device': e['device'], 'mount': e['mount'], 'total_bytes': e['total_bytes'],
                                                          'free_bytes': e['free_bytes'], 'roles': []})
        u['roles'].append(role)
    fss = list(uniq.values())
    for f in fss:
        f['reserve_bytes'] = reserve(f['total_bytes']); f['usable_above_reserve_bytes'] = f['free_bytes'] - f['reserve_bytes']
    out = {'created_utc': now(), 'roles': entries, 'unique_filesystems': fss, 'unique_filesystem_count': len(fss),
           'note': 'capacity is counted once per physical filesystem (st_dev/device); several paths on one SSD are ONE capacity',
           'reserve_rule': 'max(20 GiB, 20% of filesystem capacity) + projected peak (flush/compaction) must remain available',
           'foreign_containers': containers()}
    (HERE / 'DISK_PREFLIGHT.json').write_text(json.dumps(out, indent=2, sort_keys=True) + '\n')
    print('unique filesystems:', [(f['device'], f['free_bytes'] // GiB, f['roles']) for f in fss])
    return out


def containers():
    r = subprocess.run(['docker', 'ps', '-a', '--format', '{{.Names}}\t{{.Image}}\t{{.Status}}'], capture_output=True, text=True)
    return [dict(zip(('name', 'image', 'status'), l.split('\t'))) for l in r.stdout.splitlines()]


def check(needed):
    """Return (ok, info): free - needed must stay >= reserve on the filesystem holding Docker volumes."""
    f = fs_of(docker_root())
    ok = f['free_bytes'] - int(needed) >= reserve(f['total_bytes'])
    return ok, {'free_bytes': f['free_bytes'], 'needed_bytes': int(needed), 'reserve_bytes': reserve(f['total_bytes']), 'ok': ok, 'utc': now()}


# ------------------------------------------------------------------------------------------------ capacity
def gz_len(p):
    n = 0
    with gzip.open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 22), b''):
            n += len(c)
    return n


def read_csv(p):
    with Path(p).open() as f:
        return list(csv.DictReader(f))


def historical_storage():
    """Measured Cassandra live bytes per deployment at S0 (V2 IoT/TPCx, V3 TSBS) -> calibration input."""
    out = {}
    iot = defaultdict(int)
    for r in read_csv(REPO / 'iot_benchmark/v2_protocolo_v1/outputs/v1_run1/storage_tables.csv'):
        iot[r['keyspace'].split('_', 4)[-1]] += int(r['space_used_live_bytes'])
    v3 = json.loads((REPO / 'iot_benchmark/v3_unified/PREREGISTRATION_V3.json').read_text())['v3_to_v2_variant']
    out['iot'] = {'source': 'iot_benchmark/v2_protocolo_v1/outputs/v1_run1/storage_tables.csv (measured, Cassandra 4.1.12, RF1, after flush)',
                  'logical_units': 54000, 'unit': 'metric cell', 'universe': {**{v2: iot[v2.lower()] for v2 in v3.values()},
                                                                              'reference': iot['reference'], 'aa_replica(TS2-U)': iot['r3h_38939db96444']}}
    tp = read_csv(REPO / 'tpcx_iot/v2_protocolo_v1/outputs/v1_run1/analysis/variant_summary.csv')
    out['tpcx'] = {'source': 'tpcx_iot/v2_protocolo_v1/outputs/v1_run1/analysis/variant_summary.csv storage_bytes_mean (after full ingestion)',
                   'logical_units': 3780, 'unit': 'event', 'universe': {r['variant']: int(float(r['storage_bytes_mean'])) for r in tp},
                   'keyspaces_per_campaign': '1 per (variant, repetition): 5 x variants (never dropped inside the run)'}
    ts = defaultdict(int)
    for r in read_csv(REPO / 'tsbs/v3_unified/benchmark/run1/storage_tables.csv'):
        ts[r['keyspace']] += int(r['space_used_live_bytes'])
    out['tsbs'] = {'source': 'tsbs/v3_unified/benchmark/run1/storage_tables.csv (measured V3, 26 variants, S0-HISTORICAL)',
                   'logical_units': 86400, 'unit': 'metric cell', 'universe': dict(ts)}
    return out


def source_bytes():
    s3 = json.loads((REPO / 'scales_benchmarks/tsdb/step03_datasets/generation_log.json').read_text())
    rows = {}
    for b, scales in (('iot', ('S0R', 'S1', 'S2', 'S3')), ('tpcx', ('S0', 'S1', 'S2', 'S3'))):
        for sid in scales:
            r = s3[f'{b}_{sid}']
            rows[(b, 'S0' if sid == 'S0R' else sid)] = (r['raw_bytes'], r['raw_bytes'] if b == 'iot' else r['uncompressed_logical_bytes'])
    man = json.loads((STEP / 'recovery/TSBS_MASTER_MANIFEST.json').read_text())
    for sid in ('S0-N', 'S1-N', 'S2-N', 'S3-N'):
        p = REPO / man['subsets'][sid]['double_path']
        rows[('tsbs', sid[:2])] = (p.stat().st_size, gz_len(p))
    return rows


def capacity(measured_override=None):
    hist = historical_storage()
    if measured_override:                     # Step 4C measured S0 storage replaces the historical calibration
        for b, v in measured_override.items():
            hist[b] = v
    src = source_bytes()
    d = fs_of(docker_root()); free = d['free_bytes']; res = reserve(d['total_bytes'])
    rows = []
    for b in ('iot', 'tpcx', 'tsbs'):
        h = hist[b]; uni = h['universe']
        steady_s0 = sum(uni.values())
        if b == 'tpcx' and not measured_override:
            steady_s0 *= 5                    # one fresh keyspace per repetition, kept during the campaign
        largest_s0 = max(uni.values())
        for sid, k in SCALE_FACTOR[b].items():
            comp, unc = src[(b, sid)]
            steady = steady_s0 * k
            peak = int(steady + COMPACTION_HEADROOM * largest_s0 * k + COMMITLOG_PEAK + 0.02 * steady)   # + benchmark outputs ~2%
            rf3_total = 3 * steady; rf3_node = steady
            rf3_peak_single_host = 3 * peak
            need_rf1 = max(0, peak + res - free); need_rf3 = max(0, rf3_peak_single_host + res - free)
            verdict = 'SAFE' if need_rf3 == 0 else ('RF1_ONLY' if need_rf1 == 0 else 'INSUFFICIENT')
            rows.append({'benchmark': b, 'scale': sid, 'scale_factor_vs_S0': k, 'source_compressed_bytes': comp, 'source_uncompressed_bytes': unc,
                         'logical_units': h['logical_units'] * k, 'logical_unit': h['unit'],
                         'bytes_per_unit_s0_measured_cassandra': round(steady_s0 / h['logical_units'], 3),
                         'deployments_in_universe': len(uni), 'estimated_steady_state_cassandra_bytes': int(steady),
                         'estimated_peak_working_bytes': peak, 'rf1_total_bytes': peak, 'rf3_total_bytes': int(rf3_total),
                         'rf3_per_node_bytes': int(rf3_node), 'rf3_single_host_peak_bytes': rf3_peak_single_host,
                         'available_disk_bytes': free, 'reserve_bytes': res,
                         'required_additional_disk_rf1_bytes': need_rf1, 'required_additional_disk_rf3_single_host_bytes': need_rf3,
                         'capacity_verdict': verdict, 'calibration': 'STEP4_MEASURED_S0' if measured_override else 'HISTORICAL_MEASURED_S0 (V2/V3)',
                         'label': LABEL})
    with (HERE / 'CAPACITY_PROJECTION_RF1_RF3.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    summary_md(rows, hist, d, res)
    return rows


def gb(x):
    return f'{x / 1e9:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.') + ' GB'


def summary_md(rows, hist, d, res):
    L = ['# Resumo de capacidade — Step 4 (RF1 / RF3)', '',
         f'> **{LABEL}.** Calibrado com o armazenamento Cassandra **medido** em S0 (V2/V3 e, após o Step 4C, a medição nova). '
         'S1–S3 são extrapolações lineares por unidade lógica; não são medições.', '',
         f"Disco (uma única capacidade física: `{d['device']}` em `{d['mount']}`, que contém dados, Docker, volumes e commitlog): "
         f"{gb(d['total_bytes'])} totais, {gb(d['free_bytes'])} livres; reserva = max(20 GiB, 20%) = {gb(res)}.", '',
         'Componentes do pico: estado estável (soma de todos os deployments do universo carregados juntos, como o harness faz) + '
         f'folga de compactação ({COMPACTION_HEADROOM:.0f}× a maior tabela/keyspace) + commitlog até {gb(COMMITLOG_PEAK)} + ~2% de saídas.', '',
         '| benchmark | escala | fonte gz | fonte descomprimida | Cassandra estável | pico RF1 | RF3 total | RF3 por nó | RF3 pico num único host | falta (RF3 único host) | veredito |',
         '|---|---|---|---|---|---|---|---|---|---|---|']
    for r in rows:
        L.append(f"| {r['benchmark']} | {r['scale']} | {gb(r['source_compressed_bytes'])} | {gb(r['source_uncompressed_bytes'])} | "
                 f"{gb(r['estimated_steady_state_cassandra_bytes'])} | {gb(r['estimated_peak_working_bytes'])} | {gb(r['rf3_total_bytes'])} | "
                 f"{gb(r['rf3_per_node_bytes'])} | {gb(r['rf3_single_host_peak_bytes'])} | {gb(r['required_additional_disk_rf3_single_host_bytes'])} | {r['capacity_verdict']} |")
    L += ['', '**Docker num único host × hosts físicos independentes.** Com 3 nós Docker no mesmo servidor, os três réplicas '
          'disputam o mesmo SSD: o requisito é o RF3 total (pico de um único host). Com 3 hosts físicos, cada nó precisa só da coluna '
          '"RF3 por nó" mais o seu próprio pico de compactação e reserva.', '',
          'Notas: (1) gzip não é preditor de armazenamento; a calibração usa bytes vivos medidos no Cassandra por unidade lógica. '
          '(2) No TSBS, a soma das duas representações gzip não é a pegada física. (3) No TPCx, a fonte S3 tem 31,4 MB comprimidos e '
          '~924 MB serializados; o harness cria um keyspace novo por (variante, repetição).', '']
    (HERE / 'CAPACITY_SUMMARY_PT.md').write_text('\n'.join(L))


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'disk':
        disk()
    elif cmd == 'capacity':
        capacity()
    elif cmd == 'check':
        ok, info = check(float(sys.argv[2])); print(json.dumps(info)); sys.exit(0 if ok else 3)
