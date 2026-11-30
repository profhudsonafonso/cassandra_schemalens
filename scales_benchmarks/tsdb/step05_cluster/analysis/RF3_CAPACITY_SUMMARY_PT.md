# Resumo de capacidade RF3 — Step 5 (armazenamento RF3 medido em S0)

> S0 RF3 é **medido** no cluster de 3 nós (du por nó, somado sobre as réplicas). S1–S3 são **extrapolações lineares** a partir dessa medição; não são medições.

Disco (capacidade física única, `/dev/nvme0n1p2`: dados, Docker, os 3 volumes e commitlogs): 1.005,87 GB totais, 389,89 GB livres agora; reserva = max(20 GiB, 20%) = 201,17 GB; utilizável acima da reserva = 188,72 GB.

| benchmark | escala | fator | RF3 estável agregado | RF3 por nó | pico RF3 num único host | falta | veredito |
|---|---|---|---|---|---|---|---|
| iot | S0 | 1 | 0,01 GB | 0,00 GB | 25,78 GB | 0,00 GB | MEASURED |
| iot | S1 | 10 | 0,08 GB | 0,03 GB | 25,87 GB | 0,00 GB | SAFE_SINGLE_HOST |
| iot | S2 | 100 | 0,80 GB | 0,27 GB | 26,79 GB | 0,00 GB | SAFE_SINGLE_HOST |
| iot | S3 | 1000 | 7,96 GB | 2,65 GB | 35,98 GB | 0,00 GB | SAFE_SINGLE_HOST |
| tpcx | S0 | 1 | 0,05 GB | 0,02 GB | 25,82 GB | 0,00 GB | MEASURED |
| tpcx | S1 | 10 | 0,50 GB | 0,17 GB | 26,29 GB | 0,00 GB | SAFE_SINGLE_HOST |
| tpcx | S2 | 100 | 4,97 GB | 1,66 GB | 30,96 GB | 0,00 GB | SAFE_SINGLE_HOST |
| tpcx | S3 | 250 | 12,44 GB | 4,15 GB | 38,73 GB | 0,00 GB | SAFE_SINGLE_HOST |
| tsbs | S0 | 1 | 0,11 GB | 0,04 GB | 25,89 GB | 0,00 GB | MEASURED |
| tsbs | S1 | 10 | 1,08 GB | 0,36 GB | 26,93 GB | 0,00 GB | SAFE_SINGLE_HOST |
| tsbs | S2 | 100 | 10,80 GB | 3,60 GB | 37,34 GB | 0,00 GB | SAFE_SINGLE_HOST |
| tsbs | S3 | 1000 | 108,03 GB | 36,01 GB | 141,45 GB | 0,00 GB | SAFE_SINGLE_HOST |

Todos os três benchmarks em S1 carregados ao mesmo tempo (pior caso): 79,09 GB — cabe acima da reserva.

Todos os três benchmarks em S2 carregados ao mesmo tempo (pior caso): 95,08 GB — cabe acima da reserva.

Todos os três benchmarks em S3 carregados ao mesmo tempo (pior caso): 216,16 GB — NÃO cabe acima da reserva.

Razão medida RF3 agregado / RF1 (Step 4), por deployment: mediana 3.001, min 2.900, max 3.033 (esperado ≈ 3 por replicação; desvios vêm de compactação independente por nó e do overhead fixo de componentes de SSTable em keyspaces pequenos).

**Único host × hosts independentes.** Aqui os 3 nós dividem o mesmo SSD, então o requisito é o pico agregado. Em 3 hosts físicos, cada um precisaria apenas da coluna "RF3 por nó" mais sua folga de compactação, commitlog e reserva.

Recomendação operacional: executar um benchmark por vez e uma escala por vez; repetir o preflight de disco antes de cada deployment e repetição (já implementado); não apagar dados históricos para abrir espaço.
