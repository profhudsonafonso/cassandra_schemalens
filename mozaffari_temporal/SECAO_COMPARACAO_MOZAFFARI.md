# Comparação com Mozaffari et al. (TKDE 2026)

Comparamos o SchemaLens com a abordagem de Mozaffari et al. [ref], que mapeia um modelo conceitual temporal (TUML) para um esquema
Cassandra escolhendo, por direção de relacionamento, entre referenciação e desnormalização com um modelo de custo em número de
requisições.

**Configuração.** Usamos o dataset Employees e as cinco cargas W1–W5 do artigo. Geramos as 2⁴ = 16 configurações possíveis com o próprio
código dos autores; o modelo de custo deles seleciona MZF(Wi) para cada carga. Do lado do SchemaLens, a seleção h1(Wi) foi congelada e
pré-registrada antes de qualquer medição.

**Escopo da comparação.** Ela é feita **dentro de um mesmo harness**: mesmo cliente Python, mesmo cluster (3 nós, RF3), mesmos dados e
um oráculo independente que verificou 199.136 leituras (SF1 a SF4), sem divergência. **Não** comparamos com os números publicados no artigo.

**Mesmas decisões de estratégia.** As decisões do SchemaLens sobre referenciar ou desnormalizar coincidem com as de Mozaffari em W1, W3
e W5. Em W2 e W4 diferem numa única direção; h1(W2–W4) tem o padrão de acesso de DDRR, que é MZF(W3).

**Resultado.**
- **Fonte da diferença:** a vantagem medida **não vem de uma estratégia diferente**. Vem de duas escolhas de layout: as cópias projetam
  só os atributos lidos, e as entidades do modelo ficam em tabelas planas. A cópia desnormalizada de Mozaffari carrega os históricos
  de salário e de cargo em cada linha.
- **W1–W4:** h1(Wi) obteve 0,45–0,47 vezes a latência média ponderada de MZF(Wi), com IC bootstrap de 95 % fora do piso de ruído
  A/A, nos dois braços (Cassandra 4.1.12 e 4.1.1).
- **W5, só escritas:** a diferença é indistinguível no nível de ruído (piso A/A de 80–100 %)
  (Tabela~\ref{tab:tab_h1_armA}, Tabela~\ref{tab:tab_h1_armB}).
- **Sem Q1:** retirando da métrica a consulta Q1, que domina o custo, h1(Wi) continua competitivo em todas as cargas (empate em W1).

**Regret.** No espaço medido (16 configurações de Mozaffari mais as implantações do SchemaLens), a seleção do SchemaLens fica em 1º
lugar ou empatada com o melhor em todas as cargas. MZF(Wi) tem regret de 114–122 % em W1–W4
(Tabela~\ref{tab:tab_regret_armA}).

**Custo de armazenamento.** As tabelas planas têm um custo de espaço. Em W1–W4, o SchemaLens ocupa até ~8 % mais que MZF(Wi)
contando só as tabelas da implantação. Com o arquivo de retenção do modelo completo, ocupa até ~41 % mais
(Tabela~\ref{tab:tab_storage}). Em W5, em que MZF(W5) não guarda cópias, a diferença é maior.

**Escala.** Até SF4 (escala horizontal), nem o modelo de custo de Mozaffari nem o SchemaLens mudam suas escolhas. Medição em escala (braço A): SF2_H: H1 COMPETITIVE em 5/5, razão 0,33 em W1–W4; SF4_H: H1 COMPETITIVE em 5/5, razão 0,22–0,23 em W1–W4. No SF1 a razão é 0,45–0,47: a vantagem do SchemaLens em W1–W4 **cresce com a escala**. O Q1 domina a métrica e cresce mais rápido em Mozaffari: média de Q1 em MZF_DDRR = 0,70 → 2,08 → 7,09 s contra 0,32 → 0,68 → 1,59 s em h1(W3), de SF1 a SF4.

**Reprodução e robustez.**
- **Reprodução:** no protocolo dos autores (4.1.1, RF1, 100 operações × 10 execuções), as escolhas do modelo de custo e a ordenação
  Our < Ref/Den se reproduzem exatamente. As magnitudes absolutas de Ref e Den, porém, ficaram ~40–50 vezes menores no nosso ambiente,
  e a emulação do cliente publicado (só a primeira página) não explica essa diferença (Tabela~\ref{tab:tab_fig7b}).
- **Robustez:** variando a fração de leituras de 0 a 100 %, a implantação única do SchemaLens foi tão rápida quanto o melhor esquema
  MZF(Wi), ou mais, em todas as proporções (Tabela~\ref{tab:tab_robustness}).

**Limitações.** Um único dataset; escala só até SF4 horizontal; latência medida de ponta a ponta com cliente Python; piso A/A largo nas
cargas só de escrita.
