# STEP 00 — Contrato e código de Mozaffari et al. (2026) — GATE 00

> **Offline.** Nenhum Cassandra, nenhuma latência; o método deles **não** foi reimplementado.
> **Branch e verificação:** branch `experiment/mozaffari2026-employees`, criado a partir de `experiment/scales-tsdb-stepwise`
> (`c6a2c32`). `./reproduce.sh verify`: os 4 freezes V3 passam antes e depois (ver §7).
> **Contrato:** `MZF_CONTRACT.json`, com 30 campos com status e evidência (20 EVIDENCED, 4 DIVERGENT, 1 INFERRED, 5 UNKNOWN) e
> 9 itens de gate.

## 1. Fontes

| fonte | identificação |
|---|---|
| artigo | TKDE 38(8):4897–4908, 2026; `source/mozaffari2026_tkde.pdf` (copiada de `mozzafaria_temporal/…pdf`, SHA-256 `6ebe8d7d…`. Depois da cópia, a pasta original **desapareceu do disco**, sem nenhum comando meu que a apagasse; a cópia tem o mesmo SHA-256) |
| código | `https://gitlab.inf.unibz.it/dbs/TemporalUMLtoCassandra/`, commit **`b202869db3cd80b240fc91491a7bb86edf460852`** (2026-05-15); clonado em `source/mzf_code/`, somente leitura; 54 arquivos com SHA-256 no contrato |
| apêndice deles | `appendix-query-scenarios.pdf` (no repositório): texto de Q1–Q4, U1 e U2 |

**O que o repositório contém:**
- o notebook TUML → SDG → CQL;
- as entradas do Employees: TUML, características dos dados e frequências W1–W5;
- um script por workload (`W1…W5_QueryPlans.py`), cada um executando **apenas o schema escolhido para aquele Wi**;
- amostras de parâmetros: 9 departamentos, 24 gerentes e 300.024 empregados.

**O que ele não contém:** carga dos dados, DDL executado, planos das baselines REF/DEN, escala vertical/horizontal, medição de
espaço e o procedimento das 10 execuções.

**Arquivo de especificação:** o prompt pede `PROMPT_MOZAFFARI2026.md` na raiz, mas ele não existe no repositório. Usei o texto
colado na conversa como especificação.

## 2. O método deles, executado com o código deles

`run_mzf_notebook.py` executa as células **sem modificação** do notebook. Só os três caminhos de entrada da célula 1 são trocados,
como o README deles manda. O resultado:

| Wi | Works D→E (Q1) | Manages D→E (Q2) | Manages E→D (Q3) | Works E→D (Q4) | desnormalizadas | artigo | scripts |
|---|---|---|---|---|---|---|---|
| W1 | Den | Den | Den | Den | 4 | = DEN | Q1–Q4 den |
| W2 | Den | Den | Den | **Ref** | 3 | "três de quatro" | Q4 ref |
| W3 | Den | Den | Ref | Ref | 2 | (SF1: dois de quatro) | Q3, Q4 ref |
| W4 | Den | Ref | Ref | Ref | 1 | "uma de quatro" | Q2–Q4 ref |
| W5 | **erro** (`KeyError: 'q_Manages_Employees'`) | | | | — | = REF | só updates |
| W5, chaves normalizadas (diagnóstico) | Ref | Ref | Ref | Ref | 0 | = REF | |

**Modelo de custo** (notebook, células 6–8; Def. 5 e Prop. 1 do artigo):
- referenciação = `RC(segunda→principal) · TI(r) · FR`;
- desnormalização = `(1 + RC(principal→segunda) · TI(principal)) · FU(principal)`;
- empate vai para referenciação.

**Achado:** o arquivo W5 publicado usa as chaves `Q_…`, `U_…` e `U_DepartmentS`, que o notebook não encontra.

## 3. Contrato: o que está evidenciado

- **TUML.** `Departments`: `dept_no`, `dept_name`, não temporal. `Employees`: `emp_no`, `first_name`, `last_name`, `birth_date`,
  `gender`, mais `salaries` e `titles` temporais (durable/intermittent). A classe é `instantaneous/single`. `Works` e `Manages` são
  LifespanCR `*:*`, durable/single.
- **Estatísticas = Tabela III:** RC(E→D) = 1; RC(D→E, Works) = 36.845, que é 331.603 / 9; RC(D→E, Manages) = 3; TI = 1.
- **Q1–Q4** (apêndice): retornam os intervalos da relação com **histórico completo**, sem filtro de "vigente".
  - Q1/Q2 recebem um `dept_no` uniforme entre 9;
  - Q3, um gerente entre 24;
  - Q4, um empregado entre 300.024.
- **U1:** insere `(salário, 6/1/1999, 5/31/2000)`, com salário = `randint(1000, 100000)`.
- **U2:** novo `dept_name` com 10 caracteres `[A-Z0-9]`.
- **Planos dos scripts:**
  - a referenciação faz a **junção no cliente, em série**: uma leitura do conjunto de referências e uma leitura pontual por
    elemento;
  - a desnormalização faz uma leitura na tabela de cópia;
  - as propagações de U1/U2 por Wi estão no contrato.
- **Cliente:**
  - cassandra-driver sem versão fixada;
  - statements simples com literais, sem prepared statements e sem aquecimento;
  - cronômetro em volta do laço inteiro de 100 operações, incluindo o sorteio e a montagem das strings;
  - 1 execução por chamada do script.
- **Ambiente** (artigo, §V-A): Xeon E5-2667 v3, 94 GB, Ubuntu 20.04.5, imagem oficial do Cassandra 4.1.1, 3 nós na mesma máquina,
  Python 3.11.3.

## 4. Divergências entre artigo e código (o código prevalece para reproduzir)

1. **Q3/Q4 trocadas nas misturas executadas.** O modelo de custo lê `q_Works_Employees` como a leitura Employees→Departments de
   Works (semântica de Q4). Mas os scripts dão essa contagem à Q3 (Manages) e a de `q_Manages_Employees` à Q4, nas cinco misturas.
   Exemplo, W2: o modelo usa Q3 = 0,22 e Q4 = 0,26, enquanto o script executa Q3 = 26 e Q4 = 22. A mistura medida não é a mistura
   para a qual o schema foi escolhido.
2. **U1.** O artigo diz "um empregado dado", mas em W2–W4 o código sorteia **só entre os 24 gerentes**; só em W5 sorteia entre
   todos.
   - Em W3 a definição ativa de `run_U1` (a segunda, que sobrescreve a primeira) lê `depatments_works_employees` e
     `depatments_manages_employees`. Essas tabelas não existem no schema W3, e ela propaga só ao primeiro departamento (`[0][0]`).
3. **Replicação.** O artigo fala de cluster de 3 nós sem dizer o RF; o README do código cria a keyspace com
   `SimpleStrategy, replication_factor 1`. Consistência = padrão do driver.
4. **Atributos.** O artigo diz "Employee com oito atributos"; o TUML do código tem 7 (falta `hire_date`).

## 5. Defeitos do código publicado (fatos, com arquivo:linha no contrato)

- **`{keyspace_name}` literal.** O placeholder está dentro de strings comuns, não f-strings (`W1_QueryPlans.py:54` e todas as
  consultas), então o CQL enviado contém o texto `{keyspace_name}`. **Os scripts não rodam como publicados.**
- **Keyspace da propagação.** As propagações de U1 em W2/W3/W4 usam `employee_{keyspace_name}.employees_works_depatments`, um
  prefixo diferente do resto.
- **Só a primeira página.** As leituras não iteram o resultado (`row = session.execute(q)`). Com o `fetch_size` padrão de 5.000,
  a Q1 desnormalizada (~36.845 linhas) traz **só a primeira página**. O tempo reportado não inclui a resposta completa.
- **DDL executado diferente do gerado.** O notebook gera `Employees_Works_Departments` com `set<frozen<UDT>>`. Os scripts usam
  `employees_works_depatments` (com erro de digitação) e conjuntos `set<text>` com JSON (`json.loads`). O DDL realmente executado
  não está publicado.
- **Sem semente.** `random.shuffle` e `random.sample` são usados sem semente, então "a mesma semente" não existe.

## 6. Itens UNKNOWN e de gate (decisões suas)

| id | item | o que bloqueia | opções |
|---|---|---|---|
| **G1** | os planos REF/DEN não estão no código: Q1 por referenciação e U1/U2 propagados a todas as cópias | colunas Ref/Den da Fig. 7b e contrastes contra REF/DEN | A) reimplementar esses planos no estilo dos scripts (**exige autorização**); B) reproduzir só `MZF(Wi)`; C) pedir aos autores |
| **G2** | DDL executado e carga ausentes | Steps 01/05 | A) CQL gerado pelo notebook (UDT) + carregador nosso; B) `set<text>`/JSON, como os scripts sugerem |
| **G3** | troca Q3/Q4 | definição de W1–W5 | A) medir com as contagens dos scripts e escolher `MZF(Wi)` com o JSON, como a ferramenta deles faz; B) semântica do JSON em tudo |
| **G4** | U1 só sobre gerentes; U1 do W3 inválido | semântica de U1 e oráculo | A) código; B) semântica do artigo (qualquer empregado, propaga a todas as cópias) |
| **G5** | só a primeira página lida | o protocolo SchemaLens exige resposta completa checada pelo oráculo | A) braço R igual ao código + braço A completo; B) completo em tudo |
| **G6** | RF1 + consistência padrão (código) contra RF não declarado (artigo) | braço R | braço R = RF1/padrão do driver; braço A = RF3/LOCAL_QUORUM |
| **G7** | sem código de escala nem RC/TI por SF; o schema muda com o SF (W3: 2/4 em SF1, 3/4 em SF4) | escalas do Step 01 e `MZF(Wi, SF)` | implementar vertical/horizontal a partir do §V-D (**exige autorização**) e recalcular RC/TI por SF |
| **G8** | sem semente; procedimento das 10 execuções e reset dos dados entre execuções desconhecidos | Steps 02 e 06 | declarar semente e política de recarga |
| **G9** | arquivo W5 publicado quebra o notebook | `MZF(W5)` pelo código deles | usar a cópia normalizada (diagnóstico: tudo-referenciação, como diz o artigo) |

## 7. Números reportados e consistência interna

`source/reported/reported_results.csv` tem 184 linhas:
- **Exatas** (tabelas do artigo): Fig. 7a/7b, Fig. 8a/8b, Tabela III, Tabela IV.
- **Leitura aproximada do gráfico** (±0,3 s): Fig. 12. Em SF1 ela confere com a Fig. 7b.
- **Não transcritas:** Figs. 9–11, curvas sem rótulos; apenas tendências qualitativas.

**Firewall:** os números ficam em `source/reported/` e só podem ser lidos no Step 07 (teste `t07`).

**Consistência interna do artigo** (registrada, não corrigida):

| verificação | resultado |
|---|---|
| Fig. 8b Q1 Ref 375,32 s × 18 = 6.755,8 s contra Fig. 7b W1 Ref 6.752,03 | **consistente** |
| Fig. 8b Q1 "Our" 0,45 s × 18 = 8,1 s contra o total de W1 = 7,65 s | **inconsistente** |
| W5 Den: 20 × 392,62 + 80 × 0,14 = 7.863,6 s contra 6.912,15 s | **inconsistente** (−12%) |

## 8. Integridade, testes e arquivos

**Integridade:**
- **Freezes:** `./reproduce.sh verify` dá `iot/tpcx_iot/tsbs/rubis files True rerun True` e `code identical to attested code: True`.
- **`RELOCATION CHECK FAILED`: já existia.** O teste de relocação compara o conjunto de arquivos `.py`/`.sh` alterados desde o
  commit congelado. Os 76 a mais estão **todos** em `scales_benchmarks/`, commitados desde `3ab8a50`; nenhum arquivo fora dele
  difere, e o código V3 é idêntico ao atestado.
- **Hashes protegidos:** `PROTECTED_HASHES_BEFORE.json` confere com a referência independente do Step 8D (0 diferenças), e o AFTER
  é idêntico ao BEFORE.

**Testes:** `tests/test_step00.py` tem 11 testes; todos passam.

**Fora do git** (`.gitignore`; SHA-256 registrado):
- o clone do código deles;
- o PDF, por causa da licença IEEE (ele indica uso licenciado à Charles University);
- o texto extraído do PDF;
- `.venv_mzf/`: networkx 3.7, matplotlib 3.11.2, numpy 2.5.5, porque o `.venv` principal não tem networkx e não foi alterado.

**Não versionado e intocado:** `scales_benchmarks/tsdb/step08d_scientific_audit/` (ainda aguarda seu commit). A pasta
`mozzafaria_temporal/` sumiu durante o Step 00 (ver §1); só fiz uma cópia dela.

**GATE 00: parado.** Para seguir ao Step 01 preciso das suas decisões sobre G1–G9, principalmente G1 (reimplementar REF/DEN?),
G3 (qual mistura define Wi) e G7 (implementar a escala?).
