# TABLES_FOR_ARTICLE — TSBS S2 (TSBS-DL-1.0, máquina A)

## Tabela A — TSBS S2, coorte natural

| variante | QCR % | TR % | erros % | CML s | IC t 95 % (rep.) | p95 limitado s | p99 limitado s | CML S1 (piloto) s |
|---|---|---|---|---|---|---|---|---|
| H4 | 100,0 | 0,0 | 0,0 | 8,142 | [8,034; 8,249] | 41,41 | 43,41 | 0,850 |
| H1 | 100,0 | 0,0 | 0,0 | 8,151 | [8,019; 8,283] | 41,33 | 43,48 | 0,850 |
| Raw | 100,0 | 0,0 | 0,0 | 8,167 | [7,963; 8,372] | 41,02 | 44,56 | 0,840 |
| H5 | 100,0 | 0,0 | 0,0 | 8,212 | [7,990; 8,435] | 41,71 | 45,25 | 0,849 |
| H2 | 100,0 | 0,0 | 0,0 | 8,234 | [8,044; 8,423] | 41,55 | 45,40 | 0,853 |
| H3 | 100,0 | 0,0 | 0,0 | 8,238 | [8,082; 8,395] | 41,42 | 44,48 | 0,851 |
| B | 87,7 | 12,3 | 0,0 | 12,700 | [12,620; 12,780] | 60,00 (cens.) | 60,00 (cens.) | 1,556 |
| H1-AA | 100,0 | 0,0 | 0,0 | 8,083 | [7,880; 8,286] | 40,77 | 44,24 | 0,859 |

## Tabela B — TSBS S2, coorte alinhada

| variante | QCR % | TR % | erros % | CML s | IC t 95 % (rep.) | p95 limitado s | p99 limitado s | CML S1 (piloto) s |
|---|---|---|---|---|---|---|---|---|
| H5 | 100,0 | 0,0 | 0,0 | 3,850 | [3,739; 3,960] | 36,62 | 44,06 | 0,436 |
| H3 | 100,0 | 0,0 | 0,0 | 3,861 | [3,791; 3,932] | 36,50 | 43,17 | 0,442 |
| H4 | 100,0 | 0,0 | 0,0 | 3,863 | [3,749; 3,977] | 38,07 | 42,31 | 0,429 |
| H1 | 100,0 | 0,0 | 0,0 | 3,908 | [3,808; 4,009] | 38,38 | 43,59 | 0,427 |
| H2 | 100,0 | 0,0 | 0,0 | 4,192 | [4,086; 4,298] | 36,68 | 44,52 | 0,467 |
| Raw | 100,0 | 0,0 | 0,0 | 8,183 | [7,994; 8,373] | 41,20 | 45,45 | 0,845 |
| B | 89,8 | 10,2 | 0,0 | 11,764 | [11,604; 11,925] | 60,00 (cens.) | 60,00 (cens.) | 1,471 |
| H1-AA | 100,0 | 0,0 | 0,0 | 3,977 | [3,901; 4,054] | 39,27 | 44,61 | 0,432 |

## Tabela C — crescimento S1 → S2

| variante | classes pop. inteira: crescimento CML mediano S1→S2 | classes de subconjunto: mediano | classes com censura em S2 |
|---|---|---|---|
| H1 | 9,92× | 1,05× | 0 |
| H2 | 10,09× | 1,04× | 0 |
| H3 | 9,93× | 1,01× | 0 |
| H4 | 9,81× | 1,07× | 0 |
| H5 | 10,02× | 1,03× | 0 |
| Raw | 10,38× | 1,04× | 0 |
| B | 9,93× | 1,08× | 6 |
| H1-AA | 10,13× | 1,04× | 0 |

**Nota (PT):** Medido sob o protocolo de deadline limitado (TSBS-DL-1.0; desvios D1–D3, D8, D9, D11, D12; máquina A); não diretamente comparável com o protocolo exaustivo de S0/S1.

**Note (EN):** Measured under the bounded-deadline protocol (TSBS-DL-1.0; deviations D1–D3, D8, D9, D11, D12; machine A); not directly comparable with the exhaustive S0/S1 protocol.

**Parágrafo de método (PT).** Para tornar viáveis as escalas maiores, adotamos um protocolo com deadline lógico fixo de
60 s por consulta TSBS, aplicado uniformemente a todas as configurações e imposto sobre o QueryPlan inteiro
(chamadas CQL, páginas, retries e processamento no cliente), e não sobre statements individuais. Consultas que atingem o prazo
são observações censuradas à direita (D1). Medimos 8 variantes (D2), com 6 rodadas em S2 (D3), uma rodada de aquecimento sob o
deadline (D9), oráculo em lotes pré-calculado e conferência de todas as respostas após a janela (D8), e inferência no nível da
repetição (D12). O S2 foi medido na máquina do Step 7; o S3, numa réplica com a mesma imagem e configuração (D11), só na coorte
natural (D10). Os desvios D4–D7 aplicam-se ao TPCx. Relatamos QCR, TR, CML e quantis limitados; a ordem sob orçamento usa QCR e
depois CML (R4) e não estabelece regret global.

**Method paragraph (EN).** To make the larger scales feasible, we used a bounded protocol with a fixed end-to-end logical deadline
of 60 s per TSBS query, applied uniformly to every configuration and enforced over the whole QueryPlan (CQL
statements, pages, retries and client-side processing) rather than per statement. Queries reaching the deadline are recorded as
right-censored observations (D1). We measured 8 variants (D2) with 6 rounds at S2 (D3), one warm-up round under the deadline (D9),
a precomputed batch oracle with post-window validation of every answer (D8), and repetition-level inference (D12). S2 ran on the
Step 7 machine; S3 ran on a replica with the same image and configuration (D11), natural cohort only (D10). Deviations D4–D7
apply to TPCx. We report QCR, TR, CML and capped quantiles; the ordering under budget uses QCR, then CML (R4), and does not
establish global regret.
