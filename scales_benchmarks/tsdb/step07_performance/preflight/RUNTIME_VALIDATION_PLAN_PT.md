# Step 7 — Plano de validação de runtime e oráculo (preparado antes de qualquer latência)

## Fronteira da medição (preservada do Step 5)
- **IoT:** o tempo cobre `M.execute` (execução CQL, todas as páginas, reconstrução no cliente; nas referências, a função de
  reconstrução por oráculo de origem, como no histórico). A comparação com o resultado esperado fica fora do tempo.
- **TSBS:** o tempo cobre `bind_read_requests` + todas as requisições/páginas + agregação no cliente (`execute_mock_rows`).
  A comparação fica fora.
- **TPCx:** o tempo cobre `read_probe` (todas as requisições, páginas e merge); o oráculo fechado `expected_rows_from_watermark`
  fica fora. A ingestão é medida como no Step 5 (`ingest_seconds`, `events_per_second`).
- Nenhum resultado é truncado: o driver consome todas as páginas.

## Carga dos dados
- **IoT e TSBS:** carregador de memória limitada do Step 6 (equivalência 78/78), com 10 processos na carga como política
  operacional de materialização. A **concorrência medida é a do Step 5:** um processo cliente nas CPUs 8–11, consultas
  sequenciais. A mesma política vale para o novo controle S0 (diferença declarada em relação ao Step 5, que carregava de forma
  síncrona). Todas as variantes de um (benchmark, escala) são carregadas juntas, como no Step 5, para preservar os blocos
  pareados intercalados. Depois da carga vem a validação exaustiva de conteúdo (digest), antes de qualquer medição.
- **TPCx:** harness congelado sem mudança: keyspace nova por (repetição, variante), seed de 130 passos e ingestão dinâmica de
  500 passos pelo `persist_all` / `persist_step` com outbox SQLite (semântica de visibilidade e manutenção preservada; o atalho
  sem outbox do Step 6 **não** é usado). Cada repetição parte do mesmo estado lógico. O oráculo é recalculado para a população de
  estações atual.

## Correção antes de cada escala (7B)
- **IoT:** as 229 instâncias × 6 variantes contra o oráculo de origem (d_0–d_8). Limitação declarada: as consultas congeladas
  miram a população original (carga de população fixa). O IoT continua `BLOCKED_UPSTREAM_SEMANTIC_VALIDATION`.
- **TSBS:** as **96 chaves**, com as 36 de roster completo reatadas ao inventário real (`bind_instances`).
  - Oráculo independente em memória limitada: o `Oracle` congelado roda por shard de 40 hosts e as respostas parciais são
    fundidas pela semântica de cada template (MAX/AVG por host e balde, filtros high-CPU, lastpoint, agrupamento global,
    ORDER BY/LIMIT).
  - Antes de valer, o oráculo fundido é provado igual ao `Oracle` de população inteira em S0-N e S1-N.
  - Verificação das guardas TS5/TS6 e do fallback. Sem prova para algum template, o cenário é bloqueado (as consultas não são
    omitidas).
- **TPCx:** todas as sondas cronometradas comparadas ao oráculo, como no harness. `count_all` (COUNT(*)) pode estourar o timeout
  em S2/S3; regra pré-declarada: falha de infraestrutura = `FAILED_INFRASTRUCTURE`, nunca resultado silencioso.

## Regras de invalidação pré-declaradas (antes de qualquer latência)
- Janela inválida e repetida (até 3 tentativas, como no Step 5) se: guarda de isolamento falhar (compactação na janela); swap do
  contêiner > 0; evento OOM; pausa de GC > 5 s em qualquer nó; nó fora de UN.
- Page cache sozinho não invalida nada. Execuções lentas não são descartadas; timeouts são contados à parte e nunca entram como
  latência concluída.
