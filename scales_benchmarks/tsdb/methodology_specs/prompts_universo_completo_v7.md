# Universo viável completo do TPCx e do TSBS em S2/S3 (quatro máquinas): passo a passo e prompts

> Anexe em **todos** os chats: `SchemaLens_novo_protocolo_TPCx_TSBS.md`, `prompts_escalas_S2_S3_v6.md` (as Seções 4, 6 e
> 6b continuam valendo: paradas, mecânica de transferência e painel) e **este arquivo**, que tem precedência quando os
> dois divergirem.

---

## 1. O que esta campanha faz, em linguagem simples

A campanha anterior (Step 10) mediu só 6 variantes do TPCx e 8 do TSBS em S2/S3. Esta campanha mede **todas as
implantações viáveis** que faltam, na **mesma máquina** onde cada escala já foi medida. Assim, S2 e S3 passam a ter
regret, Ibest, Inear e retenção de Pareto globais, como S0/S1.

| Máquina | IP | Usuário | Faz |
|---|---|---|---|
| **A** | <IP_A> | <usuario> | **TSBS S2**: as 18 viáveis que faltam + 2 âncoras, com 12 rodadas (valida o número de rodadas); **consolidação final** |
| **B** | <IP_B> | <usuario_B> | **TPCx S2**: as 6 viáveis que faltam + 2 âncoras; depois **pré-carrega variantes do TSBS S3** para C; monta o **relatório final do TPCx** |
| **C** | <IP_C> | <usuario> | **TSBS S3**: as 26 variantes, coortes natural **e** alinhada |
| **D** | <IP_D> | <usuario> | **TPCx S3**: as 6 viáveis que faltam + 2 âncoras; depois **pré-carrega variantes do TSBS S3** para C |

O **universo** de cada benchmark é a mesma lista de variantes medida no protocolo exaustivo (Step 7):
- **TPCx:** 9 viáveis + referência + 2 cópias A/A = 12 por escala;
- **TSBS:** 24 viáveis + referência B + H1-AA = 26 por escala.

**Ordem de término esperada:** o TPCx termina primeiro (cerca de 1–1,5 dia). A máquina B monta logo o **relatório final
do TPCx** e o envia para A. O TSBS termina depois (cerca de 5,5–6 dias). A máquina A espera o que faltar e, no fim,
**consolida tudo** num relatório único. A regra completa está na Seção 7.

---

## 2. Passo a passo para você

As máquinas já estão configuradas: ambiente replicado, repositório clonado, painel instalado e SSH entre elas. Falta
pouco.

**2.1 Duas rotas SSH novas (uma vez, ~3 minutos).** B e D vão enviar dados para C. Nas máquinas indicadas:
```
# na máquina B:
ssh-copy-id <usuario>@<IP_C>
# na máquina D:
ssh-copy-id <usuario>@<IP_C>
# teste (deve imprimir o nome da máquina C, sem pedir senha), em B e em D:
ssh -o BatchMode=yes <usuario>@<IP_C> hostname
```

**2.2 Espaço em disco.** Em C, rode `df -h` na partição dos volumes do Docker: são necessários **pelo menos 250 GB
livres** (26 variantes do TSBS S3 mais a folga para compactação). Em A, B e D, 60 GB livres bastam.

**2.3 Painel.** Na máquina A, confira se o painel está no ar (`pgrep -af sl_dashboard.py`). Se não estiver:
`cd <pasta>/painel_schemalens && nohup python3 sl_dashboard.py > painel.log 2>&1 &` e abra
http://localhost:8765/painel.html.

**2.4 Iniciar as quatro sessões (ao mesmo tempo).** Em cada máquina, abra um terminal na mesma pasta da campanha
anterior:
- **A:** pasta do repositório;
- **B, C, D:** `BASE/cassandra_schemalens`.

Inicie o Claude Code (de preferência com `claude --dangerously-skip-permissions`, só nessas máquinas), anexe os três
arquivos e cole o prompt da máquina (Seções 8 a 11).

**2.5 Durante e depois.**
- Você só é chamado nas paradas P1–P4 (Seção 4) ou para a senha de `sudo`; o painel mostra quando isso acontece.
- Se uma sessão fechar, abra de novo na mesma pasta e cole o mesmo prompt: o agente lê o `STATE.json` e continua.
- Você recebe dois avisos:
  - o relatório final do TPCx pronto, vindo da máquina B (~dia 1,5);
  - o relatório final consolidado, vindo da máquina A (~dia 6).

---

## 3. Protocolo desta campanha e desvios novos

Versões: **TPCX-DL-1.1** e **TSBS-DL-1.1**. Elas são iguais às versões 1.0 (Step 10), com estas mudanças:

| ID | Mudança | Bench. | Natureza |
|---|---|---|---|
| D2* | **Universo completo** em vez do subconjunto: D2 deixa de valer nesta campanha | ambos | escopo (agora há métricas globais) |
| D13 | Reuso das variantes já medidas no Step 10 (mesma máquina, escala e protocolo), com 2 âncoras medidas de novo (regra R7) | ambos | reuso |
| D14 | TSBS S2 com 12 rodadas nas variantes novas: a análise principal usa as rodadas 1–6 de todas as 26 variantes (igual ao Step 10), e as rodadas 7–12 servem para validar o número de rodadas (R8). TSBS S3 mantém 3 rodadas | TSBS | escopo e validação |
| D15 | TSBS S3: variantes carregadas em B, C ou D e transferidas para C como snapshots por nó (RF3 em 3 nós: cada nó tem a réplica completa), conferidas por SHA-256, importadas com `nodetool import` e validadas pelo conteúdo (contagem e digest independente de ordem do Step 6). Keyspaces do Step 10 ainda presentes e válidas são reaproveitadas. A carga não é medida no cronômetro | TSBS | preparação |
| D16 | TSBS S3 nas duas coortes (o D10 deixa de valer); a coorte natural é medida de novo para as 8 variantes do Step 10, e a comparação com o Step 10 é relatada | TSBS | escopo |
| D17 | Tempo de carga do TSBS S3 (objetivo de escrita no Pareto) calibrado por máquina carregadora, pela variante comum Raw carregada em B, C e D (R10) | TSBS | análise |

Continuam valendo D1, D4–D9, D11 e D12, como no Step 10.

**Registro obrigatório** (como no Step 10):
- toda linha de registro bruto e toda tabela levam `protocol_version`, `machine_id`, `cohort_scope`, `deviation_ids` e
  `source_campaign` (`step10` para reusada, `step12` para nova);
- cada relatório abre com "Protocolo e desvios", e cada `TABLES_FOR_ARTICLE.md` traz a nota em PT e EN;
- `PROTOCOL_DEVIATIONS.md` em cada pasta nova.

---

## 4. Autonomia e paradas

Valem as regras da Seção 4 do v6: sem pedir autorização entre fases, com decisões registradas em `DECISIONS.json`.
As paradas P1–P4 continuam, com estes tetos de orçamento:

- **P3:** a duração projetada depois da primeira repetição passa de:
  - TPCx S2: 36 h;
  - TPCx S3: 60 h;
  - TSBS S2: 120 h;
  - TSBS S3: 192 h.

**Ações destrutivas:** só é permitido apagar:
- as keyspaces das próprias execuções novas do TPCx (D7);
- em B e D, os snapshots temporários de pré-carga, depois que C confirmar o hash e a validação da importação.

Nenhum artefato dos Steps 1–11 muda. Nada de commit, push ou envio ao GitHub.

---

## 5. Regras pré-declaradas (congeladas antes de medir)

- **R7, âncoras e reuso:**
  - âncoras: TPCx = H2 e baseline; TSBS S2 = H1 e Raw;
  - uma âncora passa se a razão de CML (âncora nova / Step 10) estiver dentro de max(piso A/A da célula no Step 10,
    3%), em cada coorte;
  - se as duas passarem, as variantes do Step 10 são reusadas;
  - se alguma falhar, a máquina mede de novo, automaticamente, todas as variantes reusadas daquela escala (sem parar)
    e registra isso.
- **R8, validação das rodadas (TSBS):**
  - nas 20 variantes novas do S2, compare os resultados com 3 e com 6 rodadas contra os de 12;
  - passa se τ de Kendall ≥ 0,8, o conjunto de empate com o melhor for o mesmo e a mudança da CML de cada variante
    for menor que o piso A/A, em cada coorte;
  - o resultado só **rotula** as conclusões: "validado" ou "limitação declarada";
  - ele não muda a campanha de C, que segue com 3 rodadas.
- **R9, regret sob deadline:**
  - o melhor é escolhido pela ordem R4 (maior QCR, depois menor CML), e o regret é a razão de CML do melhor membro de
    $\mathcal{H}_{bench}$ contra o melhor do universo;
  - se os dois tiverem QCR diferentes, relate a diferença de QCR junto com o regret;
  - no TSBS S3, relate também, como secundário, o regret restrito às classes sem censura em nenhuma variante;
  - Ibest estrito, Ibest (A/A), Inear (≤ 5%), rank 1 no empate e top-3 seguem as mesmas definições do Step 11;
  - o empate usa o critério por repetição: TPCx = intervalo t de 95% da razão contra o melhor contém 1; TSBS =
    veredito TIE do analisador congelado.
- **R10, Pareto empírico:**
  - **objetivos:** TPCx = CML de leitura, armazenamento vivo e tempo de ingestão; TSBS S2 = CML por coorte,
    armazenamento vivo e tempo de carga em A; TSBS S3 = CML por coorte, armazenamento vivo e tempo de carga
    calibrado (tempo / tempo do Raw na mesma máquina carregadora);
  - **tolerâncias:** as mesmas do Step 8 (latência = piso A/A, armazenamento = 2%, escrita = P95 da variação
    pareada);
  - **sensibilidade:** no S3, relate também o Pareto só com dois objetivos (CML e armazenamento).
- **R6 continua:** nunca imputar latência e nunca mudar o deadline depois de ver resultados.

---

## 6. Rede, pré-carga do TSBS S3 e reserva de trabalho

**Mecânica de envio:** a da Seção 6 do v6 (`.part`, SHA-256, `.READY` por último; o remetente respeita o `MEASURING`
do destino; tentativas 1, 2, 4, 8 min; P4 depois de 1 h).

**Rotas usadas:**
- A → B, D: pacote de pré-carga;
- A → C: freeze TSBS 1.1;
- B → D: freeze TPCx 1.1;
- B ↔ D: B busca o pacote de resultados de D;
- B → A e D → A: resultados;
- B → C e D → C: snapshots de pré-carga;
- C → A: resultados.

**Pré-carga do TSBS S3, com reserva atômica de variantes.** A lista ordenada das variantes a carregar fica em
`C:INBOX/preload/QUEUE.txt` (C a escreve). Para pegar uma variante, a máquina carregadora roda
`ssh C mkdir INBOX/preload/claims/<variante>`. Se o `mkdir` funcionar, a variante é dela; se falhar, outra máquina já
pegou, e ela tenta a próxima. Depois de carregar:
1. a carregadora roda `nodetool flush` e `nodetool snapshot` nos 3 nós;
2. empacota um tar por nó com SHA256SUMS e o envia para `C:INBOX/preload/<variante>/`;
3. grava `DONE.READY`.

C importa cada pacote (`nodetool import` nó a nó, depois de criar o esquema idêntico pelo catálogo congelado), valida o
conteúdo e grava `preload/<variante>/IMPORTED_OK`. Só então a carregadora apaga o seu snapshot temporário. Durante a
pré-carga, C ainda não está medindo, então não há conflito com `MEASURING`.

**Calibração do tempo de carga (D17/R10):** a primeira variante que B e D carregam é Raw, só para medir o tempo de
carga (não é enviada; C usa o seu próprio Raw). Os tempos de carga ficam em `LOAD_TIMES.json` com `machine_id`.

---

## 7. Quem termina primeiro: relatório final imediato, espera e consolidação

**Regra geral:** assim que **todas as escalas de um benchmark** estiverem medidas, o relatório final daquele benchmark é
montado **imediatamente**, completo e com as pendências marcadas. A máquina que o montou envia o relatório e espera o que
falta. Quando o outro benchmark terminar, a máquina A **consolida tudo** num relatório único. A máquina A não faz
análises pesadas enquanto ainda estiver medindo, para não interferir nas próprias janelas.

**Caso esperado: o TPCx termina primeiro.**
1. D termina o TPCx S3 e envia `step12_tpcx_S3_full_hostD_results.tar` para **B e A**.
2. B, ao ter o seu S2 e o pacote de D, monta **logo** o relatório final do TPCx em `step12_tpcx_final_report/`:
   - `STEP12_TPCX_FINAL_REPORT.md`, em português;
   - `TABLES_FOR_ARTICLE_TPCX.md`;
   - `ARTICLE_UPDATES_TPCX.md`, com o texto pronto para o artigo IS e para o artigo em português.

   No topo, ele traz o aviso: "Relatório final do TPCx. Pendente: TSBS (S2 em A, S3 em C); a consolidação final será
   feita pela máquina A." Ao montar, B interrompe a pré-carga só durante a análise e retoma depois.
3. B envia `step12_tpcx_FINAL_REPORT.tar` para A e me avisa.
4. A guarda o pacote, verifica o hash e **não** faz nada pesado enquanto mede. Ela registra no `STATE.json`:
   "TPCx final recebido; aguardando TSBS".
5. Quando o TSBS S2 (A) e o TSBS S3 (C, que envia para A) terminarem, A monta o relatório final do TSBS e, em seguida, a
   consolidação de tudo (Seção 12).

**Caso inverso: o TSBS termina primeiro.**
1. A, já sem medir, recebe o pacote de C e monta **logo** o relatório final do TSBS em `step12_tsbs_final_report/`, com
   o aviso de pendência do TPCx.
2. A me avisa e espera o pacote de B (relatório do TPCx) ou, na falta dele, os pacotes de resultados de B e D.
3. Quando eles chegarem, A consolida tudo.

**Reserva:** se B não conseguir montar o relatório do TPCx (erro sem recuperação), A o monta a partir dos pacotes de B e
D, depois que as próprias medições de A terminarem.

**Conteúdo mínimo de cada relatório final de benchmark:**
- **Universo completo por escala:** regret, Ibest estrito, Ibest (A/A), Inear, rank 1 no empate, top-3, retenção de
  Pareto estrita e com tolerância (R9, R10).
- **Comparações:** com o Step 7 (S0/S1, protocolo exaustivo) e com o Step 10/11 (subconjunto), deixando claro que os
  protocolos diferem.
- **Verificações:** resultado das âncoras (R7) e, no TSBS, da validação das rodadas (R8).
- **Medidas físicas:** armazenamento, partições, compactações (TPCx) e censura por classe (TSBS).
- **Ameaças à validade.**
- **Tabela 6 do artigo IS:** a linha correspondente preenchida (regret em S2/S3).

---

## 8. Prompt A — máquina A (TSBS S2 completo + pacote de pré-carga + consolidação final)

```text
Máquina A (machine_id = A, IP <IP_A>, usuário <usuario>, INBOX /home/<usuario>/schemalens_inbox), no repositório
cassandra_schemalens já usado no Step 10 (nada de commit, push ou GitHub). Os anexos SchemaLens_novo_protocolo_TPCx_TSBS.md,
prompts_escalas_S2_S3_v6.md e prompts_universo_completo_v7.md são a estratégia aprovada; o v7 tem precedência. Siga as
Seções 3 a 7 do v7 e as Seções 4, 6 e 6b do v6 (paradas, transferências, painel). Leia
step10_tsbs_deadline/STEP10_TSBS_S2_REPORT.md, step11_unified_analysis/STEP11_REPORT.md e o freeze TSBS-DL-1.0. Atualize o
painel conforme a Seção 6b do v6. Trabalhe de forma autônoma; ao fim de cada fase, mande um resumo curto sem esperar
resposta. Antes de tudo: STATE.json novo para o Step 12, desativação da suspensão, teste A → B, C, D, HASHES_BEFORE
dos Steps 1–11.

FASE A0 — Freeze e pacote de pré-carga (primeiras horas, antes de medir):
1. Liste o universo TSBS a partir do freeze do Step 7 (as mesmas 26 variantes medidas em S0/S1: 24 viáveis + B + H1-AA)
   e marque as 8 já medidas no Step 10. Congele PROTOCOL_TSBS_DL_1_1_FREEZE.json com hash: TSBS-DL-1.1 = 1.0 + D2*, D13–D17;
   lista completa com IDs, âncoras (H1, Raw), 12 rodadas no S2 (análise principal nas rodadas 1–6), 3 rodadas no S3,
   duas coortes em S2 e S3, ordem contrabalanceada, regras R7–R10, deadline de 60 s (o mesmo do Step 10).
2. Gere o pacote de pré-carga tsbs_S3_preload_bundle_<data>.tar com SHA256SUMS: o freeze 1.1, o código do executor e
   do carregador (bundle TSBS do Step 10 e carregador de memória limitada do Step 6), o DDL de cada variante pelo
   catálogo congelado, o validador de conteúdo e o dataset TSBS S3 (de scales_benchmarks_data; se não existir, gere-o
   com o gerador, as sementes e a extração aninhada do 07_tsbs_generation_manifest.json e confira os hashes).
3. ENVIE o freeze para a INBOX de C e o pacote de pré-carga para as INBOX de B e D (Seção 6 do v6). Confirme os .READY.

FASE A1 — TSBS S2 completo nesta máquina (mantenha INBOX/MEASURING em cada janela):
1. Verifique se as keyspaces S2 do Step 10 (8 variantes) ainda existem e passam na validação de conteúdo; reuse-as ou
   recarregue.
2. Carregue as 18 variantes viáveis que faltam, com validação exaustiva e tempo de carga registrado em LOAD_TIMES.json.
3. Use o oráculo S2 do Step 10, conferindo o hash; complete-o, se faltar alguma chave.
4. Campanha: 20 variantes (as 18 novas + as âncoras H1 e Raw), coortes natural e alinhada, 1 rodada de aquecimento
   e 12 rodadas medidas, 5 repetições com reinício a frio, ordem contrabalanceada, conferência pós-janela de todas as
   respostas (D8).
5. Guardas do Step 7; janela inválida é repetida; retomada; INTERRUPTIONS.json.
6. Recalcule a duração depois da primeira repetição; se passar de 120 h, pare (P3).

FASE A2 — Análise do S2 (logo ao terminar as medições de A):
- aplique R7; se alguma âncora falhar, meça de novo as 6 variantes reusadas;
- aplique R8 (3 e 6 contra 12 rodadas);
- calcule o universo completo do S2 com as rodadas 1–6: regret, Ibest, Ibest (A/A), Inear, rank 1 no empate, top-3
  e Pareto (R9, R10), por coorte.
Gere STEP12_TSBS_S2_REPORT.md, PROTOCOL_DEVIATIONS.md e as tabelas em scales_benchmarks/tsdb/step12_tsbs_S2_full_hostA/.

FASE A3 — Recebimento e relatórios finais (Seção 7 do v7):
- Enquanto A estiver medindo, apenas receba e verifique os hashes de step12_tpcx_FINAL_REPORT.tar (de B) e de
  step12_tpcx_S3_full_hostD_results.tar (de D), sem análise pesada; registre no STATE.json.
- Quando tiver o S2 (A) e step12_tsbs_S3_full_hostC_results.tar (C), monte o relatório final do TSBS em
  step12_tsbs_final_report/ (conteúdo mínimo da Seção 7 do v7).
- Se o TPCx ainda não tiver chegado, coloque no topo do relatório do TSBS o aviso de pendência, me avise e espere.
- Se B falhar, monte você mesmo o relatório do TPCx a partir dos pacotes de B e D (reserva da Seção 7).

FASE A4 — Consolidação final, quando os dois relatórios finais existirem. Em step13_final_full_universe/, sem alterar
nenhum artefato anterior, produza:
- STEP13_FINAL_REPORT.md (português): avaliação em duas partes.
  1. Universo completo em todas as escalas: IoT S0–S3; TPCx S0–S1 (Step 7) e S2–S3 (Step 12); TSBS S0–S1 (Step 7) e
     S2–S3 (Step 12), com os protocolos separados e rotulados.
  2. Comparação com os resultados do subconjunto do Step 10/11.
  Inclua também: a validação das rodadas, as âncoras, a calibração entre máquinas, as ameaças à validade e a tabela
  de cobertura final.
- TABLES_FOR_ARTICLE.md, com as notas em PT e EN.
- ARTICLE_UPDATES_IS.md: alterações numeradas para o artigo IS (Tabela 6 preenchida, texto da subseção de larga escala
  revisado com o universo completo, RQ3/RQ4, ameaças à validade), cada uma com o trecho atual e o texto novo.
- ARTICLE_UPDATES_PT.md: o mesmo para o artigo em português.
Guarda de hashes (HASHES_AFTER). Reverta a desativação da suspensão e me avise com os caminhos.
```

---

## 9. Prompt B — máquina B (TPCx S2 completo + pré-carga TSBS S3 + relatório final do TPCx)

```text
Máquina B (machine_id = B, IP <IP_B>, usuário <usuario_B>,
BASE /home/<usuario_B>/Documents/schemalens/schemalens_cassandra, INBOX BASE/inbox), trabalhando em
BASE/cassandra_schemalens, já usado no Step 10 (nada de commit, push ou GitHub). Os anexos SchemaLens_novo_protocolo_TPCx_TSBS.md,
prompts_escalas_S2_S3_v6.md e prompts_universo_completo_v7.md são a estratégia aprovada; o v7 tem precedência. Siga as
Seções 3 a 7 do v7 e as Seções 4, 6 e 6b do v6. Leia step10_tpcx_S2_hostB/STEP10_TPCX_S2_REPORT.md e o freeze
TPCX-DL-1.0. Atualize o painel conforme a Seção 6b do v6. Trabalhe de forma autônoma; ao fim de cada fase, mande um
resumo curto sem esperar resposta. Antes de tudo: STATE.json novo para o Step 12, desativação da suspensão, teste das
rotas B → A, B → D, B → C e B ↔ D (P4 se falhar), ENV_FINGERPRINT novo comparado com o do Step 10 (diferença crítica →
P1), HASHES_BEFORE.

FASE B0 — Freeze TPCx 1.1: liste o universo TPCx a partir do freeze do Step 7 (as mesmas 12 variantes: 9 viáveis +
baseline + H1-AA + baseline-AA) e marque as 6 já medidas no Step 10 em S2 (nesta máquina) e em S3 (em D). Congele
PROTOCOL_TPCX_DL_1_1_FREEZE.json com hash (TPCX-DL-1.1 = 1.0 + D2*, D13; âncoras H2 e baseline; R7, R9, R10;
5 repetições; mesmo deadline de 10 s). ENVIE o freeze para a INBOX de D e confirme o .READY.

FASE B1 — TPCx S2 completo (mantenha INBOX/MEASURING em cada janela): carga semente e snapshot (D6) das 6 viáveis
novas, corretude, campanha com 8 variantes (6 novas + âncoras H2 e baseline), 5 repetições, ordem contrabalanceada,
telemetria de manutenção (D4), DROP depois da auditoria (D7). Recalcule a duração depois da primeira repetição; se
passar de 36 h, pare (P3). Depois, aplique R7 (se alguma âncora falhar, meça de novo as variantes reusadas do Step 10)
e gere STEP12_TPCX_S2_REPORT.md em scales_benchmarks/tsdb/step12_tpcx_S2_full_hostB/.

FASE B2 — Pré-carga do TSBS S3 para C (logo depois da FASE B1): espere tsbs_S3_preload_bundle_*.tar.READY na INBOX
(vem de A), confira o SHA256SUMS e instale. Primeiro, carregue Raw S3 só para calibrar o tempo de carga (D17; não envie).
Depois, siga a reserva atômica da Seção 6 do v7 até a fila de C acabar: reserve, carregue, valide, faça snapshot, envie
para C e apague o snapshot temporário quando C gravar IMPORTED_OK. Tudo em step12_tsbs_S3_preload_hostB/, com
LOAD_TIMES.json.

FASE B3 — Relatório final do TPCx (Seção 7 do v7), assim que tiver o S2 desta máquina E o pacote
step12_tpcx_S3_full_hostD_results.tar de D (ele chega na sua INBOX; se demorar, busque-o em D com rsync pela rota
B → D). Se a pré-carga estiver em andamento, termine a variante atual, pause a reserva de novas variantes, monte o
relatório e retome a pré-carga depois. Em step12_tpcx_final_report/:
- STEP12_TPCX_FINAL_REPORT.md (português), com o aviso de pendência do TSBS no topo e o conteúdo mínimo da Seção 7:
  universo completo em S2 (B) e S3 (D), com regret, Ibest, Ibest (A/A), Inear, rank 1 no empate, top-3, Pareto
  estrito e com tolerância; comparações com o Step 7 (S0/S1) e com o Step 10/11; âncoras; partições, compactações e
  ingestão; ameaças à validade;
- TABLES_FOR_ARTICLE_TPCX.md (PT e EN);
- ARTICLE_UPDATES_TPCX.md, com alterações numeradas (trecho atual e texto novo) para o artigo IS (linha do TPCx-IoT na
  Tabela 6, texto da subseção de larga escala, RQ3/RQ4) e para o artigo em português.
Empacote em step12_tpcx_FINAL_REPORT.tar (com hashes; inclua step12_tpcx_S2_full_hostB sem dados brutos grandes) e
ENVIE para a INBOX de A, respeitando o MEASURING de A. Me avise com o caminho do relatório. Quando a fila de pré-carga
acabar, reverta a desativação da suspensão e registre "done" no painel. HASHES_AFTER.
```

---

## 10. Prompt C — máquina C (pré-carga + TSBS S3 completo, duas coortes)

```text
Máquina C (machine_id = C, IP <IP_C>, usuário <usuario>, BASE /home/<usuario>/Documents/schemalens, INBOX
BASE/inbox), trabalhando em BASE/cassandra_schemalens, já usado no Step 10 (nada de commit, push ou GitHub). Os anexos
SchemaLens_novo_protocolo_TPCx_TSBS.md, prompts_escalas_S2_S3_v6.md e prompts_universo_completo_v7.md são a estratégia
aprovada; o v7 tem precedência. Siga as Seções 3 a 7 do v7 e as Seções 4, 6 e 6b do v6. Leia
step10_tsbs_S3_hostC/STEP10_TSBS_S3_REPORT.md. Atualize o painel conforme a Seção 6b do v6. Trabalhe de forma
autônoma; ao fim de cada fase, mande um resumo curto sem esperar resposta. Antes de tudo: STATE.json novo para o Step 12,
desativação da suspensão, teste C → A, ENV_FINGERPRINT novo comparado com o do Step 10 (diferença crítica → P1),
disco (se houver menos de 250 GB livres, pare com P3 e explique), HASHES_BEFORE.

FASE C0 — Fila de pré-carga: espere PROTOCOL_TSBS_DL_1_1_FREEZE.json.READY na INBOX (vem de A) e confira o hash.
Verifique quais keyspaces S3 do Step 10 ainda existem e passam na validação de conteúdo; elas não entram na fila. Escreva
INBOX/preload/QUEUE.txt com as variantes restantes, na ordem do freeze, e crie INBOX/preload/claims/.

FASE C1 — Pré-carga (paralela com B e D): reserve e carregue variantes desta máquina pela reserva atômica (Seção 6 do
v7), com tempo de carga em LOAD_TIMES.json. Ao mesmo tempo:
- importe os pacotes que chegarem de B e D (conferir SHA-256, criar o esquema pelo catálogo congelado,
  `nodetool import` nó a nó, validar o conteúdo) e grave IMPORTED_OK;
- pré-calcule o oráculo S3 da coorte alinhada com memória limitada (o da natural vem do Step 10; confira o hash).
Termine quando as 26 variantes estiverem presentes e validadas. Se uma importação falhar duas vezes, carregue a variante
aqui.

FASE C2 — TSBS S3 completo (mantenha INBOX/MEASURING em cada janela): 26 variantes, coortes natural e alinhada, 1 rodada
de aquecimento e 3 medidas, 5 repetições com reinício a frio, ordem contrabalanceada, deadline de 60 s, conferência
pós-janela (D8). Guardas do Step 7; janela inválida é repetida; retomada; INTERRUPTIONS.json. Recalcule a duração depois
da primeira repetição; se passar de 192 h, pare (P3).

FASE C3 — Análise do S3 em step12_tsbs_S3_full_hostC/:
- universo completo por coorte: regret principal e secundário (R9), Ibest, Ibest (A/A), Inear, rank 1 no empate,
  top-3, Pareto com tempo de carga calibrado e sensibilidade com dois objetivos (R10);
- censura por classe;
- comparação da coorte natural das 8 variantes com o Step 10 (D16).
Gere STEP12_TSBS_S3_REPORT.md, PROTOCOL_DEVIATIONS.md e as tabelas. Empacote em step12_tsbs_S3_full_hostC_results.tar
(sem dados brutos grandes, com hashes) e ENVIE para a INBOX de A. Reverta a desativação da suspensão e me avise.
HASHES_AFTER.
```

---

## 11. Prompt D — máquina D (TPCx S3 completo + pré-carga TSBS S3)

```text
Máquina D (machine_id = D, IP <IP_D>, usuário <usuario>, BASE /home/<usuario>/schemalens, INBOX BASE/inbox),
trabalhando em BASE/cassandra_schemalens, já usado no Step 10 (nada de commit, push ou GitHub). Os anexos
SchemaLens_novo_protocolo_TPCx_TSBS.md, prompts_escalas_S2_S3_v6.md e prompts_universo_completo_v7.md são a estratégia
aprovada; o v7 tem precedência. Siga as Seções 3 a 7 do v7 e as Seções 4, 6 e 6b do v6. Leia
step10_tpcx_S3_hostD/STEP10_TPCX_S3_REPORT.md. Atualize o painel conforme a Seção 6b do v6. Trabalhe de forma autônoma;
ao fim de cada fase, mande um resumo curto sem esperar resposta. Antes de tudo: STATE.json novo para o Step 12,
desativação da suspensão, teste das rotas D → A e D → C, ENV_FINGERPRINT novo comparado com o do Step 10 (diferença
crítica → P1), HASHES_BEFORE.

FASE D0 — Espere PROTOCOL_TPCX_DL_1_1_FREEZE.json.READY na INBOX (vem de B) e confira o hash.

FASE D1 — TPCx S3 completo (mantenha INBOX/MEASURING em cada janela): carga semente e snapshot (D6) das 6 viáveis
novas, corretude, campanha com 8 variantes (6 novas + âncoras H2 e baseline), 5 repetições, ordem contrabalanceada,
telemetria de manutenção (D4), DROP depois da auditoria (D7). Recalcule a duração depois da primeira repetição; se
passar de 60 h, pare (P3). Aplique R7 (se alguma âncora falhar, meça de novo as variantes reusadas do Step 10).

FASE D2 — Análise do S3 em step12_tpcx_S3_full_hostD/: universo completo em S3 (regret, Ibest, Ibest (A/A), Inear,
rank 1 no empate, top-3, Pareto), partições TS3, compactações, ingestão e âncoras. Gere STEP12_TPCX_S3_REPORT.md e
PROTOCOL_DEVIATIONS.md. Inclua no pacote os resumos do Step 10 desta máquina (S0, S1, S3), necessários para o relatório
final do TPCx. Empacote em step12_tpcx_S3_full_hostD_results.tar (sem dados brutos grandes, com hashes) e ENVIE para a
INBOX de B (relatório final do TPCx) E para a INBOX de A (cópia de segurança), respeitando os MEASURING. Me avise.

FASE D3 — Pré-carga do TSBS S3 para C: espere tsbs_S3_preload_bundle_*.tar.READY (vem de A), confira e instale. Carregue
Raw S3 só para calibrar o tempo de carga (D17; não envie). Depois, siga a reserva atômica da Seção 6 do v7 até a fila de
C acabar. Tudo em step12_tsbs_S3_preload_hostD/, com LOAD_TIMES.json. Ao terminar, reverta a desativação da suspensão
e registre "done" no painel. HASHES_AFTER.
```

---

## 12. Prompt de consolidação (reserva manual na máquina A)

Use só se a FASE A4 não rodar sozinha.

```text
Os relatórios finais do TPCx (step12_tpcx_final_report/, de B, ou os pacotes de B e D) e do TSBS
(step12_tsbs_S2_full_hostA/ e o pacote step12_tsbs_S3_full_hostC_results.tar) estão nesta máquina. Confira os hashes,
extraia em scales_benchmarks/tsdb/ e execute a FASE A4 do prompt A (prompts_universo_completo_v7.md, Seção 8), sem pedir
autorização e sem alterar nenhum artefato anterior. Entregue STEP13_FINAL_REPORT.md, TABLES_FOR_ARTICLE.md,
ARTICLE_UPDATES_IS.md e ARTICLE_UPDATES_PT.md.
```

---

## 13. Cronograma esperado

| Dia | A | B | C | D |
|---|---|---|---|---|
| 0 | freeze TSBS 1.1; pacote de pré-carga; início da carga S2 | freeze TPCx 1.1; **TPCx S2** | fila; pré-carga; oráculo alinhado | **TPCx S3** |
| 0,5–1 | **TSBS S2** (12 rodadas) | pré-carga para C | pré-carga e importação | TPCx S3; pacote para B e A |
| 1–1,5 | TSBS S2 | **relatório final do TPCx** → A | pré-carga concluída; início do **TSBS S3** | pré-carga para C (se ainda houver fila) |
| 1,5–4 | TSBS S2; análise; R8 | concluída | TSBS S3 | concluída |
| 4–5,5 | aguarda C (TPCx já recebido) | — | TSBS S3; análise; pacote → A | — |
| 5,5–6 | relatório final do TSBS e **consolidação** | — | — | — |

- **Caso típico:** relatório do TPCx em ~1–1,5 dia; consolidação final em ~5,5–6 dias.
- **Pior caso:** ~8–9 dias. Isso acontece se a coorte alinhada do S3 for mais lenta que o estimado, se alguma âncora
  falhar (obrigando a medir de novo as variantes reusadas) ou se a pré-carga atrasar.
- **Referências da estimativa:** CML medidas no Step 10, duração real do TSBS S1 exaustivo (19,8 h) e tamanhos de carga.
  Os tetos P3 (36 h, 60 h, 120 h e 192 h) protegem contra estimativas erradas.
