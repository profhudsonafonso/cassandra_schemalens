# Decisões do GATE 00

Em 2026-11-30, o usuário delegou as decisões ("faça o que for mais correto cientificamente"). Cada uma segue três princípios:
1. comparar o método de Mozaffari **no seu melhor**, sem herdar defeitos de implementação que o desfavoreçam ou favoreçam;
2. aplicar exatamente as mesmas regras a todas as configurações, de Mozaffari e do SchemaLens;
3. manter uma ligação rastreável com o código publicado, usando o braço R e as sensibilidades declaradas.

As decisões estão registradas aqui **antes** do Step 01 e de qualquer medição. Versão legível por máquina: `GATE00_DECISIONS.json`.

| id | decisão | justificativa |
|---|---|---|
| **G1** | **Reconstruir** os planos ausentes das baselines e das 16 configurações. Referenciação: junção no cliente **em série**, uma leitura do conjunto de referências e depois uma leitura pontual por elemento, igual a `run_Q4_ref_table`. Desnormalização: uma leitura na cópia. Updates: escrita na tabela base, mais leituras de suporte para achar as cópias, mais uma escrita por cópia. Os planos são rotulados `RECONSTRUCTED`. Onde já existe plano publicado, o nosso deve ter a mesma sequência de CQL (teste). | Sem REF/DEN e sem as 16 configurações, não há como calcular regret nem reproduzir a Fig. 7b. A reconstrução segue o estilo publicado e o Algoritmo 2. Não reimplementa o **método** (o modelo de custo e o SDG continuam sendo executados pelo código deles). |
| **G2** | **DDL = o CQL gerado pelo notebook deles** (Algoritmo 2, com conjuntos `set<frozen<UDT>>`), gerado pelo código deles para cada configuração. Os nomes ficam como o notebook gera. O carregador é nosso, determinístico, a partir do `test_db`. | O DDL usado nos experimentos deles foi editado à mão e não foi publicado; o gerado é o artefato verificável do método. A variante JSON-texto dos scripts não pode ser reconstruída com fidelidade. |
| **G3** | **Wi = semântica do arquivo de entrada do modelo de custo** (`q_Works_Employees` = Q4 etc.), tanto para escolher `MZF(Wi)` quanto para medir e para as frequências do SchemaLens. As contagens trocadas dos scripts entram só como **sensibilidade declarada** no braço R (`MIX_AS_SCRIPTS`). | Medir uma mistura diferente daquela para a qual o schema foi otimizado penalizaria o método deles por um erro de script. A semântica do arquivo de entrada é a única coerente com o modelo de custo (célula 6). |
| **G4** | **U1 = semântica do artigo e do apêndice:** um empregado uniforme entre os 300.024, com um novo `(salário, from, to)`, propagado a **todas** as cópias do empregado. Valores e intervalos vêm de uma sequência determinística pré-gerada. A variante só-gerentes dos scripts W2–W4 entra como sensibilidade no braço R. | A amostragem só de gerentes e o U1 inválido do W3 são defeitos do script. A semântica do artigo é a que o modelo de custo assume (FU(Employees) sobre a classe). |
| **G5** | **Respostas completas em todos os braços:** todas as páginas iteradas e conferidas pelo oráculo. O cliente "como publicado", que lê só a primeira página, é medido **uma vez** no braço R, só para explicar os números reportados (`AS_PUBLISHED_FIRST_PAGE`). | Uma medição de leitura sem a resposta completa não mede a consulta. Sem completude não há oráculo, e sem oráculo não há comparação válida. |
| **G6** | **Braço R:** RF1 (SimpleStrategy), consistência padrão do driver (`LOCAL_ONE`), 3 nós na mesma máquina, Cassandra 4.1.1, como no código. **Braço A:** RF3 com `NetworkTopologyStrategy dc1:3` e `LOCAL_QUORUM`, como no `scales_benchmarks`. **Braço B:** 4.1.1 com a configuração do A, só no SF1. | O código prevalece na reprodução; a comparação principal usa o protocolo do SchemaLens. |
| **G7** | **Implementar as escalas a partir do §V-D**, com regras declaradas. Vertical: cópias com IDs novos e os mesmos timestamps. Horizontal: mesmos IDs, timestamps deslocados por blocos disjuntos e consecutivos. As regras exatas (sentinela de "vigente", deslocamento, aninhamento) ficam no Step 01. **RC/TI são recalculados por SF**, e `MZF(Wi, SF)` é obtido rodando o notebook deles com essas estatísticas. | Sem isso, a Fig. 12 e a Tabela IV não existem. O próprio artigo diz que o schema muda com o SF (W3: 2/4 em SF1, 3/4 em SF4). |
| **G8** | **Semente declarada `20261130`** para a ordem das operações, os parâmetros e os valores dos updates. **Reset do estado:** cada execução de uma sequência começa do mesmo estado carregado. | O código deles não tem semente. Os updates alteram os dados (U1 acumula salários), então medir sem reset mistura estados diferentes entre as 10 execuções. |
| **G9** | **W5:** usar a cópia com as chaves normalizadas para minúsculas, só a correção de maiúsculas; os valores não mudam. | É a única forma de rodar o código deles para W5. O resultado, tudo-referenciação, confere com o artigo. |

## Consequências registradas

- **Rótulos dos números reproduzidos:** os resultados do braço R para REF/DEN são **reproduções com planos reconstruídos**, não
  números do código deles.
- **Sensibilidades no braço R:** `MIX_AS_SCRIPTS`, `U1_MANAGERS_ONLY` e `AS_PUBLISHED_FIRST_PAGE`. São usadas só para explicar
  diferenças em relação ao reportado; nunca na comparação principal.
- **Nenhuma regra nova no SchemaLens:** nenhuma destas decisões altera o SchemaLens. Elas definem o workload, os dados e as
  baselines, e valem igualmente para os dois métodos.
