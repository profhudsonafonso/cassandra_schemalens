"""Step 6 capacity analysis: V20/V60 feasibility (scenarios A/B/C) and Step 7 requirements. Paper analysis only:
no quota, loopback filesystem, partition or new host is created.

    python capacity6.py      (after analyze6.py)
Outputs: analysis/V20_V60_FEASIBILITY.csv, analysis/V20_V60_INFRASTRUCTURE_OPTIONS.md, analysis/STEP7_REQUIREMENTS.csv

Definitions (per node; RF3 => every node holds one full replica):
  occupancy(node)  = physical reference keyspace bytes on the node (allocated, du -B1, snapshots excluded)
                     / declared usable data-volume capacity of the node
  numerator source = measured bytes per logical unit of the REFERENCE deployment at the largest completed scale
                     (per node = aggregate / 3), extrapolated linearly in logical units (label EXTRAPOLATION)
  comparison check = the LARGEST deployment of the frozen comparison universe at the same logical dataset must also fit:
                     largest_per_node x (1 + compaction headroom) + commitlog_per_node <= capacity - volume reserve
Generator / contract limits: TPCx <= 500 stations (frozen generator); IoT <= 9 000 devices and TSBS <= 40 000 hosts under
the frozen S0-S3 contracts (larger datasets would need new generation, which Step 6 must not do).
"""
from __future__ import annotations

import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEP6 = HERE.parent
sys.path.insert(0, str(STEP6))
import common6 as C  # noqa: E402

ORDER = ['S0', 'S1', 'S2', 'S3']
REF = {'iot': 'BASELINE_ORIGINAL', 'tpcx': 'b_tpcx_logical_raw', 'tsbs': 'B_tsbs_series_bigint'}
UNIT_PER_ENTITY = {'iot': 6000, 'tpcx': 1890, 'tsbs': 2160}            # metric cells / device, events / station, cells / host
ENTITY = {'iot': 'devices', 'tpcx': 'stations', 'tsbs': 'hosts'}
MAX_ENTITIES = {'iot': (9000, 'BLOCKED_SCALE_CONTRACT (IoT > 9 000 devices needs new generation beyond the frozen S3 contract)'),
                'tpcx': (500, 'BLOCKED_GENERATOR_LIMIT (frozen generator: 1 <= stations <= 500 with the frozen 630-step horizon)'),
                'tsbs': (40000, 'BLOCKED_SCALE_CONTRACT (TSBS > 40 000 hosts exceeds the S3 master population)')}
HEADROOM = C.CFG['projection_for_gate']['compaction_headroom']
CL_NODE = C.CFG['projection_for_gate']['commitlog_peak_bytes_cluster'] / 3
GB = 1e9


def rcsv(p):
    with Path(p).open() as f:
        return list(csv.DictReader(f))


def wcsv(name, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with (HERE / name).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


def basis():
    """Per benchmark: largest completed scale, reference and largest-deployment bytes/unit/node, measured."""
    agg = [r for r in rcsv(HERE / 'STORAGE_AGGREGATE_SCALES.csv') if r['phase'] in ('after_load', 'after_ingestion')]
    out = {}
    for b in ('iot', 'tpcx', 'tsbs'):
        rows = [r for r in agg if r['benchmark'] == b]
        if not rows:
            continue
        done = [s for s in ORDER if any(r['scale'] == s and r['deployment'] == REF[b] for r in rows)]
        s = done[-1]; at = [r for r in rows if r['scale'] == s]
        full = len({r['deployment'] for r in at}) == len({r['deployment'] for r in rows})
        ref = next(r for r in at if r['deployment'] == REF[b])
        big = max(at, key=lambda r: float(r['aggregate_allocated_bytes']))
        units = float(ref['logical_units'])
        out[b] = {'scale': s, 'universe_complete_at_scale': full, 'logical_units': units,
                  'ref_bpu_node': float(ref['aggregate_allocated_bytes']) / 3 / units,
                  'largest_deployment': big['deployment'], 'largest_bpu_node': float(big['aggregate_allocated_bytes']) / 3 / units,
                  'largest_over_ref': float(big['aggregate_allocated_bytes']) / float(ref['aggregate_allocated_bytes']),
                  'universe_bpu_node': sum(float(r['aggregate_allocated_bytes']) for r in at) / 3 / units}
    return out


def evaluate(b, bs, scenario, cap_node, occ, vol_reserve, shared_usable=None):
    target = occ * cap_node
    units = target / bs['ref_bpu_node']; ents = units / UNIT_PER_ENTITY[b]
    largest = bs['largest_bpu_node'] * units
    peak_node = largest * (1 + HEADROOM) + CL_NODE + 0.02 * largest
    fits_volume = peak_node + target * 0 <= cap_node - vol_reserve
    gen_ok = ents <= MAX_ENTITIES[b][0]
    status = []
    if not gen_ok:
        status.append(MAX_ENTITIES[b][1].split(' ')[0])
    if not fits_volume:
        status.append('INFEASIBLE_LARGEST_DEPLOYMENT_EXCEEDS_VOLUME')
    if shared_usable is not None and 3 * peak_node > shared_usable:
        status.append('INFEASIBLE_SHARED_SSD_CAPACITY')
    add = max(0.0, 3 * peak_node - shared_usable) if shared_usable is not None else max(0.0, peak_node - (cap_node - vol_reserve))
    return {'benchmark': b, 'reference_deployment': REF[b], 'infrastructure_scenario': scenario, 'physical_capacity_per_node': cap_node,
            'target_occupancy': occ, 'target_reference_bytes_per_node': target, 'estimated_logical_units': units,
            'estimated_devices_hosts_or_stations': ents, 'entity': ENTITY[b], 'generator_supported': gen_ok,
            'largest_deployment': bs['largest_deployment'], 'largest_deployment_estimated_bytes': largest * 3,
            'largest_deployment_estimated_bytes_per_node': largest, 'expected_peak_bytes': peak_node * 3, 'expected_peak_bytes_per_node': peak_node,
            'operational_reserve': vol_reserve if shared_usable is None else C.disk_state()['reserve_bytes'],
            'additional_disk_required': add, 'feasibility_status': 'FEASIBLE' if not status else '+'.join(status),
            'basis': f"measured {bs['scale']} RF3 allocated bytes (reference and largest deployment), linear in logical units",
            'label': 'EXTRAPOLATION_FROM_MEASURED' if units > bs['logical_units'] * 1.001 else 'WITHIN_MEASURED_RANGE'}


def max_feasible_occupancy(b, bs, cap_node, vol_reserve, shared_usable=None):
    """Largest occupancy for which the largest deployment still fits (volume and shared SSD), generator ignored."""
    avail_node = cap_node - vol_reserve - CL_NODE
    if shared_usable is not None:
        avail_node = min(avail_node, shared_usable / 3 - CL_NODE)
    units = max(0.0, avail_node) / (bs['largest_bpu_node'] * (1 + HEADROOM + 0.02))
    return units * bs['ref_bpu_node'] / cap_node, units


def main():
    bs = basis(); d = C.disk_state(); usable = d['usable_above_reserve_bytes']; fs = d['total_bytes']
    rows, md = [], []
    qmax = usable / 3                                                     # three quota volumes must fit the SHARED usable space
    for b, x in bs.items():
        for occ in (0.20, 0.60):
            # A: shared SSD, no artificial limit: each node's data volume IS the whole shared filesystem
            rows.append(evaluate(b, x, 'A_SHARED_SSD_NO_LIMIT', fs, occ, d['reserve_bytes'], shared_usable=usable))
            # B: three genuinely capacity-limited volumes on this host (paper only), Q = usable/3, 10% volume reserve
            rows.append(evaluate(b, x, 'B_SHARED_HOST_QUOTA_LIMITED_STORAGE_EXPERIMENT', qmax, occ, 0.10 * qmax, shared_usable=usable))
            # C: independent hosts/devices (paper only): standard per-node disk sizes, 20% volume reserve, no shared SSD;
            #    entities needed for the target occupancy, generator/contract check, largest-deployment check
            for cap in (250e9, 500e9, 1000e9):
                r = evaluate(b, x, 'C_INDEPENDENT_HOSTS', cap, occ, 0.2 * cap)
                r['note'] = 'independent per-node disk (hypothetical; does not exist); 20% volume reserve'
                rows.append(r)
        occA, uA = max_feasible_occupancy(b, x, fs, d['reserve_bytes'], usable)
        occB, uB = max_feasible_occupancy(b, x, qmax, 0.1 * qmax, usable)
        md.append((b, x, occA, uA, occB, uB))
    wcsv('V20_V60_FEASIBILITY.csv', rows)
    infra_md(rows, md, d, qmax)
    step7(bs)
    print('CAPACITY6', {(r['benchmark'], r['infrastructure_scenario'][:1], r['target_occupancy']): r['feasibility_status'] for r in rows})


def gb(x):
    return f'{x / GB:,.1f}'.replace(',', 'X').replace('.', ',').replace('X', '.') + ' GB'


def infra_md(rows, md, d, qmax):
    L = ['# V20/V60 — opções de infraestrutura (Step 6)', '',
         '> Análise **no papel**. Nada foi criado: sem quotas, sem filesystems loopback, sem partições, sem hosts novos. '
         'Numerador = bytes alocados da keyspace de **referência** por nó (RF3 ⇒ cada nó guarda uma réplica completa); '
         'denominador = capacidade declarada do volume de dados do nó. Números fora da faixa medida são EXTRAPOLAÇÃO linear.', '',
         f"Host atual: SSD único compartilhado de {gb(d['total_bytes'])}; livre {gb(d['free_bytes'])}; reserva {gb(d['reserve_bytes'])}; "
         f"utilizável {gb(d['usable_above_reserve_bytes'])}. Os 3 volumes Docker **não** são capacidade independente.", '',
         '| benchmark | cenário | ocupação | capacidade/nó | referência/nó alvo | entidades necessárias | maior deployment/nó | pico/nó | status |',
         '|---|---|---|---|---|---|---|---|---|']
    for r in rows:
        L.append(f"| {r['benchmark']} | {r['infrastructure_scenario'][:1]} | {r['target_occupancy']:.0%} | {gb(r['physical_capacity_per_node'])} | "
                 f"{gb(r['target_reference_bytes_per_node'])} | {r['estimated_devices_hosts_or_stations']:,.0f} {r['entity']} | "
                 f"{gb(r['largest_deployment_estimated_bytes_per_node'])} | {gb(r['expected_peak_bytes_per_node'])} | {r['feasibility_status']} |")
    L += ['', '## Dataset máximo do contrato × ocupação', '',
          '| benchmark | entidades máx. (contrato/gerador) | referência/nó no máximo | disco/nó em que isso seria V20 | V60 |', '|---|---|---|---|---|']
    for b, x, oa, ua, ob, ub in md:
        ref = x['ref_bpu_node'] * MAX_ENTITIES[b][0] * UNIT_PER_ENTITY[b]
        L.append(f"| {b} | {MAX_ENTITIES[b][0]:,} {ENTITY[b]} | {gb(ref)} | {gb(ref / 0.2)} | {gb(ref / 0.6)} |")
    L += ['', 'Nesses discos minúsculos o commitlog (até 8 GiB por nó) e a folga de compactação do maior deployment já não cabem: '
          'com os datasets permitidos pelo contrato, V20/V60 só seriam "atingidos" em volumes artificialmente pequenos, '
          'dominados por overhead fixo — não é um cenário de ocupação representativo.', '',
          '## Ocupação máxima viável hoje (ignorando o limite do gerador)', '',
          '| benchmark | base medida | ref/maior | A: ocupação máx. do SSD | B: ocupação máx. por volume de ' + gb(qmax) + ' |', '|---|---|---|---|---|']
    for b, x, oa, ua, ob, ub in md:
        L.append(f"| {b} | {x['scale']} | maior = {x['largest_deployment']} ({x['largest_over_ref']:.2f}× ref) | {oa:.2%} | {ob:.2%} |")
    L += ['', '**Cenário A** (SSD compartilhado, sem limite): o volume de dados de cada nó é o filesystem inteiro, então 20% exigiria '
          '~201 GB de referência **por nó** (~603 GB no host), mais o maior deployment com folga de compactação: inviável neste host.',
          '', f'**Cenário B** (`SHARED_HOST_QUOTA_LIMITED_STORAGE_EXPERIMENT`, só no papel): três volumes de no máximo {gb(qmax)} '
          '(a soma tem de caber no utilizável compartilhado). O limite efetivo vem do **maior** deployment com folga de compactação de 100% '
          '(STCS) e commitlog de 8 GiB por nó; a ocupação da referência fica limitada pela razão maior/referência.',
          '', '**Cenário C** (hosts/discos independentes, hipotéticos): para discos de 250 GB, 500 GB e 1 TB por nó, quantas entidades '
          'seriam necessárias para a referência ocupar 20%/60%, se o gerador/contrato permite, e se o maior deployment cabe com folga de '
          'compactação e reserva de 20%. Excluir o maior deployment para caber mudaria o universo de comparação (não permitido).',
          '', 'Ocupação de V20/V60 não foi "atingida" dividindo bytes por uma quota inventada: nenhuma das linhas acima é medição de ocupação.']
    (HERE / 'V20_V60_INFRASTRUCTURE_OPTIONS.md').write_text('\n'.join(L) + '\n')


def step7(bs):
    """Step 7 operational estimates per benchmark/scale from measured write throughput and storage (not latency results)."""
    ops = rcsv(HERE / 'LOAD_OPERATIONAL_METRICS.csv'); agg = [r for r in rcsv(HERE / 'STORAGE_AGGREGATE_SCALES.csv') if r['phase'] in ('after_load', 'after_ingestion')]
    k = C.CFG['scale_factor_vs_S0']; rows = []
    for b in ('iot', 'tpcx', 'tsbs'):
        o = [r for r in ops if r['benchmark'] == b]
        if not o:
            continue
        done = [s for s in ORDER if any(r['scale'] == s for r in o)]; s0 = done[-1]
        wps = sum(float(r['writes_total']) for r in o if r['scale'] == s0) / sum(float(r['load_seconds_total']) for r in o if r['scale'] == s0)
        writes = sum(float(r['writes_total']) for r in o if r['scale'] == s0)
        uni = sum(float(r['aggregate_allocated_bytes']) for r in agg if r['benchmark'] == b and r['scale'] == s0)
        largest = max(float(r['aggregate_allocated_bytes']) for r in agg if r['benchmark'] == b and r['scale'] == s0)
        for s in ORDER:
            f = k[b][s] / k[b][s0]
            rows.append({'benchmark': b, 'scale': s, 'basis_scale': s0, 'label': 'MEASURED' if s in done else 'EXTRAPOLATION_FROM_MEASURED',
                         'universe_writes': writes * f, 'measured_writes_per_second': wps, 'estimated_load_hours_universe': writes * f / wps / 3600,
                         'universe_aggregate_bytes': uni * f, 'largest_deployment_aggregate_bytes': largest * f,
                         'peak_one_deployment_at_a_time_bytes': largest * f * (1 + HEADROOM) + 3 * CL_NODE,
                         'peak_universe_retained_bytes': uni * f + largest * f * HEADROOM + 3 * CL_NODE,
                         'note': 'loader = 4 concurrent client processes (Step 6); Step 7 latency windows are additional and not estimated from latency here'})
    wcsv('STEP7_REQUIREMENTS.csv', rows)


if __name__ == '__main__':
    main()
