# TPCX_COMPACTION_AWARE_PROTOCOL_V2 — proposta (NÃO executada; exige autorização explícita)

## Motivação

No Step 7, TPCx S2 falhou (`FAILED_INFRASTRUCTURE`). A ingestão medida do baseline lógico (300 000 eventos dinâmicos × ~1 KB,
uma tabela) disparou **uma compactação STCS por nó dentro da própria keyspace medida**, em cada uma das 3 tentativas. O guarda
congelado (V1: nenhuma compactação na keyspace medida durante a janela) não admite isso. A compactação passa a fazer parte da carga
medida quando o volume ingerido cresce.

Evidência:
- S0 e S1: **0 linhas de `compaction_history` nas 120 janelas**.
- S2: 1 compactação por nó, em toda tentativa do baseline. As variantes `h_aba788b8e7b7` e `h_119222012d4e_aa` passaram.

## Regras do V2 (o que muda e o que não muda)

Preservado:
- desenhos físicos congelados, WritePlans e workload lógico: 130 passos de seed, 500 dinâmicos, 3 sensores, padding 900 B,
  120 sondas, 2 leitores;
- ingestão síncrona com outbox SQLite, semântica de watermark e visibilidade;
- oráculo em toda leitura;
- keyspace nova por (repetição, variante); 5 repetições; ordem contrabalanceada; reinício a frio, flush gate e gate estável antes
  da janela.

Muda (guarda de isolamento):
1. **Compactação na keyspace medida é permitida.** É registrada como covariável: número de compactações, bytes compactados,
   duração e sobreposição temporal com cada leitura (`compaction_history` + `compactionstats` a cada 15 s).
2. **Compactação em qualquer outra keyspace invalida a janela** (carga não relacionada). Também invalidam: swap > 0, OOM, pausa de
   JVM > 5 s e nó fora de UN.
3. As leituras são analisadas também estratificadas por sobreposição com compactação (análise secundária, pré-declarada). A métrica
   principal continua a latência média de leitura sob ingestão.
4. O pré-registro é congelado antes de qualquer latência V2.

## Comparabilidade S0–S3

As janelas V1 de S0/S1 satisfazem as regras V2 (0 compactações), então são **admissíveis** como V2. Recomendação mais forte,
porém: executar S0–S3 de novo numa única campanha V2, para evitar deriva de ambiente entre dias (alternativas na tabela).

## Estimativas (a partir das medições do Step 7)

| escala | estações | eventos/execução | tempo/execução (medido ou estimado) | 60 execuções | outbox (60 execuções) | keyspaces retidas |
|---|---|---|---|---|---|---|
| S0 | 2 | 3 780 | 13 s ingestão + 3 s seed (medido) | ~0,7 h (medido) | 0,35 GB (medido) | < 0,1 GB |
| S1 | 20 | 37 800 | 170 s + 41 s (medido) | ~4,0 h (medido) | 3,66 GB (medido) | 0,44 GB |
| S2 | 200 | 378 000 | 2 230–3 600 s + 300–600 s (medido parcialmente) | **~50–60 h** (estimado) | ~35 GB (587 MB/execução medido) | ~4,2 GB |
| S3 | 500 | 945 000 | ~3–4,6 h (extrapolado; taxa ~45–70 ev/s) | **~180–280 h** (estimado) | ~88 GB (1,56 KB/evento) | ~10,4 GB |

- **Disco:** S2 cabe com folga, ~185 GB utilizáveis após a limpeza. S3 exige ~100 GB (outbox + keyspaces + compactação), o que cabe
  mas é apertado; recomenda-se remover cada outbox após hash e verificação da execução (autorização à parte).
- **Repetições:** 5 (as congeladas). Com o piso A/A de S1 em 5,5%, 5 repetições bastam para separar os grupos observados (2 × 40
  requisições por leitura).

## Riscos operacionais

- Duração (S3: ~1–2 semanas de máquina dedicada) e quedas de energia. Mitigação: retomada por execução (já implementada).
- Partições de 269–322 MB em S2/S3 (Step 6): possível timeout de leitura (30 s no harness congelado); seria registrado como timeout,
  nunca como latência concluída.
- `count_all` (COUNT(*)) pode estourar o timeout em S3; regra: `FAILED_INFRASTRUCTURE` da execução e repetição.
- Variância maior pela compactação, mitigada pela covariável e pela análise estratificada.
- Host compartilhado: carga externa controlada pelo monitor; a regra 2 invalida compactações alheias.

## Decisão necessária

Executar V2 em (a) S2 apenas, reutilizando S0/S1 V1 como admissíveis (~55 h); (b) S0–S2 nova campanha (~60 h); (c) S0–S3 (~240–340 h).
Nenhuma dessas opções foi executada.
