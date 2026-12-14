"""Step 12-E (D), fase E3: relatório final do TSBS (v7 §7). Junta S2 (máquina D, TSBS-DL-1.2) e S3 (máquina C, TSBS-DL-1.1)
sem medir nada: crescimento S2->S3 por variante e coorte calibrado por r_C/D do piloto S1 (freeze 1.2, S2_S3_growth),
armazenamento e maior partição, linhas da Tabela 6 (S0/S1 do Step 7 via Step 11; S2/S3 do Step 12). -> analysis/*.csv, FINAL_TSBS.json"""
import csv, hashlib, json, math
from pathlib import Path
HERE = Path(__file__).resolve().parent; F = HERE.parent; TS = F.parent
D = TS / 'step12_tsbs_S2_full_hostD'; C = TS / 'step12_tsbs_S3_full_hostC'
OUT = F / 'analysis'; OUT.mkdir(exist_ok=True)
rd = lambda p: list(csv.DictReader(open(p)))
def wcsv(p, rows):
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(p, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
aD = {(r['cohort'], r['alias']): r for r in rd(D / 'analysis/AGGREGATE.csv')}
aC = {(r['cohort'], r['alias']): r for r in rd(C / 'analysis/AGGREGATE.csv')}
aP = {(r['cohort'], r['alias']): r for r in rd(D / 'runs/pilot_S1_D/analysis/AGGREGATE.csv')}
mr = json.loads((D / 'runs/pilot_S1_D/analysis/MACHINE_RATIOS.json').read_text())
rCD = {c: 1 / mr[f'r_D_over_C_{c}'] for c in ('natural', 'aligned')}
RD = json.loads((D / 'analysis/ANALYSIS.json').read_text()); RC = json.loads((C / 'analysis/ANALYSIS.json').read_text())
sD = json.loads((D / 'STORAGE_S2.json').read_text())['variants']; sC = json.loads((C / 'STORAGE_S3.json').read_text())['variants']
pD = json.loads((D / 'PARTITIONS_S2.json').read_text())['variants']
def maxpart_C(v):
    return max((t.get('max_partition', 0) for n in v['per_node'].values() for t in n.values()), default=None)
TAG = {'protocol_version': 'S2: TSBS-DL-1.2 (D) | S3: TSBS-DL-1.1 (C)', 'machine_id': 'D+C', 'cohort_scope': 'natural+aligned',
       'deviation_ids': 'S2: D1;D2*;D3;D8;D9;D11;D12;D14;D18;D19 | S3: D1;D2*;D3;D8;D9;D11;D12;D13;D15;D16;D17', 'source_campaign': 'step12'}
grow = []
for c in ('natural', 'aligned'):
    for (cc, a), r2 in sorted(aD.items()):
        if cc != c:
            continue
        r3 = aC[(c, a)]; s2, s3 = float(r2['CML_u_s']), float(r3['CML_u_s']); tr2, tr3 = float(r2['TR_u']), float(r3['TR_u'])
        raw = s3 / s2; cal = raw / rCD[c]
        kind = 'exact' if tr3 == 0 and tr2 == 0 else ('lower_bound' if tr2 == 0 else 'not_a_bound (censored at both scales)')
        p1 = aP.get((c, a))
        grow.append({**TAG, 'cohort': c, 'alias': a, 'variant': r2['variant'], 'CML_S1_pilot_D_s': p1 and float(p1['CML_u_s']),
                     'CML_S2_D_s': s2, 'CML_S3_C_s': s3, 'TR_S2_pct': tr2, 'TR_S3_pct': tr3, 'QCR_S3_pct': float(r3['QCR_u']),
                     'S2_over_S1': p1 and s2 / float(p1['CML_u_s']), 'S3_over_S2_raw': round(raw, 4), 'r_C_over_D_cohort': round(rCD[c], 4),
                     'S3_over_S2_calibrated': round(cal, 4), 'growth_kind': kind})
wcsv(OUT / 'GROWTH_S2_S3.csv', grow)
phys = []
for l, v in sD.items():
    a = v['alias']; c3 = sC.get(l, {})
    phys.append({**TAG, 'alias': a, 'variant': l, 'live_bytes_S2_D': v['live_bytes'], 'live_bytes_S3_C': c3.get('live_bytes'),
                 'storage_S3_over_S2': c3.get('live_bytes') and round(c3['live_bytes'] / v['live_bytes'], 4),
                 'max_partition_S2_D': pD[l]['max_partition_bytes'], 'max_partition_S3_C': c3 and maxpart_C(c3), 'S3_source': c3.get('source')})
wcsv(OUT / 'STORAGE_PARTITIONS_S2_S3.csv', phys)
# Table 6 rows
t6 = []
yn = lambda b: 'sim' if b else 'não'
s11 = {('natural', 'S0'): (1.37, False, True, True, True, '0,00', 4.6), ('natural', 'S1'): (1.23, False, True, True, True, '0,00', 2.6),
       ('aligned', 'S0'): (0.00, True, True, True, True, '0,57', 3.6), ('aligned', 'S1'): (0.00, True, True, True, True, '0,60', 3.6)}
for c in ('natural', 'aligned'):
    for s in ('S0', 'S1'):
        g, ib, iba, inr, r1, par, fl = s11[(c, s)]
        t6.append({'coorte': c, 'escala': s, 'protocolo': 'Step 7 exaustivo (máquina A)', 'regret_pct': g, 'Ibest': ib, 'Ibest_AA': iba, 'Inear': inr,
                   'rank1_tied': r1, 'top3': True,  # Step 8 PRESERVATION_AUDIT top3_preservation
                   'pareto_strict': par, 'pareto_tol': None, 'aa_floor_pct': fl})
    b = RD['R9'][c]; p = RD['R10'][c]['three_objectives']
    t6.append({'coorte': c, 'escala': 'S2', 'protocolo': 'TSBS-DL-1.2 (máquina D, rodadas 1–6)', 'regret_pct': b['regret_primary_pct'], 'Ibest': b['Ibest'],
               'Ibest_AA': b['Ibest_AA'], 'Inear': b['Inear'], 'rank1_tied': b['rank1_tied'], 'top3': b['top3'],
               'pareto_strict': p['strict_retention'], 'pareto_tol': p['eps_retention'], 'aa_floor_pct': b['aa_floor_pct']})
    b = RC['R9'][c]; p = RC['R10'][c]['three_objectives']  # UPDATE_01: Pareto 3 obj de C v2 (B recuperada); 2 obj vira sensibilidade
    t6.append({'coorte': c, 'escala': 'S3', 'protocolo': 'TSBS-DL-1.1 (máquina C, 3 rodadas)', 'regret_pct': b['regret_primary_pct'], 'Ibest': b['Ibest'],
               'Ibest_AA': b['Ibest_AA'], 'Inear': b['Inear'], 'rank1_tied': b['rank1_tied'], 'top3': b['top3'],
               'pareto_strict': p['strict_retention'], 'pareto_tol': p['eps_retention'], 'pareto_note': '3 objetivos (carga calibrada pelo Raw da máquina carregadora B, C ou D)', 'pareto_strict_2obj': RC['R10'][c]['two_objectives_sensitivity']['strict_retention'], 'pareto_tol_2obj': RC['R10'][c]['two_objectives_sensitivity']['eps_retention'],
               'aa_floor_pct': b['aa_floor_pct'], 'regret_secondary_pct': 100 * (b.get('regret_secondary') or {}).get('regret', float('nan'))})
wcsv(OUT / 'TABLE6_TSBS.csv', t6)
res = {'r_C_over_D': rCD, 'r_C_over_D_overall': mr['r_C_over_D'], 'table6': t6,
       'growth_geomean_calibrated': {c: math.exp(sum(math.log(g['S3_over_S2_calibrated']) for g in grow if g['cohort'] == c and g['alias'] not in ('B',)) /
                                                 sum(1 for g in grow if g['cohort'] == c and g['alias'] not in ('B',))) for c in ('natural', 'aligned')},
       'inputs_sha256': {str(p.relative_to(TS)): hashlib.sha256(p.read_bytes()).hexdigest() for p in
                         [D / 'analysis/ANALYSIS.json', D / 'analysis/AGGREGATE.csv', C / 'analysis/ANALYSIS.json', C / 'analysis/AGGREGATE.csv',
                          D / 'runs/pilot_S1_D/analysis/MACHINE_RATIOS.json', D / 'STORAGE_S2.json', C / 'STORAGE_S3.json', D / 'PARTITIONS_S2.json']},
       'code_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
(OUT / 'FINAL_TSBS.json').write_text(json.dumps(res, indent=1, default=str) + '\n')
print(json.dumps({k: v for k, v in res.items() if k != 'inputs_sha256'}, indent=1, default=str))
for g in grow:
    print(g['cohort'], g['alias'], round(g['CML_S2_D_s'], 3), round(g['CML_S3_C_s'], 3), g['TR_S3_pct'], g['S3_over_S2_calibrated'], g['growth_kind'])
for p in phys: print(p['alias'], p['storage_S3_over_S2'], p['max_partition_S2_D'], p['max_partition_S3_C'])
