# STEP 12 — TPCx S2, universo completo (máquina B)

> Máquina B. Campanha TPCX-DL-1.1 com as 6 variantes novas e as âncoras H2 e baseline. As outras variantes vêm do
> Step 10 (B, S2, TPCX-DL-1.0), reusadas pela regra R7. Nada foi commitado nem enviado ao GitHub. Os artefatos dos
> Steps 1–11 não foram alterados (`env/HASHES_BEFORE.sha256`; HASHES_AFTER sai no fim do Step 12).

## Protocolo e desvios

`protocol_version=TPCX-DL-1.1` · `machine_id=B` · `cohort_scope=NA` · `deviation_ids=D1;D2*;D4;D5;D6;D7;D11;D12;D13` ·
freeze `PROTOCOL_TPCX_DL_1_1_FREEZE.json`, hash canônico `2c1b35885eb7…5b28c01b5d` (conferido antes da corretude e
gravado no `CAMPAIGN_STATE.json`).

| ID | Mudança em relação ao Step 7 | Situação no Step 12 |
|---|---|---|
| D1 | Deadline lógico de 10 s por leitura, com censura; métricas QCR, TR, CML | inalterado; nenhum timeout (0/4 800) |
| D2* | Universo completo: 9 viáveis + referência + 2 réplicas A/A. Substitui o subconjunto do D2 | novo |
| D4 | Compactação e flush da keyspace medida permitidos e registrados | inalterado |
| D5 | Outbox do cliente gravado em lotes | inalterado |
| D6 | Estado semente restaurado de snapshot, com hash | inalterado; hash idêntico em 40/40 restaurações |
| D7 | DROP das keyspaces das execuções novas depois da auditoria | inalterado |
| D11 | S2 na máquina B (réplica de A) | inalterado |
| D12 | Inferência no nível da repetição | inalterado |
| D13 | Reuso das variantes do Step 10 (mesma máquina, escala e protocolo), com 2 âncoras medidas de novo (R7) | novo; R7 passou |

Os detalhes estão em `PROTOCOL_DEVIATIONS.md`. Toda linha bruta e toda tabela trazem as colunas `protocol_version`,
`machine_id`, `cohort_scope`, `deviation_ids` e `source_campaign` (`step12` ou `step10`).

## 1. Execução

- **Corretude:** 8 variantes, carga semente com auditoria paginada completa, snapshot D6; PASS (14:14–14:31 BRT).
- **Campanha:** 8 variantes × 5 repetições = 40 execuções. Começou em 17:31 UTC e terminou em 20:25 UTC (2,9 h).
  - Cada repetição começou com um reinício a frio dos 3 nós (cerca de 92 s).
  - Ordem contrabalanceada congelada: `Random(20261125+par).shuffle`, invertida nas repetições pares.
- **Teto P3:** depois da repetição 1, a projeção era de 2,78 h, contra um teto de 36 h. Não houve parada.
- **Status das leituras:** 4 800 completed_correct; 0 timeouts, erros, incorretas e falhas de infraestrutura. QCR é 100% em todas
  as variantes. Todas as janelas passaram pela guarda D4, sem nenhuma repetição.
- **Auditoria e limpeza:**
  - auditoria pós-execução em 40/40 execuções: PASS em todos os registros e em todas as tabelas físicas;
  - DROP D7 depois da auditoria;
  - no fim não sobrou nenhuma keyspace `tpcxdl_*` nem snapshot;
  - os outboxes estão guardados comprimidos (`runs/S2_campaign/outboxes`).
- **Ambiente:** paridade com o Step 10. A única diferença era o EPP, realinhado para `balance_performance` antes da
  campanha (`env/ENV_DIFF_vs_STEP10.json`). A suspensão do sistema ficou desativada durante a campanha.

## 2. R7 — âncoras e reuso

O limite é max(piso A/A da célula no Step 10, 3%) = max(2,38%, 3%) = 3%.

| âncora | CML Step 12 (ms) | CML Step 10 (ms) | razão | desvio | passou |
|---|---|---|---|---|---|
| H2 `h_3f1449e05468` | 28,167 | 28,518 | 0,9877 | −1,23% | sim |
| baseline `b_tpcx_logical_raw` | 27,028 | 26,942 | 1,0032 | +0,32% | sim |

Teste de Welch descritivo sobre a CML de cada execução:
- H2: razão 0,987 [0,938; 1,039];
- baseline: razão 1,003 [0,950; 1,059].

As duas âncoras passaram, então as medidas do Step 10 são reusadas para H1, h_bdd6, H1-AA e baseline-AA. Não foi
preciso medir de novo (a decisão B0-5 não foi usada).

## 3. Universo completo do S2

As métricas globais usam as 9 variantes viáveis. O baseline é a referência externa e as réplicas A/A só servem para o
piso de ruído. Pelo freeze, as âncoras entram com o valor do Step 12; os valores do Step 10 ficam para a análise de
sensibilidade.

| R4 | variante | origem | CML (ms) | p99 limitado (ms) | CV entre repetições | ingestão (s) | armazenamento (MB, 1 nó) | maior partição (MB) | compactações (execuções) | empate com o melhor | Pareto estrito / tol. |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | h_bdd6 `h_bdd6bbdce69f` | step10 | 27,721 | 42,3 | 4,4% | 225,7 | 93,3 | 75,0 | 30 (5/5) | melhor | sim / sim |
| 2 | h_6745 `h_6745757bf865` | step12 | 27,892 | 53,3 | 2,8% | 228,4 | 92,5 | 75,0 | 30 (5/5) | sim | sim / sim |
| 3 | h_6276 `h_6276d5b68197` | step12 | 27,934 | 51,7 | 2,1% | 217,1 | 92,5 | 12,1 | 30 (5/5) | sim | sim / sim |
| 4 | h_a998 `h_a9983e2318a9` | step12 | 28,123 | 43,2 | 4,7% | 228,6 | 93,3 | 12,1 | 30 (5/5) | sim | não / sim |
| 5 | **H2** `h_3f1449e05468` (HBench) | step12 | 28,167 | 45,4 | 4,0% | 228,6 | 92,5 | 75,0 | 30 (5/5) | sim | sim / sim |
| 6 | h_9772 `h_977291c72920` | step12 | 28,583 | 47,7 | 3,1% | 227,2 | 92,5 | 12,1 | 30 (5/5) | sim | sim / não |
| 7 | **H1** `h_119222012d4e` (HBench, rank 1 analítico) | step10 | 206,014 | 319,8 | 3,3% | 122,1 | 46,8 | 0,65 | 0 | não | sim / sim |
| 8 | h_aba7 `h_aba788b8e7b7` | step12 | 208,086 | 302,1 | 2,5% | 119,5 | 46,8 | 0,65 | 0 | não | sim / sim |
| 9 | h_b4be `h_b4bea9150d2e` | step12 | 217,278 | 327,2 | 1,5% | 123,9 | 47,6 | 0,06 | 0 | não | não / não |
| — | baseline (referência) | step12 | 27,028 | 42,6 | 3,5% | 118,3 | 45,5 | 129,6 | 0 | — | — |
| — | H1-AA (réplica) | step10 | 207,910 | 303,4 | 1,4% | 119,7 | 46,8 | 0,65 | 0 | — | — |
| — | baseline-AA (réplica) | step10 | 26,750 | 42,7 | 2,0% | 118,6 | 45,5 | 129,6 | 0 | — | — |

QCR é 100% em todas as linhas. A tabela completa, com p50/p95, partições e eventos/s, está em
`analysis/UNIVERSE_S2.csv`.

### Métricas do método (R9, R10)

| métrica | primária (âncoras do Step 12) | sensibilidade (âncoras do Step 10) |
|---|---|---|
| melhor do universo (R4) | h_bdd6, 27,721 ms (step10) | h_bdd6, 27,721 ms |
| melhor membro do HBench | H2, 28,167 ms | H2, 28,518 ms |
| diferença de QCR | 0 | 0 |
| **regret** | **1,61%** | 2,87% |
| Ibest estrito | não | não |
| Ibest (A/A) | **sim** (H2 no empate) | sim |
| Inear (≤ 5%) | sim | sim |
| rank 1 no empate (H1) | não | não |
| top-3 (algum membro do HBench entre os 3 melhores pela R4) | não (H2 é o 5º) | não |
| conjunto de empate com o melhor | {h_bdd6, h_6745, h_6276, h_a998, H2, h_9772} | o mesmo |
| Pareto estrito | 7 variantes; retenção 2/7 = **0,29** (H1, H2) | 0,29 |
| Pareto com tolerância | 7 variantes; retenção 2/7 = **0,29** (H1, H2) | 1/6 = 0,17 (H1) |

**Critério de empate (R9, congelado):** intervalo t de 95% da razão de CML contra o melhor.
- Quando as duas variantes vêm da mesma campanha, o teste é pareado por repetição.
- Quando vêm de campanhas diferentes, é Welch sobre o ln da CML de cada execução, com gl arredondado para baixo
  (mais conservador).
- O melhor (h_bdd6) vem do Step 10, então todos os testes contra ele, exceto o de H1, são de Welch.

| variante | método | razão contra h_bdd6 | IC 95% | empate |
|---|---|---|---|---|
| h_6745 | Welch | 1,007 | [0,951; 1,066] | sim |
| h_6276 | Welch | 1,008 | [0,954; 1,066] | sim |
| h_a998 | Welch | 1,014 | [0,948; 1,085] | sim |
| H2 | Welch | 1,016 | [0,954; 1,082] | sim |
| h_9772 | Welch | 1,032 | [0,974; 1,092] | sim |
| H1 | pareado (Step 10) | 7,434 | [6,911; 7,997] | não |
| h_aba7 | Welch | 7,510 | [7,104; 7,940] | não |
| h_b4be | Welch | 7,843 | [7,404; 8,309] | não |

**Tolerâncias do Pareto (Step 8):**
- leitura = piso A/A da célula = 2,38%;
- armazenamento = 2%;
- escrita = P95 do coeficiente de variação da ingestão entre as 5 repetições = 6,16%.

Os objetivos são a CML, o armazenamento vivo e o tempo de ingestão, todos minimizados.

**Ponte descritiva (não é regra congelada):** reescalar as variantes do Step 10 pela razão de cada âncora não muda o
melhor (h_bdd6), o conjunto de empate nem os indicadores. Muda só o regret: 2,87% pela razão de H2 e 1,28% pela do
baseline.

### Leitura dos resultados

- **Dois grupos de design.**
  - Grupo com tabela TS3 (6 variantes): CML de 27,7 a 28,6 ms, todas empatadas com o melhor. A diferença entre o 1º e
    o 6º é de 3,1%, perto do piso A/A de 2,4%.
  - Grupo sem TS3 (H1, h_aba7, h_b4be): CML de cerca de 7,4 a 7,8 vezes maior. A leitura passa pela série crua,
    com muito mais páginas.
- **H2 representa bem o grupo rápido.** Fica a 1,6% do melhor, dentro do empate e abaixo do piso A/A.
- **Top-3 = não** porque, pela estimativa pontual, H2 fica em 5º dentro de um empate de 6 variantes. A ordem
  dentro do empate não é identificável com 5 repetições, pois os ICs vão de cerca de ±5% a ±8%.
- **H1, o rank 1 analítico, fica fora do empate,** como no TPCx S0/S1 do Step 7. Ele entra no Pareto porque tem o
  menor armazenamento e ingestão rápida, com cerca de metade do armazenamento e do tempo de ingestão do grupo TS3.
- **O HBench retém 2 das 7 variantes do Pareto.**
  - H1 representa o lado de armazenamento e escrita.
  - H2 representa o lado de leitura.
  - As outras 5 variantes do Pareto são variações do grupo TS3, separadas por diferenças de 1 a 5% em leitura e
    escrita.
- **O baseline (referência externa)** é o mais rápido em leitura (27,03 ms) e ocupa metade do armazenamento do grupo
  TS3. Ele usa uma única partição lógica por sensor (maior partição de 129,6 MB). H2 contra o baseline, pareado no
  Step 12: 1,042 [1,003; 1,082].

## 4. Comparação com o Step 7 (S0/S1) e com o Step 10

Os protocolos diferem:
- Step 7: protocolo exaustivo v1 em A, latência média sem deadline, empate pelo piso A/A;
- Step 12: TPCX-DL-1.1 em B, CML com deadline, empate por repetição.

| escala | fonte | melhor | regret | Ibest | Ibest (A/A) | Inear | rank 1 no empate | top-3 | Pareto estrito | Pareto tol. | piso A/A |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S0 | Step 7 (A, exaustivo) | H2 | 0,00% | sim | sim | sim | não | sim | 0,50 | 0,33 | 11,5% |
| S1 | Step 7 (A, exaustivo) | h_bdd6 | 1,30% | não | sim | sim | não | sim | 0,40 | 0,33 | 5,5% |
| S2 | **Step 12 (B, universo completo)** | h_bdd6 | **1,61%** | não | sim | sim | não | não | 0,29 | 0,29 | 2,4% |
| S2 | Step 10 (B, subconjunto de 4, D2) | baseline (referência) | — | — | — | — | — | — | — | — | 2,4% |

Observações:
- **Conjunto de empate:** o do Step 7 em S0/S1 é {H2, h_6745, h_9772, h_bdd6}. Em S2 continua o mesmo e ganha h_6276
  e h_a998. O top-3 do Step 7 usava outro critério (rank 1 do seletor ou top-3 do seletor no empate); aqui segue o
  freeze 1.1.
- **Step 10:** a ordem do subconjunto (baseline > h_bdd6 > H2 > H1) se mantém. O universo completo acrescenta
  h_6745, h_6276 e h_a998 entre h_bdd6 e H2, todos dentro do empate.

## 5. Medidas físicas

- **Partições:**
  - TS3 de 3 600 s (H2, h_6745, h_bdd6): maior partição de 75 MB;
  - TS3 de 60 s (h_9772, h_6276, h_a998): 12,1 MB;
  - sem TS3: menos de 1 MB;
  - baseline: 129,6 MB.
  Dentro do grupo TS3, o tamanho da partição não separa a CML: 75 MB e 12 MB aparecem misturados no empate.
- **Compactações (D4):**
  - 25 de 40 execuções tiveram compactação da keyspace medida, todas do grupo TS3: 6 por execução, 5/5 repetições;
  - nenhuma janela foi descartada;
  - o grupo sem TS3 e o baseline não compactaram.
- **Ingestão:**
  - grupo TS3: 217–229 s (2 tabelas físicas, 600 000 inserções);
  - grupo sem TS3 e baseline: 118–124 s.
  As taxas não são comparáveis com o Step 7 por causa do D5.
- **Efeito da posição na ordem:**
  - a CML cai de forma monotônica com a posição dentro da repetição: +4,6% na 1ª posição e −3,4% na 8ª, em relação
    à média da variante (`analysis/ORDER_POSITION_EFFECT_STEP12.csv`);
  - provável causa: aquecimento depois do reinício a frio;
  - a inversão nas repetições pares compensa só em parte, porque com 5 repetições há 3 ordens diretas e 2 invertidas;
  - ver as ameaças à validade.

## 6. Ameaças à validade

1. **Reuso entre campanhas (D13):**
   - o melhor (h_bdd6) e H1 vêm do Step 10;
   - as âncoras mudaram −1,2% e +0,3% entre as campanhas, ambas dentro do limite;
   - a deriva fica na ordem do piso A/A e altera o regret (1,3–2,9% conforme a ponte), mas não o melhor, o empate
     nem os indicadores.
2. **Testes de Welch entre campanhas:** são menos potentes que o teste pareado. Isso favorece o empate, mas está
   registrado no freeze desde antes da medição.
3. **Ordem dentro do empate:** 6 variantes dentro de 3,1%, com ICs de cerca de ±6%. Indicadores que dependem da
   ordem estrita (Ibest estrito e top-3) são instáveis nessa célula. Os indicadores robustos ao ruído (Ibest (A/A) e
   Inear) são estáveis.
4. **Efeito de posição:** cerca de 8% entre a 1ª e a 8ª posição. A ordem contrabalanceada o distribui, mas não o
   anula com 5 repetições. As variantes do Step 10 tinham 6 posições, e não 8.
5. **Máquina réplica (D11):** S2 foi medido em B, não em A. A paridade foi verificada (`env/`).
6. **Uma escala por máquina:** não há S2 em A para calibrar. A calibração de B contra A existe só em S0/S1 (Step 10).

## 7. Linha da Tabela 6 do artigo IS (TPCx-IoT, S2)

| benchmark | escala | \|universo\| | \|HBench\| | regret | Ibest | Ibest (A/A) | Inear | rank 1 no empate | top-3 | Pareto (estrito / tol.) | piso A/A |
|---|---|---|---|---|---|---|---|---|---|---|---|
| TPCx-IoT | S2 (B) | 9 | 2 | 1,61% | não | sim | sim | não | não | 0,29 / 0,29 | 2,4% |

## Arquivos

| arquivo | conteúdo |
|---|---|
| `analysis/ANALYSIS_S2_FULL.json` | todas as métricas, R7, empates, Pareto e sensibilidades |
| `analysis/UNIVERSE_S2.csv` | universo completo do S2 |
| `analysis/R7_ANCHORS.csv` | resultado das âncoras |
| `analysis/TIE_TESTS_S2.csv` | testes de empate |
| `analysis/PARETO_S2.csv` | Pareto estrito e com tolerância |
| `analysis/REP_LEVEL_INFERENCE_STEP12.csv` | inferência no nível da repetição |
| `analysis/ORDER_POSITION_EFFECT_STEP12.csv` | efeito da posição na ordem |
| `analysis/COMPARISON_STEP7_STEP10.csv` | comparação com o Step 7 e o Step 10 |
| `runs/S2_campaign/` | dados brutos (`RAW_RECORDS_tpcx_dl.csv`, `CAMPAIGN_STATE.json`, outboxes) |
| `runs/S2_correctness/` | corretude |
| `harness/analysis_s2_full.py` | análise offline; não faz parte do código congelado |
