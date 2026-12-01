# Incidente: monitor de invalidação inoperante nas repetições 0 e 1 do bloco A_SF1

- **Causa:** um defeito meu ao adaptar o `monitor06.py`, que perdeu a inicialização de `acc`. O processo do monitor terminou com
  `UnboundLocalError` logo no início, o que está registrado em `A_SF1/raw/monitor_rep{0,1}_attempt1.csv.err`, e a flag de
  invalidação nunca seria escrita.
- **Correção:** feita às 01:2x de 2026-12-01, com teste isolado de 45 s (10 amostras) aprovado. Vale a partir da repetição 2, porque
  cada repetição inicia um processo novo do monitor.
- **Mitigação para as repetições 0 e 1:** auditoria a posteriori no fechamento do bloco (`A_SF1/POSTHOC_VALIDITY_REP0_REP1.json`):
  - pausas de GC > 5 s pelo `GCInspector` no `system.log` de cada nó, na janela de cada repetição;
  - eventos de OOM e swap pelo `memory.events` e `memory.swap.current` do cgroup;
  - nós UN e compactações pelo `system.log`/`debug.log`.
- **Regra:** se a auditoria encontrar qualquer critério de invalidação, a repetição é tratada como inválida, conforme §0.4.

# Incidente 2: queda do host durante a repetição 2 do A_SF1

- **O que aconteceu:**
  - o journal da sessão anterior termina abruptamente às 02:06:20 de 2026-12-01 (−03), sem sequência de desligamento, o que indica
    queda de energia ou travamento do host;
  - o novo boot foi às 08:59:57;
  - os contêineres do braço A ficaram parados, e o processo `run06.py` foi morto cerca de 7 min depois do início da repetição 2.
- **O que foi preservado:**
  - as repetições 0 e 1, completas e válidas;
  - o bruto parcial da repetição 2, renomeado para `A_SF1/raw/rep2_attempt1.INTERRUPTED_HOST.partial.gz` (o gzip está truncado), com
    hash em `RAW_SHA256.json`;
  - os arquivos do monitor, renomeados para `monitor_rep2_attempt1.INTERRUPTED_HOST.*`.
- **Retomada:**
  - `run06.py` ganhou retomada no nível de repetição (protocolo SL) e de execução (protocolo MZF): repetições ou execuções válidas e
    concluídas não são refeitas;
  - a repetição 2 é refeita do zero, depois do reinício a frio de praxe;
  - o orçamento de 48 h é de relógio de parede e conta o tempo parado (~7 h).
