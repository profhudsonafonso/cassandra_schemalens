# TABLES FOR ARTICLE — Step 11 (análise unificada, máquina A)

Todas as tabelas trazem `protocol_version`, `machine_id` e `deviation_ids` nos CSVs de `tables/`. Desvios D1–D12: Seção 3 de `prompts_escalas_S2_S3_v5.md` (resumo no fim deste arquivo).

## Parte 1 — Exhaustive design-space evaluation (S0/S1; IoT S0–S3)

### Tabela 1. Avaliação exaustiva do espaço de projeto (Step 7, máquina A)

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

Ressalvas da auditoria 8D: IoT: o HBench não é mais rápido que a referência otimizada para Q8 (8D: NOT_SUPPORTED); latência estável com armazenamento ×921,6–956,5; TPCx: seguir só o rank analítico 1 dá regret 71,4 % (S0) / 377,1 % (S1) (8D: NOT_SUPPORTED); TPCx S2 do Step 7 = FAILED_INFRASTRUCTURE; TSBS alinhada: membro do HBench indistinguível do melhor medido (8D: SUPPORTED_WITH_QUALIFICATION); TSBS natural: retenção de Pareto 0 não é explicada por ruído (leitura 1,2 %, dentro do piso; armazenamento 8,1 %) (8D).

*Nota:* Medido no protocolo exaustivo original (Step 7, máquina A, sem deadline); métricas globais sobre o universo medido completo; ressalvas da auditoria 8D indicadas.  
*Note:* Measured under the original exhaustive protocol (Step 7, machine A, no deadline); global metrics over the complete measured universe; 8D audit qualifications indicated.

### Tabela 2. Identidade do melhor medido entre escalas (Step 7)

| benchmark | transição | melhor preservado |
|---|---|---|
| IoT | S0->S1 | sim |
| IoT | S0->S2 | sim |
| IoT | S0->S3 | sim |
| TPCx | S0->S1 | não |
| TSBS natural | S0->S1 | não |
| TSBS alinhada | S0->S1 | sim |

*Nota:* Medido no protocolo exaustivo original (Step 7, máquina A, sem deadline); métricas globais sobre o universo medido completo; ressalvas da auditoria 8D indicadas.  
*Note:* Measured under the original exhaustive protocol (Step 7, machine A, no deadline); global metrics over the complete measured universe; 8D audit qualifications indicated.

## Parte 2 — Large-scale selected-schema evaluation (S0–S3 sob deadline)

### Tabela 3. TPCx S0–S3 (máquinas B e D; deadline 10 s): CML ms [IC t 95 % por repetição], QCR = 100 % e TR = 0 % em todas as células

| máquina | escala | H1 | H2 | h_bdd6 | baseline | H1-AA | baseline-AA |
|---|---|---|---|---|---|---|---|
| B | S0 | 4,58 [3,42; 5,74] | 2,56 [2,16; 2,96] | 2,57 [2,17; 2,97] | 2,95 [2,46; 3,45] | 4,05 [3,45; 4,65] | 2,36 [2,03; 2,70] |
| B | S1 | 34,42 [30,15; 38,69] | 7,45 [6,18; 8,71] | 7,52 [6,11; 8,92] | 6,26 [4,48; 8,04] | 34,32 [28,31; 40,32] | 7,56 [6,41; 8,72] |
| B | S2 | 206,01 [197,62; 214,41] | 28,52 [27,67; 29,36] | 27,72 [26,19; 29,25] | 26,94 [25,69; 28,20] | 207,91 [204,28; 211,54] | 26,75 [26,08; 27,42] |
| D | S0 | 5,25 [4,65; 5,86] | 2,73 [2,43; 3,02] | 2,58 [2,27; 2,96] | 3,02 [2,60; 3,47] | 4,38 [4,03; 4,71] | 2,55 [2,23; 2,88] |
| D | S1 | 38,91 [36,72; 41,25] | 6,60 [5,95; 7,38] | 6,82 [6,31; 7,49] | 7,07 [6,54; 7,66] | 41,28 [37,74; 44,25] | 7,64 [6,70; 8,58] |
| D | S3 | 529,48 [527,59; 531,03] | 68,74 [68,43; 69,15] | 70,39 [69,64; 71,14] | 66,85 [65,99; 67,71] | 525,87 [521,49; 530,48] | 67,38 [66,50; 68,30] |

QCR/TR/erros/incorretas: QCR 100 % em todas: sim; TR 0 %: sim; erros 0: sim; incorretas 0: sim.

*Nota:* Medido no protocolo com deadline limitado (TPCX-DL-1.0; desvios D1, D2, D4–D7, D11, D12); não diretamente comparável com o protocolo exaustivo S0/S1.  
*Note:* Measured under the bounded-deadline protocol (TPCX-DL-1.0; deviations D1, D2, D4–D7, D11, D12); not directly comparable with the exhaustive S0/S1 protocol.

### Tabela 4. TPCx em S2 (B) e S3 (D): caudas limitadas, ingestão, armazenamento e partição

| máquina | escala | variante | p50 / p95 / p99 ms | ingestão ev/s | vivos MB/nó | maior partição MB | compactações/janela |
|---|---|---|---|---|---|---|---|
| B | S2 | H1 | 199,7 / 266,2 / 319,8 | 2.458 | 46,8 | 0,7 | 0,0 |
| B | S2 | H2 | 26,5 / 38,0 / 51,3 | 1.317 | 92,5 | 75,0 | 6,0 |
| B | S2 | h_bdd6 | 25,5 / 36,8 / 42,3 | 1.330 | 93,3 | 75,0 | 6,0 |
| B | S2 | baseline | 25,2 / 35,6 / 41,0 | 2.600 | 45,5 | 129,6 | 0,0 |
| D | S3 | baseline | 66,5 / 78,9 / 86,5 | 2.389 | 113,0 | 268,7 | 6,0 |
| D | S3 | H1 | 517,2 / 660,0 / 730,8 | 2.300 | 117,2 | 0,5 | 6,0 |
| D | S3 | H2 | 68,0 / 80,4 / 88,2 | 1.267 | 230,4 | 322,4 | 18,0 |
| D | S3 | h_bdd6 | 69,3 / 82,1 / 95,8 | 1.272 | 232,6 | 322,4 | 18,0 |

*Nota:* Medido no protocolo com deadline limitado (TPCX-DL-1.0; desvios D1, D2, D4–D7, D11, D12); não diretamente comparável com o protocolo exaustivo S0/S1.  
*Note:* Measured under the bounded-deadline protocol (TPCX-DL-1.0; deviations D1, D2, D4–D7, D11, D12); not directly comparable with the exhaustive S0/S1 protocol.

### Tabela 5. TSBS S2 (máquina A, coortes natural e alinhada) e S3 (máquina C, coorte natural; D10); deadline 60 s

| máquina | escala | coorte | H1 | H2 | H3 | H4 | H5 | Raw | B | H1-AA |
|---|---|---|---|---|---|---|---|---|---|---|
| A | S1 (piloto) | natural | 0,850 s | 0,853 s | 0,851 s | 0,850 s | 0,849 s | 0,840 s | 1,556 s | 0,859 s |
| A | S2 | natural | 8,151 s | 8,234 s | 8,238 s | 8,142 s | 8,212 s | 8,167 s | 12,700 s · QCR 87,7 % | 8,083 s |
| C | S3 | natural | 21,160 s · QCR 71,2 % | 20,986 s · QCR 71,2 % | 21,029 s · QCR 71,2 % | 21,050 s · QCR 71,2 % | 21,260 s · QCR 71,2 % | 21,271 s · QCR 71,2 % | 21,470 s · QCR 70,0 % | 20,979 s · QCR 71,2 % |
| A | S1 (piloto) | aligned | 0,427 s | 0,467 s | 0,442 s | 0,429 s | 0,436 s | 0,845 s | 1,471 s | 0,432 s |
| A | S2 | aligned | 3,908 s | 4,192 s | 3,861 s | 3,863 s | 3,850 s | 8,183 s | 11,764 s · QCR 89,8 % | 3,977 s |

Células: CML (média por repetição, s); QCR mostrado quando < 100 %. Erros e incorretas: erro máximo 0,0 %, incorretas máximo 0,0 %.

*Nota:* Medido no protocolo com deadline limitado (TSBS-DL-1.0; desvios D1–D3, D8–D12); não diretamente comparável com o protocolo exaustivo S0/S1.  
*Note:* Measured under the bounded-deadline protocol (TSBS-DL-1.0; deviations D1–D3, D8–D12); not directly comparable with the exhaustive S0/S1 protocol.

### Tabela 6. Métricas relativas ao subconjunto (ordem R4, conjunto de empate com o melhor e piso A/A); não são regret global (D2)

| benchmark | máquina | escala | coorte | ordem R4 | empate (critério principal, D12) | empate pelo piso de leituras (descritivo) | piso A/A |
|---|---|---|---|---|---|---|---|
| TPCx | B | S0 | — | H2 > h_bdd6 > baseline > H1 | {H2, h_bdd6, baseline} | {H2, h_bdd6, baseline} | 31,1 % |
| TPCx | B | S1 | — | baseline > H2 > h_bdd6 > H1 | {baseline, H2, h_bdd6} | {baseline, H2, h_bdd6} | 25,8 % |
| TPCx | B | S2 | — | baseline > h_bdd6 > H2 > H1 | {baseline, h_bdd6, H2} | {baseline} | 2,4 % |
| TPCx | D | S0 | — | h_bdd6 > H2 > baseline > H1 | {h_bdd6, H2, baseline} | {h_bdd6, H2, baseline} | 24,6 % |
| TPCx | D | S1 | — | H2 > h_bdd6 > baseline > H1 | {H2, h_bdd6, baseline} | {H2, h_bdd6, baseline} | 12,3 % |
| TPCx | D | S3 | — | baseline > H2 > h_bdd6 > H1 | {baseline} | {baseline} | 1,9 % |
| TSBS | A | S2 | natural | H4 > H1 > Raw > H5 > H2 > H3 > B | {H4, H1, Raw, H5, H2, H3} | — | 2,0 % |
| TSBS | A | S2 | aligned | H5 > H3 > H4 > H1 > H2 > Raw > B | {H5, H3, H4, H1} | — | 3,6 % |
| TSBS | C | S3 | natural | H2 > H3 > H4 > H1 > H5 > Raw > B | {H2, H3, H4, H1, H5, Raw} | — | 1,9 % |

O critério de empate é o mesmo em todas as escalas de cada benchmark e foi fixado antes dos resultados: no TPCx, IC 95 % por repetição da razão contra o baseline; no TSBS, o veredito TIE do analisador congelado (bootstrap pareado sobre as 5 repetições). No TPCx, o piso por bootstrap de leituras é só descritivo.  
*The tie criterion is the same at every scale of each benchmark and was fixed before the results: for TPCx, the repetition-level 95 % CI of the ratio vs baseline; for TSBS, the frozen analyzer TIE verdict (paired bootstrap over the 5 repetitions). For TPCx, the read-level bootstrap floor is descriptive only.*

*Nota:* Medido nos protocolos com deadline limitado (TPCX-DL-1.0 / TSBS-DL-1.0; desvios D1–D12 conforme a coluna deviation_ids); não diretamente comparável com o protocolo exaustivo S0/S1.  
*Note:* Measured under the bounded-deadline protocols (TPCX-DL-1.0 / TSBS-DL-1.0; deviations D1–D12 as listed in deviation_ids); not directly comparable with the exhaustive S0/S1 protocol.

### Tabela 7. Calibração entre máquinas (R5; mesmo protocolo em S0/S1)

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

Paridade de ambiente: B 0 diferenças críticas (7 não críticas); D 0 críticas (3 não críticas); C: 0 críticas (4 não críticas: versão menor do Ubuntu, Docker 29.x, memória total do host com diferença < 0,01 %, Java do host não usado).

*Nota:* Medido nos protocolos com deadline limitado (TPCX-DL-1.0 / TSBS-DL-1.0; desvios D1–D12 conforme a coluna deviation_ids); não diretamente comparável com o protocolo exaustivo S0/S1.  
*Note:* Measured under the bounded-deadline protocols (TPCX-DL-1.0 / TSBS-DL-1.0; deviations D1–D12 as listed in deviation_ids); not directly comparable with the exhaustive S0/S1 protocol.

### Tabela 8. Crescimento da CML entre escalas (TSBS, coorte natural; S2→S3 entre máquinas, bruto e calibrado por C/A em S1). S3/S2 é limite inferior (≥): a CML de S3 é truncada em 60 s

| variante | S1 (A) s | S2 (A) s | S2/S1 | S3 (C) s | S3/S2 bruto (limite inferior) | S3/S2 calibrado (limite inferior) | TR S3 % |
|---|---|---|---|---|---|---|---|
| H1 | 0,850 | 8,151 | 9,59 | 21,160 | ≥ 2,60 | ≥ 2,55 | 28,8 |
| H2 | 0,853 | 8,234 | 9,65 | 20,986 | ≥ 2,55 | ≥ 2,57 | 28,8 |
| H3 | 0,851 | 8,238 | 9,68 | 21,029 | ≥ 2,55 | ≥ 2,63 | 28,8 |
| H4 | 0,850 | 8,142 | 9,57 | 21,050 | ≥ 2,59 | ≥ 2,73 | 28,8 |
| H5 | 0,849 | 8,212 | 9,68 | 21,260 | ≥ 2,59 | ≥ 2,66 | 28,8 |
| Raw | 0,840 | 8,167 | 9,72 | 21,271 | ≥ 2,60 | ≥ 2,62 | 28,8 |
| B | 1,556 | 12,700 | 8,16 | 21,470 | 1,69 † | 1,59 † | 30,0 |
| H1-AA | 0,859 | 8,083 | 9,41 | 20,979 | ≥ 2,60 | ≥ 2,69 | 28,8 |

≥: limite inferior. Em S3, 28,75 % das consultas das variantes H e Raw chegam ao deadline e contam 60 s; como elas não têm timeouts em S2, a razão S3/S2 subestima o crescimento real. †: B tem consultas censuradas nas duas escalas (12,3 % em S2, 30 % em S3); a razão 1,69× compara duas médias truncadas e não é limite em nenhum sentido, então não deve ser lida como crescimento de B. S2→S3 também mistura escala e máquina (D11).  
*≥: lower bound. At S3, 28.75 % of H and Raw queries hit the deadline and count as 60 s; since these variants have no timeouts at S2, the S3/S2 ratio understates the true growth. †: B is censored at both scales (12.3 % at S2, 30 % at S3); its 1.69× ratio compares two truncated means and is not a bound in either direction, so it must not be read as B's growth. S2→S3 also mixes scale and machine (D11).*

*Nota:* Medido no protocolo com deadline limitado (TSBS-DL-1.0; desvios D1–D3, D8–D12); não diretamente comparável com o protocolo exaustivo S0/S1.  
*Note:* Measured under the bounded-deadline protocol (TSBS-DL-1.0; deviations D1–D3, D8–D12); not directly comparable with the exhaustive S0/S1 protocol.

### Tabela 9. Armazenamento TSBS (vivos, 3 réplicas) e maior partição

| máquina | escala | variante | bytes vivos (soma dos nós) | du 3 réplicas | maior partição (bytes) | escritas |
|---|---|---|---|---|---|---|
| A | S2 | B | 408.817.334 | 408.854.198 | 3.973 | 8.640.000 |
| A | S2 | H1 | 315.824.091 | 315.910.107 | 785.939 | 8.784.216 |
| A | S2 | H1-AA | 316.061.091 | 316.147.107 | 785.939 | 8.784.216 |
| A | S2 | H2 | 315.853.314 | 315.914.754 | 785.939 | 8.784.000 |
| A | S2 | H3 | 377.177.925 | 377.288.517 | 943.127 | 10.224.216 |
| A | S2 | H4 | 417.386.005 | 417.496.597 | 654.949 | 9.648.216 |
| A | S2 | H5 | 478.356.920 | 478.492.088 | 943.127 | 11.088.216 |
| A | S2 | Raw | 292.915.107 | 292.951.971 | 5.722 | 8.640.000 |
| C | S3 | B | 4.198.473.823 | 4.198.518.879 | 3.973 | 86.400.000 |
| C | S3 | H1 | 3.219.835.281 | 3.219.921.297 | 7.007.506 | 87.840.216 |
| C | S3 | H1-AA | 3.219.986.269 | 3.220.072.285 | 5.839.588 | 87.840.216 |
| C | S3 | H2 | 3.220.057.977 | 3.220.119.417 | 5.839.588 | 87.840.000 |
| C | S3 | H3 | 3.843.152.520 | 3.843.263.112 | 7.007.506 | 102.240.216 |
| C | S3 | H4 | 4.228.437.857 | 4.228.548.449 | 7.007.506 | 96.480.216 |
| C | S3 | H5 | 4.852.652.822 | 4.852.787.990 | 7.007.506 | 110.880.216 |
| C | S3 | Raw | 2.966.163.417 | 2.966.200.281 | 5.722 | 86.400.000 |

*Nota:* Medido no protocolo com deadline limitado (TSBS-DL-1.0; desvios D1–D3, D8–D12); não diretamente comparável com o protocolo exaustivo S0/S1.  
*Note:* Measured under the bounded-deadline protocol (TSBS-DL-1.0; deviations D1–D3, D8–D12); not directly comparable with the exhaustive S0/S1 protocol.

## Nota padrão das tabelas / Standard table note

- **PT:** "Medido nos protocolos com deadline limitado (TSBS-DL-1.0: D1–D3, D8–D12; TPCX-DL-1.0: D1, D2, D4–D7, D11, D12); não diretamente comparável com o protocolo exaustivo S0/S1."
- **EN:** "Measured under the bounded-deadline protocol (TSBS-DL-1.0; deviations D1–D3, D8–D12 / TPCX-DL-1.0; deviations D1, D2, D4–D7, D11, D12); not directly comparable with the exhaustive S0/S1 protocol."

## Parágrafo de método (PT)

A avaliação tem duas partes. A primeira (*exhaustive design-space evaluation*) usa o protocolo original do Step 7 na máquina A: todas as implantações viáveis de IoT (S0–S3), TPCx e TSBS (S0–S1) foram medidas sem deadline, o que permite regret, Ibest, Inear e retenção de Pareto globais. A segunda (*large-scale selected-schema evaluation*) mede um subconjunto congelado de variantes (TPCx 6, TSBS 8, incluindo réplicas A/A; D2) em S0–S3 sob um deadline lógico por consulta que cobre o plano de consulta inteiro (TPCx 10 s, TSBS 60 s pela regra pré-declarada R1; D1). Uma consulta que não termina no deadline é um timeout censurado em T: entra na CML (média de min(t, T)) e nos quantis limitados, nunca é imputada, e nenhuma nova requisição é enviada depois do deadline; o trabalho residual é drenado fora da latência. As métricas são QCR, TR, taxa de erros, taxa de incorretas e CML, com pesos uniformes por classe. No TSBS, o oráculo é calculado uma vez, em lotes, e toda resposta concluída é conferida depois da janela (D8); há uma rodada de aquecimento sob o deadline (D9) e 6 rodadas em S2 e 3 em S3 (D3), com S3 só na coorte natural (D10). No TPCx, compactação e flush da keyspace medida são permitidos e registrados (D4), o outbox é gravado em lotes (D5), o estado semente é restaurado de um snapshot com hash conferido (D6) e as keyspaces concluídas são removidas depois da auditoria (D7). As campanhas rodaram em quatro máquinas réplicas (D11): A (TSBS S2), B (TPCx S0–S2), C (TSBS S3) e D (TPCx S0, S1, S3), com o mesmo modelo de CPU, imagem do Cassandra 4.1.12 fixada por digest, cpusets, limites de memória e swap 0; a paridade foi verificada antes das medições e a comparabilidade foi calibrada repetindo S0/S1 (TPCx) ou o piloto S1 (TSBS) em cada máquina (R5). A inferência principal é no nível da repetição (5 repetições com reinício a frio; intervalo t, bootstrap pareado sobre repetições e piso A/A; D12). A ordem R4 (QCR, depois CML) é uma regra nova sob orçamento e não substitui o ranking original; no subconjunto só se reportam métricas relativas ao subconjunto.

## Method paragraph (EN)

The evaluation has two parts. The *exhaustive design-space evaluation* uses the original Step 7 protocol on machine A: every feasible deployment of IoT (S0–S3), TPCx and TSBS (S0–S1) was measured without a deadline, which supports global regret, Ibest, Inear and Pareto retention. The *large-scale selected-schema evaluation* measures a frozen subset of variants (6 for TPCx, 8 for TSBS, including A/A replicas; D2) at S0–S3 under a per-query logical deadline covering the whole query plan (10 s for TPCx; 60 s for TSBS by the pre-declared rule R1; D1). A query that does not finish by the deadline is a timeout censored at T: it enters the censored mean latency (CML, mean of min(t, T)) and the capped quantiles, is never imputed, and no new request is issued after the deadline; residual work is drained off the clock. Metrics are QCR, TR, error rate, incorrect-answer rate and CML with uniform class weights. For TSBS, the oracle is computed once in batches and every completed answer is checked after the window (D8); one warm-up round runs under the deadline (D9), with 6 timed rounds at S2 and 3 at S3 (D3), and S3 covers the natural cohort only (D10). For TPCx, compaction and flush of the measured keyspace are allowed and logged (D4), the outbox is written in batches (D5), the seed state is restored from a hash-checked snapshot (D6) and finished keyspaces are dropped after auditing (D7). Campaigns ran on four replica machines (D11): A (TSBS S2), B (TPCx S0–S2), C (TSBS S3) and D (TPCx S0, S1, S3), with the same CPU model, digest-pinned Cassandra 4.1.12 image, cpusets, memory limits and no swap; parity was verified before measuring and comparability was calibrated by repeating S0/S1 (TPCx) or the S1 pilot (TSBS) on each machine (R5). Primary inference is at the repetition level (5 cold-restart repetitions; t interval, paired bootstrap over repetitions and A/A floor; D12). The R4 order (QCR, then CML) is a new rule under budget and does not replace the original ranking; only subset-relative metrics are reported for the subset.

## Desvios D1–D12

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
