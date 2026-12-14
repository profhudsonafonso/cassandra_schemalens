# STEP10 — TPCx S0–S2 na máquina B (TPCX-DL-1.0)

`protocol_version=TPCX-DL-1.0` · `machine_id=B` · `deviation_ids=D1;D2;D4;D5;D6;D7;D11;D12` · freeze
`3fcbc92245c799db48d36a2c21683ac59d336540c87ac6fe3b87e0332aa07d19` · repositório `c6a2c32` (inalterado) · 2026-12-04

## Protocolo e desvios em relação ao Step 7

As campanhas S2/S3 usam um protocolo novo. A tabela é a da Seção 3 de `prompts_escalas_S2_S3_v5.md`; a coluna "neste
step" diz como cada desvio se aplica aqui.

| ID | Mudança | Benchmark | Natureza | Neste step (TPCx, máquina B) |
|---|---|---|---|---|
| D1 | Deadline lógico por consulta (TPCx 10 s; TSBS 30 s, ou 60 s pela regra R1), com censura e as métricas QCR, TR, CML e quantis limitados | ambos | protocolo novo | aplicado: 10 s sobre todo o plano de consulta (relógio monotônico); nenhuma leitura chegou ao deadline |
| D2 | Subconjunto de variantes: TPCx 6, TSBS 8 | ambos | escopo; sem regret global | aplicado: H1, H2, h_bdd, baseline e as réplicas H1-AA e baseline-AA |
| D3 | Rodadas do TSBS: 6 em S2 e 3 em S3 (regra R2) | TSBS | escopo | não se aplica |
| D4 | Compactação e flush da keyspace medida permitidos e registrados | TPCx | regra de admissão | aplicado: 10 janelas de S2 tiveram compactação, todas registradas e válidas |
| D5 | Outbox gravado em lotes (as mutações enviadas ao Cassandra são idênticas) | TPCx | contabilidade do cliente | aplicado: a ingestão em ev/s não é comparável com a do Step 7 |
| D6 | Estado semente restaurado de um snapshot por variante (hash registrado), em vez de recarregado a cada repetição | TPCx | preparação | aplicado: hash idêntico em 108/108 restaurações |
| D7 | Limpeza (DROP) das keyspaces de execuções novas já concluídas, depois do hash e da auditoria | TPCx | ambiente | aplicado: 0 arquivos restantes após cada DROP; nenhum snapshot restante |
| D8 | Oráculo calculado uma vez por consulta antes da campanha e conferência das respostas depois da janela | TSBS | momento da validação | não se aplica |
| D9 | Aquecimento de 1 rodada, sujeito ao deadline | TSBS | preparação | não se aplica (o TPCx usa 10 leituras de aquecimento limitadas pelo deadline) |
| D10 | TSBS S3 só na coorte natural | TSBS | escopo | não se aplica |
| D11 | S2 e S3 medidos em máquinas diferentes (A, B, C e D), réplicas com o mesmo hardware, imagem e configuração, com calibração em S0/S1 | ambos | ambiente | aplicado: B é réplica de A (0 diferenças críticas); calibração R5 em S0/S1 |
| D12 | Inferência principal no nível da repetição (hierárquica) | ambos | análise | aplicado: razões pareadas por repetição, IC t e teste exato de troca de sinais |

Justificativas: `PROTOCOL_DEVIATIONS.md`. Paridade: `ENV_PARITY_REPORT.md`. Todos os números deste relatório são
TPCX-DL-1.0, máquina B, e não são diretamente comparáveis com o protocolo exaustivo S0/S1 do Step 7.

## 1. Resumo

- **Integridade:** 10 800 leituras medidas (S0–S2, 6 variantes, 5 repetições, 120 leituras) e 216 nas corridas de
  corretude. Todas terminaram `completed_correct`, sem timeouts, erros, respostas incorretas nem falhas de infraestrutura.
  - Em S0–S2, QCR = 100% e TR = 0% para todas as variantes.
  - O deadline de 10 s nunca foi atingido: o maior p99 é 320 ms (H1 em S2).
  - Portanto a regra R4 (QCR decrescente, depois CML crescente) se reduz, aqui, à ordem por CML.
- **Ranking R4 em S2:** baseline (26,9 ms) > h_bdd (27,7 ms) > H2 (28,5 ms) > H1 (206,0 ms).
- **Inferência principal (D12):** em S2, baseline, h_bdd e H2 **não se distinguem no nível da repetição**.
  - h_bdd/baseline = 1,029 [0,967; 1,095] e H2/baseline = 1,059 [0,992; 1,130].
  - H1 é claramente pior em todas as repetições: 7,65× [7,26; 8,06].
  - O piso A/A por bootstrap de leituras (2,4%) deixaria só o baseline no conjunto de empate. Esse piso, porém, mede o
    ruído dentro da execução e subestima a variação entre execuções (Seção 5).
- **Trajetória S0 → S2:** os três projetos com uma leitura de 2 requisições CQL (H2, h_bdd e baseline) ficam juntos em
  todas as escalas. H1, que faz uma requisição por série (4 → 40 → 400), se afasta: 1,5× → 5,6× → 7,6× o baseline.
- **Partições TS3:** a maior partição cresce de 1,1 para 75 MB (130 MB no baseline em S2), com CML sublinear
  (inclinação log-log de 0,47 a 0,57). Nenhuma partição levou a timeout.
- **Compactação:** em S2, compactação houve em todas as janelas de H2 e h_bdd (escrita dupla: 600 mil inserções físicas
  contra 300 mil) e em nenhuma outra janela. O efeito da compactação não pode ser separado do efeito do projeto; ele faz
  parte do custo real desses projetos (D4).
- **Calibração com A (R5, B2):**
  - em S1, o conjunto de empate do melhor é igual nas duas máquinas: {baseline, H2, h_bdd}; τ = 0,667;
  - em S0, τ = 0,333, sem inversão além dos pisos;
  - em S2, A não tem referência TPCx.
- **Ambiente:** nenhuma janela descartada, nenhuma interrupção e nada mudou fora da pasta deste step (HASHES_BEFORE =
  HASHES_AFTER, 11 665 arquivos).
  - Swap foi sempre 0, sem OOM e sem pausas de GC registradas; o pico de memória dos nós foi ≤ 3,1 GB.
  - Não houve compactação de outras keyspaces.

## 2. Execução

| campanha | estado | duração | execuções válidas | janelas descartadas | interrupções |
|---|---|---|---|---|---|
| S0 corretude / campanha | COMPLETE | 0,1 h / 0,39 h | 6 / 30 | 0 | 0 |
| S1 corretude / campanha | COMPLETE | 0,1 h / 0,53 h | 6 / 30 | 0 | 0 |
| S2 corretude / campanha | COMPLETE | 0,2 h / 1,91 h | 6 / 30 | 0 | 0 |

**Ordem e reinício:** em cada repetição, os 3 nós fazem um reinício a frio e as 6 variantes rodam na ordem
contrabalanceada congelada.

**Antes de cada janela:**
- criação da keyspace e restauração do snapshot semente com conferência de hash (D6);
- flush gate;
- 10 leituras de aquecimento limitadas pelo deadline.

**Depois de cada janela:**
- MaintenanceGuard (D4);
- auditoria paginada de todas as linhas de todas as tabelas físicas, com digest de multiconjunto contra o gerador: 108/108 execuções e 36/36 cargas semente `PASS_ALL_RECORDS_ALL_PHYSICAL_TABLES_PAGINATED`;
- hash final das SSTables;
- DROP (D7);
- compressão do outbox (os outboxes ficam em `runs/*/outboxes/*.sqlite.gz` e nunca são apagados).

**MEASURING:** o arquivo `INBOX/MEASURING` existiu durante cada janela.

**Duração de S2:** a projeção de B2 era 1,2 h e a medida foi 1,91 h, porque a fase de janela cresceu mais que a regra
de extrapolação.
- **Reprojeção de S3:** a janela, limitada pela ingestão, cresce cerca de 2,5× por causa das estações, e auditoria e
  outbox crescem na mesma proporção. Isso dá cerca de 4 a 5 h por campanha.
- É uma estimativa, não uma medida, e fica muito abaixo do teto P3 (120 h).

## 3. Desempenho de leitura

CML em ms. O IC95 é o intervalo t sobre as 5 médias por repetição (gl = 4). Os quantis são limitados a 10 s; nenhum
foi censurado.

| escala | H1 | H2 | h_bdd | baseline | H1-AA | baseline-AA |
|---|---|---|---|---|---|---|
| S0 CML | 4,58 [3,42; 5,75] | 2,56 [2,16; 2,96] | 2,57 [2,17; 2,97] | 2,95 [2,46; 3,45] | 4,05 | 2,36 |
| S1 CML | 34,4 [30,2; 38,7] | 7,45 [6,18; 8,72] | 7,52 [6,11; 8,92] | 6,26 [4,48; 8,04] | 34,3 | 7,56 |
| S2 CML | 206,0 [197,6; 214,4] | 28,5 [27,7; 29,4] | 27,7 [26,2; 29,3] | 26,9 [25,7; 28,2] | 207,9 | 26,8 |
| S2 p50 / p95 / p99 | 200 / 266 / 320 | 26,5 / 38,0 / 51,3 | 25,5 / 36,8 / 42,3 | 25,2 / 35,6 / 41,0 | 202 / 267 / 303 | 24,8 / 35,5 / 42,7 |

QCR = 100%, TR = 0%, erros = 0% e incorretas = 0% em todas as células. Os números completos estão nas Tabelas 1 e 4 de
`TABLES_FOR_ARTICLE.md`.

**Inferência no nível da repetição (D12; Tabela 3):**
- Com 5 repetições, o menor p exato bilateral possível no teste de troca de sinais é 0,0625. Por isso a leitura se faz
  pelo IC e pela consistência entre repetições, não por limiar de significância.
- **H1 contra baseline:** é mais lento em 5/5 repetições nas três escalas, com IC distante de 1 em S1 e S2.
- **S2:** H2 e h_bdd são mais lentos que o baseline em 4/5 repetições, mas o IC inclui 1 nos dois casos; a diferença
  média é de +3% e +6%.
- **S0 e S1:** os ICs de H2 e h_bdd contra o baseline são largos (0,66–1,74) e incluem 1.

**Métricas relativas ao subconjunto (Tabela 4):** o baseline foi o mais rápido da repetição em 4/5 repetições em S1 e
em S2. Em S0, H2 foi o mais rápido em 3/5 e h_bdd em 2/5. Essas razões valem só para este subconjunto de 4 candidatos
e não são regret.

## 4. Ingestão, armazenamento, partições e manutenção

**Ingestão (Tabela 5):**
- **S2:** os projetos de tabela única (H1, baseline e as réplicas A/A) ingerem cerca de 2 460–2 600 ev/s. Os de escrita
  dupla (H2 e h_bdd) ingerem cerca de 1 320–1 330 ev/s, metade, coerente com o dobro de inserções físicas.
- **Comparação com o Step 7:** com o outbox em lotes (D5), a ingestão é de 3,2 a 4,0× a da máquina A em S0 e de 6,9 a
  9,7× em S1. Esses números medem a contabilidade do cliente e **não** são comparáveis com o Step 7.

**Armazenamento:** em S2, cerca de 46 MB vivos por nó nos projetos de tabela única e cerca de 92–93 MB nos de escrita
dupla.

**Latência e tamanho da partição TS3 (Tabela 6):**

| variante | maior partição (MB) S0 → S1 → S2 | CML ms | inclinação log-log CML |
|---|---|---|---|
| H2 | 1,13 → 10,1 → 75,0 | 2,56 → 7,45 → 28,5 | 0,57 |
| h_bdd | 1,13 → 10,1 → 75,0 | 2,57 → 7,52 → 27,7 | 0,57 |
| baseline | 1,13 → 10,1 → 129,6 | 2,95 → 6,26 → 26,9 | 0,47 |

- **Leitura dos resultados:** a latência cresce menos que proporcionalmente ao tamanho da partição. O baseline tem as
  maiores partições em S2 (3 partições de até 130 MB, numa única tabela) e mesmo assim é o mais rápido.
- **Limites:** são 3 pontos por variante, e o tamanho da partição cresce junto com o número de estações. A inclinação é
  descritiva, não um efeito causal do tamanho da partição.
- **Controle:** H1 tem partições ts0 de 0,55–0,65 MB em todas as escalas, e sua latência acompanha o número de
  requisições CQL por leitura (4 → 40 → 400), não o tamanho da partição.
- **Ressalva para S3:** 130 MB já passa do tamanho de partição normalmente recomendado para o Cassandra. Isso é um
  risco a observar em S3 (máquina D), não um efeito medido aqui.

**Telemetria de manutenção (D4; Tabela 7):**
- S0 e S1 não tiveram nenhuma compactação nem flush na janela.
- Em S2, por janela:
  - os projetos de tabela única tiveram 6 flushes (2 por nó) e nenhuma compactação;
  - H2 e h_bdd tiveram 18 flushes e 6 compactações (cerca de 67 MB de entrada) e usaram cerca de o dobro de CPU (330–340 s contra 148–174 s nos 3 nós).
- **Sensibilidade (Tabela 8):** em S0 e S1, o ranking sem janelas com compactação é igual ao ranking com todas as
  janelas, porque nenhuma janela teve compactação. Em S2, todas as janelas de H2 e h_bdd tiveram compactação, então um
  ranking sem compactação **não é identificável** para eles.
- **Interpretação:** a compactação é consequência do projeto (escrita dupla). Pela regra D4, ela faz parte do custo
  medido. A diferença de +3–6% de H2 e h_bdd contra o baseline inclui esse custo e, ainda assim, fica dentro do IC.

## 5. Calibração com a máquina A e o piso A/A

**R5 (B2, descritiva):** o resultado foi DESCRIPTIVE_CONTINUE em S0 e S1, sem inversão além dos pisos e sem P1.

| | S0 | S1 |
|---|---|---|
| τ de Kendall | 0,333 | 0,667 |
| conjunto de empate em A | {baseline, H2} | {baseline, H2, h_bdd} |
| conjunto de empate em B | {baseline, H2, h_bdd} | {baseline, H2, h_bdd} (igual a A) |
| piso A/A em A | 11,5% | 5,5% |
| piso A/A em B | 31,1% | 25,8% |

- A latência em B é de 0,68 a 0,92× a de A, comparando o CML de B com a média de A. A diferença de protocolo (D1/D5)
  não permite atribuí-la à máquina.
- S2 não tem referência em A.

**Por que o piso A/A de B é maior (diagnóstico, Tabelas 2, 9 e 10):**
1. **O piso cai com a escala:** é de 31%, 26% e 2,4% em S0, S1 e S2. Em S0/S1, as latências são de 2 a 8 ms, e
   deslocamentos absolutos de cerca de 0,5 ms entre execuções já viram 10–30%. Em S2, com cerca de 27 ms, o piso é
   menor que o de A em S0/S1.
2. **Efeito da posição na ordem:** em S0, a primeira execução depois do reinício a frio é 20% mais lenta que a média da
   variante [10%; 32%]. Em S2 o efeito é de 3,8% [1,4%; 6,3%]; em S1 não aparece.
3. **Variação entre repetições:** o CV entre repetições em B é maior que em A em S1 (10–23% contra 4–7%). Em S0 é
   parecido (11–20% contra 3–21%).
4. **Pareamento em S0:** baseline-AA ficou 20% mais rápido que o baseline em 5/5 repetições, qualquer que fosse a
   posição. Os snapshots semente dos dois têm o mesmo layout (6 arquivos por nó), então o D6 não explica a diferença.

- A causa da maior variação entre execuções em B **não foi identificada**. Hipóteses não testadas:
  - janela mais curta por causa do D5 (mais leituras concorrentes com a ingestão);
  - estado do cache depois da restauração (D6);
  - diferenças finas do host.
- **Consequência metodológica:** o piso por bootstrap de leituras não mede a variação entre execuções. Por isso a
  inferência principal é a do nível da repetição (D12), e o piso fica como indicador secundário.

## 6. Ameaças à validade

- **Ranking em S2:** a QCR saturada (100%) em S0–S2 faz o R4 depender só do CML, e a diferença entre os três primeiros
  em S2 (≤ 6%) está dentro do IC por repetição.
- **Calibração:** S2 não tem referência na máquina A. A calibração foi feita em S0/S1, onde o piso A/A de B é alto.
- **Compactação:** está confundida com o projeto em S2 (H2 e h_bdd).
- **Partições:** a relação com a latência tem 3 pontos e está confundida com a escala.
- **Ingestão:** sob D5 não é comparável com o Step 7.
- **Monitoramento:** a telemetria de GC vem da amostragem do MaintenanceGuard. Pausas curtas entre amostras não são
  vistas, mas o critério de > 5 s seria visto.
- **Paridade:** as diferenças não críticas com A são kernel −43/−44, Ubuntu 24.04.4/.5 e Docker 29.10 snap/29.1.2 apt
  (`ENV_PARITY_REPORT.md`).

## 7. Artefatos

| caminho | conteúdo |
|---|---|
| `runs/S{0,1,2}_{correctness,campaign}/` | `RAW_RECORDS_tpcx_dl.csv` (todas as leituras, com protocol_version/machine_id/deviation_ids), `CAMPAIGN_STATE.json`, `events.jsonl`, `guard_samples/`, `outboxes/*.gz` |
| `analysis/` | `ANALYSIS_B4.json` e 11 CSVs (resumo, nível de execução, inferência, subconjunto, partições, compactação, telemetria, piso A/A, posição, variabilidade A × B) |
| `calibration/` | R5, R3 e projeção (B2) |
| `TABLES_FOR_ARTICLE.md` | 10 tabelas, com a nota padrão em PT e EN e o parágrafo de método |
| `PROTOCOL_TPCX_DL_FREEZE.json` / `.sha256` | o freeze |
| `outbound/` | pacote enviado a D e pacote de resultados enviado a A |
| `env/` | fingerprint, paridade, HASHES_BEFORE/AFTER/DIFF |
| `INTERRUPTIONS.json` | nenhuma interrupção |
| `monitor/index.html` | estado final do monitor |
| `harness/` | código: `tpcx_dl/` congelado; `analysis_b4.py` e `tables_b4.py` são offline |
