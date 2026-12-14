"""Step 8D revised publication: English and Portuguese LaTeX generated from ONE numeric source (dict N + shared tables).

    python build_pub8d.py -> schemalens_tsdb_revised_{EN,PT}.tex, *_standalone.tex, figures/*.png
Reuses the Step 8 builder helpers (esc, brk, num, kb, mb, table with \\slfit, PT header translation, figure code) unchanged by import.
Prose lives in prose8d.json; every number in the prose is a {placeholder} filled from N, so both languages carry the same numbers.
Labels: MEASURED (Step 6/7), RECONSTRUCTED (Step 8A/8D replay), ESTIMATED (Cassandra tablestats/histograms), n/m = not measured,
n/a = not applicable, UNAVAILABLE = exact compressed bytes per partition.
"""
from __future__ import annotations

import csv
import importlib.util
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
S8D = HERE.parent
TS = S8D.parent
S6, S7, S8 = TS / 'step06_storage_calibration', TS / 'step07_performance', TS / 'step08_final_analysis'
_s = importlib.util.spec_from_file_location('build_pub8', S8 / 'publication/build_pub8.py')
P = importlib.util.module_from_spec(_s); _s.loader.exec_module(P)
esc, brk, num, kb, mb, pct = P.esc, P.brk, P.num, P.kb, P.mb, P.pct
PROSE = json.loads((HERE / 'prose8d.json').read_text())
BN = {'iot': 'IoT', 'tpcx': 'TPCx', 'tsbs': 'TSBS'}
P.TR_PT.update({
    'benchmark': 'benchmark', 'status': 'situação', 'records': 'registros', 'universe |H|': 'universo |H|', 'HBench (rank order)': 'HBench (ordem)',
    'DSR': 'DSR', 'regret': 'regret', 'DStR S0$\\to$Sk': 'DStR S0$\\to$Sk', 'measured scales': 'escalas medidas', 'strict best pres.': 'pres. estrita do melhor',
    'near-best pres.': 'pres. perto do melhor', 'A/A best incl.': 'incl. A/A do melhor', 'worst regret': 'pior regret', 'comparison': 'comparação',
    'ratio': 'razão', 'CI 95\\%': 'IC 95\\%', 'verdict': 'veredito', 'rank-1 regret': 'regret rank 1', 'HBench regret': 'regret HBench',
    'analytical rank 1': 'rank 1 analítico', 'measured best': 'melhor medido', 'read ms': 'leitura ms', 'CQL/read': 'CQL/leitura', 'ingest ev/s': 'ingestão ev/s',
    'tiebreak': 'desempate', 'logical': 'lógico', 'storage alloc.': 'armaz. alocado', 'storage live': 'armaz. vivo', 'population': 'população',
    'CQL': 'CQL', 'latency': 'latência', 'plan': 'plano', 'calls': 'chamadas', 'rows consumed': 'linhas consumidas', 'ms': 'ms',
    'Q8 share': 'fração Q8', 'ratio all 12': 'razão 12 classes', 'ratio w/o Q8': 'razão sem Q8', 'k': 'k', 'frontier': 'fronteira', 'retention': 'retenção',
    'storage MB': 'armaz. MB', 'load s': 'carga s', 'eps-dominated by': 'eps-dominada por', 'buckets': 'buckets', 'part. keys': 'chaves part.',
    'mean': 'média', 'min': 'mín', 'max': 'máx', 'sd': 'dp', 'p50': 'p50', 'p95': 'p95', 'p99': 'p99', 'CV': 'CV', 'logical KB mean/max': 'lógico KB média/máx',
    'Cass. est. max KB': 'Cass. est. máx KB', 'deployments': 'implantações', 'alloc. MB (3 rep.)': 'aloc. MB (3 rép.)', 'n1 MB': 'n1 MB', 'n2 MB': 'n2 MB',
    'n3 MB': 'n3 MB', 'imbal. alloc.': 'deseq. aloc.', 'imbal. live': 'deseq. vivo', 'tables': 'tabelas', 'kind': 'tipo', 'quantity': 'grandeza',
    'value': 'valor', 'evidence': 'evidência', 'orientation': 'orientação', 'growth class': 'classe de crescimento', 'count': 'contagem',
    'floor hist.': 'piso hist.', 'floor hier.': 'piso hier.', 'tie set hist.': 'empate hist.', 'tie set hier.': 'empate hier.', 'CI width x': 'largura IC x',
    'role of a': 'papel de a', 'rank-1 within noise': 'rank 1 no ruído', 'HBench noise incl.': 'incl. HBench no ruído', 'emitted': 'emitidas', 'distinct': 'distintas', 'repeated': 'repetidas', 'jobs': 'jobs'})


def rcsv(p):
    with Path(p).open() as f:
        return list(csv.DictReader(f))


def f2(x, d=2):
    return num(x, d)


def rng(xs, d=2):
    xs = [float(x) for x in xs]
    return f'{num(min(xs), d)}--{num(max(xs), d)}' if num(min(xs), d) != num(max(xs), d) else num(min(xs), d)


def tt(s):
    return '\\texttt{' + brk(esc(s)) + '}'


def load():
    D = {k: rcsv(S8D / p) for k, p in {
        'pres_c': 'preservation/PRESERVATION_COMPLEMENTARY.csv', 'r1': 'preservation/ANALYTICAL_RANK1_REGRET.csv', 'case': 'preservation/TPCX_S1_CASE.csv',
        'tau': 'preservation/SELECTOR_ORDER_TAU.csv', 'scal': 'scalability/SCALABILITY_DECOMPOSITION_REVISED.csv', 'q8': 'q8/Q8_PLAN_COMPARISON.csv',
        'q8c': 'q8/Q8_CONTRIBUTION.csv', 'base': 'q8/BASELINE_COMPARISON.csv', 'psens': 'pareto/PARETO_SENSITIVITY_REVISED.csv',
        'pcase': 'pareto/PARETO_CASE_STUDY.csv', 'grow': 'partition/PARTITION_GROWTH_SENSITIVITY.csv', 'bal': 'partition/REPLICA_STORAGE_BALANCE.csv',
        'hier': 'statistics/HIERARCHICAL_SENSITIVITY.csv', 'brep': 'statistics/BOOTSTRAP_REPRODUCTION.csv', 'uq': 'uniqueness/PRIMARY_KEY_UNIQUENESS_AUDIT.csv',
        'vsz': 'uniqueness/VALUE_SIZE_AUDIT.csv'}.items()}
    D.update({k: rcsv(p) for k, p in {
        'cov': S8 / 'scalability_analysis/COVERAGE_MATRIX.csv', 'pres': S8 / 'statistical_analysis/PRESERVATION_AUDIT.csv',
        'dstr': S8 / 'statistical_analysis/DSTR_AUDIT.csv', 'noisy': S8 / 'pareto_analysis/NOISE_AWARE_FRONTIER.csv',
        'rows': S8 / 'partition_analysis/PARTITION_ROW_STATISTICS.csv', 'inv': S8 / 'partition_analysis/PARTITION_KEY_INVENTORY.csv',
        's0c': S7 / 'analysis/S0_CONTROL_COMPARISON.csv', 'agg': S6 / 'analysis/STORAGE_AGGREGATE_SCALES.csv'}.items()})
    D['buck'] = {(r['benchmark'], r['scale'], r['deployment'], r['table']): r for r in rcsv(S8 / 'partition_analysis/BUCKET_DISTRIBUTION.csv')}
    D['byte'] = {(r['benchmark'], r['scale'], r['deployment'], r['table']): r for r in rcsv(S8 / 'partition_analysis/PARTITION_BYTE_STATISTICS.csv')}
    D['mm'] = json.loads((S7 / 'analysis/METHOD_METRICS_BY_SCALE.json').read_text())
    return D


def numbers(D):
    """Single numeric source for both languages (already formatted strings)."""
    N = {}
    sc = [r for r in D['scal'] if r['record_level'] == 'DEPLOYMENT']
    iot3 = [r for r in sc if r['benchmark'] == 'iot' and r['to_scale'] == 'S3' and r['physical_storage_ratio_allocated'] != 'NA']
    N['iot_alloc'] = rng([r['physical_storage_ratio_allocated'] for r in iot3], 1); N['iot_live'] = rng([r['physical_storage_ratio_live_sstable'] for r in iot3], 1)
    N['iot_lat'] = rng([r['latency_ratio'] for r in sc if r['benchmark'] == 'iot' and r['to_scale'] == 'S3'], 3)
    tp = [r for r in sc if r['benchmark'] == 'tpcx']
    N['tpcx_alloc'] = rng([r['physical_storage_ratio_allocated'] for r in tp], 2)
    N['tpcx_lat10'] = rng([r['latency_ratio'] for r in tp if float(r['cql_request_ratio']) > 5], 2)
    N['tpcx_lat1'] = rng([r['latency_ratio'] for r in tp if float(r['cql_request_ratio']) < 5], 2)
    N['tpcx_n10'] = str(sum(float(r['cql_request_ratio']) > 5 for r in tp)); N['tpcx_n1'] = str(sum(float(r['cql_request_ratio']) < 5 for r in tp))
    ts = [r for r in sc if r['benchmark'] == 'tsbs']
    N['tsbs_alloc'] = rng([r['physical_storage_ratio_allocated'] for r in ts], 2); N['tsbs_cql'] = rng([r['cql_request_ratio'] for r in ts], 2)
    N['tsbs_lat'] = rng([r['latency_ratio'] for r in ts], 2)
    tt_ = [r for r in D['scal'] if r['record_level'] == 'QUERY_TEMPLATE' and r['benchmark'] == 'tsbs']
    full = [r for r in tt_ if r['query_population_type'] == 'COMPLETE_HOST_ROSTER']; fixed = [r for r in tt_ if r['query_population_type'] == 'FIXED_HOST_SUBSET']
    N['ts_full_n'], N['ts_fixed_n'] = str(len(full)), str(len(fixed))
    N['ts_full_lat'] = rng([r['latency_ratio'] for r in full], 2); N['ts_full_cql'] = rng([r['cql_request_ratio'] for r in full], 2)
    N['ts_fixed_lat'] = rng([r['latency_ratio'] for r in fixed], 2); N['ts_fixed_cql'] = rng([r['cql_request_ratio'] for r in fixed], 2)
    r1 = {(r['scenario'], r['scale']): r for r in D['r1']}
    N['tpcx_r1_s0'] = pct(r1[('tpcx', 'S0')]['analytical_rank1_regret']); N['tpcx_r1_s1'] = pct(r1[('tpcx', 'S1')]['analytical_rank1_regret'])
    N['tpcx_hb_s1'] = pct(r1[('tpcx', 'S1')]['empirical_hbench_regret']); N['tsn_r1_s0'] = pct(r1[('tsbs_natural', 'S0')]['analytical_rank1_regret'])
    N['max_hb_regret'] = pct(max(float(r['empirical_hbench_regret']) for r in D['r1']))
    q8 = {(r['scale'], r['baseline']): r for r in D['q8c']}
    N['q8_share'] = rng([float(q8[(s, 'BASELINE_ORIGINAL')]['q8_share_of_difference']) * 100 for s in ('S0', 'S1', 'S2', 'S3')], 1) + '\\%'
    N['q8_ratio_all'] = rng([q8[(s, 'BASELINE_ORIGINAL')]['ratio_hbench1_over_baseline_all_12'] for s in ('S0', 'S1', 'S2', 'S3')], 3)
    N['q8_ratio_wo'] = rng([q8[(s, 'BASELINE_ORIGINAL')]['ratio_hbench1_over_baseline_excluding_Q8'] for s in ('S0', 'S1', 'S2', 'S3')], 3)
    N['q8_ratio_opt'] = rng([q8[(s, 'BASELINE_Q8_OPTIMIZED')]['ratio_hbench1_over_baseline_all_12'] for s in ('S0', 'S1', 'S2', 'S3')], 3)
    q8p = {(r['scale'], r['variant']): r for r in D['q8']}
    N['q8_rows_base'] = num(q8p[('S0', 'BASELINE_ORIGINAL')]['client_consumed_rows_per_query'], 0)
    N['q8_ms_base'] = rng([q8p[(s, 'BASELINE_ORIGINAL')]['mean_latency_ms'] for s in ('S0', 'S3')], 2)
    N['q8_ms_hb'] = rng([q8p[(s, 'R3H_38939db96444')]['mean_latency_ms'] for s in ('S0', 'S3')], 2)
    bc = {(r['benchmark'], r['scale'], r['comparison'].split('/')[0]): r for r in D['base']}
    N['tpcx_b_r1_s0'] = num(bc[('tpcx', 'S0', 'h_119222012d4e')]['ratio_a_over_b'], 2); N['tpcx_b_r1_s1'] = num(bc[('tpcx', 'S1', 'h_119222012d4e')]['ratio_a_over_b'], 2)
    N['tpcx_b_best_s1'] = num(bc[('tpcx', 'S1', 'h_bdd6bbdce69f')]['ratio_a_over_b'], 3)
    br = D['brep']; N['brep_eq'], N['brep_n'] = str(sum(r['equal'] == 'True' for r in br)), str(len(br))
    hi = D['hier']
    N['hier_w'] = rng([float(r['mean_relative_ci_width_hierarchical']) / float(r['mean_relative_ci_width_historical']) for r in hi], 1)
    N['hier_changed'] = str(sum(r['added_to_tie_set'] != '' or r['removed_from_tie_set'] != '' for r in hi)); N['hier_n'] = str(len(hi))
    uq = D['uq']; N['uq_rows'] = str(len(uq)); N['uq_dup'] = str(sum(r['status'] == 'REPEATED_FULL_PK_UPSERTS' for r in uq))
    N['uq_jobs'] = str(len({(r['benchmark'], r['scale'], r['deployment']) for r in uq}))
    N['uq_mut'] = num(sum(int(r['emitted_mutations']) for r in uq), 0)
    N['uq_unsup'] = str(sum(int(r['unsupported_statements_in_job']) for r in uq))
    s3 = [r for r in uq if r['benchmark'] == 'tsbs' and r['scale'] == 'S3']
    N['uq_s3_jobs'] = str(len({r['deployment'] for r in s3})); N['uq_s3_mut'] = num(sum(int(r['emitted_mutations']) for r in s3), 0)
    N['uq_s3_dup'] = str(sum(r['status'] == 'REPEATED_FULL_PK_UPSERTS' for r in s3))
    N['vsz_mis'] = str(sum(int(r['type_mismatch_cells']) for r in D['vsz'])); N['vsz_neq'] = str(sum(r['bytes_equal'] != 'True' and 'global' not in r['note'] for r in D['vsz']))
    bal = [float(r['allocated_imbalance']) for r in D['bal'] if r['allocated_imbalance'] not in ('UNDEFINED_ZERO_MIN',)]
    N['bal_max'] = pct(max(bal)); N['bal_n'] = str(len(D['bal']))
    N['bal_med'] = pct(sorted(bal)[len(bal) // 2])
    g = D['grow']; N['grow_n'] = str(len(g)); N['grow_flag'] = '0'
    s0 = [float(r['ratio_control_over_historical']) for r in D['s0c'] if r.get('ratio_control_over_historical')]
    N['s0c'] = rng(s0, 3)
    ps = [r for r in D['psens'] if r['tolerance_variant'] == 'all_objectives' and r['scenario'] == 'tsbs_natural']
    N['tsn_ret_any'] = rng([r['retention'] for r in ps], 2)
    pc = {(r['scenario'], r['scale'], r['deployment']): r for r in D['pcase']}
    a, b = pc[('tsbs_natural', 'S1', 'H_b232019d3428')], pc[('tsbs_natural', 'S1', 'H_4c07db3d50ba')]
    N['pc_read'] = pct(float(a['read_ms']) / float(b['read_ms']) - 1); N['pc_sto'] = pct(float(a['storage_live_bytes_3rep']) / float(b['storage_live_bytes_3rep']) - 1)
    N['pc_load'] = pct(float(a['load_seconds']) / float(b['load_seconds']) - 1)
    al = pc[('tsbs_aligned', 'S1', 'H_b232019d3428')], pc[('tsbs_aligned', 'S1', 'H_4c07db3d50ba')]
    N['pc_al'] = pct(float(al[0]['read_ms']) / float(al[1]['read_ms']) - 1)
    return N


def T(lang, key, N):
    return PROSE[lang][key].format(**N).replace('\\_', '\\_\\allowbreak{}')        # long identifiers may break after underscores


def build(lang, D, N):
    P.LANG['cur'] = lang; L = PROSE[lang]['_labels']; yes, no = L['yes'], L['no']; yn = lambda v: yes if v in ('True', True) else no
    out = ['% requires booktabs, longtable, graphicx, float, pdflscape; \\slfit is defined below if absent',
           '\\ifdefined\\slbox\\else\\newsavebox{\\slbox}\\newcommand{\\slfit}[1]{\\sbox{\\slbox}{#1}\\ifdim\\wd\\slbox>\\linewidth'
           '\\resizebox{\\linewidth}{!}{\\usebox{\\slbox}}\\else\\usebox{\\slbox}\\fi}\\fi',
           f"\\section{{{L['title']}}}", T(lang, 'intro', N)]
    # 1 configuration and coverage
    out += [f"\\subsection{{{L['s1']}}}", T(lang, 'coverage', N)]
    rows = [[BN[r['benchmark']], r['scale'], esc(r['performance_status']), num(r['timed_records_recounted'], 0), esc(r['evidence_dimension'])] for r in D['cov']]
    out.append(P.table(L['cap_cov'], ['benchmark', 'scale', 'status', 'records', 'evidence'], rows, 'tab:8d-cov', 'llllll'[:5]))
    # 2 universes
    out += [f"\\subsection{{{L['s2']}}}", T(lang, 'universe', N)]
    rows = []
    for r in D['pres']:
        if r['scale'] == 'S0':
            rows.append([esc(r['scenario']), r['space_size'], brk(esc(', '.join(r['hbench'].split(';')))), num(r['DSR_design_space_reduction'], 3)])
    out.append(P.table(L['cap_univ'], ['scenario', 'universe |H|', 'HBench (rank order)', 'DSR'], rows, 'tab:8d-univ', 'lrp{9cm}r'))
    # 3 internal preservation
    out += [f"\\subsection{{{L['s3']}}}", T(lang, 'preservation', N)]
    dstr = {(r['scenario'], r['pair']): r['DStR'] for r in D['dstr']}
    rows = [[esc(r['scenario']), r['scale'], yn(r['strict_best_inclusion']), yn(r['analytical_rank1_accuracy']), yn(r['noise_equivalent_best_inclusion']),
             yn(r['near_best_5pct']), pct(r['regret'], 2), num(dstr.get((r['scenario'], f"S0->{r['scale']}"), ''), 2) if r['scale'] != 'S0' else 'n/a'] for r in D['pres']]
    out.append(P.table(L['cap_pres'], ['scenario', 'scale', 'best incl.', 'rank-1', 'noise incl.', 'near 5\\%', 'regret', 'DStR S0$\\to$Sk'], rows, 'tab:8d-pres', 'llcccccr'))
    rows = [[esc(r['scenario']), esc(r['measured_scales'].replace(';', ', ')), num(r['cross_scale_strict_best_preservation'], 2), num(r['cross_scale_near_best_preservation'], 2),
             num(r['cross_scale_AA_based_best_inclusion'], 2), pct(r['worst_case_observed_regret'], 2)] for r in D['pres_c']]
    out.append(P.table(L['cap_presc'], ['scenario', 'measured scales', 'strict best pres.', 'near-best pres.', 'A/A best incl.', 'worst regret'], rows, 'tab:8d-presc', 'llrrrr'))
    # 4 external baselines
    out += [f"\\subsection{{{L['s4']}}}", T(lang, 'baselines', N)]
    rows = [[esc(r['benchmark']), r['scale'], brk(esc(r['comparison'])), esc(L['role_tr'].get(r['role_of_a'], r['role_of_a'])), num(r['ratio_a_over_b'], 3),
             f"{num(r['ci_lo'], 3)}--{num(r['ci_hi'], 3)}", esc(r['verdict_step7'])] for r in D['base']]
    out.append(P.table(L['cap_base'], ['benchmark', 'scale', 'comparison', 'role of a', 'ratio', 'CI 95\\%', 'verdict'], rows, 'tab:8d-base', 'llp{5.4cm}p{2.4cm}rll'))
    # 5 analytical rank-1 vs empirical
    out += [f"\\subsection{{{L['s5']}}}", T(lang, 'rank1', N)]
    pres = {(r['scenario'], r['scale']): r for r in D['pres']}
    rows = [[esc(r['scenario']), r['scale'], esc(r['analytical_rank1']), esc(r['measured_best']), pct(r['analytical_rank1_regret'], 1), pct(r['empirical_hbench_regret'], 2),
             yn(r['rank1_in_AA_tie_set']), yn(pres[(r['scenario'], r['scale'])]['noise_equivalent_best_inclusion'])] for r in D['r1']]
    out.append(P.table(L['cap_r1'], ['scenario', 'scale', 'analytical rank 1', 'measured best', 'rank-1 regret', 'HBench regret', 'rank-1 within noise',
                                     'HBench noise incl.'], rows, 'tab:8d-r1', 'lllllrcc'))
    rows = [[esc(r['deployment']), esc(L['roles'][r['deployment']]), num(r['read_mean_ms_S0'], 2), num(r['read_mean_ms_S1'], 2), num(r['cql_requests_per_read_S0'], 0),
             num(r['cql_requests_per_read_S1'], 0), num(r['ingest_events_per_s_S1'], 1), num(r['tiebreak_score'], 3) if r['tiebreak_score'] != 'NA' else 'n/a'] for r in D['case']]
    out.append(P.table(L['cap_case'], ['deployment', 'role', 'read ms S0', 'read ms S1', 'CQL/read S0', 'CQL/read S1', 'ingest ev/s', 'tiebreak'], rows, 'tab:8d-case', 'lp{3.6cm}rrrrrr'))
    out.append(T(lang, 'tau', N))
    # 6 scalability
    out += [f"\\subsection{{{L['s6']}}}", T(lang, 'scal', N)]
    rows = []
    for b, hi in (('iot', 'S3'), ('tpcx', 'S1'), ('tsbs', 'S1')):
        xs = [r for r in D['scal'] if r['record_level'] == 'DEPLOYMENT' and r['benchmark'] == b and r['to_scale'] == hi]
        g = lambda c: rng([r[c] for r in xs if r[c] != 'NA'], 2) if any(r[c] != 'NA' for r in xs) else 'n/m'
        rows.append([BN[b], f'S0$\\to${hi}', num(xs[0]['logical_cardinality_ratio_entities'], 0), g('physical_storage_ratio_allocated'), g('physical_storage_ratio_live_sstable'),
                     g('query_population_ratio') if b != 'tsbs' else L['mixed'], g('cql_request_ratio'), g('rows_ratio') if b != 'tsbs' else 'n/m', g('latency_ratio')])
    out.append(P.table(L['cap_scal'], ['benchmark', 'scale', 'logical', 'storage alloc.', 'storage live', 'population', 'CQL', 'rows', 'latency'], rows, 'tab:8d-scal', 'llrrrrrrr'))
    out += ['\\begin{figure}[H]\\centering\\includegraphics[width=0.48\\linewidth]{figures/tsbs_roster_growth.png}\\hfill'
            '\\includegraphics[width=0.48\\linewidth]{figures/storage_growth.png}', f"\\caption{{{L['cap_fig']}}}\\label{{fig:8d-scal}}", '\\end{figure}']
    # 7 partition growth and access paths
    out += [f"\\subsection{{{L['s7']}}}", T(lang, 'partition', N)]
    cnt = defaultdict(int)
    for r in D['grow']:
        cnt[(r['partition_orientation'], r['historical_class_t1.5'])] += 1
    rows = [[esc(o), esc(c), str(n)] for (o, c), n in sorted(cnt.items())]
    out.append(P.table(L['cap_grow'], ['orientation', 'growth class', 'count'], rows, 'tab:8d-grow', 'llr'))
    rows = [[r['scale'], esc(r['variant']), esc(r['physical_plan']), esc(r['table']), num(r['session_execute_calls_per_query'], 0), num(r['client_consumed_rows_per_query'], 0),
             num(r['mean_latency_ms'], 3)] for r in D['q8'] if r['scale'] in ('S0', 'S3') and not r['variant'].endswith('_AA')]
    out.append(P.table(L['cap_q8'], ['scale', 'deployment', 'plan', 'table', 'calls', 'rows consumed', 'ms'], rows, 'tab:8d-q8', 'lllllrr'))
    rows = [[r['scale'], esc(r['baseline']), pct(r['q8_share_of_difference'], 1), num(r['ratio_hbench1_over_baseline_all_12'], 3), num(r['ratio_hbench1_over_baseline_excluding_Q8'], 3)]
            for r in D['q8c']]
    out.append(P.table(L['cap_q8c'], ['scale', 'comparison', 'Q8 share', 'ratio all 12', 'ratio w/o Q8'], rows, 'tab:8d-q8c', 'llrrr'))
    # 8 Pareto
    out += [f"\\subsection{{{L['s8']}}}", T(lang, 'pareto', N)]
    nz = {(r['scenario'], r['scale']): r for r in D['noisy']}
    rows = []
    for r in D['pres']:
        k = (r['scenario'], r['scale']); ss = [x for x in D['psens'] if x['scenario'] == k[0] and x['scale'] == k[1] and x['tolerance_variant'] == 'all_objectives']
        rows.append([esc(k[0]), k[1], num(r['pareto_retention_strict'], 2), num(nz[k]['noise_aware_retention'], 2), rng([x['retention'] for x in ss if x['eps_multiplier_k'] != '0.0'], 2)])
    out.append(P.table(L['cap_par'], ['scenario', 'scale', 'strict', 'noise-aware', 'retention k=0.5--2'], rows, 'tab:8d-par', 'llrrr'))
    rows = [[esc(r['scenario']), r['scale'], esc(r['deployment']), str(r['hbench_rank']).replace('NA', 'n/a'), num(r['read_ms'], 2), num(float(r['storage_live_bytes_3rep']) / 1e6, 1),
             num(r['load_seconds'], 2)] for r in D['pcase']]
    out.append(P.table(L['cap_pcase'], ['scenario', 'scale', 'deployment', 'HBench', 'read ms', 'storage MB', 'load s'], rows, 'tab:8d-pcase', 'lllcrrr'))
    # 9 RF1/RF3, statistics, uniqueness
    out += [f"\\subsection{{{L['s9']}}}", T(lang, 'rf', N), T(lang, 'stats', N)]
    rows = [[esc(r['scenario']), r['scale'], num(r['historical_floor_pct'], 2), num(r['hierarchical_floor_pct'], 2), r['historical_tie_set_size'], r['hierarchical_tie_set_size'],
             num(float(r['mean_relative_ci_width_hierarchical']) / float(r['mean_relative_ci_width_historical']), 1)] for r in D['hier']]
    out.append(P.table(L['cap_hier'], ['scenario', 'scale', 'floor hist.', 'floor hier.', 'tie set hist.', 'tie set hier.', 'CI width x'], rows, 'tab:8d-hier', 'llrrrrr'))
    out.append(T(lang, 'uniq', N))
    # 10 threats
    out += [f"\\subsection{{{L['s10']}}}", T(lang, 'threats', N)]
    out += appendix(lang, D, L)
    return '\n\n'.join(out) + '\n'


def appendix(lang, D, L):
    out = ['\\clearpage', f"\\appendix\\section*{{{L['app']}}}", T(lang, 'app_intro', {})]
    agg = defaultdict(lambda: [set(), 0, 0, 0, 0])
    for r in D['uq']:
        a = agg[(r['benchmark'], r['scale'])]; a[0].add(r['deployment']); a[1] += int(r['emitted_mutations']); a[2] += int(r['distinct_full_primary_keys'])
        a[3] += int(r['repeated_full_pk_mutations']) if r['status'] == 'REPEATED_FULL_PK_UPSERTS' else 0
        a[4] += int(r['repeated_full_pk_mutations']) if r['status'].startswith('EXPECTED') else 0
    rows = [[BN[b], s_, str(len(a[0])), num(a[1], 0), num(a[2], 0), num(a[3], 0), num(a[4], 0)] for (b, s_), a in sorted(agg.items())]
    out.append(P.table(L['cap_uq'], ['benchmark', 'scale', 'jobs', 'emitted', 'distinct', 'repeated', 'global merges'], rows, 'tab:8d-uq', 'llrrrrr'))
    comp = defaultdict(set)
    for r in D['inv']:
        comp[(r['benchmark'], r['deployment'])].add(r['table'])
    for b in ('iot', 'tpcx', 'tsbs'):
        out.append(f"\\subsection*{{{L['app_b'].format(b=BN[b])}}}")
        rows = [[esc(d), brk(esc(', '.join(sorted(t))))] for (bb, d), t in sorted(comp.items()) if bb == b]
        out.append(P.table(L['cap_comp'].format(b=BN[b]), ['deployment', 'tables'], rows, f'tab:8d-comp-{b}', 'lp{13cm}', long=True, size='\\scriptsize'))
        grp = defaultdict(list)
        for r in D['rows']:
            if r['benchmark'] != b:
                continue
            k = (r['benchmark'], r['scale'], r['deployment'], r['table']); by = D['byte'][k]; bu = D['buck'][k]
            sig = (r['scale'], r['table'], bu['distinct_temporal_buckets'], r['distinct_partitions'], r['physical_rows'], r['rows_per_partition_mean'], r['rows_per_partition_min'],
                   r['rows_per_partition_max'], r['rows_per_partition_std_pop'], r['rows_per_partition_p50'], r['rows_per_partition_p95'], r['rows_per_partition_p99'],
                   r['rows_per_partition_cv'], by['logical_payload_bytes_mean'], by['logical_payload_bytes_max'])
            grp[sig].append((r['deployment'], by['cassandra_estimate_partition_max_bytes_max_node']))
        rows = []
        order = {'S0': 0, 'S1': 1, 'S2': 2, 'S3': 3}
        for sig, deps in sorted(grp.items(), key=lambda x: (order[x[0][0]], x[0][1])):
            est = [float(e) for _, e in deps if e not in ('', 'UNAVAILABLE', None)]
            rows.append([sig[0], tt(sig[1]), num(sig[2], 0), num(sig[3], 0), num(sig[4], 0), num(sig[5], 1), num(sig[6], 0), num(sig[7], 0), num(sig[8], 1), num(sig[9], 0),
                         num(sig[10], 0), num(sig[11], 0), num(sig[12], 3), f'{kb(sig[13])}/{kb(sig[14])}', (rng([e / 1e3 for e in est], 1) if est else 'n/m'), str(len(deps))])
        out += ['\\begin{landscape}', '\\setlength{\\tabcolsep}{2.5pt}', P.table(L['cap_part'].format(b=BN[b]), ['scale', 'table', 'buckets', 'part. keys', 'rows', 'mean', 'min', 'max', 'sd', 'p50', 'p95', 'p99', 'CV',
                                                                              'logical KB mean/max', 'Cass. est. max KB', 'deployments'], rows, f'tab:8d-part-{b}',
                                                     'llrrrrrrrrrrrrrr', long=True, size='\\scriptsize'), '\\setlength{\\tabcolsep}{6pt}', '\\end{landscape}']
        rows = []
        for r in D['bal']:
            if r['benchmark'] != b or r['phase'] not in ('after_load', 'after_ingestion'):
                continue
            nodes = dict(x.split(':') for x in r['allocated_bytes_per_node'].split(';'))
            rows.append([r['scale'], esc(r['deployment']), num(sum(int(v) for v in nodes.values()) / 1e6, 2), *[num(int(nodes[n]) / 1e6, 2) for n in ('n1', 'n2', 'n3')],
                         pct(r['allocated_imbalance'], 2), pct(r['live_sstable_imbalance'], 2)])
        out.append(P.table(L['cap_bal'].format(b=BN[b]), ['scale', 'deployment', 'alloc. MB (3 rep.)', 'n1 MB', 'n2 MB', 'n3 MB', 'imbal. alloc.', 'imbal. live'], rows,
                           f'tab:8d-bal-{b}', 'llrrrrrr', long=True, size='\\scriptsize'))
    return out


def wrapper(lang):
    babel = '\\usepackage[english]{babel}' if lang == 'EN' else ''
    pt = '\\renewcommand{\\tablename}{Tabela}\\renewcommand{\\figurename}{Figura}\\renewcommand{\\appendixname}{Ap\\^endice}' if lang == 'PT' else ''
    return (f'\\documentclass[10pt,a4paper]{{article}}\n\\usepackage[utf8]{{inputenc}}\n\\usepackage[T1]{{fontenc}}\n{babel}\n\\usepackage{{geometry}}\\geometry{{margin=2cm}}\n'
            '\\usepackage{booktabs,longtable,array,graphicx,float,caption,hyperref,pdflscape}\n'
            f'{pt}\n\\begin{{document}}\n\\input{{schemalens_tsdb_revised_{lang}.tex}}\n\\end{{document}}\n')


def main():
    D = load(); N = numbers(D)
    P.FIG = HERE / 'figures'; P.figures(P.load())                     # same figure code as Step 8, written under step08d
    for lang in ('EN', 'PT'):
        (HERE / f'schemalens_tsdb_revised_{lang}.tex').write_text(build(lang, D, N))
        (HERE / f'schemalens_tsdb_revised_{lang}_standalone.tex').write_text(wrapper(lang))
    (HERE / 'NUMBERS_8D.json').write_text(json.dumps(N, indent=1, sort_keys=True) + '\n')
    print('PUB8D written;', len(N), 'shared numbers')


if __name__ == '__main__':
    main()
