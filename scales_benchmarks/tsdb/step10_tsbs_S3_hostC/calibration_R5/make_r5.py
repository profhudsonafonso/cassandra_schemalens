import json,csv,statistics as st
from itertools import combinations
a=json.load(open('pilot_A/analysis/ANALYSIS.json'));c=json.load(open('runs/pilot_S1_C/analysis/ANALYSIS.json'))
def rd(p): return {(r['cohort'],r['alias']):r for r in csv.DictReader(open(p))}
A=rd('pilot_A/analysis/AGGREGATE.csv');C=rd('runs/pilot_S1_C/analysis/AGGREGATE.csv')
out={'kind':'R5 descriptive calibration (not a gate)','pilot_A_tag':'d10a01','pilot_C_tag':'c10a01','scale':'S1','rounds':6,'deadline_s':60,'reps':5,'cohorts':['natural','aligned'],'per_variant':[],'kendall_tau_CML':{},'r4_order':{'A':a['r4_order'],'C':c['r4_order']},'aa_floor_pct':{'A':a['aa_floor_pct'],'C':c['aa_floor_pct']},'R1_on_pilot_equal':a['pilot']['R1_on_pilot']==c['pilot']['R1_on_pilot'],'wall_per_valid_rep_s':{'A':a['pilot']['wall_per_valid_rep_s'],'C':c['pilot']['wall_per_valid_rep_s']},'S3_projection_total_window_h':{'A':a['pilot']['duration_projection']['S3']['total_window_h'],'C':c['pilot']['duration_projection']['S3']['total_window_h']}}
for k in sorted(A):
    x,y=A[k],C[k]
    out['per_variant'].append({'cohort':k[0],'alias':k[1],'CML_A_s':float(x['CML_u_s']),'CML_C_s':float(y['CML_u_s']),'ratio_C_over_A':float(y['CML_u_s'])/float(x['CML_u_s']),'p95_A_s':float(x['p95_capped_s']),'p95_C_s':float(y['p95_capped_s']),'QCR_A':float(x['QCR_u']),'QCR_C':float(y['QCR_u']),'TR_A':float(x['TR_u']),'TR_C':float(y['TR_u'])})
for coh in ('natural','aligned'):
    ks=[k for k in A if k[0]==coh];cc=dd=0
    for p,q in combinations(ks,2):
        s=(float(A[p]['CML_u_s'])-float(A[q]['CML_u_s']))*(float(C[p]['CML_u_s'])-float(C[q]['CML_u_s']));cc+=s>0;dd+=s<0
    out['kendall_tau_CML'][coh]=round((cc-dd)/(len(ks)*(len(ks)-1)/2),3)
rs=[r['ratio_C_over_A'] for r in out['per_variant']]
out['ratio_summary']={'median':st.median(rs),'min':min(rs),'max':max(rs)}
json.dump(out,open('calibration_R5/R5_CALIBRATION_C.json','w'),indent=2)
P=out['S3_projection_total_window_h']
L=['# Calibração descritiva R5 — piloto S1 C vs piloto S1 A','','Descritiva (R5), **não é gate**. Mesmo piloto que A: S1, 6 rodadas, deadline 60 s, 5 repetições, coortes natural+aligned, 8 variantes. Tag C `c10a01`, tag A `d10a01`. 5/5 janelas VALID em C, 0 incorretas, 0 timeouts, 0 erros.','',
'| coorte | variante | CML A (s) | CML C (s) | C/A | p95 A | p95 C | QCR A/C | TR A/C |','|---|---|---|---|---|---|---|---|---|']
for r in out['per_variant']:
    L.append(f"| {r['cohort']} | {r['alias']} | {r['CML_A_s']:.4f} | {r['CML_C_s']:.4f} | {r['ratio_C_over_A']:.3f} | {r['p95_A_s']:.3f} | {r['p95_C_s']:.3f} | {r['QCR_A']:.0f}/{r['QCR_C']:.0f} | {r['TR_A']:.0f}/{r['TR_C']:.0f} |")
L+=['',f"- Razão C/A do CML: mediana {out['ratio_summary']['median']:.3f} (mín {out['ratio_summary']['min']:.3f}, máx {out['ratio_summary']['max']:.3f}).",
f"- Kendall τ da ordem por CML (8 variantes): natural {out['kendall_tau_CML']['natural']}, aligned {out['kendall_tau_CML']['aligned']}.",
f"- Ordem R4 A: {a['r4_order']}; C: {c['r4_order']}.",
f"- Piso A/A (%): A {a['aa_floor_pct']}; C {c['aa_floor_pct']}.",
'- Leitura: na coorte natural, as variantes H1–H5 e Raw ficam a até ~5% umas das outras em A e em C. Essas diferenças estão dentro do piso A/A medido (A ~3,5%, C ~8%), então a ordem natural entre elas não é informativa em nenhuma das máquinas; o τ natural baixo reflete esse empate e não uma inversão real. B é o pior nas duas máquinas e nas duas coortes. Na coorte aligned a ordem é praticamente a mesma (τ 0,79), com H* < Raw < B nas duas.',
f"- Critério R1 aplicado ao piloto: idêntico em A e C ({out['R1_on_pilot_equal']}).",
f"- Wall por rep válida: A {out['wall_per_valid_rep_s']['A']} s, C {out['wall_per_valid_rep_s']['C']} s.",
f"- Projeção da janela S3 (coorte N, 3 rodadas, 5 reps), recalculada com o custo medido em C: A {P['A']:.2f} h, C {P['C']:.2f} h; < 48 h, então P3 não é acionado. É uma projeção, não uma medição."]
open('calibration_R5/R5_CALIBRATION_C.md','w').write('\n'.join(L)+'\n')
s=json.load(open('/home/hudson/Documents/schemalens/STATE.json'))
s.setdefault('phases',{})['C2']={'status':'DONE','pilot':'runs/pilot_S1_C','reps_valid':5,'calibration':'calibration_R5/R5_CALIBRATION_C.md','S3_projection_h':P['C'],'P3':False}
json.dump(s,open('/home/hudson/Documents/schemalens/STATE.json','w'),indent=2)
print(out['ratio_summary'],out['kendall_tau_CML'])
