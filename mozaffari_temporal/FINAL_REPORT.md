# Relatório final — SchemaLens × Mozaffari et al. (TKDE 2026) no dataset Employees

> **Campanha MOZAFFARI2026.** Branch `experiment/mozaffari2026-employees`, sem push. Este relatório é autocontido. Os números vêm de
> `step07_analysis/out/` e os brutos de `step06_measurement/*/raw/` (SHA-256 em `RAW_SHA256.json`).

## 1. Resumo executivo

- **Cenários avaliados:**
  - **SF1:** 5 misturas × 2 braços RF3 (A: Cassandra 4.1.12; B: 4.1.1), ou seja, **10 cenários Wi × braço** para o critério H1
    (h1(Wi) contra MZF(Wi), a escolha do modelo de custo de Mozaffari).
  - **Escala (revisão):** SF2_H e SF4_H no braço A (A_SF2_H: COMPLETED; A_SF4_H: COMPLETED). Ver §7.
- **H1 no SF1:** **10 COMPETITIVE, 0 NOT_COMPETITIVE, 0 IDENTICAL_SCHEMA.**
  - Em 8 dos 10, o veredito A/B/E é **A_FASTER**: razão da métrica ponderada 0,45–0,47 em W1–W4, nos dois braços.
  - Em 2 (W5, só atualizações) o veredito é **TIE**: razão 0,78 no braço A e 1,28
    no B, **indistinguível no nível de ruído** (piso A/A 80–100 %).
- **Decisões de estratégia:** a escolha de referenciar ou desnormalizar coincide com a de Mozaffari em W1 (DDDD), W3 (DDRR, que é
  h1(W2–W4)) e W5. Em W2 e W4, h1 difere de MZF(Wi) numa única direção (§4).
- **De onde vem a vantagem:** da **projeção de atributos nas cópias e das tabelas planas**, não de uma estratégia diferente. A cópia
  de Mozaffari carrega os históricos de salário e cargo em cada linha; o Q1 do SchemaLens lê as mesmas ~36,8 mil linhas em ~metade do
  tempo (§8).
- **Sensibilidade sem Q1:** com a métrica recalculada sem Q1, h1 continua **COMPETITIVE em 8/8** combinações misturas × braço,
  com razão 0,32–1,04. Há empates pelo piso em A/W1, B/W1, B/W2; nas demais, A_FASTER (§6).
- **Comparação dentro do mesmo harness:** mesmo cliente, cluster, dados e oráculo para as duas abordagens. A comparação **não** é contra
  os números publicados no artigo.
- **Regret** (16 configurações de Mozaffari + implantações SchemaLens + cópias): h1/SL-única ficam em 1º ou empatados com o melhor em
  todas as misturas dos braços A e B. MZF(Wi) tem regret de 114–122 % em W1–W4 e empata em W5.
- **Armazenamento:** em W1–W4, o SchemaLens ocupa até **~8 % mais na forma (a)** e até **~41 % mais na forma (b)**,
  que inclui o arquivo de retenção. Em W5 ocupa 67 % / 129 % mais, porque MZF(W5) = REF não
  guarda cópias.
- **Escala:** as escolhas **não mudam com o SF**, nem no modelo de custo de Mozaffari nem no Stage 7/8 do SchemaLens. A passagem do W3
  de 2 para 3 direções desnormalizadas no SF4, afirmada no artigo, **não se reproduz** com o código deles. Medição em escala (braço A): SF2_H: H1 COMPETITIVE em 5/5, razão 0,33 em W1–W4; SF4_H: H1 COMPETITIVE em 5/5, razão 0,22–0,23 em W1–W4. No SF1 a razão é 0,45–0,47: a vantagem do SchemaLens em W1–W4 **cresce com a escala**. O Q1 domina a métrica e cresce mais rápido em Mozaffari: média de Q1 em MZF_DDRR = 0,70 → 2,08 → 7,09 s contra 0,32 → 0,68 → 1,59 s em h1(W3), de SF1 a SF4.
- **Reprodução de Mozaffari (braço R, protocolo deles):** **CONDITIONAL_ON_REPRODUCTION.**
  - A escolha do modelo de custo e a ordenação Our < Ref/Den da Fig. 7b se reproduzem nas 5 misturas.
  - As **magnitudes** de Ref e Den **não** se reproduzem: ~40–50× menores aqui.
  - A emulação "1ª página" do cliente deles **não explica** a diferença: o Q1 desnormalizado do artigo (0,45 s) bate com a leitura
    **completa** (0,35–0,44 s), não com a de 1ª página (~0,06 s).
  - Linhas do Employee: 8 REPRODUCED, 16 PARTIAL, 32 NOT_REPRODUCED,
    44 NOT_MEASURED.
- **Correção:** 118.880 leituras conferidas pelo oráculo nos blocos SF1 completos, **0 divergências**, 0 erros e 0 censuras.
  Nos blocos de escala (A_SF2_H, A_SF4_H), mais 80.256 leituras, também sem divergência.
  Os blocos de escala estão no §7.

![h1/MZF](figures/fig_h1_ratio.png)

## 2. O que foi executado

| bloco | status no Step 06 | detalhe | status após a revisão |
|---|---|---|---|
| A_SF1 | COMPLETED | [] | — |
| R_SF1 | COMPLETED | [] | — |
| C6R_SF1 | COMPLETED | [] | — |
| B_SF1 | COMPLETED | [] | — |
| ROB_SF1 | COMPLETED | [] | — |
| A_SF4_H | SKIPPED_BUDGET | corrected 2026-12-02T14:53:14 (see A_SF4_H/STATUS_CORRECTION.json); previous label SKIPPED_BUDGET | COMPLETED (`step09_scale/A_SF4_H`) |
| A_SF10_H | SKIPPED_DISK | corrected 2026-12-02T14:53:14 (see A_SF10_H/STATUS_CORRECTION.json); previous label SKIPPED_BUDGET | — |
| A_SF10_V | SKIPPED_DISK | corrected 2026-12-02T14:53:14 (see A_SF10_V/STATUS_CORRECTION.json); previous label SKIPPED_BUDGET | — |
| A_SF2_H | NOT_RUN_HARNESS_NOT_PREPARED | corrected 2026-12-02T14:53:14 (see A_SF2_H/STATUS_CORRECTION.json); previous label SKIPPED_BUDGET | COMPLETED (`step09_scale/A_SF2_H`) |
| A_SF6_H | SKIPPED_DISK | corrected 2026-12-02T14:53:14 (see A_SF6_H/STATUS_CORRECTION.json); previous label SKIPPED_BUDGET | — |
| A_SF8_H | SKIPPED_DISK | corrected 2026-12-02T14:53:14 (see A_SF8_H/STATUS_CORRECTION.json); previous label SKIPPED_BUDGET | — |

- **Tempo usado:** ~36 h de relógio no Step 06 (início 2026-12-01 02:44 UTC, fim 2026-12-02 14:52 UTC), incluindo ~7 h de host fora do ar. Orçamento de 48 h.
- **Plano reduzido** (`REDUCED_ROUNDS`, 3 execuções por repetição): Q1 nas 8 configurações com Q1 = Ref; U2 nas 8 configurações com
  Q4 = Den e nas 2 C6-R com cópia completa de `works`. A instância pareada por repetição está descrita no §3.
- **Tentativas preservadas:** `R_SF1_attempt1_CLIENT_DEFECT/` (defeito do cliente, refeito) e a repetição 2 parcial do A_SF1 (queda do
  host).
- **Revisão (2026-12-02):** blocos de escala executados em `step09_scale/` com o mesmo protocolo: A_SF2_H: COMPLETED; A_SF4_H: COMPLETED. Os rótulos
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
    - **RF1:** `source/mzf_code/experiments/README.md:21-22` (`CREATE KEYSPACE ... {'class': 'SimpleStrategy', 'replication_factor': 1}`),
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

| implantação SchemaLens | papéis | λ igual a alguma config. MZF? | equivalente por padrão de acesso |
|---|---|---|---|
| 0042ba907d | C6R_rank3(SL_mix_W2), C6R_rank3(SL_unica) | não | DDRD |
| 35986e6040 | h1(SL_mix_W1) | não | DDDD |
| 40c81f7198 | C6R_rank2(SL_mix_W2), C6R_rank2(SL_unica) | não | DDDR |
| 5deb421c87 | h1(SL_mix_W2), h1(SL_mix_W3), h1(SL_mix_W4), h1(SL_unica) | não | DDRR |
| 9da8d09b4b | C6R_rank4(SL_mix_W2), C6R_rank4(SL_unica) | não | DDDD |
| d0792827c3 | h1(SL_mix_W5) | não | — |

**Decisões de estratégia** (referenciar × desnormalizar por direção; D/R na ordem Q1 Q2 Q3 Q4):

| mix | h1(Wi) | padrão de acesso de h1 (D/R por Q1..Q4) | MZF(Wi) | decisão de estratégia |
|---|---|---|---|---|
| W1 | 35986e6040 | DDDD | DDDD | coincide |
| W2 | 5deb421c87 | DDRR | DDDR | difere em Q3 |
| W3 | 5deb421c87 | DDRR | DDRR | coincide |
| W4 | 5deb421c87 | DDRR | DRRR | difere em Q2 |
| W5 | d0792827c3 | RRRR (sem leituras; escritas em uma tabela) | RRRR | coincide |

As decisões de estratégia do SchemaLens **coincidem** com as de Mozaffari em W1, W3 e W5, e diferem numa única direção em W2 e W4. O
que muda entre as duas abordagens é **o conteúdo das tabelas**, não a estratégia.

Nenhum layout canônico λ do SchemaLens é igual a uma configuração de Mozaffari. O SchemaLens copia só os atributos projetados e
guarda as entidades do TUML como tabelas planas; Mozaffari aninha históricos e referências como `set<frozen<UDT>>`. Os detalhes
estão em `step05_mozaffari_space/EQUIVALENCE.csv` (SHA-256 no pré-registro).

## 5. Reprodução de Mozaffari

| item | REPRODUCED | PARTIAL | NOT_REPRODUCED | NOT_MEASURED | NOT_APPLICABLE |
|---|---|---|---|---|---|
| Fig. 12 | 0 | 0 | 0 | 30 | 0 |
| Fig. 7b | 3 | 12 | 0 | 0 | 0 |
| Fig. 8b | 5 | 0 | 31 | 0 | 6 |
| Table III | 0 | 0 | 0 | 4 | 0 |
| Table IV | 0 | 4 | 1 | 10 | 0 |

| mix | Our (artigo) | Ref (artigo) | Den (artigo) | MZF(Wi) reprod. | REF reprod. | DEN reprod. | SchemaLens h1(Wi) | SL-única |
|---|---|---|---|---|---|---|---|---|
| W1 | 7,65 | 6.752,03 | 7,65 | 7,02 | 142,19 | 7,02 | 4,40 | 4,49 |
| W2 | 8,20 | 5.341,22 | 1.596,25 | 6,95 | 139,35 | 54,25 | 4,37 | 4,37 |
| W3 | 8,55 | 3.606,53 | 3.971,97 | 5,31 | 103,55 | 320,53 | 3,32 | 3,32 |
| W4 | 8,67 | 1.503,07 | 5.899,99 | 1,33 | 27,63 | 302,90 | 0,87 | 0,87 |
| W5 | 2,25 | 2,25 | 6.912,15 | 0,02 | 0,02 | 188,99 | 0,03 | 0,03 |

- **Ordenação:** a ordem relativa por mistura e as escolhas do modelo de custo se reproduzem.
- **Magnitudes:** a junção serial de Ref (Q1, ~37,8 mil leituras pontuais) e a propagação de U2 de Den (~37,7 mil atualizações)
  custam ~0,25 ms por requisição aqui, contra ~10 ms no artigo. As operações pequenas deles têm um piso de 20–150 ms.
- **Causas prováveis:** hardware, cliente com statements montados por chamada e versão do Python. Não há como isolar a causa sem o
  ambiente deles.
- **Tabela IV:** a tendência é reproduzida; a magnitude não (método não descrito no artigo).

**Sensibilidade "1ª página"** (emulação do cliente publicado: statements simples, só a primeira página, `fetch_size` 5000; 3 execuções
por mistura):

| mix | implantação | Fig. 7b (s/100 ops) | cliente completo (s) | 1ª página (s) | Fig. 8b Q1 (s) | Q1 completo (s) | Q1 1ª página (s) |
|---|---|---|---|---|---|---|---|
| W1 | MZF(Wi) = DDDD | 7,65 | 7,02 | 1,69 | 0,45 | 0,346 | 0,061 |
| W2 | MZF(Wi) = DDDR | 8,20 | 6,95 | 1,54 | 0,45 | 0,442 | 0,060 |
| W2 | DEN = DDDD | 1.596,25 | 54,25 | 6,77 | 0,45 | 0,431 | 0,064 |
| W3 | MZF(Wi) = DDRR | 8,55 | 5,31 | 1,18 | 0,45 | 0,391 | 0,060 |
| W3 | DEN = DDDD | 3.971,97 | 320,53 | 42,85 | 0,45 | 0,393 | 0,059 |
| W4 | MZF(Wi) = DRRR | 8,67 | 1,33 | 0,40 | 0,45 | 0,378 | 0,056 |
| W4 | DEN = DDDD | 5.899,99 | 302,90 | 42,05 | 0,45 | 0,392 | 0,052 |

- **A emulação não explica a diferença de magnitude.**
  - Ela **reduz** os tempos: o Q1 desnormalizado cai de ~0,4 s para ~0,06 s, e o total do W1 de 7,0 s para 1,7 s.
  - O Q1 publicado (0,45 s) bate com a leitura **completa**.
  - Ref (junção serial) e U2 de Den não dependem de paginação: nada que a 1ª página mude chega perto da diferença de ~40–50×.
- **Conclusão:** a diferença de magnitude vem do ambiente e do custo por requisição no cliente deles, não da paginação.
- **Fig. 12:** não medida.

![Protocolo de Mozaffari](figures/fig_protocol_mozaffari_runtime.png)

## 6. Resultados principais

### Contrastes H1 — braço A

| mix | SchemaLens | vs | razão M | IC bootstrap 95 % | IC t (log, 5 rep.) | rep. favoráveis | piso A/A | H1 | A/B/E | nota |
|---|---|---|---|---|---|---|---|---|---|---|
| W1 | h1(Wi) | MZF = DDDD | 0,468 | [0,433; 0,497] | [0,402; 0,514] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W1 | h1(Wi) | REF = RRRR | 0,014 | [0,013; 0,015] | [0,013; 0,015] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W1 | h1(Wi) | DEN = DDDD | 0,468 | [0,433; 0,497] | [0,402; 0,514] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W1 | SL-única | MZF = DDDD | 0,456 | [0,438; 0,474] | [0,420; 0,486] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W1 | SL-única | REF = RRRR | 0,014 | [0,013; 0,014] | [0,013; 0,015] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W1 | SL-única | DEN = DDDD | 0,456 | [0,438; 0,474] | [0,420; 0,486] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W2 | h1(Wi) | MZF = DDDR | 0,468 | [0,454; 0,480] | [0,448; 0,491] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W2 | h1(Wi) | REF = RRRR | 0,014 | [0,013; 0,014] | [0,013; 0,015] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W2 | h1(Wi) | DEN = DDDD | 0,054 | [0,038; 0,075] | [0,050; 0,058] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W2 | SL-única | MZF = DDDR | 0,468 | [0,454; 0,480] | [0,448; 0,491] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W2 | SL-única | REF = RRRR | 0,014 | [0,013; 0,014] | [0,013; 0,015] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W2 | SL-única | DEN = DDDD | 0,054 | [0,038; 0,075] | [0,050; 0,058] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W3 | h1(Wi) | MZF = DDRR | 0,454 | [0,444; 0,465] | [0,446; 0,463] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W3 | h1(Wi) | REF = RRRR | 0,014 | [0,013; 0,014] | [0,013; 0,015] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W3 | h1(Wi) | DEN = DDDD | 0,008 | [0,005; 0,011] | [0,007; 0,008] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W3 | SL-única | MZF = DDRR | 0,454 | [0,444; 0,465] | [0,446; 0,463] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W3 | SL-única | REF = RRRR | 0,014 | [0,013; 0,014] | [0,013; 0,015] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W3 | SL-única | DEN = DDDD | 0,008 | [0,005; 0,011] | [0,007; 0,008] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W4 | h1(Wi) | MZF = DRRR | 0,457 | [0,444; 0,469] | [0,431; 0,487] | 5/5 | 18,7 % | COMPETITIVE | A_FASTER |  |
| W4 | h1(Wi) | REF = RRRR | 0,014 | [0,014; 0,015] | [0,013; 0,015] | 5/5 | 18,7 % | COMPETITIVE | A_FASTER |  |
| W4 | h1(Wi) | DEN = DDDD | 0,002 | [0,001; 0,003] | [0,002; 0,002] | 5/5 | 18,7 % | COMPETITIVE | A_FASTER |  |
| W4 | SL-única | MZF = DRRR | 0,457 | [0,444; 0,469] | [0,431; 0,487] | 5/5 | 18,7 % | COMPETITIVE | A_FASTER |  |
| W4 | SL-única | REF = RRRR | 0,014 | [0,014; 0,015] | [0,013; 0,015] | 5/5 | 18,7 % | COMPETITIVE | A_FASTER |  |
| W4 | SL-única | DEN = DDDD | 0,002 | [0,001; 0,003] | [0,002; 0,002] | 5/5 | 18,7 % | COMPETITIVE | A_FASTER |  |
| W5 | h1(Wi) | MZF = RRRR | 0,777 | [0,704; 0,857] | [0,362; 2,065] | 3/5 | 82,7 % | COMPETITIVE | TIE | indistinguível no nível de ruído (piso A/A 83 %) |
| W5 | h1(Wi) | REF = RRRR | 0,777 | [0,704; 0,857] | [0,362; 2,065] | 3/5 | 82,7 % | COMPETITIVE | TIE | indistinguível no nível de ruído (piso A/A 83 %) |
| W5 | h1(Wi) | DEN = DDDD | 0,000 | [0,000; 0,000] | [0,000; 0,000] | 5/5 | 82,7 % | COMPETITIVE | A_FASTER |  |
| W5 | SL-única | MZF = RRRR | 0,670 | [0,614; 0,733] | [0,277; 1,937] | 3/5 | 82,7 % | COMPETITIVE | TIE | indistinguível no nível de ruído (piso A/A 83 %) |
| W5 | SL-única | REF = RRRR | 0,670 | [0,614; 0,733] | [0,277; 1,937] | 3/5 | 82,7 % | COMPETITIVE | TIE | indistinguível no nível de ruído (piso A/A 83 %) |
| W5 | SL-única | DEN = DDDD | 0,000 | [0,000; 0,000] | [0,000; 0,000] | 5/5 | 82,7 % | COMPETITIVE | A_FASTER |  |

### Contrastes H1 — braço B

| mix | SchemaLens | vs | razão M | IC bootstrap 95 % | IC t (log, 5 rep.) | rep. favoráveis | piso A/A | H1 | A/B/E | nota |
|---|---|---|---|---|---|---|---|---|---|---|
| W1 | h1(Wi) | MZF = DDDD | 0,455 | [0,441; 0,469] | [0,438; 0,483] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W1 | h1(Wi) | REF = RRRR | 0,013 | [0,013; 0,014] | [0,013; 0,014] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W1 | h1(Wi) | DEN = DDDD | 0,455 | [0,441; 0,469] | [0,438; 0,483] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W1 | SL-única | MZF = DDDD | 0,455 | [0,447; 0,464] | [0,429; 0,510] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W1 | SL-única | REF = RRRR | 0,013 | [0,013; 0,014] | [0,013; 0,014] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W1 | SL-única | DEN = DDDD | 0,455 | [0,447; 0,464] | [0,429; 0,510] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W2 | h1(Wi) | MZF = DDDR | 0,450 | [0,440; 0,461] | [0,423; 0,506] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W2 | h1(Wi) | REF = RRRR | 0,013 | [0,013; 0,014] | [0,013; 0,014] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W2 | h1(Wi) | DEN = DDDD | 0,058 | [0,042; 0,079] | [0,056; 0,061] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W2 | SL-única | MZF = DDDR | 0,450 | [0,440; 0,461] | [0,423; 0,506] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W2 | SL-única | REF = RRRR | 0,013 | [0,013; 0,014] | [0,013; 0,014] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W2 | SL-única | DEN = DDDD | 0,058 | [0,042; 0,079] | [0,056; 0,061] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W3 | h1(Wi) | MZF = DDRR | 0,452 | [0,442; 0,462] | [0,423; 0,498] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W3 | h1(Wi) | REF = RRRR | 0,013 | [0,013; 0,014] | [0,013; 0,014] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W3 | h1(Wi) | DEN = DDDD | 0,008 | [0,006; 0,012] | [0,008; 0,009] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W3 | SL-única | MZF = DDRR | 0,452 | [0,442; 0,462] | [0,423; 0,498] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W3 | SL-única | REF = RRRR | 0,013 | [0,013; 0,014] | [0,013; 0,014] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W3 | SL-única | DEN = DDDD | 0,008 | [0,006; 0,012] | [0,008; 0,009] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W4 | h1(Wi) | MZF = DRRR | 0,453 | [0,446; 0,460] | [0,440; 0,478] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W4 | h1(Wi) | REF = RRRR | 0,014 | [0,014; 0,014] | [0,013; 0,015] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W4 | h1(Wi) | DEN = DDDD | 0,002 | [0,002; 0,003] | [0,002; 0,002] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W4 | SL-única | MZF = DRRR | 0,453 | [0,446; 0,460] | [0,440; 0,478] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W4 | SL-única | REF = RRRR | 0,014 | [0,014; 0,014] | [0,013; 0,015] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W4 | SL-única | DEN = DDDD | 0,002 | [0,002; 0,003] | [0,002; 0,002] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W5 | h1(Wi) | MZF = RRRR | 1,281 | [1,046; 1,573] | [0,430; 3,162] | 3/5 | 102,2 % | COMPETITIVE | TIE | indistinguível no nível de ruído (piso A/A 102 %) |
| W5 | h1(Wi) | REF = RRRR | 1,281 | [1,046; 1,573] | [0,430; 3,162] | 3/5 | 102,2 % | COMPETITIVE | TIE | indistinguível no nível de ruído (piso A/A 102 %) |
| W5 | h1(Wi) | DEN = DDDD | 0,000 | [0,000; 0,000] | [0,000; 0,000] | 5/5 | 102,2 % | COMPETITIVE | A_FASTER |  |
| W5 | SL-única | MZF = RRRR | 0,973 | [0,798; 1,194] | [0,443; 2,013] | 3/5 | 102,2 % | COMPETITIVE | TIE | indistinguível no nível de ruído (piso A/A 102 %) |
| W5 | SL-única | REF = RRRR | 0,973 | [0,798; 1,194] | [0,443; 2,013] | 3/5 | 102,2 % | COMPETITIVE | TIE | indistinguível no nível de ruído (piso A/A 102 %) |
| W5 | SL-única | DEN = DDDD | 0,000 | [0,000; 0,000] | [0,000; 0,000] | 5/5 | 102,2 % | COMPETITIVE | A_FASTER |  |

### Sensibilidade: métrica M sem Q1 — braço A

| mix | SchemaLens | vs | razão M | IC bootstrap 95 % | IC t (log, 5 rep.) | rep. favoráveis | piso A/A | H1 | A/B/E | nota |
|---|---|---|---|---|---|---|---|---|---|---|
| W1 | h1(Wi) | MZF = DDDD | 0,798 | [0,645; 0,912] | [0,481; 1,454] | 3/5 | 52,1 % | COMPETITIVE | TIE | indistinguível no nível de ruído (piso A/A 52 %) |
| W1 | h1(Wi) | REF = RRRR | 0,012 | [0,011; 0,012] | [0,010; 0,013] | 5/5 | 52,1 % | COMPETITIVE | A_FASTER |  |
| W1 | h1(Wi) | DEN = DDDD | 0,798 | [0,645; 0,912] | [0,481; 1,454] | 3/5 | 52,1 % | COMPETITIVE | TIE | indistinguível no nível de ruído (piso A/A 52 %) |
| W1 | SL-única | MZF = DDDD | 1,622 | [1,277; 1,985] | [1,275; 2,273] | 0/5 | 52,1 % | NOT_COMPETITIVE | B_FASTER |  |
| W1 | SL-única | REF = RRRR | 0,024 | [0,022; 0,027] | [0,019; 0,029] | 5/5 | 52,1 % | COMPETITIVE | A_FASTER |  |
| W1 | SL-única | DEN = DDDD | 1,622 | [1,277; 1,985] | [1,275; 2,273] | 0/5 | 52,1 % | NOT_COMPETITIVE | B_FASTER |  |
| W2 | h1(Wi) | MZF = DDDR | 0,734 | [0,680; 0,826] | [0,587; 0,936] | 5/5 | 28,0 % | COMPETITIVE | A_FASTER |  |
| W2 | h1(Wi) | REF = RRRR | 0,027 | [0,025; 0,030] | [0,022; 0,033] | 5/5 | 28,0 % | COMPETITIVE | A_FASTER |  |
| W2 | h1(Wi) | DEN = DDDD | 0,001 | [0,001; 0,001] | [0,001; 0,002] | 5/5 | 28,0 % | COMPETITIVE | A_FASTER |  |
| W2 | SL-única | MZF = DDDR | 0,734 | [0,680; 0,826] | [0,587; 0,936] | 5/5 | 28,0 % | COMPETITIVE | A_FASTER |  |
| W2 | SL-única | REF = RRRR | 0,027 | [0,025; 0,030] | [0,022; 0,033] | 5/5 | 28,0 % | COMPETITIVE | A_FASTER |  |
| W2 | SL-única | DEN = DDDD | 0,001 | [0,001; 0,001] | [0,001; 0,002] | 5/5 | 28,0 % | COMPETITIVE | A_FASTER |  |
| W3 | h1(Wi) | MZF = DDRR | 0,502 | [0,461; 0,552] | [0,429; 0,594] | 5/5 | 24,6 % | COMPETITIVE | A_FASTER |  |
| W3 | h1(Wi) | REF = RRRR | 0,032 | [0,030; 0,035] | [0,025; 0,040] | 5/5 | 24,6 % | COMPETITIVE | A_FASTER |  |
| W3 | h1(Wi) | DEN = DDDD | 0,000 | [0,000; 0,000] | [0,000; 0,000] | 5/5 | 24,6 % | COMPETITIVE | A_FASTER |  |
| W3 | SL-única | MZF = DDRR | 0,502 | [0,461; 0,552] | [0,429; 0,594] | 5/5 | 24,6 % | COMPETITIVE | A_FASTER |  |
| W3 | SL-única | REF = RRRR | 0,032 | [0,030; 0,035] | [0,025; 0,040] | 5/5 | 24,6 % | COMPETITIVE | A_FASTER |  |
| W3 | SL-única | DEN = DDDD | 0,000 | [0,000; 0,000] | [0,000; 0,000] | 5/5 | 24,6 % | COMPETITIVE | A_FASTER |  |
| W4 | h1(Wi) | MZF = DRRR | 0,323 | [0,308; 0,340] | [0,228; 0,514] | 5/5 | 19,3 % | COMPETITIVE | A_FASTER |  |
| W4 | h1(Wi) | REF = RRRR | 0,054 | [0,052; 0,058] | [0,038; 0,075] | 5/5 | 19,3 % | COMPETITIVE | A_FASTER |  |
| W4 | h1(Wi) | DEN = DDDD | 0,000 | [0,000; 0,000] | [0,000; 0,000] | 5/5 | 19,3 % | COMPETITIVE | A_FASTER |  |
| W4 | SL-única | MZF = DRRR | 0,323 | [0,308; 0,340] | [0,228; 0,514] | 5/5 | 19,3 % | COMPETITIVE | A_FASTER |  |
| W4 | SL-única | REF = RRRR | 0,054 | [0,052; 0,058] | [0,038; 0,075] | 5/5 | 19,3 % | COMPETITIVE | A_FASTER |  |
| W4 | SL-única | DEN = DDDD | 0,000 | [0,000; 0,000] | [0,000; 0,000] | 5/5 | 19,3 % | COMPETITIVE | A_FASTER |  |

### Sensibilidade: métrica M sem Q1 — braço B

| mix | SchemaLens | vs | razão M | IC bootstrap 95 % | IC t (log, 5 rep.) | rep. favoráveis | piso A/A | H1 | A/B/E | nota |
|---|---|---|---|---|---|---|---|---|---|---|
| W1 | h1(Wi) | MZF = DDDD | 1,044 | [0,820; 1,237] | [0,570; 1,977] | 2/5 | 68,6 % | COMPETITIVE | TIE | indistinguível no nível de ruído (piso A/A 69 %) |
| W1 | h1(Wi) | REF = RRRR | 0,013 | [0,013; 0,014] | [0,010; 0,017] | 5/5 | 68,6 % | COMPETITIVE | A_FASTER |  |
| W1 | h1(Wi) | DEN = DDDD | 1,044 | [0,820; 1,237] | [0,570; 1,977] | 2/5 | 68,6 % | COMPETITIVE | TIE | indistinguível no nível de ruído (piso A/A 69 %) |
| W1 | SL-única | MZF = DDDD | 1,847 | [1,367; 2,394] | [1,166; 3,106] | 0/5 | 68,6 % | NOT_COMPETITIVE | B_FASTER |  |
| W1 | SL-única | REF = RRRR | 0,024 | [0,020; 0,028] | [0,019; 0,028] | 5/5 | 68,6 % | COMPETITIVE | A_FASTER |  |
| W1 | SL-única | DEN = DDDD | 1,847 | [1,367; 2,394] | [1,166; 3,106] | 0/5 | 68,6 % | NOT_COMPETITIVE | B_FASTER |  |
| W2 | h1(Wi) | MZF = DDDR | 0,691 | [0,584; 0,818] | [0,519; 0,947] | 5/5 | 52,8 % | COMPETITIVE | TIE | indistinguível no nível de ruído (piso A/A 53 %) |
| W2 | h1(Wi) | REF = RRRR | 0,027 | [0,024; 0,031] | [0,023; 0,032] | 5/5 | 52,8 % | COMPETITIVE | A_FASTER |  |
| W2 | h1(Wi) | DEN = DDDD | 0,001 | [0,001; 0,001] | [0,001; 0,002] | 5/5 | 52,8 % | COMPETITIVE | A_FASTER |  |
| W2 | SL-única | MZF = DDDR | 0,691 | [0,584; 0,818] | [0,519; 0,947] | 5/5 | 52,8 % | COMPETITIVE | TIE | indistinguível no nível de ruído (piso A/A 53 %) |
| W2 | SL-única | REF = RRRR | 0,027 | [0,024; 0,031] | [0,023; 0,032] | 5/5 | 52,8 % | COMPETITIVE | A_FASTER |  |
| W2 | SL-única | DEN = DDDD | 0,001 | [0,001; 0,001] | [0,001; 0,002] | 5/5 | 52,8 % | COMPETITIVE | A_FASTER |  |
| W3 | h1(Wi) | MZF = DDRR | 0,461 | [0,414; 0,518] | [0,278; 0,810] | 5/5 | 43,1 % | COMPETITIVE | A_FASTER |  |
| W3 | h1(Wi) | REF = RRRR | 0,034 | [0,031; 0,039] | [0,028; 0,041] | 5/5 | 43,1 % | COMPETITIVE | A_FASTER |  |
| W3 | h1(Wi) | DEN = DDDD | 0,000 | [0,000; 0,000] | [0,000; 0,000] | 5/5 | 43,1 % | COMPETITIVE | A_FASTER |  |
| W3 | SL-única | MZF = DDRR | 0,461 | [0,414; 0,518] | [0,278; 0,810] | 5/5 | 43,1 % | COMPETITIVE | A_FASTER |  |
| W3 | SL-única | REF = RRRR | 0,034 | [0,031; 0,039] | [0,028; 0,041] | 5/5 | 43,1 % | COMPETITIVE | A_FASTER |  |
| W3 | SL-única | DEN = DDDD | 0,000 | [0,000; 0,000] | [0,000; 0,000] | 5/5 | 43,1 % | COMPETITIVE | A_FASTER |  |
| W4 | h1(Wi) | MZF = DRRR | 0,361 | [0,339; 0,389] | [0,274; 0,471] | 5/5 | 35,0 % | COMPETITIVE | A_FASTER |  |
| W4 | h1(Wi) | REF = RRRR | 0,062 | [0,058; 0,067] | [0,044; 0,083] | 5/5 | 35,0 % | COMPETITIVE | A_FASTER |  |
| W4 | h1(Wi) | DEN = DDDD | 0,000 | [0,000; 0,000] | [0,000; 0,000] | 5/5 | 35,0 % | COMPETITIVE | A_FASTER |  |
| W4 | SL-única | MZF = DRRR | 0,361 | [0,339; 0,389] | [0,274; 0,471] | 5/5 | 35,0 % | COMPETITIVE | A_FASTER |  |
| W4 | SL-única | REF = RRRR | 0,062 | [0,058; 0,067] | [0,044; 0,083] | 5/5 | 35,0 % | COMPETITIVE | A_FASTER |  |
| W4 | SL-única | DEN = DDDD | 0,000 | [0,000; 0,000] | [0,000; 0,000] | 5/5 | 35,0 % | COMPETITIVE | A_FASTER |  |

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

| mix | implantação | Q1 | Q2 | Q3 | Q4 | U1 | U2 |
|---|---|---|---|---|---|---|---|
| W1 | h1(Wi) = SL h1(W1) | 329,16 | 0,42 | 0,46 | 0,53 | 0,51 (f=0) | n/m (f=0) |
| W1 | MZF(Wi) = DDDD | 704,70 | 0,54 | 0,54 | 0,67 | 1,99 (f=0) | 14.779,68 (f=0) |
| W1 | REF = RRRR | 23.035,60 | 32,98 | 34,05 | 50,10 | 0,47 (f=0) | 0,49 (f=0) |
| W2 | h1(Wi) = SL h1(W2–W4)=SL-única | 317,86 | 0,31 | 1,25 | 1,23 | 0,33 | 0,25 |
| W2 | MZF(Wi) = DDDR | 683,86 | 0,42 | 0,41 | 1,40 | 2,26 | 2,03 |
| W2 | REF = RRRR | 23.035,60 | 32,98 | 34,05 | 50,10 | 0,47 | 0,49 |
| W2 | DEN = DDDD | 704,70 | 0,54 | 0,54 | 0,67 | 1,99 | 14.779,68 |
| W3 | h1(Wi) = SL h1(W2–W4)=SL-única | 317,86 | 0,31 | 1,25 | 1,23 | 0,33 | 0,25 |
| W3 | MZF(Wi) = DDRR | 701,50 | 0,50 | 1,24 | 1,56 | 2,66 | 0,32 |
| W3 | REF = RRRR | 23.035,60 | 32,98 | 34,05 | 50,10 | 0,47 | 0,49 |
| W3 | DEN = DDDD | 704,70 | 0,54 | 0,54 | 0,67 | 1,99 | 14.779,68 |
| W4 | h1(Wi) = SL h1(W2–W4)=SL-única | 317,86 | 0,31 | 1,25 | 1,23 | 0,33 | 0,25 |
| W4 | MZF(Wi) = DRRR | 683,15 | 1,97 | 1,60 | 1,48 | 1,67 | 0,45 |
| W4 | REF = RRRR | 23.035,60 | 32,98 | 34,05 | 50,10 | 0,47 | 0,49 |
| W4 | DEN = DDDD | 704,70 | 0,54 | 0,54 | 0,67 | 1,99 | 14.779,68 |
| W5 | h1(Wi) = SL h1(W5) | n/m (f=0) | n/m (f=0) | n/m (f=0) | n/m (f=0) | 0,37 | 0,37 |
| W5 | MZF(Wi) = RRRR | 23.035,60 (f=0) | 32,98 (f=0) | 34,05 (f=0) | 50,10 (f=0) | 0,47 | 0,49 |
| W5 | DEN = DDDD | 704,70 (f=0) | 0,54 (f=0) | 0,54 (f=0) | 0,67 (f=0) | 1,99 | 14.779,68 |

### Média e p95 ponderados (braço A)

| mix | implantação | média ponderada (ms) | p95 ponderado (ms) |
|---|---|---|---|
| W1 | SL h1(W1) | 59,64 | 153,95 |
| W1 | SL h1(W2–W4)=SL-única | 58,01 | 137,14 |
| W1 | DDDD | 127,33 | 291,44 |
| W1 | RRRR | 4.179,53 | 9.904,68 |
| W2 | SL h1(W2–W4)=SL-única | 45,21 | 106,82 |
| W2 | DDDR | 96,71 | 221,87 |
| W2 | RRRR | 3.251,53 | 7.705,48 |
| W2 | DDDD | 838,33 | 2.006,60 |
| W3 | SL h1(W2–W4)=SL-única | 38,64 | 91,46 |
| W3 | DDRR | 85,17 | 201,68 |
| W3 | RRRR | 2.779,89 | 6.591,20 |
| W3 | DDDD | 4.962,42 | 11.938,80 |
| W4 | SL h1(W2–W4)=SL-única | 9,93 | 23,36 |
| W4 | DRRR | 21,71 | 49,95 |
| W4 | RRRR | 698,30 | 1.654,51 |
| W4 | DDDD | 4.899,47 | 11.794,26 |
| W5 | SL h1(W5) | 0,37 | 0,61 |
| W5 | SL h1(W2–W4)=SL-única | 0,32 | 0,59 |
| W5 | RRRR | 0,47 | 1,32 |
| W5 | DDDD | 2.957,53 | 7.120,29 |

### Regret (braço A)

| mix | implantação | papel | rank | regret | I_best (empate c/ melhor) | I_near (≤ 5 %) | M (ms) |
|---|---|---|---|---|---|---|---|
| W1 | SL h1(W1) | h1 | 2/18 | 2,8 % | sim | sim | 59,64 |
| W1 | SL h1(W2–W4)=SL-única | SL_unica | 1/18 | 0,0 % | sim | sim | 58,01 |
| W1 | DDDD | MZF;DEN | 8/18 | 119,5 % | não | não | 127,33 |
| W1 | RRRR | REF | 17/18 | 7.105,3 % | não | não | 4.179,53 |
| W2 | SL h1(W2–W4)=SL-única | h1;SL_unica | 1/17 | 0,0 % | sim | sim | 45,21 |
| W2 | DDDD | DEN | 9/17 | 1.754,2 % | não | não | 838,33 |
| W2 | DDDR | MZF | 2/17 | 113,9 % | não | não | 96,71 |
| W2 | RRRR | REF | 12/17 | 7.091,6 % | não | não | 3.251,53 |
| W3 | SL h1(W2–W4)=SL-única | h1;SL_unica | 1/17 | 0,0 % | sim | sim | 38,64 |
| W3 | DDDD | DEN | 13/17 | 12.742,5 % | não | não | 4.962,42 |
| W3 | DDRR | MZF | 4/17 | 120,4 % | não | não | 85,17 |
| W3 | RRRR | REF | 8/17 | 7.094,2 % | não | não | 2.779,89 |
| W4 | SL h1(W2–W4)=SL-única | h1;SL_unica | 1/17 | 0,0 % | sim | sim | 9,93 |
| W4 | DDDD | DEN | 13/17 | 49.244,3 % | não | não | 4.899,47 |
| W4 | DRRR | MZF | 2/17 | 118,7 % | não | não | 21,71 |
| W4 | RRRR | REF | 8/17 | 6.932,8 % | não | não | 698,30 |
| W5 | SL h1(W2–W4)=SL-única | SL_unica | 1/18 | 0,0 % | sim | sim | 0,32 |
| W5 | SL h1(W5) | h1 | 2/18 | 16,1 % | sim | não | 0,37 |
| W5 | DDDD | DEN | 18/18 | 934.111,7 % | não | não | 2.957,53 |
| W5 | RRRR | MZF;REF | 3/18 | 49,3 % | sim | não | 0,47 |

### Custo Def. 5 de Mozaffari × latência medida

| mix | τ Kendall (custo Def. 5 × latência medida, 16 cfg.) | escolha deles | rank medido da escolha | melhor medido |
|---|---|---|---|---|
| W1 | 0,533 | DDDD | 6/16 | DDDR |
| W2 | 0,767 | DDDR | 1/16 | DDDR |
| W3 | 0,767 | DDRR | 3/16 | DRRR |
| W4 | 0,817 | DRRR | 1/16 | DRRR |
| W5 | 0,733 | RRRR | 1/16 | RRRR |

### Pareto (leitura, escrita, armazenamento)

| mix | implantação | papel | leitura (ms) | escrita (ms) | armaz. (MB/réplica) | Pareto |
|---|---|---|---|---|---|---|
| W1 | SL h1(W1) | h1 | 59,64 | 0,00 | 187,2 | não |
| W1 | SL h1(W2–W4)=SL-única | SL_unica | 58,01 | 0,00 | 185,6 | sim |
| W1 | DDDD | MZF;DEN | 127,33 | 0,00 | 145,9 | não |
| W1 | RRRR | REF | 4.179,53 | 0,00 | 71,9 | não |
| W2 | SL h1(W2–W4)=SL-única | h1;SL_unica | 45,15 | 0,06 | 185,6 | sim |
| W2 | DDDD | DEN | 99,05 | 739,28 | 145,9 | não |
| W2 | DDDR | MZF | 96,27 | 0,44 | 131,7 | sim |
| W2 | RRRR | REF | 3.251,44 | 0,09 | 71,9 | sim |
| W3 | SL h1(W2–W4)=SL-única | h1;SL_unica | 38,50 | 0,14 | 185,6 | sim |
| W3 | DDDD | DEN | 84,79 | 4.877,63 | 145,9 | não |
| W3 | DDRR | MZF | 84,61 | 0,56 | 132,9 | não |
| W3 | RRRR | REF | 2.779,65 | 0,24 | 71,9 | sim |
| W4 | SL h1(W2–W4)=SL-única | h1;SL_unica | 9,69 | 0,24 | 185,6 | sim |
| W4 | DDDD | DEN | 21,24 | 4.878,23 | 145,9 | não |
| W4 | DRRR | MZF | 20,78 | 0,93 | 132,9 | sim |
| W4 | RRRR | REF | 697,92 | 0,38 | 71,9 | sim |
| W5 | SL h1(W2–W4)=SL-única | SL_unica | 0,00 | 0,32 | 185,6 | sim |
| W5 | SL h1(W5) | h1 | 0,00 | 0,37 | 164,2 | sim |
| W5 | DDDD | DEN | 0,00 | 2.957,53 | 145,9 | não |
| W5 | RRRR | MZF;REF | 0,00 | 0,47 | 71,9 | sim |

## 7. Escala, robustez, armazenamento e ablação C6-R

**Escala (revisão, `step09_scale/`):**
- **Esquema de Mozaffari para SF > 1:** com o TUML publicado (`Works`/`Manages` `durable`/`single`), as cópias são chaveadas
  (dept_no, emp_no), e os intervalos repetidos do escalonamento horizontal se sobrescrevem (achado do Step 01).
  - O próprio modelo deles representa intervalos repetidos com `freq=intermittent`. O notebook deles, sem modificação, põe então
    `<Rel>_StartTime` na chave de clustering.
  - Única alteração: essa marca numa cópia do TUML (`step09_scale/TUML_intermittent.json`).
- **Escolhas por SF**, sem latência: modelo de custo deles com o TI medido por SF, e Stage 7/8 V3 do SchemaLens com as estatísticas do
  SF. O adaptador congelado não foi alterado; só o estado em memória foi trocado.

| SF | mix | MZF (TUML publicado) | MZF (TUML intermittent) | h1 SchemaLens (Stage 7/8 no SF) | h1 muda? |
|---|---|---|---|---|---|
| SF1 | W1 | DDDD | DDDD | 35986e6040 | não |
| SF1 | W2 | DDDR | DDDR | 5deb421c87 | não |
| SF1 | W3 | DDRR | DDRR | 5deb421c87 | não |
| SF1 | W4 | DRRR | DRRR | 5deb421c87 | não |
| SF1 | W5 | RRRR | RRRR | d0792827c3 | não |
| SF2_H | W1 | DDDD | DDDD | 35986e6040 | não |
| SF2_H | W2 | DDDR | DDDR | 5deb421c87 | não |
| SF2_H | W3 | DDRR | DDRR | 5deb421c87 | não |
| SF2_H | W4 | DRRR | DRRR | 5deb421c87 | não |
| SF2_H | W5 | RRRR | RRRR | d0792827c3 | não |
| SF4_H | W1 | DDDD | DDDD | 35986e6040 | não |
| SF4_H | W2 | DDDR | DDDR | 5deb421c87 | não |
| SF4_H | W3 | DDRR | DDRR | 5deb421c87 | não |
| SF4_H | W4 | DRRR | DRRR | 5deb421c87 | não |
| SF4_H | W5 | RRRR | RRRR | d0792827c3 | não |

- **Nenhuma escolha muda até SF4**, nos dois métodos.
  - Pelo modelo de custo deles, a primeira mudança é W4: DRRR → DDRR a partir do SF6 (`step05_mozaffari_space/MZF_BY_SCALE.csv`).
  - O artigo afirma W3 com 3 de 4 direções desnormalizadas no SF4. Isso **não se reproduz** com as funções de custo publicadas.
  - A Fig. 12 e a Tabela IV com SF10 continuam **NOT_MEASURED**: SF6+ e SF10_V não cabem no disco pelo preflight do Step 01.

**Medição em escala** (braço A, protocolo SchemaLens; conjunto medido pré-registrado; DDL `intermittent` de Mozaffari):

| SF | mix | vs | razão M | IC bootstrap 95 % | rep. favoráveis | piso A/A | H1 | A/B/E | nota |
|---|---|---|---|---|---|---|---|---|---|
| SF2_H | W1 | MZF = DDDD | 0,329 | [0,320; 0,341] | 5/5 | 4,1 % | COMPETITIVE | A_FASTER |  |
| SF2_H | W2 | MZF = DDDR | 0,327 | [0,322; 0,334] | 5/5 | 5,1 % | COMPETITIVE | A_FASTER |  |
| SF2_H | W3 | MZF = DDRR | 0,326 | [0,318; 0,339] | 5/5 | 6,1 % | COMPETITIVE | A_FASTER |  |
| SF2_H | W4 | MZF = DRRR | 0,328 | [0,322; 0,337] | 5/5 | 6,2 % | COMPETITIVE | A_FASTER |  |
| SF2_H | W5 | MZF = RRRR | 1,047 | [0,916; 1,217] | 2/5 | 152,3 % | COMPETITIVE | TIE | indistinguível no nível de ruído (piso A/A 152 %) |
| SF4_H | W1 | MZF = DDDD | 0,229 | [0,220; 0,242] | 5/5 | 6,2 % | COMPETITIVE | A_FASTER |  |
| SF4_H | W2 | MZF = DDDR | 0,232 | [0,224; 0,242] | 5/5 | 6,2 % | COMPETITIVE | A_FASTER |  |
| SF4_H | W3 | MZF = DDRR | 0,225 | [0,217; 0,234] | 5/5 | 6,2 % | COMPETITIVE | A_FASTER |  |
| SF4_H | W4 | MZF = DRRR | 0,230 | [0,225; 0,237] | 5/5 | 6,2 % | COMPETITIVE | A_FASTER |  |
| SF4_H | W5 | MZF = RRRR | 0,918 | [0,871; 0,966] | 3/5 | 37,0 % | COMPETITIVE | TIE |  |

**Sensibilidade sem Q1 em escala** (métrica M_sem_Q1, mesmas regras):

| SF | mix | vs | razão M_sem_Q1 | IC bootstrap 95 % | rep. favoráveis | piso A/A | H1 | A/B/E | nota |
|---|---|---|---|---|---|---|---|---|---|
| SF2_H | W1 | MZF = DDDD | 0,667 | [0,633; 0,704] | 5/5 | 62,1 % | COMPETITIVE | TIE | indistinguível no nível de ruído (piso A/A 62 %) |
| SF2_H | W2 | MZF = DDDR | 0,593 | [0,513; 0,703] | 5/5 | 51,6 % | COMPETITIVE | A_FASTER |  |
| SF2_H | W3 | MZF = DDRR | 0,458 | [0,412; 0,514] | 5/5 | 46,0 % | COMPETITIVE | A_FASTER |  |
| SF2_H | W4 | MZF = DRRR | 0,286 | [0,259; 0,313] | 5/5 | 22,2 % | COMPETITIVE | A_FASTER |  |
| SF4_H | W1 | MZF = DDDD | 0,518 | [0,491; 0,546] | 5/5 | 26,3 % | COMPETITIVE | A_FASTER |  |
| SF4_H | W2 | MZF = DDDR | 0,725 | [0,700; 0,752] | 4/5 | 19,9 % | COMPETITIVE | A_FASTER |  |
| SF4_H | W3 | MZF = DDRR | 0,519 | [0,504; 0,534] | 5/5 | 25,4 % | COMPETITIVE | A_FASTER |  |
| SF4_H | W4 | MZF = DRRR | 0,246 | [0,237; 0,256] | 5/5 | 21,3 % | COMPETITIVE | A_FASTER |  |

- **Tentativas invalidadas em escala** (regra pré-registrada: refazer uma vez; os dados brutos das tentativas inválidas estão preservados e fora da análise):
  - A_SF4_H `rep1_attempt1`: pausa de GC de 53,8 s em `sl_scales_tsdb_rf3_n3`; os outros nós o viram fora de UN. Operação travada: `MZF_RRDR` Q4 (warmup), 56,1 s, resultado correto. A mesma operação nas tentativas válidas: máx. 3,0 s em 600 execuções.
  - A_SF4_H `rep2_attempt1`: pausa de GC de 52,9 s em `sl_scales_tsdb_rf3_n3`; os outros nós o viram fora de UN. Operação travada: `MZF_RRDR` Q4 (warmup), 55,4 s, resultado correto. A mesma operação nas tentativas válidas: máx. 3,0 s em 600 execuções.
  - As duas invalidações ocorreram no mesmo nó e na mesma operação: Q4 por referência numa implantação de Mozaffari cuja tabela `Departments` guarda os conjuntos de referências (`dept_w1m1`, até ~340 mil elementos por departamento no SF4). Interpretação provável: pressão de heap (2 GB) ao ler essas partições largas. É um custo de escala do armazenamento em conjuntos aninhados, não um defeito do SchemaLens; não afeta o h1, que não usa conjuntos aninhados.

**Robustez (s por 100 operações, braço R):**

| esquema | 0 % | 10 % | 20 % | 30 % | 40 % | 50 % | 60 % | 70 % | 80 % | 90 % | 100 % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| MZF(W1) | 205,99 | 172,43 | 153,00 | 119,97 | 116,09 | 100,99 | 75,07 | 69,23 | 46,62 | 23,65 | 8,69 |
| MZF(W2) | 0,17 | 1,07 | 1,66 | 2,31 | 3,18 | 4,04 | 5,76 | 6,66 | 7,23 | 6,60 | 8,83 |
| MZF(W3) | 0,14 | 1,02 | 1,65 | 2,27 | 3,18 | 4,18 | 5,65 | 6,62 | 7,19 | 6,69 | 8,87 |
| MZF(W4) | 0,10 | 1,05 | 1,60 | 2,29 | 3,22 | 4,08 | 5,75 | 6,52 | 7,20 | 6,78 | 8,68 |
| MZF(W5) | 0,03 | 19,76 | 31,25 | 44,60 | 61,25 | 78,29 | 112,65 | 128,95 | 142,80 | 131,15 | 174,85 |
| SL-mix W1 | n/m | n/m | n/m | n/m | n/m | n/m | n/m | n/m | n/m | n/m | 5,60 |
| SL-mix W5 | 0,02 | n/m | n/m | n/m | n/m | n/m | n/m | n/m | n/m | n/m | n/m |
| SL-unica (= h1 W2-W4) | 0,03 | 0,65 | 1,03 | 1,46 | 2,03 | 2,55 | 3,62 | 4,11 | 4,61 | 4,30 | 5,69 |

![Robustez](figures/fig_robustness.png)

**Armazenamento (forma a / b):**

| mix | implantação | Tabela IV (MB) | forma (a), RF1 (MB) | forma (b), RF1 (MB) | forma (b), braço A por réplica (MB) |
|---|---|---|---|---|---|
| W1 | MZF(W1) | 364 | 147,1 | 147,1 | 145,9 |
| W1 | SL h1(W1) | — | 141,2 | 185,7 | 187,2 |
| W2 | MZF(W2) | 343 | 131,7 | 131,7 | 131,7 |
| W2 | SL h1(W2) | — | 141,6 | 186,1 | 185,6 |
| W3 | MZF(W3) | 310 | 133,0 | 133,0 | 132,9 |
| W3 | SL h1(W3) | — | 141,6 | 186,1 | 185,6 |
| W4 | MZF(W4) | 267 | 132,9 | 132,9 | 132,9 |
| W4 | SL h1(W4) | — | 141,6 | 186,1 | 185,6 |
| W5 | MZF(W5) | 232 | 71,9 | 71,9 | 71,9 |
| W5 | SL h1(W5) | — | 120,0 | 164,4 | 164,2 |

**Ablação C6-R** (SF1, braço A; fora do critério H1):

| mix | implantação | rank (4) | regret | M (ms) |
|---|---|---|---|---|
| W1 | SL 0042ba907d | 3 | 5,1 % | 68,30 |
| W1 | SL 40c81f7198 | 1 | 0,0 % | 64,97 |
| W1 | SL h1(W2–W4)=SL-única | 4 | 5,3 % | 68,41 |
| W1 | SL 9da8d09b4b | 2 | 3,4 % | 67,16 |
| W2 | SL 0042ba907d | 4 | 1.338,7 % | 728,79 |
| W2 | SL 40c81f7198 | 1 | 0,0 % | 50,66 |
| W2 | SL h1(W2–W4)=SL-única | 2 | 5,2 % | 53,29 |
| W2 | SL 9da8d09b4b | 3 | 1.281,0 % | 699,55 |
| W3 | SL 0042ba907d | 4 | 10.204,7 % | 4.503,87 |
| W3 | SL 40c81f7198 | 1 | 0,0 % | 43,71 |
| W3 | SL h1(W2–W4)=SL-única | 2 | 4,1 % | 45,52 |
| W3 | SL 9da8d09b4b | 3 | 9.775,4 % | 4.316,22 |
| W4 | SL 0042ba907d | 4 | 38.904,7 % | 4.470,17 |
| W4 | SL 40c81f7198 | 1 | 0,0 % | 11,46 |
| W4 | SL h1(W2–W4)=SL-única | 2 | 1,6 % | 11,64 |
| W4 | SL 9da8d09b4b | 3 | 37.271,7 % | 4.283,01 |
| W5 | SL 0042ba907d | 4 | 1.003.713,2 % | 2.702,62 |
| W5 | SL 40c81f7198 | 2 | 86,9 % | 0,50 |
| W5 | SL h1(W2–W4)=SL-única | 1 | 0,0 % | 0,27 |
| W5 | SL 9da8d09b4b | 3 | 961.628,1 % | 2.589,31 |

**Controle de versão (B/A):**

| mix | n implantações | mediana B/A | mín | máx | τ Kendall A×B (16 cfg.) |
|---|---|---|---|---|---|
| W1 | 25 | 0,959 | 0,915 | 1,093 | 0,617 |
| W2 | 23 | 0,960 | 0,881 | 1,070 | 0,733 |
| W3 | 23 | 0,964 | 0,873 | 1,067 | 0,817 |
| W4 | 23 | 0,963 | 0,872 | 1,067 | 0,800 |
| W5 | 25 | 0,956 | 0,708 | 1,648 | 0,767 |

## 8. Mecanismos

| bloco | implantação | op | média (ms) | p50 (ms) | p95 (ms) | linhas | requisições CQL |
|---|---|---|---|---|---|---|---|
| A_SF1 | RRRR | Q1 | 23.035,60 | 13.354,10 | 54.676,24 | 37.750 | 37.751,3 |
| A_SF1 | DDDD | Q1 | 704,70 | 400,11 | 1.614,79 | 36.845 | 1,0 |
| A_SF1 | SL h1(W2–W4)=SL-única | Q1 | 317,86 | 191,64 | 755,11 | 36.845 | 1,0 |
| A_SF1 | DDDD | U2 | 14.779,68 | 8.363,02 | 35.588,18 | — | 37.756,0 |
| A_SF1 | RRRR | U2 | 0,49 | 0,25 | 2,04 | — | 1,0 |
| A_SF1 | SL h1(W2–W4)=SL-única | U2 | 0,25 | 0,19 | 0,59 | — | 1,0 |
| C6R_SF1 | SL 9da8d09b4b | U2 | 12.943,86 | 7.233,03 | 31.741,03 | — | 37.756,0 |
| A_SF1 | DDDD | U1 | 1,99 | 1,79 | 3,31 | — | 3,3 |
| A_SF1 | SL h1(W2–W4)=SL-única | U1 | 0,33 | 0,25 | 0,59 | — | 1,0 |
| A_SF1 | RRRR | Q4 | 50,10 | 56,88 | 85,35 | 1 | 2,1 |
| A_SF1 | SL h1(W2–W4)=SL-única | Q4 | 1,23 | 1,34 | 2,09 | 1 | 2,1 |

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
Executadas em 2026-12-04T03:01Z, após o fim do A_SF4_H:

- `./reproduce.sh test`: 41 passed in 7.14s
- `./reproduce.sh verify`: 4 freezes True; código idêntico ao atestado: True; **RELOCATION CHECK FAILED**, também no commit de partida c6a2c32 (ver `step08_publication/review/RELOCATION_CHECK_AT_START_COMMIT.txt`), portanto anterior à campanha
- `run04_v2.py verify`: 6/6 variantes True
- pytest por step:
  - step00_contract/tests: 11 passed in 0.11s
  - step01_dataset/tests: 10 passed in 0.01s
  - step02_workload_oracle/tests: 12 passed in 26.48s
  - step03_schemalens_stages1_6/tests: 9 passed in 0.09s
  - step04_prebenchmark_v3/tests: 7 passed in 1.67s
  - step05_mozaffari_space/tests: 3 passed in 0.01s
  - step06_measurement/tests: 5 passed in 0.02s
  - step07_analysis/tests: 5 passed in 0.04s
  - step08_publication/tests: 3 passed in 0.01s
  - step09_scale/tests: 3 passed in 0.01s

```
