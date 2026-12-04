"""Step 03 - SchemaLens Stages 1-6 on the Employees TUML (offline; no latency; no Stage 7/8).

    python run03.py
Runs the unmodified V9 stage functions through sl9_adapter (Stage 1 = E8 fragments/roots, Stage 2 = E9 evidence matrix per mix,
Stage 3 = E10 activation, Stage 4 = E11 specifications P, consolidation = E12 canonicalisation/safe fusion (rho_max 0.5, D-V9-008),
Stage 5 = read options (QueryPlans), Stage 6 = write needs (WritePlans, Miss(u,c), support reads)).
Outputs: v9run/stages/E08..E13 JSON, ACTIVATION_TABLE.csv, SPECIFICATIONS.csv, QUERYPLANS.csv, WRITEPLANS.csv, PARTITION_RISK.csv,
CONSOLIDATION.json, Q1_RUNNING_EXAMPLE.json, DETERMINISM.json.
Specification tuple mapping <r, K, L, V, tau, o, Cons> (declared): r = row entity; K = partition key; L = clustering columns;
V = value columns; tau = clustering order directions; o = origin (statement, family, mixes, decisive evidence); Cons = lookups (attributes
read from other tables) + supersedes (attributes the family removes on purpose).
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import sl9_adapter as A

HERE = Path(__file__).resolve().parent
MT = HERE.parent
sys.path.insert(0, str(MT / 'step01_dataset'))
import lib01 as L  # noqa: E402

RISK_MB = 100.0           # reporting threshold only (Cassandra partition-size guidance); not a selection criterion (V3 policy)


def sha(o):
    return hashlib.sha256(json.dumps(o, sort_keys=True, default=str).encode()).hexdigest()


def w(name, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with (HERE / name).open('w', newline='') as f:
        x = csv.DictWriter(f, fieldnames=keys); x.writeheader(); x.writerows(rows)


def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, sort_keys=True, default=str) + '\n')


def partition_rows(scale_mode, k):
    """Max rows per partition key for the entity/key pairs that appear as partition keys (from the data, not estimated)."""
    T = {t: L.parse_table(t) for t in ('dept_emp', 'dept_manager')}
    out = {}
    for ent, tab in (('works', 'dept_emp'), ('manages', 'dept_manager')):
        rows = list(L.scaled(tab, T[tab], scale_mode, k))
        out[(ent, 'department_id')] = max(Counter(r[1] for r in rows).values())
        out[(ent, 'employee_id')] = max(Counter(r[0] for r in rows).values())
    return out


def main():
    A.build_inputs()
    F, R, S = A.load_v9()
    ev, act, P, C, fus = S.generate()
    ev2, act2, P2, C2, fus2 = S.generate()
    det = {'P_identical': sha(P) == sha(P2), 'C_identical': sha(C) == sha(C2), 'activation_identical': sha(act) == sha(act2),
           'v9_source_sha256': A.v9_source_hashes()}
    dump(HERE / 'DETERMINISM.json', det)
    st = A.RUN / 'stages'
    dump(st / 'E08_fragments_roots/FRAGMENTS_ROOTS.json', F.fragments())
    dump(st / 'E09_evidence_matrix/EVIDENCE_MATRIX.json', ev)
    dump(st / 'E10_activation/ACTIVATION.json', act)
    dump(st / 'E11_specifications/SPECIFICATIONS_P.json', {'P_size': len(P), 'specs': P})
    dump(st / 'E12_canonicalization/CANONICAL_C.json', {'P_size': len(P), 'C_size': len(C), 'CCR': 1 - len(C) / len(P), 'rho_max': S.RHO_MAX, 'fusions': fus, 'tables': C})
    # ---------------- activation table (Stage 3)
    rows = []
    for mix in A.MIXES:
        for s, a in act[mix].items():
            e = ev['matrix'][mix][s]
            rows.append({'mix': mix, 'op': A.OPS[s], 'active_families': '+'.join(a['active']), 'n_active': len(a['active']), 'DSR': a['DSR'],
                         'root': e['root'], 'eq_attrs': ';'.join(e['eq_attrs']), 'expected_rows': e['expected_rows'], 'proj_bytes': e['proj_bytes'],
                         'volatile_proj': ';'.join(e['volatile_proj']), 'volatile_copies': e['volatile_copies'], 'volatile_update_ratio': e['volatile_update_ratio'],
                         'sharedness': e['sharedness'], 'nonroot_proj_bytes': e['nonroot_proj_bytes'], 'support_attrs': ';'.join(e['support_attrs']),
                         'missing_maintenance_keys': ';'.join(e['missing_maintenance_keys']), 'decisive_terms': json.dumps(a['decisive_terms'], default=str)})
    w('ACTIVATION_TABLE.csv', rows)
    # ---------------- specifications (Stage 4)
    w('SPECIFICATIONS.csv', [{'spec_id': p['spec_id'], 'family': p['family'], 'statement': A.OPS.get(p['origin']['statement'], p['origin']['statement'])
                              if not isinstance(p['origin']['statement'], list) else '+'.join(A.OPS[x] for x in p['origin']['statement']),
                              'mixes': ';'.join(p['origin']['mixes']), 'r_row_entity': p['row_entity'], 'K_partition': ';'.join(p['partition']),
                              'L_clustering': ';'.join(c for c, _ in p['clustering']), 'V_columns': ';'.join(p['columns']),
                              'tau_order': ';'.join(d for _, d in p['clustering']), 'Cons_lookups': ';'.join(p['lookups']),
                              'Cons_supersedes': json.dumps(p['supersedes']), 'physical_id': p['physical_id'], 'ddl': p['ddl']} for p in P])
    # ---------------- Stage 5 (QueryPlans) with partition guard, Stage 6 (WritePlans)
    pr1 = partition_rows('horizontal', 1); pr10 = partition_rows('horizontal', 10)
    by = {t['canonical_id']: t for t in C}
    qp, risk = [], []
    for t in C:
        key = (t['row_entity'], t['partition'][0])
        rmax1 = 1 if t['partition'] == ['id'] else pr1.get(key); rmax10 = 1 if t['partition'] == ['id'] else pr10.get(key)
        b = F.spec_bytes(t)
        risk.append({'table': t['canonical_id'], 'name': t['name'], 'partition': ';'.join(t['partition']), 'row_logical_bytes_LBP1': b,
                     'max_partition_rows_SF1': rmax1, 'max_partition_MB_SF1': rmax1 * b / 1e6, 'max_partition_rows_SF10_H': rmax10,
                     'max_partition_MB_SF10_H': rmax10 * b / 1e6, 'risk_SF10_H': 'HIGH' if rmax10 * b / 1e6 > RISK_MB else 'OK',
                     'note': 'Eq. 18 style estimate: max rows per partition (from the data) x LBP-1 row width; reported, not a dominance axis (V3 policy)'})
    for q in A.READ_IDS:
        for o in R.read_options(q, C):
            qp.append({'op': A.OPS[q], 'main_table': o['main'], 'main_name': by[o['main']]['name'], 'lookups': json.dumps(o['lookups']),
                       'cql_requests': o['reads'], 'rows': o['rows'], 'rows_main': o['rows_main'], 'paging': 'all pages (complete answer, G5)',
                       'guard': next(r['risk_SF10_H'] for r in risk if r['table'] == o['main'])})
    w('QUERYPLANS.csv', qp)
    wp = []
    for s in A.WRITE_IDS:
        for t in C:
            n = R.write_needs(s, t)
            if n['affected']:
                wp.append({'op': A.OPS[s], 'table': t['canonical_id'], 'name': t['name'], 'maintainable': n['maintainable'], 'writes': n.get('writes', ''),
                           'Miss_u_c_support': json.dumps(n.get('support', {})), 'reason': n.get('reason', '')})
    w('WRITEPLANS.csv', wp)
    w('PARTITION_RISK.csv', risk)
    uni = R.evaluate(C)
    dump(st / 'E13_route_synthesis/ROUTES.json', {'read_options': {A.OPS[q]: R.read_options(q, C) for q in A.READ_IDS},
                                                  'write_needs': {A.OPS[s]: {t['canonical_id']: R.write_needs(s, t) for t in C} for s in A.WRITE_IDS},
                                                  'universal_evaluation': uni})
    # ---------------- consolidation and dead tables
    used = {t['canonical_id']: {'main': 0, 'lookup': 0, 'written': 0} for t in C}
    for q in A.READ_IDS:
        for o in R.read_options(q, C):
            used[o['main']]['main'] += 1
            for lk in o['lookups']:
                used[lk[3]]['lookup'] += 1
    for x in wp:
        if x['maintainable']:
            used[x['table']]['written'] += 1
    dead = sorted(k for k, v in used.items() if not any(v.values()))
    cons = {'P_size': len(P), 'C_size': len(C), 'CCR': 1 - len(C) / len(P), 'rho_max': S.RHO_MAX, 'fusions': fus,
            'dead_tables': dead, 'table_usage': used, 'supersessions': [{'table': t['canonical_id'], 'supersedes': t['supersedes']} for t in C if t['supersedes']],
            'universal_schema_valid': uni['valid'], 'universal_invalid_reasons': uni['invalid'],
            'VSF': 'UNKNOWN (definition not found in the repository; GATE 03)'}
    dump(HERE / 'CONSOLIDATION.json', cons)
    # ---------------- running example Q1
    q1 = {'stage1_fragment_root': F.fragments()[1], 'stage2_evidence': {m: ev['matrix'][m][1] for m in A.MIXES},
          'stage3_activation': {m: act[m][1] for m in A.MIXES}, 'stage4_specs': [p for p in P if p['origin']['statement'] == 1 or
                                                                                  (isinstance(p['origin']['statement'], list) and 1 in p['origin']['statement'])],
          'consolidated_tables': [t for t in C if any((o['statement'] == 1) or (isinstance(o['statement'], list) and 1 in o['statement']) for o in t['origin_all'])],
          'stage5_routes': R.read_options(1, C), 'partition_guard': [r for r in risk if r['table'] in {o['main'] for o in R.read_options(1, C)}]}
    dump(HERE / 'Q1_RUNNING_EXAMPLE.json', q1)
    print('Stages 1-6: |P|', len(P), '|C|', len(C), 'CCR', round(cons['CCR'], 4), 'dead', dead, 'deterministic', all(v for k, v in det.items() if k != 'v9_source_sha256'))
    print('universal valid', uni['valid'], uni['invalid'])
    for r in risk:
        print(r['table'], r['name'][:34].ljust(34), 'rows SF1', r['max_partition_rows_SF1'], 'MB %.2f' % r['max_partition_MB_SF1'], '| SF10_H MB %.1f' % r['max_partition_MB_SF10_H'], r['risk_SF10_H'])


if __name__ == '__main__':
    main()
