# ARTICLE_UPDATES_PT — alterações numeradas para o artigo em português

**Origem do "trecho atual".** Os trechos citados vêm literalmente de
`step08d_scientific_audit/publication/schemalens_tsdb_revised_PT.tex`, a seção de resultados revisada do Step 8D. A
Tabela 6 e as respostas a RQ3/RQ4 não estão nesse arquivo; para elas, o trecho atual indica onde inserir. **Confira
contra o manuscrito antes de aplicar.** As alterações do TPCx-IoT vêm de `step12_tpcx_final_report/ARTICLE_UPDATES_TPCX.md`,
Parte B, e foram mantidas. Só os trechos com "TSBS pendente" foram atualizados. A numeração acompanha a de
`ARTICLE_UPDATES_IS.md`.

---

### PT-1. Tabela 6: linhas do TPCx-IoT e do TSBS (S2/S3)

**Trecho atual:** as linhas S0/S1 de TPCx-IoT, TSBS-N e TSBS-A (colunas: universo, |HBench|, DSR, regret, Ibest,
Ibest (A/A), Inear, rank 1 no empate, retenção de Pareto estrita).

**Texto novo:**
```
TPCx-IoT & S0 & 9 & 2 & 77,8\% & 0,00\% & sim & sim & sim & não & 0,50 \\
TPCx-IoT & S1 & 9 & 2 & 77,8\% & 1,30\% & não & sim & sim & não & 0,40 \\
TPCx-IoT & S2$^\dagger$ & 9 & 2 & 77,8\% & 1,61\% & não & sim & sim & não & 0,29 \\
TPCx-IoT & S3$^\dagger$ & 9 & 2 & 77,8\% & 0,16\% & não & sim & sim & não & 0,67 \\
TSBS-N   & S0 & 24 & 5 & 79,2\% & 1,37\% & não & sim & sim & sim & 0,00 \\
TSBS-N   & S1 & 24 & 5 & 79,2\% & 1,23\% & não & sim & sim & sim & 0,00 \\
TSBS-N   & S2$^\ddagger$ & 24 & 5 & 79,2\% & 0,74\% & não & sim & sim & sim & 0,33 \\
TSBS-N   & S3$^\S$ & 24 & 5 & 79,2\% & 1,16\% & não & não & sim & não & 0,00 \\
TSBS-A   & S0 & 24 & 5 & 79,2\% & 0,00\% & sim & sim & sim & sim & 0,57 \\
TSBS-A   & S1 & 24 & 5 & 79,2\% & 0,00\% & sim & sim & sim & sim & 0,60 \\
TSBS-A   & S2$^\ddagger$ & 24 & 5 & 79,2\% & 0,00\% & sim & sim & sim & sim & 0,67 \\
TSBS-A   & S3$^\S$ & 24 & 5 & 79,2\% & 0,00\% & sim & sim & sim & sim & 0,67 \\
```

**Notas:**
> $^\dagger$TPCX-DL-1.1: deadline lógico de 10 s, CML = média de $\min(t,T)$, empate pelo IC t de 95\% da razão de CML
> contra o melhor; S2 na máquina B e S3 na máquina D (réplicas de A); variantes do Step 10 reusadas depois da verificação
> de deriva por duas âncoras (todas dentro de 1,3\%); QCR = 100\%; pisos A/A de 2,4\% (S2) e 1,85\% (S3).
>
> $^\ddagger$TSBS-DL-1.2: deadline lógico de 60 s, CML, empate pelo bootstrap pareado congelado sobre cinco repetições
> com reinício a frio, contra o piso H1/H1-AA; as 26 variantes medidas numa só campanha na máquina D (rodadas 1--6);
> QCR = 100\% nas 24 viáveis; pisos A/A de 1,95\% (N) e 4,59\% (A).
>
> $^\S$TSBS-DL-1.1: mesmas regras, máquina C, três rodadas; 25\% (N) e 12,5--25\% (A) das consultas atingem o deadline;
> pisos A/A de 0,34\% (N) e 0,16\% (A); regret secundário nas classes sem censura de 5,68\% (N) e 0,00\% (A).
>
> O tempo de carga na frente de Pareto com três objetivos é calibrado pelo Raw da mesma máquina carregadora (B, C ou
> D; os tempos do Raw diferem em menos de 4\%).

### PT-2. Cobertura (Seção "Configuração experimental e cobertura" e tabela `tab:8d-cov`)

**Trecho atual:**
> Oito cenários são universos medidos completos. TPCx S2 falhou (infraestrutura) e TPCx S3, TSBS S2-N e S3-N foram
> bloqueados por tempo de execução; para esses quatro existe apenas o armazenamento do Step 6. A campanha original de
> desempenho é, portanto, parcial.

**Texto novo:**
> Oito cenários são universos medidos completos no protocolo exaustivo do Step 7. Nessa campanha, TPCx S2 falhou
> (infraestrutura) e TPCx S3, TSBS S2-N e S3-N foram bloqueados por tempo de execução. Os quatro foram depois medidos como
> universos completos em protocolos com deadline limitado:
> - TPCx S2 e S3 no TPCX-DL-1.1 (máquinas B e D; 4\,800 leituras cada, todas corretas, nenhuma censurada);
> - TSBS S2 no TSBS-DL-1.2 (máquina D; 26 variantes, duas coortes, 32\,640 consultas cronometradas, todas as respostas
>   concluídas corretas);
> - TSBS S3 no TSBS-DL-1.1 (máquina C; 26 variantes, duas coortes, 12\,480 consultas cronometradas, todas as respostas
>   concluídas corretas).
>
> Nenhum valor é imputado em nenhum cenário.

Na tabela `tab:8d-cov`, trocar as quatro linhas STORAGE\_ONLY pelas mesmas linhas de IS-2 (os rótulos de status ficam em
inglês, como no restante da tabela).

### PT-3. Métricas internas (`tab:8d-pres` e `tab:8d-presc`)

Mesmas linhas de IS-3, com "sim/não" no lugar de "yes/no" e vírgula decimal:
```
tsbs\_natural & S2$^\ddagger$ & não & não & sim & sim & 0,74\% & 1,00 \\
tsbs\_natural & S3$^\S$ & não & não & não & sim & 1,16\% & 0,50 \\
tsbs\_aligned & S2$^\ddagger$ & sim & não & sim & sim & 0,00\% & 1,00 \\
tsbs\_aligned & S3$^\S$ & sim & não & sim & sim & 0,00\% & 1,00 \\
```
`tab:8d-presc`:
```
tpcx & S0, S1, S2$^\dagger$, S3$^\dagger$ & 0,25 & 1,00 & 1,00 & 1,61\% \\
tsbs\_aligned & S0, S1, S2$^\ddagger$, S3$^\S$ & 1,00 & 1,00 & 1,00 & 0,00\% \\
tsbs\_natural & S0, S1, S2$^\ddagger$, S3$^\S$ & 0,00 & 1,00 & 0,75 & 1,37\% \\
```

### PT-4. Pareto (`tab:8d-par`)

Acrescentar as mesmas linhas de IS-4 (estrita / tolerância): TPCx S2 0,29/0,29 e S3 0,67/0,33; TSBS natural S2
0,33/0,00 e S3 0,00/0,00; TSBS alinhada S2 0,67/0,50 e S3 0,67/0,50. A faixa k = 0,5–2 não foi calculada (n/c).

### PT-5. Rank 1 analítico × seleção empírica

Acrescentar a `tab:8d-r1` as linhas de IS-5.

**Trecho atual:**
> Quem segue apenas a ordem pré-benchmark obtém o regret do rank 1 analítico: zero no IoT, 71.4\% e 377.1\% no TPCx,
> 2.9\% no TSBS natural em S0. O regret empírico do HBench fica em no máximo 1.4\%, o que exige medir todos os membros
> do HBench.

**Texto novo:**
> Quem segue apenas a ordem pré-benchmark obtém o regret do rank 1 analítico: zero no IoT; 71,4\%, 377,1\%, 643\% e
> 670\% no TPCx em S0--S3; e no máximo 2,9\% no TSBS. O regret empírico do HBench fica em no máximo 1,6\% em todas as
> escalas de todos os benchmarks, o que exige medir todos os membros do HBench.

### PT-6. Subseção de larga escala (reescrita com o universo completo)

**Trecho atual:** a subseção de larga escala do manuscrito (subconjunto do Step 10/11) e o parágrafo do TPCx S2/S3 de
`ARTICLE_UPDATES_TPCX.md`, B5.

**Texto novo** (substitui a descrição do subconjunto; mantém o parágrafo do TPCx):
> *Universos completos em S2 e S3.* Todas as implantações viáveis do TPCx-IoT (9) e do TSBS (24, mais o baseline externo
> e uma réplica A/A) foram medidas em S2 e S3 em protocolos com deadline limitado e inferência no nível da repetição.
> Junto com o Step 7, há agora um universo medido completo para cada benchmark, escala e coorte do TSBS (16 células).
>
> No TSBS, o resultado depende da coorte.
> - **Coorte alinhada**, cujas consultas correspondem ao workload para o qual o HBench foi selecionado: o melhor medido é
>   membro do HBench (H\_4829284e27af) em S0, S1, S2 e S3. O conjunto de empate com o melhor é formado pelos mesmos quatro
>   membros do HBench em S2 e em S3, e os cinco membros do HBench ocupam as posições 1--5 do universo de 24 variantes nas
>   duas escalas. A melhor implantação fora do HBench é 7\% (S2) e 22\% (S3) mais lenta.
> - **Coorte natural**, com as consultas genéricas do TSBS: o espaço é plano. As 24 implantações viáveis ficam dentro de
>   3,3\% (S2) e 1,7\% (S3) umas das outras, e em S2 todas estão empatadas com o melhor (regret de 0,74\%, piso A/A de
>   1,95\%). Em S3, um quarto das consultas de cada implantação atinge o deadline de 60 s. Isso comprime a variância
>   entre repetições, e o piso A/A cai para 0,34\%. Três implantações fora do HBench ficam então cerca de 1\% à frente do
>   melhor membro do HBench (regret de 1,16\%, dentro do Inear, mas fora do empate).
>
> A frente de Pareto estrita da coorte natural é decidida por armazenamento e tempo de carga (Raw e N04), como já em
> S0/S1; em S3 ela inclui também as implantações fora do HBench com leitura mais rápida (N06, N09, N10, N17), e nenhum
> membro do HBench está nela. Na coorte alinhada, quatro das seis implantações da frente estrita são membros do HBench
> (retenção de 0,67).
>
> Nas 16 células, o HBench congelado contém um membro empatado com o melhor medido ou a até 5\% dele. O regret nunca
> passa de 1,61\%, e o Ibest (A/A) falha apenas no TSBS natural em S3.

### PT-7. RQ3 e RQ4

**Trecho atual:** as respostas de RQ3 e RQ4 no manuscrito (inserir no lugar delas).

**Texto novo (RQ3):**
> *RQ3 (robustez entre escalas).* Com universos completos em S0--S3, o HBench congelado mantém um membro empatado com o
> melhor medido em todas as escalas do IoT, do TPCx-IoT e da coorte alinhada do TSBS:
> - Ibest (A/A) e Inear valem nessas doze células;
> - o regret fica entre 0 e 1,61\%, sempre abaixo do piso A/A da célula.
>
> Na coorte natural do TSBS, que é plana, o regret fica entre 0,74 e 1,37\% e o Inear vale em todas as escalas. Ibest
> (A/A), rank 1 no empate e top-3 falham em S3, onde a censura torna detectáveis diferenças de 1\%.
>
> A inclusão estrita do melhor é estável entre escalas apenas onde um desenho domina claramente as leituras (IoT e TSBS
> alinhada). Nos demais casos, o melhor pontual se move dentro de um grupo empatado: o grupo TS3 no TPCx e a coorte
> natural inteira no TSBS.

**Texto novo (RQ4):**
> *RQ4 (custo e qualidade em larga escala).* Medir o HBench em vez do universo completo reduz as implantações medidas em
> 66,7--79,2\% (DSR) e perde no máximo 1,61\% de latência de leitura em qualquer escala. Em S2/S3, o universo completo do
> TSBS exigiu cerca de 74 h (S2, 26 variantes, máquina D) e 146 h de calendário (S3, máquina C). Medir só os cinco
> membros do HBench exigiria cerca de 5/26 do trabalho cronometrado por variante.
>
> Seguir apenas o rank analítico é barato, mas não é confiável: custa 6,4--6,7$\times$ no TPCx-IoT em S2/S3, e no máximo
> 2,2\% no TSBS em S2/S3 (2,9\% em S0).

### PT-8. Ameaças à validade

**Trecho atual:**
> Quatro cenários obrigatórios de desempenho não foram medidos, e o efeito em latência de partições acima de 100 MiB não
> foi medido. Todos os nós compartilham um host e um SSD. [...]

**Texto novo** (substitui a primeira frase; o restante do parágrafo continua):
> Todos os dezesseis cenários benchmark × escala (× coorte) foram medidos.
>
> Os quatro cenários acrescentados em S2/S3 usam protocolos com deadline limitado (TPCX-DL-1.1, TSBS-DL-1.1/1.2). Eles
> diferem do protocolo exaustivo do Step 7 na censura, na CML e no empate por repetição, e rodaram em máquinas réplicas
> (B, C e D), com calibração entre máquinas por pilotos S1 comuns e uma replicação de S2 entre as máquinas A e D. Os
> indicadores são comparáveis aos de S0/S1 em direção, não em magnitude.
>
> No TSBS S3, o deadline de 60 s censura 12,5--25\% das consultas; os valores de CML e os fatores de crescimento são,
> portanto, limites inferiores.
>
> O cronograma de três rodadas do S3 foi validado contra doze rodadas na coorte alinhada. Na coorte natural, a ordem
> dentro do empate não é reprodutível, e isso é uma limitação declarada.
>
> Partições acima de 100 MiB foram medidas (TPCx S3, até 322 MB), sem efeito em latência de leitura além do piso A/A.

