# TSBS e TPCx em S2/S3 com quatro máquinas: passo a passo e prompts (cópias e avisos automáticos entre máquinas)

> Anexar em **todos** os chats: `SchemaLens_novo_protocolo_TPCx_TSBS.md` (especificação do protocolo) e este arquivo.
> Os prompts fazem referência às Seções 3 a 6b deste arquivo, que valem para todas as máquinas.

---

## 1. Máquinas e divisão do trabalho

| Máquina | IP | Usuário | Pasta de trabalho (BASE) | Caixa de entrada (INBOX) | Papel |
|---|---|---|---|---|---|
| **A** | <IP_A> | <usuario> | pasta atual do repositório (já existe) | /home/<usuario>/schemalens_inbox | gera a cápsula; desenvolve o código TSBS; piloto S1; **TSBS S2**; consolidação final |
| **B** | <IP_B> | <usuario_B> | /home/<usuario_B>/Documents/schemalens/schemalens_cassandra | BASE/inbox | desenvolve o código TPCx; calibração S0/S1; **TPCx S2** |
| **C** | <IP_C> | <usuario> | /home/<usuario>/Documents/schemalens | BASE/inbox | calibração S1; **TSBS S3** (só coorte natural) |
| **D** | <IP_D> | <usuario> | /home/<usuario>/schemalens | BASE/inbox | calibração S0/S1; **TPCx S3** |

O repositório é clonado pelo próprio agente em `BASE/cassandra_schemalens` nas máquinas B, C e D. Nada vai para o
GitHub. Os arquivos circulam **automaticamente** entre as máquinas, por SSH com chave (Seção 6):

| Arquivo | De → para | Quando |
|---|---|---|
| Cápsula de ambiente | A → B, C, D | ~1 h depois do início |
| Pacote de código TSBS | A → C | ~dia 3 |
| Pacote de código TPCx | B → D | ~dia 2–3 |
| Pacotes de resultados | B, C, D → A | fim de cada campanha |

---

## 2. Passo a passo para você

### 2.1 Uma vez só: liberar o SSH entre as máquinas (cerca de 15 minutos)

As cópias usam SSH com chave: depois da configuração, uma máquina envia arquivos para outra sem pedir senha.

**(a) Em cada uma das quatro máquinas**, instale e ligue o servidor SSH e o rsync, e libere a porta 22 se houver
firewall:
```
sudo apt update && sudo apt install -y openssh-server rsync
sudo systemctl enable --now ssh
sudo ufw status            # se aparecer "active", rode a linha abaixo
sudo ufw allow 22/tcp
```

**(b) Na máquina A**, crie uma chave (aperte Enter nas perguntas) e entregue-a às máquinas B, C e D. Cada
`ssh-copy-id` pede **uma única vez** a senha do usuário de destino; na primeira conexão, responda `yes`:
```
ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519
ssh-copy-id <usuario_B>@<IP_B>
ssh-copy-id <usuario>@<IP_C>
ssh-copy-id <usuario>@<IP_D>
```

**(c) Na máquina B** (ela envia para D e para A):
```
ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519
ssh-copy-id <usuario>@<IP_D>
ssh-copy-id <usuario>@<IP_A>
```

**(d) Nas máquinas C e D** (elas enviam para A), em cada uma:
```
ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519
ssh-copy-id <usuario>@<IP_A>
```
Se a máquina já tiver uma chave em `~/.ssh/id_ed25519`, o `ssh-keygen` pergunta se quer sobrescrever. Responda `n` e
use a chave existente no `ssh-copy-id`.

**(e) Teste.** Cada linha deve imprimir o nome da máquina de destino **sem pedir senha**:
```
# na A:
ssh -o BatchMode=yes <usuario_B>@<IP_B> hostname
ssh -o BatchMode=yes <usuario>@<IP_C> hostname
ssh -o BatchMode=yes <usuario>@<IP_D> hostname
# na B:
ssh -o BatchMode=yes <usuario>@<IP_D> hostname
ssh -o BatchMode=yes <usuario>@<IP_A> hostname
# na C e na D:
ssh -o BatchMode=yes <usuario>@<IP_A> hostname
```
Se alguma linha pedir senha ou der erro, repita o `ssh-copy-id` correspondente, ou veja se o firewall está bloqueando.

**Opcional, depois do experimento:** para revogar o acesso, apague a linha correspondente em `~/.ssh/authorized_keys`
na máquina de destino.

### 2.2 Para o Claude Code não pedir confirmação a cada comando

Por padrão, o Claude Code pede aprovação antes de muitos comandos. Para campanhas de dias, há duas opções:
- **mais segura:** criar uma lista de comandos permitidos nas configurações do projeto (por exemplo `docker`, `rsync`,
  `ssh`, `python`, `git`, `nodetool`) e aprovar o resto quando aparecer;
- **mais simples, só em máquinas dedicadas ao experimento:** iniciar com `claude --dangerously-skip-permissions`. O
  agente executa sem perguntar; use apenas nessas máquinas e com os prompts deste arquivo.

### 2.3 Instalar o painel (uma vez, na máquina A, antes de iniciar os agentes)

Copie a pasta `painel_schemalens` para a máquina A e siga o `LEIA-ME.md` dela: um comando instala o status e os hooks
nas quatro máquinas, e outro deixa o painel no ar em `http://localhost:8765/painel.html`.

### 2.4 Iniciar as quatro máquinas (pode ser tudo ao mesmo tempo)

1. **Máquina A:** abra um terminal na pasta do repositório, inicie o Claude Code, anexe os dois arquivos e cole o
   **prompt A** (Seção 7).
2. **Máquinas B, C e D:** crie a pasta BASE da Seção 1 (`mkdir -p <BASE>`), abra um terminal nela, inicie o Claude
   Code, anexe os dois arquivos e cole o prompt da máquina (**B**, **C** ou **D**). Elas esperam sozinhas a cápsula
   chegar da A.
3. **Deixe as quatro sessões abertas** e as máquinas ligadas. Os prompts desativam a suspensão automática durante a
   campanha.

### 2.5 Durante e depois

- Digite a senha de `sudo` quando for pedida (configuração do Docker, `sysctl`, suspensão).
- Você só é chamado nas paradas P1–P4 (Seção 4). O painel mostra em laranja ou vermelho quando alguma máquina precisa
  de você.
- No fim, a máquina A recebe os três pacotes de resultados, faz a consolidação sozinha e avisa quando
  `STEP11_REPORT.md` e `TABLES_FOR_ARTICLE.md` estiverem prontos.
- Se uma sessão fechar ou a máquina reiniciar, abra o Claude Code de novo na mesma pasta e cole o mesmo prompt. O
  agente lê o `STATE.json` e continua de onde parou.

---

## 3. Mudanças de protocolo adotadas (registro obrigatório)

Em relação ao protocolo original do Step 7, as campanhas S2/S3 usam:

| ID | Mudança | Benchmark | Natureza |
|---|---|---|---|
| D1 | Deadline lógico por consulta (TPCx 10 s; TSBS 30 s, ou 60 s pela regra R1), com censura e as métricas QCR, TR, CML e quantis limitados | ambos | protocolo novo (especificação anexa) |
| D2 | Subconjunto de variantes: TPCx 6, TSBS 8 | ambos | escopo; sem regret global |
| D3 | Rodadas do TSBS: 6 em S2 e 3 em S3 (regra R2) | TSBS | escopo |
| D4 | Compactação e flush da keyspace medida permitidos e registrados | TPCx | regra de admissão |
| D5 | Outbox gravado em lotes (as mutações enviadas ao Cassandra são idênticas) | TPCx | contabilidade do cliente |
| D6 | Estado semente restaurado de um snapshot por variante (hash registrado), em vez de recarregado a cada repetição | TPCx | preparação |
| D7 | Limpeza (DROP) das keyspaces de execuções novas já concluídas, depois do hash e da auditoria | TPCx | ambiente |
| D8 | Oráculo calculado uma vez por consulta antes da campanha e conferência de todas as respostas depois da janela, em vez da pré-checagem por variante e da comparação dentro do laço | TSBS | momento da validação |
| D9 | Aquecimento de 1 rodada, sujeito ao deadline | TSBS | preparação |
| D10 | TSBS S3 só na coorte natural (a alinhada fica em S0–S2) | TSBS | escopo |
| D11 | S2 e S3 medidos em máquinas diferentes (A, B, C e D), réplicas com o mesmo hardware, imagem (mesmo digest) e configuração, com calibração em S0/S1 | ambos | ambiente |
| D12 | Inferência principal no nível da repetição (hierárquica) | ambos | análise |

**Como cada resultado deve deixar isso explícito:**
- **Registros brutos:** toda linha tem `protocol_version` (por exemplo `TSBS-DL-1.0`, `TPCX-DL-1.0`), `machine_id`
  (A/B/C/D), `cohort_scope` e `deviation_ids` (por exemplo `D1;D2;D3;D8;D9;D11;D12`).
- **Tabelas de análise:** colunas `protocol_version`, `machine_id` e `deviation_ids`, e uma nota de rodapé por tabela.
- **Relatórios:** cada `STEP10_*_REPORT.md` abre com a seção **"Protocolo e desvios em relação ao Step 7"**, com a tabela
  acima, e todos os números vêm com o rótulo do protocolo.
- **Para o artigo:** cada `TABLES_FOR_ARTICLE.md` traz, em português e em inglês, a nota padrão das tabelas, por
  exemplo: *"Measured under the bounded-deadline protocol (TSBS-DL-1.0; deviations D1–D3, D8–D12); not directly
  comparable with the exhaustive S0/S1 protocol."*, e um parágrafo de método que descreve D1–D12.
- `PROTOCOL_DEVIATIONS.md` em cada pasta `step10_*`, com a lista de desvios e a justificativa de cada um.

---

## 4. Autonomia e paradas (válido para todas as máquinas)

Os agentes **não pedem autorização** entre as fases. Eles aplicam as regras da Seção 5, registram cada decisão em
`DECISIONS.json` e mandam um resumo curto ao fim de cada fase, sem esperar resposta. Eles **param e esperam você**
somente em três casos:

- **P1, paridade:** a máquina não pode ficar idêntica à A num item crítico: digest da imagem, versão do Cassandra
  (4.1.12), modelo de CPU, topologia dos cpusets, limites de memória ou swap.
- **P2, integridade:** um artefato protegido mudou, o oráculo novo não é equivalente ao atual, um teste falhou ou há
  uma resposta incorreta sem explicação.
- **P3, orçamento:** a duração recalculada passou do teto: TSBS S3 > 48 h ou TPCx S3 > 120 h.
- **P4, rede:** uma rota SSH necessária falhou de forma persistente (Seção 6).

Também param para pedir algo que só você pode fornecer, como a senha de `sudo`. Arquivos de outras máquinas chegam
sozinhos (Seção 6): esperar por eles não é uma parada.

**Ações destrutivas:** nada é apagado, exceto as keyspaces das próprias execuções novas (D7). Os outboxes são
comprimidos e nunca apagados. Nenhum artefato dos Steps 1–8 nem do 8D muda, e nada vai para o GitHub.

---

## 5. Regras de decisão pré-declaradas

- **R1, deadline do TSBS:** 30 s. Passa a 60 s somente se a projeção do piloto (latências por classe em S1 × 10 para S2,
  × 100 para S3) indicar TR > 50% para **todas** as variantes, incluindo B e Raw, em mais da metade das classes que leem
  a população inteira. A decisão é tomada antes de medir S2 e vale para S2 e S3.
- **R2, rodadas do TSBS:** 6 em S2 e 3 em S3, se a subamostragem offline do S1 completo (12 rodadas) mantiver τ de
  Kendall ≥ 0,8 e o mesmo conjunto de empate do melhor; caso contrário, manter e declarar a limitação.
- **R3, repetições do TPCx:** 5. Passam a 3 somente se, no S1, 3 repetições reproduzirem o ranking e o conjunto de
  empate das 5 (τ ≥ 0,9) **e** a projeção do S3 com 5 repetições passar do teto P3.
- **R4, ordenação sob deadline:** QCR primeiro e CML como desempate, congelada antes de medir e declarada como regra
  nova.
- **R5, calibração entre máquinas:** em B, C e D, a calibração (S0/S1) é **descritiva**: as razões por variante em
  relação à máquina de referência são relatadas, e a campanha segue. Ela vira P1 só se o ranking das variantes de
  referência se inverter além do piso A/A **e** o relatório de paridade mostrar uma diferença de configuração.
- **R6:** nunca estimar ou imputar latência, nem aumentar timeouts depois de ver o efeito. Timeout é um resultado.

---

## 6. Rede e transferências automáticas (válido para todas as máquinas)

**Endereços:** os da Seção 1. Toda conexão usa `ssh -o BatchMode=yes` (nunca pede senha; se falhar, é erro).

**Teste inicial de conectividade:** cada máquina testa, logo no início, as rotas que vai usar:
- A → B, C, D;
- B → D, A;
- C → A;
- D → A.

Se uma rota falhar 3 vezes seguidas (espera de 1 min entre tentativas), é a parada **P4**.

**Envio de um arquivo `X` para a máquina de destino:**
1. `ssh destino mkdir -p INBOX_destino`;
2. `rsync -a --partial --bwlimit=40000 X destino:INBOX_destino/X.part`;
3. confira o SHA-256 remoto (`ssh destino sha256sum INBOX_destino/X.part`) contra o local;
4. `ssh destino "mv INBOX_destino/X.part INBOX_destino/X && echo <sha256>  X > INBOX_destino/X.sha256 && touch INBOX_destino/X.READY"`.

O marcador `.READY` é sempre o **último** passo: o receptor só usa arquivos completos e conferidos. Uma falha de rede
gera nova tentativa com espera crescente (1, 2, 4, 8 min); depois de 1 h de falhas, é a parada P4.

**Recebimento:** o agente que espera um arquivo verifica `INBOX/X.READY` a cada 2 minutos, num laço em segundo plano
com tempo máximo de 2 h, e renova o laço até o arquivo chegar. Então ele confere o SHA-256 e registra a chegada no
`STATE.json`. Esperar um arquivo **não** é uma parada e não envolve você.

**Não atrapalhar medições:** enquanto uma máquina está dentro de uma janela de medição, ela mantém o arquivo
`INBOX/MEASURING`. O remetente consulta esse arquivo (`ssh destino test -e INBOX_destino/MEASURING`) e, se existir,
espera e tenta de novo a cada 5 minutos. Uma máquina também **não envia nada** enquanto ela mesma estiver medindo. O
limite de banda do rsync reduz ainda mais o impacto em disco.

**Estado e retomada:** cada máquina mantém `BASE/STATE.json` (fases concluídas, arquivos enviados e recebidos, com
hashes). Ao receber o prompt de novo, o agente lê esse arquivo e retoma de onde parou, sem repetir envios já
confirmados.

**Suspensão:** no início, o agente desativa a suspensão automática
(`sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target`), registra isso e reverte no
fim da campanha da máquina.

---

## 6b. Painel de acompanhamento (válido para todas as máquinas)

Cada máquina tem o utilitário de status do painel, instalado por você antes de iniciar os agentes (pasta
`painel_schemalens`, arquivo `LEIA-ME.md`):

| Máquina | PAINEL |
|---|---|
| A | /home/<usuario>/sl_painel |
| B | /home/<usuario_B>/Documents/schemalens/schemalens_cassandra/sl_painel |
| C | /home/<usuario>/Documents/schemalens/sl_painel |
| D | /home/<usuario>/schemalens/sl_painel |

O agente **deve** manter o status atualizado com `python3 PAINEL/sl_status.py set ...`:
- **início de cada fase:** `--state running --phase "<fase>" --msg "<o que está fazendo>"`;
- **durante campanhas e cargas longas:** o próprio executor atualiza `--progress` (0–1) e `--eta` (data e hora
  previstas) pelo menos a cada 5 minutos;
- **antes de esperar um arquivo de outra máquina:** `--state waiting_file --msg "aguardando <arquivo> da máquina X"`;
- **antes de qualquer comando que possa pedir senha (sudo) ou outra ação humana:**
  `--state waiting_user --msg "digite a senha de sudo no terminal da máquina <X>"`, voltando a `running` logo depois;
- **paradas P1–P4:** `--state stopped_P<n> --msg "<motivo e o que o usuário precisa fazer>"`;
- **erro sem recuperação automática:** `--state error --msg "<resumo>"`;
- **fim da campanha da máquina:** `--state done --msg "<resumo e caminho do relatório>"`.

Nunca coloque senhas ou segredos nas mensagens. Os hooks do Claude Code instalados nesta máquina (avisos de permissão,
de espera e de atividade) alimentam o mesmo arquivo; não os remova nem os altere.

---

## 7. Prompt A — máquina A (cápsula + código TSBS + TSBS S2)

```text
Contexto: repositório cassandra_schemalens, ramo experiment/scales-tsdb-stepwise (HEAD c6a2c32), com os diretórios
locais scales_benchmarks/tsdb/step08d_scientific_audit/ e step09/, que NÃO vão para o GitHub (nada de commit ou push).
Os anexos SchemaLens_novo_protocolo_TPCx_TSBS.md e prompts_escalas_S2_S3_v6.md são a estratégia aprovada. Siga
rigorosamente as Seções 3 (desvios e registro), 4 (autonomia e paradas P1–P4), 5 (regras R1–R6) e 6 (rede e transferências) do segundo arquivo.
Leia também step07_performance/STEP07_REPORT.md, step08_final_analysis/STEP08_REPORT.md, o relatório do 8D e
step09/STEP09_RUNTIME_DECOMPOSITION.csv. Esta é a máquina A (machine_id = A, IP <IP_A>, usuário <usuario>,
INBOX /home/<usuario>/schemalens_inbox). Antes de tudo: teste de conectividade A → B, C, D (Seção 6), desativação da
suspensão e criação de STATE.json.

Atualize o painel conforme a Seção 6b. Trabalhe de forma autônoma; ao fim de cada fase, mande um resumo curto sem esperar resposta.

FASE A0 — Cápsula de ambiente (primeira hora; não altera nada da máquina A). Crie ~/schemalens_env_capsule/ e empacote
como schemalens_env_capsule_<data>.tar com SHA256SUMS:
- imagem: docker save cassandra@sha256:25f6a4d5c258fa7295cb4f4ccd7d94a21e565a1040ba1c205455fc11ff8041fc (gzip) e
  docker image inspect;
- docker version e docker info; docker inspect dos nós sl_scales_tsdb_rf3_n1..n3 e da rede sl_scales_tsdb_rf3_net;
  step05_cluster/config/cluster_config.json e cluster/cluster_ctl.py; NODE_RUN_SPEC.md com os comandos exatos de criação
  dos nós, incluindo --memory-swap 6g;
- de dentro de um nó: cassandra.yaml, jvm*.options, cassandra-env.sh, nodetool version e versão do Java;
- do host: lscpu, lscpu -e, modelo da CPU, uname -a, /etc/os-release, sysctl (vm.swappiness, vm.max_map_count,
  vm.dirty_*), THP, governador de CPU, modelo e firmware do SSD, opções de montagem dos volumes Docker;
- Python: versão, requirements-lock.txt, pip freeze do .venv, versão do cassandra-driver; Java do gerador;
- manifests/PROTOCOL_FREEZE.json e o código congelado do Step 7; manifestos de datasets do Step 3
  (05_tpcx_generation_manifest.json, 07_tsbs_generation_manifest.json); datasets TPCx S0–S3 de
  scales_benchmarks_data/tpcx/; resultados TPCx e TSBS S0/S1 originais (QUERY_CLASS_RESULTS, RAW_RECORDS, análises do
  Step 7) para as calibrações; step09/STEP09_RUNTIME_DECOMPOSITION.csv;
- ENV_FINGERPRINT_A.json resumindo tudo em campos comparáveis;
- cópia de segurança do repositório público: git bundle create cassandra_schemalens_c6a2c32.bundle c6a2c32 (só o
  histórico até c6a2c32, que já é público; sem os diretórios locais step08d_scientific_audit/ e step09/, que não são
  versionados), com SHA-256.
Sem dados do TSBS nem do IoT, sem segredos. ENVIE a cápsula automaticamente (Seção 6) para as INBOX de B
(<usuario_B>@<IP_B>), C (<usuario>@<IP_C>) e D (<usuario>@<IP_D>), confirme os três .READY e siga
para a próxima fase.

FASE A1 — Desenvolvimento TSBS (offline): deadline lógico no executor TSBS cobrindo o QueryPlan inteiro (chamadas,
páginas, retries, processamento no cliente; relógio monotônico; tempo restante recalculado antes de cada operação; nada
novo depois do prazo; cancelamento e drenagem fora da latência lógica; timeouts de driver e servidor coerentes e iguais
para todas as variantes, conferidos na versão efetiva); status completed_correct/timeout/error/incorrect/infra_failure;
métricas QCR, TR, erros, CML e p50/p95/p99 limitados; colunas protocol_version, machine_id, cohort_scope e
deviation_ids (Seção 3); D8 (oráculo pré-calculado por consulta em DuckDB ou lotes, com AVG por soma/contagem, e
conferência pós-janela de todas as respostas; resposta parcial não é sucesso; nunca usar a resposta do Cassandra como
oráculo); D9 (aquecimento de 1 rodada com deadline); cronômetros por fase. Valide o oráculo novo contra o atual em S0,
S1 e S2 (janelas não alinhadas, máximos, predicados, últimos pontos). Testes: paginação, retries, cancelamento,
drenagem, trabalho CPU-bound, o caso "1000 chamadas de 100 ms" e os testes dos Steps 2–8 e 8D. Falha → P2.

FASE A2 — Decisões offline: aplique R2 (subamostragem de 6 e 3 rodadas no S1 completo) e R1 (projeção do TR); aplique
retrospectivamente o deadline a S0 e S1 (descritivo, declarando que a censura retrospectiva não reproduz o
cancelamento).

FASE A3 — Piloto em S1 (8 variantes, rodadas e deadline decididos), comparado com o S1 original. Meça o custo por
variante e recalcule as durações de S2 e S3. Congele PROTOCOL_TSBS_DL_FREEZE.json com hash (versão TSBS-DL-1.0;
variantes H1 H_b232019d3428, H2 H_a3de37f3ff0e, H3 H_86ec1f5bf644, H4 H_b9a08f03123b, H5 H_4829284e27af, Raw
H_4c07db3d50ba, B B_tsbs_series_bigint, H1-AA; workload, sementes, deadline, rodadas, coortes por escala (S2 natural e
alinhada; S3 só natural, D10), regras de falha, ordem contrabalanceada, topologia, R4, versões, desvios D1–D12).
Gere o PACOTE DE CÓDIGO TSBS (tsbs_dl_bundle_<data>.tar com SHA256SUMS): código do executor e do oráculo, testes,
freeze, resultados do piloto da máquina A (para a calibração de C) e instruções. ENVIE-o automaticamente para a INBOX
de C (<usuario>@<IP_C>, Seção 6), confirme o .READY e siga.

FASE A4 — TSBS S2 (coortes natural e alinhada) nesta máquina (mantenha INBOX/MEASURING durante cada janela): preflight (swap = 0 no cgroup, digest, disco), carga com o
carregador de memória limitada do Step 6, validação exaustiva do conteúdo, oráculo pré-calculado e campanha. Monitor
HTML em step10_tsbs_deadline/monitor/index.html (progresso, ETA, QCR/TR por variante, janelas válidas/descartadas,
swap, pausas, compactação, disco). Guardas herdadas do Step 7 (swap, OOM, pausa de JVM > 5 s, nós UN, compactação de
outras keyspaces); janela inválida é repetida; retomada por execução; INTERRUPTIONS.json.

FASE A5 — Análise do S2: tabelas por classe, coorte e agregadas (QCR, TR, erros, CML, p50/p95/p99 limitados,
armazenamento), crescimento S1→S2, comparação com B e Raw, métricas relativas ao subconjunto, com nome e escopo
explícitos (sem regret global). Gere STEP10_TSBS_S2_REPORT.md (em português, abrindo com "Protocolo e desvios em relação
ao Step 7"), PROTOCOL_DEVIATIONS.md e TABLES_FOR_ARTICLE.md (com a nota de rodapé em PT e EN).

Tudo em scales_benchmarks/tsdb/step10_tsbs_deadline/, com HASHES_BEFORE/AFTER e a guarda de integridade do 8D (check
antes; after no fim).

FASE A6 — Consolidação automática: espere na INBOX de A os três pacotes de resultados
(step10_tpcx_S2_hostB_results.tar, step10_tsbs_S3_hostC_results.tar e step10_tpcx_S3_hostD_results.tar, cada um com
.sha256 e .READY). Ao chegarem todos, execute exatamente o que está descrito na Seção 11 de prompts_escalas_S2_S3_v6.md
(consolidação), sem pedir autorização. Reverta a desativação da suspensão e me avise com o caminho de STEP11_REPORT.md
e TABLES_FOR_ARTICLE.md.
```

---

## 8. Prompt B — máquina B (réplica + código TPCx + TPCx S0, S1 e S2)

```text
Contexto: máquina B (machine_id = B, IP <IP_B>, usuário <usuario_B>,
BASE /home/<usuario_B>/Documents/schemalens/schemalens_cassandra, INBOX BASE/inbox), mesmo hardware da máquina A. O
repositório ainda não está nesta máquina: você mesmo vai obtê-lo no passo 0 da FASE B0. A cápsula de ambiente chega
sozinha da máquina A na INBOX (Seção 6). Antes de tudo: crie BASE e INBOX, crie STATE.json, desative a suspensão, teste
B → D e B → A e espere a cápsula (schemalens_env_capsule_*.tar.READY), conferindo o SHA256SUMS.
Os anexos SchemaLens_novo_protocolo_TPCx_TSBS.md e prompts_escalas_S2_S3_v6.md são a estratégia aprovada. Siga
rigorosamente as Seções 3 a 6 do segundo arquivo. Leia também step07_performance/STEP07_REPORT.md (§21) e
step08_final_analysis/STEP08_REPORT.md. Atualize o painel conforme a Seção 6b. Trabalhe de forma autônoma; ao fim de cada fase, mande um resumo curto sem
esperar resposta.

FASE B0 — Réplica exata do ambiente (comum a B, C e D):
0. Repositório: clone https://github.com/profhudsonafonso/cassandra_schemalens.git em BASE/cassandra_schemalens (BASE
   da sua máquina, Seção 1), faça
   checkout do ramo experiment/scales-tsdb-stepwise e confirme que o HEAD é c6a2c32 (se o ramo tiver avançado, faça
   checkout exato de c6a2c32 e registre isso). Sem acesso ao GitHub, use o bundle da cápsula
   (git clone <INBOX>/…/cassandra_schemalens_c6a2c32.bundle BASE/cassandra_schemalens), depois de conferir o SHA-256.
   Trabalhe sempre dentro de BASE/cassandra_schemalens; não faça commit nem push.
1. Mesma versão do Docker da cápsula (ou a mais próxima da mesma série, registrando a diferença).
2. docker load da cápsula; confirme o digest sha256:25f6a4d5c258fa7295cb4f4ccd7d94a21e565a1040ba1c205455fc11ff8041fc e
   nodetool version = 4.1.12 (nunca use pull de tag).
3. Mesmos sysctl (vm.swappiness, vm.max_map_count, vm.dirty_*), THP e governador de CPU; registre os valores anteriores.
4. Rede e 3 nós conforme cluster_config.json e NODE_RUN_SPEC.md: mesmos nomes, IPs e subnet, cpusets 0-3, 4-7 e 12-15,
   6 GB, --memory-swap 6g, MAX_HEAP_SIZE=2G, HEAP_NEWSIZE=400M, mesmo snitch, DC e rack, partida sequencial com o seed
   primeiro; memory.swap.max = 0 no cgroup v2; cliente nas CPUs 8–11.
5. cassandra.yaml, jvm*.options e cassandra-env.sh de dentro dos nós idênticos aos da cápsula (diff vazio).
6. .venv com a mesma versão do Python e as mesmas dependências da cápsula; mesmo cassandra-driver.
7. ENV_FINGERPRINT_B.json e ENV_PARITY_REPORT.md comparados com ENV_FINGERPRINT_A.json. Diferença crítica → P1.

FASE B1 — Desenvolvimento TPCx (offline): deadline lógico de 10 s na leitura (QueryPlan inteiro, relógio monotônico,
nada novo depois do prazo, drenagem fora da latência; o deadline NÃO limita a ingestão: toda a ingestão prevista é
executada); status e métricas (QCR, TR, erros, CML, p50/p95/p99 limitados, ev/s); colunas protocol_version,
machine_id e deviation_ids; D4 (manutenção natural permitida e registrada por janela: compactações e flushes, duração,
bytes, backlog, SSTables, CPU, RAM, I/O, GC; continuam bloqueados atividade externa, outras cargas, compactação de
keyspaces anteriores, swap > 0, OOM, pausa de JVM > 5 s, nó fora de UN); D5 (outbox em lotes, com teste provando que as
mutações enviadas ao Cassandra são idênticas às do protocolo original); D6 (snapshot do estado semente por variante,
com hash, restaurado antes de cada repetição; teste provando estado idêntico ao da carga direta); D7 (DROP das keyspaces
de execuções novas concluídas, depois do hash e da auditoria); compressão dos outboxes depois do hash (nunca apagar);
auditoria com contagem paginada; cronômetros por fase. Testes: agenda e respostas de S0 idênticas às congeladas; o
deadline só muda o status das leituras que o ultrapassam; caso "muitas chamadas curtas". Falha → P2.

FASE B2 — Datasets TPCx S0–S3 da cápsula, com SHA-256 conferido. TPCx S0 e S1 nesta máquina, com o novo protocolo e as
6 variantes (H1 h_119222012d4e, H2 h_3f1449e05468, h_bdd6bbdce69f, baseline b_tpcx_logical_raw, H1-AA, baseline-AA).
Calibração descritiva (R5) contra os resultados originais da máquina A da cápsula: ranking, τ, conjunto de empate,
razões por variante, ingestão. Aplique R3 e recalcule as durações de S2 e S3. Congele PROTOCOL_TPCX_DL_FREEZE.json com
hash (versão TPCX-DL-1.0; variantes, workload, sementes, deadline, repetições, regras de falha e de manutenção, D1–D12,
ordem, topologia, R4, versões). Gere o PACOTE DE CÓDIGO TPCx (tpcx_dl_bundle_<data>.tar com SHA256SUMS: código, testes,
freeze, resultados S0/S1 da máquina B para a calibração de D, instruções). ENVIE-o automaticamente para a INBOX de D
(<usuario>@<IP_D>, Seção 6), confirme o .READY e siga.

FASE B3 — TPCx S2 (mantenha INBOX/MEASURING durante cada janela): preflight de disco, carga semente e snapshot por variante, corretude de todas as variantes e
campanha. Monitor HTML em step10_tpcx_S2_hostB/monitor/index.html (progresso, ETA, ingestão, compactações e flushes por
janela, QCR/TR, swap, pausas, disco). Retomada por execução; INTERRUPTIONS.json.

FASE B4 — Análise de S0–S2 desta máquina: QCR, TR, erros, CML, p50/p95/p99 limitados, ingestão, armazenamento e
telemetria de manutenção; latência em função do tamanho das partições TS3; sensibilidade com e sem janelas com
compactação ativa; métricas relativas ao subconjunto (sem regret global). Gere STEP10_TPCX_S2_REPORT.md (em português,
abrindo com "Protocolo e desvios em relação ao Step 7"), PROTOCOL_DEVIATIONS.md, ENV_PARITY_REPORT.md e
TABLES_FOR_ARTICLE.md (com a nota em PT e EN). Empacote os resultados (sem dados brutos grandes, com hashes) em
step10_tpcx_S2_hostB_results.tar e ENVIE-o automaticamente para a INBOX de A (<usuario>@<IP_A>,
/home/<usuario>/schemalens_inbox; respeite o MEASURING de A, Seção 6). Reverta a desativação da suspensão e me avise.

Tudo em scales_benchmarks/tsdb/step10_tpcx_S2_hostB/, com HASHES_BEFORE/AFTER do repositório clonado (nada fora dessa
pasta muda).
```

---

## 9. Prompt C — máquina C (réplica + TSBS S3, só coorte natural)

```text
Contexto: máquina C (machine_id = C, IP <IP_C>, usuário <usuario>, BASE /home/<usuario>/Documents/schemalens,
INBOX BASE/inbox), mesmo hardware da máquina A. O repositório ainda não está nesta máquina: você mesmo vai obtê-lo no
passo 0 da FASE C0. A cápsula de ambiente e, depois (cerca do dia 3), o pacote de código TSBS (tsbs_dl_bundle_*.tar)
chegam sozinhos da máquina A na INBOX (Seção 6). Antes de tudo: crie BASE e INBOX, crie STATE.json, desative a
suspensão, teste C → A e espere a cápsula (.READY), conferindo o SHA256SUMS. Os anexos SchemaLens_novo_protocolo_TPCx_TSBS.md e
prompts_escalas_S2_S3_v6.md são a estratégia aprovada; siga rigorosamente as Seções 3 a 6 do segundo arquivo.
Atualize o painel conforme a Seção 6b. Trabalhe de forma autônoma; ao fim de cada fase, mande um resumo curto sem esperar resposta.

FASE C0 — Repositório e réplica exata do ambiente: execute os passos 0–7 da FASE B0 do prompt B (prompts_escalas_S2_S3_v6.md, Seção
8), gerando ENV_FINGERPRINT_C.json e ENV_PARITY_REPORT.md. Diferença crítica → P1.

FASE C1 — Dados (sem esperar o pacote): gere os datasets TSBS até S3 com os geradores, sementes e a extração aninhada do
Step 3 (mestre S3, commit do gerador e sementes do 07_tsbs_generation_manifest.json da cápsula) e confira os hashes
contra o manifesto. Verifique o espaço em disco para as 8 variantes em S3. Carregue as 8 variantes em S3 com o
carregador de memória limitada do Step 6 e faça a validação exaustiva do conteúdo. Ao terminar, avise que está pronta
para receber o pacote de código e espere tsbs_dl_bundle_*.tar.READY na INBOX (Seção 6; esperar não é uma parada).

FASE C2 — Ao receber o pacote: confira o SHA256SUMS, instale o código, rode todos os testes do pacote (falha → P2) e
confirme que PROTOCOL_TSBS_DL_FREEZE.json tem o hash declarado. Calibração descritiva (R5): carregue S1 e rode o mesmo
piloto S1 da máquina A (mesmas variantes, rodadas e deadline), comparando com os resultados do piloto de A que vêm no
pacote.

FASE C3 (mantenha INBOX/MEASURING durante cada janela) — Pré-calcule o oráculo S3 (memória limitada) para as chaves da coorte natural. Recalcule a duração do S3 com o
custo medido; se passar de 48 h, pare (P3). Execute o TSBS S3, só a coorte natural (D10), 3 rodadas, 5 repetições,
deadline congelado, ordem contrabalanceada; conferência pós-janela de todas as respostas (D8). Monitor HTML em
step10_tsbs_S3_hostC/monitor/index.html. Guardas herdadas do Step 7; janela inválida é repetida; retomada por execução;
INTERRUPTIONS.json.

FASE C4 — Análise do S3: tabelas por classe e agregadas (QCR, TR, erros, CML, p50/p95/p99 limitados, com percentis
censurados indicados, e armazenamento), crescimento S1→S3, comparação com B e Raw, métricas relativas ao subconjunto
(sem regret global). Gere STEP10_TSBS_S3_REPORT.md (em português, abrindo com "Protocolo e desvios em relação ao Step
7"), PROTOCOL_DEVIATIONS.md, ENV_PARITY_REPORT.md e TABLES_FOR_ARTICLE.md (com a nota em PT e EN). Empacote os
resultados (sem dados brutos grandes, com hashes) em step10_tsbs_S3_hostC_results.tar e ENVIE-o automaticamente para
a INBOX de A (<usuario>@<IP_A>, /home/<usuario>/schemalens_inbox; respeite o MEASURING de A, Seção 6). Reverta a
desativação da suspensão e me avise.

Tudo em scales_benchmarks/tsdb/step10_tsbs_S3_hostC/, com HASHES_BEFORE/AFTER do repositório clonado.
```

---

## 10. Prompt D — máquina D (réplica + TPCx S3)

```text
Contexto: máquina D (machine_id = D, IP <IP_D>, usuário <usuario>, BASE /home/<usuario>/schemalens, INBOX
BASE/inbox), mesmo hardware da máquina A. O repositório ainda não está nesta máquina: você mesmo vai obtê-lo no passo 0
da FASE D0. A cápsula de ambiente chega sozinha da máquina A, e o pacote de código TPCx (tpcx_dl_bundle_*.tar) chega
sozinho da máquina B (cerca do dia 2–3), ambos na INBOX (Seção 6). Antes de tudo: crie BASE e INBOX, crie STATE.json,
desative a suspensão, teste D → A e espere a cápsula (.READY), conferindo o SHA256SUMS. Os anexos
SchemaLens_novo_protocolo_TPCx_TSBS.md e prompts_escalas_S2_S3_v6.md são a estratégia aprovada; siga rigorosamente as
Seções 3 a 6 do segundo arquivo. Atualize o painel conforme a Seção 6b. Trabalhe de forma autônoma; ao fim de cada fase, mande um resumo curto sem esperar
resposta.

FASE D0 — Repositório e réplica exata do ambiente: execute os passos 0–7 da FASE B0 do prompt B (prompts_escalas_S2_S3_v6.md, Seção
8), gerando ENV_FINGERPRINT_D.json e ENV_PARITY_REPORT.md. Diferença crítica → P1.

FASE D1 — Dados (sem esperar o pacote): datasets TPCx S0–S3 da cápsula, com SHA-256 conferido; verificação de disco
para S3 (com os outboxes comprimidos). Ao terminar, espere tpcx_dl_bundle_*.tar.READY na INBOX (Seção 6; esperar não
é uma parada).

FASE D2 — Ao receber o pacote: confira o SHA256SUMS, instale o código, rode todos os testes (falha → P2) e confirme o
hash de PROTOCOL_TPCX_DL_FREEZE.json. Calibração descritiva (R5): rode TPCx S0 e S1 com o protocolo congelado e as 6
variantes, comparando com os resultados de B que vêm no pacote. Recalcule a duração do S3; se passar de 120 h, pare
(P3).

FASE D3 — (mantenha INBOX/MEASURING durante cada janela) TPCx S3 com o protocolo congelado (repetições conforme o freeze): preflight de disco, carga semente e snapshot
por variante (D6), corretude e campanha. Timeouts de leitura e da auditoria são registrados como resultados. Monitor
HTML em step10_tpcx_S3_hostD/monitor/index.html. Retomada por execução; INTERRUPTIONS.json.

FASE D4 — Análise do S3 e da calibração: as mesmas tabelas da FASE B4, mais a relação entre latência e partições TS3 de
~270–320 MB. Gere STEP10_TPCX_S3_REPORT.md (em português, abrindo com "Protocolo e desvios em relação ao Step 7"),
PROTOCOL_DEVIATIONS.md, ENV_PARITY_REPORT.md e TABLES_FOR_ARTICLE.md (com a nota em PT e EN). Empacote os resultados
(sem dados brutos grandes, com hashes) em step10_tpcx_S3_hostD_results.tar e ENVIE-o automaticamente para a INBOX de
A (<usuario>@<IP_A>, /home/<usuario>/schemalens_inbox; respeite o MEASURING de A, Seção 6). Reverta a desativação da
suspensão e me avise.

Tudo em scales_benchmarks/tsdb/step10_tpcx_S3_hostD/, com HASHES_BEFORE/AFTER do repositório clonado.
```

---

## 11. Prompt de consolidação (reserva manual; normalmente a máquina A faz isso sozinha na FASE A6)

```text
As campanhas terminaram: step10_tsbs_deadline/ (esta máquina, TSBS S2) e os pacotes step10_tpcx_S2_hostB_results.tar,
step10_tsbs_S3_hostC_results.tar e step10_tpcx_S3_hostD_results.tar em /home/<usuario>/schemalens_inbox. Confira os hashes e extraia cada um
em scales_benchmarks/tsdb/ com o mesmo nome. Em step11_unified_analysis/, com hashes antes e depois e sem alterar
nenhum artefato anterior (nada vai para o GitHub), produza a análise unificada em duas partes (Seção 9 de
SchemaLens_novo_protocolo_TPCx_TSBS.md):
(1) "Exhaustive design-space evaluation": IoT S0–S3 e TPCx/TSBS S0–S1 originais (máquina A, protocolo do Step 7), com
regret, Ibest, Inear e Pareto globais;
(2) "Large-scale selected-schema evaluation": TPCx S0–S3 (máquinas B e D) e TSBS S2–S3 (máquinas A e C) sob deadline,
com QCR, TR, erros, CML, caudas limitadas, ingestão, armazenamento e comportamento físico, escopo explícito e sem regret
global, e com as calibrações entre máquinas (relatórios de paridade e R5).
Toda tabela e figura informa protocol_version, machine_id e os desvios D1–D12 (Seção 3 de prompts_escalas_S2_S3_v6.md),
com a nota padrão em PT e EN. Inferência principal no nível da repetição. Trabalhe sem pedir autorização. Entregue
STEP11_REPORT.md e TABLES_FOR_ARTICLE.md, com as tabelas do artigo atualizadas, um parágrafo de método que descreva
D1–D12 e as quatro máquinas, e um parágrafo de ameaças à validade.
```

---

## 12. Cronograma esperado

| Dia | A | B | C | D |
|---|---|---|---|---|
| 0 | cápsula (1 h); início do desenvolvimento TSBS | réplica do ambiente; início do desenvolvimento TPCx | réplica do ambiente; geração e carga de S3 | réplica do ambiente; dados |
| 1–2 | desenvolvimento e testes | desenvolvimento; S0/S1; **pacote TPCx** | carga e validação de S3; espera do pacote | espera do pacote; **calibração S0/S1** |
| 3 | decisões; piloto S1; **pacote TSBS**; início do S2 | TPCx S2 | calibração S1; oráculo S3; TSBS S3 | TPCx S3 |
| 4 | TSBS S2 | análise | TSBS S3; análise | TPCx S3 |
| 5–6 | análise; consolidação | — | — | TPCx S3 (pior caso); análise |

**Estimativa:** **cerca de 5 dias corridos** (4–6) até a consolidação. O pior caso fica em torno de 8 dias, se a
ingestão do TPCx S3 degradar ou o desenvolvimento do deadline e do oráculo demorar mais.
