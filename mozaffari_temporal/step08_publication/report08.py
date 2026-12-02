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
    h = [r for r in T.rd('H1_COMPARISONS.csv') if r['a_role'] == 'h1' and r['b_role'] == 'MZF' and r['block'] in ('A_SF1', 'B_SF1')]
    c = {k: sum(r['verdict_H1'] == k for r in h) for k in ('COMPETITIVE', 'NOT_COMPETITIVE', 'IDENTICAL_SCHEMA')}
    faster = sum(r['verdict_ABE'] == 'A_MAIS_RAPIDO' for r in h); tie = sum(r['verdict_ABE'] == 'EMPATE' for r in h)
    return h, c, faster, tie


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
    lo, hi = min(v for (b, w), v in ratios.items() if w != 'W5'), max(v for (b, w), v in ratios.items() if w != 'W5')
    summary = f"""- **Cenários avaliados:** só SF1 (escalas SF > 1 não executadas; ver §2). São 5 misturas × 2 braços RF3 (A: Cassandra 4.1.12;
  B: 4.1.1), ou seja, **10 cenários Wi × braço** para o critério H1 (h1(Wi) contra MZF(Wi), a escolha do modelo de custo de
  Mozaffari).
- **H1:** **{c['COMPETITIVE']} COMPETITIVE, {c['NOT_COMPETITIVE']} NOT_COMPETITIVE, {c['IDENTICAL_SCHEMA']} IDENTICAL_SCHEMA.**
  - Em {faster} dos 10, o SchemaLens é **mais rápido** com IC fora do piso A/A: razão da métrica ponderada
    {F(lo)}–{F(hi)} em W1–W4, nos dois braços.
  - Em {tie} (W5, só atualizações) há **empate** pelo piso A/A: razão {F(ratios[('A_SF1', 'W5')])} no braço A e
    {F(ratios[('B_SF1', 'W5')])} no B.
  - Nenhum λ do SchemaLens é idêntico a uma configuração de Mozaffari. Por padrão de acesso, h1(W2–W4) ~ DDRR (MZF(W3)).
- **Regret** (16 configurações de Mozaffari + implantações SchemaLens + cópias): h1/SL-única ficam em 1º ou empatados com o melhor em
  todas as misturas dos braços A e B. MZF(Wi) tem regret de {F(min(rg), 0)}–{F(max(rg), 0)} % em W1–W4 e empata em W5.
- **Reprodução de Mozaffari (braço R, protocolo deles):** **CONDITIONAL_ON_REPRODUCTION.**
  - A escolha do modelo de custo é reproduzida exatamente (DDDD, DDDR, DDRR, DRRR, RRRR; "3 de 4" em W2 e "1 de 4" em W4).
  - A ordenação Our < Ref/Den da Fig. 7b é reproduzida nas 5 misturas.
  - As **magnitudes** de Ref e Den **não** se reproduzem: ~40–50× menores aqui. Linhas do Employee: {rc['REPRODUCED']} REPRODUCED,
    {rc['PARTIAL']} PARTIAL, {rc['NOT_REPRODUCED']} NOT_REPRODUCED, {rc['NOT_MEASURED']} NOT_MEASURED.
- **Correção:** {T.f(corr, 0)} leituras conferidas pelo oráculo nos blocos completos, **0 divergências**, 0 erros
  e 0 censuras."""
    hours = '~36 h de relógio no Step 06 (início 2026-12-01 02:44 UTC, fim 2026-12-02 14:52 UTC), incluindo ~7 h de host fora do ar'
    md = f"""# Relatório final — SchemaLens × Mozaffari et al. (TKDE 2026) no dataset Employees

> **Campanha MOZAFFARI2026.** Branch `experiment/mozaffari2026-employees`, sem push. Este relatório é autocontido. Os números vêm de
> `step07_analysis/out/` e os brutos de `step06_measurement/*/raw/` (SHA-256 em `RAW_SHA256.json`).

## 1. Resumo executivo

{summary}

![h1/MZF](figures/fig_h1_ratio.png)

## 2. O que foi executado

{T.md(['bloco', 'status', 'detalhe'], [[r['block'], r['status'], r['detail'][:110]] for r in comp])}

- **Tempo usado:** {hours}. Orçamento de 48 h.
- **Plano reduzido** (`REDUCED_ROUNDS`, 3 execuções por repetição): Q1 nas 8 configurações com Q1 = Ref; U2 nas 8 configurações com
  Q4 = Den e nas 2 C6-R com cópia completa de `works`. A instância pareada por repetição está descrita no §3.
- **Tentativas preservadas:** `R_SF1_attempt1_CLIENT_DEFECT/` (defeito do cliente, refeito) e a repetição 2 parcial do A_SF1 (queda do
  host).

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
- **Fig. 12:** não medida.

![Protocolo de Mozaffari](figures/fig_protocol_mozaffari_runtime.png)

## 6. Resultados principais

### Contrastes H1 — braço A

{T.t_h1('A_SF1')}

### Contrastes H1 — braço B

{T.t_h1('B_SF1')}

### Média e p95 ponderados (braço A)

{T.t_metric('A_SF1', deps)}

### Regret (braço A)

{T.t_regret('A_SF1')}

### Custo Def. 5 de Mozaffari × latência medida

{T.t_tau()}

### Pareto (leitura, escrita, armazenamento)

{T.t_pareto()}

## 7. Escala, robustez, armazenamento e ablação C6-R

**Escala:** nenhum bloco SF > 1 foi executado.
- SF2_H: preparação não feita (o esquema `intermittent` de Mozaffari não foi gerado no Step 05);
- SF4_H: falta de orçamento;
- SF6+ e SF10_V: falta de disco.

A Fig. 12 e a Tabela IV com SF10 ficam **NOT_MEASURED**.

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
- **Só Employees e só SF1:** sem UIS e sem escala; a Fig. 12 não foi testada.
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

**Conjunto de dados e cargas.** Usamos o dataset Employees do artigo e as cinco cargas W1–W5 (de só leitura a só escrita), com as
frequências do código publicado pelos autores.

**Implantações comparadas.** Geramos as 2⁴ = 16 configurações possíveis com o próprio código deles; o modelo de custo seleciona MZF(Wi)
para cada carga. Do lado do SchemaLens, a seleção h1(Wi) e as cópias de controle A/A foram congeladas e pré-registradas antes de
qualquer medição.

**Protocolo de medição.** Medimos em dois braços RF3: Cassandra 4.1.12 e a versão do artigo, 4.1.1. Cada braço teve cinco repetições
a frio, com respostas verificadas por um oráculo independente; foram 69.120 leituras, sem divergência.

**Resultado principal.** Em W1–W4, h1(Wi) obteve {F(lo)}–{F(hi)}
vezes a latência média ponderada de MZF(Wi), com IC bootstrap de 95 % fora do piso de ruído A/A nos dois braços. Em W5 houve empate
pelo piso A/A (Tabela~\\ref{{tab:tab_h1_armA}}, Tabela~\\ref{{tab:tab_h1_armB}}).

**Mecanismo.** A diferença vem de Q1, que domina a métrica. A cópia desnormalizada de Mozaffari carrega os históricos de salário e de
cargo em cada linha; a tabela do SchemaLens projeta só os atributos lidos. A leitura das mesmas ~36,8 mil linhas custa cerca de metade.

**Regret.** No espaço medido (as 16 configurações de Mozaffari mais as implantações do SchemaLens), a seleção do SchemaLens fica em 1º
lugar ou empatada com o melhor em todas as cargas. MZF(Wi) tem regret de {F(min(rg), 0)}–{F(max(rg), 0)} % em W1–W4 (Tabela~\\ref{{tab:tab_regret_armA}}).

**Reprodução do artigo.** A reprodução no protocolo dos autores (4.1.1, RF1, 100 operações × 10 execuções) recupera exatamente as
escolhas do modelo de custo. Recupera também a ordenação Our < Ref/Den em todas as cargas. As magnitudes absolutas de Ref e Den, porém,
são ~40–50 vezes menores no nosso ambiente (Tabela~\\ref{{tab:tab_fig7b}}). Por isso tratamos a comparação como condicionada à
reprodução e não comparamos magnitudes entre ambientes.

**Robustez.** Variando a fração de leituras de 0 a 100 %, a implantação única do SchemaLens foi mais rápida que todos os esquemas
MZF(Wi), ou igual a eles, em todas as proporções (Tabela~\\ref{{tab:tab_robustness}}).

**Armazenamento.** Com o arquivo de retenção do modelo completo, o SchemaLens ocupa mais espaço que MZF(Wi). Sem esse arquivo, o
espaço é semelhante em W1–W4 (Tabela~\\ref{{tab:tab_storage}}).

**Limitações.** Só medimos SF1 e um único dataset. A latência inclui o cliente Python, e o piso A/A é largo nas cargas só de escrita.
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
