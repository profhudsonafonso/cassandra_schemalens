# V20/V60 — opções de infraestrutura (Step 6)

> Análise **no papel**. Nada foi criado: sem quotas, sem filesystems loopback, sem partições, sem hosts novos. Numerador = bytes alocados da keyspace de **referência** por nó (RF3 ⇒ cada nó guarda uma réplica completa); denominador = capacidade declarada do volume de dados do nó. Números fora da faixa medida são EXTRAPOLAÇÃO linear.

Host atual: SSD único compartilhado de 1.005,9 GB; livre 254,5 GB; reserva 201,2 GB; utilizável 53,3 GB. Os 3 volumes Docker **não** são capacidade independente.

| benchmark | cenário | ocupação | capacidade/nó | referência/nó alvo | entidades necessárias | maior deployment/nó | pico/nó | status |
|---|---|---|---|---|---|---|---|---|
| iot | A | 20% | 1.005,9 GB | 201,2 GB | 4,889,769 devices | 366,1 GB | 748,2 GB | BLOCKED_SCALE_CONTRACT+INFEASIBLE_SHARED_SSD_CAPACITY |
| iot | B | 20% | 17,8 GB | 3,6 GB | 86,380 devices | 6,5 GB | 21,7 GB | BLOCKED_SCALE_CONTRACT+INFEASIBLE_LARGEST_DEPLOYMENT_EXCEEDS_VOLUME+INFEASIBLE_SHARED_SSD_CAPACITY |
| iot | C | 20% | 250,0 GB | 50,0 GB | 1,215,311 devices | 91,0 GB | 192,4 GB | BLOCKED_SCALE_CONTRACT |
| iot | C | 20% | 500,0 GB | 100,0 GB | 2,430,621 devices | 182,0 GB | 376,2 GB | BLOCKED_SCALE_CONTRACT |
| iot | C | 20% | 1.000,0 GB | 200,0 GB | 4,861,243 devices | 364,0 GB | 743,9 GB | BLOCKED_SCALE_CONTRACT |
| iot | A | 60% | 1.005,9 GB | 603,5 GB | 14,669,306 devices | 1.098,4 GB | 2.227,4 GB | BLOCKED_SCALE_CONTRACT+INFEASIBLE_LARGEST_DEPLOYMENT_EXCEEDS_VOLUME+INFEASIBLE_SHARED_SSD_CAPACITY |
| iot | B | 60% | 17,8 GB | 10,7 GB | 259,141 devices | 19,4 GB | 47,8 GB | BLOCKED_SCALE_CONTRACT+INFEASIBLE_LARGEST_DEPLOYMENT_EXCEEDS_VOLUME+INFEASIBLE_SHARED_SSD_CAPACITY |
| iot | C | 60% | 250,0 GB | 150,0 GB | 3,645,932 devices | 273,0 GB | 560,0 GB | BLOCKED_SCALE_CONTRACT+INFEASIBLE_LARGEST_DEPLOYMENT_EXCEEDS_VOLUME |
| iot | C | 60% | 500,0 GB | 300,0 GB | 7,291,864 devices | 546,0 GB | 1.111,5 GB | BLOCKED_SCALE_CONTRACT+INFEASIBLE_LARGEST_DEPLOYMENT_EXCEEDS_VOLUME |
| iot | C | 60% | 1.000,0 GB | 600,0 GB | 14,583,729 devices | 1.092,0 GB | 2.214,4 GB | BLOCKED_SCALE_CONTRACT+INFEASIBLE_LARGEST_DEPLOYMENT_EXCEEDS_VOLUME |
| tpcx | A | 20% | 1.005,9 GB | 201,2 GB | 2,668,501 stations | 413,4 GB | 843,7 GB | BLOCKED_GENERATOR_LIMIT+INFEASIBLE_LARGEST_DEPLOYMENT_EXCEEDS_VOLUME+INFEASIBLE_SHARED_SSD_CAPACITY |
| tpcx | B | 20% | 17,8 GB | 3,6 GB | 47,140 stations | 7,3 GB | 23,3 GB | BLOCKED_GENERATOR_LIMIT+INFEASIBLE_LARGEST_DEPLOYMENT_EXCEEDS_VOLUME+INFEASIBLE_SHARED_SSD_CAPACITY |
| tpcx | C | 20% | 250,0 GB | 50,0 GB | 663,233 stations | 102,7 GB | 216,1 GB | BLOCKED_GENERATOR_LIMIT+INFEASIBLE_LARGEST_DEPLOYMENT_EXCEEDS_VOLUME |
| tpcx | C | 20% | 500,0 GB | 100,0 GB | 1,326,467 stations | 205,5 GB | 423,7 GB | BLOCKED_GENERATOR_LIMIT+INFEASIBLE_LARGEST_DEPLOYMENT_EXCEEDS_VOLUME |
| tpcx | C | 20% | 1.000,0 GB | 200,0 GB | 2,652,933 stations | 411,0 GB | 838,8 GB | BLOCKED_GENERATOR_LIMIT+INFEASIBLE_LARGEST_DEPLOYMENT_EXCEEDS_VOLUME |
| tpcx | A | 60% | 1.005,9 GB | 603,5 GB | 8,005,503 stations | 1.240,2 GB | 2.513,8 GB | BLOCKED_GENERATOR_LIMIT+INFEASIBLE_LARGEST_DEPLOYMENT_EXCEEDS_VOLUME+INFEASIBLE_SHARED_SSD_CAPACITY |
| tpcx | B | 60% | 17,8 GB | 10,7 GB | 141,421 stations | 21,9 GB | 52,8 GB | BLOCKED_GENERATOR_LIMIT+INFEASIBLE_LARGEST_DEPLOYMENT_EXCEEDS_VOLUME+INFEASIBLE_SHARED_SSD_CAPACITY |
| tpcx | C | 60% | 250,0 GB | 150,0 GB | 1,989,700 stations | 308,2 GB | 631,2 GB | BLOCKED_GENERATOR_LIMIT+INFEASIBLE_LARGEST_DEPLOYMENT_EXCEEDS_VOLUME |
| tpcx | C | 60% | 500,0 GB | 300,0 GB | 3,979,400 stations | 616,5 GB | 1.253,9 GB | BLOCKED_GENERATOR_LIMIT+INFEASIBLE_LARGEST_DEPLOYMENT_EXCEEDS_VOLUME |
| tpcx | C | 60% | 1.000,0 GB | 600,0 GB | 7,958,800 stations | 1.233,0 GB | 2.499,2 GB | BLOCKED_GENERATOR_LIMIT+INFEASIBLE_LARGEST_DEPLOYMENT_EXCEEDS_VOLUME |
| tsbs | A | 20% | 1.005,9 GB | 201,2 GB | 5,752,157 hosts | 257,7 GB | 529,2 GB | BLOCKED_SCALE_CONTRACT+INFEASIBLE_SHARED_SSD_CAPACITY |
| tsbs | B | 20% | 17,8 GB | 3,6 GB | 101,615 hosts | 4,6 GB | 17,8 GB | BLOCKED_SCALE_CONTRACT+INFEASIBLE_LARGEST_DEPLOYMENT_EXCEEDS_VOLUME+INFEASIBLE_SHARED_SSD_CAPACITY |
| tsbs | C | 20% | 250,0 GB | 50,0 GB | 1,429,650 hosts | 64,1 GB | 138,0 GB | BLOCKED_SCALE_CONTRACT |
| tsbs | C | 20% | 500,0 GB | 100,0 GB | 2,859,300 hosts | 128,1 GB | 267,4 GB | BLOCKED_SCALE_CONTRACT |
| tsbs | C | 20% | 1.000,0 GB | 200,0 GB | 5,718,600 hosts | 256,2 GB | 526,2 GB | BLOCKED_SCALE_CONTRACT |
| tsbs | A | 60% | 1.005,9 GB | 603,5 GB | 17,256,471 hosts | 773,2 GB | 1.570,5 GB | BLOCKED_SCALE_CONTRACT+INFEASIBLE_LARGEST_DEPLOYMENT_EXCEEDS_VOLUME+INFEASIBLE_SHARED_SSD_CAPACITY |
| tsbs | B | 60% | 17,8 GB | 10,7 GB | 304,844 hosts | 13,7 GB | 36,2 GB | BLOCKED_SCALE_CONTRACT+INFEASIBLE_LARGEST_DEPLOYMENT_EXCEEDS_VOLUME+INFEASIBLE_SHARED_SSD_CAPACITY |
| tsbs | C | 60% | 250,0 GB | 150,0 GB | 4,288,950 hosts | 192,2 GB | 396,8 GB | BLOCKED_SCALE_CONTRACT+INFEASIBLE_LARGEST_DEPLOYMENT_EXCEEDS_VOLUME |
| tsbs | C | 60% | 500,0 GB | 300,0 GB | 8,577,900 hosts | 384,4 GB | 785,0 GB | BLOCKED_SCALE_CONTRACT+INFEASIBLE_LARGEST_DEPLOYMENT_EXCEEDS_VOLUME |
| tsbs | C | 60% | 1.000,0 GB | 600,0 GB | 17,155,801 hosts | 768,7 GB | 1.561,4 GB | BLOCKED_SCALE_CONTRACT+INFEASIBLE_LARGEST_DEPLOYMENT_EXCEEDS_VOLUME |

## Dataset máximo do contrato × ocupação

| benchmark | entidades máx. (contrato/gerador) | referência/nó no máximo | disco/nó em que isso seria V20 | V60 |
|---|---|---|---|---|
| iot | 9,000 devices | 0,4 GB | 1,9 GB | 0,6 GB |
| tpcx | 500 stations | 0,0 GB | 0,2 GB | 0,1 GB |
| tsbs | 40,000 hosts | 1,4 GB | 7,0 GB | 2,3 GB |

Nesses discos minúsculos o commitlog (até 8 GiB por nó) e a folga de compactação do maior deployment já não cabem: com os datasets permitidos pelo contrato, V20/V60 só seriam "atingidos" em volumes artificialmente pequenos, dominados por overhead fixo — não é um cenário de ocupação representativo.

## Ocupação máxima viável hoje (ignorando o limite do gerador)

| benchmark | base medida | ref/maior | A: ocupação máx. do SSD | B: ocupação máx. por volume de 17,8 GB |
|---|---|---|---|---|
| iot | S3 | maior = R3H_934e5af2474c (1.82× ref) | 0.25% | 11.33% |
| tpcx | S3 | maior = h_a9983e2318a9 (2.05× ref) | 0.22% | 10.04% |
| tsbs | S3 | maior = H_670b292f8a09 (1.28× ref) | 0.35% | 16.10% |

**Cenário A** (SSD compartilhado, sem limite): o volume de dados de cada nó é o filesystem inteiro, então 20% exigiria ~201 GB de referência **por nó** (~603 GB no host), mais o maior deployment com folga de compactação: inviável neste host.

**Cenário B** (`SHARED_HOST_QUOTA_LIMITED_STORAGE_EXPERIMENT`, só no papel): três volumes de no máximo 17,8 GB (a soma tem de caber no utilizável compartilhado). O limite efetivo vem do **maior** deployment com folga de compactação de 100% (STCS) e commitlog de 8 GiB por nó; a ocupação da referência fica limitada pela razão maior/referência.

**Cenário C** (hosts/discos independentes, hipotéticos): para discos de 250 GB, 500 GB e 1 TB por nó, quantas entidades seriam necessárias para a referência ocupar 20%/60%, se o gerador/contrato permite, e se o maior deployment cabe com folga de compactação e reserva de 20%. Excluir o maior deployment para caber mudaria o universo de comparação (não permitido).

Ocupação de V20/V60 não foi "atingida" dividindo bytes por uma quota inventada: nenhuma das linhas acima é medição de ocupação.
