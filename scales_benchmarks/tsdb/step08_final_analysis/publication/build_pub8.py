"""Step 8 publication builder: English and Portuguese LaTeX sections generated from ONE data pass over the analysis CSV/JSON
files of Steps 3-8 (every number in both versions comes from the same values and the same formatter), plus PNG figures.

    python build_pub8.py   -> publication/schemalens_tsdb_final_results_{EN,PT}.tex (+ standalone wrappers *_standalone.tex, figures/)
Missing cells are written as 'n/m' (not measured) or 'n/a' (not applicable) and explained in each caption; estimates are labelled.
"""
from __future__ import annotations

import csv
import json
import statistics as st
from pathlib import Path

HERE = Path(__file__).resolve().parent
S8 = HERE.parent
TS = S8.parent
REPO = TS.parents[1]
S3D, S4, S5, S6, S7 = (TS / d for d in ('step03_datasets', 'step04_single_node', 'step05_cluster', 'step06_storage_calibration', 'step07_performance'))
FIG = HERE / 'figures'
SCALES = ['S0', 'S1', 'S2', 'S3']
COL = ['#257de0', '#f47230', '#00b894']          # validated categorical slots 1-3 (dataviz reference palette)
MARK = ['o', 's', '^']


def rcsv(p):
    with Path(p).open() as f:
        return list(csv.DictReader(f))


def esc(s):
    return str(s).replace('_', r'\_').replace('%', r'\%').replace('#', r'\#').replace('&', r'\&')


def brk(s):
    """Allow line breaks after underscores and commas in long identifier lists (p-columns)."""
    return s.replace(r'\_', r'\_\allowbreak{}').replace(', ', r', \allowbreak ')


def num(x, d=2):
    if x in (None, '', 'UNAVAILABLE'):
        return 'n/m'
    if x == 'NOT_APPLICABLE':
        return 'n/a'
    x = float(x)
    return f'{x:,.{d}f}'.replace(',', r'\,')


def gb(x, d=2):
    return num(float(x) / 1e9, d) if x not in (None, '', 'UNAVAILABLE') else 'n/m'


def kb(x, d=1):
    return num(float(x) / 1e3, d) if x not in (None, '', 'UNAVAILABLE') else 'n/m'


def mb(x, d=1):
    return num(float(x) / 1e6, d) if x not in (None, '', 'UNAVAILABLE') else 'n/m'


def pct(x, d=1):
    return num(float(x) * 100, d) + r'\%' if x not in (None, '') else 'n/m'


def yn(v, L):
    return {'True': L['yes'], 'False': L['no'], True: L['yes'], False: L['no']}.get(v, str(v))


# ------------------------------------------------------------------------------------------------ language strings
L = {'EN': {'qiot': 'IoT (class mean, ms; {h} = HBench \\\\#1, H; REF = original reference).', 'qtsbs': 'TSBS (mean over the 26 variants, ms).',
            'cfg_rows': [['Cassandra', '4.1.12 (pinned digest)', '4.1.12 (pinned digest)'], ['nodes / RF', '1 / SimpleStrategy 1', '3 / NetworkTopologyStrategy dc1:3'],
                         ['consistency', 'LOCAL\\_QUORUM', 'LOCAL\\_QUORUM (2 of 3)'], ['per-node CPU / memory / heap', '4 / 6 GiB / 2 GiB', '4 / 6 GiB / 2 GiB per node'],
                         ['container swap', 'default', 'Step 5: default; Step 7: disabled (memory-swap = memory)'],
                         ['driver routing', 'single contact point', 'TokenAware(DCAware dc1), 3 contact points'],
                         ['repetitions / rounds', 'IoT 5$\\times$(10+60); TSBS 5$\\times$(2+12); TPCx 5$\\times$12 variants', 'identical'],
                         ['host', 'i7-13700, 62 GB, one SSD', 'same host (SINGLE\\_HOST\\_MULTI\\_CONTAINER)']],
            'q_rows': [['IoT', '12 (Q1--Q12)', '229 (20 per class; Q5: 9)', 'uniform class weighting; Q1\\_I00 in the primary workload; devices d\\_0--d\\_8 only (fixed population); BLOCKED\\_UPSTREAM\\_SEMANTIC\\_VALIDATION'],
                       ['TPCx', 'Q\\_INGEST, Q\\_READ\\_2\\_WINDOWS', '120 probes, 2 readers', '130 seed + 500 dynamic steps, 3 sensors, 900 B padding; reads span all stations'],
                       ['TSBS', '16 templates $\\times$ 2 cohorts', '96 instance keys', '36 full-roster keys (bound to the actual host inventory), 60 fixed host-subset keys; natural cohort primary']],
            'yes': 'yes', 'no': 'no', 'title': 'Final results: SchemaLens TSDB scalability campaign',
            'sec': ['Scope and classification', 'Experimental configuration', 'Datasets', 'Query classes and coverage', 'Frozen deployments and baselines',
                    'Experimental coverage', 'Physical storage', 'Bucket and partition statistics', 'Physical storage per node',
                    'Deployment-level latency', 'Query-level latency', 'Throughput', 'Preservation metrics', 'Pareto analysis', 'Explainability',
                    'Supplementary protocols (not executed)', 'V20/V60 occupancy', 'Main conclusions', 'Threats to validity', 'Reproducibility'],
            'scope': ('The campaign is classified as FROZEN\\_SELECTION\\_ROBUSTNESS: the SchemaLens V3 activation, candidate specifications, query and write plans, '
                      'physical DDL, Stage~7/8 and the HBench were frozen before any measurement reported here and were never changed by these results. '
                      'Scales S0--S3 are cardinality experiments (more devices, stations or hosts with the same temporal horizon); they are \\emph{not} '
                      'V20/V60 occupancy experiments. All three Cassandra nodes run on one physical host (SINGLE\\_HOST\\_MULTI\\_CONTAINER).'),
            'na': 'n/m = not measured; n/a = not applicable.',
            'cfg_cap': 'Experimental configurations (Step~4 single node RF1; Steps~5/7 three nodes RF3).',
            'ds_cap': 'Dataset characteristics of {b} per scale (validated datasets; physical storage = Step~6 aggregate allocated bytes of the whole deployment universe, RF3, three replicas).',
            'q_cap': 'Query classes and coverage.', 'dep_cap': 'Frozen deployments, references and A/A controls of {b}.',
            'cov_cap': 'Definitive coverage matrix (timed records recounted from raw files; missing performance scenarios are not estimated).',
            'sto_cap': 'Physical storage of {b} (Step~6, RF3, aggregate allocated bytes over three replicas; error vs. the frozen Step~5 linear projection, median over deployments).',
            'part_cap': 'Bucket and partition statistics of {b} at S3 (exact reconstruction through the frozen materializers and DDL, validated against Step~6 row counts; logical payload = uncompressed cell bytes without Cassandra overhead; Cassandra estimate = compacted partition maximum from tablestats).',
            'node_cap': 'Allocated bytes per node at S3 (Step~6, du; every node holds one replica).',
            'lat_cap': 'Deployment-level latency of {b} (decision metric, mean ms with 95\\% paired bootstrap interval for the S0 control and the largest completed scale).',
            'qlat_cap': 'Query-level latency.', 'thr_cap': 'TPCx ingestion throughput (events/s, measured synchronous ingestion with outbox, mean of 5 repetitions).',
            'pres_cap': 'Preservation metrics recomputed in Step~8 from the complete measured universes (DSR = design-space reduction; DStR = decision stability rate S0$\\rightarrow$Sk).',
            'par_cap': 'Strict Pareto retention (read, storage, write) and the predeclared noise-aware sensitivity analysis.',
            'fig_lat': 'Decision-metric latency by scale: best HBench member (hollow markers), best viable deployment (wide line) and external reference. Where the hollow markers sit on the wide line, the best HBench member is the best viable deployment or within a few percent of it (exact values in the tables).',
            'fig_sto': 'Physical storage of the whole deployment universe by scale (Step~6, log--log).',
            'fig_tsbs': 'TSBS: latency growth S0$\\rightarrow$S1 of full-roster templates versus fixed host-subset templates.'},
     'PT': {'qiot': 'IoT (média por classe, ms; {h} = HBench \\\\#1, H; REF = referência original).', 'qtsbs': 'TSBS (média das 26 variantes, ms).',
            'cfg_rows': [['Cassandra', '4.1.12 (digest fixo)', '4.1.12 (digest fixo)'], ['nós / RF', '1 / SimpleStrategy 1', '3 / NetworkTopologyStrategy dc1:3'],
                         ['consistência', 'LOCAL\\_QUORUM', 'LOCAL\\_QUORUM (2 de 3)'], ['CPU / memória / heap por nó', '4 / 6 GiB / 2 GiB', '4 / 6 GiB / 2 GiB por nó'],
                         ['swap do contêiner', 'padrão', 'Step 5: padrão; Step 7: desligado (memory-swap = memory)'],
                         ['roteamento do driver', 'um ponto de contato', 'TokenAware(DCAware dc1), 3 pontos de contato'],
                         ['repetições / rodadas', 'IoT 5$\\times$(10+60); TSBS 5$\\times$(2+12); TPCx 5$\\times$12 variantes', 'idêntico'],
                         ['host', 'i7-13700, 62 GB, um SSD', 'mesmo host (SINGLE\\_HOST\\_MULTI\\_CONTAINER)']],
            'q_rows': [['IoT', '12 (Q1--Q12)', '229 (20 por classe; Q5: 9)', 'peso uniforme por classe; Q1\\_I00 na carga primária; só os dispositivos d\\_0--d\\_8 (população fixa); BLOCKED\\_UPSTREAM\\_SEMANTIC\\_VALIDATION'],
                       ['TPCx', 'Q\\_INGEST, Q\\_READ\\_2\\_WINDOWS', '120 sondas, 2 leitores', '130 passos de seed + 500 dinâmicos, 3 sensores, padding de 900 B; leituras cobrem todas as estações'],
                       ['TSBS', '16 templates $\\times$ 2 coortes', '96 chaves de instância', '36 chaves de roster completo (atadas ao inventário real de hosts), 60 de subconjunto fixo; coorte natural primária']],
            'yes': 'sim', 'no': 'não', 'title': 'Resultados finais: campanha de escalabilidade SchemaLens TSDB',
            'sec': ['Escopo e classificação', 'Configuração experimental', 'Datasets', 'Classes de consulta e cobertura', 'Implantações congeladas e baselines',
                    'Cobertura experimental', 'Armazenamento físico', 'Estatísticas de buckets e partições', 'Armazenamento físico por nó',
                    'Latência por implantação', 'Latência por consulta', 'Vazão', 'Métricas de preservação', 'Análise de Pareto', 'Explicabilidade',
                    'Protocolos suplementares (não executados)', 'Ocupação V20/V60', 'Conclusões principais', 'Ameaças à validade', 'Reprodutibilidade'],
            'scope': ('A campanha é classificada como FROZEN\\_SELECTION\\_ROBUSTNESS: a ativação do SchemaLens V3, as especificações de candidatos, os planos de '
                      'consulta e escrita, a DDL física, o Stage~7/8 e o HBench foram congelados antes de qualquer medição aqui relatada e nunca foram alterados '
                      'por estes resultados. As escalas S0--S3 são experimentos de cardinalidade (mais dispositivos, estações ou hosts com o mesmo horizonte '
                      'temporal); \\emph{não} são experimentos de ocupação V20/V60. Os três nós Cassandra rodam num único host físico (SINGLE\\_HOST\\_MULTI\\_CONTAINER).'),
            'na': 'n/m = não medido; n/a = não se aplica.',
            'cfg_cap': 'Configurações experimentais (Step~4 nó único RF1; Steps~5/7 três nós RF3).',
            'ds_cap': 'Características dos datasets de {b} por escala (datasets validados; armazenamento físico = bytes alocados agregados do universo inteiro de implantações no Step~6, RF3, três réplicas).',
            'q_cap': 'Classes de consulta e cobertura.', 'dep_cap': 'Implantações congeladas, referências e controles A/A de {b}.',
            'cov_cap': 'Matriz de cobertura definitiva (registros cronometrados recontados dos arquivos brutos; cenários de desempenho ausentes não são estimados).',
            'sto_cap': 'Armazenamento físico de {b} (Step~6, RF3, bytes alocados agregados nas três réplicas; erro frente à projeção linear congelada do Step~5, mediana entre implantações).',
            'part_cap': 'Estatísticas de buckets e partições de {b} em S3 (reconstrução exata pelos materializadores e DDL congelados, validada contra as contagens do Step~6; payload lógico = bytes de células não comprimidos, sem overhead do Cassandra; estimativa Cassandra = máximo de partição compactada do tablestats).',
            'node_cap': 'Bytes alocados por nó em S3 (Step~6, du; cada nó guarda uma réplica).',
            'lat_cap': 'Latência por implantação de {b} (métrica de decisão, média em ms com intervalo bootstrap pareado de 95\\% no controle S0 e na maior escala completa).',
            'qlat_cap': 'Latência por consulta.', 'thr_cap': 'Vazão de ingestão do TPCx (eventos/s, ingestão síncrona medida com outbox, média de 5 repetições).',
            'pres_cap': 'Métricas de preservação recalculadas no Step~8 a partir dos universos medidos completos (DSR = redução do espaço de projeto; DStR = taxa de estabilidade de decisão S0$\\rightarrow$Sk).',
            'par_cap': 'Retenção de Pareto estrita (leitura, armazenamento, escrita) e a análise de sensibilidade com tolerância pré-declarada.',
            'fig_lat': 'Latência da métrica de decisão por escala: melhor membro do HBench (marcadores vazados), melhor implantação viável (linha larga) e referência externa. Onde os marcadores vazados ficam sobre a linha larga, o melhor membro do HBench é a melhor implantação viável ou fica a poucos por cento dela (valores exatos nas tabelas).',
            'fig_sto': 'Armazenamento físico do universo inteiro de implantações por escala (Step~6, log--log).',
            'fig_tsbs': 'TSBS: crescimento de latência S0$\\rightarrow$S1 dos templates de roster completo frente aos de subconjunto fixo de hosts.'}}

PROSE = json.loads((HERE / 'prose8.json').read_text())          # narrative paragraphs (EN/PT), numbers referenced by key from DATA


# ------------------------------------------------------------------------------------------------ data
def load():
    D = {}
    D['cov'] = rcsv(S8 / 'scalability_analysis/COVERAGE_MATRIX.csv')
    D['perf'] = rcsv(S7 / 'analysis/PERFORMANCE_BY_SCALE.csv')
    D['pres'] = rcsv(S8 / 'statistical_analysis/PRESERVATION_AUDIT.csv')
    D['dstr'] = rcsv(S8 / 'statistical_analysis/DSTR_AUDIT.csv')
    D['strict'] = rcsv(S8 / 'pareto_analysis/STRICT_FRONTIER.csv')
    D['noisy'] = rcsv(S8 / 'pareto_analysis/NOISE_AWARE_FRONTIER.csv')
    D['agg'] = [r for r in rcsv(S6 / 'analysis/STORAGE_AGGREGATE_SCALES.csv') if r['phase'] in ('after_load', 'after_ingestion')]
    D['err'] = rcsv(S6 / 'analysis/STORAGE_PREDICTION_ERROR.csv')
    D['rows'] = rcsv(S8 / 'partition_analysis/PARTITION_ROW_STATISTICS.csv')
    D['buck'] = {(r['benchmark'], r['scale'], r['deployment'], r['table']): r for r in rcsv(S8 / 'partition_analysis/BUCKET_DISTRIBUTION.csv')}
    D['byte'] = {(r['benchmark'], r['scale'], r['deployment'], r['table']): r for r in rcsv(S8 / 'partition_analysis/PARTITION_BYTE_STATISTICS.csv')}
    D['inv'] = rcsv(S8 / 'partition_analysis/PARTITION_KEY_INVENTORY.csv')
    D['node'] = rcsv(S8 / 'partition_analysis/PER_NODE_DISTRIBUTION.csv')
    D['qcls'] = rcsv(S7 / 'analysis/QUERY_CLASS_RESULTS.csv')
    D['roster'] = rcsv(S7 / 'analysis/TSBS_ROSTER_GROWTH.csv')
    D['ds'] = rcsv(S3D / '09_dataset_storage_summary.csv')
    D['assoc'] = rcsv(S8 / 'scalability_analysis/EMPIRICAL_ASSOCIATIONS.csv')
    D['red'] = rcsv(S8 / 'supplementary_protocols/TSBS_REDUCED_PROTOCOL_SUMMARY.csv')
    D['redrt'] = rcsv(S8 / 'supplementary_protocols/TSBS_REDUCED_RUNTIME_ESTIMATE.csv')
    D['v2060'] = rcsv(S6 / 'analysis/V20_V60_FEASIBILITY.csv')
    D['mm'] = json.loads((S7 / 'analysis/METHOD_METRICS_BY_SCALE.json').read_text())
    D['hb'] = {r['scenario']: r['hbench'].split(';') for r in D['pres']}
    return D


METRIC = {'iot': 'decision_metric_uniform_class_mean_ms', 'tpcx': 'decision_metric_read_mean_ms', 'tsbs_natural': 'natural_mix_mean_ms', 'tsbs_aligned': 'aligned_mix_mean_ms'}
CI = {'iot': ('ci_lo', 'ci_hi'), 'tpcx': ('ci_lo', 'ci_hi'), 'tsbs_natural': ('natural_ci_lo', 'natural_ci_hi'), 'tsbs_aligned': ('aligned_ci_lo', 'aligned_ci_hi')}
NAME = {'iot': 'IoT-Benchmark', 'tpcx': 'TPCx-IoT (research adaptation)', 'tsbs': 'TSBS cpu-only'}


def role(b, v, D, Lx):
    key = 'tsbs_natural' if b == 'tsbs' else b
    if v.lower().endswith('_aa'):
        return 'A/A'
    if v.startswith(('BASELINE', 'b_tpcx', 'B_tsbs')):
        return 'REF'
    hb = D['hb'][key]
    return f'HBench \\#{hb.index(v) + 1}' if v in hb else 'V3'


# ------------------------------------------------------------------------------------------------ figures
def figures(D):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    FIG.mkdir(exist_ok=True)
    plt.rcParams.update({'font.size': 8, 'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'grid.color': '#e6e6e6',
                         'grid.linewidth': 0.6, 'axes.edgecolor': '#9c9c9c', 'axes.labelcolor': '#333333', 'xtick.color': '#555555', 'ytick.color': '#555555'})
    fig, axs = plt.subplots(1, 4, figsize=(7.2, 2.1))
    for ax, key in zip(axs, ('iot', 'tpcx', 'tsbs_natural', 'tsbs_aligned')):
        b = key.split('_')[0]; sc = [s for s in SCALES if any(p['benchmark'] == b and p['scale'] == s for p in D['perf'])]
        ref = {'iot': 'BASELINE_ORIGINAL', 'tpcx': 'b_tpcx_logical_raw', 'tsbs': 'B_tsbs_series_bigint'}[b]
        series = {'HBench best': [], 'viable best': [], 'reference': []}
        for s in sc:
            ps = {p['variant']: float(p[METRIC[key]]) for p in D['perf'] if p['benchmark'] == b and p['scale'] == s}
            viable = {v: x for v, x in ps.items() if not v.lower().endswith('_aa') and not v.startswith(('BASELINE', 'b_tpcx', 'B_tsbs'))}
            series['HBench best'].append(min(ps[h] for h in D['hb'][key] if h in ps)); series['viable best'].append(min(viable.values())); series['reference'].append(ps[ref])
        order = [('viable best', 1, 3.2, 'full'), ('HBench best', 0, 1.2, 'none'), ('reference', 2, 1.6, 'full')]   # viable drawn wide underneath
        for lab, i, lw, fill in order:
            ax.plot(range(len(sc)), series[lab], color=COL[i], marker=MARK[i], markersize=5 if fill == 'none' else 4, linewidth=lw, fillstyle=fill,
                    markeredgewidth=1.2, label=lab, zorder=3 if fill == 'none' else 2)
        ax.set_xticks(range(len(sc))); ax.set_xticklabels(sc); ax.set_title(key.replace('_', ' '), fontsize=8, color='#333333')
        ax.set_ylabel('ms' if key == 'iot' else '')
    axs[0].legend(frameon=False, fontsize=6.5, loc='best')
    fig.tight_layout(); fig.savefig(FIG / 'latency_by_scale.png', dpi=200); plt.close(fig)
    fig, ax = plt.subplots(figsize=(3.4, 2.4))
    for i, b in enumerate(('iot', 'tpcx', 'tsbs')):
        xs, ys = [], []
        for s in SCALES:
            u = [float(r['aggregate_allocated_bytes']) for r in D['agg'] if r['benchmark'] == b and r['scale'] == s]
            if u:
                xs.append(float(next(r['logical_units'] for r in D['agg'] if r['benchmark'] == b and r['scale'] == s))); ys.append(sum(u) / 1e9)
        ax.loglog(xs, ys, color=COL[i], marker=MARK[i], markersize=4, linewidth=1.6, label=b.upper())
        ax.annotate(b.upper(), (xs[-1], ys[-1]), textcoords='offset points', xytext=(4, 0), fontsize=7, color='#333333')
    ax.set_xlabel('logical units (cells / events)'); ax.set_ylabel('GB (RF3, 3 replicas)'); ax.legend(frameon=False, fontsize=6.5)
    fig.tight_layout(); fig.savefig(FIG / 'storage_growth.png', dpi=200); plt.close(fig)
    fig, ax = plt.subplots(figsize=(3.4, 2.4))
    for i, (lab, flag) in enumerate((('full roster', 'True'), ('fixed subset', 'False'))):
        ys = sorted(float(r['ratio_S1_over_S0']) for r in D['roster'] if r['complete_host_roster'] == flag)
        ax.scatter([i] * len(ys), ys, color=COL[i], marker=MARK[i], s=18, label=f'{lab} (n={len(ys)})', edgecolors='white', linewidths=0.5)
    ax.set_xticks([0, 1]); ax.set_xticklabels(['full roster', 'fixed subset']); ax.set_ylabel('latency ratio S1/S0'); ax.set_xlim(-0.6, 1.6)
    ax.legend(frameon=False, fontsize=6.5)
    fig.tight_layout(); fig.savefig(FIG / 'tsbs_roster_growth.png', dpi=200); plt.close(fig)


# ------------------------------------------------------------------------------------------------ tables
LANG = {'cur': 'EN'}
TR_PT = {'deployment': 'implantação', 'role': 'papel', 'physical tables': 'tabelas físicas', 'scale': 'escala', 'universe GB': 'universo GB',
         'reference MB': 'referência MB', 'ref. B/unit': 'ref. B/unidade', 'largest deployment (MB)': 'maior implantação (MB)', 'pred. error': 'erro de previsão',
         'table': 'tabela', 'rows': 'linhas', 'partitions': 'partições', 'rows/part. mean': 'linhas/part. média', 'logical max KB': 'máx. lógico KB',
         'Cassandra max KB': 'máx. Cassandra KB', 'deployment (3 largest)': 'implantação (3 maiores)', 'class': 'classe', 'cohort': 'coorte',
         'population': 'população', 'scenario': 'cenário', 'best incl.': 'incl. melhor', 'rank-1': 'rank 1', 'noise incl.': 'incl. ruído', 'near 5\\%': 'perto 5\\%',
         'strict': 'estrita', 'noise-aware': 'com tolerância', 'performance': 'desempenho', 'timed records': 'registros cronometrados',
         'storage (Step 6)': 'armazenamento (Step 6)', 'measured': 'medido', 'fixed subset': 'subconjunto fixo', 'full roster': 'roster completo',
         'devices': 'dispositivos', 'stations': 'estações', 'metric cells': 'células de métrica', 'events': 'eventos', 'raw files (MB)': 'arquivos brutos (MB)',
         'Cassandra RF3 universe (GB)': 'universo Cassandra RF3 (GB)', 'instances': 'instâncias', 'notes': 'observações', 'aligned': 'alinhada',
         'classes / templates': 'classes / templates', 'CQL/read S0': 'CQL/leitura S0', 'CQL/read S1': 'CQL/leitura S1', 'n/m': 'n/m', 'n/a': 'n/a'}


def tr(x):
    return TR_PT.get(x, x) if LANG['cur'] == 'PT' and isinstance(x, str) else x

def table(cap, head, rows, label, fmt=None, long=False, size='\\footnotesize'):
    fmt = fmt or 'l' * len(head)
    if long:
        head = [tr(h) for h in head]; rows = [[tr(c) for c in r] for r in rows]
        out = [size, f'\\begin{{longtable}}{{{fmt}}}', f'\\caption{{{cap}}}\\label{{{label}}}\\\\', '\\toprule', ' & '.join(head) + r' \\', '\\midrule\\endfirsthead',
               '\\toprule', ' & '.join(head) + r' \\', '\\midrule\\endhead']
        out += [' & '.join(map(str, r)) + r' \\' for r in rows] + ['\\bottomrule', '\\end{longtable}', '\\normalsize']
        return '\n'.join(out)
    head = [tr(h) for h in head]; rows = [[tr(c) for c in r] for r in rows]
    out = ['\\begin{table}[H]\\centering', size, f'\\caption{{{cap}}}\\label{{{label}}}', '\\slfit{%',
           f'\\begin{{tabular}}{{{fmt}}}', '\\toprule', ' & '.join(head) + r' \\', '\\midrule']
    out += [' & '.join(map(str, r)) + r' \\' for r in rows] + ['\\bottomrule', '\\end{tabular}}', '\\end{table}']
    return '\n'.join(out)


def build(lang, D):
    LANG['cur'] = lang
    T = L[lang]; P = PROSE[lang]; S = []
    S.append('\\ifdefined\\slbox\\else\\newsavebox\\slbox\\fi\n\\providecommand{\\slfit}[1]{\\sbox{\\slbox}{#1}\\ifdim\\wd\\slbox>\\linewidth\\resizebox{\\linewidth}{!}{\\usebox{\\slbox}}\\else\\usebox{\\slbox}\\fi}'
             + ('\n\\renewcommand{\\tablename}{Tabela}\\renewcommand{\\figurename}{Figura}' if lang == 'PT' else ''))
    sec = iter(T['sec'])
    S.append(f'% Generated by build_pub8.py from Steps 3-8 analysis files; identical numbers in EN and PT.\n\\section{{{T["title"]}}}\\label{{sec:final-{lang.lower()}}}')
    S.append(f'\\subsection{{{next(sec)}}}\n{T["scope"]}')
    S.append(f'\\subsection{{{next(sec)}}}')
    S.append(table(T['cfg_cap'], ['', 'Step 4 (RF1)', 'Steps 5/7 (RF3)'], T['cfg_rows'], 'tab:cfg-' + lang, 'lp{4.4cm}p{6.4cm}'))
    S.append(f'\\subsection{{{next(sec)}}}')
    for b in ('iot', 'tpcx', 'tsbs'):
        rows = []
        for s in SCALES:
            ds = next((r for r in D['ds'] if r['benchmark'] == b and r['scale'] in (s, s + 'R')), None)
            u = sum(float(r['aggregate_allocated_bytes']) for r in D['agg'] if r['benchmark'] == b and r['scale'] == s)
            ent = {'iot': [9, 90, 900, 9000], 'tpcx': [2, 20, 200, 500], 'tsbs': [40, 400, 4000, 40000]}[b][SCALES.index(s)]
            units = next(r['logical_units'] for r in D['agg'] if r['benchmark'] == b and r['scale'] == s)
            rows.append([s + ('-N' if b == 'tsbs' else ''), num(ent, 0), num(units, 0), mb(ds['raw_dataset_bytes']) if ds else 'n/m', gb(u, 3)])
        head = ['scale', {'iot': 'devices', 'tpcx': 'stations', 'tsbs': 'hosts'}[b], {'iot': 'metric cells', 'tpcx': 'events', 'tsbs': 'metric cells'}[b], 'raw files (MB)', 'Cassandra RF3 universe (GB)']
        S.append(table(T['ds_cap'].format(b=NAME[b]), head, rows, f'tab:ds-{b}-{lang}', 'lrrrr'))
    S.append(f'\\subsection{{{next(sec)}}}')
    S.append(table(T['q_cap'], ['benchmark', 'classes / templates', 'instances', 'notes'], [[brk(c) for c in r] for r in T['q_rows']],
        'tab:q-' + lang, 'p{1.2cm}p{3cm}p{2.6cm}p{6.4cm}'))
    S.append(f'\\subsection{{{next(sec)}}}')
    for b in ('iot', 'tpcx', 'tsbs'):
        tabs = {}
        for r in D['inv']:
            if r['benchmark'] == b:
                tabs.setdefault(r['deployment'], []).append(r['table'])
        vs = sorted({p['variant'] for p in D['perf'] if p['benchmark'] == b and p['scale'] == 'S0'}, key=lambda v: (role(b, v, D, T), v))
        rows = [[esc(v), role(b, v, D, T), brk(esc(', '.join(sorted(tabs.get(v.replace('_AA', '').replace('_aa', ''), tabs.get('BASELINE_ORIGINAL', []) if v.startswith('BASELINE') else [])))))] for v in vs]
        S.append(table(T['dep_cap'].format(b=NAME[b]), ['deployment', 'role', 'physical tables'], rows, f'tab:dep-{b}-{lang}', 'llp{8cm}', long=(b == 'tsbs')))
    S.append(f'\\subsection{{{next(sec)}}}')
    S.append(table(T['cov_cap'], ['benchmark', 'scale', 'performance', 'timed records', 'storage (Step 6)'],
                   [[r['benchmark'], r['scale'], esc(r['performance_status']), num(r['timed_records_recounted'], 0) if r['performance_status'].startswith('COMPLETE') else 'n/m',
                     'measured'] for r in D['cov']], 'tab:cov-' + lang, 'llllr'))
    S.append(P['coverage'])
    S.append(f'\\subsection{{{next(sec)}}}')
    for b in ('iot', 'tpcx', 'tsbs'):
        ref = {'iot': 'BASELINE_ORIGINAL', 'tpcx': 'b_tpcx_logical_raw', 'tsbs': 'B_tsbs_series_bigint'}[b]; rows = []
        for s in SCALES:
            x = [r for r in D['agg'] if r['benchmark'] == b and r['scale'] == s]; rf = next(r for r in x if r['deployment'] == ref)
            big = max(x, key=lambda r: float(r['aggregate_allocated_bytes']))
            e = [float(r['relative_error']) for r in D['err'] if r['benchmark'] == b and r['scale'] == s]
            rows.append([s, gb(sum(float(r['aggregate_allocated_bytes']) for r in x), 3), mb(rf['aggregate_allocated_bytes']), num(rf['allocated_bytes_per_logical_unit'], 1),
                         f"{esc(big['deployment'])} ({mb(big['aggregate_allocated_bytes'])})", pct(st.median(e))])
        S.append(table(T['sto_cap'].format(b=NAME[b]), ['scale', 'universe GB', 'reference MB', 'ref. B/unit', 'largest deployment (MB)', 'pred. error'], rows, f'tab:sto-{b}-{lang}', 'lrrrlr'))
    S.append(f'\\begin{{figure}}[H]\\centering\\includegraphics[width=0.55\\linewidth]{{figures/storage_growth.png}}\\caption{{{T["fig_sto"]}}}\\end{{figure}}')
    S.append(P['storage'])
    S.append(f'\\subsection{{{next(sec)}}}')
    for b in ('iot', 'tpcx', 'tsbs'):
        seen, rows = set(), []
        for r in D['rows']:
            if r['benchmark'] != b or r['scale'] != 'S3' or r['table'] in seen:
                continue
            seen.add(r['table']); k = (b, 'S3', r['deployment'], r['table']); bu, by = D['buck'][k], D['byte'][k]
            rows.append([esc(r['table']), num(r['physical_rows'], 0), num(r['distinct_partitions'], 0), num(bu['distinct_temporal_buckets'], 0) if bu['distinct_temporal_buckets'] != 'NOT_APPLICABLE' else 'n/a',
                         num(r['rows_per_partition_mean'], 1), f"{num(r['rows_per_partition_min'], 0)}/{num(r['rows_per_partition_p50'], 0)}/{num(r['rows_per_partition_p99'], 0)}/{num(r['rows_per_partition_max'], 0)}",
                         num(r['rows_per_partition_cv'], 3), kb(by['logical_payload_bytes_max']), kb(by['cassandra_estimate_partition_max_bytes_max_node'])])
        S.append(table(T['part_cap'].format(b=NAME[b]), ['table', 'rows', 'partitions', 'buckets', 'rows/part. mean', 'min/p50/p99/max', 'CV', 'logical max KB', 'Cassandra max KB'],
                       rows, f'tab:part-{b}-{lang}', 'lrrrrrrrr', size='\\scriptsize'))
    S.append(P['partition'])
    S.append(f'\\subsection{{{next(sec)}}}')
    rows = []
    for b in ('iot', 'tpcx', 'tsbs'):
        x = [r for r in D['node'] if r['benchmark'] == b and r['scale'] == 'S3']
        for d in sorted({r['deployment'] for r in x}, key=lambda d: -sum(float(r['allocated_physical_bytes']) for r in x if r['deployment'] == d))[:3]:
            vals = [r for r in x if r['deployment'] == d]
            rows.append([b, esc(d)] + [mb(next(r['allocated_physical_bytes'] for r in vals if r['node'].endswith(n))) for n in ('n1', 'n2', 'n3')])
    S.append(table(T['node_cap'], ['benchmark', 'deployment (3 largest)', 'n1 MB', 'n2 MB', 'n3 MB'], rows, 'tab:node-' + lang, 'llrrr'))
    S.append(f'\\subsection{{{next(sec)}}}')
    S.append(f'\\begin{{figure}}[H]\\centering\\includegraphics[width=\\linewidth]{{figures/latency_by_scale.png}}\\caption{{{T["fig_lat"]}}}\\end{{figure}}')
    for key in ('iot', 'tpcx', 'tsbs_natural', 'tsbs_aligned'):
        b = key.split('_')[0]; sc = [s for s in SCALES if any(p['benchmark'] == b and p['scale'] == s for p in D['perf'])]
        vs = sorted({p['variant'] for p in D['perf'] if p['benchmark'] == b}, key=lambda v: float(next(p[METRIC[key]] for p in D['perf'] if p['benchmark'] == b and p['scale'] == sc[-1] and p['variant'] == v)))
        rows = []
        for v in vs:
            row = [esc(v), role(b, v, D, T)]
            for s in sc:
                p = next(p for p in D['perf'] if p['benchmark'] == b and p['scale'] == s and p['variant'] == v)
                lo, hi = CI[key]
                row.append(num(p[METRIC[key]]) + (f" [{num(p[lo])}, {num(p[hi])}]" if s in (sc[0], sc[-1]) else ''))
            rows.append(row)
        S.append(table(T['lat_cap'].format(b=NAME[b] + (' ' + key.split('_')[1] if '_' in key else '')), ['deployment', 'role'] + sc, rows, f'tab:lat-{key}-{lang}',
                       'll' + 'r' * len(sc), long=(b == 'tsbs'), size='\\scriptsize'))
    S.append(P['latency'])
    S.append(f'\\subsection{{{next(sec)}}}')
    hb_iot = D['hb']['iot'][0]
    rows = []
    for c in [f'Q{i}' for i in range(1, 13)]:
        row = [c]
        for v in (hb_iot, 'BASELINE_ORIGINAL'):
            for s in SCALES:
                x = next((r for r in D['qcls'] if r['scale'] == s and r['variant'] == v and r['class'] == c), None)
                row.append(num(x['class_mean_ms']) if x else 'n/m')
        rows.append(row)
    S.append(table(T['qlat_cap'] + ' IoT (class mean ms; ' + esc(hb_iot) + ' = HBench \\#1 vs. original reference).', ['class'] + [f'H {s}' for s in SCALES] + [f'REF {s}' for s in SCALES],
                   rows, 'tab:qiot-' + lang, 'l' + 'r' * 8, size='\\scriptsize'))
    rows = [[r['cohort'], esc(r['query_class']), 'full roster' if r['complete_host_roster'] == 'True' else 'fixed subset', num(r['S0_mean_ms_all_variants']), num(r['S1_mean_ms_all_variants']),
             num(r['ratio_S1_over_S0'])] for r in D['roster']]
    S.append(table(T['qlat_cap'] + ' ' + T['qtsbs'], ['cohort', 'template', 'population', 'S0-N', 'S1-N', 'S1/S0'], rows, 'tab:qtsbs-' + lang, 'llllrr',
                   long=True, size='\\scriptsize'))
    S.append(f'\\begin{{figure}}[H]\\centering\\includegraphics[width=0.55\\linewidth]{{figures/tsbs_roster_growth.png}}\\caption{{{T["fig_tsbs"]}}}\\end{{figure}}')
    S.append(f'\\subsection{{{next(sec)}}}')
    rows = []
    for v in sorted({p['variant'] for p in D['perf'] if p['benchmark'] == 'tpcx'}):
        ps = {p['scale']: p for p in D['perf'] if p['benchmark'] == 'tpcx' and p['variant'] == v}
        rows.append([esc(v), role('tpcx', v, D, T)] + [num(ps[s]['ingest_events_per_second_mean'], 1) for s in ('S0', 'S1')] +
                    [num(ps[s]['mean_cql_requests_per_read'], 1) for s in ('S0', 'S1')])
    S.append(table(T['thr_cap'], ['deployment', 'role', 'ev/s S0', 'ev/s S1', 'CQL/read S0', 'CQL/read S1'], rows, 'tab:thr-' + lang, 'llrrrr', size='\\scriptsize'))
    S.append(P['throughput'])
    S.append(f'\\subsection{{{next(sec)}}}')
    rows = [[esc(r['scenario']), r['scale'], num(r['DSR_design_space_reduction'], 3), yn(r['strict_best_inclusion'], T), yn(r['analytical_rank1_accuracy'], T),
             yn(r['noise_equivalent_best_inclusion'], T), yn(r['top3_preservation'], T), yn(r['near_best_5pct'], T), pct(r['regret'], 2), num(r['pareto_retention_strict'], 2),
             num(r['kendall_tau_selector_vs_measured'], 2)] for r in D['pres']]
    S.append(table(T['pres_cap'], ['scenario', 'scale', 'DSR', 'best incl.', 'rank-1', 'noise incl.', 'top-3', 'near 5\\%', 'regret', 'Pareto', '$\\tau$'], rows, 'tab:pres-' + lang,
                   'llrcccccrrr', size='\\scriptsize'))
    S.append('DStR: ' + '; '.join(f"{esc(r['scenario'])} {r['pair']} = {num(r['DStR'], 2)}" for r in D['dstr']) + '.')
    S.append(P['preservation'])
    S.append(f'\\subsection{{{next(sec)}}}')
    nz = {(r['scenario'], r['scale']): r for r in D['noisy']}
    rows = [[esc(r['scenario']), r['scale'], r['frontier_size'], num(r['strict_retention'], 2), num(nz[(r['scenario'], r['scale'])]['noise_aware_retention'], 2),
             pct(nz[(r['scenario'], r['scale'])]['eps_read']), pct(nz[(r['scenario'], r['scale'])]['eps_write'])] for r in D['strict']]
    S.append(table(T['par_cap'], ['scenario', 'scale', '|front|', 'strict', 'noise-aware', '$\\varepsilon_{read}$', '$\\varepsilon_{write}$'], rows, 'tab:par-' + lang, 'llrrrrr'))
    S.append(P['pareto'])
    for k in ('explain', 'supplementary', 'v2060', 'conclusions', 'threats', 'repro'):
        S.append(f'\\subsection{{{next(sec)}}}\n' + P[k])
    S.append(T['na'])
    return '\n\n'.join(S) + '\n'


def wrapper(lang):
    babel = '\\usepackage[english]{babel}' if lang == 'EN' else ''
    return (f'\\documentclass[10pt,a4paper]{{article}}\n\\usepackage[utf8]{{inputenc}}\n\\usepackage[T1]{{fontenc}}\n{babel}\n\\usepackage{{geometry}}\\geometry{{margin=2cm}}\n'
            '\\usepackage{booktabs,longtable,array,graphicx,float,caption,hyperref}\n\\begin{document}\n'
            f'\\input{{schemalens_tsdb_final_results_{lang}.tex}}\n\\end{{document}}\n')


def main():
    D = load(); figures(D)
    for lang in ('EN', 'PT'):
        (HERE / f'schemalens_tsdb_final_results_{lang}.tex').write_text(build(lang, D))
        (HERE / f'schemalens_tsdb_final_results_{lang}_standalone.tex').write_text(wrapper(lang))
    print('PUB8 written')


if __name__ == '__main__':
    main()
