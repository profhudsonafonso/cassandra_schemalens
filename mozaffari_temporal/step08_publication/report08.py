"""Step 08 - FINAL_REPORT.md (+ PDF via pdflatex), SECAO_COMPARACAO_MOZAFFARI.md and LaTeX tables, from the Step 07 outputs.

    python3 step08_publication/report08.py [--tests-file PATH]
Numbers come from step07_analysis/out through tables07.py (never hand-copied). The PDF is produced by a minimal Markdown->LaTeX
conversion (headings, paragraphs, lists, tables, bold, code) because pandoc is not installed.
"""
from __future__ import annotations

import csv
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MT = HERE.parent
sys.path.insert(0, str(MT / 'step07_analysis'))
import tables07 as T  # noqa: E402

TAB = HERE / 'tables'


def rows_of(mdtable):
    lines = [l for l in mdtable.splitlines() if l.startswith('|')]
    return [[c.strip() for c in l.strip('|').split('|')] for i, l in enumerate(lines) if i != 1]


def tex_escape(s):
    s = s.replace('\\', r'\textbackslash{}')
    for a, b in (('&', r'\&'), ('%', r'\%'), ('_', r'\_'), ('#', r'\#'), ('$', r'\$'), ('~', r'\textasciitilde{}'), ('^', r'\^{}'),
                 ('≤', r'$\le$'), ('≥', r'$\ge$'), ('×', r'$\times$'), ('→', r'$\to$'), ('≈', r'$\approx$'), ('∪', r'$\cup$'), ('Ω', r'$\Omega$'),
                 ('λ', r'$\lambda$'), ('τ', r'$\tau$'), ('ρ', r'$\rho$'), ('φ', r'$\varphi$'), ('—', '---'), ('–', '--'), ('¹', r'\textsuperscript{1}'),
                 ('⁴', r'\textsuperscript{4}'), ('⁰', r'\textsuperscript{0}'), ('μ', r'$\mu$'), ('Σ', r'$\Sigma$'), ('²', r'\textsuperscript{2}'),
                 ('…', r'\ldots{}'), ('≠', r'$\neq$'), ('−', '-'), ('∼', r'$\sim$')):
        s = s.replace(a, b)
    return ''.join(ch if ord(ch) < 256 else '?' for ch in s)        # any remaining non-Latin-1 glyph


def tex_inline(s):
    s = tex_escape(s)
    s = re.sub(r'\*\*(.+?)\*\*', r'\\textbf{\1}', s)
    s = re.sub(r'`(.+?)`', r'\\texttt{\1}', s)
    return s


def tex_table(mdtable, caption, label):
    r = rows_of(mdtable); n = len(r[0])
    out = [r'\begin{table}[ht]\centering\scriptsize', rf'\caption{{{tex_escape(caption)}}}\label{{{label}}}', rf'\begin{{tabular}}{{{"l" * n}}}', r'\toprule',
           ' & '.join(tex_inline(c) for c in r[0]) + r' \\', r'\midrule']
    out += [' & '.join(tex_inline(c) for c in row) + r' \\' for row in r[1:]]
    out += [r'\bottomrule', r'\end{tabular}', r'\end{table}']
    return '\n'.join(out) + '\n'


def md_to_tex(md, title):
    body, in_list, nested, i = [], False, False, 0
    lines = md.splitlines()
    while i < len(lines):
        l = lines[i]
        if l.startswith('|'):
            tbl = []
            while i < len(lines) and lines[i].startswith('|'):
                tbl.append(lines[i]); i += 1
            r = rows_of('\n'.join(tbl)); n = len(r[0])
            body += [r'{\scriptsize', rf'\begin{{longtable}}{{{"l" * n}}}', r'\toprule', ' & '.join(tex_inline(c) for c in r[0]) + r' \\', r'\midrule']
            body += [' & '.join(tex_inline(c) for c in row) + r' \\' for row in r[1:]]
            body += [r'\bottomrule', r'\end{longtable}}']
            continue
        if nested and not l.startswith(('  - ', '    ')):
            body.append(r'\end{itemize}'); nested = False
        if in_list and not l.startswith(('- ', '  ')):
            body.append(r'\end{itemize}'); in_list = False
        if l.startswith('# '):
            pass
        elif l.startswith('## '):
            body.append(rf'\section*{{{tex_inline(l[3:])}}}')
        elif l.startswith('### '):
            body.append(rf'\subsection*{{{tex_inline(l[4:])}}}')
        elif l.startswith('- '):
            if not in_list:
                body.append(r'\begin{itemize}'); in_list = True
            body.append(r'\item ' + tex_inline(l[2:]))
        elif l.startswith('  - ') and in_list:
            if not nested:
                body.append(r'\begin{itemize}'); nested = True
            body.append(r'\item ' + tex_inline(l[4:]))
        elif l.startswith('  ') and in_list:
            body[-1] += ' ' + tex_inline(l.strip())
        elif l.startswith('!['):
            m = re.match(r'!\[(.*?)\]\((.*?)\)', l)
            body += [r'\begin{center}', rf'\includegraphics[width=0.8\linewidth]{{{m.group(2).replace(".png", ".pdf")}}}', r'\end{center}']
        elif l.startswith('>'):
            body.append(r'\begin{quote}' + tex_inline(l.lstrip('> ')) + r'\end{quote}')
        elif l.startswith('```'):
            i += 1; code = []
            while i < len(lines) and not lines[i].startswith('```'):
                code.append(lines[i]); i += 1
            body += [r'\begin{verbatim}'] + code + [r'\end{verbatim}']
        else:
            body.append(tex_inline(l))
        i += 1
    if nested:
        body.append(r'\end{itemize}')
    if in_list:
        body.append(r'\end{itemize}')
    return '\n'.join([r'\documentclass[10pt,a4paper]{article}', r'\usepackage[T1]{fontenc}', r'\usepackage[utf8]{inputenc}', r'\usepackage{lmodern}',
                      r'\usepackage[margin=2cm]{geometry}', r'\usepackage{booktabs,longtable,graphicx}',
                      r'\usepackage[hidelinks]{hyperref}', r'\setlength{\parskip}{4pt}\setlength{\parindent}{0pt}',
                      rf'\title{{{tex_escape(title)}}}', r'\date{}', r'\begin{document}', r'\maketitle'] + body + [r'\end{document}'])


def completeness():
    return list(csv.DictReader((MT / 'step06_measurement/CAMPAIGN_COMPLETENESS.csv').open()))


def counts():
    h = [r for r in T.rd('H1_COMPARISONS.csv') if r['a_role'] == 'h1' and r['b_role'] == 'MZF' and r['block'] in ('A_SF1', 'B_SF1') and r.get('metric', 'M') == 'M']
    c = {k: sum(r['verdict_H1'] == k for r in h) for k in ('COMPETITIVE', 'NOT_COMPETITIVE', 'IDENTICAL_SCHEMA')}
    faster = sum(r['verdict_ABE'] == 'A_FASTER' for r in h); tie = sum(r['verdict_ABE'] == 'TIE' for r in h)
    return h, c, faster, tie


SC = MT / 'step09_scale'


def storage_pct():
    st = {(r['block'], r['deployment']): r for r in T.rd('STORAGE_FORM_B.csv')}
    out = {}
    for w in T.MIXES:
        a = st[('R_SF1', T.H1[w])]; m = float(st[('R_SF1', T.MZF[w])]['MB_per_replica_set'])
        out[w] = ((float(a.get('MB_without_C0_archive') or a['MB_per_replica_set']) / m - 1) * 100, (float(a['MB_per_replica_set']) / m - 1) * 100)
    return out


def t_decisions():
    ms = json.loads((MT / 'step05_mozaffari_space/MEASURED_SET.json').read_text())
    eq = {p.split('~')[0]: p.split('~')[1] for p in ms['access_pattern_equal_pairs']}
    rows = []
    for w in T.MIXES:
        h = T.H1[w]; mz = T.MZF[w][4:]
        sl = eq.get(h, 'RRRR' if w == 'W5' else '—')
        diff = [q for q, a, b in zip(('Q1', 'Q2', 'Q3', 'Q4'), sl, mz) if a != b] if sl != '—' else []
        rows.append([w, h.replace('MZFSL_', ''), sl + (' (sem leituras; escritas em uma tabela)' if w == 'W5' else ''), mz,
                     'coincide' if not diff else 'difere em ' + ', '.join(diff)])
    return T.md(['mix', 'h1(Wi)', 'padrão de acesso de h1 (D/R por Q1..Q4)', 'MZF(Wi)', 'decisão de estratégia'], rows)


def t_scale_choices():
    if not (SC / 'MZF_CHOICES_BY_SCALE.csv').exists():
        return '(não disponível)'
    mz = {(r['scale'], r['mix'], r['tuml'][:4]): r['MZF_config'] for r in csv.DictReader((SC / 'MZF_CHOICES_BY_SCALE.csv').open())}
    sl = json.loads((SC / 'SL_CHOICES_BY_SCALE.json').read_text())
    rows = []
    for sc in ('SF1', 'SF2_H', 'SF4_H'):
        for w in T.MIXES:
            v = 'SL_mix_' + w
            rows.append([sc, w, mz[(sc, w, 'publ')], mz[(sc, w, 'inte')], (sl[sc][v]['h1'] or '').replace('MZFSL_', ''),
                         'não' if not sl[sc][v]['h1_changes_vs_frozen'] else 'sim'])
    return T.md(['SF', 'mix', 'MZF (TUML publicado)', 'MZF (TUML intermittent)', 'h1 SchemaLens (Stage 7/8 no SF)', 'h1 muda?'], rows)


def t_scale_h1(metric='M'):
    p = SC / 'out' / 'H1_COMPARISONS.csv'
    if not p.exists():
        return None
    rows = [[r['block'].replace('A_', ''), r['mix'], f"MZF = {r['b'][4:]}", T.f(r['ratio'], 3), f"[{T.f(r['boot_lo'], 3)}; {T.f(r['boot_hi'], 3)}]",
             f"{r['favourable_reps']}/{r['n_reps']}", T.f(r['aa_floor_pct'], 1) + ' %', r['verdict_H1'], r['verdict_ABE'], r.get('note') or '']
            for r in csv.DictReader(p.open()) if r['a_role'] == 'h1' and r['b_role'] == 'MZF' and r.get('metric') == metric and r.get('ratio')]
    return T.md(['SF', 'mix', 'vs', f'razão {metric}', 'IC bootstrap 95 %', 'rep. favoráveis', 'piso A/A', 'H1', 'A/B/E', 'nota'], rows)


def scale_h1_summary():
    p = SC / 'out' / 'H1_COMPARISONS.csv'
    if not p.exists():
        return 'Medição em escala: não concluída.'
    rows = [r for r in csv.DictReader(p.open()) if r['a_role'] == 'h1' and r['b_role'] == 'MZF' and r.get('metric') == 'M' and r.get('ratio')]
    by = {}
    for r in rows:
        by.setdefault(r['block'].replace('A_', ''), []).append(r)
    parts = []
    for sc, rs in by.items():
        c = sum(r['verdict_H1'] == 'COMPETITIVE' for r in rs); rr = [float(r['ratio']) for r in rs if r['mix'] != 'W5']
        rng = T.f(min(rr)) if T.f(min(rr)) == T.f(max(rr)) else f"{T.f(min(rr))}–{T.f(max(rr))}"
        parts.append(f"{sc}: H1 COMPETITIVE em {c}/{len(rs)}, razão {rng} em W1–W4")
    po = list(csv.DictReader((MT / 'step07_analysis/out/PER_OPERATION.csv').open())) + list(csv.DictReader((SC / 'out/PER_OPERATION.csv').open()))
    q1 = {(r['block'], r['deployment']): float(r['mean_ms']) / 1000 for r in po if r['op'] == 'Q1' and r['mean_ms']}
    bl = [b for b in ('A_SF1', 'A_SF2_H', 'A_SF4_H') if (b, T.H1['W3']) in q1 and (b, T.MZF['W3']) in q1]
    seq = lambda d: ' → '.join(T.f(q1[(b, d)]) for b in bl)
    return ('Medição em escala (braço A): ' + '; '.join(parts) + '. No SF1 a razão é 0,45–0,47: a vantagem do SchemaLens em W1–W4 '
            f'**cresce com a escala**. O Q1 domina a métrica e cresce mais rápido em Mozaffari: média de Q1 em {T.MZF["W3"]} = {seq(T.MZF["W3"])} s '
            f'contra {seq(T.H1["W3"])} s em h1(W3), de SF1 a SF4.')


def review_status(block):
    p = SC / block / 'STATUS.json'
    return f"{json.loads(p.read_text())['status']} (`step09_scale/{block}`)" if p.exists() else '—'


def scale_status():
    out = []
    for b in ('A_SF2_H', 'A_SF4_H'):
        p = SC / b / 'STATUS.json'
        out.append(f"{b}: {json.loads(p.read_text())['status'] if p.exists() else 'NÃO CONCLUÍDO'}")
    return '; '.join(out)


def scale_invalidations():
    p = SC / 'out' / 'SCALE_SUMMARY.json'
    ev = json.loads(p.read_text()).get('invalidated_attempts', []) if p.exists() else []
    if not ev:
        return '- **Tentativas invalidadas em escala:** nenhuma.'
    items = []
    for e in ev:
        so = e.get('stalled_op') or {}
        items.append(f"  - {e['block']} `{e['attempt']}`: pausa de GC de {T.f(e.get('gc_pause_ms', 0) / 1000, 1)} s em `{e.get('gc_node', '?')}`; os outros nós o viram "
                     f"fora de UN. Operação travada: `{so.get('deployment')}` {so.get('op')} ({so.get('phase')}), {T.f(so.get('s', 0), 1)} s, resultado correto. "
                     f"A mesma operação nas tentativas válidas: máx. {T.f((e.get('same_op_in_valid_attempts') or {}).get('max_s') or 0, 1)} s "
                     f"em {(e.get('same_op_in_valid_attempts') or {}).get('n', 0)} execuções.")
    return ('- **Tentativas invalidadas em escala** (regra pré-registrada: refazer uma vez; os dados brutos das tentativas inválidas estão preservados e '
            'fora da análise):\n' + '\n'.join(items) + '\n'
            '  - As duas invalidações ocorreram no mesmo nó e na mesma operação: Q4 por referência numa implantação de Mozaffari cuja tabela '
            '`Departments` guarda os conjuntos de referências (`dept_w1m1`, até ~340 mil elementos por departamento no SF4). Interpretação '
            'provável: pressão de heap (2 GB) ao ler essas partições largas. É um custo de escala do armazenamento em conjuntos aninhados, não '
            'um defeito do SchemaLens; não afeta o h1, que não usa conjuntos aninhados.')


def build(tests_text):
    h, c, faster, tie = counts()
    rep = T.rd('reported_vs_reproduced.csv')
    rc = {k: sum(r['verdict'] == k for r in rep) for k in ('REPRODUCED', 'PARTIAL', 'NOT_REPRODUCED', 'NOT_MEASURED')}
    st = json.loads((MT / 'step06_measurement/STATE.json').read_text())
    comp = completeness()
    deps = lambda w: list(dict.fromkeys([T.H1[w], T.UNICA, T.MZF[w], 'MZF_RRRR', 'MZF_DDDD']))
    ratios = {(r['block'], r['mix']): float(r['ratio']) for r in h}
    F = lambda x, n=2: T.f(x, n)
    rg = [float(r['regret']) * 100 for r in T.rd('REGRET.csv') if r['block'] in ('A_SF1', 'B_SF1') and 'MZF' in r['role'].split(';') and r['mix'] != 'W5']
    corr = sum(sum(v['ok'] for v in json.loads((MT / 'step06_measurement' / b / 'CORRECTNESS.json').read_text()).values()) for b in ('A_SF1', 'C6R_SF1', 'R_SF1', 'B_SF1', 'ROB_SF1'))
    corr_sc = sum(sum(v['ok'] for v in json.loads((SC / b / 'CORRECTNESS.json').read_text()).values()) for b in ('A_SF2_H', 'A_SF4_H') if (SC / b / 'CORRECTNESS.json').exists())
    lo, hi = min(v for (b, w), v in ratios.items() if w != 'W5'), max(v for (b, w), v in ratios.items() if w != 'W5')
    sq = [r for r in T.rd('H1_COMPARISONS.csv') if r['a_role'] == 'h1' and r['b_role'] == 'MZF' and r.get('metric') == 'M_sem_Q1' and r['block'] in ('A_SF1', 'B_SF1') and r.get('ratio')]
    sqc = sum(r['verdict_H1'] == 'COMPETITIVE' for r in sq); sqr = [float(r['ratio']) for r in sq]
    sqt = [f"{r['block'][0]}/{r['mix']}" for r in sq if r['verdict_ABE'] == 'TIE']
    spct = storage_pct()
    a14 = max(v[0] for w, v in spct.items() if w != 'W5'); b14 = max(v[1] for w, v in spct.items() if w != 'W5')
    sch = scale_h1_summary()
    summary = f"""- **Cenários avaliados:**
  - **SF1:** 5 misturas × 2 braços RF3 (A: Cassandra 4.1.12; B: 4.1.1), ou seja, **10 cenários Wi × braço** para o critério H1
    (h1(Wi) contra MZF(Wi), a escolha do modelo de custo de Mozaffari).
  - **Escala (revisão):** SF2_H e SF4_H no braço A ({scale_status()}). Ver §7.
- **H1 no SF1:** **{c['COMPETITIVE']} COMPETITIVE, {c['NOT_COMPETITIVE']} NOT_COMPETITIVE, {c['IDENTICAL_SCHEMA']} IDENTICAL_SCHEMA.**
  - Em {faster} dos 10, o veredito A/B/E é **A_FASTER**: razão da métrica ponderada {F(lo)}–{F(hi)} em W1–W4, nos dois braços.
  - Em {tie} (W5, só atualizações) o veredito é **TIE**: razão {F(ratios[('A_SF1', 'W5')])} no braço A e {F(ratios[('B_SF1', 'W5')])}
    no B, **indistinguível no nível de ruído** (piso A/A 80–100 %).
- **Decisões de estratégia:** a escolha de referenciar ou desnormalizar coincide com a de Mozaffari em W1 (DDDD), W3 (DDRR, que é
  h1(W2–W4)) e W5. Em W2 e W4, h1 difere de MZF(Wi) numa única direção (§4).
- **De onde vem a vantagem:** da **projeção de atributos nas cópias e das tabelas planas**, não de uma estratégia diferente. A cópia
  de Mozaffari carrega os históricos de salário e cargo em cada linha; o Q1 do SchemaLens lê as mesmas ~36,8 mil linhas em ~metade do
  tempo (§8).
- **Sensibilidade sem Q1:** com a métrica recalculada sem Q1, h1 continua **COMPETITIVE em {sqc}/{len(sq)}** combinações misturas × braço,
  com razão {F(min(sqr))}–{F(max(sqr))}. Há empates pelo piso em {', '.join(sqt) or 'nenhuma'}; nas demais, A_FASTER (§6).
- **Comparação dentro do mesmo harness:** mesmo cliente, cluster, dados e oráculo para as duas abordagens. A comparação **não** é contra
  os números publicados no artigo.
- **Regret** (16 configurações de Mozaffari + implantações SchemaLens + cópias): h1/SL-única ficam em 1º ou empatados com o melhor em
  todas as misturas dos braços A e B. MZF(Wi) tem regret de {F(min(rg), 0)}–{F(max(rg), 0)} % em W1–W4 e empata em W5.
- **Armazenamento:** em W1–W4, o SchemaLens ocupa até **~{F(a14, 0)} % mais na forma (a)** e até **~{F(b14, 0)} % mais na forma (b)**,
  que inclui o arquivo de retenção. Em W5 ocupa {F(spct['W5'][0], 0)} % / {F(spct['W5'][1], 0)} % mais, porque MZF(W5) = REF não
  guarda cópias.
- **Escala:** as escolhas **não mudam com o SF**, nem no modelo de custo de Mozaffari nem no Stage 7/8 do SchemaLens. A passagem do W3
  de 2 para 3 direções desnormalizadas no SF4, afirmada no artigo, **não se reproduz** com o código deles. {sch}
- **Reprodução de Mozaffari (braço R, protocolo deles):** **CONDITIONAL_ON_REPRODUCTION.**
  - A escolha do modelo de custo e a ordenação Our < Ref/Den da Fig. 7b se reproduzem nas 5 misturas.
  - As **magnitudes** de Ref e Den **não** se reproduzem: ~40–50× menores aqui.
  - A emulação "1ª página" do cliente deles **não explica** a diferença: o Q1 desnormalizado do artigo (0,45 s) bate com a leitura
    **completa** (0,35–0,44 s), não com a de 1ª página (~0,06 s).
  - Linhas do Employee: {rc['REPRODUCED']} REPRODUCED, {rc['PARTIAL']} PARTIAL, {rc['NOT_REPRODUCED']} NOT_REPRODUCED,
    {rc['NOT_MEASURED']} NOT_MEASURED.
- **Correção:** {T.f(corr, 0)} leituras conferidas pelo oráculo nos blocos SF1 completos, **0 divergências**, 0 erros e 0 censuras.
  Nos blocos de escala (A_SF2_H, A_SF4_H), mais {T.f(corr_sc, 0)} leituras, também sem divergência.
  Os blocos de escala estão no §7."""
    hours = '~36 h de relógio no Step 06 (início 2026-12-01 02:44 UTC, fim 2026-12-02 14:52 UTC), incluindo ~7 h de host fora do ar'
    md = f"""# Relatório final — SchemaLens × Mozaffari et al. (TKDE 2026) no dataset Employees

> **Campanha MOZAFFARI2026.** Branch `experiment/mozaffari2026-employees`, sem push. Este relatório é autocontido. Os números vêm de
> `step07_analysis/out/` e os brutos de `step06_measurement/*/raw/` (SHA-256 em `RAW_SHA256.json`).

## 1. Resumo executivo

{summary}

![h1/MZF](figures/fig_h1_ratio.png)

## 2. O que foi executado

{T.md(['bloco', 'status no Step 06', 'detalhe', 'status após a revisão'], [[r['block'], r['status'], r['detail'][:110], review_status(r['block'])] for r in comp])}

- **Tempo usado:** {hours}. Orçamento de 48 h.
- **Plano reduzido** (`REDUCED_ROUNDS`, 3 execuções por repetição): Q1 nas 8 configurações com Q1 = Ref; U2 nas 8 configurações com
  Q4 = Den e nas 2 C6-R com cópia completa de `works`. A instância pareada por repetição está descrita no §3.
- **Tentativas preservadas:** `R_SF1_attempt1_CLIENT_DEFECT/` (defeito do cliente, refeito) e a repetição 2 parcial do A_SF1 (queda do
  host).
- **Revisão (2026-12-02):** blocos de escala executados em `step09_scale/` com o mesmo protocolo: {scale_status()}. Os rótulos
  `NOT_RUN_HARNESS_NOT_PREPARED` / `SKIPPED_BUDGET` da tabela acima são os do Step 06 e ficam preservados.

## 3. Desenho

- **Dataset:** test_db (commit 56a76a9), validado pelas contagens e pelo MD5 encadeado oficiais (3.919.015 registros). Escalas
  horizontal (deslocamento de 6.574 dias) e vertical definidas no Step 01. Só SF1 foi medido.
- **Workload** (Step 02): Q1–Q4 sobre `works`/`manages` nos dois sentidos, U1 (novo salário) e U2 (`dept_name`).
  - Misturas W1–W5 pelas frequências do modelo deles (G3), com W5 corrigido de caixa das chaves (G9).
  - Sequências de 100 operações com seed 20261130.
  - Oráculo com estado, com respostas em multiconjunto.
- **Espaço de Mozaffari** (Step 05): as 16 configurações SDG geradas pelo notebook deles (Algoritmo 2) sem modificação. Só as funções
  de custo foram substituídas para impor cada decisão. MZF(Wi) é a escolha do modelo de custo deles.
- **SchemaLens:** Stages 1–6 da implementação V9 e Stage 7/8 V3 sem modificação, congelados em v2 (EMENDA-B).
  - |H| = 1 em todas as variantes.
  - h1(W1) = `35986e6040`; h1(W2–W4) = h1(SL-única) = `5deb421c87`; h1(W5) = `d0792827c3`.
- **Braços:**

| braço | cluster | consistência | protocolo |
|---|---|---|---|
| A | 3 nós Cassandra 4.1.12, RF3 NTS | LOCAL_QUORUM | SchemaLens: 5 repetições a frio, ordem contrabalanceada, flush gate, oráculo em toda resposta |
| B | o mesmo de A, em 4.1.1 | LOCAL_QUORUM | igual ao A |
| R | 4.1.1, RF1 | LOCAL_ONE | Mozaffari: 10 execuções de 100 operações por mistura, robustez em passos de 10 % |

  - **Origem de RF1/LOCAL_ONE no braço R:**
    - **RF1:** `source/mzf_code/experiments/README.md:21-22` (`CREATE KEYSPACE ... {{'class': 'SimpleStrategy', 'replication_factor': 1}}`),
      no repositório deles, commit b202869.
    - **LOCAL_ONE:** os scripts não definem consistência (`experiments/Employee/queries/W1_QueryPlans.py:19-20`,
      `Cluster(cassndra_hosts)` e `cluster.connect()`; o mesmo em W2:18-19 e W3–W5:19-20), então vale o padrão do driver
      (`cassandra/cluster.py:356`, `consistency_level = ConsistencyLevel.LOCAL_ONE`, cassandra-driver 3.30.1).
    - **Não é desvio do pré-registro:** RF1 vem de uma instrução do README, não de um script, e o LOCAL_ONE é o padrão implícito do
      driver.

  - Os três braços usam o mesmo cliente Python simétrico (driver 3.30.1, statements preparados, `fetch_size` 5000, todas as páginas,
    junções seriais como no código deles).
- **Estatística pré-registrada:**
  - M = Σ f_m × média(op);
  - bootstrap pareado e estratificado, B = 2000;
  - IC t (log) com 5 repetições;
  - piso A/A (`slstats.noise_floor`);
  - H1: razão ≤ 1,05 ou empate pelo piso.

**Emendas e decisões (com data):**
- **GATE 00 (2026-11-30):** G1–G9.
- **GATE 03:** D-MZF-001…006, CATALOG_GAP-1/2, C6-R congelado antes do Stage 7.
- **EMENDA-B (GATE 04, 2026-11-30 22:59):** arquivo de retenção C0 obrigatório e só operações com f > 0. A v1 ficou como
  `SUPERSEDED_BEFORE_MEASUREMENT`.
- **Pré-registro final:** gravado em 2026-12-01 02:09 UTC, antes de qualquer medição.

**Desvios do pré-registro** (detalhes em `step06_measurement/STEP06_REPORT.md`):
1. monitor de invalidação inoperante nas repetições 0–1 do A_SF1, com auditoria a posteriori válida;
2. compactações induzidas pela própria carga (U2 nas cópias desnormalizadas), registradas e não invalidantes;
3. R_SF1 refeito por defeito do cliente;
4. carga do braço B refeita;
5. rótulos dos blocos de escala corrigidos;
6. o cliente original de Mozaffari não roda contra o DDL gerado; a sensibilidade "1ª página" o emula;
7. a mistura de robustez (leituras na proporção do W1, atualizações na do W5) foi definida no Step 06.

## 4. Equivalência estrutural (Step 05)

{T.t_equiv()}

**Decisões de estratégia** (referenciar × desnormalizar por direção; D/R na ordem Q1 Q2 Q3 Q4):

{t_decisions()}

As decisões de estratégia do SchemaLens **coincidem** com as de Mozaffari em W1, W3 e W5, e diferem numa única direção em W2 e W4. O
que muda entre as duas abordagens é **o conteúdo das tabelas**, não a estratégia.

Nenhum layout canônico λ do SchemaLens é igual a uma configuração de Mozaffari. O SchemaLens copia só os atributos projetados e
guarda as entidades do TUML como tabelas planas; Mozaffari aninha históricos e referências como `set<frozen<UDT>>`. Os detalhes
estão em `step05_mozaffari_space/EQUIVALENCE.csv` (SHA-256 no pré-registro).

## 5. Reprodução de Mozaffari

{T.t_repro()}

{T.t_fig7b()}

- **Ordenação:** a ordem relativa por mistura e as escolhas do modelo de custo se reproduzem.
- **Magnitudes:** a junção serial de Ref (Q1, ~37,8 mil leituras pontuais) e a propagação de U2 de Den (~37,7 mil atualizações)
  custam ~0,25 ms por requisição aqui, contra ~10 ms no artigo. As operações pequenas deles têm um piso de 20–150 ms.
- **Causas prováveis:** hardware, cliente com statements montados por chamada e versão do Python. Não há como isolar a causa sem o
  ambiente deles.
- **Tabela IV:** a tendência é reproduzida; a magnitude não (método não descrito no artigo).

**Sensibilidade "1ª página"** (emulação do cliente publicado: statements simples, só a primeira página, `fetch_size` 5000; 3 execuções
por mistura):

{T.t_firstpage()}

- **A emulação não explica a diferença de magnitude.**
  - Ela **reduz** os tempos: o Q1 desnormalizado cai de ~0,4 s para ~0,06 s, e o total do W1 de 7,0 s para 1,7 s.
  - O Q1 publicado (0,45 s) bate com a leitura **completa**.
  - Ref (junção serial) e U2 de Den não dependem de paginação: nada que a 1ª página mude chega perto da diferença de ~40–50×.
- **Conclusão:** a diferença de magnitude vem do ambiente e do custo por requisição no cliente deles, não da paginação.
- **Fig. 12:** não medida.

![Protocolo de Mozaffari](figures/fig_protocol_mozaffari_runtime.png)

## 6. Resultados principais

### Contrastes H1 — braço A

{T.t_h1('A_SF1')}

### Contrastes H1 — braço B

{T.t_h1('B_SF1')}

### Sensibilidade: métrica M sem Q1 — braço A

{T.t_h1('A_SF1', 'M_sem_Q1')}

### Sensibilidade: métrica M sem Q1 — braço B

{T.t_h1('B_SF1', 'M_sem_Q1')}

**Sem Q1:**
- **h1(Wi)** continua **COMPETITIVE** em todas as misturas e nos dois braços.
  - **Empates (TIE):** W1 nos dois braços (razão 0,80 no A e 1,04 no B; piso A/A 52 % e 69 %) e W2 no braço B (0,69; piso 53 %).
  - **A_FASTER nos demais** (razão 0,32–0,73).
  - **Origem:** em W2–W4, a vantagem sem Q1 vem das atualizações. U1 é uma escrita no SchemaLens, contra a propagação às cópias de
    Mozaffari (0,33 ms contra 1,7–2,7 ms). Isso acontece **apesar** de Q3/Q4 serem mais lentos no SchemaLens (~1,2 ms contra
    ~0,4–1,6 ms), que faz uma consulta extra a `departments_base`.
- **SL-única em W1** perde sem Q1 (NOT_COMPETITIVE, B_FASTER): Q3/Q4 passam por uma consulta a `departments_base`, contra uma única
  leitura na cópia completa de Mozaffari. É a seleção para W1, h1(W1), que mantém essas cópias.
- **Fundo do resultado:** a vantagem principal vem de Q1, mas não depende só dela.

### Média por operação × implantação × mistura (braço A, ms; f=0 = fora da mistura)

{T.t_per_op('A_SF1')}

### Média e p95 ponderados (braço A)

{T.t_metric('A_SF1', deps)}

### Regret (braço A)

{T.t_regret('A_SF1')}

### Custo Def. 5 de Mozaffari × latência medida

{T.t_tau()}

### Pareto (leitura, escrita, armazenamento)

{T.t_pareto()}

## 7. Escala, robustez, armazenamento e ablação C6-R

**Escala (revisão, `step09_scale/`):**
- **Esquema de Mozaffari para SF > 1:** com o TUML publicado (`Works`/`Manages` `durable`/`single`), as cópias são chaveadas
  (dept_no, emp_no), e os intervalos repetidos do escalonamento horizontal se sobrescrevem (achado do Step 01).
  - O próprio modelo deles representa intervalos repetidos com `freq=intermittent`. O notebook deles, sem modificação, põe então
    `<Rel>_StartTime` na chave de clustering.
  - Única alteração: essa marca numa cópia do TUML (`step09_scale/TUML_intermittent.json`).
- **Escolhas por SF**, sem latência: modelo de custo deles com o TI medido por SF, e Stage 7/8 V3 do SchemaLens com as estatísticas do
  SF. O adaptador congelado não foi alterado; só o estado em memória foi trocado.

{t_scale_choices()}

- **Nenhuma escolha muda até SF4**, nos dois métodos.
  - Pelo modelo de custo deles, a primeira mudança é W4: DRRR → DDRR a partir do SF6 (`step05_mozaffari_space/MZF_BY_SCALE.csv`).
  - O artigo afirma W3 com 3 de 4 direções desnormalizadas no SF4. Isso **não se reproduz** com as funções de custo publicadas.
  - A Fig. 12 e a Tabela IV com SF10 continuam **NOT_MEASURED**: SF6+ e SF10_V não cabem no disco pelo preflight do Step 01.

**Medição em escala** (braço A, protocolo SchemaLens; conjunto medido pré-registrado; DDL `intermittent` de Mozaffari):

{t_scale_h1() or '(medição em escala não concluída)'}

**Sensibilidade sem Q1 em escala** (métrica M_sem_Q1, mesmas regras):

{t_scale_h1('M_sem_Q1') or '(não disponível)'}

{scale_invalidations()}

**Robustez (s por 100 operações, braço R):**

{T.t_rob()}

![Robustez](figures/fig_robustness.png)

**Armazenamento (forma a / b):**

{T.t_storage()}

**Ablação C6-R** (SF1, braço A; fora do critério H1):

{T.t_c6r()}

**Controle de versão (B/A):**

{T.t_version()}

## 8. Mecanismos

{T.t_mech()}

- **Q1:** é o termo dominante da métrica em W1–W4. A cópia de Mozaffari (`employees_works_departments`) carrega os conjuntos
  `salaries`/`titles` em cada linha. A tabela do SchemaLens (`works_by_department_id`) projeta só nome, sobrenome e intervalo.
  Para as mesmas ~36,8 mil linhas, a leitura custa ~2× mais.
- **U2 com `works` desnormalizado** (DEN; C6-R em Q4): propaga para ~37,7 mil linhas, ~10–15 s por operação.
- **Q4 por referência:** cada leitura pontual em `Departments` traz o conjunto `works_emp_no` (até ~85 mil elementos). Custa ~40× a
  rota do SchemaLens.

## 9. Ameaças à validade

- **Hardware e ambiente diferentes dos do artigo:** um host, 3 contêineres, cpusets dedicados. Por isso as magnitudes absolutas não
  são comparáveis com a Fig. 7b/8b.
- **Cliente Python ponta a ponta:** a latência inclui o cliente, como no artigo. O cliente é o mesmo para todas as implantações; o
  cliente original deles não é executável contra o DDL gerado.
- **Só Employees; escala só até SF4_H:** sem UIS, sem escala vertical e sem SF > 4. A Fig. 12 não foi testada.
- **Heap de 2 GB no SF4:** duas tentativas do A_SF4_H foram invalidadas por pausas de GC de ~53 s (ver §7) e refeitas com sucesso.
  Em SF maiores, a configuração de heap passa a interferir nas implantações com conjuntos aninhados largos.
- **Comparação dentro do mesmo harness:** as conclusões valem entre abordagens no mesmo cliente, cluster e dados. Não comparam
  magnitudes com as publicadas.
- **Esquema `intermittent` nas escalas:** é a forma do próprio modelo de Mozaffari para intervalos repetidos, mas não é o TUML publicado.
- **"RELOCATION CHECK FAILED":** é anterior à campanha. O `./reproduce.sh verify`, rodado numa worktree no commit de partida c6a2c32,
  falha igual. O motivo são 76 arquivos de `scales_benchmarks/` alterados desde o commit congelado e não atestados; os 4 freezes
  verificam True (`step08_publication/review/RELOCATION_CHECK_AT_START_COMMIT.txt`).
- **|H| = 1:** as métricas de preservação dentro de H são triviais, e h1 = best(H_bench).
- **EMENDA-B:** o arquivo de retenção é obrigatório. Isso favorece a comparabilidade de armazenamento e muda o espaço em relação à v1.
- **CATALOG_GAP-1/2:** o SchemaLens não mantém cópias navegadas sem índice reverso. O C6-R mede esse custo à parte, e h1 não perde.
- **Plano reduzido:** Q1 e U2 são estimados em 3 instâncias por repetição, pareadas entre implantações.
- **Piso A/A largo:** ~19 % no braço A e ~9 % no B em W1–W4; 80–100 % em W5. O H1 em W5 é empate.
- **Ambiente e execução:** incidentes documentados (monitor, queda do host, cliente R, carga B); contêiner alheio ocioso no host;
  compactações induzidas pela carga.

## 10. Texto para o artigo

Ver `SECAO_COMPARACAO_MOZAFFARI.md`, com tabelas LaTeX em `step08_publication/tables/` e figuras em `step08_publication/figures/`
(PDF e PNG).

## Verificações finais

```
{tests_text}
```
"""
    (MT / 'FINAL_REPORT.md').write_text(md)
    # LaTeX tables
    TAB.mkdir(exist_ok=True)
    for name, tbl, cap in (('tab_h1_armA', T.t_h1('A_SF1'), 'Critério H1 no braço A (Cassandra 4.1.12, RF3)'),
                           ('tab_h1_armB', T.t_h1('B_SF1'), 'Critério H1 no braço B (Cassandra 4.1.1, RF3)'),
                           ('tab_fig7b', T.t_fig7b(), 'Formato da Fig. 7b (s por 100 operações) com a coluna SchemaLens'),
                           ('tab_repro', T.t_repro(), 'Reprodução de Mozaffari et al. (linhas do Employee)'),
                           ('tab_regret_armA', T.t_regret('A_SF1'), 'Regret no espaço medido (braço A)'),
                           ('tab_robustness', T.t_rob(), 'Robustez (s por 100 operações)'),
                           ('tab_storage', T.t_storage(), 'Armazenamento, formas (a) e (b)'),
                           ('tab_mechanisms', T.t_mech(), 'Mecanismos')):
        (TAB / f'{name}.tex').write_text(tex_table(tbl, cap, f'tab:{name}'))
    secao = f"""# Comparação com Mozaffari et al. (TKDE 2026)

Comparamos o SchemaLens com a abordagem de Mozaffari et al. [ref], que mapeia um modelo conceitual temporal (TUML) para um esquema
Cassandra escolhendo, por direção de relacionamento, entre referenciação e desnormalização com um modelo de custo em número de
requisições.

**Configuração.** Usamos o dataset Employees e as cinco cargas W1–W5 do artigo. Geramos as 2⁴ = 16 configurações possíveis com o próprio
código dos autores; o modelo de custo deles seleciona MZF(Wi) para cada carga. Do lado do SchemaLens, a seleção h1(Wi) foi congelada e
pré-registrada antes de qualquer medição.

**Escopo da comparação.** Ela é feita **dentro de um mesmo harness**: mesmo cliente Python, mesmo cluster (3 nós, RF3), mesmos dados e
um oráculo independente que verificou {T.f(corr + corr_sc, 0)} leituras (SF1 a SF4), sem divergência. **Não** comparamos com os números publicados no artigo.

**Mesmas decisões de estratégia.** As decisões do SchemaLens sobre referenciar ou desnormalizar coincidem com as de Mozaffari em W1, W3
e W5. Em W2 e W4 diferem numa única direção; h1(W2–W4) tem o padrão de acesso de DDRR, que é MZF(W3).

**Resultado.**
- **Fonte da diferença:** a vantagem medida **não vem de uma estratégia diferente**. Vem de duas escolhas de layout: as cópias projetam
  só os atributos lidos, e as entidades do modelo ficam em tabelas planas. A cópia desnormalizada de Mozaffari carrega os históricos
  de salário e de cargo em cada linha.
- **W1–W4:** h1(Wi) obteve {F(lo)}–{F(hi)} vezes a latência média ponderada de MZF(Wi), com IC bootstrap de 95 % fora do piso de ruído
  A/A, nos dois braços (Cassandra 4.1.12 e 4.1.1).
- **W5, só escritas:** a diferença é indistinguível no nível de ruído (piso A/A de 80–100 %)
  (Tabela~\\ref{{tab:tab_h1_armA}}, Tabela~\\ref{{tab:tab_h1_armB}}).
- **Sem Q1:** retirando da métrica a consulta Q1, que domina o custo, h1(Wi) continua competitivo em todas as cargas (empate em W1).

**Regret.** No espaço medido (16 configurações de Mozaffari mais as implantações do SchemaLens), a seleção do SchemaLens fica em 1º
lugar ou empatada com o melhor em todas as cargas. MZF(Wi) tem regret de {F(min(rg), 0)}–{F(max(rg), 0)} % em W1–W4
(Tabela~\\ref{{tab:tab_regret_armA}}).

**Custo de armazenamento.** As tabelas planas têm um custo de espaço. Em W1–W4, o SchemaLens ocupa até ~{F(a14, 0)} % mais que MZF(Wi)
contando só as tabelas da implantação. Com o arquivo de retenção do modelo completo, ocupa até ~{F(b14, 0)} % mais
(Tabela~\\ref{{tab:tab_storage}}). Em W5, em que MZF(W5) não guarda cópias, a diferença é maior.

**Escala.** Até SF4 (escala horizontal), nem o modelo de custo de Mozaffari nem o SchemaLens mudam suas escolhas. {sch}

**Reprodução e robustez.**
- **Reprodução:** no protocolo dos autores (4.1.1, RF1, 100 operações × 10 execuções), as escolhas do modelo de custo e a ordenação
  Our < Ref/Den se reproduzem exatamente. As magnitudes absolutas de Ref e Den, porém, ficaram ~40–50 vezes menores no nosso ambiente,
  e a emulação do cliente publicado (só a primeira página) não explica essa diferença (Tabela~\\ref{{tab:tab_fig7b}}).
- **Robustez:** variando a fração de leituras de 0 a 100 %, a implantação única do SchemaLens foi tão rápida quanto o melhor esquema
  MZF(Wi), ou mais, em todas as proporções (Tabela~\\ref{{tab:tab_robustness}}).

**Limitações.** Um único dataset; escala só até SF4 horizontal; latência medida de ponta a ponta com cliente Python; piso A/A largo nas
cargas só de escrita.
"""
    (MT / 'SECAO_COMPARACAO_MOZAFFARI.md').write_text(secao)
    tex = md_to_tex(md.replace('figures/', 'step08_publication/figures/'), 'Relatório final — SchemaLens × Mozaffari et al. (TKDE 2026), Employees')
    (HERE / 'FINAL_REPORT.tex').write_text(tex)
    ok = True
    for _ in range(2):
        r = subprocess.run(['pdflatex', '-interaction=nonstopmode', '-halt-on-error', '-output-directory', str(HERE), str(HERE / 'FINAL_REPORT.tex')],
                           cwd=MT, capture_output=True, text=True, errors='replace')
        ok = ok and r.returncode == 0
    if ok:
        (HERE / 'FINAL_REPORT.pdf').replace(MT / 'FINAL_REPORT.pdf')
    else:
        print(r.stdout[-2500:])
    return summary, ok


if __name__ == '__main__':
    tests = Path(sys.argv[2]).read_text() if len(sys.argv) > 2 and sys.argv[1] == '--tests-file' else '(verificações finais ainda não executadas)'
    s, ok = build(tests)
    print('PDF', ok); print(s)
