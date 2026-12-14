# PROTOCOL_DEVIATIONS — step10_tsbs_S3_hostC (máquina C, TSBS S3)

Protocolo: TSBS-DL-1.0. Rótulo efetivo desta campanha: **D1;D2;D3;D8;D9;D10;D11;D12**.

| ID | Desvio | Justificativa | Evidência |
|---|---|---|---|
| D1 | Deadline lógico por consulta de 60 s, censura, métricas QCR/TR/CML e quantis limitados | O protocolo exaustivo do Step 7 não termina em S3; R1 atendida em S3 (8 de 12 classes de população completa com TR > 50% a 30 s em todas as variantes), então deadline 60 s | `PROTOCOL_TSBS_DL_FREEZE.json`, `analysis_a2/A2_DECISIONS.json` |
| D2 | Subconjunto de 8 variantes (H1–H5, Raw, B, H1-AA) | Orçamento; sem regret global, só métricas relativas ao subconjunto | `PROTOCOL_TSBS_DL_FREEZE.json` |
| D3 | 3 rodadas em S3 | Regra R2; o critério não foi atendido e a limitação foi declarada por A | `analysis_a2/R2_ROUND_SUBSAMPLING.csv`, `bundle_A/DECISIONS_A.json` |
| D8 | Oráculo em lotes calculado uma vez (oracle10) e conferência de todas as respostas após cada janela | Memória limitada em S3; equivalência do oracle10 provada por A em S0–S2, e o oráculo S1 de C é igual ao de A | `manifests/ORACLE_EQUIVALENCE*.json`, `manifests/ORACLE_S1_EQUALS_A.json` |
| D9 | 1 rodada de aquecimento sujeita ao deadline | Preparação congelada no pacote | `code/run10.py` |
| D10 | S3 só na coorte natural | Orçamento; a coorte alinhada fica em S0–S2 | comando de medição `--cohorts natural`; `runs/S3_C/RUN.json` |
| D11 | S3 medido na máquina C, réplica de A | Paralelismo entre máquinas; paridade verificada (nenhum item crítico diferente) e calibração R5 em S1 | `ENV_PARITY_REPORT.md`, `ENV_FINGERPRINT_C.json`, `calibration_R5/` |
| D12 | Inferência principal no nível da repetição | Hierarquia rep → rodada → consulta | `runs/S3_C/analysis/CONTRASTS.csv` |

Não se aplicam (TPCx): D4, D5, D6, D7. Nenhuma keyspace foi apagada em C.

## Notas de rotulagem e execução

1. **D10 ausente do rótulo gravado pelo código congelado.** `run10.py` e `analyze10.py` gravam `deviation_ids =
   D1;D2;D3;D8;D9;D11;D12` nos registros brutos e nas tabelas de análise. O código está congelado (hashes conferidos com o
   freeze) e não foi alterado. D10 se aplica a toda esta campanha e foi acrescentado em `STEP10_TSBS_S3_REPORT.md` e
   `TABLES_FOR_ARTICLE.md`. Na consolidação, leia `deviation_ids` dos arquivos de `runs/S3_C/` como `D1;D2;D3;D8;D9;D10;D11;D12`.
2. **Janela descartada pelo guard de isolamento** (rep 1, tentativa 1; 09:56–13:12 UTC de 04/12). Infraestrutura aprovada,
   compaction_history sem linhas novas das keyspaces medidas. A amostra exata que reprovou não é gravada pelo código
   congelado. Os logs dos nós mostram compactações de milissegundos em tabelas de sistema cerca de 1 h após o reinício a
   frio. A janela foi repetida (tentativa 2, VALID), como manda a regra herdada do Step 7; as respostas descartadas estão em
   `runs/S3_C/discarded/` e não entram em métricas. Não é um desvio de protocolo.
3. **Ponte do carregamento S3.** As keyspaces S3 foram carregadas por `data/load_s3_C.py`, que reproduz a configuração de
   carga TSBS do run7 (loader do Step 6 + validação exaustiva), antes de o pacote chegar. Depois, `run10.py load --scale S3
   --tag c10b3a` gerou o `load_S3/LOAD.json` no formato do pacote, com as tabelas de armazenamento. Os dados carregados são os
   mesmos (writes e digests por tabela registrados).
4. **Equivalência dos dados.** Os arquivos .gz gerados em C diferem dos de A só no campo MTIME do cabeçalho gzip (bytes 4–8);
   o conteúdo é byte a byte idêntico (`data/GZIP_MTIME_PROOF_C.json`). Não é uma mudança de dados.
