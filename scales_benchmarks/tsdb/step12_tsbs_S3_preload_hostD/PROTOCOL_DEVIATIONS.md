# PROTOCOL_DEVIATIONS — step12_tsbs_S3_preload_hostD (máquina D)

`protocol_version = TSBS-DL-1.1` · `machine_id = D` · `cohort_scope = natural+aligned` · `deviation_ids = D1;D2*;D3;D8;D9;D11;D12;D13;D15;D16;D17` · `source_campaign = step12`

Freeze TSBS: arquivo sha256 `303541327f97…0575` (igual ao da fila de C). Tag de keyspace `e12b3a`. `preload12.py check` PASS: 457 arquivos congelados iguais.

## 1. Papel da máquina D nesta pasta

Só **pré-carga** de S3 para a medição de C. Nenhuma latência foi medida aqui, e nenhum resultado de leitura desta pasta entra em métricas.

| ID | Aplica-se aqui? | Nota |
|---|---|---|
| D17 | **Sim** | Raw S3 (H_4c07db3d50ba) carregado em D só para calibrar o tempo de carga (1382.94 s); **não enviado** a C. |
| D11 | Sim (ambiente) | Mesma cápsula, Docker snap 29.8.0 em hold, Cassandra 4.1.12, 3 nós RF3. |
| D1, D2*, D3, D8, D9, D12, D13, D15, D16 | Não medidos aqui | Valem para a medição em C. |

## 2. Adaptações operacionais (ver `DECISIONS.json`)

| Decisão | Adaptação | Efeito |
|---|---|---|
| S12-D3-1 | Bundle de A extraído com `--keep-old-files` | Nenhum arquivo existente foi sobrescrito |
| S12-D3-2 | Formato do pacote enviado a C, que o v7 não define: tar de snapshot por nó, MANIFEST.json, SHA256SUMS, DONE.READY | C importou e validou tudo (IMPORTED_OK) |
| S12-D3-3 | Ordem dos argumentos do argparse (`load <LABEL> --machine D`) | A chamada recusada não carregou nada; código intacto |
| S12-D3-4 | Teste de snapshot+pack no Raw, depois clearsnapshot só dessa tag | Nenhum |
| S12-D3-5 | Keyspaces carregados permanecem em D; só os snapshots temporários foram apagados, após IMPORTED_OK | Nenhum |

## 3. Paradas P1–P4

Nenhuma ocorreu. Todas as 9 cargas deram LOADED_VALIDATED: digest do loader igual ao do Step 6 e contagem e digest por tabela iguais ao Step 6. Não houve retries nem erros no `logs/preload_loop.log`. O portão de disco ficou sempre OK (uso final de 31 %).
