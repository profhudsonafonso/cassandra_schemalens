# Resumo de capacidade — Step 4 (RF1 / RF3)

> **ESTIMATE_UNTIL_PHYSICALLY_MEASURED.** Calibrado com o armazenamento Cassandra **medido** em S0 (V2/V3 e, após o Step 4C, a medição nova). S1–S3 são extrapolações lineares por unidade lógica; não são medições.

Disco (uma única capacidade física: `/dev/nvme0n1p2` em `/`, que contém dados, Docker, volumes e commitlog): 1.005,87 GB totais, 390,71 GB livres; reserva = max(20 GiB, 20%) = 201,17 GB.

Componentes do pico: estado estável (soma de todos os deployments do universo carregados juntos, como o harness faz) + folga de compactação (1× a maior tabela/keyspace) + commitlog até 8,59 GB + ~2% de saídas.

| benchmark | escala | fonte gz | fonte descomprimida | Cassandra estável | pico RF1 | RF3 total | RF3 por nó | RF3 pico num único host | falta (RF3 único host) | veredito |
|---|---|---|---|---|---|---|---|---|---|---|
| iot | S0 | 0,00 GB | 0,00 GB | 0,00 GB | 8,59 GB | 0,01 GB | 0,00 GB | 25,78 GB | 0,00 GB | SAFE |
| iot | S1 | 0,01 GB | 0,01 GB | 0,03 GB | 8,62 GB | 0,08 GB | 0,03 GB | 25,87 GB | 0,00 GB | SAFE |
| iot | S2 | 0,09 GB | 0,09 GB | 0,27 GB | 8,93 GB | 0,80 GB | 0,27 GB | 26,79 GB | 0,00 GB | SAFE |
| iot | S3 | 0,94 GB | 0,94 GB | 2,65 GB | 11,99 GB | 7,96 GB | 2,65 GB | 35,98 GB | 0,00 GB | SAFE |
| tpcx | S0 | 0,00 GB | 0,00 GB | 0,02 GB | 8,61 GB | 0,05 GB | 0,02 GB | 25,83 GB | 0,00 GB | SAFE |
| tpcx | S1 | 0,00 GB | 0,04 GB | 0,17 GB | 8,78 GB | 0,50 GB | 0,17 GB | 26,33 GB | 0,00 GB | SAFE |
| tpcx | S2 | 0,01 GB | 0,37 GB | 1,66 GB | 10,47 GB | 4,97 GB | 1,66 GB | 31,40 GB | 0,00 GB | SAFE |
| tpcx | S3 | 0,03 GB | 0,92 GB | 4,14 GB | 13,28 GB | 12,43 GB | 4,14 GB | 39,85 GB | 0,00 GB | SAFE |
| tsbs | S0 | 0,00 GB | 0,02 GB | 0,04 GB | 8,63 GB | 0,11 GB | 0,04 GB | 25,89 GB | 0,00 GB | SAFE |
| tsbs | S1 | 0,01 GB | 0,19 GB | 0,36 GB | 8,98 GB | 1,08 GB | 0,36 GB | 26,93 GB | 0,00 GB | SAFE |
| tsbs | S2 | 0,06 GB | 1,95 GB | 3,60 GB | 12,44 GB | 10,79 GB | 3,60 GB | 37,33 GB | 0,00 GB | SAFE |
| tsbs | S3 | 0,64 GB | 19,63 GB | 35,98 GB | 47,11 GB | 107,93 GB | 35,98 GB | 141,34 GB | 0,00 GB | SAFE |

**Docker num único host × hosts físicos independentes.** Com 3 nós Docker no mesmo servidor, os três réplicas disputam o mesmo SSD: o requisito é o RF3 total (pico de um único host). Com 3 hosts físicos, cada nó precisa só da coluna "RF3 por nó" mais o seu próprio pico de compactação e reserva.

Notas: (1) gzip não é preditor de armazenamento; a calibração usa bytes vivos medidos no Cassandra por unidade lógica. (2) No TSBS, a soma das duas representações gzip não é a pegada física. (3) No TPCx, a fonte S3 tem 31,4 MB comprimidos e ~924 MB serializados; o harness cria um keyspace novo por (variante, repetição).
