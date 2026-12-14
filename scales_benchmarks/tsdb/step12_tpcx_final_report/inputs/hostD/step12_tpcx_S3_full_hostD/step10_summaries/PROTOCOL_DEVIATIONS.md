# PROTOCOL_DEVIATIONS — step10_tpcx_S3_hostD (máquina D)

`protocol_version = TPCX-DL-1.0` · `machine_id = D` · `deviation_ids = D1;D2;D4;D5;D6;D7;D11;D12`
Freeze canônico: `3fcbc92245c799db48d36a2c21683ac59d336540c87ac6fe3b87e0332aa07d19` (conferido com `freeze_bundle.py verify` antes de cada etapa).

## 1. Desvios em relação ao protocolo do Step 7 (Seção 3 de `prompts_escalas_S2_S3_v5.md`)

| ID | Mudança | Aplica-se a esta pasta? | Justificativa |
|---|---|---|---|
| D1 | Deadline lógico por consulta de 10 s, com censura; métricas QCR, TR, CML e quantis limitados (p50/p95/p99 capped, com flag de censura) | **Sim** | Em S2/S3 o protocolo exaustivo do Step 7 (sem limite por consulta) pode não terminar em tempo útil. O deadline transforma timeout em resultado (R6), sem imputação de latência. Em S3/D nenhum timeout ocorreu (TR = 0 % em 3600 leituras), então a censura não foi acionada. |
| D2 | Subconjunto de 6 variantes (H1, H2, h_bdd6, baseline + 2 cópias A/A) | **Sim** | Custo. Sem regret global: as tabelas trazem apenas posição e razões relativas dentro do subconjunto. |
| D3 | Rodadas do TSBS | Não (TSBS) | — |
| D4 | Compactação e flush da keyspace medida permitidos e registrados | **Sim** | Em S3 toda janela teve compactação ativa (30/30); exigir janelas sem compactação tornaria a escala inviável. Telemetria por janela em `analysis/tables/T2_*` e sensibilidade em `T4_*`. |
| D5 | Outbox gravado em lotes (mutações idênticas) | **Sim** | Contabilidade do cliente; a mutação enviada ao Cassandra não muda. Outboxes comprimidos (`.sqlite.gz`), nunca apagados. |
| D6 | Estado semente restaurado de snapshot por variante (hash registrado) | **Sim** | Evita recarregar 195 000 registros semente por repetição. `restore_identical_all = True` em todas as execuções (T1). |
| D7 | DROP das keyspaces das execuções novas, depois do hash e da auditoria | **Sim** | Disco. Somente keyspaces `tpcxdl_*` criadas nesta campanha foram removidas; nada de Step 1–8/8D foi tocado. |
| D8 | Oráculo TSBS | Não (TSBS) | — |
| D9 | Aquecimento TSBS | Não (TSBS) | — |
| D10 | TSBS S3 só coorte natural | Não (TSBS) | — |
| D11 | S2/S3 medidos em máquinas diferentes, réplicas com o mesmo hardware, imagem (digest) e configuração, com calibração S0/S1 | **Sim** | S3 TPCx medido na máquina D. Paridade crítica OK (`ENV_PARITY_REPORT.md`); calibração R5 descritiva em S0/S1 contra A e B (`calibration/`). |
| D12 | Inferência principal no nível da repetição | **Sim** | IC95 por bootstrap sobre as 5 repetições; razões pareadas por repetição (geomean) contra o baseline; piso A/A por bootstrap pareado (B = 2000, semente 20261124). |

## 2. Adaptações de ambiente da máquina D (não alteram o protocolo congelado)

Registradas em `DECISIONS.json`. Nenhuma altera código congelado, workload, variantes, deadline ou regras de decisão.

| Decisão | Adaptação | Efeito no protocolo |
|---|---|---|
| D0-2 | Docker 29.8.0 (snap rev 3618) em vez de 29.10.0; refresh pulado por haver contêiner de outro usuário rodando; snap em hold | Nenhum: diferença não crítica; imagem, digest, cgroups e limites idênticos |
| D0-3 | Imagem carregada da cápsula e `pull` **por digest** (nunca por tag) | Nenhum: mesmo image ID |
| D2-2 | `tests/test_unit_dl.py` tem o caminho da cápsula de B fixo; plugin `env/pytest_capsule_path_D.py` redireciona só esse caminho | Nenhum: testes inalterados, 16/16 + integração PASS |
| D2-3 | Executor consulta espaço em `/var/lib/docker`, inexistente com Docker snap; `env/run_tpcx_dl_D.py` redireciona só `shutil.disk_usage` para `/var/snap/docker/common/var-lib-docker` | Nenhum: o portão de disco continua ativo, sobre o diretório real |
| D2-4/D2-9 | Checagem de atividade externa antes de cada etapa (`env/foreign_activity_check.sh`), excluindo por cgroup os nós do próprio cluster | Nenhum: proteção extra; nenhuma pausa ocorreu |
| D2-6 | `calibrate_r5.py` congelado tem machine_id='B' fixo; `analysis/calibrate_D.py` importa as funções congeladas | Nenhum: mesmos cálculos |
| D3-2 | Ritmo S3 real ≈ 4,46 h contra 2,02 h projetados | Nenhum: muito abaixo do teto P3 (120 h) |

## 3. Paradas P1–P4

Nenhuma parada ocorreu: paridade crítica OK (P1); integridade, testes e respostas 100 % corretas (P2); duração S3 4,46 h ≪ 120 h (P3); rotas de rede OK (P4).
