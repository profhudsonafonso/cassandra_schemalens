# STEP 10 — TSBS S2 sob deadline lógico (TSBS-DL-1.0, máquina A)

> Todos os números deste relatório são **TSBS-DL-1.0, máquina A** e não são diretamente comparáveis com o protocolo exaustivo
> de S0/S1 (Step 7). Freeze: `PROTOCOL_TSBS_DL_FREEZE.json` (SHA-256 `5c14403230821044…`), congelado antes de qualquer medição S2.
> Nada foi commitado nem enviado ao GitHub.

## Protocolo e desvios em relação ao Step 7

| ID | Mudança | Natureza | Aplica-se a este S2 |
|---|---|---|---|
| D1 | Deadline lógico por consulta: 60 s no TSBS (regra R1), sobre o QueryPlan inteiro; censura, QCR, TR, CML e quantis limitados | protocolo novo | sim |
| D2 | Subconjunto de 8 variantes (H1–H5, Raw, B, H1-AA) | escopo; sem regret global | sim |
| D3 | Rodadas: 6 em S2 (3 em S3); R2 não atingido, redução mantida e limitação declarada | escopo | sim |
| D4 | Compactação/flush da keyspace medida permitidos (TPCx) | regra de admissão | não (TPCx) |
| D5 | Outbox em lotes (TPCx) | contabilidade do cliente | não (TPCx) |
| D6 | Estado semente por snapshot (TPCx) | preparação | não (TPCx) |
| D7 | DROP de keyspaces de execuções novas (TPCx) | ambiente | não (TPCx) |
| D8 | Oráculo em lotes pré-calculado por consulta; conferência pós-janela de todas as respostas | momento da validação | sim |
| D9 | Aquecimento de 1 rodada, sujeito ao deadline | preparação | sim |
| D10 | TSBS S3 só na coorte natural | escopo | não em S2 (S2 mede as duas coortes) |
| D11 | S2 na máquina A, S3 na máquina C (réplica), calibração em S1 | ambiente | sim (S2 = máquina A, a mesma do Step 7) |
| D12 | Inferência principal no nível da repetição | análise | sim |

Justificativas: `PROTOCOL_DEVIATIONS.md`. Inalterados em relação ao Step 7: cluster (3 nós, RF3, LOCAL_QUORUM, imagem 4.1.12
fixada por digest, swap 0), adaptador do Step 5, reinício a frio e gate de flush por repetição, guarda de isolamento e de
infraestrutura (swap, OOM, pausa de JVM > 5 s, nós UN, compactação em qualquer keyspace), QueryPlans e rotas V3 congelados,
agenda contrabalanceada com semente, carregador do Step 6 com validação exaustiva, 5 repetições.

**Regras pré-declaradas aplicadas:** R1 → deadline **60 s** (projeção ×100 do S3: 8/12 classes de
população inteira com TR > 50 % para todas as variantes; ×10 do S2: 3/12; confirmado no piloto); R2 → 6 rodadas (critério não
atingido, limitação declarada); R4 → QCR primeiro, CML como desempate (regra nova, não é o ranking original); R6 → nenhum
timeout imputado ou ajustado.

## 1. Execução

- Repetições válidas: **5/5**; janelas descartadas pela guarda: 0; interrupções: 0 (`INTERRUPTIONS.json`).
- Consultas cronometradas válidas: 7680 = 7572 corretas + 0 incorretas + 108 timeouts + 0 erros/infra.
- Tempo (h): carga + validação exaustiva 0,40; reinícios a frio 0,15; aquecimento 2,46;
  rodadas cronometradas 15,26; drenagem (fora da latência) 0,09; conferência do oráculo 0,11.
- Preflight: `manifests/PREFLIGHT_S2.json` (swap 0 no cgroup, digest, disco, nós UN). Monitor: `monitor/index.html`.

## 2. Correção (D8)

Toda resposta concluída (aquecimento incluído) foi conferida depois da janela contra o oráculo em lotes, independente do Cassandra:
**0 incorretas**. Respostas parciais nunca contam como sucesso; timeouts e erros não têm resposta validada.

## 3. Resultados agregados (pesos uniformes das 16 classes; ordem R4)

**Coorte natural (principal):**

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

**Coorte alinhada (complementar):**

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

QCR = % de consultas corretas dentro do prazo; TR = % censuradas; CML = média de min(t, 60 s); "cens." = o
percentil atingiu o deadline e o valor real não é identificado. IC t sobre as 5 repetições (D12).

## 4. Por classe (CML s / TR %)

Coorte natural:

| classe (* = população inteira) | H1 CML s / TR % | H5 | Raw | B |
|---|---|---|---|---|
| NQ01 | 0,00 / 0 | 0,00 / 0 | 0,00 / 0 | 0,00 / 0 |
| NQ02 | 0,00 / 0 | 0,00 / 0 | 0,00 / 0 | 0,00 / 0 |
| NQ03 | 0,00 / 0 | 0,00 / 0 | 0,00 / 0 | 0,00 / 0 |
| NQ04 | 0,00 / 0 | 0,00 / 0 | 0,00 / 0 | 0,00 / 0 |
| NQ05 | 0,00 / 0 | 0,01 / 0 | 0,00 / 0 | 0,01 / 0 |
| NQ06 | 0,02 / 0 | 0,02 / 0 | 0,02 / 0 | 0,03 / 0 |
| NQ07 | 0,01 / 0 | 0,01 / 0 | 0,01 / 0 | 0,01 / 0 |
| NQ08 | 0,07 / 0 | 0,07 / 0 | 0,07 / 0 | 0,07 / 0 |
| NQ09 | 0,48 / 0 | 0,48 / 0 | 0,47 / 0 | 0,66 / 0 |
| NQ10 * | 4,18 / 0 | 4,40 / 0 | 4,22 / 0 | 4,94 / 0 |
| NQ11 * | 20,61 / 0 | 20,65 / 0 | 21,03 / 0 | 29,37 / 0 |
| NQ12 * | 39,55 / 0 | 41,11 / 0 | 40,81 / 0 | 47,68 / 30 |
| NQ13 | 0,01 / 0 | 0,00 / 0 | 0,01 / 0 | 0,01 / 0 |
| NQ14 * | 41,07 / 0 | 40,09 / 0 | 39,39 / 0 | 53,23 / 67 |
| NQ15 * | 18,65 / 0 | 18,72 / 0 | 18,84 / 0 | 60,00 / 100 |
| NQ16 * | 5,76 / 0 | 5,83 / 0 | 5,81 / 0 | 7,19 / 0 |

Coorte alinhada:

| classe (* = população inteira) | H1 CML s / TR % | H5 | Raw | B |
|---|---|---|---|---|
| AQ01 | 0,00 / 0 | 0,00 / 0 | 0,00 / 0 | 0,00 / 0 |
| AQ02 | 0,00 / 0 | 0,00 / 0 | 0,00 / 0 | 0,00 / 0 |
| AQ03 | 0,00 / 0 | 0,00 / 0 | 0,00 / 0 | 0,00 / 0 |
| AQ04 | 0,00 / 0 | 0,00 / 0 | 0,00 / 0 | 0,01 / 0 |
| AQ05 | 0,00 / 0 | 0,00 / 0 | 0,01 / 0 | 0,01 / 0 |
| AQ06 | 0,03 / 0 | 0,02 / 0 | 0,03 / 0 | 0,03 / 0 |
| AQ07 | 0,01 / 0 | 0,01 / 0 | 0,01 / 0 | 0,01 / 0 |
| AQ08 | 0,07 / 0 | 0,06 / 0 | 0,07 / 0 | 0,09 / 0 |
| AQ09 | 0,48 / 0 | 0,49 / 0 | 0,50 / 0 | 0,71 / 0 |
| AQ10 * | 0,78 / 0 | 0,78 / 0 | 4,33 / 0 | 4,14 / 0 |
| AQ11 * | 0,86 / 0 | 0,86 / 0 | 20,47 / 0 | 24,52 / 0 |
| AQ12 * | 0,98 / 0 | 0,96 / 0 | 40,96 / 0 | 46,28 / 33 |
| AQ13 | 0,01 / 0 | 0,00 / 0 | 0,01 / 0 | 0,01 / 0 |
| AQ14 * | 40,33 / 0 | 39,64 / 0 | 40,71 / 0 | 46,78 / 30 |
| AQ15 * | 18,97 / 0 | 18,75 / 0 | 19,01 / 0 | 60,00 / 100 |
| AQ16 * | 0,00 / 0 | 0,00 / 0 | 4,84 / 0 | 5,64 / 0 |

Tabela completa (8 variantes × 32 classes, com p50/p95/p99 limitados): `runs/S2/analysis/CLASS_TABLE.csv`.

## 5. Crescimento S1 → S2 (piloto S1 e S2, mesmo protocolo e máquina)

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

Quando há censura em S2, o crescimento é um **limite inferior**. Detalhe: `runs/S2/analysis/GROWTH_S1_S2.csv`.

## 6. Comparação com B e Raw (bootstrap pareado por repetição)

Natural:

| a | b | razão CML a/b | IC 95 % (bootstrap por repetição) | ΔQCR pp | piso A/A | veredito |
|---|---|---|---|---|---|---|
| H1 | B | 0,642 | [0,635; 0,651] | 12,3 | 2,0 % | A_FASTER |
| H2 | B | 0,648 | [0,640; 0,660] | 12,3 | 2,0 % | A_FASTER |
| H3 | B | 0,649 | [0,642; 0,656] | 12,3 | 2,0 % | A_FASTER |
| H4 | B | 0,641 | [0,635; 0,646] | 12,3 | 2,0 % | A_FASTER |
| H5 | B | 0,647 | [0,637; 0,657] | 12,3 | 2,0 % | A_FASTER |
| Raw | B | 0,643 | [0,634; 0,653] | 12,3 | 2,0 % | A_FASTER |
| H1 | Raw | 0,998 | [0,977; 1,018] | 0,0 | 2,0 % | TIE |
| H2 | Raw | 1,008 | [0,989; 1,028] | 0,0 | 2,0 % | TIE |
| H3 | Raw | 1,009 | [0,990; 1,025] | 0,0 | 2,0 % | TIE |
| H4 | Raw | 0,997 | [0,988; 1,007] | 0,0 | 2,0 % | TIE |
| H5 | Raw | 1,006 | [0,977; 1,036] | 0,0 | 2,0 % | TIE |
| H1 | H1-AA | 1,008 | [0,995; 1,021] | — | 2,0 % | TIE |

Alinhada:

| a | b | razão CML a/b | IC 95 % (bootstrap por repetição) | ΔQCR pp | piso A/A | veredito |
|---|---|---|---|---|---|---|
| H1 | B | 0,332 | [0,329; 0,335] | 10,2 | 3,6 % | A_FASTER |
| H2 | B | 0,356 | [0,352; 0,361] | 10,2 | 3,6 % | A_FASTER |
| H3 | B | 0,328 | [0,321; 0,334] | 10,2 | 3,6 % | A_FASTER |
| H4 | B | 0,328 | [0,322; 0,335] | 10,2 | 3,6 % | A_FASTER |
| H5 | B | 0,327 | [0,322; 0,334] | 10,2 | 3,6 % | A_FASTER |
| Raw | B | 0,696 | [0,690; 0,702] | 10,2 | 3,6 % | A_FASTER |
| H1 | Raw | 0,478 | [0,475; 0,480] | 0,0 | 3,6 % | A_FASTER |
| H2 | Raw | 0,512 | [0,506; 0,521] | 0,0 | 3,6 % | A_FASTER |
| H3 | Raw | 0,472 | [0,461; 0,481] | 0,0 | 3,6 % | A_FASTER |
| H4 | Raw | 0,472 | [0,463; 0,481] | 0,0 | 3,6 % | A_FASTER |
| H5 | Raw | 0,470 | [0,462; 0,479] | 0,0 | 3,6 % | A_FASTER |
| H1 | H1-AA | 0,983 | [0,965; 1,011] | — | 3,6 % | TIE |

## 7. Métricas relativas ao subconjunto (escopo explícito; sem regret global)

- **Natural:** melhor do subconjunto pela R4 = H4; melhor membro do HBench = H4;
  CML de H1 relativa ao melhor do subconjunto = 0,1 %;
  empatados com o melhor (piso A/A 2,0 %): H1, H2, H3, H4, H5, Raw.
- **Alinhada:** melhor do subconjunto = H5; melhor membro do HBench = H5;
  CML de H1 relativa ao melhor = 1,5 %;
  empatados (piso A/A 3,6 %): H1, H3, H4, H5.

Estas métricas valem só para as 8 variantes medidas (D2): não identificam o melhor do espaço de projeto inteiro.

## 8. Armazenamento (após carga e flush)

| variante | bytes vivos (3 réplicas) | du (3 réplicas) | tabelas | maior partição (bytes) | escritas |
|---|---|---|---|---|---|
| B | 408.817.334 | 408.854.198 | 1 | 3.973 | 8.640.000 |
| H1 | 315.824.091 | 315.910.107 | 3 | 785.939 | 8.784.216 |
| H1-AA | 316.061.091 | 316.147.107 | 3 | 785.939 | 8.784.216 |
| H2 | 315.853.314 | 315.914.754 | 2 | 785.939 | 8.784.000 |
| H3 | 377.177.925 | 377.288.517 | 4 | 943.127 | 10.224.216 |
| H4 | 417.386.005 | 417.496.597 | 4 | 654.949 | 9.648.216 |
| H5 | 478.356.920 | 478.492.088 | 5 | 943.127 | 11.088.216 |
| Raw | 292.915.107 | 292.951.971 | 1 | 5.722 | 8.640.000 |

## 9. Limitações

- Subconjunto de variantes (D2) e 6 rodadas (D3) com R2 não atingido: a ordem dentro da coorte natural (plana) não é identificável.
- Deadline de 60 s escolhido pela regra R1 pré-declarada, não por padrão do benchmark; CML mede desempenho sob orçamento,
  não latência irrestrita; percentis censurados não identificam o valor real.
- Drenagem após timeouts acontece fora da latência, mas dentro da duração da campanha; o cancelamento no servidor não é garantido
  pelo driver (a drenagem espera o ReadStage ocioso nos 3 nós).
- Host único com 3 contêineres (herdado do Step 5); page cache não é descartado entre repetições.
