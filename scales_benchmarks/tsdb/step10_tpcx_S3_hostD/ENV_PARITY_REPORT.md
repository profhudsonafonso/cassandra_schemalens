# ENV_PARITY_REPORT — máquina D vs máquina A

Gerado em 2026-12-04T03:59:28+00:00 por `env/fingerprint_D.py` a partir de `ENV_FINGERPRINT_A.json` (cápsula) e `ENV_FINGERPRINT_D.json`.
Itens críticos (P1): digest da imagem, versão do Cassandra, modelo de CPU, topologia dos cpusets, limites de memória e swap.

**Resultado: PARIDADE CRÍTICA OK**; 66 itens comparados, 0 diferenças críticas, 3 diferenças não críticas.

| Item | A | D | Igual | Crítico |
|---|---|---|---|---|
| Digest da imagem | `25f6a4d5c258fa7295cb4f4ccd7d94a21e565a1040ba1c205455fc11ff8041fc` | `25f6a4d5c258fa7295cb4f4ccd7d94a21e565a1040ba1c205455fc11ff8041fc` | sim | sim |
| Image ID | `sha256:d4f138ee00e8fc2664905ef566645a152a2bf87ce36a48b4b76366913126a203` | `sha256:d4f138ee00e8fc2664905ef566645a152a2bf87ce36a48b4b76366913126a203` | sim | sim |
| Cassandra (nodetool version) | `4.1.12` | `4.1.12` | sim | sim |
| Modelo de CPU | `13th Gen Intel(R) Core(TM) i7-13700` | `13th Gen Intel(R) Core(TM) i7-13700` | sim | sim |
| CPUs lógicas | `24` | `24` | sim | sim |
| Topologia lscpu -e (sha256; MHZ excluído abaixo) | `-` | `-` | sim | sim |
| sl_scales_tsdb_rf3_n1.cpuset | `0-3` | `0-3` | sim | sim |
| sl_scales_tsdb_rf3_n1.memory | `6442450944` | `6442450944` | sim | sim |
| sl_scales_tsdb_rf3_n1.memory_swap | `6442450944` | `6442450944` | sim | sim |
| sl_scales_tsdb_rf3_n1.env | `["CASSANDRA_CLUSTER_NAME=sl_scales_tsdb_rf3", "CASSANDRA_DC=dc1", "CAS…` | `["CASSANDRA_CLUSTER_NAME=sl_scales_tsdb_rf3", "CASSANDRA_DC=dc1", "CAS…` | sim | sim |
| sl_scales_tsdb_rf3_n1.ip | `172.31.250.11` | `172.31.250.11` | sim | sim |
| sl_scales_tsdb_rf3_n1.image | `cassandra@sha256:25f6a4d5c258fa7295cb4f4ccd7d94a21e565a1040ba1c205455f…` | `cassandra@sha256:25f6a4d5c258fa7295cb4f4ccd7d94a21e565a1040ba1c205455f…` | sim | sim |
| sl_scales_tsdb_rf3_n1.image_id | `sha256:d4f138ee00e8fc2664905ef566645a152a2bf87ce36a48b4b76366913126a203` | `sha256:d4f138ee00e8fc2664905ef566645a152a2bf87ce36a48b4b76366913126a203` | sim | sim |
| sl_scales_tsdb_rf3_n1.volume | `["sl_scales_tsdb_rf3_n1_data"]` | `["sl_scales_tsdb_rf3_n1_data"]` | sim | sim |
| sl_scales_tsdb_rf3_n1.restart_policy | `no` | `no` | sim | sim |
| sl_scales_tsdb_rf3_n1.cgroup memory.swap.max | `0` | `0` | sim | sim |
| sl_scales_tsdb_rf3_n1.config_sha256 (10 arquivos) | `{"cassandra-env.sh": "a064e0c6d21511bd65cf2dc25579644c1aaa9570da9f7336…` | `{"cassandra-env.sh": "a064e0c6d21511bd65cf2dc25579644c1aaa9570da9f7336…` | sim | sim |
| sl_scales_tsdb_rf3_n2.cpuset | `4-7` | `4-7` | sim | sim |
| sl_scales_tsdb_rf3_n2.memory | `6442450944` | `6442450944` | sim | sim |
| sl_scales_tsdb_rf3_n2.memory_swap | `6442450944` | `6442450944` | sim | sim |
| sl_scales_tsdb_rf3_n2.env | `["CASSANDRA_CLUSTER_NAME=sl_scales_tsdb_rf3", "CASSANDRA_DC=dc1", "CAS…` | `["CASSANDRA_CLUSTER_NAME=sl_scales_tsdb_rf3", "CASSANDRA_DC=dc1", "CAS…` | sim | sim |
| sl_scales_tsdb_rf3_n2.ip | `172.31.250.12` | `172.31.250.12` | sim | sim |
| sl_scales_tsdb_rf3_n2.image | `cassandra@sha256:25f6a4d5c258fa7295cb4f4ccd7d94a21e565a1040ba1c205455f…` | `cassandra@sha256:25f6a4d5c258fa7295cb4f4ccd7d94a21e565a1040ba1c205455f…` | sim | sim |
| sl_scales_tsdb_rf3_n2.image_id | `sha256:d4f138ee00e8fc2664905ef566645a152a2bf87ce36a48b4b76366913126a203` | `sha256:d4f138ee00e8fc2664905ef566645a152a2bf87ce36a48b4b76366913126a203` | sim | sim |
| sl_scales_tsdb_rf3_n2.volume | `["sl_scales_tsdb_rf3_n2_data"]` | `["sl_scales_tsdb_rf3_n2_data"]` | sim | sim |
| sl_scales_tsdb_rf3_n2.restart_policy | `no` | `no` | sim | sim |
| sl_scales_tsdb_rf3_n2.cgroup memory.swap.max | `0` | `0` | sim | sim |
| sl_scales_tsdb_rf3_n2.config_sha256 (10 arquivos) | `{"cassandra-env.sh": "a064e0c6d21511bd65cf2dc25579644c1aaa9570da9f7336…` | `{"cassandra-env.sh": "a064e0c6d21511bd65cf2dc25579644c1aaa9570da9f7336…` | sim | sim |
| sl_scales_tsdb_rf3_n3.cpuset | `12-15` | `12-15` | sim | sim |
| sl_scales_tsdb_rf3_n3.memory | `6442450944` | `6442450944` | sim | sim |
| sl_scales_tsdb_rf3_n3.memory_swap | `6442450944` | `6442450944` | sim | sim |
| sl_scales_tsdb_rf3_n3.env | `["CASSANDRA_CLUSTER_NAME=sl_scales_tsdb_rf3", "CASSANDRA_DC=dc1", "CAS…` | `["CASSANDRA_CLUSTER_NAME=sl_scales_tsdb_rf3", "CASSANDRA_DC=dc1", "CAS…` | sim | sim |
| sl_scales_tsdb_rf3_n3.ip | `172.31.250.13` | `172.31.250.13` | sim | sim |
| sl_scales_tsdb_rf3_n3.image | `cassandra@sha256:25f6a4d5c258fa7295cb4f4ccd7d94a21e565a1040ba1c205455f…` | `cassandra@sha256:25f6a4d5c258fa7295cb4f4ccd7d94a21e565a1040ba1c205455f…` | sim | sim |
| sl_scales_tsdb_rf3_n3.image_id | `sha256:d4f138ee00e8fc2664905ef566645a152a2bf87ce36a48b4b76366913126a203` | `sha256:d4f138ee00e8fc2664905ef566645a152a2bf87ce36a48b4b76366913126a203` | sim | sim |
| sl_scales_tsdb_rf3_n3.volume | `["sl_scales_tsdb_rf3_n3_data"]` | `["sl_scales_tsdb_rf3_n3_data"]` | sim | sim |
| sl_scales_tsdb_rf3_n3.restart_policy | `no` | `no` | sim | sim |
| sl_scales_tsdb_rf3_n3.cgroup memory.swap.max | `0` | `0` | sim | sim |
| sl_scales_tsdb_rf3_n3.config_sha256 (10 arquivos) | `{"cassandra-env.sh": "a064e0c6d21511bd65cf2dc25579644c1aaa9570da9f7336…` | `{"cassandra-env.sh": "a064e0c6d21511bd65cf2dc25579644c1aaa9570da9f7336…` | sim | sim |
| Rede (subnet/gateway/driver) | `{"driver": "bridge", "gateway": "172.31.250.1", "name": "sl_scales_tsd…` | `{"driver": "bridge", "gateway": "172.31.250.1", "name": "sl_scales_tsd…` | sim | sim |
| Java dos nós | `openjdk version "11.0.32.1" 2026-08-18` | `openjdk version "11.0.32.1" 2026-08-18` | sim | não |
| Memória total do host | `66977325056` | `66975256576` | sim | não |
| Swap do host (contêineres com swap.max=0) | `-` | `8589930496` | sim | não |
| sysctl vm.dirty_background_bytes | `0` | `0` | sim | não |
| sysctl vm.dirty_background_ratio | `10` | `10` | sim | não |
| sysctl vm.dirty_bytes | `0` | `0` | sim | não |
| sysctl vm.dirty_expire_centisecs | `3000` | `3000` | sim | não |
| sysctl vm.dirty_ratio | `20` | `20` | sim | não |
| sysctl vm.dirty_writeback_centisecs | `500` | `500` | sim | não |
| sysctl vm.max_map_count | `1048576` | `1048576` | sim | não |
| sysctl vm.overcommit_memory | `0` | `0` | sim | não |
| sysctl vm.swappiness | `60` | `60` | sim | não |
| THP | `{"defrag": "always defer defer+madvise [madvise] never", "enabled": "a…` | `{"defrag": "always defer defer+madvise [madvise] never", "enabled": "a…` | sim | não |
| Governador de CPU | `{"powersave": 24}` | `{"powersave": 24}` | sim | não |
| EPP | `{"balance_performance": 24}` | `{"balance_performance": 24}` | sim | não |
| cpufreq driver | `intel_pstate` | `intel_pstate` | sim | não |
| SSD (modelo/firmware) | `[["Lexar SSD NM620 1TB", "12544"]]` | `[["Lexar SSD NM620 1TB", "12544"]]` | sim | não |
| Montagem do root do Docker | `/dev/nvme0n1p2 ext4   rw,relatime` | `/dev/nvme0n1p2 ext4   rw,relatime` | sim | não |
| SO | `{"PRETTY_NAME": "Ubuntu 24.04.4 LTS", "VERSION_ID": "24.04"}` | `{"PRETTY_NAME": "Ubuntu 24.04.5 LTS", "VERSION_ID": "24.04"}` | **não** | não |
| Kernel | `7.0.0-43-generic` | `7.0.0-44-generic` | **não** | não |
| Docker server | `29.10.0` | `29.8.0` | **não** | não |
| Docker instalação/driver/cgroup | `["snap", "overlay2", "systemd", "2", "/var/snap/docker/common/var-lib-…` | `["snap", "overlay2", "systemd", "2", "/var/snap/docker/common/var-lib-…` | sim | não |
| Python | `Python 3.12.3` | `Python 3.12.3` | sim | não |
| cassandra-driver | `3.30.1` | `3.30.1` | sim | não |
| pip freeze (sha256) | `95a9d45be7f105dd0ffb60aac65dd34bafc0ed7ba364df9fa11d0112f187ec3c` | `95a9d45be7f105dd0ffb60aac65dd34bafc0ed7ba364df9fa11d0112f187ec3c` | sim | não |
| Repositório HEAD | `c6a2c32bd073ab9ac26dd772b4847a612975c8a1` | `c6a2c32bd073ab9ac26dd772b4847a612975c8a1` | sim | sim |

## Diferenças não críticas e justificativa

- **SO**: A=`{"PRETTY_NAME": "Ubuntu 24.04.4 LTS", "VERSION_ID": "24.04"}`, D=`{"PRETTY_NAME": "Ubuntu 24.04.5 LTS", "VERSION_ID": "24.04"}`. mesma versão 24.04 (ponto 24.04.5 vs 24.04.4: atualizações de pacotes do host); sem efeito nos contêineres, cuja imagem é idêntica. Registrado (D11).
- **Kernel**: A=`7.0.0-43-generic`, D=`7.0.0-44-generic`. patch do mesmo kernel 7.0.0 (Ubuntu HWE); não altera cgroup v2, cpusets nem limites. Registrado (D11).
- **Docker server**: A=`29.10.0`, D=`29.8.0`. 29.8.0 (snap estável, rev 3618) vs 29.10.0 (rev 3681) na A: mesma série 29.x, mesmo storage driver, cgroup v2/systemd. A atualização foi pulada porque havia contêiner de outro usuário em execução (refresh reiniciaria o dockerd); snap mantido com hold durante a campanha. Permitido pelo passo 1 da FASE B0 (versão mais próxima, diferença registrada).

## Atividade externa observada na máquina D (máquina compartilhada)

- Contêineres de outros usuários em execução: ['main-server-postgresql-1 postgres:15-alpine Up 11 hours (healthy)']
- Outros usuários com sessão: ['kretzer.enzo']
- Política: verificado antes de cada janela de medição; atividade externa relevante bloqueia a janela (guardas do Step 7).

## Notas de verificação

- Imagem: `docker load` do arquivo da cápsula (sha256 conferido) deu image id idêntico ao da A; o repo digest foi confirmado com `docker pull` **por digest** (endereçado por conteúdo, nunca por tag), que resolveu para o mesmo image id.
- Configuração dos nós: `diff -r` vazio entre `node_config/<nó>/etc_cassandra/` da cápsula e os arquivos de dentro de cada nó (cópias em `env/node_config_D/`).
- Suspensão: `sleep/suspend/hibernate/hybrid-sleep.target` mascarados (estado anterior: static); reverter no fim da FASE D4.

## Verificação pós-campanha (FASE D4, 2026-12-04 ~13:10 UTC)

`protocol_version = TPCX-DL-1.0` · `machine_id = D` · `deviation_ids = D1;D2;D4;D5;D6;D7;D11;D12`

- Configuração dos 3 nós (`/etc/cassandra`) comparada de novo com a cápsula de A: `diff -r` vazio nos 3 nós (`env/node_config_post_campaign.log`, cópias em `env/node_config_D_post/`).
- Image ID, cpusets (0-3, 4-7, 12-15) e limites de memória/swap (6 GiB / 6 GiB) inalterados após a campanha; cluster com os 3 nós UN.
- Telemetria das janelas S3 (T2): `swap_current_max = 0`, `oom_new_total = 0`, nenhuma pausa de GC registrada.
- Atividade externa: verificação antes de cada etapa (`logs/foreign_activity.jsonl`), sempre `active = 0`; apenas o contêiner `main-server-postgresql-1` (outro usuário, ocioso) e a sessão gráfica de `kretzer.enzo` (ociosa). Nenhuma pausa por atividade externa.
- Diferenças não críticas continuam as mesmas: SO 24.04.5 vs 24.04.4, kernel -44 vs -43, Docker 29.8.0 vs 29.10.0.

**Conclusão: a paridade crítica com A se manteve durante toda a campanha S3.**
