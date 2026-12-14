"""B4: TABLES_FOR_ARTICLE.md + INTERRUPTIONS.json (consolidated) from analysis/*.csv and runs/*/CAMPAIGN_STATE.json.

    python -B harness/tables_b4.py
"""
import csv
import json
from pathlib import Path

STEP = Path(__file__).resolve().parents[1]
A = STEP / 'analysis'
PV, MID, DEV = 'TPCX-DL-1.0', 'B', 'D1;D2;D4;D5;D6;D7;D11;D12'
TAG = f'`protocol_version={PV}` · `machine_id={MID}` · `deviation_ids={DEV}`'
NOTE_EN = ('Measured under the bounded-deadline protocol (TPCX-DL-1.0; deviations D1, D2, D4–D7, D11, D12; D3, D8–D10 do not '
           'apply to TPCx); machine B (replica of machine A); not directly comparable with the exhaustive S0/S1 protocol of Step 7.')
NOTE_PT = ('Medido sob o protocolo com deadline (TPCX-DL-1.0; desvios D1, D2, D4–D7, D11, D12; D3 e D8–D10 não se aplicam ao '
           'TPCx); máquina B (réplica da máquina A); não diretamente comparável com o protocolo exaustivo S0/S1 do Step 7.')


def rd(n):
    return list(csv.DictReader(open(A / n)))


def f(x, d=2):
    return f'{float(x):.{d}f}'


def table(head, rows):
    return '\n'.join(['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)] + ['| ' + ' | '.join(map(str, r)) + ' |' for r in rows])


def foot(extra=''):
    return f'\n\n<sub>{TAG}. EN: {NOTE_EN} PT: {NOTE_PT}{(" " + extra) if extra else ""}</sub>\n'


def main():
    S = rd('SUMMARY_BY_SCALE_VARIANT.csv'); I = rd('REP_LEVEL_INFERENCE.csv'); R = rd('SUBSET_RELATIVE.csv')
    P = rd('LATENCY_VS_TS3_PARTITION.csv'); M = rd('MAINTENANCE_TELEMETRY.csv'); C = rd('COMPACTION_SENSITIVITY.csv')
    F = rd('AA_FLOOR.csv'); O = rd('ORDER_POSITION_EFFECT.csv'); V = rd('RUN_VARIABILITY_A_vs_B.csv')
    an = json.loads((A / 'ANALYSIS_B4.json').read_text())
    out = [f'# TABLES_FOR_ARTICLE — TPCx S0–S2, máquina B ({PV})\n',
           f'Todas as tabelas: {TAG}. 6 variantes (D2), 5 repetições, 120 leituras por execução, deadline lógico de 10 s (D1). '
           'Os números vêm de `analysis/*.csv` (gerados por `harness/analysis_b4.py`; este arquivo por `harness/tables_b4.py`).\n',
           '## Nota padrão das tabelas / Standard table note\n', f'- **PT:** {NOTE_PT}', f'- **EN:** {NOTE_EN}\n',
           '## Parágrafo de método / Method paragraph\n',
           '**PT.** As escalas S0–S2 do TPCx foram medidas na máquina B, réplica da máquina A (mesmo modelo de CPU, imagem Cassandra 4.1.12 '
           'pelo mesmo digest, cpusets, limites de memória e swap, e configuração idêntica byte a byte), com calibração descritiva em S0/S1 '
           'contra os resultados originais da máquina A (D11). O protocolo TPCX-DL-1.0 muda o protocolo do Step 7 em: um deadline lógico de '
           '10 s por leitura, cobrindo todo o plano de consulta, com o tempo limitado (censurado) e as métricas QCR, TR, CML e quantis limitados '
           '(D1); um subconjunto de 6 variantes, sem regret global (D2); compactação e flush da keyspace medida permitidos e registrados (D4); '
           'outbox do cliente gravado em lotes, com mutações idênticas enviadas ao Cassandra (D5); estado semente restaurado por snapshot por '
           'variante, com hash conferido (D6); DROP das keyspaces de execuções concluídas, depois do hash e da auditoria (D7); e inferência '
           'principal no nível da repetição (D12). D3 e D8–D10 referem-se ao TSBS. O ranking segue R4 (QCR decrescente, depois CML crescente). '
           'S3 é medido na máquina D com o mesmo código congelado; o TSBS S2/S3 nas máquinas A e C.\n',
           '**EN.** TPCx scales S0–S2 were measured on machine B, a replica of machine A (same CPU model, Cassandra 4.1.12 image by the same '
           'digest, cpusets, memory and swap limits, byte-identical configuration), with descriptive calibration on S0/S1 against machine A\'s '
           'original results (D11). TPCX-DL-1.0 departs from the Step 7 protocol by: a 10 s logical deadline per read covering the whole query '
           'plan, with capped (censored) time and the QCR, TR, CML and capped-quantile metrics (D1); a 6-variant subset without global regret (D2); '
           'flush and compaction of the measured keyspace allowed and recorded (D4); a batched client outbox sending identical mutations (D5); '
           'seed state restored from a per-variant snapshot with verified hash (D6); DROP of completed run keyspaces after hashing and auditing '
           '(D7); and primary inference at the repetition level (D12). D3 and D8–D10 concern TSBS. Ranking follows R4 (QCR descending, then CML '
           'ascending). S3 is measured on machine D with the same frozen code; TSBS S2/S3 on machines A and C.\n']
    # T1
    rows = [[s['scale'], s['label'], f(s['QCR_pct'], 1), f(s['TR_pct'], 1), f(s['error_pct'], 1), f(s['incorrect_pct'], 1), f(s['CML_ms']),
             f"[{f(s['CML_rep_ci95_lo'])}, {f(s['CML_rep_ci95_hi'])}]", f(s['p50_capped_ms']), f(s['p95_capped_ms']), f(s['p99_capped_ms'])] for s in S]
    out += ['## Tabela 1 — Desempenho de leitura por escala e variante / Read performance by scale and variant\n',
            table(['escala', 'variante', 'QCR %', 'TR %', 'erro %', 'incorreta %', 'CML ms', 'IC95 rep. CML', 'p50 lim.', 'p95 lim.', 'p99 lim.'], rows)
            + foot('CML = mean of min(t, 10 s) over completed+timeout reads; 95% CI = t interval over the 5 repetition means (df=4). No read reached the deadline; no quantile is censored.')]
    # T2 ranking
    rows = []
    for sc, r in an['rankings'].items():
        rows.append([sc, ' > '.join(next(x['label'] for x in S if x['variant'] == v) for v in r['ranking_R4']), f(r['floor_B_pct'], 1),
                     ', '.join(next(x['label'] for x in S if x['variant'] == v) for v in r['tie_set'])])
    out += ['## Tabela 2 — Ranking R4 e piso A/A / R4 ranking and A/A floor\n',
            table(['escala', 'ranking R4 (QCR desc, CML asc)', 'piso A/A %', 'empatados com o melhor (piso)'], rows)
            + foot('A/A floor: 95% quantile of |ln(CML_AA/CML)| in a repetition-stratified read bootstrap (B=2000), max of the two A/A pairs. The repetition-level inference (Table 3) is the primary one (D12).')]
    # T3 inference
    rows = [[i['scale'], i['comparison'], f(i['mean_ratio'], 3), f"[{f(i['ci95_ratio_lo'], 3)}, {f(i['ci95_ratio_hi'], 3)}]", f"{i['reps_v_faster']}/5",
             f(i['signflip_p_exact'], 4)] for i in I if 'R4-best' not in i['comparison']]
    out += ['## Tabela 3 — Inferência no nível da repetição (D12) / Repetition-level inference\n',
            table(['escala', 'comparação', 'razão média de CML', 'IC95 (t, gl=4)', 'reps em que a 1ª é mais rápida', 'p exato (sign-flip)'], rows)
            + foot('Ratio = exp(mean over repetitions of ln(CML_v/CML_ref)), paired by repetition. With 5 repetitions the smallest attainable two-sided exact p is 0.0625.')]
    # T4 subset relative
    rows = [[r['scale'], r['label'], r['R4_position'], f(r['CML_over_subset_best'], 3), f(r['CML_over_baseline'], 3), f(r['per_rep_ratio_to_rep_best_geomean'], 3),
             f"{r['times_best_in_rep']}/5", f(r['p99_over_subset_best_p99'], 3)] for r in R]
    out += ['## Tabela 4 — Métricas relativas ao subconjunto (sem regret global) / Subset-relative metrics (no global regret)\n',
            table(['escala', 'variante', 'posição R4', 'CML / melhor do subconjunto', 'CML / baseline', 'média geom. por rep. / melhor da rep.', 'vezes melhor na rep.', 'p99 / melhor p99'], rows)
            + foot('Subset = the 4 ranked candidates (H1, H2, h_bdd, baseline); A/A replicas are excluded. These ratios are relative to this subset only and are not regret against the full design space.')]
    # T5 ingestion/storage
    rows = [[s['scale'], s['label'], f(s['ingest_ev_s_mean'], 0), f(s['ingest_ev_s_sd'], 0), f(s['storage_live_MB_mean'], 2), s['tables'].replace(';', ', '),
             f(float(s['partition_max_bytes']) / 1e6, 2), f(s['mean_cql_requests'], 0)] for s in S]
    out += ['## Tabela 5 — Ingestão e armazenamento / Ingestion and storage\n',
            table(['escala', 'variante', 'ingestão ev/s', 'dp', 'armazenamento vivo MB (por nó)', 'tabelas', 'maior partição MB', 'requisições CQL por leitura'], rows)
            + foot('Ingestion with the batched outbox (D5) is not comparable with Step 7 ingestion figures. Storage = nodetool tablestats space used (live) of the measured keyspace, one node.')]
    # T6 partition
    rows = [[p['label'], p['ts3_partition_max_MB'].replace(';', ' → '), p['CML_ms'].replace(';', ' → '), p['p99_ms'].replace(';', ' → '),
             f(p['loglog_slope_CML'], 2), f(p['loglog_slope_p99'], 2)] for p in P]
    out += ['## Tabela 6 — Latência em função do tamanho da partição TS3 / Latency vs TS3 partition size (S0 → S1 → S2)\n',
            table(['variante', 'maior partição TS3/lógica MB', 'CML ms', 'p99 lim. ms', 'inclinação log-log CML', 'inclinação log-log p99'], rows)
            + foot('Descriptive, 3 points per variant; partition size co-varies with the number of stations, so the slope is not a causal effect of partition size. H1 (ts0 partitions ≈0.55–0.65 MB) is the control: its latency follows the number of CQL requests per read (4 → 40 → 400).')]
    # T7 maintenance
    rows = [[m['scale'], m['label'], f(m['compactions_measured_ks'], 1), f(m['flushes_measured_ks'], 1), f(float(m['compaction_bytes_in']) / 1e6, 1),
             f(float(m['flush_bytes']) / 1e6, 0), f(m['cpu_seconds'], 0), f(float(m['memory_peak_bytes_max']) / 1e9, 2), f(m['gc_pauses_n'], 0), f(m['swap_current_max'], 0),
             f(m['window_s'], 0)] for m in M]
    out += ['## Tabela 7 — Telemetria de manutenção por janela (média das 5 repetições) / Maintenance telemetry per window\n',
            table(['escala', 'variante', 'compactações', 'flushes', 'compactação MB in', 'flush MB', 'CPU s (3 nós)', 'memória pico GB', 'pausas GC', 'swap', 'janela s'], rows)
            + foot('Counts summed over the 3 nodes, measured keyspace only (D4). No window was discarded; no other-keyspace compaction, swap, OOM, JVM pause > 5 s or non-UN node was observed.')]
    # T8 sensitivity
    rows = [[c['scale'], f"{c['runs_with_compaction']}/{c['runs']}", c['runs_with_compaction_by_variant'], c['ranking_all_windows'], c['ranking_windows_without_compaction']] for c in C]
    out += ['## Tabela 8 — Sensibilidade a janelas com compactação / Sensitivity to windows with compaction\n',
            table(['escala', 'janelas com compactação', 'por variante', 'ranking (todas)', 'ranking (sem compactação)'], rows)
            + foot('In S2 compaction occurred in every window of the two dual-table designs (H2, h_bdd: 600 000 physical inserts vs 300 000) and in no other window: compaction is a property of the design, so a compaction-free ranking is not identifiable for them.')]
    # T9 A/A floor diagnosis
    rows = [[o['scale'], o['order_position'], f(o['mean_ratio_to_variant_mean'], 3), f"[{f(o['ci95_lo'], 3)}, {f(o['ci95_hi'], 3)}]"] for o in O]
    out += ['## Tabela 9 — Diagnóstico do piso A/A: efeito da posição na ordem / A/A floor diagnosis: order-position effect\n',
            table(['escala', 'posição após o reinício a frio', 'CML / média da variante', 'IC95'], rows)
            + foot('Position 1 = first run after the per-repetition cold restart of the 3 nodes.')]
    rows = [[v['scale'], v['label'], f(v['A_run_mean_cv_pct'], 1), f(v['B_run_CML_cv_pct'], 1)] for v in V]
    out += ['## Tabela 10 — Variabilidade entre execuções, A × B / Run-to-run variability, A vs B (S0/S1)\n',
            table(['escala', 'variante', 'CV entre reps A % (Step 7, média)', 'CV entre reps B % (CML)'], rows)
            + foot('Machine A: Step 7 frozen protocol (mean latency per run); machine B: TPCX-DL-1.0 (CML per run). Descriptive only.')]
    (STEP / 'TABLES_FOR_ARTICLE.md').write_text('\n'.join(out))
    # consolidated interruptions
    inter = {}
    for d in sorted((STEP / 'runs').iterdir()):
        st = json.loads((d / 'CAMPAIGN_STATE.json').read_text())
        inter[d.name] = {'status': st['status'], 'interruptions': st.get('interruptions', []),
                         'discarded_windows': sum(1 for r in st['runs'].values() if r.get('status') == 'DONE' and not r['window_guard']['passed'])}
    (STEP / 'INTERRUPTIONS.json').write_text(json.dumps({'protocol_version': PV, 'machine_id': MID, 'deviation_ids': DEV,
                                                          'note': 'runs/<dir>/INTERRUPTIONS.json is written only when an interruption occurs; none occurred.',
                                                          'runs': inter}, indent=1) + '\n')
    print('ok')


if __name__ == '__main__':
    main()
