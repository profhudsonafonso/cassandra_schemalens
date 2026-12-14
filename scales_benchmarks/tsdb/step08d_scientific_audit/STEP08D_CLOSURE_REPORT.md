# STEP 8D — Fechamento e planejamento de viabilidade do Step 9

> Nenhuma campanha de desempenho foi iniciada; nenhum contêiner Cassandra foi usado. A metodologia congelada e os artefatos
> históricos dos Steps 1–8 estão inalterados.
> **Hashes protegidos:** `check` antes do replay e `after` no fim, **idênticos**.
> **Commit:** nada foi commitado.

## 1. Tarefa 1 — Auditoria de unicidade do TSBS S3 (concluída)

| item | resultado |
|---|---|
| escopo | 25 implantações TSBS S3, até 8 workers (`uniq8d.py run --scope tsbs-s3`) |
| início → fim | 2026-11-30 00:55 → 02:44 UTC (1 h 49 min de relógio; 13,4 h de CPU) |
| mutações emitidas | 2.565.792.000 |
| chaves primárias completas repetidas fora da tabela global | **0** |
| fusões globais (`ts5_cpu_global_max_minute`) | só as esperadas (máximos parciais por shard) |
| linhas vivas distintas = Step 8A | **todas as tabelas** |
| bytes lógicos = Step 8A | todas as tabelas não globais; a tabela global não é comparável por bytes (o 8D soma as mutações emitidas), mas sua contagem de linhas confere |
| tipos divergentes / statements não suportados | 0 / 0 |
| recursos (`uniqueness/S3_MONITOR.csv`, 109 amostras) | memória disponível ≥ 50,7 GB; RSS dos workers ≤ 11,4 GB (≤ 2,8 GB por worker); swap 0; disco temporário: nenhum (digests em memória); disco livre estável em 364,4 GB |

**Mudança de implementação:** `distinct_lowmem` substitui `distinct`. O pico cai de ~56 para ~24 B por mutação, com o mesmo
resultado (teste `s01`, incluindo colisão forçada da palavra alta). Os jobs S0–S2 anteriores não foram refeitos.

**Cobertura:** a auditoria de unicidade agora abrange **todos os benchmarks e escalas, S0–S3**: 156 implantações-escala e cerca de
3,02 bilhões de mutações, sem nenhuma chave repetida fora da tabela global.

**Saídas:** `uniqueness/TSBS_S3_UNIQUENESS_RESULTS.csv`, `PRIMARY_KEY_UNIQUENESS_AUDIT.csv` (388 linhas) e
`PARTITION_RECONSTRUCTION_VALIDITY.md` (atualizado).

**Observação operacional:** os dois laços de espera usavam `pgrep -f` com um padrão que casava com o próprio comando, então nunca
terminaram e não houve aviso de conclusão. A auditoria em si terminou normalmente (`run_s3.log`: 25/25).

## 2. Tarefa 2 — Correções da publicação

1. **Tabela 5:** a comparação duplicada do TPCx S0 virou uma única linha, com a coluna "papel de a" indicando
   "HBench #2 = melhor medido".
2. **Tabela 6:** a coluna antiga vinha de `rank1_in_AA_tie_set`. Foi renomeada para "rank 1 no ruído", e a "inclusão do HBench no
   ruído" (de `PRESERVATION_AUDIT.csv`) virou uma coluna separada.
3. **Limitação do IoT:** agora diz "evidência de escalabilidade com o tamanho do banco sob população acessada fixa, não com o
   trabalho de consulta".
4. **Status final do TSBS S3:** aparece no texto e numa nova tabela do apêndice (unicidade por benchmark × escala).
5. **Falha histórica do Step 1:** preservada e documentada em `tests/TEST_RESULTS.txt`.

**Fonte numérica e PDFs:** uma única fonte (`NUMBERS_8D.json`, 58 números) alimenta EN e PT. Os PDFs EN/PT têm 14 páginas cada; há
1 overfull residual de 0,9 pt no EN.

**Registro:** correções C21–C24 em `PUBLICATION_CORRECTIONS.csv`.

## 3. Tarefa 3 — Decomposição do tempo de execução (`step09/STEP09_RUNTIME_DECOMPOSITION.csv`)

Cada linha tem rótulo próprio: MEDIDO, RESÍDUO DERIVADO, ESTIMATIVA, NÃO REGISTRADO ou CONCORRENTE.

**Gargalos medidos:**
- **TPCx S1:** ingestão síncrona com commit no outbox, 2,83 de 4,0 h (71%).
- **TPCx S2 correctness:** carga semente, 2,34 de 3,19 h.
- **TPCx S2 benchmark:** tentativas descartadas pelo guard de compactação, 1,92 h; seed de 288–601 s por janela.
- **TSBS S1:** consultas medidas, 11,4 de 19,8 h (58%).

**Hipóteses não isoladas:**
- a comparação com o oráculo em Python domina o overhead do cliente (2,65 h derivado);
- a pré-checagem custa ~2,85 h (estimativa);
- a queda de ingestão S1 → S2 vem do acúmulo de keyspaces (60 por execução, sem DROP) e da compactação.

**Componentes nunca cronometrados à parte:** aquecimento do TPCx, auditoria, flush/gates e precomputação do oráculo. Ficam dentro
do resíduo.

**Sem custo de relógio:**
- o monitoramento roda em paralelo;
- os datasets foram gerados uma vez (TPCx S2 10,8 s; TSBS S1 119,6 s);
- a limpeza do Step 7 levou 17,6 min.

## 4. Tarefa 4 — Opções de otimização (`step09/STEP09_OPTIMIZATION_OPTIONS.csv`)

Sete opções; todas preservam o universo congelado completo. As estimativas do TSBS foram multiplicadas por 1,36, porque o modelo do
Step 8 previu 14,6 h para o S1 e o medido foi 19,8 h.

| opção | benefício (estimado) | muda o protocolo? |
|---|---|---|
| O1 TPCx V2 | torna S2/S3 executáveis (~50–60 h / ~180–280 h) | sim (admissão) |
| O2 outbox | disco: −34 GB (S2), −87 GB (S3) | não |
| O3 oráculo TSBS limitado | pré-requisito do S3 | não, se as respostas forem idênticas |
| O4 rodadas reduzidas | S2-N: ~116 h com k = 6, contra ~191 h | sim |
| O5a/b comparação fora do laço / pré-checagem paralela | ~−28% no TSBS | menor (composição da janela) |
| O5c consultas concorrentes | grande | sim; não recomendado |
| O6 materialização simultânea | TPCx S2: −5 a −10 h de seed | TSBS não; TPCx sim (caminho da seed) |
| O7 hosts independentes | ~5 dias em vez de ~8 | sim (ambiente) |

## 5. Tarefa 5 — V20/V60 (`step09/STEP09_V20_V60_REASSESSMENT.md`)

**Critério revisto:** o protocolo mantém o universo inteiro residente. O universo TSBS S3 ocupa 34,5 GB por nó, contra 1,4 GB da
referência.

| opção | resultado |
|---|---|
| A, B, C (crescimento real do volume de dados) | V20 e V60 **inviáveis** em todos os benchmarks: bloqueados pelo contrato/gerador, e o universo não cabe (necessário 82 GB a 52 TB por nó) |
| D (enchimento do filesystem) | factível; o filesystem já está ~64% ocupado. Mas é pressão de espaço livre, não volume de dados |
| E (limiar máximo alcançável da referência) | ≤ 0,14% no SSD atual; ≤ 3,0% num volume do tamanho exato do universo |

**Alternativa proposta:** "ocupação do universo" em volumes com quota. Exige autorização, porque implica criar quotas ou
filesystems.

## 6. Plano de execução (`step09/STEP09_EXPERIMENTAL_EXECUTION_PLAN.md`)

**Sequência neste host:** 0 (desenvolvimento offline) → 1a (TPCx V2 em S0, ~1 h) → 2 (TPCx S2 V2, ~50–60 h) → 1b (TSBS S1-N com
k = 6, ~12 h) → 3 (TSBS S2-N, ~116 h com k = 6 ou ~191 h completo).

**Duração estimada:** ~185 h (~8 dias).

**Não recomendados neste host:** TPCx S3 (~180–280 h) e TSBS S3-N (≥ ~790 h).

**Decisões pendentes com você:**
1. adotar o V2 no TPCx;
2. TSBS S2-N completo ou com k = 6;
3. o que fazer com os outboxes;
4. desenvolver a fase 0;
5. destino do S3: hosts independentes ou STORAGE_ONLY;
6. adotar o O5a (opcional).

## 7. Testes e integridade

| item | resultado |
|---|---|
| Step 8D | **27/27** (inclui 5 novos: `s01`, `s02`, `k01`, `k02`, `p01`) |
| Steps 2–8 | todos passam |
| Step 1 | 11/12: a falha histórica conhecida do estado ao vivo, preservada |
| hashes protegidos | `HASHES_AFTER_8D.json` idêntico ao BEFORE |

Nenhuma campanha nova foi iniciada; a próxima ação depende de autorização explícita.
