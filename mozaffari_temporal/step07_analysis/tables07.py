"""Step 07 - table builders shared by STEP07_REPORT.md and the Step 08 publication (numbers are never hand-copied).

    python3 step07_analysis/tables07.py   -> step07_analysis/STEP07_REPORT.md
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
MT = HERE.parent
OUT = HERE / 'out'
MS = json.loads((MT / 'step05_mozaffari_space/MEASURED_SET.json').read_text())
SP = json.loads((MT / 'step05_mozaffari_space/MZF_SPACE.json').read_text())
MIXES = ['W1', 'W2', 'W3', 'W4', 'W5']
H1 = {w: MS['h1'][f'SL_mix_{w}'] for w in MIXES}
UNICA = MS['h1']['SL_unica']
MZF = {w: f"MZF_{SP['MZF'][w]}" for w in MIXES}


def rd(n):
    p = OUT / n
    return list(csv.DictReader(p.open())) if p.exists() else []


def f(x, n=2):
    if x in (None, ''):
        return '—'
    x = float(x)
    s = f'{x:,.{n}f}'.replace(',', 'X').replace('.', ',').replace('X', '.')
    return s


def name(d):
    if d.startswith('MZF_'):
        return d[4:]
    return {H1['W1']: 'SL h1(W1)', UNICA: 'SL h1(W2–W4)=SL-única', H1['W5']: 'SL h1(W5)'}.get(d, 'SL ' + d.replace('MZFSL_', ''))


def md(header, rows):
    out = ['| ' + ' | '.join(header) + ' |', '|' + '---|' * len(header)]
    out += ['| ' + ' | '.join(str(c) for c in r) + ' |' for r in rows]
    return '\n'.join(out)


def t_h1(block, metric='M'):
    rows = []
    for r in rd('H1_COMPARISONS.csv'):
        if r['block'] == block and r.get('ratio') and r.get('metric', 'M') == metric:
            rows.append([r['mix'], {'h1': 'h1(Wi)', 'SL_unica': 'SL-única'}[r['a_role']], f"{r['b_role']} = {name(r['b'])}", f(r['ratio'], 3),
                         f"[{f(r['boot_lo'], 3)}; {f(r['boot_hi'], 3)}]", f"[{f(r['t_lo'], 3)}; {f(r['t_hi'], 3)}]", f"{r['favourable_reps']}/{r['n_reps']}",
                         f(r['aa_floor_pct'], 1) + ' %', r['verdict_H1'], r['verdict_ABE'], r.get('note') or ''])
    return md(['mix', 'SchemaLens', 'vs', 'razão M', 'IC bootstrap 95 %', 'IC t (log, 5 rep.)', 'rep. favoráveis', 'piso A/A', 'H1', 'A/B/E', 'nota'], rows)


def t_per_op(block):
    pm = {(r['deployment'], r['op']): float(r['mean_ms']) for r in rd('PER_OPERATION.csv') if r['block'] == block}
    mix = {w: v['f_m_normalised'] for w, v in json.loads((MT / 'step02_workload_oracle/MIXES.json').read_text())['mixes'].items()}
    rows = []
    for w in MIXES:
        for d, role in ((H1[w], 'h1(Wi)'), (MZF[w], 'MZF(Wi)'), ('MZF_RRRR', 'REF'), ('MZF_DDDD', 'DEN')):
            if role in ('REF', 'DEN') and d == MZF[w]:
                continue
            rows.append([w, f'{role} = {name(d)}'] + [(f(pm[(d, op)], 2) if (d, op) in pm else 'n/m') + ('' if mix[w][op] > 0 else ' (f=0)') for op in ('Q1', 'Q2', 'Q3', 'Q4', 'U1', 'U2')])
    return md(['mix', 'implantação', 'Q1', 'Q2', 'Q3', 'Q4', 'U1', 'U2'], rows)


def t_firstpage():
    rep = {(r['figure_or_table'], r['scenario'], r['approach']): r['reported'] for r in rd('reported_vs_reproduced.csv')}
    tot = {(r['label'], r['deployment']): float(r['mean_total_s']) for r in rd('MZF_PROTOCOL_TOTALS.csv') if r['block'] == 'R_SF1'}
    per = {}
    for r in rd('MZF_PROTOCOL_PER_OP.csv'):
        if r['block'] == 'R_SF1':
            per.setdefault((r['label'], r['deployment'], r['op']), []).append(float(r['mean_ms']) / 1000)
    rows = []
    for w in ('W1', 'W2', 'W3', 'W4'):
        for d, role in ((MZF[w], 'MZF(Wi)'), ('MZF_DDDD', 'DEN')):
            if role == 'DEN' and d == MZF[w]:
                continue
            fp = tot.get((f'{w}_FIRSTPAGE', d)); full = tot.get((w, d))
            q1f = per.get((f'{w}_FIRSTPAGE', d, 'Q1')); q1 = per.get((w, d, 'Q1'))
            art = rep.get(('Fig. 7b', w, 'Our' if role == 'MZF(Wi)' else 'Den'))
            rows.append([w, f'{role} = {name(d)}', f(art, 2), f(full, 2), f(fp, 2), f(rep.get(('Fig. 8b', f'Q1 on schema of {w}', 'Our')) if role == 'MZF(Wi)' else rep.get(('Fig. 8b', 'Q1', 'Den')), 2),
                         f(sum(q1) / len(q1), 3) if q1 else '—', f(sum(q1f) / len(q1f), 3) if q1f else '—'])
    return md(['mix', 'implantação', 'Fig. 7b (s/100 ops)', 'cliente completo (s)', '1ª página (s)', 'Fig. 8b Q1 (s)', 'Q1 completo (s)', 'Q1 1ª página (s)'], rows)


def t_regret(block):
    rows = []
    for r in rd('REGRET.csv'):
        if r['block'] == block and r['role']:
            rows.append([r['mix'], name(r['deployment']), r['role'], f"{r['rank']}/{r['space_size']}", f(float(r['regret']) * 100, 1) + ' %',
                         'sim' if r['tied_with_best'] == 'True' else 'não', 'sim' if r['near_5pct'] == 'True' else 'não', f(r['M_ms'], 2)])
    return md(['mix', 'implantação', 'papel', 'rank', 'regret', 'I_best (empate c/ melhor)', 'I_near (≤ 5 %)', 'M (ms)'], rows)


def t_metric(block, deps):
    pm = {(r['deployment'], r['op']): r for r in rd('PER_OPERATION.csv') if r['block'] == block}
    mix = {w: v['f_m_normalised'] for w, v in json.loads((MT / 'step02_workload_oracle/MIXES.json').read_text())['mixes'].items()}
    rows = []
    for w in MIXES:
        for d in deps(w):
            ops = [(op, x) for op, x in mix[w].items() if x > 0]
            if all((d, op) in pm for op, _ in ops):
                rows.append([w, name(d), f(sum(x * float(pm[(d, op)]['mean_ms']) for op, x in ops), 2), f(sum(x * float(pm[(d, op)]['p95_ms']) for op, x in ops), 2)])
            else:
                rows.append([w, name(d), 'NOT_MAINTAINABLE' if d == H1['W1'] else 'não suportado', '—'])
    return md(['mix', 'implantação', 'média ponderada (ms)', 'p95 ponderado (ms)'], rows)


def t_fig7b():
    rep = {(r['scenario'], r['approach']): r for r in rd('reported_vs_reproduced.csv') if r['figure_or_table'] == 'Fig. 7b'}
    tot = {(r['label'], r['deployment']): float(r['mean_total_s']) for r in rd('MZF_PROTOCOL_TOTALS.csv') if r['block'] == 'R_SF1'}
    rows = []
    for w in MIXES:
        rows.append([w, f(rep[(w, 'Our')]['reported']), f(rep[(w, 'Ref')]['reported']), f(rep[(w, 'Den')]['reported']),
                     f(tot.get((w, MZF[w])), 2), f(tot.get((w, 'MZF_RRRR')), 2), f(tot.get((w, 'MZF_DDDD')), 2),
                     f(tot.get((w, H1[w])), 2), f(tot.get((w, UNICA)), 2)])
    return md(['mix', 'Our (artigo)', 'Ref (artigo)', 'Den (artigo)', 'MZF(Wi) reprod.', 'REF reprod.', 'DEN reprod.', 'SchemaLens h1(Wi)', 'SL-única'], rows)


def t_repro():
    c = defaultdict(lambda: defaultdict(int))
    for r in rd('reported_vs_reproduced.csv'):
        c[r['figure_or_table']][r['verdict']] += 1
    ks = ['REPRODUCED', 'PARTIAL', 'NOT_REPRODUCED', 'NOT_MEASURED', 'NOT_APPLICABLE']
    return md(['item'] + ks, [[k] + [c[k][v] for v in ks] for k in sorted(c)])


def t_repro_rows(fig):
    return md(['cenário', 'abordagem', 'artigo', 'reproduzido', 'razão', 'veredito'],
              [[r['scenario'], r['approach'], f(r['reported'], 2) if r['reported'] not in ('NOT_IN_WORKLOAD',) else r['reported'], f(r['reproduced'], 3),
                f(r['ratio'], 3), r['verdict']] for r in rd('reported_vs_reproduced.csv') if r['figure_or_table'] == fig])


def t_rob():
    rows = list(csv.reader((OUT / 'ROBUSTNESS_MATRIX.csv').open()))
    hdr = ['esquema'] + [h.replace('read_', '').replace('pct_s', ' %') for h in rows[0][2:]]
    return md(hdr, [[r[0]] + [f(x, 2) if x[0].isdigit() else 'n/m' for x in r[2:]] for r in rows[1:]])


def t_storage():
    st = {(r['block'], r['deployment']): r for r in rd('STORAGE_FORM_B.csv')}
    rep = {r['scenario']: r for r in rd('reported_vs_reproduced.csv') if r['figure_or_table'] == 'Table IV' and r['scenario'].endswith('SF1')}
    rows = []
    for w in MIXES:
        for d, lab in ((MZF[w], f'MZF({w})'), (H1[w], f'SL h1({w})')):
            a = st.get(('R_SF1', d)); b = st.get(('A_SF1', d))
            rows.append([w, lab, f(rep[f'{w} SF1']['reported'], 0) if lab.startswith('MZF') else '—',
                         f(a.get('MB_without_C0_archive') or a['MB_per_replica_set'], 1) if a else '—', f(a['MB_per_replica_set'], 1) if a else '—',
                         f(float(b['MB_per_replica_set']) / 3, 1) if b else '—'])
    return md(['mix', 'implantação', 'Tabela IV (MB)', 'forma (a), RF1 (MB)', 'forma (b), RF1 (MB)', 'forma (b), braço A por réplica (MB)'], rows)


def t_c6r():
    rows = [[r['mix'], name(r['deployment']), r['rank'], f(float(r['regret']) * 100, 1) + ' %', f(r['M_ms'], 2)]
            for r in rd('REGRET.csv') if r['block'] == 'C6R_SF1']
    return md(['mix', 'implantação', 'rank (4)', 'regret', 'M (ms)'], rows)


def t_version():
    rows = defaultdict(list)
    for r in rd('VERSION_CONTROL_A_vs_B.csv'):
        rows[r['mix']].append(float(r['ratio_B_over_A']))
    an = json.loads((OUT / 'ANALYSIS07.json').read_text())
    import statistics as s
    return md(['mix', 'n implantações', 'mediana B/A', 'mín', 'máx', 'τ Kendall A×B (16 cfg.)'],
              [[w, len(v), f(s.median(v), 3), f(min(v), 3), f(max(v), 3), f(an['kendall_A_vs_B_16cfg'].get(w), 3)] for w, v in sorted(rows.items())])


def t_tau():
    an = json.loads((OUT / 'ANALYSIS07.json').read_text())['def5_vs_measured']
    return md(['mix', 'τ Kendall (custo Def. 5 × latência medida, 16 cfg.)', 'escolha deles', 'rank medido da escolha', 'melhor medido'],
              [[w, f(v['kendall_tau_def5_vs_measured'], 3), v['their_choice'], f"{v['their_choice_rank_measured']}/16", v['measured_best_of_16']] for w, v in an.items()])


def t_pareto():
    return md(['mix', 'implantação', 'papel', 'leitura (ms)', 'escrita (ms)', 'armaz. (MB/réplica)', 'Pareto'],
              [[r['mix'], name(r['deployment']), r['role'], f(r['read_ms'], 2), f(r['write_ms'], 2), f(r['storage_MB_per_replica'], 1),
                'sim' if r['pareto'] == 'True' else 'não'] for r in rd('PARETO.csv') if r['role']])


def t_mech():
    return md(['bloco', 'implantação', 'op', 'média (ms)', 'p50 (ms)', 'p95 (ms)', 'linhas', 'requisições CQL'],
              [[r['block'], name(r['deployment']), r['op'], f(r['mean_ms'], 2), f(r['p50_ms'], 2), f(r['p95_ms'], 2), f(r['rows_mean'], 0), f(r['n_statements_mean'], 1)]
               for r in rd('MECHANISMS.csv')])


def t_equiv():
    m = json.loads((MT / 'step05_mozaffari_space/MEASURED_SET.json').read_text())
    return md(['implantação SchemaLens', 'papéis', 'λ igual a alguma config. MZF?', 'equivalente por padrão de acesso'],
              [[d.replace('MZFSL_', ''), ', '.join(v['roles']), 'não', ', '.join(p.split('~')[1] for p in m['access_pattern_equal_pairs'] if p.startswith(d + '~')) or '—']
               for d, v in sorted(m['schemalens'].items())])


REPORT = """# STEP 07 — Análise

Análise retrospectiva. A seleção e o conjunto medido foram congelados antes de qualquer medição (`PREREGISTRATION_MZF.json`).
`source/reported/` foi aberto pela primeira vez neste Step, depois do commit de fechamento do Step 06 (`bdd008c`).

**Scripts:**
- `analysis07.py`: contrastes, regret, piso A/A, armazenamento e controle de versão;
- `costs07.py`: custo Def. 5 com as funções deles;
- `repro07.py`: reprodução e robustez;
- `pareto07.py`: Pareto e mecanismos;
- `tables07.py`: este relatório.

**Estatística:** reaproveita `methodology/protocolo_v1/slstats.py` sem modificação (`ci`, `paired_ratio`, `noise_floor`, `verdict`).
- **Métrica pré-registrada:** M = Σ f_m(op) × média(op).
- **Bootstrap:** pareado e estratificado por operação × repetição, B = 2000.
- **IC t:** sobre log ρ nas 5 repetições.
- **Q1 e U2:** em todas as implantações, são estimados nas mesmas 3 instâncias por repetição, porque o plano reduzido usou instâncias
  rotativas.

## 1. Critério H1 — braço A (4.1.12, RF3)

{h1A}

## 2. Critério H1 — braço B (4.1.1, RF3)

{h1B}

## 3. Regret no espaço medido (H ∪ Ω_MZF(16) ∪ cópias), braço A

{regA}

O mesmo cálculo no braço B está em `out/REGRET.csv`.

## 4. Média e p95 ponderados por mistura (braço A)

{metric}

## 5. Reprodução de Mozaffari (braço R: 4.1.1, RF1, protocolo deles, nosso cliente simétrico)

**Critério,** declarado neste Step e aplicado a todas as linhas:
- REPRODUCED: |razão − 1| ≤ 0,25;
- PARTIAL: razão em [1/3; 3] ou, só na Fig. 7b, a ordenação Our/Ref/Den da mistura reproduzida;
- NOT_REPRODUCED: o resto;
- NOT_MEASURED: UIS, SF > 1 ou valores não transcritíveis.

{repro}

### Fig. 7b (s por 100 operações, média de 10 execuções), com a coluna SchemaLens

{fig7b}

### Fig. 8b (s por operação)

{fig8b}

**Diagnóstico:**
- **Desvio sistemático, não aleatório:** as **magnitudes** da Fig. 7b/8b para Ref (Q1, junção de ~37,8 mil leituras pontuais) e
  Den (U2, ~37,7 mil atualizações) ficam **~40–50× menores** aqui. Implica ~0,25 ms por requisição contra ~10 ms no ambiente deles.
- **Piso por operação:** as operações pequenas deles têm um piso de 20–150 ms, ausente aqui (statements preparados e sessão quente,
  contra strings montadas por chamada).
- **O que coincide:** Q1 Den (~0,45 s) é a única medida que bate dos dois lados, e Our W1/W2 coincidem no total.
- **Ordenação:** a ordem Our < {{Ref, Den}} de cada mistura é **reproduzida em todas as 5 misturas**.
- **Escolha do modelo:** a escolha MZF(Wi) pelo modelo de custo (DDDD, DDDR, DDRR, DRRR, RRRR) **é reproduzida exatamente** (Step 05).
- **Consequência (§0.4):** a comparação principal fica marcada **CONDITIONAL_ON_REPRODUCTION**. Valem os resultados relativos, não
  as magnitudes absolutas do artigo.

## 6. Escolha do modelo de custo × medição (τ de Kendall, braço A)

{tau}

**τ de t(h) × medido:** não avaliável. |H| = 1 em todas as variantes, então há um único ponto por variante.

## 7. Pareto (leitura, escrita, armazenamento por réplica), braço A

{pareto}

## 8. Robustez (protocolo Mozaffari, s por 100 operações; braço R)

{rob}

**Afirmações qualitativas do artigo** (`out/ROBUSTNESS_CLAIMS.json`):
- **Fig. 9a/9b:** tendências reproduzidas. MZF(W1) cai com a fração de leituras; MZF(W5) sobe.
- **Fig. 10, "o esquema de W3 é o mais robusto":** **não distinguível**. DDDR, DDRR e DRRR ficam a ≤ 3 % um do outro em todas as
  proporções.
- **SL-única:** é mais rápido ou igual a todos os MZF(Wi) em todas as proporções (pior caso 5,69 s, contra 8,87 s de MZF(W3)).
- **SL-mix:** W1 só a 100 % de leituras, W5 só a 0 % (`NOT_MAINTAINABLE` fora disso).

## 9. Armazenamento

{storage}

- **Forma (a):** só as tabelas da implantação, sem o arquivo de retenção C0. **Forma (b):** todas as tabelas, que é a forma
  comparável à Tabela IV.
- **Método da Tabela IV:** não descrito no artigo. Aqui o valor é o de bytes vivos das SSTables (`nodetool tablestats`, LZ4).
- **Tendência:** a queda monotônica W1 → W5 de MZF(Wi) é reproduzida. A magnitude não é.
- **SchemaLens:** guarda **mais** que MZF(Wi), porque o arquivo de retenção (EMENDA-B) inclui `titles` e `employees` completos. Na
  forma (a), fica próximo de MZF(Wi) em W1–W4 (141 MB contra 132–147 MB); em W5 fica acima (120 MB contra 72 MB).

## 10. Ablação C6-R (SF1, braço A; fora do critério H1)

{c6r}

- **C6-R em Q3 (`40c81f7198`):** cópia completa de `dept_name` mantida pelo índice reverso de `manages`. Fica marginalmente à frente
  de h1 em W1–W4 (dentro do piso A/A).
- **C6-R em Q4 (`0042ba907d`, `9da8d09b4b`):** herdam o custo de U2 da desnormalização de Mozaffari (~37,7 mil atualizações, ~13 s),
  com regret de 13× a 10⁴× nas misturas com U2.
- **Leitura:** sem C6-R, o espaço do SchemaLens não contém essas implantações. A ablação mostra que excluí-las não custou nada
  relevante ao h1.

## 11. Controle de versão (B = 4.1.1 × A = 4.1.12, mesma configuração RF3)

{version}

## 12. Mecanismos

{mech}

**Q1, junção na aplicação (REF):** ~37,8 mil requisições serializadas, com mediana de 13 s e p95 de 55 s.

**Q1 por uma única leitura de partição:**
- SchemaLens h1: 0,32 s;
- DEN/MZF: 0,70 s, para o **mesmo** número de linhas.

As linhas da cópia de Mozaffari carregam os conjuntos `salaries`/`titles` (~9,5 salários por empregado); a cópia do SchemaLens só
projeta os atributos lidos. É esse fator ~2× que explica a razão h1/MZF ≈ 0,46 em W1–W4, porque Q1 domina a métrica.

**U2:** propaga para ~37,7 mil linhas sempre que a cópia `works` é desnormalizada (DEN; C6-R em Q4).

**Q4 por referência:** ~50 ms contra 1,2 ms no SchemaLens, com o mesmo número de requisições. Cada leitura pontual em `Departments`
lê uma linha que contém o conjunto `works_emp_no` (até ~85 mil elementos).

## Testes

`tests/test_step07.py`.
"""


def build_step07():
    deps = lambda w: list(dict.fromkeys([H1[w], UNICA, MZF[w], 'MZF_RRRR', 'MZF_DDDD']))
    (HERE / 'STEP07_REPORT.md').write_text(REPORT.format(h1A=t_h1('A_SF1'), h1B=t_h1('B_SF1'), regA=t_regret('A_SF1'), metric=t_metric('A_SF1', deps),
                                                         repro=t_repro(), fig7b=t_fig7b(), fig8b=t_repro_rows('Fig. 8b'), tau=t_tau(), pareto=t_pareto(),
                                                         rob=t_rob(), storage=t_storage(), c6r=t_c6r(), version=t_version(), mech=t_mech()))


if __name__ == '__main__':
    build_step07(); print('STEP07_REPORT.md written')
