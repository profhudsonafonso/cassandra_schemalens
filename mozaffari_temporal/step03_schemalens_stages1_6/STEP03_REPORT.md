# STEP 03 — SchemaLens Stages 1–6 sobre o TUML do Employees — GATE 03

> **Offline.** Nenhuma latência; nenhum Stage 7/8.
> **Implementação:** os Stages 1–6 são os da pipeline V9 do RUBiS, **sem nenhuma linha alterada**. `sl9_adapter.py` a importa
> somente leitura e injeta o Employees pelos pontos de entrada da própria pipeline (D-MZF-001); o SHA-256 de cada fonte está em
> `DETERMINISM.json`.
> **Catálogo e parâmetros:** `catalog.yaml` original, C0–C8 com β2 = β8 = 64 B, λ2 = 25, k3 = 2, θ3 = 0,05, ρ7 = 4. Teste `t03`.
> **Decisões:** `DECISION_LOG.md`, datado antes de qualquer Stage 7.

## 1. Entradas (formato V9, em `v9run/stages/E02–E05`)

| entrada | conteúdo |
|---|---|
| esquema conceitual | `departments`, `employees`, `salaries`, `titles`, `works`, `manages`; elementos temporais como entidades com `[from, to)` e chaves estrangeiras (D-MZF-005); larguras de texto LBP-1 medidas no Step 01 |
| estatísticas (SF1) | contagens e fan-out médio sobre todos os alvos (convenção da E4; D-MZF-004) |
| frequências | `f_m(op)` de W1–W5 (Step 02) |
| contrato | Q1–Q4 como multiconjuntos de todos os intervalos; U1 = `INSERT` em `salaries` (nova instância temporal); U2 = `UPDATE departments.dept_name` |

## 2. Stage 1 — Fragmento, raiz e âncora

| op | fragmento | raiz (regra do método) | âncora | mais central |
|---|---|---|---|---|
| Q1 | `works`, `employees`, `departments` | **works** | departments (`department_id`) | works |
| Q2 | `manages`, `employees`, `departments` | **manages** | departments | manages |
| Q3 | `manages`, `departments`, `employees` | **manages** | employees (`employee_id`) | manages |
| Q4 | `works`, `departments`, `employees` | **works** | employees | works |

A raiz é a entidade cujas instâncias formam as linhas do resultado, e Q1 devolve uma linha **por intervalo**. **Isso difere do
exemplo do prompt**, que dá raiz `Employee` à Q1 (D-MZF-003). A âncora coincide com a do prompt.

## 3. Stages 2–3 — Evidência e ativação (`ACTIVATION_TABLE.csv`)

| op | W1 | W2 | W3 | W4 | W5 |
|---|---|---|---|---|---|
| Q1 | C1, C6 | C1, C6 | C1, C6 | C1, C6 | C1, C6 |
| Q2 | C1, C6 | C1, C6 | C1, C6 | C1, C6 | C1, C6 |
| Q3 | C1, C6 | C1, C2, C3, C6, C8 | idem | idem | C1, C2, C6, C8 |
| Q4 | C1, C6 | C1, C2, C3, C6, C8 | idem | idem | C1, C2, C6, C8 |
| U1 | C0 | C0 | C0 | C0 | C0 |
| U2 | C0 | C0 | C0 | C0 | C0 |

DSR por (op, mistura): 0,78 (2 de 9 famílias), 0,44 (5 de 9), 0,56 e 0,89.

**Por que cada família ativa (ou não):**
- **Q1:** ~36.845 linhas esperadas, acima de λ2 = 25, então **nenhuma C2**. Índice mais leituras pontuais seria a referenciação de
  Mozaffari, com 36 mil leituras.
- **Q3/Q4, W2–W4:**
  - U2 torna `departments.dept_name` volátil;
  - ele é projetado por 2 assinaturas, satisfazendo k3 = 2;
  - a razão de escrita fica entre 0,19 e 8,25, satisfazendo θ3 = 0,05;
  - resultado: C3 e C8 (atributo não-raiz volátil) e C2 (projeção volátil) ativam.
- **W1:** sem update, nada é volátil, e só C1/C6 ativam.
- **W5:** a frequência de leitura é zero, então θ3 falha e não há C3.
- **C4, C5 e C7 não ativam:**
  - C4 exige `reverse_hops ≥ 1`, mas a chave estrangeira pertence à raiz;
  - C5 exige `sharedness ≥ 2`, e as assinaturas são distintas;
  - C7 exige igualdade sobre 2 ou mais atributos.

## 4. Stage 4 — Especificações ⟨r, K, L, V, τ, o, Cons⟩ (`SPECIFICATIONS.csv`)

|P| = 16. Mapeamento da tupla, declarado em `run03.py`: r = entidade das linhas; K = partição; L = clustering; V = valores;
τ = ordem; o = origem; Cons = lookups e supersessões.

| spec | fam. | op | r | K | L | V | Cons (lookups) |
|---|---|---|---|---|---|---|---|
| P001 | C1 | Q1 | works | department_id | id | employee.first_name, employee.last_name, from_date, to_date | — |
| P002/P004 | C6 | Q1/Q2 | employees | id | — | first_name, last_name | — |
| P003 | C1 | Q2 | manages | department_id | id | employee.first/last_name, from, to | — |
| P005/P010 | C1 | Q3/Q4 | manages/works | employee_id | id | department.dept_name, from, to | — |
| P006/P011 | C2 | Q3/Q4 | manages/works | employee_id | id | — | dept_name, from, to |
| P007/P012 | C3 | Q3/Q4 | manages/works | employee_id | id | from, to | dept_name (volátil, supersede a cópia) |
| P009/P014 | C8 | Q3/Q4 | manages/works | employee_id | id | department_id, from, to | dept_name |
| P008/P013, P016 | C6/C0 | Q3/Q4, U2 | departments | id | — | dept_name | — |
| P015 | C0 | U1 | salaries | id | — | employee_id, salary, from, to | — |

**Atributos temporais multivalorados:** os históricos de salários e cargos **não entram em nenhuma especificação**, porque nenhuma
leitura os projeta. U1 grava só a tabela base `salaries` (decisão registrada). Os intervalos das relações (`from_date`/`to_date`) são
**payload**; a clustering é o `id` do intervalo, conforme a evidência (Q1–Q4 sem ordem nem filtro temporal).

## 5. Consolidação (`CONSOLIDATION.json`)

**Tamanho do espaço:** |P| = 16 → **|C| = 11**, com **CCR = 1 − 11/16 = 0,3125**.

**Fusões seguras (ρmax = 0,5):** C3 + C8 de Q3 e de Q4, com redundância de 0,167 cada.

**Tabelas mortas** (nenhuma rota e nenhum dado escrito):
- **C002:** o C6 de nomes; a C1 de Q1 já copia os nomes.
- **C005 e C009:** as C2 de Q3/Q4. A rota precisaria ler `from`/`to` numa tabela base de `works`/`manages`, que nenhum C0 gera
  (**CATALOG_GAP-2**).

**Supersessões:** C3/C8 retiram `dept_name` da cópia.

**VSF:** **UNKNOWN**. Não há definição no repositório, nem em código, relatórios ou artigos. Preciso dela.

| tabela | papel | partição | máx. linhas/partição SF1 | MB máx. SF1 | MB máx. SF10_H |
|---|---|---|---|---|---|
| C001 | C1 de Q1 | department_id | 85.707 | **3,17** | **31,7** |
| C003 | C1 de Q2 | department_id | 4 | ~0 | ~0 |
| C004/C008 | C1 de Q3/Q4 | employee_id | 1/2 | ~0 | ~0 |
| C006/C010 | C3+C8 de Q3/Q4 | employee_id | 1/2 | ~0 | ~0 |
| C007 | C0/C6 departments | id | 1 | ~0 | ~0 |
| C011 | C0 salaries | id | 1 | ~0 | ~0 |

**Guarda de partição (Eq. 18, rotulada):** máximo de linhas por partição, tirado dos dados, vezes a largura LBP-1. Nenhuma tabela
passa de 100 MB, nem em SF10_H. Para comparação, a cópia de Mozaffari do mesmo caminho, com payload completo e histórico, tem
15,6 MB em SF1 e **1,26 GB** em SF10_H (Step 01).

## 6. Stages 5–6 — QueryPlans e WritePlans

**QueryPlans** (`QUERYPLANS.csv`, todas as páginas lidas):

| op | rota | requisições CQL | linhas |
|---|---|---|---|
| Q1 | C001 | 1 | 36.845 |
| Q2 | C003 | 1 | 2,67 |
| Q3 | C004 | 1 | 0,0001 (D-MZF-004) |
| Q3 | C006 + C007 (`dept_name`) | 1,0001 | — |
| Q4 | C008 | 1 | 1,105 |
| Q4 | C010 + C007 | 2,1 | — |

**WritePlans** (`WRITEPLANS.csv`):
- **U1:** só C011 (`salaries_base`), com 1 mutação e nenhuma leitura de suporte.
- **U2:** C007 com 1 mutação. **C004 e C008 são "não mantíveis"** ("cópia navegada de `departments.dept_name` sem índice
  reverso"). É a **CATALOG_GAP-1**: o catálogo não gera o índice reverso de manutenção que a desnormalização de Mozaffari usa para
  propagar U2.

**Consequência para o Stage 7:**
- **W2–W5:** as implantações válidas servem Q3/Q4 por C006/C010 + C007.
- **W1:** as cópias completas C004/C008 também são válidas.

## 7. Exemplo contínuo — Q1 (`Q1_RUNNING_EXAMPLE.json`)

1. **Contrato:** `works` com `department_id = ?` projeta (`employee.first_name`, `employee.last_name`, `from`, `to`).
2. **Stage 1:** o fragmento é {works, employees, departments}; a raiz é `works`, que também é a entidade mais central; a âncora é
   `departments`.
3. **Stage 2 (W2):**
   - `expected_rows` = 36.844,8 e `rows_read_bound` = 36.844,8;
   - `proj_bytes` = 29;
   - `nonroot_proj_bytes` = 13;
   - nada volátil (U1 insere salários; não altera nomes);
   - `support_attrs` = nomes do empregado; `sharedness` = 1.
4. **Stage 3:** C1 (leitura sem chave da raiz) e C6 (atributos de apoio). C2 não, porque 36.845 > λ2.
5. **Stage 4:** P001 (`works` por `department_id`, clustering `id`, valores = nomes + intervalo) e P002 (C6 `employees` por `id`).
6. **Consolidação:** P001 vira C001; P002 vira C002, que é morta.
7. **Stage 5:** C001, com 1 requisição e 36.845 linhas paginadas; 3,17 MB na maior partição (d005).
8. **Stage 6:** nenhuma escrita afeta C001. U1 não toca nomes, e U2 não toca `works`.

**Contraste com Mozaffari:** a desnormalização deles copia em C001 o payload completo do empregado, **com os históricos de salários
e cargos**, e paga U1 nessas cópias. O SchemaLens copia só o que Q1 projeta.

## 8. Hipóteses H2/H3 (leitura preliminar, só estrutural)

| hipótese | leitura preliminar |
|---|---|
| **H2** | **parcialmente sustentada**. C3/C8 aparecem: cópia sem o atributo volátil, lido da tabela autoritativa. C2 aparece mas não tem rota (CATALOG_GAP-2). C5 não ativa. |
| **H3** | a diferença de bytes/linhas por partição é grande: 3,17 contra 15,6 MB em SF1 e 31,7 MB contra 1,26 GB em SF10_H. Só a medição pode confirmá-la. |

## 9. Testes e integridade

**Testes:** `tests/test_step03.py`, **9/9**:
- fontes V9 inalteradas e commitadas;
- determinismo;
- parâmetros do catálogo;
- ativação conforme a evidência;
- consolidação;
- WritePlans e CATALOG_GAP-1;
- rota e guarda da Q1;
- **negativo:** neutralizar `write_exposure` remove C3 (o mecanismo está vivo);
- firewall, e nenhum Stage 7 executado.

**Integridade:** `./reproduce.sh verify` dá os 4 freezes OK, e os hashes protegidos estão idênticos (`AFTER identical: True`).

**Correção de teste no Step 00:** o scanner de firewall do `test_step00.py` (t07) acusava os testes dos steps seguintes, porque eles
contêm a string protegida dentro das próprias asserções de **ausência**. As pastas `tests/` passaram a ser excluídas do scanner; o
caso negativo continua detectando um vazamento real.

**Testes de todos os steps:** Step 00 11/11; Step 01 10/10; Step 02 12/12; Step 03 9/9.

## GATE 03 — decisões pendentes

1. **VSF:** preciso da definição do artigo SchemaLens; ela não existe no repositório.
2. **Raiz de Q1–Q4:** o método dá `works`/`manages`, e o prompt sugere `Employee`. Proponho manter a regra do método (D-MZF-003).
3. **CATALOG_GAP-1:** avaliar, por ablação, uma extensão "C6-R" (índice reverso de manutenção), congelada antes do Stage 7? Proponho
   não estender o método principal e decidir a ablação aqui.
4. **Q3 com 0,0001 linhas esperadas:** é a convenção da E4 (D-MZF-004). Proponho manter, sem ajustar o método.
5. **Disco:** as escalas SF6_H em diante e SF10_V excedem a projeção no braço A (Step 01). A decisão fica para o Step 06; nada foi
   carregado.
