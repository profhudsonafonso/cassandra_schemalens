# ENV_PARITY_REPORT — máquina C vs máquina A

Gerado em 2026-12-05T15:40:49+00:00 por `env/make_fingerprint_C.py`; fontes: `ENV_FINGERPRINT_A.json` (cápsula) e `ENV_FINGERPRINT_C.json`.

**Resultado:** DIFERENÇA CRÍTICA → P1: sl_scales_tsdb_rf3_n1 cgroup memory.swap.max, sl_scales_tsdb_rf3_n2 cgroup memory.swap.max, sl_scales_tsdb_rf3_n3 cgroup memory.swap.max.

| Item | A | C | Situação | Crítico (P1) | Nota |
|---|---|---|---|---|---|
| Image ID (digest) | sha256:d4f138ee00e8fc2664905ef566645a152a2bf87ce36a48b4b76366913126a203 | sha256:d4f138ee00e8fc2664905ef566645a152a2bf87ce36a48b4b76366913126a203 | OK | sim |  |
| Arquivo da imagem (sha256) | faf7e6429554f2be6d04665cdd5b532727ed25564819847db25d59661665850d | faf7e6429554f2be6d04665cdd5b532727ed25564819847db25d59661665850d | OK | sim |  |
| Cassandra | 4.1.12 | 4.1.12 | OK | sim |  |
| Modelo da CPU | 13th Gen Intel(R) Core(TM) i7-13700 | 13th Gen Intel(R) Core(TM) i7-13700 | OK | sim |  |
| Topologia lscpu -e (CPU/core/socket/node/cache/max/min MHz) | idêntica | idêntica | OK | sim |  |
| sl_scales_tsdb_rf3_n1 cpuset | 0-3 | 0-3 | OK | sim |  |
| sl_scales_tsdb_rf3_n1 memory | 6442450944 | 6442450944 | OK | sim |  |
| sl_scales_tsdb_rf3_n1 memory_swap | 6442450944 | 6442450944 | OK | sim |  |
| sl_scales_tsdb_rf3_n1 cgroup memory.swap.max | 0 | max | DIFERENTE (CRÍTICO) | sim |  |
| sl_scales_tsdb_rf3_n1 env (heap, snitch, DC, rack, seeds) | ['CASSANDRA_CLUSTER_NAME=sl_scales_tsdb_rf3', 'CASSANDRA_DC=dc1', 'CASSANDRA_ENDPOINT_SNIT | ['CASSANDRA_CLUSTER_NAME=sl_scales_tsdb_rf3', 'CASSANDRA_DC=dc1', 'CASSANDRA_ENDPOINT_SNIT | OK | não |  |
| sl_scales_tsdb_rf3_n1 IP | 172.31.250.11 | 172.31.250.11 | OK | não |  |
| sl_scales_tsdb_rf3_n1 configs (10 arquivos, sha256) | {'cassandra-env.sh': 'a064e0c6d21511bd65cf2dc25579644c1aaa9570da9f7336f558a298f690d4b5', ' | {'cassandra-env.sh': 'a064e0c6d21511bd65cf2dc25579644c1aaa9570da9f7336f558a298f690d4b5', ' | OK | não | diff byte a byte |
| sl_scales_tsdb_rf3_n2 cpuset | 4-7 | 4-7 | OK | sim |  |
| sl_scales_tsdb_rf3_n2 memory | 6442450944 | 6442450944 | OK | sim |  |
| sl_scales_tsdb_rf3_n2 memory_swap | 6442450944 | 6442450944 | OK | sim |  |
| sl_scales_tsdb_rf3_n2 cgroup memory.swap.max | 0 | max | DIFERENTE (CRÍTICO) | sim |  |
| sl_scales_tsdb_rf3_n2 env (heap, snitch, DC, rack, seeds) | ['CASSANDRA_CLUSTER_NAME=sl_scales_tsdb_rf3', 'CASSANDRA_DC=dc1', 'CASSANDRA_ENDPOINT_SNIT | ['CASSANDRA_CLUSTER_NAME=sl_scales_tsdb_rf3', 'CASSANDRA_DC=dc1', 'CASSANDRA_ENDPOINT_SNIT | OK | não |  |
| sl_scales_tsdb_rf3_n2 IP | 172.31.250.12 | 172.31.250.12 | OK | não |  |
| sl_scales_tsdb_rf3_n2 configs (10 arquivos, sha256) | {'cassandra-env.sh': 'a064e0c6d21511bd65cf2dc25579644c1aaa9570da9f7336f558a298f690d4b5', ' | {'cassandra-env.sh': 'a064e0c6d21511bd65cf2dc25579644c1aaa9570da9f7336f558a298f690d4b5', ' | OK | não | diff byte a byte |
| sl_scales_tsdb_rf3_n3 cpuset | 12-15 | 12-15 | OK | sim |  |
| sl_scales_tsdb_rf3_n3 memory | 6442450944 | 6442450944 | OK | sim |  |
| sl_scales_tsdb_rf3_n3 memory_swap | 6442450944 | 6442450944 | OK | sim |  |
| sl_scales_tsdb_rf3_n3 cgroup memory.swap.max | 0 | max | DIFERENTE (CRÍTICO) | sim |  |
| sl_scales_tsdb_rf3_n3 env (heap, snitch, DC, rack, seeds) | ['CASSANDRA_CLUSTER_NAME=sl_scales_tsdb_rf3', 'CASSANDRA_DC=dc1', 'CASSANDRA_ENDPOINT_SNIT | ['CASSANDRA_CLUSTER_NAME=sl_scales_tsdb_rf3', 'CASSANDRA_DC=dc1', 'CASSANDRA_ENDPOINT_SNIT | OK | não |  |
| sl_scales_tsdb_rf3_n3 IP | 172.31.250.13 | 172.31.250.13 | OK | não |  |
| sl_scales_tsdb_rf3_n3 configs (10 arquivos, sha256) | {'cassandra-env.sh': 'a064e0c6d21511bd65cf2dc25579644c1aaa9570da9f7336f558a298f690d4b5', ' | {'cassandra-env.sh': 'a064e0c6d21511bd65cf2dc25579644c1aaa9570da9f7336f558a298f690d4b5', ' | OK | não | diff byte a byte |
| Rede (subnet/gateway) | ('172.31.250.0/24', '172.31.250.1') | ('172.31.250.0/24', '172.31.250.1') | OK | não |  |
| Java dos nós | openjdk version "11.0.32.1" 2026-08-18 | openjdk version "11.0.32.1" 2026-08-18 | OK | não |  |
| sysctl vm.dirty_background_bytes | 0 | 0 | OK | não |  |
| sysctl vm.dirty_background_ratio | 10 | 10 | OK | não |  |
| sysctl vm.dirty_bytes | 0 | 0 | OK | não |  |
| sysctl vm.dirty_expire_centisecs | 3000 | 3000 | OK | não |  |
| sysctl vm.dirty_ratio | 20 | 20 | OK | não |  |
| sysctl vm.dirty_writeback_centisecs | 500 | 500 | OK | não |  |
| sysctl vm.max_map_count | 1048576 | 1048576 | OK | não |  |
| sysctl vm.overcommit_memory | 0 | 0 | OK | não |  |
| sysctl vm.swappiness | 60 | 60 | OK | não |  |
| THP enabled | always [madvise] never | always [madvise] never | OK | não |  |
| THP defrag | always defer defer+madvise [madvise] never | always defer defer+madvise [madvise] never | OK | não |  |
| Governador | {'powersave': 24} | {'powersave': 24} | OK | não |  |
| EPP | {'balance_performance': 24} | {'performance': 24} | DIFERENTE | não | C ajustado de performance para balance_performance (revertido no fim) |
| SSD | [{'dev': 'nvme0', 'firmware_rev': '12544', 'model': 'Lexar SSD NM620 1TB'}] | [{'dev': 'nvme0', 'firmware_rev': '12544', 'model': 'Lexar SSD NM620 1TB'}] | OK | não |  |
| Montagem do root Docker | /dev/nvme0n1p2 ext4   rw,relatime | /dev/nvme0n1p2 ext4   rw,relatime | OK | não |  |
| Kernel | 7.0.0-43-generic | 7.0.0-43-generic | OK | não |  |
| Sistema | Ubuntu 24.04.4 LTS | Ubuntu 24.04.5 LTS | DIFERENTE | não |  |
| Docker server | 29.10.0 | 29.8.1 | DIFERENTE | não | mesma série 29.x; A snap, C apt |
| Docker storage/cgroup | ('overlay2', 'systemd', '2') | ('overlay2', 'systemd', '2') | OK | não |  |
| Memória total do host | 66977325056 | 66975281152 | DIFERENTE | não |  |
| Python | Python 3.12.3 | Python 3.12.3 | OK | não |  |
| cassandra-driver | 3.30.1 | 3.30.1 | OK | não |  |
| pip freeze (sha256) | 95a9d45be7f105dd0ffb60aac65dd34bafc0ed7ba364df9fa11d0112f187ec3c | 95a9d45be7f105dd0ffb60aac65dd34bafc0ed7ba364df9fa11d0112f187ec3c | OK | não |  |
| requirements-lock (sha256) | 7cba9a5e2de422ddcbc12995d58312616680854e92418c438017e5538d82e590 | 7cba9a5e2de422ddcbc12995d58312616680854e92418c438017e5538d82e590 | OK | não |  |
| Java do host | openjdk version "17.0.20.1" 2026-08-18 | openjdk version "21.0.13.1" 2026-11-17 | DIFERENTE | não | gerador TSBS roda em golang:1.22.5 (contêiner); Java do host não é usado |
| Repositório HEAD | c6a2c32bd073ab9ac26dd772b4847a612975c8a1 | c6a2c32bd073ab9ac26dd772b4847a612975c8a1 | OK | sim |  |

Notas:
- Os nós de C também contêm arquivos de exemplo de /etc/cassandra que A não capturou (README.txt, *.sample, triggers/ etc.); vêm da mesma imagem (mesmo Image ID).
- Os campos `cassandra.yaml` diferem entre nós apenas em listen/broadcast address (IP de cada nó), exatamente como em A; a comparação é nó a nó com o nó homônimo de A.
- Cliente de benchmark nas CPUs 8–11 e monitor nas CPUs 22–23 (taskset), como em A.
