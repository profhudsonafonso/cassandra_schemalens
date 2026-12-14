# STEP 9 (planejamento) — Reavaliação de V20/V60

> **Análise no papel.** Não foi criada nenhuma quota, filesystem, arquivo de preenchimento ou dataset.
> **Base:** medições do Step 6 em S3 (bytes alocados por `du`, 3 réplicas, por unidade lógica), estado atual do disco (`df`),
> folga de compactação STCS de 100% e pico de commitlog de 8,59 GB por nó (configuração do Step 6).
> **Fonte e script:** `STEP09_V20_V60_OPTIONS.csv`, gerado por `v2060_9.py`. Os valores fora da faixa medida são EXTRAPOLAÇÃO
> linear.

## Correção de critério em relação ao Step 6

O Step 6 verificava se **o maior deployment** cabia. Mas os protocolos congelados mantêm o **universo inteiro residente** durante a
execução:
- **TSBS:** as 25 keyspaces são carregadas antes da medição;
- **IoT:** 4 keyspaces;
- **TPCx:** uma keyspace por janela, sem `DROP`, ou seja, 60 keyspaces por execução.

O critério fiel ao protocolo é:

`necessário/nó = universo/nó + 100% × maior/nó + commitlog/nó + 2% de saídas ≤ volume/nó − reserva`

**Base medida em S3, por nó:**

| benchmark | referência | maior (razão) | universo co-residente |
|---|---|---|---|
| IoT | 0,37 GB | 0,67 GB (R3H_934e5af2474c, 1,82×) | 1,80 GB |
| TPCx | 0,038 GB | 0,077 GB (h_a9983e2318a9, 2,05×) | 0,62 GB × 5 = 3,1 GB (60 janelas) |
| TSBS | 1,40 GB | 1,79 GB (H_670b292f8a09, 1,28×) | **34,5 GB** |

**Disco hoje:** SSD único compartilhado de 1.005,9 GB.
- Livre: 364,4 GB.
- Reserva: 201,2 GB.
- Utilizável acima da reserva: 163 GB, ou seja, **54,4 GB por nó**.
- O filesystem já está **~64% ocupado por arquivos que não são keyspaces Cassandra** (datasets, outboxes, sistema e outros dados do host).

## Opções

### A. Ocupação pela keyspace de referência (definição original do Step 6)

| | V20 (SSD atual) | V60 (SSD atual) |
|---|---|---|
| IoT | 4,9 M dispositivos (contrato: 9.000) | 14,7 M |
| TPCx | 2,7 M estações (gerador: 500) | 8,0 M |
| TSBS | 5,8 M hosts (contrato: 40.000) | 17,3 M |
| universo cabe? | **não** (necessário 1,4–17 TB/nó contra 54 GB) | **não** (4–52 TB/nó) |

**Status:** bloqueado pelo contrato/gerador **e** inviável em capacidade, em todos os benchmarks.

### B. Ocupação pelo maior deployment

**Efeito:** o volume necessário cai pela razão maior/referência (1,28–2,05×).

| | V20 | V60 |
|---|---|---|
| IoT | 2,7 M dispositivos | 8,1 M |
| TPCx | 1,3 M estações | 3,9 M |
| TSBS | 4,5 M hosts | 13,5 M |

**Status:** continua bloqueado e inviável. A definição B não muda a conclusão; muda apenas o denominador.

### C. Volumes realmente limitados em capacidade (crescimento real do dataset)

| infraestrutura | V20: entidades necessárias / necessário por nó | resultado |
|---|---|---|
| 3 volumes com quota de 54 GB neste host (no papel) | IoT 264 k; TPCx 144 k; TSBS 311 k; necessário 82–941 GB/nó contra 49 GB | inviável + bloqueado |
| hosts independentes de 250 GB/nó (hipotético) | IoT 1,2 M; TPCx 0,66 M; TSBS 1,4 M; necessário 0,35–4,3 TB/nó contra 200 GB | inviável + bloqueado |
| hosts independentes de 1 TB/nó (hipotético) | IoT 4,9 M; TPCx 2,7 M; TSBS 5,7 M; necessário 1,4–17 TB/nó contra 800 GB | inviável + bloqueado |

**Causa da inviabilidade:** com o universo co-residente, a ocupação da **referência** nunca chega a 20%, porque o universo ocupa de
4,9× (IoT) a 81× (TPCx com 60 janelas) a referência. Mesmo um volume de capacidade "exata" fica dominado pelo restante do universo.
**V20 da referência é estruturalmente inatingível** com o universo congelado residente, independentemente do disco. Só seria possível
medindo um deployment por vez, o que muda o protocolo.

### D. Ocupação controlada do filesystem com arquivos externos alocados (pressão de espaço livre)

**O que fica fixo:** os dados do S3 congelado, medidos. Arquivos externos levariam o filesystem a 20% ou 60%.

**Situação atual:** o filesystem **já está acima de 60%** por arquivos que não são keyspaces, então nenhum enchimento seria necessário para
"V20" ou "V60" nessa definição. Com 60% de ocupação ainda sobram 67 GB por nó, contra 11–46 GB necessários (universo + folga +
commitlog), então todas as configurações cabem.

**Validade:** isso **não** é crescimento do volume de dados. É pressão de espaço livre. O Cassandra só muda de comportamento perto
do limite, quando a compactação recusa por falta de espaço; com folga ampla, o efeito esperado sobre a latência é nulo. A opção D
mede o comportamento sob disco cheio, não sob mais dados, e **não pode ser apresentada como V20/V60 de volume de dados**.

### E. Limiares alternativos viáveis

**Ocupação máxima da referência atingível com o dataset máximo do contrato (S3)** e o universo cabendo:

| benchmark | SSD atual | volume dimensionado para o universo + 10% de reserva |
|---|---|---|
| IoT | 0,037% | 3,0% |
| TPCx | 0,004% | 0,29% |
| TSBS | 0,14% | 2,8% |

**Resultado:** nenhum limiar acima de ~3% da referência é atingível sem dados novos ou sem mudar o protocolo para um deployment por
vez.
- **Universo inteiro como medida:** "ocupação do universo" (universo / volume) tem limiar natural de ~90% no volume dimensionado,
  com toda a folga já consumida.
- **Proposta fiel:** reportar a **ocupação do universo** como limiar alternativo, por exemplo um "universo a 20/40/60% do volume".
  Ela só é reprodutível com volumes realmente limitados (opção C com quotas pequenas), o que exige autorização.

## Conclusão

1. **Crescimento real do volume de dados (A, B, C):** V20 e V60 da referência são inviáveis.
   - Estão bloqueados pelos limites do contrato e do gerador (IoT ≤ 9.000 dispositivos, TPCx ≤ 500 estações, TSBS ≤ 40.000 hosts).
   - Com o universo co-residente, a referência não passa de ~3% mesmo num volume de tamanho exato.
2. **Pressão de espaço livre (D):** factível e já presente hoje (filesystem > 60%), mas não é um experimento de volume de dados.
   Se usada, deve ser rotulada "ocupação do filesystem", nunca "V20/V60".
3. **Alternativa honesta (E):** ocupação do universo em volumes limitados por quota (por exemplo 20/40/60%), mantendo o dataset S3.
   Exige criar quotas ou filesystems, o que está **fora da autorização atual**.
4. **Escopo:** nada disso afirma que V60 seja impossível no Cassandra. As conclusões valem para os universos congelados, os
   contratos de dados e este host.
