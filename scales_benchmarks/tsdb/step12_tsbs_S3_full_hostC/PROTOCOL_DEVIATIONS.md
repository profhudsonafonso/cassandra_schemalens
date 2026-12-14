# PROTOCOL_DEVIATIONS — step12_tsbs_S3_full_hostC (máquina C, TSBS S3, universo completo)

Protocolo: **TSBS-DL-1.1**. Rótulo efetivo: **D1;D2*;D3;D8;D9;D11;D12;D13;D15;D16;D17**. Esse rótulo é gravado em todos
os registros brutos e em todas as tabelas, junto com `protocol_version`, `machine_id`, `cohort_scope` e `source_campaign`.

## Desvios de protocolo (Seção 3 do v7)

| ID | Desvio | Justificativa | Evidência |
|---|---|---|---|
| D1 | Deadline lógico de 60 s por consulta, censura, QCR, TR, CML e quantis limitados | Herdado do Step 10 (R1 atendida em S3) | freeze TSBS-DL-1.1 |
| D2* | Universo completo: 26 variantes (24 no espaço viável R4, mais B e H1-AA) | Campanha de universo completo; o D2 do Step 10 deixa de valer | `PRESENT.json`, `analysis/RANKING_R4.csv` |
| D3 | 3 rodadas medidas em S3 | Herdado (R2 do Step 10, limitação declarada) | `runs/S3_full/RUN.json` |
| D8 | Oráculo pré-calculado e conferência das respostas depois da janela | Memória limitada em S3 | `oracle_S3/`, `manifests/ORACLE_S3_REUSE.json`; 0 incorretas |
| D9 | 1 rodada de aquecimento sujeita ao deadline | Preparação congelada | runner congelado do Step 10 |
| D11 | S3 medido em C, réplica de A | Paralelismo entre máquinas | `ENV_FINGERPRINT_C.json`, `ENV_PARITY_REPORT.md` |
| D12 | Inferência no nível da repetição | Hierarquia rep → rodada → consulta | `analysis/CONTRASTS.csv` |
| D13 | Reuso das 8 keyspaces S3 do Step 10 (`c10b3a`) | Mesma máquina, escala e protocolo; revalidadas pelo conteúdo antes da fila (8/8 PASS) | `BASE/DECISIONS.json` S12C-REUSE-STEP10-KS |
| D15 | Pré-carga distribuída: 3 variantes carregadas em C, 8 importadas de D e 7 de B, por snapshot, SHA-256, `nodetool import` e validação pelo conteúdo | Orçamento da pré-carga; a carga não entra no cronômetro | `PRESENT.json`, `IMPORTS.json`, `LOAD_TIMES.json` |
| D16 | S3 nas duas coortes; coorte natural das 8 variantes do Step 10 medida de novo e comparada | D10 deixa de valer | `analysis/D16_NATURAL_STEP10_VS_STEP12.csv` |
| D17 | Tempo de carga calibrado pelo Raw da mesma máquina carregadora | Máquinas carregadoras diferentes | `analysis/PARETO_OBJECTIVES.csv`, `inputs/LOAD_TIMES_B.json`, `inputs/LOAD_TIMES_D.json`; Raw B 1332,60 s, C 1356,78 s, D 1382,94 s |

Não se aplicam (só TPCx): D4, D5, D6, D7. Nenhuma keyspace foi apagada em C.

## Decisões de execução (não mudam regra congelada nem dado medido)

Todas estão registradas em `BASE/DECISIONS.json`.

| ID | O que aconteceu | Decisão e efeito |
|---|---|---|
| S12C-DATASET-GZ | O dataset S3 gzip em C tem sha diferente do freeze | O conteúdo descomprimido é idêntico em A e C (é o `data_sha256` do oráculo). A diferença está só no contêiner gzip. Sem P1/P2 |
| S12C-RAW-D17 | Raw de referência de C para D17 | Usada a carga do Raw no Step 10 em C (1356,78 s, mesma máquina e mesmo loader congelado) |
| S12C-SEQUENTIAL-C1 | Medição do tempo de carga em C | O driver de C1 é sequencial: importações e cargas locais nunca se sobrepõem, então o tempo de carga não é contaminado |
| S12C-SWAPMAX-FIX | Na primeira carga (N01), os nós usaram swap e o monitor abortou a carga | Restaurada a configuração congelada (`memory.swap.max` = 0) com `docker update`; guarda de swap antes e depois de cada carga e importação. O veredito anterior, P1-SWAPMAX, estava errado e foi substituído. Nenhuma medição foi afetada |
| S12C-SNAP-DAEMON-RELOAD | rep 2, tentativa 1: o swap voltou depois de um refresh automático do snap. O daemon-reload do systemd reaplicou `MemorySwapMax=infinity` | Janela invalidada pela infraestrutura. Tentativa de impedir com `snap refresh --hold`, que se mostrou insuficiente |
| S12C-REBOOT-RESUME | A máquina C reiniciou em 2026-12-07T19:33Z (troca de kernel) durante rep 2, tentativa 1 | A retomada congelada marcou a tentativa como INTERRUPTED (`INTERRUPTIONS.json`) e repetiu a repetição com reinício a frio declarado. A rep 1 VALID foi mantida |
| S12C-SYSTEMD-SWAPMAX | rep 2, tentativa 2: DISCARDED_GUARD (swap_zero falhou) sem refresh de snap. A tentativa 3 parou no reinício a frio porque havia ABORT.flag | Regra sudoers restrita a `systemctl set-property --runtime docker-*.scope MemorySwapMax=0`. `common12.swap_guard` fixa a propriedade e confere o cgroup e o systemd. Depois disso não houve mais swap. Os ABORT.flag foram arquivados em `logs/` |
| S12C-MONITOR-STOPFILE | A retomada encontrou um `monitor.csv.stop` antigo: o monitor congelado saiu na partida e truncou `monitor.csv` | A telemetria por amostra do monitor da rep 1 e da rep 2 (tentativas 1–3) se perdeu. Os vereditos dessas janelas continuam em `RUN.json` (guarda de isolamento e infraestrutura amostradas a cada 15 s). O monitor foi religado à mão |
| S12C-SSTABLE-COLLECTOR | Dois descartes (rep 3 e rep 4, tentativa 1) com infraestrutura ok e 0 linhas novas em `compaction_history` | Coletor diagnóstico somente leitura de `system_views.sstable_tasks`, aprovado pelo usuário, sem mexer na guarda congelada (`sstable_tasks_collector_C.py`, `logs/sstable_tasks_collector.jsonl`). De 2026-12-11T12:34Z ao fim: cerca de 7 421 amostras por nó, 0 não vazias; os 17 erros ocorreram nos reinícios a frio. Os descartes anteriores ao coletor continuam sem causa identificada |
| S12C-DEST-D | A máquina A ficou instável | Por instrução do usuário, o pacote de resultados vai para a INBOX de **D**, e não de A, com a mesma mecânica (`.part`, SHA-256, `.READY` por último, respeitando o `MEASURING` de D) |
| S12C-PARETO3-PENDING | B está desligada e inacessível de C e de D, então falta o tempo do Raw carregado em B | O Pareto com 3 objetivos (R10/D17) fica **PENDENTE** para N02, N05, N07, N09, N11, N14 e N16, sem fronteira parcial. O Pareto com 2 objetivos está completo. O relatório e o pacote seguem para D sem esperar B. Para concluir, coloque o `LOAD_TIMES.json` de B em `inputs/LOAD_TIMES_B.json` e rode de novo `analyze12_C.py`, sem medir nada |
| S12C-PARETO3-RESOLVED | B voltou (2026-12-14); `LOAD_TIMES.json` de B copiado por rsync para `inputs/LOAD_TIMES_B.json` (sha256 `a74091ee2e4b13e8a9c1adb669a73a8438ccc4007f1f2ab1577f1ebc75a9a751`, igual na origem) | `analyze12_C.py` rodou de novo, sem medição nova. Pareto com 3 objetivos completo para as 24 variantes viáveis; só `PARETO_OBJECTIVES.csv` e a seção R10 de `ANALYSIS.json` mudaram. A pendência S12C-PARETO3-PENDING está encerrada. O pacote foi reenviado para D |

## Notas de registro

1. **`RUN.json` com o campo `error` antigo.** O runner congelado mantém em `RUN.json` o campo `error` da parada por
   swap de 2026-12-07T23:29Z (rep 2, tentativa 2), mesmo com `status = COMPLETE`. As repetições valem pelos status por tentativa.
2. **Tempos de carga calibrados vêm de origens diferentes.**
   - H1–H5, Raw e B: carga do Step 10 em C.
   - N01, N13, N17: `LOAD_TIMES.json` deste diretório.
   - Variantes de D: `inputs/LOAD_TIMES_D.json`, copiado de
     `step12_tsbs_S3_preload_hostD/LOAD_TIMES.json`, com Raw de D = 1382,94 s.
   - Variantes de B: `inputs/LOAD_TIMES_B.json`, copiado de
     `step12_tsbs_S3_preload_hostB/LOAD_TIMES.json`, com Raw de B = 1332,60 s.
3. **Código congelado inalterado.** O runner do Step 10 roda sem modificação, por meio do invólucro `run12_C.py`. Só
   código novo do Step 12 foi alterado: `common12.py`, `panel12_C.py` e o coletor. Os hashes estão em `HASHES_BEFORE*` e
   `HASHES_AFTER*`.
