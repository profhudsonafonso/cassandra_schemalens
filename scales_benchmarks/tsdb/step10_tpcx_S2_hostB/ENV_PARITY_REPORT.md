# ENV_PARITY_REPORT — máquina B × máquina A (FASE B0)

> Gerado por `harness/env_fingerprint.py` a partir de `ENV_FINGERPRINT_A.json` (cápsula `schemalens_env_capsule_20261204.tar`,
> SHA-256 `733a4de0…fc448c11`, 193 arquivos conferidos em `SHA256SUMS`) e de `ENV_FINGERPRINT_B.json`. Tabela completa:
> `ENV_PARITY_TABLE.json` (96 campos). Protocolo: TPCX-DL-1.0, desvio **D11** (S2/S3 em máquinas réplicas).

## Resultado

**Nenhuma diferença crítica. Não há parada P1.** Dos 96 campos comparados, 89 são iguais e 7 diferem, todos não críticos (o EPP foi alinhado com sudo pelo usuário em 2026-12-04).

| item crítico (Seção 4, P1) | A | B | igual |
|---|---|---|---|
| digest da imagem | `25f6a4d5…8041fc` | `25f6a4d5…8041fc` (carregada da cápsula, sem pull) | sim |
| image ID | `d4f138ee…26a203` | `d4f138ee…26a203` | sim |
| versão do Cassandra | 4.1.12 | 4.1.12 (`nodetool version` nos 3 nós) | sim |
| modelo de CPU | i7-13700, 24 CPUs lógicas | i7-13700, 24 CPUs lógicas | sim |
| cpusets n1, n2, n3 | 0-3, 4-7, 12-15 | 0-3, 4-7, 12-15 (`cpuset.cpus.effective`) | sim |
| memória e swap dos nós | 6 GiB, `--memory-swap 6g` | 6 GiB, `--memory-swap 6g`; cgroup v2 `memory.swap.max = 0`, `memory.swap.current = 0` | sim |

Também iguais:
- **Configuração:** os 10 arquivos de `/etc/cassandra` de cada nó são **idênticos byte a byte** aos da cápsula (30/30).
- **Ambiente dos nós:** variáveis, IPs, rede (`172.31.250.0/24`), volumes, rótulos e Java dos nós (11.0.32.1).
- **Host:** sysctl (swappiness 60, `max_map_count` 1048576, `dirty_*`), THP (`madvise`/`madvise`), governador (`powersave` ×24),
  driver `intel_pstate`, SSD (Lexar NM620 1TB, fw 12544) e montagem ext4 `rw,relatime`.
- **Python:** 3.12.3, `cassandra-driver` 3.30.1, `pip freeze` idêntico.
- **Repositório:** `c6a2c32`.

## Diferenças não críticas (registradas)

| campo | A | B | avaliação |
|---|---|---|---|
| kernel | 7.0.0-43 | 7.0.0-44 | mesma série; não alterado |
| Ubuntu | 24.04.4 | 24.04.5 | não alterado |
| memória total | 66 977 325 056 | 66 975 240 192 | −2 MB (reserva do firmware) |
| Docker server / client | 29.10.0 / 29.3.0 (snap) | 29.1.2 / 29.1.2 (apt `docker-ce`) | mesma série 29; o apt local só oferece 29.1.2; mantido (passo 1: "mais próxima da mesma série, registrando a diferença") |
| diretório raiz do Docker | `/var/snap/docker/...` | `/var/lib/docker` | consequência da instalação; mesmo disco/ext4 |

**EPP:** B estava em `performance` ×24; o usuário aplicou `balance_performance` ×24 (igual a A) antes de qualquer medição. Valor anterior registrado em `STATE.json` para reversão no fim.

## Durante as campanhas (B2–B3) e no fim (B4)

- **Contêineres:** os três nós rodaram com a mesma imagem, os mesmos cpusets e limites durante todas as campanhas. O cliente
  rodou nas CPUs 8–11 e o monitor na CPU 23. Nenhum outro contêiner de campanha (`sl_s10_cass_b`, `sl_s10_iotdb_a`) estava
  em execução.
- **Guarda D4 (por janela):** `swap.current` = 0, nenhum OOM, nenhuma pausa de JVM > 5 s e todos os nós em UN nas 108
  janelas.
- **Integridade do repositório:** `env/HASHES_AFTER.sha256` é igual a `env/HASHES_BEFORE.sha256` (11 665 arquivos;
  `env/HASHES_DIFF.txt` vazio). HEAD continua `c6a2c32` e não há mudanças fora desta pasta. Nenhum commit nem push.
- **Reversão no fim:** a suspensão e o EPP voltam ao estado anterior; os comandos estão em `STATE.json`.
  - Suspensão: `systemctl unmask` dos 4 alvos.
  - EPP: `performance` ×24.
  - O estado final é registrado em `STATE.json`.
