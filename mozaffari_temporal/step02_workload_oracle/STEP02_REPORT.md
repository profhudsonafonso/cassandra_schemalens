# STEP 02 — Workload formal, misturas e oráculo

> **Offline.** Nenhuma latência.
> **Decisões aplicadas:** G3 (misturas pela semântica do modelo), G4 (U1 pela semântica do artigo), G5 (respostas completas),
> G8 (semente 20261130, estado reiniciado por execução) e G9 (W5 com as chaves corrigidas).

## 1. Workload na sintaxe NoSE

Os arquivos seguem o mesmo formato do RUBiS:
- `nose/employees_model.rb` traz as entidades e relações temporais como entidades com `[from_date, to_date)`. Os tamanhos são
  **gerados** a partir das larguras medidas no Step 01 (`dept_name` 11, `first_name` 6, `last_name` 7, `title` 10; 7 títulos e
  2 gêneros distintos, verificados).
- `nose/employees_workload.rb` traz Q1–Q4, U1 e U2.

| op | caminho NoSE | âncora | retorna | semântica |
|---|---|---|---|---|
| Q1 | `employees.works.department` | `dept_no` | `first_name`, `last_name`, `works.from/to` | multiconjunto, **todos** os intervalos |
| Q2 | `employees.manages.department` | `dept_no` | `first_name`, `last_name`, `manages.from/to` | idem |
| Q3 | `departments.manages.employee` | `emp_no` | `dept_name`, `manages.from/to` | idem |
| Q4 | `departments.works.employee` | `emp_no` | `dept_name`, `works.from/to` | idem |
| U1 | `INSERT INTO salaries … CONNECT TO employee(?)` | `emp_no` | — | nova instância temporal de `Salaries`, com semântica de conjunto; propaga a **todas** as cópias |
| U2 | `UPDATE departments SET dept_name=?` | `dept_no` | — | propaga a todas as cópias de `dept_name` |

**Intervalos:** semiabertos `[from, to)`, com sentinela `9999-01-01`.

**Valores de U1:** salário uniforme em [1000, 100000], com o intervalo constante 1999-06-01 → 2000-05-31 usado pelo código deles.

**Valores de U2:** 10 caracteres de `[A-Z0-9]`.

## 2. Misturas W1–W5 (`MIXES.json`)

| Wi | Q1 | Q2 | Q3 | Q4 | U1 | U2 | leitura/update |
|---|---|---|---|---|---|---|---|
| W1 | 18 | 24 | 24 | 34 | 0 | 0 | 100/0 |
| W2 | 14 | 18 | 22 | 26 | 15 | 5 | 80/20 |
| W3 | 12 | 12 | 10 | 16 | 17 | 33 | 50/50 |
| W4 | 3 | 6 | 4 | 7 | 47 | 33 | 20/80 |
| W5 | 0 | 0 | 0 | 0 | 80 | 20 | 0/100 |

- **Origem das contagens:** são os arquivos de entrada do modelo de custo deles, com a semântica das funções do notebook
  (Q3 = `q_Manages_Employees`, Q4 = `q_Works_Employees`). Nos scripts deles, Q3 e Q4 estão trocadas: essa variante fica só como
  sensibilidade no braço R.
- **Frequências do SchemaLens:** `f_m(op)` = contagem/100, normalizadas como nas quatro misturas do RUBiS.

## 3. Sequências e instâncias

- **`SEQUENCES.json`:** 10 sequências de 100 operações por (escala × mistura), nas 7 escalas, embaralhadas com
  `random.Random(f'{seed}|{escala}|{Wi}|{execução}')`.
  - **Uso:** as mesmas sequências servem para todas as configurações, o que torna as medições pareadas.
  - **Domínios dos parâmetros:** Q1, Q2 e U2 sorteiam entre os departamentos (9; 90 no SF10_V); Q3 entre os gerentes (24; 240);
    Q4 e U1 entre **todos** os empregados (300.024; 3.000.240).
- **`INSTANCE_POOLS.json`:** instâncias fixas para o protocolo SchemaLens (braço A): todos os departamentos para Q1, Q2 e U2, e 30
  instâncias sorteadas com semente para Q3, Q4 e U1.

## 4. Oráculo com estado (`oracle02.py`)

O oráculo é independente do layout: é calculado a partir das linhas-fonte da escala, que o gerador do Step 01 regenera.
- **Leituras:** respostas canônicas ordenadas, como multiconjunto, porque Q1–Q4 não devolvem a identidade das linhas.
- **Updates:** U1 e U2 são aplicados na ordem da sequência (`replay`).
- **Verificação de estado após a execução:** `salaries(emp)` e `dept_name(dept)`, para conferir todas as cópias no Step 06.

`ORACLE_EXPECTED_SF1.json` traz os digests das 2.500 leituras das 50 sequências do SF1, cada execução a partir do estado novo. A
média é de 5.366 a 8.435 linhas por leitura, e o máximo é 85.707 (Q1 em d005).

## 5. Testes (`tests/test_step02.py`): **12/12**

| teste | o que verifica |
|---|---|
| misturas | contagens pela semântica do modelo e divisão do artigo |
| sequências | deterministas, pareadas, regeneráveis pela regra; domínios dos parâmetros (U1 cobre não gerentes, decisão G4) |
| **departamento grande e pequeno** | contagens independentes do `dept_emp` |
| **empregado que saiu e voltou** | SF2_H: dois intervalos com intervalo de tempo entre eles |
| **gerente com vários mandatos** | SF2_H: 2 mandatos por gerente |
| **leitura logo após U1** | Q4 não muda; o estado de salários ganha o elemento; semântica de conjunto |
| **leitura logo após U2** | Q4 traz o nome novo; os outros departamentos não mudam |
| `replay` | aplica os updates na ordem da sequência |
| negativos | resposta adulterada é detectada; `dept_no` inexistente e operação inválida falham |
| vertical | 90 departamentos independentes |
| firewall | nenhum código lê os resultados reportados |
