"""Step 8D Task G - partition-growth sensitivity and replica-storage balance (offline; reuses Step 6 / Step 8A CSVs).

    python part8d.py -> PARTITION_GROWTH_SENSITIVITY.csv, REPLICA_STORAGE_BALANCE.csv, GROWTH_RULE_BOUNDARY_AUDIT.csv

Historical rule (step08 partition8.py, unchanged; pr = partition-count ratio, rr = mean-rows-per-partition ratio):
    MORE_PARTITIONS if pr > 1.5 and rr < 1.5; LARGER_PARTITIONS if rr > 1.5 and pr < 1.5; BOTH if pr > 1.5; else CONSTANT.
CONSTANT therefore means "neither ratio exceeds 1.5 in the way the branches require" - not zero growth. Boundary cases
(pr == 1.5 with rr > 1.5, rr == 1.5 with pr < 1.5) and shrinkage (ratio < 1) also fall into CONSTANT; they are audited here.
Sensitivity: continuous ratios, the share of row growth absorbed inside partitions ln(rr)/ln(rows_ratio), and the same rule with
alternative thresholds {1.1, 1.25, 2.0} plus an inclusive (>=) variant. Labelled SENSITIVITY; historical classes are kept.

Replica imbalance = (max_node_bytes - min_node_bytes) / min_node_bytes over the 3 RF3 nodes (allocated du bytes and live SSTable
bytes). min = max = 0 -> 0.0 (ZERO_BOTH); min = 0 < max -> UNDEFINED_ZERO_MIN. With RF3 on 3 nodes every node stores a full
replica, so this measures replica-copy divergence (flush/compaction state), NOT primary token-ownership balance.
"""
from __future__ import annotations

import csv
import math
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
TS = HERE.parents[1]
S6, S8 = TS / 'step06_storage_calibration', TS / 'step08_final_analysis'


def rcsv(p):
    with Path(p).open() as f:
        return list(csv.DictReader(f))


def wcsv(name, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with (HERE / name).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


def rule(pr, rr, t=1.5, inclusive=False):
    gt = (lambda a: a >= t) if inclusive else (lambda a: a > t)
    lt = (lambda a: a < t)
    return 'MORE_PARTITIONS' if gt(pr) and lt(rr) else 'LARGER_PARTITIONS' if gt(rr) and lt(pr) else 'BOTH' if gt(pr) and gt(rr) or (gt(pr) and not inclusive) else 'CONSTANT'


def orientation(table, part):
    t = table.lower()
    if 'global' in t:
        return 'GLOBAL_TIME_BUCKET (metric x day; all hosts merged)'
    if t.startswith('ts6'):
        return 'TIME_BUCKET (day x hour; hosts as clustering)'
    if t.startswith('ts3') or t == 'b_tpcx_logical_raw':
        return 'SENSOR' + (' x TIME_BUCKET' if 'bucket_start_ms' in part else ' (no time bucket)')
    return 'ENTITY' + (' x TIME_BUCKET' if any(c in part for c in ('bucket_day', 'bucket_start_ms')) else '')


def main():
    inv = {(r['benchmark'], r['deployment'], r['table']): r for r in rcsv(S8 / 'partition_analysis/PARTITION_KEY_INVENTORY.csv')}
    sens, bnd = [], []
    for r in rcsv(S8 / 'partition_analysis/CROSS_SCALE_PARTITION_GROWTH.csv'):
        pr, rr, rows = float(r['partition_count_ratio']), float(r['mean_rows_per_partition_ratio']), float(r['rows_ratio'])
        hist = r['growth_mode']; assert hist == rule(pr, rr), r
        part = inv.get((r['benchmark'], r['deployment'], r['table']), {}).get('partition_key', '')
        row = {'benchmark': r['benchmark'], 'deployment': r['deployment'], 'table': r['table'], 'from': r['from'], 'to': r['to'],
               'partition_orientation': orientation(r['table'], part), 'partition_count_ratio': pr, 'mean_rows_per_partition_ratio': rr, 'rows_ratio': rows,
               'ln_partition_count_ratio': math.log(pr), 'ln_rows_per_partition_ratio': math.log(rr),
               'share_of_row_growth_inside_partitions': math.log(rr) / math.log(rows) if rows > 1 else 'NA (no row growth)',
               'historical_class_t1.5': hist, 'class_t1.1': rule(pr, rr, 1.1), 'class_t1.25': rule(pr, rr, 1.25), 'class_t2.0': rule(pr, rr, 2.0),
               'class_t1.5_inclusive': rule(pr, rr, 1.5, True), 'label': 'SENSITIVITY (historical class retained)'}
        sens.append(row)
        flags = []
        if pr == 1.5 or rr == 1.5:
            flags.append('EXACT_THRESHOLD')
        if pr < 1 or rr < 1:
            flags.append('SHRINKAGE_CLASSIFIED_' + hist)
        if hist == 'CONSTANT' and (pr > 1.0 or rr > 1.0):
            flags.append('NONZERO_GROWTH_BELOW_THRESHOLD')
        if len({row['class_t1.1'], row['class_t1.25'], hist, row['class_t2.0']}) > 1:
            flags.append('THRESHOLD_SENSITIVE')
        if flags:
            bnd.append({k: row[k] for k in ('benchmark', 'deployment', 'table', 'from', 'to', 'partition_count_ratio', 'mean_rows_per_partition_ratio',
                                            'historical_class_t1.5', 'class_t1.1', 'class_t1.25', 'class_t2.0')} | {'flags': ';'.join(flags)})
    bal = []
    nodes = defaultdict(list)
    for r in rcsv(S6 / 'analysis/STORAGE_PER_NODE_SCALES.csv'):
        nodes[(r['benchmark'], r['scale'], r['deployment'], r['phase'])].append(r)
    for (b, s, d, ph), ns in sorted(nodes.items()):
        row = {'benchmark': b, 'scale': s, 'deployment': d, 'phase': ph, 'nodes': len(ns)}
        for lab, col in (('allocated', 'allocated_physical_bytes'), ('live_sstable', 'live_sstable_bytes')):
            v = sorted(int(float(x[col])) for x in ns); mn, mx = v[0], v[-1]
            row[f'{lab}_bytes_per_node'] = ';'.join(f"{x['node'][-2:]}:{int(float(x[col]))}" for x in sorted(ns, key=lambda x: x['node']))
            row[f'{lab}_min'] = mn; row[f'{lab}_max'] = mx
            row[f'{lab}_imbalance'] = 0.0 if mx == mn == 0 else ((mx - mn) / mn if mn > 0 else 'UNDEFINED_ZERO_MIN')
            row[f'{lab}_zero_handling'] = 'ZERO_BOTH' if mx == mn == 0 else ('UNDEFINED_ZERO_MIN' if mn == 0 else '')
        row['sstables_per_node'] = ';'.join(x['sstable_count'] for x in sorted(ns, key=lambda x: x['node']))
        row['pending_compactions_per_node'] = ';'.join(x['pending_compactions_at_measurement'] for x in sorted(ns, key=lambda x: x['node']))
        row['interpretation'] = 'RF3 on 3 nodes: replica-copy divergence, not primary token ownership'
        bal.append(row)
    wcsv('PARTITION_GROWTH_SENSITIVITY.csv', sens); wcsv('REPLICA_STORAGE_BALANCE.csv', bal)
    wcsv('GROWTH_RULE_BOUNDARY_AUDIT.csv', bnd or [{'benchmark': 'none', 'flags': 'no boundary/shrinkage/threshold-sensitive case'}])
    imb = [r['allocated_imbalance'] for r in bal if isinstance(r['allocated_imbalance'], float)]
    print('PART8D growth rows', len(sens), 'boundary-flagged', len(bnd), {f: sum(f in x['flags'] for x in bnd) for f in ('EXACT', 'SHRINK', 'NONZERO', 'SENSITIVE')},
          '| balance rows', len(bal), 'max allocated imbalance', max(imb), 'undefined', sum(not isinstance(r['allocated_imbalance'], float) for r in bal))


if __name__ == '__main__':
    main()
