# Validade da reconstrução de partições (Step 8D, Tarefa B)

## Por que a validação do Step 8A não bastava

A `CaptureSession` do Step 8A incrementa `rows[partition_key]` a cada INSERT capturado. Só na tabela global
`ts5_cpu_global_max_minute` ela deduplica pela chave primária completa. A validação comparava esses totais com
`writes_per_table` do Step 6, que também conta **INSERTs emitidos** (`AsyncProxy.execute`: `self.writes[table] += 1`). O digest do
Step 6 é uma soma de hashes de linha, independente da ordem, e também não detecta chaves repetidas. Logo, a igualdade era
**circular**: mutações emitidas = mutações emitidas. Ela não excluía upserts repetidos da mesma chave primária, que no Cassandra
viram uma única linha viva.

## Método do 8D (`uniq8d.py`)

**Replay:** os mesmos materializadores, WritePlans e DDL congelados, unidade a unidade, sem Cassandra, por meio de `AuditSession`
(subclasse estrita da `CaptureSession`). Para cada INSERT:
- conta a mutação;
- guarda um digest BLAKE2b de 128 bits da **chave primária completa tipada** (partição + clustering);
- registra o tipo Python e os NULLs de cada coluna;
- recalcula o tamanho pelo tipo CQL declarado.

**Classificação dos statements:** CREATE TABLE é analisado; outros DDL e SELECT são contados e ignorados. **Qualquer** mutação não
INSERT (UPDATE, DELETE, BATCH, INSERT em string, statement de tipo desconhecido) é contada como `UNSUPPORTED`, nunca descartada em
silêncio.

**Linhas vivas distintas:** obtidas por ordenação externa dos digests (numpy `lexsort`, 16 bytes por mutação, memória limitada).
A probabilidade de colisão é < 10⁻²⁰ para 10⁸ chaves.

## Escopo executado

| benchmark | escalas | jobs | mutações emitidas |
|---|---|---|---|
| IoT | S0–S3 | 16 | 149.985.000 |
| TPCx | S0–S3 | 40 | 21.833.280 |
| TSBS | S0–S2 | 75 | 284.802.912 |

Total: 131 jobs, cerca de 3,5 CPU-h.

**TSBS S3:** auditado no fechamento (seção final).

## Resultados

| verificação | resultado |
|---|---|
| chaves primárias completas repetidas fora da tabela global (`PRIMARY_KEY_UNIQUENESS_AUDIT.csv`) | **0** em 287 linhas tabela × escala × implantação |
| tabela global `ts5_cpu_global_max_minute` | 24 casos com repetição, todos `EXPECTED_MERGE_OF_PER_SHARD_PARTIAL_MAXIMA` (máximos parciais por shard, fundidos exatamente como no Step 6) |
| linhas do Step 8A = linhas vivas distintas do 8D (`MUTATION_VS_LIVE_ROWS.csv`) | **verdadeiro em 311 de 311** |
| statements não suportados | **0** (só SELECT/CREATE ignorados, vindos do guard de keyspace do código congelado do TPCx) |
| tipos Python × tipos CQL declarados (`VALUE_SIZE_AUDIT.csv`) | **0** células divergentes |
| bytes lógicos do Step 8A = bytes pelo tipo declarado | **verdadeiro em todas** as tabelas |
| NULLs | 0 em todos os datasets (as células ausentes não geram linhas na TS0; as tabelas largas são densas) |

**Conclusão:** nas escalas auditadas, mutações emitidas = linhas vivas finais em toda tabela não global; para a tabela global, o
Step 8A já contava as linhas finais. As estatísticas de partição do Step 8 são **válidas** e não precisam de correção. Não há
evidência de chaves duplicadas.

## Defeitos confirmados no código do Step 8A (sem impacto numérico)

1. **`parse_ddl` contamina o mapa de tipos** com fragmentos de `PRIMARY KEY` e `WITH CLUSTERING ORDER BY`. Exemplos:
   - `event_id ASC` sobrescreve `uuid` com `asc`;
   - `driver_system_id ASC` sobrescreve `text` com `asc`;
   - entradas espúrias como `timestamp_ms))` → `with`.

   Afeta o mapa de tipos de 64 tabelas TPCx (coluna `step8a_parse_ddl_type_map_errors`). **Sem impacto**, porque `vsize` usa o
   tipo do valor Python, não o mapa. O 8D usa um parser robusto (`declared_types`) e corrige exatamente o total por tipo
   declarado.
2. **Mutações que não são INSERT preparado seriam ignoradas em silêncio:** a `CaptureSession` faz `return []` para strings que
   não são CREATE TABLE, e um UPDATE preparado falharia. Não ocorreu: o 8D classifica e conta esses casos, e encontrou 0.
3. **Reutilização de jobs sem impressão digital:** `partition8.job` pula o job se o JSON existe. O 8D associa cada um dos 156 jobs
   às impressões digitais do dataset, da DDL, dos materializadores e da implementação, e os 156 são `REUSE_VALID`
   (`integrity/RECONSTRUCTION_JOB_FINGERPRINTS.csv`).

## TSBS S3 (auditoria de fechamento, executada à parte)

A barreira de recursos foi liberada no fechamento do Step 8D. O replay usou no máximo 8 workers e a contagem de distintos com
pouca memória (`distinct_lowmem`, ~24 B/mutação, resultado idêntico ao método original, confirmado em teste).

| item | resultado |
|---|---|
| implantações | 25 |
| mutações emitidas | 2.565.792.000 |
| chaves primárias completas repetidas fora da tabela global | **0** |
| linhas vivas = linhas do Step 8A | **todas as tabelas** |
| bytes lógicos = Step 8A | todas as tabelas não globais. A tabela global não é comparável: o 8D soma os máximos parciais, o 8A guarda as linhas finais; a contagem de linhas confere |
| tipos divergentes / statements não suportados | 0 / 0 |
| tempo de CPU do replay | 13,4 h (menos que as ~23 h estimadas) |
| recursos (`S3_MONITOR.csv`, 109 amostras) | memória disponível mínima 50,7 GB; RSS máximo dos workers 11,4 GB (2,8 GB num só); swap 0; disco livre estável em 364 GB |

**A auditoria de unicidade agora cobre todos os benchmarks e escalas, S0–S3.**
