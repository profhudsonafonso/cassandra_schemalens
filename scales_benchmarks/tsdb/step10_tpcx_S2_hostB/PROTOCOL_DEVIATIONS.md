# PROTOCOL_DEVIATIONS — step10_tpcx_S2_hostB (TPCX-DL-1.0, máquina B)

`protocol_version=TPCX-DL-1.0` · `machine_id=B` · `deviation_ids=D1;D2;D4;D5;D6;D7;D11;D12` · freeze `3fcbc922…aa07d19`

Os desvios são em relação ao protocolo original do Step 7 (Seção 3 de `prompts_escalas_S2_S3_v5.md`). Toda linha bruta
(`RAW_RECORDS_tpcx_dl.csv`) e toda tabela de análise trazem as colunas `protocol_version`, `machine_id` e `deviation_ids`.

## Desvios aplicados

**D1 — Deadline lógico de 10 s por leitura, com censura.**
- Implementação (`dl_core.py`):
  - o prazo cobre todo o plano de consulta: bind, cada requisição CQL, cada página, a materialização das linhas e a fusão congelada;
  - o relógio é `perf_counter_ns`, monotônico;
  - cada requisição recebe como timeout do driver o orçamento restante;
  - nenhum trabalho novo começa depois do prazo;
  - a drenagem fica fora da latência e é registrada.
- Os timeouts do servidor ficaram inalterados (read 5000 ms, range 10000 ms, request 10000 ms).
- Métricas: QCR, TR, taxas de erro, incorreta e infra; CML = média de min(t, T) sobre completed_correct + timeout; quantis
  limitados por posto mais próximo, marcados como censurados se ≥ T.
- **Justificativa:** sem prazo, S2/S3 podem ter leituras de duração ilimitada. O deadline transforma isso num resultado
  mensurável (timeout é resultado, R6), em vez de imputação.
- **Efeito observado:** nenhum. Nenhuma das 10 800 leituras chegou perto de 10 s (p99 máximo de 320 ms).

**D2 — 6 variantes, sem regret global.**
- As variantes são:
  - H1 `h_119222012d4e`;
  - H2 `h_3f1449e05468`;
  - h_bdd `h_bdd6bbdce69f`, vencedora interna de S1;
  - baseline `b_tpcx_logical_raw`;
  - as réplicas A/A H1-AA e baseline-AA, usadas só como piso de ruído.
- **Justificativa:** o espaço exaustivo não cabe no orçamento de S2/S3. As métricas são relativas a este subconjunto.

**D4 — Compactação e flush da keyspace medida permitidos e registrados.**
- Bloqueiam a janela:
  - compactação de outra keyspace não sistema;
  - `swap.current` > 0;
  - novo OOM;
  - pausa de JVM > 5 s;
  - nó fora de UN;
  - outro contêiner de campanha em execução;
  - erro de amostragem.
- A telemetria é registrada por janela e por nó.
- **Justificativa:** em S2/S3, a manutenção natural faz parte do comportamento físico de cada projeto. Proibi-la, como
  fazia a guarda do Step 7, descartaria janelas sem fim ou mediria um estado artificial.
- **Efeito observado:** 10 janelas de S2 (todas de H2 e h_bdd) tiveram compactação, e todas foram válidas. Nenhuma janela
  foi descartada.

**D5 — Outbox do cliente gravado em lotes (SQLite).**
- As mutações enviadas ao Cassandra são idênticas às do protocolo congelado; um teste unitário compara as instruções.
- **Justificativa:** com uma transação por evento, o outbox limitava a ingestão em S2/S3.
- **Consequência:** a ingestão em ev/s é de 3 a 10× a do Step 7 e não é comparável com ela.

**D6 — Estado semente restaurado de um snapshot por variante.**
- Procedimento:
  - `nodetool snapshot -t seed` uma vez por variante e escala;
  - restauração com `nodetool import --copy-data` antes de cada repetição;
  - hash normalizado do conteúdo conferido contra o da semente.
- **Justificativa:** recarregar a semente a cada repetição dominava o tempo de S2/S3.
- **Efeito observado:** hash idêntico em 108/108 restaurações. O teste de integração D6/D7 mostrou estado idêntico ao da
  carga direta.

**D7 — DROP das keyspaces de execuções concluídas.**
- O DROP só acontece depois da auditoria paginada completa e do hash final das SSTables.
- Depois dele são limpos os snapshots `dropped-*` e `seed` da própria execução.
- Só keyspaces com o padrão `^tpcxdl_[a-z0-9_]{1,40}$` podem ser removidas.
- **Justificativa:** limitar o disco em S2/S3. Os outboxes são comprimidos e nunca apagados.
- **Efeito observado:** 0 arquivos restantes após cada DROP; no fim, nenhuma keyspace `tpcxdl_*` e nenhum snapshot.

**D11 — Medição em máquina réplica (B) com calibração em S0/S1.**
- B é réplica de A, com 0 diferenças críticas (`ENV_PARITY_REPORT.md`).
- A calibração R5 é descritiva: S0 τ = 0,333 e S1 τ = 0,667, sem inversão além dos pisos.
- **Justificativa:** paralelizar S2/S3 entre máquinas.

**D12 — Inferência principal no nível da repetição.**
- Método: razões de CML pareadas por repetição, com IC t (gl = 4) e teste exato de troca de sinais.
- O piso A/A por bootstrap de leituras é indicador secundário.
- **Justificativa:** as execuções são as unidades experimentais independentes; as leituras dentro de uma execução não
  são independentes.

## Não aplicáveis ao TPCx

- **D3** (rodadas do TSBS), **D8** (oráculo do TSBS), **D9** (aquecimento do TSBS) e **D10** (coorte do TSBS).

## Regras declaradas antes de S2, sem desvio adicional

- **R3:** 5 repetições (decisão `calibration/R3_DECISION.json`).
- **R4:** QCR decrescente, depois CML crescente.
- **R5:** descritiva.
- **R6:** nenhuma latência estimada ou imputada e nenhum timeout aumentado.

Durante B3/B4, nenhuma regra foi alterada depois de ver os dados. Os scripts `analysis_b4.py` e `tables_b4.py` são
análise offline e não fazem parte do código congelado.
