# Comparação com Mozaffari et al. (TKDE 2026)

Comparamos o SchemaLens com a abordagem de Mozaffari et al. [ref], que mapeia um modelo conceitual temporal (TUML) para um esquema
Cassandra escolhendo, por direção de relacionamento, entre referenciação e desnormalização com um modelo de custo em número de
requisições.

**Conjunto de dados e cargas.** Usamos o dataset Employees do artigo e as cinco cargas W1–W5 (de só leitura a só escrita), com as
frequências do código publicado pelos autores.

**Implantações comparadas.** Geramos as 2⁴ = 16 configurações possíveis com o próprio código deles; o modelo de custo seleciona MZF(Wi)
para cada carga. Do lado do SchemaLens, a seleção h1(Wi) e as cópias de controle A/A foram congeladas e pré-registradas antes de
qualquer medição.

**Protocolo de medição.** Medimos em dois braços RF3: Cassandra 4.1.12 e a versão do artigo, 4.1.1. Cada braço teve cinco repetições
a frio, com respostas verificadas por um oráculo independente; foram 69.120 leituras, sem divergência.

**Resultado principal.** Em W1–W4, h1(Wi) obteve 0,45–0,47
vezes a latência média ponderada de MZF(Wi), com IC bootstrap de 95 % fora do piso de ruído A/A nos dois braços. Em W5 houve empate
pelo piso A/A (Tabela~\ref{tab:tab_h1_armA}, Tabela~\ref{tab:tab_h1_armB}).

**Mecanismo.** A diferença vem de Q1, que domina a métrica. A cópia desnormalizada de Mozaffari carrega os históricos de salário e de
cargo em cada linha; a tabela do SchemaLens projeta só os atributos lidos. A leitura das mesmas ~36,8 mil linhas custa cerca de metade.

**Regret.** No espaço medido (as 16 configurações de Mozaffari mais as implantações do SchemaLens), a seleção do SchemaLens fica em 1º
lugar ou empatada com o melhor em todas as cargas. MZF(Wi) tem regret de 114–122 % em W1–W4 (Tabela~\ref{tab:tab_regret_armA}).

**Reprodução do artigo.** A reprodução no protocolo dos autores (4.1.1, RF1, 100 operações × 10 execuções) recupera exatamente as
escolhas do modelo de custo. Recupera também a ordenação Our < Ref/Den em todas as cargas. As magnitudes absolutas de Ref e Den, porém,
são ~40–50 vezes menores no nosso ambiente (Tabela~\ref{tab:tab_fig7b}). Por isso tratamos a comparação como condicionada à
reprodução e não comparamos magnitudes entre ambientes.

**Robustez.** Variando a fração de leituras de 0 a 100 %, a implantação única do SchemaLens foi mais rápida que todos os esquemas
MZF(Wi), ou igual a eles, em todas as proporções (Tabela~\ref{tab:tab_robustness}).

**Armazenamento.** Com o arquivo de retenção do modelo completo, o SchemaLens ocupa mais espaço que MZF(Wi). Sem esse arquivo, o
espaço é semelhante em W1–W4 (Tabela~\ref{tab:tab_storage}).

**Limitações.** Só medimos SF1 e um único dataset. A latência inclui o cliente Python, e o piso A/A é largo nas cargas só de escrita.
