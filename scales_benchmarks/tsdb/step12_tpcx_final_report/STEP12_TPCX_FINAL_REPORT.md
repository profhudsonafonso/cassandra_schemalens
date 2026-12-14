# STEP 12 — Relatório final do TPCx-IoT (universo completo em S2 e S3)

> **Relatório final do TPCx. Pendente: TSBS (S2 em A, S3 em C); a consolidação final será feita pela máquina A.**

Montado na máquina B em 2026-12-06. A análise é offline. As fontes são as campanhas Step 12 de B (S2) e D (S3) e as
campanhas Step 10 reusadas. Nada foi commitado nem enviado ao GitHub, e os artefatos dos Steps 1–11 não foram alterados.

## Protocolo e desvios

`protocol_version=TPCX-DL-1.1` · `cohort_scope=NA` · `deviation_ids=D1;D2*;D4;D5;D6;D7;D11;D12;D13` · freeze
`PROTOCOL_TPCX_DL_1_1_FREEZE.json`, hash canônico `2c1b35885eb7…5b28c01b5d`. É o mesmo freeze em B e em D: o hash foi
verificado nas duas máquinas e está gravado nos dois `CAMPAIGN_STATE.json`.

| ID | Mudança em relação ao protocolo exaustivo do Step 7 | Natureza |
|---|---|---|
| D1 | Deadline lógico de 10 s por leitura, com censura; métricas QCR, TR e CML (média de min(t, T)) | protocolo |
| D2* | Universo completo (9 viáveis + referência + 2 réplicas A/A). Substitui o subconjunto do D2 do Step 10 | escopo |
| D4 | Compactação e flush da keyspace medida permitidos e registrados | admissão |
| D5 | Outbox do cliente gravado em lotes, com mutações idênticas | cliente |
| D6 | Semente restaurada de snapshot, com hash | preparação |
| D7 | DROP das keyspaces das execuções novas depois da auditoria | ambiente |
| D11 | S2 na máquina B e S3 na máquina D (réplicas de A) | ambiente |
| D12 | Inferência no nível da repetição | análise |
| D13 | Reuso das variantes do Step 10 (mesma máquina, escala e protocolo), com 2 âncoras medidas de novo (R7) | reuso |

As justificativas estão em `PROTOCOL_DEVIATIONS.md` (nesta pasta), em
`step12_tpcx_S2_full_hostB/PROTOCOL_DEVIATIONS.md` e em `inputs/hostD/step12_tpcx_S3_full_hostD/PROTOCOL_DEVIATIONS.md`.
Toda tabela traz `protocol_version`, `machine_id`, `cohort_scope`, `deviation_ids` e `source_campaign`.

**Comparabilidade.** S0/S1 vêm do Step 7: máquina A, latência média sem deadline, empate pelo piso A/A. S2/S3 vêm do
TPCX-DL-1.1: CML com deadline e empate por repetição. Os números não são diretamente comparáveis entre os dois
protocolos. Os indicadores Booleanos (Ibest, Inear, empate) são comparáveis em sentido, não em magnitude.

**Fontes e verificação.**
- **S2:** `step12_tpcx_S2_full_hostB/` e `step10_tpcx_S2_hostB/`.
- **S3:** pacote de D `step12_tpcx_S3_full_hostD_results.tar` (sha256 `9a02167b…2f3fad`, SHA256SUMS interno OK), copiado
  para `inputs/hostD/`. Como a rota D→B não funciona (chave de host), B buscou o pacote em D pela rota B→D.
- **Step 10 S3:** dados brutos de D (`inputs/hostD_step10_S3/`, sha256 igual ao dos arquivos em D).

As duas células foram **recalculadas de forma independente** por `harness/final_tpcx.py`, com as funções da análise S2.
O resultado do S3 coincide com o relatório de D (`STEP12_TPCX_S3_REPORT.md`) em todos os indicadores. Há uma única
diferença: a tolerância de escrita é 3,07% aqui (regra do Step 8: desvio-padrão populacional e P95 por posto mais
próximo sobre as 9 viáveis) contra 3,22% em D. Ela não muda nenhum conjunto de Pareto.

## 1. Execução das campanhas

| escala | máquina | campanha | execuções | leituras | status | restauração D6 | janelas com compactação | P3 |
|---|---|---|---|---|---|---|---|---|
| S2 | B | 2026-12-05 17:31–20:25 UTC (2,9 h) | 40/40 | 4 800 | 100% completed_correct | idêntica 40/40 | 25/40 | 2,8 h projetadas de 36 h |
| S3 | D | 2026-12-05 16:37–23:34 UTC (6,95 h) | 40/40 | 4 800 | 100% completed_correct | idêntica 40/40 | 40/40 | 6,9 h projetadas de 60 h |

Nenhum timeout, erro, resposta incorreta ou falha de infraestrutura, então nenhuma censura foi acionada. Não houve
paradas P1–P4. Todas as janelas passaram pela guarda D4 e todas as auditorias pós-execução deram PASS.

## 2. Âncoras (R7)

O limite é max(piso A/A da célula no Step 10, 3%) = 3% nas duas escalas.

| escala | âncora | CML Step 12 (ms) | CML Step 10 (ms) | desvio | Welch (razão, IC 95%) | resultado |
|---|---|---|---|---|---|---|
| S2 (B) | H2 | 28,167 | 28,518 | −1,23% | 0,987 [0,938; 1,039] | passa |
| S2 (B) | baseline | 27,028 | 26,942 | +0,32% | 1,003 [0,950; 1,059] | passa |
| S3 (D) | H2 | 68,903 | 68,736 | +0,24% | 1,002 [0,987; 1,018] | passa |
| S3 (D) | baseline | 67,147 | 66,849 | +0,44% | 1,004 [0,983; 1,027] | passa |

As quatro âncoras passaram. Em cada escala foram reusadas as medidas do Step 10 de H1, h_bdd6, H1-AA e baseline-AA, sem
remedição.

## 3. Universo completo por escala

HBench = {H1 `h_119222012d4e` (rank 1 analítico), H2 `h_3f1449e05468`}. As métricas usam as 9 viáveis. O baseline é a
referência externa, e as réplicas A/A só servem para o piso de ruído. As âncoras entram com o valor do Step 12; o
valor do Step 10 entra como sensibilidade.

### 3.1 S2 (máquina B, 300 estações)

| R4 | variante | origem | CML (ms) | razão ao melhor | p99 (ms) | ingestão (s) | armaz. (MB, 1 nó) | maior partição (MB) | empate | Pareto estr./tol. |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | h_bdd6 | step10 | 27,72 | 1,000 | 42,3 | 225,7 | 93,3 | 75,0 | melhor | sim/sim |
| 2 | h_6745 | step12 | 27,89 | 1,006 | 53,3 | 228,4 | 92,5 | 75,0 | sim | sim/sim |
| 3 | h_6276 | step12 | 27,93 | 1,008 | 51,7 | 217,1 | 92,5 | 12,1 | sim | sim/sim |
| 4 | h_a998 | step12 | 28,12 | 1,014 | 43,2 | 228,6 | 93,3 | 12,1 | sim | não/sim |
| 5 | **H2** | step12 | 28,17 | 1,016 | 45,4 | 228,6 | 92,5 | 75,0 | sim | sim/sim |
| 6 | h_9772 | step12 | 28,58 | 1,031 | 47,7 | 227,2 | 92,5 | 12,1 | sim | sim/não |
| 7 | **H1** | step10 | 206,01 | 7,432 | 319,8 | 122,1 | 46,8 | 0,65 | não | sim/sim |
| 8 | h_aba7 | step12 | 208,09 | 7,506 | 302,1 | 119,5 | 46,8 | 0,65 | não | sim/sim |
| 9 | h_b4be | step12 | 217,28 | 7,838 | 327,2 | 123,9 | 47,6 | 0,06 | não | não/não |
| — | baseline (ref.) | step12 | 27,03 | 0,975 | 42,6 | 118,3 | 45,5 | 129,6 | — | — |

### 3.2 S3 (máquina D, 500 estações)

| R4 | variante | origem | CML (ms) | razão ao melhor | p99 (ms) | ingestão (s) | armaz. (MB, 1 nó) | maior partição (MB) | empate | Pareto estr./tol. |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | h_9772 | step12 | 68,79 | 1,000 | 88,6 | 600,9 | 230,4 | 30,1 | melhor | sim/sim |
| 2 | **H2** | step12 | 68,90 | 1,002 | 91,0 | 589,6 | 230,4 | 322,4 | sim | sim/sim |
| 3 | h_6745 | step12 | 69,41 | 1,009 | 90,7 | 599,4 | 230,7 | 322,4 | sim | não/sim |
| 4 | h_6276 | step12 | 69,47 | 1,010 | 88,3 | 601,0 | 230,7 | 30,1 | sim | não/sim |
| 5 | h_a998 | step12 | 69,83 | 1,015 | 95,3 | 598,3 | 232,6 | 30,1 | sim | não/sim |
| 6 | h_bdd6 | step10 | 70,39 | 1,023 | 95,8 | 589,8 | 232,6 | 322,4 | não | não/não |
| 7 | **H1** | step10 | 529,48 | 7,697 | 730,8 | 326,4 | 117,2 | 0,5 | não | sim/sim |
| 8 | h_aba7 | step12 | 543,14 | 7,895 | 716,3 | 330,6 | 117,3 | 0,5 | não | não/não |
| 9 | h_b4be | step12 | 566,39 | 8,233 | 947,4 | 328,6 | 119,2 | 0,06 | não | não/não |
| — | baseline (ref.) | step12 | 67,15 | 0,976 | 86,6 | 318,9 | 113,0 | 268,7 | — | — |

QCR é 100% em todas as células. As réplicas A/A estão em `analysis/T1_UNIVERSE_S2_S3.csv`. Em S3, h_bdd6 sai do empate
por pouco: Welch 1,023 [1,003; 1,044].

### 3.3 Métricas do método (R9, R10)

| métrica | S2 (B) primária | S2 sensib. (âncoras do Step 10) | S3 (D) primária | S3 sensib. (âncoras do Step 10) |
|---|---|---|---|---|
| melhor do universo | h_bdd6 (27,72 ms, step10) | h_bdd6 | h_9772 (68,79 ms) | H2 (68,74 ms) |
| melhor do HBench | H2 (28,17 ms) | H2 (28,52 ms) | H2 (68,90 ms) | H2 |
| diferença de QCR | 0 | 0 | 0 | 0 |
| **regret** | **1,61%** | 2,87% | **0,16%** | 0,00% |
| piso A/A da célula | 2,38% | 2,38% | 1,85% | 1,85% |
| Ibest estrito | não | não | não | sim |
| Ibest (A/A) | **sim** | sim | **sim** | sim |
| Inear (≤ 5%) | **sim** | sim | **sim** | sim |
| rank 1 no empate (H1) | não | não | não | não |
| top-3 (freeze 1.1: algum membro do HBench entre os 3 melhores pela R4) | não (H2 é o 5º) | não | **sim** (H2 é o 2º) | sim |
| top-3 histórico (Step 7/8D: os 3 primeiros do HBench contêm o melhor ou um empatado) | sim | sim | sim | sim |
| conjunto de empate | {h_bdd6, h_6745, h_6276, h_a998, H2, h_9772} | o mesmo | {h_9772, H2, h_6745, h_6276, h_a998} | o mesmo |
| Pareto estrito (3 objetivos) | 7 variantes; retenção **0,29** | 0,29 | {H1, H2, h_9772}; retenção **0,67** | {H1, H2, h_bdd6}; 0,67 |
| Pareto com tolerância (3 objetivos) | 7 variantes; retenção **0,29** | 0,17 | 6 variantes; retenção **0,33** | 0,33 |
| Pareto estrito (CML + armazenamento, sensibilidade) | 5 variantes; 0,40 | — | {H1, H2, h_9772}; 0,67 | {H1, H2}; 1,00 |
| tolerâncias (leitura / armazenamento / escrita) | 2,38% / 2% / 6,16% | | 1,85% / 2% / 3,07% | |
| regret do rank 1 analítico (H1 / melhor − 1) | 643% | | 670% | |

**Critério de empate (R9, congelado):** intervalo t de 95% da razão de CML contra o melhor. Quando as duas variantes
vêm da mesma campanha, o teste é pareado por repetição. Quando vêm de campanhas diferentes, é Welch sobre o ln da CML
de cada execução, com gl arredondado para baixo. Os testes completos estão em `analysis/T3_TIE_TESTS.csv`.

**Duas definições de top-3.**
- O freeze 1.1 define top-3 como "algum membro do HBench entre os 3 melhores pela R4". É a definição primária.
- O critério histórico do Step 7 (`method_eval.top3`, usado no Step 8D) aceita o caso em que os três primeiros do
  HBench contêm o melhor ou uma variante empatada com ele.
- Com |HBench| = 2, o critério histórico coincide com Ibest (A/A). Por isso ele dá "sim" em S2 e em S3. Os dois estão
  relatados para manter a comparação com S0/S1.

## 4. Leitura dos resultados

1. **O HBench contém sempre uma variante empatada com o melhor.**
   - Em S2 e S3, H2 está no conjunto de empate com o melhor (Ibest (A/A) = sim) e a ≤ 5% (Inear = sim).
   - O regret (1,61% em S2 e 0,16% em S3) fica abaixo do piso A/A de cada célula (2,38% e 1,85%).
   - É o mesmo padrão de S0 (regret 0) e S1 (regret 1,30%) no Step 7.
2. **Ibest estrito e top-3 dependem de diferenças abaixo do ruído.**
   - O grupo de variantes com tabela TS3 forma um empate de 5 a 6 variantes, dentro de 3,1% em S2 e de 1,5% em S3.
   - A posição de H2 nesse empate (5º em S2, 2º em S3) e o "melhor" pontual mudam com a escolha da âncora: em S3, com
     as âncoras do Step 10, H2 passa a ser o melhor e o regret cai a 0.
   - Os indicadores robustos ao ruído (Ibest (A/A) e Inear) não mudam em nenhuma das análises.
3. **O rank 1 analítico (H1) não é o melhor em nenhuma escala grande.**
   - H1 é cerca de 7,4× mais lento que o melhor em S2 e 7,7× em S3, e fica fora do empate.
   - Seguir só a ordem analítica custaria 643% (S2) e 670% (S3), contra 71% (S0) e 377% (S1) no Step 8D.
   - O valor do HBench vem de medir os seus 2 membros, como já se via em S0/S1.
4. **Dois regimes físicos.**
   - As 6 variantes com tabela por sensor (TS3: H2, h_6745, h_bdd6 com bucket de 3 600 s; h_9772, h_6276, h_a998 com
     bucket de 60 s) leem em cerca de 28 ms (S2) e 69 ms (S3).
   - As 3 variantes que leem séries por estação (H1, h_aba7, h_b4be) são 7–8× mais lentas, mas ocupam metade do
     armazenamento e ingerem em cerca de metade do tempo.
   - É essa troca que põe H1 no Pareto: os dois membros do HBench cobrem as duas extremidades da fronteira.
5. **Retenção de Pareto.**
   - Em S2: 2/7 nos dois critérios. A fronteira tem 7 variantes, porque as do grupo TS3 se separam por diferenças de 1–5%
     em leitura e escrita.
   - Em S3: 2/3 (estrita) e 2/6 (com tolerância). Com tolerância, as variantes TS3 novas ficam indistinguíveis de H2.
   - S0/S1 do Step 7/8D: 0,50/0,40 estrita e 0,33/0,33 com tolerância.
6. **Referência externa.** O baseline (fora do universo) é o mais rápido em leitura nas duas escalas (0,975× e 0,976× o
   melhor do universo), com metade do armazenamento do grupo TS3. Isso não entra nas métricas internas.

## 5. Comparação entre escalas e protocolos

| escala | fonte (protocolo, máquina) | melhor | regret | Ibest | Ibest (A/A) | Inear | rank 1 no empate | top-3 (freeze / hist.) | Pareto estr. / tol. | piso A/A |
|---|---|---|---|---|---|---|---|---|---|---|
| S0 | Step 7 (exaustivo, A) | H2 | 0,00% | sim | sim | sim | não | — / sim | 0,50 / 0,33 | 11,5% |
| S1 | Step 7 (exaustivo, A) | h_bdd6 | 1,30% | não | sim | sim | não | — / sim | 0,40 / 0,33 | 5,5% |
| S2 | **Step 12 (TPCX-DL-1.1, B)** | h_bdd6 | **1,61%** | não | sim | sim | não | não / sim | 0,29 / 0,29 | 2,4% |
| S3 | **Step 12 (TPCX-DL-1.1, D)** | h_9772 | **0,16%** | não | sim | sim | não | sim / sim | 0,67 / 0,33 | 1,85% |

**Step 10/11 (subconjunto de 4 variantes, sem métricas globais).**
- O Step 11 relatou que H2, h_bdd6 e baseline ficavam juntos em todas as escalas e que o empate só se desfazia em S3 (D).
- O universo completo confirma essa observação e a amplia:
  - em S2, h_6745, h_6276 e h_a998 se somam ao empate;
  - em S3, h_9772 passa a ser o melhor do universo, mas empatado com H2;
  - h_bdd6, que no Step 10 ficava atrás de H2 em S3, sai do empate.
- A ordem do subconjunto do Step 10 (S2: baseline > h_bdd6 > H2 > H1; S3: baseline > H2 > h_bdd6 > H1) se mantém dentro
  do universo completo.

**Empate entre escalas.** O conjunto de empate do Step 7 (S0/S1) é {H2, h_6745, h_9772, h_bdd6}. Em S2 ele contém essas
quatro mais h_6276 e h_a998. Em S3 contém H2, h_6745, h_9772, h_6276 e h_a998. O grupo TS3 é estável como região de
empate entre S0 e S3.

**DStR (S0→Sk, critérios históricos):** 1,00 em S2 e em S3. Os 4 critérios não mudam em relação a S0: rank 1 estrito =
não, rank 1 no empate = não, top-3 histórico = sim, Inear = sim. Com o top-3 do freeze 1.1, o DStR de S2 seria 0,75.

## 6. Medidas físicas

- **Partições.**
  - TS3 de 3 600 s: até 75 MB em S2 e 322 MB em S3;
  - TS3 de 60 s: 12,1 MB e 30,1 MB;
  - séries por estação: < 1 MB;
  - baseline: 129,6 MB e 268,7 MB.
  Nas duas escalas, o tamanho da partição não separa a CML dentro do grupo TS3: 3 600 s e 60 s aparecem misturados no
  empate. Em S3 (D), a análise por leitura dá ρ de Spearman entre −0,05 e 0,12 contra o tamanho estimado da partição.
  O efeito de partições acima de 100 MiB, que o Step 8D listava como não medido, foi medido em S3 e é desprezível neste
  workload (diferença de 1–2%, da ordem do piso A/A).
- **Compactações (D4).**
  - Por janela: em S2, 6 no grupo TS3 e nenhuma no resto (25/40 janelas); em S3, 18 no grupo TS3 e 6 no resto (40/40).
  - Nenhuma janela descartada; nenhum swap, OOM ou pausa de GC relevante.
- **Ingestão.**
  - Grupo TS3: cerca de 1,8–1,9× o tempo do grupo de séries e do baseline. Em S2, 217–229 s contra 118–124 s; em S3,
    590–601 s contra 319–331 s.
  - As taxas não são comparáveis com o Step 7, por causa do D5.
- **Armazenamento.** O grupo TS3 ocupa cerca de 2× o espaço do grupo de séries (92–93 MB contra 47 MB em S2; 230–233 MB
  contra 117–119 MB em S3, por nó, RF3).

## 7. Ameaças à validade

1. **Reuso entre campanhas (D13).** O melhor de S2 (h_bdd6) e H1 vêm do Step 10. As âncoras derivaram de −1,2% a +0,4%,
   dentro do limite, mas a deriva tem a ordem do piso A/A. Ela muda o regret pontual (S2: 1,3–2,9%; S3: 0–0,16%), mas
   não o empate nem os indicadores robustos.
2. **Testes de Welch entre campanhas.** Têm menos poder que o teste pareado. Isso favorece o empate, e a regra foi
   congelada antes da medição.
3. **Ordem dentro do empate.** Com 5 repetições, diferenças de 1–3% não são identificáveis. Ibest estrito e top-3 são
   instáveis nessas células.
4. **Efeito da posição na ordem (S2, B).** A CML cai de forma monotônica com a posição dentro da repetição, cerca de 8%
   entre a 1ª e a 8ª posição, provavelmente por aquecimento depois do reinício a frio. O contrabalanceamento (3 ordens
   diretas e 2 invertidas) o distribui, mas não o anula.
5. **Máquinas réplicas (D11).** Cada escala grande foi medida numa máquina (S2 em B, S3 em D), com paridade verificada,
   mas sem replicação entre máquinas na mesma escala. A calibração contra A existe só em S0/S1 (Step 10, R5 descritiva).
6. **Protocolos diferentes entre S0/S1 e S2/S3.** As métricas de S2/S3 usam CML com deadline e empate por repetição; as
   de S0/S1 usam latência média e empate pelo piso A/A. Como nenhuma leitura chegou perto do deadline (p99 máximo de
   947 ms), a CML coincide com a média, mas o critério de empate difere.
7. **Um host por cluster.** Os 3 nós compartilham um host e um SSD em cada máquina, como no Step 7.

## 8. Tabela 6 do artigo IS: linhas do TPCx-IoT

| benchmark | escala | \|universo\| | \|HBench\| | DSR | regret | Ibest | Ibest (A/A) | Inear | rank 1 no empate | top-3 (hist.) | Pareto estr. / tol. | piso A/A |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TPCx-IoT | S0 | 9 | 2 | 77,8% | 0,00% | sim | sim | sim | não | sim | 0,50 / 0,33 | 11,5% |
| TPCx-IoT | S1 | 9 | 2 | 77,8% | 1,30% | não | sim | sim | não | sim | 0,40 / 0,33 | 5,5% |
| TPCx-IoT | S2† | 9 | 2 | 77,8% | 1,61% | não | sim | sim | não | sim | 0,29 / 0,29 | 2,4% |
| TPCx-IoT | S3† | 9 | 2 | 77,8% | 0,16% | não | sim | sim | não | sim | 0,67 / 0,33 | 1,85% |

† TPCX-DL-1.1 (deadline lógico de 10 s, CML, empate por repetição, D13). S2 na máquina B e S3 na máquina D.

As versões em português e inglês estão em `TABLES_FOR_ARTICLE_TPCX.md`, e o texto para os artigos em
`ARTICLE_UPDATES_TPCX.md`.

## 9. Arquivos

| arquivo | conteúdo |
|---|---|
| `analysis/FINAL_TPCX_ANALYSIS.json` | todas as métricas das duas células, R7 e sensibilidades |
| `analysis/T1_UNIVERSE_S2_S3.csv` | universo completo por escala |
| `analysis/T2_R7_ANCHORS.csv` | âncoras |
| `analysis/T3_TIE_TESTS.csv` | testes de empate |
| `analysis/T4_PARETO.csv` | objetivos e Pareto |
| `analysis/T5_METHOD_METRICS_S2_S3.csv` | métricas do método |
| `harness/final_tpcx.py` | recomputação independente (offline) |
| `step12_tpcx_S2_full_hostB/` | relatório S2, análise e dados da máquina B (no pacote, sem os outboxes) |
| `inputs/hostD/step12_tpcx_S3_full_hostD/` | pacote de D: relatório S3, análise e dados brutos |
| `inputs/hostD_step10_S3/` | dados brutos do Step 10 S3 de D (reusados, D13) |
| `inputs/article_sources/` | cópias, só para leitura, da seção revisada do Step 8D (A), usadas como "trecho atual" em `ARTICLE_UPDATES_TPCX.md` |
