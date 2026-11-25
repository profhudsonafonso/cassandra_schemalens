# Resumo de capacidade (Step 3)

> **CAPACITY_ESTIMATE_ONLY — NOT_CASSANDRA_MEASURED_STORAGE.** Estimativas operacionais com multiplicadores conservadores sobre o tamanho do dataset bruto (RF1: 2×/4×/6×; RF3: ×3). Não são medições nem previsões do armazenamento físico do Cassandra (que depende de esquema, duplicação entre tabelas, SSTables, compressão, RF e compactação). V20/V60 não são definidos aqui.

Sistema de arquivos: 1.005,87 GB totais, 392,00 GB livres no momento desta medição; margem mínima = max(20 GiB, 20% da capacidade) = 201,17 GB.

## 1. Quanto ocupa cada dataset bruto?

| benchmark | escala | bruto | RF1 baixo/médio/alto | RF3 baixo/médio/alto | status |
|---|---|---|---|---|---|
| iot | S0R | 0,00 GB | 0,00 GB / 0,00 GB / 0,01 GB | 0,01 GB / 0,01 GB / 0,02 GB | SAFE |
| iot | S1 | 0,01 GB | 0,02 GB / 0,04 GB / 0,06 GB | 0,06 GB / 0,11 GB / 0,17 GB | SAFE |
| iot | S2 | 0,09 GB | 0,19 GB / 0,37 GB / 0,56 GB | 0,56 GB / 1,12 GB / 1,69 GB | SAFE |
| iot | S3 | 0,94 GB | 1,87 GB / 3,75 GB / 5,62 GB | 5,62 GB / 11,25 GB / 16,87 GB | SAFE |
| tpcx | S0 | 0,00 GB | 0,00 GB / 0,00 GB / 0,00 GB | 0,00 GB / 0,00 GB / 0,00 GB | SAFE |
| tpcx | S1 | 0,00 GB | 0,00 GB / 0,01 GB / 0,01 GB | 0,01 GB / 0,02 GB / 0,02 GB | SAFE |
| tpcx | S2 | 0,01 GB | 0,03 GB / 0,05 GB / 0,08 GB | 0,08 GB / 0,15 GB / 0,23 GB | SAFE |
| tpcx | S3 | 0,03 GB | 0,06 GB / 0,13 GB / 0,19 GB | 0,19 GB / 0,38 GB / 0,57 GB | SAFE |
| tsbs | S0R | 0,00 GB | 0,00 GB / 0,01 GB / 0,01 GB | 0,01 GB / 0,02 GB / 0,02 GB | SAFE |
| tsbs | S1 | 0,01 GB | 0,03 GB / 0,05 GB / 0,08 GB | 0,08 GB / 0,15 GB / 0,23 GB | SAFE |
| tsbs | S2 | 0,13 GB | 0,26 GB / 0,51 GB / 0,77 GB | 0,77 GB / 1,54 GB / 2,31 GB | SAFE |
| tsbs | S3 | 1,28 GB | 2,56 GB / 5,13 GB / 7,69 GB | 7,69 GB / 15,39 GB / 23,08 GB | SAFE |

## 2. Qual escala cabe com segurança para RF1?

Com a faixa ALTA de RF1 (6× o bruto) e mantendo a margem mínima: iot-S0R, iot-S1, iot-S2, iot-S3, tpcx-S0, tpcx-S1, tpcx-S2, tpcx-S3, tsbs-S0R, tsbs-S1, tsbs-S2, tsbs-S3. (CAPACITY_ESTIMATE_ONLY)

## 3. Qual escala parece segura para 3 nós / RF3?

SAFE (RF3 alto + margem cabem no disco atual, considerando cada escala isoladamente): iot-S0R, iot-S1, iot-S2, iot-S3, tpcx-S0, tpcx-S1, tpcx-S2, tpcx-S3, tsbs-S0R, tsbs-S1, tsbs-S2, tsbs-S3. CAUTION: nenhuma. Observação: três nós no mesmo servidor compartilham este disco. (CAPACITY_ESTIMATE_ONLY)

## 4. Qual escala não deve ser tentada com o disco atual?

UNSAFE: nenhuma. (CAPACITY_ESTIMATE_ONLY)

## 5. Quanto espaço adicional seria recomendado?

Para manter **todas** as escalas S1–S3 geradas carregadas simultaneamente em RF3 na faixa alta, mais a margem mínima, seriam necessários 246,34 GB livres; hoje há 392,00 GB, ou seja, nenhum espaço adicional. Carregando uma escala por vez (e removendo-a antes da próxima), basta a coluna RF3 alto da escala em uso + a margem. (CAPACITY_ESTIMATE_ONLY / NOT_CASSANDRA_MEASURED_STORAGE)
