# STEP 11 — Análise unificada (S0–S3, quatro máquinas)

> Máquina A, offline. Lê os resultados do Step 7/8D e das campanhas Step 10 de A, B, C e D; escreve só em `step11_unified_analysis/`. Nada foi commitado nem enviado ao GitHub. Hashes antes/depois: `manifests/HASHES_BEFORE.json`, `manifests/HASHES_AFTER.json`; entradas com SHA-256: `manifests/INPUTS.json`.

## Protocolo e desvios em relação ao Step 7

| ID | Mudança | Benchmark | Natureza |
|---|---|---|---|
| D1 | Deadline lógico por consulta (TPCx 10 s; TSBS 60 s pela regra R1), com censura e as métricas QCR, TR, CML e quantis limitados | ambos | protocolo novo |
| D2 | Subconjunto de variantes: TPCx 6, TSBS 8 | ambos | escopo; sem regret global |
| D3 | Rodadas do TSBS: 6 em S2 e 3 em S3 (regra R2 não atingida; limitação declarada) | TSBS | escopo |
| D4 | Compactação e flush da keyspace medida permitidos e registrados | TPCx | regra de admissão |
| D5 | Outbox gravado em lotes (mutações enviadas ao Cassandra idênticas) | TPCx | contabilidade do cliente |
| D6 | Estado semente restaurado de snapshot por variante (hash registrado) | TPCx | preparação |
| D7 | DROP das keyspaces de execuções novas concluídas, depois do hash e da auditoria | TPCx | ambiente |
| D8 | Oráculo em lotes calculado uma vez por consulta e conferência pós-janela de todas as respostas | TSBS | momento da validação |
| D9 | Aquecimento de 1 rodada, sujeito ao deadline | TSBS | preparação |
| D10 | TSBS S3 só na coorte natural (alinhada em S0–S2) | TSBS | escopo |
| D11 | S2 e S3 em máquinas diferentes (A, B, C, D), réplicas com mesmo hardware, imagem (digest) e configuração, com calibração em S0/S1 | ambos | ambiente |
| D12 | Inferência principal no nível da repetição (hierárquica) | ambos | análise |

Parte 1 usa o protocolo do Step 7 sem desvios. Parte 2: TSBS-DL-1.0 (D1–D3, D8, D9, D11, D12; D10 em S3) e TPCX-DL-1.0 (D1, D2, D4–D7, D11, D12). Justificativas: `PROTOCOL_DEVIATIONS.md` em cada pasta `step10_*`.

## 1. Escopo e fontes

| parte | benchmark / escalas | máquina | protocolo | fonte |
|---|---|---|---|---|
| 1 | IoT S0–S3; TPCx S0–S1; TSBS S0–S1 | A | Step 7 (exaustivo) | `step07_performance/analysis`, ressalvas `step08d_scientific_audit` |
| 2 | TPCx S0, S1, S2 | B | TPCX-DL-1.0 | `step10_tpcx_S2_hostB` |
| 2 | TPCx S0, S1, S3 | D | TPCX-DL-1.0 | `step10_tpcx_S3_hostD` |
| 2 | TSBS S1 (piloto), S2 natural + alinhada | A | TSBS-DL-1.0 | `step10_tsbs_deadline` |
| 2 | TSBS S1 (calibração), S3 natural | C | TSBS-DL-1.0 | `step10_tsbs_S3_hostC` |

## 2. Parte 1 — Exhaustive design-space evaluation

| benchmark | escala | |universo| | |HBench| | DSR | regret global | Ibest | Ibest (A/A) | Inear (≤ 5 %) | rank 1 no empate | retenção de Pareto | piso A/A |
|---|---|---|---|---|---|---|---|---|---|---|---|
| IoT | S0 | 3 | 1 | 66,7 % | 0,00 % | sim | sim | sim | sim | 0,50 | 1,5 % |
| IoT | S1 | 3 | 1 | 66,7 % | 0,00 % | sim | sim | sim | sim | 1,00 | 1,0 % |
| IoT | S2 | 3 | 1 | 66,7 % | 0,00 % | sim | sim | sim | sim | 1,00 | 1,4 % |
| IoT | S3 | 3 | 1 | 66,7 % | 0,00 % | sim | sim | sim | sim | 1,00 | 0,8 % |
| TPCx | S0 | 9 | 2 | 77,8 % | 0,00 % | sim | sim | sim | não | 0,50 | 11,5 % |
| TPCx | S1 | 9 | 2 | 77,8 % | 1,30 % | não | sim | sim | não | 0,40 | 5,5 % |
| TSBS natural | S0 | 24 | 5 | 79,2 % | 1,37 % | não | sim | sim | sim | 0,00 | 4,6 % |
| TSBS natural | S1 | 24 | 5 | 79,2 % | 1,23 % | não | sim | sim | sim | 0,00 | 2,6 % |
| TSBS alinhada | S0 | 24 | 5 | 79,2 % | 0,00 % | sim | sim | sim | sim | 0,57 | 3,6 % |
| TSBS alinhada | S1 | 24 | 5 | 79,2 % | 0,00 % | sim | sim | sim | sim | 0,60 | 3,6 % |

Definições (Parte 1): **regret global** = menor latência de decisão no HBench / melhor latência do universo − 1; **Ibest** = o melhor medido (estimativa pontual) pertence ao HBench (Ibest = sim ⇔ regret = 0); **Ibest (A/A)** = algum membro do HBench está no conjunto de empate com o melhor (teste pareado contra o piso A/A do Step 7); **Inear** = algum membro do HBench a ≤ 5 % do melhor; **rank 1 no empate** = o rank 1 analítico do HBench está no conjunto de empate (coluna `top1_within_noise` do Step 7, que não é Ibest). Fonte: `step07_performance/analysis` e a recomputação independente `step08_final_analysis/statistical_analysis/PRESERVATION_AUDIT.csv` (valores conferidos no build).  
*Definitions (Part 1):* **global regret** = best HBench decision latency / best latency in the universe − 1; **Ibest** = the measured best (point estimate) is in HBench (Ibest = yes ⇔ regret = 0); **Ibest (A/A)** = some HBench member is in the tie set of the best (paired test against the Step 7 A/A floor); **Inear** = some HBench member within 5 % of the best; **rank 1 tied** = HBench analytical rank 1 is in the tie set (Step 7 column `top1_within_noise`, which is not Ibest).

- **Regret global:** 0 em IoT (todas as escalas), TPCx S0 e TSBS alinhada; 1,3 % em TPCx S1 e 1,2–1,4 % em TSBS natural, sempre abaixo do piso A/A da célula; Inear = sim em todas as células.
- **Ibest:** o melhor medido está no HBench em IoT (S0–S3), TPCx S0 e TSBS alinhada (S0, S1), onde o regret é 0; não está em TPCx S1 nem em TSBS natural (S0, S1). Nesses três casos, um membro do HBench está no conjunto de empate com o melhor (Ibest (A/A) = sim) e a ≤ 5 %; o regret (1,2–1,4 %) fica abaixo do piso A/A de cada célula (2,6–5,5 %).
- **Rank 1 analítico:** fica no conjunto de empate com o melhor em IoT e no TSBS (as duas coortes), mas não no TPCx (S0 e S1). No TPCx S0, o melhor está no HBench (regret 0), mas não é o rank 1. Por isso a coluna "rank 1 no empate" (`top1_within_noise` do Step 7) não deve ser lida como Ibest.
- **Pareto:** retenção 0 em TSBS natural (8D: não é ruído, vem do armazenamento, +8,1 %); 0,4–0,6 em TPCx e TSBS alinhada; 1,0 em IoT S1–S3.
- **Ressalvas 8D mantidas:** o HBench IoT não é mais rápido que a referência otimizada para Q8; seguir só o rank analítico 1 no TPCx não dá desempenho próximo do melhor (regret 71,4 % / 377,1 %); a estabilidade entre escalas (DStR = 1) vale com ressalvas.

## 3. Parte 2 — Large-scale selected-schema evaluation

### 3.1 TPCx S0–S3 (B e D; deadline 10 s)

- **Integridade:** QCR 100 % em todas: sim; TR 0 %: sim; erros 0: sim; incorretas 0: sim. Nenhuma leitura chegou ao deadline; nenhum quantil censurado.
- **H1 (uma requisição por série) se afasta com a escala:** CML/baseline = 1,55× (S0, B), 5,50× (S1, B), 7,65× (S2, B), 7,92× (S3, D).
- **Critério de empate do TPCx (o mesmo em todas as escalas):** IC 95 % por repetição da razão de CML contra o baseline (D12); há empate quando o IC inclui 1. O piso A/A por bootstrap de leituras (Tabela 6) é só descritivo.
- **H2, h_bdd6 e baseline:** juntos em todas as escalas (dentro de 6 %); empatados em S0 e S1 nas duas máquinas e em S2 (B) (ICs incluem 1); só em S3 (D) o empate se desfaz.
  - S2 (B): h_bdd/baseline = 1,029 [0,967; 1,095] e H2/baseline = 1,059 [0,992; 1,130] (ICs incluem 1). O piso de leituras (2,4 %) deixaria só o baseline, mas não é o critério; B registra que esse piso subestima a variação entre execuções.
  - S3 (D): pelo mesmo critério, o empate se desfaz: baseline 66,8 ms < H2 68,7 ms < h_bdd6 70,4 ms; H2/baseline = 1,028 [1,015; 1,042] e h_bdd6/baseline = 1,053 [1,032; 1,078] (ICs acima de 1). O piso de leituras (1,85 %) concorda, mas não é o critério.
- **Custo das variantes TS3 está na escrita:** H2 e h_bdd6 fazem escrita dupla, ingerem cerca de metade (≈1 270–1 330 contra ≈2 390–2 600 ev/s) e usam cerca do dobro de CPU. Em S2 (B) só elas compactaram na janela (6 por janela); em S3 (D) todas as janelas tiveram compactação (18 por janela nelas contra 6 nas de tabela única) (D4).
- **Tamanho de partição:** não encontramos degradação associada ao tamanho de partição dentro de S3 (D): com partições TS3 de até ~322 MB, ρ de Spearman 0,03–0,08 entre latência e tamanho, mas esse tamanho é estimado por leitura (crescimento linear até o tamanho final), não medido. Entre escalas (B), a CML cresce com a maior partição (inclinação log-log 0,47–0,57 em S0–S2, só 3 pontos); esse efeito não se separa do crescimento do volume de dados.

### 3.2 TSBS S2 (A) e S3 (C); deadline 60 s

- **S2 (A), 5/5 repetições válidas, 0 incorretas:** H1–H5, Raw e H1-AA com QCR 100 % nas duas coortes. A referência B tem QCR 87,7 % (natural) e 89,8 % (alinhada); seus timeouts estão em Q15 (100 %), Q14 e Q12.
- **Coorte natural S2:** H1–H5 e Raw empatados (CML 8,14–8,24 s; piso A/A 2,0 %); B 12,70 s.
- **Coorte alinhada S2:** H1–H5 3,85–4,19 s contra Raw 8,18 s e B 11,76 s; nas classes de população inteira AQ10–AQ12 e AQ16 as variantes H são 5–40× mais rápidas que Raw.
- **Crescimento S1→S2 (mesma máquina e protocolo):** ~9,6× na CML natural das variantes H/Raw, coerente com o crescimento da população consultada (×10 hosts).
- **S3 (C), coorte natural (D10):** ordem R4 (melhor → pior) H2 > H3 > H4 > H1 > H5 > Raw > B; empate com o melhor {H1, H2, H3, H4, H5, Raw}; piso A/A 1,9 %; 5/5 repetições válidas (mais 1 janela descartada pelo guard de isolamento e repetida); 0 incorretas.
- **Em S3 o deadline domina:** as classes de população inteira NQ11, NQ12, NQ14 e NQ15 ficam 100 % censuradas em todas as variantes e NQ16 60 %; NQ10 só tem timeouts em B (20 %). Por isso QCR é 71,25 % em H1–H5, Raw e H1-AA e 70,0 % em B, e a CML (21,0–21,5 s) é dominada pelas consultas censuradas (60 s cada); p95 e p99 agregados caem no deadline (censurados, limites inferiores). As variantes H e Raw diferem menos que o piso A/A; B só se separa pela QCR (NQ10).
- **QCR/TR em S3:** H1 QCR 71,2 % / TR 28,8 %; H2 QCR 71,2 % / TR 28,8 %; H3 QCR 71,2 % / TR 28,8 %; H4 QCR 71,2 % / TR 28,8 %; H5 QCR 71,2 % / TR 28,8 %; Raw QCR 71,2 % / TR 28,8 %; B QCR 70,0 % / TR 30,0 %; H1-AA QCR 71,2 % / TR 28,8 %.
- **Crescimento S2→S3 (entre máquinas, D11; ≥ = limite inferior, † = censurado nas duas escalas, sem limite):** bruto H1 ≥ 2,60×, H2 ≥ 2,55×, H3 ≥ 2,55×, H4 ≥ 2,59×, H5 ≥ 2,59×, Raw ≥ 2,60×, B 1,69× †, H1-AA ≥ 2,60× (a CML de S3 é truncada em 60 s nas classes censuradas; nas variantes H e Raw, sem timeouts em S2, a razão é limite inferior; em B, censurado nas duas escalas, a razão não é limite e não mede crescimento); calibrado pela razão C/A do piloto S1: H1 ≥ 2,55×, H2 ≥ 2,57×, H3 ≥ 2,63×, H4 ≥ 2,73×, H5 ≥ 2,66×, Raw ≥ 2,62×, B 1,59× †, H1-AA ≥ 2,69×.

### 3.3 Calibração entre máquinas (R5)

| benchmark | escala | coorte | par | τ-b | razão CML mediana | empate (esta / ref.) |
|---|---|---|---|---|---|---|
| TPCx | S0 | — | B vs A (Step 7) | 0,33 | 0,774 | {H2, baseline, h_bdd6} / {H2, baseline} |
| TPCx | S0 | — | D vs B | 0,67 | 1,045 | {H2, baseline, h_bdd6} / {H2, baseline, h_bdd6} |
| TPCx | S0 | — | D vs A (Step 7) | 0,00 | 0,857 | {H2, baseline, h_bdd6} / {H2, baseline} |
| TPCx | S1 | — | B vs A (Step 7) | 0,67 | 0,833 | {H2, baseline, h_bdd6} / {H2, baseline, h_bdd6} |
| TPCx | S1 | — | D vs B | 0,33 | 1,019 | {H2, baseline, h_bdd6} / {H2, baseline, h_bdd6} |
| TPCx | S1 | — | D vs A (Step 7) | 0,00 | 0,798 | {H2, baseline, h_bdd6} / {H2, baseline, h_bdd6} |
| TSBS | S1 (piloto) | natural | C vs A (mesmo protocolo, piloto S1) | 0,24 | 0,983 (0,95–1,06) | — |
| TSBS | S1 (piloto) | aligned | C vs A (mesmo protocolo, piloto S1) | 0,90 | 0,952 (0,92–1,00) | — |

- **TPCx:** B e D reproduzem o conjunto de empate {baseline, H2, h_bdd6} em S0 e S1; as ordens estritas dentro do empate variam (τ baixo) porque os pisos A/A em S0/S1 são largos (12–31 %). Nenhuma inversão além dos pisos (R5 = DESCRIPTIVE_CONTINUE).
- **Paridade:** B, C e D com 0 diferenças críticas (digest, versão, CPU, cpusets, memória, swap); diferenças não críticas registradas (versão do Docker; em C também versão menor do Ubuntu e Java do host, que não é usado).
- **TSBS C vs A (piloto S1, mesmo protocolo):** razão de CML perto de 1 (mediana 0,97, faixa 0,92–1,06, 8 variantes); τ-b sobre as 7 variantes sem H1-AA: alta na coorte alinhada e baixa na natural, onde H1–H5 e Raw ficam dentro do piso A/A (A ≈3,5 %, C ≈8 % no piloto), ou seja, a ordem natural é um empate nas duas máquinas e não uma inversão; B é o pior nas duas máquinas e coortes; o critério R1 dá o mesmo resultado em A e C.

## 4. Ameaças à validade

- **Máquinas diferentes (D11):** S2 e S3 vêm de máquinas réplicas distintas. A paridade crítica foi verificada; no TPCx, D e B (mesmo protocolo) diferem pouco (razão mediana de CML 1,02–1,05), enquanto B e D contra A ficam em 0,77–0,86, comparação que mistura máquina e protocolo (Step 7 sem deadline e com outbox congelado). Efeitos residuais de máquina não são eliminados. O crescimento S2→S3 do TSBS mistura escala e máquina; por isso é apresentado bruto e calibrado pela razão C/A do piloto S1.
- **Protocolo novo (D1–D12):** os números da Parte 2 não são comparáveis diretamente com os da Parte 1; o deadline censura a cauda (no TSBS S2 os timeouts se concentram na referência B; em S3, em cinco classes de população inteira de todas as variantes), e a ordem R4 é uma regra nova, não o ranking original.
- **Subconjunto (D2):** a Parte 2 não permite regret global, Ibest/Inear globais nem Pareto global; uma variante fora do subconjunto pode ser melhor em S2/S3.
- **Rodadas reduzidas (D3):** a regra R2 (estabilidade com menos rodadas) não foi atingida em A2; S2 com 6 e S3 com 3 rodadas por repetição; a inferência por repetição (n = 5) tem IC largo quando o ruído entre repetições é alto.
- **TPCx (D4–D7):** compactação durante a janela faz parte do custo das variantes de escrita dupla e não pode ser separada do efeito do projeto; a ingestão em ev/s mede a contabilidade do cliente com outbox em lotes e não é comparável com o Step 7.
- **Tamanho de partição:** em D, o tamanho por leitura é estimado (linear no workload), não medido por leitura.
- **Coorte alinhada em S3 (D10):** não medida; conclusões de S3 valem só para a coorte natural.
- **Censura em S3:** com deadline de 60 s, cinco classes de população inteira ficam total ou parcialmente censuradas em todas as variantes; a CML de S3 é limite inferior, o crescimento S2→S3 é limite inferior nas variantes H e Raw e não é limite em B (censurado também em S2), e esses números não distinguem as variantes nessas classes. O deadline foi fixado antes (regra R1) e não foi alterado depois dos resultados (R6).
- **Integridade:** todas as respostas concluídas foram conferidas (oráculo D8 no TSBS; auditoria de todas as tabelas físicas no TPCx); 0 incorretas. Nenhum artefato anterior foi alterado (guarda de hashes).

## 5. Arquivos

- `TABLES_FOR_ARTICLE.md` — tabelas do artigo com nota PT/EN, parágrafo de método e tabela D1–D12.
- `tables/*.csv` — P1_EXHAUSTIVE_DESIGN_SPACE, P1_BEST_IDENTITY_ACROSS_SCALES, P2_TPCX_METRICS, P2_TPCX_MAINTENANCE, P2_TSBS_METRICS, P2_TSBS_GROWTH, P2_TSBS_STORAGE, P2_TSBS_CLASS_TABLE, P2_SUBSET_RELATIVE, P2_CALIBRATION_BETWEEN_MACHINES (todas com protocol_version, machine_id e deviation_ids).
- `code/build11.py`, `code/integrity11.py`; `manifests/`.
