# STEP 8 de 8 — Análise científica final, explicabilidade de partições e viabilidade de protocolos suplementares

> **Análise offline.** Nenhuma campanha de desempenho nova foi iniciada; o cluster ficou parado durante todo o Step 8.
> Campanha FROZEN_SELECTION_ROBUSTNESS: ativação, CandidateSpecs, QueryPlans, WritePlans, DDL, Stage 7/8 e HBench intocados
> (hashes idênticos antes e depois). Checkpoints locais sem push: `3ab8a50` (Steps 1–5), `042a418` (Step 6), `c5e9ec6` (Step 7).
> **A análise final está concluída; a campanha original de desempenho não está** (quatro cenários obrigatórios sem medição, §1).

## 1. Cobertura experimental

`scalability_analysis/COVERAGE_MATRIX.csv`. Os registros foram recontados a partir dos arquivos brutos; os cenários ausentes
**não** são estimados.

| benchmark | S0 | S1 | S2 | S3 |
|---|---|---|---|---|
| IoT | COMPLETE (412 200) | COMPLETE (412 200) | COMPLETE (412 200) | COMPLETE (412 200) |
| TPCx | COMPLETE (7 200) | COMPLETE (7 200) | **FAILED_INFRASTRUCTURE** + STORAGE_ONLY | **BLOCKED_RUNTIME** + STORAGE_ONLY |
| TSBS (natural + alinhada) | COMPLETE (49 920) | COMPLETE (49 920) | **BLOCKED_RUNTIME** + STORAGE_ONLY | **BLOCKED_RUNTIME** + STORAGE_ONLY |

Nos 8 cenários completos, todas as variantes foram medidas e todo resultado conferiu com o oráculo.

## 2. Step 8A — Distribuição física de partições

Não existia uma análise "Step 6B"; ela foi implementada agora (`partition_analysis/partition8.py`).

**Método:** os keyspaces do Step 6 foram removidos no Step 7, então nada foi recriado no Cassandra. Os materializadores, os
WritePlans e a **DDL congelados** rodaram unidade a unidade sobre os datasets validados, por uma sessão de captura sem driver.
A captura registra a DDL realmente executada (chaves de partição e de clustering) e a chave de partição de cada linha física.

**Cobertura:** as **39 implantações físicas** (incluindo os baselines) × S0–S3 = **156 reconstruções**, cada tabela separadamente.

**Validação:** o total de linhas físicas reconstruído é **igual às escritas do Step 6 em todas as tabelas** (0 divergências,
`RECONSTRUCTION_VALIDATION.csv`).

**Métricas pedidas pelo orientador:**
- por tabela: buckets temporais ocupados, combinações entidade-bucket, chaves de partição completas distintas e total de linhas;
- linhas por partição: média, mín., máx., desvio-padrão populacional, p50/p95/p99 (rank mais próximo) e CV;
- bytes e armazenamento por nó.

Os resultados estão em `PARTITION_KEY_INVENTORY`, `BUCKET_DISTRIBUTION`, `PARTITION_ROW_STATISTICS`, `PARTITION_BYTE_STATISTICS`,
`LARGE_PARTITION_STATISTICS`, `PER_NODE_DISTRIBUTION`, `DEPLOYMENT_SCALE_SUMMARY` e `CROSS_SCALE_PARTITION_GROWTH`, com cópias por
benchmark em `partition_analysis/by_benchmark/{iot,tpcx,tsbs}/`.

**Tabelas sem bucket temporal** na chave de partição aparecem como `NOT_APPLICABLE`. O baseline TSBS embute o dia no `series_id`;
o dia é extraído do sufixo e isso é declarado.

**Semântica de bytes** (`METRIC_AVAILABILITY.csv`):

| tipo | status |
|---|---|
| payload lógico (bytes de células, sem overhead nem compressão) | reconstruído |
| tamanho de partição do Cassandra (`tablestats`) e histogramas | estimativa |
| bytes alocados por tabela e nó (Step 6, `du`) | medido |
| bytes físicos comprimidos por partição | **UNAVAILABLE** |

**Achados em S3:**

| benchmark | tabela | partições | linhas/partição | máx. lógico | máx. Cassandra (estim.) |
|---|---|---|---|---|---|
| IoT | reference / ts2 unbucketed | 9 000 | 3 000 (CV 0) | 90 KB | 106 KB |
| IoT | ts0_iot_raw | 18 000 | 3 000 | 75 KB | 88 KB |
| IoT | ts2_iot_wide (dia) | 189 000 (21 buckets) | 121–144 | 4,9 KB | 5,7 KB |
| TPCx | **b_tpcx_logical_raw** | **3** | **315 000** | **298 MB** | **269 MB** |
| TPCx | **ts3_sensor_3600s** | **3** (1 bucket) | **315 000** | **301 MB** | **322 MB** |
| TPCx | ts3_sensor_60s | 33 (11 buckets) | 15 000–30 000 | 28,6 MB | 30,1 MB |
| TPCx | ts0/ts1 por série | 1 500–16 500 | 30–630 | ≤ 0,6 MB | ≤ 0,65 MB |
| TSBS | baseline / ts0 / ts2 / ts5 | 80 000–800 000 | 12–216 | ≤ 32 KB | ≤ 17 KB |
| TSBS | ts6_cpu_by_hour_host | 36 (36 buckets) | 40 000 | 7,3 MB | 7,0 MB |

**Dois modos de crescimento:**
- **IoT e TSBS particionam por entidade:** as linhas por partição ficam constantes e a escala só acrescenta partições
  (`MORE_PARTITIONS`).
- **TPCx particionado só por sensor**, ou por um bucket mais largo que o horizonte de 630 s, cresce **dentro** das mesmas 3
  partições (`LARGER_PARTITIONS`):
  - acima de 100 MiB já em S2 (cerca de 120 MB lógicos);
  - cerca de 300 MB em S3.
  - O efeito disso em latência **não foi medido** (§7).

## 3. Explicabilidade

`scalability_analysis/EXPLAINABILITY_JOIN.csv`, `EMPIRICAL_ASSOCIATIONS.csv`, `SCALABILITY_DECOMPOSITION.csv`.

**Associações observadas** (Spearman entre as implantações de um cenário):
- latência × requisições CQL por consulta: IoT 0,89; TPCx 0,86 (S0) e 0,92 (S1);
- TSBS natural: nenhuma associação com fatores físicos (|ρ| ≤ 0,33);
- TPCx, armazenamento × vazão de ingestão: −0,76 / −0,71.

**Explicações propostas** (não são afirmações causais):
1. O **fan-out por estação** (4 → 40 requisições) explica a separação do TPCx em S1. Até S1 as partições ficam abaixo de 11 MB.
2. No TSBS, os templates de **roster completo** crescem ~10,2× de S0 para S1, linear nos hosts, e os de **subconjunto fixo**
   ~1,06×. A latência TSBS mede escalabilidade de **trabalho de consulta**, não de tamanho do banco.
3. O IoT mede só **tamanho do banco**, com efeito desprezível, porque a população consultada é fixa (d_0–d_8).

## 4. Step 8B — Auditoria de Pareto

`pareto_analysis/`. Objetivos, todos minimizados: leitura (métrica de decisão), armazenamento (bytes vivos nas 3 réplicas) e
escrita (segundos de carga no IoT/TSBS; segundos de ingestão no TPCx). Baselines externos e réplicas A/A ficam fora do espaço.
Não há valores ausentes. A fronteira estrita **reproduz exatamente o Step 7** em todos os cenários.

**Retenção zero no TSBS natural (S0 e S1):**
- Fronteiras: 6 pontos em S0 e 1 ponto em S1 (`H_4c07db3d50ba`).
- Toda implantação que domina um membro do HBench (`HBENCH_DOMINATORS.csv`) é melhor em leitura por **no máximo 2,3%**, dentro do
  piso A/A de 4,6% / 2,6%.
- Mas é **2–39% menor em armazenamento** e mais rápida de carregar.
- Os membros do HBench carregam tabelas auxiliares TS5/TS6, que servem as rotas da coorte **alinhada**. Na coorte natural, plana,
  elas custam armazenamento sem ganho de leitura. É um **compromisso real**, não ruído.

**Diagnóstico com tolerância** (`NOISE_AWARE_DEFINITION.json`, gravado **antes** do cálculo):
- leitura: ε = piso A/A;
- armazenamento: ε = 2% (pré-declarado no Step 6);
- escrita: ε = p95 da discordância entre as duas cargas independentes de cada implantação (TPCx: p95 do CV entre repetições).

| cenário | S0 estrita → com tolerância | S1 estrita → com tolerância |
|---|---|---|
| IoT | 0,50 → 1,00 | 1,00 → 1,00 (S2/S3 iguais) |
| TPCx | 0,50 → 0,33 | 0,40 → 0,33 |
| TSBS natural | 0,00 → 0,00 | 0,00 → 0,00 |
| TSBS alinhada | 0,57 → 0,67 | 0,60 → 0,50 |

- O HBench não foi modificado.
- O objetivo de escrita do IoT/TSBS é tempo operacional do carregador e é muito ruidoso: ε de 39–44% no IoT S0/S1. Isso fica
  registrado como limitação desse objetivo.

## 5. Auditoria das métricas de preservação

`statistical_analysis/PRESERVATION_AUDIT.csv`, `STEP7_METRIC_CONSISTENCY.csv`, `DSTR_AUDIT.csv`, `TERMINOLOGY_AUDIT.json`.

A recomputação independente **coincide com o Step 7** em todas as métricas. **Correção de nomenclatura:** o "Top-1 estrito" do
Step 7 é a **acurácia analítica do rank 1** (rank 1 do HBench = melhor medido). A **inclusão estrita do melhor** (o melhor medido
pertence ao HBench) é outra métrica:

| cenário | DSR | inclusão do melhor | rank 1 | inclusão no ruído | regret | Pareto | DStR S0→Sk |
|---|---|---|---|---|---|---|---|
| IoT S0–S3 | 0,667 | sim | sim | sim | 0 | 0,5 / 1,0 | 1,00 |
| TPCx S0 / S1 | 0,778 | sim / **não** | não | sim | 0 / 1,30% | 0,50 / 0,40 | 1,00 |
| TSBS natural S0 / S1 | 0,792 | **não** / **não** | não | sim | 1,37% / 1,23% | 0 / 0 | 1,00 |
| TSBS alinhada S0 / S1 | 0,792 | sim / sim | não | sim | 0 / 0 | 0,57 / 0,60 | 1,00 |

- O DSR é estrutural e constante; **não** é evidência de estabilidade de desempenho.
- O DStR ficou em 1,00 em todos os pares S0→Sk.

## 6. Step 8C — Protocolo suplementar TPCx (proposta, não executada)

`supplementary_protocols/TPCX_COMPACTION_AWARE_PROTOCOL_V2.md`.

**O que muda:**
- compactação **na keyspace medida** passa a ser permitida e registrada como covariável;
- compactação em qualquer outra keyspace continua invalidando a janela, assim como swap, OOM, pausas de JVM > 5 s e nós fora de UN.

**O que não muda:** desenhos, carga lógica, outbox, oráculo e 5 repetições.

**Evidência e estimativas:**
- S0/S1 tiveram 0 compactações nas 120 janelas, então já são admissíveis como V2.
- S2: ~50–60 h e ~35 GB de outbox.
- S3: ~180–280 h e ~88 GB.
- **Riscos:** duração e quedas de energia; partições de ~300 MB (timeout de 30 s); `COUNT(*)` em S3; variância extra pela compactação.
- **Exige autorização explícita.**

## 7. Viabilidade do protocolo TSBS reduzido (retrospectiva)

`supplementary_protocols/TSBS_REDUCED_PROTOCOL_{FEASIBILITY,SUMMARY}.csv` e `TSBS_REDUCED_RUNTIME_ESTIMATE.csv`.

Os traços reais de S0-N/S1-N foram reanalisados com subconjuntos de rodadas **pré-declarados**: primeiras k, últimas k, espaçadas
e 10 aleatórias com semente, para k ∈ {3, 5, 8, 12}. Todas as 26 variantes, as 96 chaves, as duas coortes e o A/A entram, com o
mesmo bootstrap pareado.

**Coorte alinhada:** estável mesmo com 3 rodadas (τ frente às 12 rodadas ≥ 0,85, regret 0).

**Coorte natural** (plana): ranking instável.

| rodadas k | τ frente às 12 |
|---|---|
| 3 | 0,11–0,41 |
| 8 | 0,49–0,65 |

Mesmo assim, a inclusão no ruído vale em todos os subconjuntos e o regret fica ≤ 5,2%. Um subconjunto com k = 3 em S1 perde o
near-best 5%.

**Rodadas:** o agendamento alterna 3 instâncias por template, então k deve ser **múltiplo de 3**; com k = 5 ou 8 a cobertura de
instâncias fica desequilibrada.

**Tempo total estimado** (carga, correção, aquecimento, reinícios e oráculo, a partir do tempo medido por rodada em S1):

| | 3 rodadas | 12 rodadas |
|---|---|---|
| S2-N | 57,5 h | 140,9 h |
| S3-N | ≥ 580 h | — |

O S3-N também exigiria um oráculo de memória limitada, não implementado. Para calibrar: S1 real levou 19,8 h, contra 14,6 h do
modelo com 12 rodadas.

**Nada foi adotado nem executado.** É viabilidade retrospectiva, não um protocolo validado prospectivamente.

## 8. Síntese entre escalas

**Tamanho do banco × trabalho de consulta:**
- **IoT:** armazenamento × 1 000, latência ≈ constante.
- **TPCx:** a latência acompanha as requisições por leitura.
- **TSBS:** os templates de roster completo crescem com os hosts; os de subconjunto fixo, não.

**Armazenamento:**
- linear, com variação de −6,6% a +2,7% por unidade entre S1 e S3;
- compressão LZ4 estável;
- o padding constante do TPCx é irrealmente comprimível (0,042).

**Rankings:** sem cruzamentos materiais; τ entre escalas: IoT 1,00; TPCx 0,56; TSBS alinhada 0,90; natural instável porque a coorte
é plana.

## 9. V20/V60

As conclusões do Step 6 ficam preservadas e **qualificadas**: valem para a definição de ocupação por bytes da referência por nó,
para os universos congelados (maior/referência 1,82 / 2,05 / 1,28), para os limites do gerador e do contrato, para o SSD único e
para 100% de folga STCS. Nessas condições, V20 exigiria datasets 2,5–540× maiores que S3 e V60 não é atingível para os universos de
comparação.

Isso **não** é afirmar que V60 seja impossível no Cassandra. S0–S3 são experimentos de cardinalidade.

## 10. Publicação

`publication/schemalens_tsdb_final_results_EN.tex` e `_PT.tex`, mais as versões independentes `*_standalone.tex` (PDFs de 10 e 11
páginas, compilados com pdflatex) e as figuras em `publication/figures/`.

- **Números idênticos:** os dois idiomas vêm de uma única passagem pelos dados; o teste `e07` confere que o multiconjunto de
  números é igual.
- **Tabelas separadas por benchmark** para: datasets, consultas, implantações, configuração RF1/RF3, armazenamento, buckets e
  partições, latência por consulta e por implantação, vazão, armazenamento por nó, preservação, Pareto e cobertura.
- **Lacunas:** células ausentes aparecem como `n/m` (não medido) ou `n/a` (não se aplica).
- **Limitações do LaTeX:**
  - pgfplots, siunitx e o babel português não estão instalados, então as figuras são PNG (paleta validada, marcadores distintos,
    rótulos dos eixos em inglês nos dois idiomas);
  - a versão PT usa "Tabela/Figura" redefinidos e ponto decimal (para manter os números idênticos aos da EN).

## 11. Respostas às perguntas científicas

1. **RF3 preserva alternativas competitivas?** Sim. No S0 RF3, o DStR foi 1,00 e o regret ≤ 1,1% (Step 5) e ≤ 1,4% (controle
   do Step 7).
2. **O HBench segue competitivo nas escalas completas?** Sim, dentro do ruído: regret ≤ 1,4%, DStR 1,00, nenhum cruzamento
   material. A inclusão estrita do melhor se perde no TPCx S1 e no TSBS natural.
3. **O que explica as diferenças?** Principalmente o fan-out das consultas (requisições que crescem com estações/hosts); o
   tamanho do armazenamento não explica, até as escalas medidas.
4. **O armazenamento cresce proporcionalmente?** Sim (±7% por unidade entre S1 e S3; a projeção do Step 5 foi conservadora).
5. **Quem sofre pressão de partição?** O baseline lógico do TPCx e os desenhos com `ts3_sensor_3600s` (≥ 100 MiB a partir de S2,
   ~300 MB em S3). IoT e TSBS não.
6. **Por que a retenção de Pareto estrita cai?** No TSBS natural a leitura está empatada e os membros do HBench carregam tabelas
   extras (custo real de armazenamento).
7. **O que não foi verificado:**
   - desempenho de TPCx S2/S3 e TSBS S2-N/S3-N;
   - efeito em latência das partições grandes;
   - independência de hosts físicos;
   - equivalência semântica com o IoTDB upstream;
   - controle RF1 de 3 nós.
8. **Experimentos que fortaleceriam o artigo:**
   - TPCx V2 em S2 (e S3);
   - TSBS S2-N com protocolo reduzido validado prospectivamente (k = 3 ou 6);
   - hosts físicos independentes;
   - controle RF1 de 3 nós.

## 12. Proveniência, integridade e testes

**Incidentes preservados:**
- Step 4: `DISK_PREFLIGHT` não recuperável.
- Step 5→7: 13 arquivos restaurados do git.
- TPCx S2: correção interrompida pela queda de energia.
- Step 6: aborto falso por memória e pausas por swap.

Nenhum relatório anterior foi alterado.

**Hashes protegidos** (`manifests/PROTECTED_HASHES_{BEFORE,AFTER}.json`; metodologia congelada + evidência dos Steps 1–7):
**idênticos**.

**Testes:**
- Step 8: **14/14**. Cobrem a agregação numérica (rank mais próximo, desvio populacional, CV), o parser de DDL, a contagem de
  partições, a dominância estrita e com ε, DSR ≠ DStR, a cobertura exata, a reconstrução validada (156), a semântica de bytes, a
  reprodução do Step 7, a pré-declaração da tolerância, os números idênticos EN/PT, a integridade protegida e a ausência de
  campanha nova.
- Steps 2–7: 88/88.
- Step 1: 11/12. O teste histórico ao vivo continua falhando por causa dos contêineres autorizados; foi revalidado no Step 6.

## 13. Estado

A **análise final está concluída**. A **campanha original de desempenho está parcial**: TPCx S2 falhou, e TPCx S3 e TSBS S2/S3
foram bloqueados por decisão sua. **Não** há 100% de conclusão experimental. Nenhuma campanha suplementar foi iniciada.
