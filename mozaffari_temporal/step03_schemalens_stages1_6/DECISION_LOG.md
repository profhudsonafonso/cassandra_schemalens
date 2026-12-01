# DECISION_LOG — SchemaLens × Mozaffari (Employees), Stages 1–6

Todas as entradas datam de **2026-11-30**, antes de qualquer execução do Stage 7/8 e de qualquer medição. As decisões do GATE 00
estão em `../step00_contract/GATE00_DECISIONS.md`.

## D-MZF-001 — Implementação dos Stages 1–6 usada sem modificação

**Código:** os Stages 1–6 são os da pipeline V9 do RUBiS (`rubis/v9_original/schemalens_v9`), importados em modo somente leitura.
O SHA-256 de cada arquivo-fonte está em `DETERMINISM.json`.

**Como os dados do Employees entram (`sl9_adapter.py`):** o adaptador injeta os dados pelos pontos de entrada da própria pipeline:
- `common.RUN` aponta para `step03_schemalens_stages1_6/v9run`;
- o módulo `contract` é substituído pelo contrato do Employees;
- `phase1b` fornece o `catalog.yaml` original e o mesmo `SIZES`, conferido por AST;
- a constante `WORKLOADS` (as quatro misturas do RUBiS) passa a ser `W1…W5`. É a entrada do cenário, não lógica do método.

**O que não mudou:** catálogo C0–C8, parâmetros (β2 = β8 = 64 B, λ2 = 25, k3 = 2, θ3 = 0,05, ρ7 = 4), predicados de ativação,
geração de especificações, canonicalização (ρmax = 0,5) e síntese de rotas. Nenhuma linha de código mudou.

## D-MZF-002 — `dept_no` como inteiro substituto no lado SchemaLens

**Problema:** a V9 força toda chave estrangeira a `FK → int` (`schema_map.py`) e mapeia `ID → int` no DDL. O `dept_no` é texto
(`d005`).

**Decisão:** substituto bijetivo declarado:
- `dXXX → XXX`;
- na escala vertical, `dXXX_vC → C·1000 + XXX`.

O oráculo e os carregadores fazem essa conversão. O DDL de Mozaffari continua com `dept_no TEXT`. A diferença física é de 4 bytes
por valor, contra 4 caracteres.

## D-MZF-003 — Raiz de Q1–Q4 pela regra do método

**Regra da V9 (E8):** a raiz é "a entidade cujas instâncias formam as linhas do resultado". Q1 devolve uma linha **por intervalo**
de `Works`: um empregado que esteve duas vezes no departamento aparece duas vezes. A raiz é, portanto, `works`, e a âncora é
`department_id`. O mesmo vale para Q2/Q3 (`manages`) e Q4 (`works`).

**Diferença em relação ao prompt:** o exemplo do prompt dá raiz `Employee` à Q1. Aplicar a Seção 4 "sem ajustes" leva a `works`.
Fica registrado para o GATE 03. É o mesmo tratamento de `bids` (relação com atributos) no RUBiS.

## D-MZF-004 — Convenção de fan-out da E4 mantida

**Convenção:** o fan-out médio é calculado sobre **todos** os alvos, inclusive os de fan-out zero, como na E4 da V9.

**Efeito em Q3:** linhas esperadas = 24/300.024 ≈ 0,0001. Mas os parâmetros de Q3 são sorteados entre os 24 gerentes, com ~1 linha
real.

**Decisão:** isso afeta só os eixos estruturais do Stage 7, não as rotas. É mantido sem ajuste e reportado. O impacto previsto é que
os eixos de leitura de Q3 sejam subestimados.

## D-MZF-005 — Elementos temporais como entidades NoSE

**Modelagem:** `salaries` e `titles` (atributos temporais de `Employees`) e `works`/`manages` (relações temporais) são entidades com
`[from_date, to_date)` e chaves estrangeiras.

**U1:** é a inserção de uma nova instância temporal de `Salaries` (`INSERT INTO salaries … CONNECT TO employee`). É a mesma
semântica de `salaries = salaries + {(s, from, to)}`.

## D-MZF-006 — Retenção integral de dados nas comparações de armazenamento (decisão para o Step 07)

**O que o SchemaLens guarda:** só o que a carga lê ou escreve. `employees.birth_date`, `gender`, `hire_date` e `titles` não são lidos
nem escritos; nenhum C0 é ativado para `employees`, `titles`, `works` e `manages`.

**O que Mozaffari guarda:** o TUML inteiro.

**Decisão:** o espaço de projeto **não** muda. No Step 07 o armazenamento é relatado de duas formas:
- (a) só as tabelas da implantação;
- (b) (a) mais um **arquivo de retenção** idêntico para todas as implantações SchemaLens, com as tabelas base C0 de cada entidade, em
  bytes LBP-1 e medidos.

Só (b) é comparável à Tabela IV de Mozaffari.

## CATALOG_GAP-1 — Manutenção de cópias navegadas sob UPDATE (sem índice reverso)

**O que o código diz:** `routes.write_needs` marca como **não mantível** toda tabela que copia, por navegação, um atributo que um
`UPDATE` altera: C004 e C008, `dept_name` copiado em partições por empregado, sob U2. O catálogo não tem família que gere o índice
reverso de manutenção (departamento → linhas que copiam o seu nome).

**O que Mozaffari faz:** a desnormalização propaga U2 com uma leitura reversa.

**Consequência:** nas misturas com U2 (W2–W5), Q3/Q4 só podem usar C3/C8 (C006/C010: copiar `department_id` e ler `dept_name` de
`departments_base`). As cópias completas ficam fora do espaço do SchemaLens nessas misturas.

**Decisão:** **nenhuma extensão no método principal.** Se uma extensão for avaliada, a definição precisa ser congelada antes do
Stage 7 e medida só por ablação.
- **Definição proposta (não aplicada):** "C6-R: lookup reverso de manutenção particionado pelo id da entidade atualizada, com a chave
  completa das linhas copiadas".
- **Status:** pendente no GATE 03.

## CATALOG_GAP-2 — Famílias C2 sem rota para entidades de relação

**O que acontece:** C2 (índice + leituras pontuais) é ativada para Q3/Q4 nas misturas com U2. Mas a rota precisa ler `from_date` e
`to_date` da raiz (`works`/`manages`) numa tabela base particionada por `id`, e nenhum C0 é ativado para essas entidades. Resultado:
C005 e C009 **não têm rota** e são **tabelas mortas** (`CONSOLIDATION.json`).

**Decisão:** comportamento do método, mantido e relatado.

## UNKNOWN — VSF

A métrica **VSF**, citada no prompt para a consolidação, **não tem definição** no repositório: não aparece em código, relatórios
nem nos artigos `methodology/artigos`. Não foi calculada; preciso da definição do artigo SchemaLens no GATE 03.

---

## GATE 03 — decisões do usuário (2026-11-30, antes de qualquer Stage 7)

- **Aprovadas:** D-MZF-001, D-MZF-002, D-MZF-003 (raiz = `works`/`manages`; o exemplo do prompt estava errado), D-MZF-004 (mantida;
  relatada como **viés de Q3**), D-MZF-006 e CATALOG_GAP-2.
- **D-MZF-005 aprovada** após verificação no código de Mozaffari. Em todos os scripts, U1 é a adição de um elemento novo ao conjunto
  `salaries`, ou seja, a inserção de uma nova instância (salário, início, fim):
  `UPDATE {keyspace_name}.employees SET salaries = salaries + {'{"salaries":"<randint(1000,100000)>","salaries_StartTime":"6/1/1999","salaries_EndTime":"5/31/2000"}'} WHERE emp_no=…`.
  - Linhas: `experiments/Employee/queries/W2_QueryPlans.py:79-82`, `W3_QueryPlans.py:102-105` (definição ativa; a de 85-88 é
    sobrescrita), `W4_QueryPlans.py:91-94` e `W5_QueryPlans.py:50-52`.
  - O apêndice do repositório (`appendix-query-scenarios.pdf` §A) diz o mesmo: "inserting a new temporal instance into the temporal
    attribute Salaries".
  - Nenhum script altera um salário existente.
- **CATALOG_GAP-1:** o resultado principal fica **sem extensão**.
  - A definição **C6-R** foi congelada agora em `C6R_DEFINITION.json`, **SHA-256
    `172e4c2f67474b955335805f2ca5e78a235c6a76fadd3580cb9191ffa1644451`**, antes de qualquer Stage 7.
  - Uso: só na ablação determinística do Stage 7/8 (com contra sem C6-R).
  - Só haverá medição no Cassandra se o H_bench mudar.
- **VSF (artigo SchemaLens, Eq. 23, Seção 4.9):** `VSF = Σ_{c∈C} |cover(c)| / |C|`, onde `cover(c)` é a cobertura **validada**
  (não a origem). Calculada por mistura W1–W5 junto com o CCR (`VSF_CCR_BY_MIX.csv`).
  - **Operacionalização declarada:** `cover_m(c)` = leituras q que têm uma rota válida (`routes.read_options`) com c como **tabela
    principal**, exatamente como `phase2_stages.e13` define `cover` na V9. A rota só é válida se todas as suas tabelas forem mantíveis
    para as escritas ativas na mistura m.
  - **Variante secundária:** "principal ou lookup", relatada à parte.
  - **Espaço da mistura:** C_m e P_m vêm de uma geração restrita à mistura m (`WORKLOADS = (m,)`).
