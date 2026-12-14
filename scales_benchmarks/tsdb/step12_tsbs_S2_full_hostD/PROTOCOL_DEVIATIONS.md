# Desvios do protocolo — TSBS S2 completo na máquina D (Step 12-E, TSBS-DL-1.2)

Freeze: `PROTOCOL_TSBS_DL_1_2_FREEZE.json`, sha256 `ddccb40aceb87bb2df94ef53bbe648bc3898001f04acbd68f81f6fcd3f4fbc53`,
gravado em 2026-12-10T20:05Z, antes de qualquer medição em D. TSBS-DL-1.2 = TSBS-DL-1.1 (`303541…0575`) + D18 (guarda da
1.1a, `293d2c…fa63`) + D19. IDs registrados nas tabelas: S2 = `D1;D2*;D3;D8;D9;D11;D12;D14;D18;D19`;
piloto S1 = `D1;D3;D8;D9;D11;D12;D18;D19`.

| ID | Desvio | Tipo | Vale em S2 (D)? |
|---|---|---|---|
| D1 | Deadline lógico de 60 s por consulta sobre o QueryPlan inteiro; censura, QCR, TR, CML e quantis limitados; timeout nunca é imputado (R6) | protocolo | sim (209 timeouts em 5 janelas, todos da variante B, nas classes Q12, Q14 e Q15 das duas coortes) |
| D2* | Universo completo (26 variantes; espaço viável de 24) em vez do subconjunto do Step 10; métricas globais | escopo | sim |
| D3 | Rodadas reduzidas (S2: 6 na análise principal) | escopo | sim, com D14 |
| D8 | Oráculo em lotes pré-calculado (Step 10 `oracle_S2`, hash `0590d2ce…43be` conferido); conferência pós-janela de todas as respostas | validação | sim (0 incorretas) |
| D9 | 1 rodada de aquecimento sujeita ao deadline | preparação | sim |
| D11 | Ambiente: réplica com a mesma imagem e configuração; calibração descritiva em S1 | ambiente | sim (piloto S1 em D) |
| D12 | Inferência no nível da repetição (5 repetições a frio; IC t e bootstrap pareado, B = 2000) | análise | sim |
| D13 | Reuso de variantes do Step 10 | escopo | **não** (D19: as 26 medidas em D) |
| D14 | S2 com 12 rodadas; análise principal nas rodadas 1–6; rodadas 7–12 validam o número de rodadas (R8). Em D, por decisão do usuário (prompt do Step 12-E), as rodadas 7–12 cobrem só as 8 variantes do Step 10 | escopo | sim |
| D15–D17 | Só S3 (máquina C) | — | não |
| D18 | Guarda de isolamento da 1.1a (`guard12.py`, sha `7ca8d7b5…665de`): janela descartada só por tarefa de SSTable ativa em keyspace medida, erro de amostra ou linha nova em `compaction_history` de keyspace medida | guarda | sim (5/5 janelas passaram) |
| D19 | TSBS S2 transferido da máquina A para D por instabilidade de hardware da A (quedas de energia em 2026-12-07 e 2026-12-09). As 26 variantes de S2 foram medidas em D; as medidas S2 da A (Step 10 e parciais do Step 12, arquivadas em `step12_tsbs_S2_full_hostA/` como "interrompido; não usado") não entram nas métricas e servem só para a replicação A × D (R7 substituída) | ambiente | sim |

## Registros operacionais (sem mudança de regra)

1. **Primeiro freeze 1.2 substituído antes do uso.** O primeiro arquivo (`af9a4bb2…0262`) foi gravado antes de qualquer
   medição e trocado só para incluir a guarda de swap no executor; está guardado como
   `PROTOCOL_TSBS_DL_1_2_FREEZE.json.superseded_af9a4bb2`.
2. **swap.max dos contêineres.** O preflight inicial achou `memory.swap.max = max` (o mesmo problema da máquina C,
   S12C-SWAPMAX-FIX). A configuração congelada (6g/6g → swap.max = 0) foi restaurada com `docker update`. O executor a
   reaplica a cada reinício a frio e a cada 60 s (`manifests/SWAP_PIN.jsonl`), e o usuário aplicou `MemorySwapMax=0` nos
   scopes do systemd. Durante a campanha o valor voltou a `max` 4 vezes (2026-12-11 06:54Z, 09:33Z, 22:24Z;
   2026-12-12 09:48Z) e foi corrigido em ≤ 60 s. `swap.current` ficou 0 em todas as leituras, o monitor registrou
   0 byte de swap em toda a campanha e a guarda de swap do Step 7 passou nas 5 janelas.
3. **Preflight** rodado com o `preflight10` congelado, com saída redirecionada para `step12_tsbs_S2_full_hostD/manifests`,
   para não alterar o artefato copiado do Step 10.
4. **Contêineres de outros usuários (main-server-\*, sem cpuset).** Estavam ociosos no início (< 1 % de CPU), mas
   tiveram picos periódicos durante a campanha: rabbitmq até ~397 % de CPU em poucas amostras de 5 min, mongodb até ~57 %
   cerca de uma vez por hora (`manifests/OTHER_CONTAINERS.jsonl`). Os nós do Cassandra têm cpuset próprio; a guarda não
   invalidou nenhuma janela. Sem mudança de regra (R6). Há uma análise de sensibilidade **post hoc, descritiva**
   (ANALYSIS.json → `sensitivity_other_containers`).
5. **Tolerância de escrita S2 (sensibilidade da R10).** Os pares (carga de calibração do Step 6 em S2, carga do Step 12
   em D) vêm de máquinas diferentes. O p95 resultante (ε = 0,84) mistura o ruído do carregador com a diferença entre
   máquinas: foi reportado e não foi usado. A frente principal usa ε_escrita = 0,0496 (Step 8), como congelado.
6. **Pacote de C (S3).** A sessão do agente de C parou antes da fase C3. Isso não afeta o S2; o relatório final do TSBS
   (E3) espera o pacote.
