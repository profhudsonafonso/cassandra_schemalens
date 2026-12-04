# STEP 07 — Análise

Análise retrospectiva. A seleção e o conjunto medido foram congelados antes de qualquer medição (`PREREGISTRATION_MZF.json`).
`source/reported/` foi aberto pela primeira vez neste Step, depois do commit de fechamento do Step 06 (`bdd008c`).

**Scripts:**
- `analysis07.py`: contrastes, regret, piso A/A, armazenamento e controle de versão;
- `costs07.py`: custo Def. 5 com as funções deles;
- `repro07.py`: reprodução e robustez;
- `pareto07.py`: Pareto e mecanismos;
- `tables07.py`: este relatório.

**Estatística:** reaproveita `methodology/protocolo_v1/slstats.py` sem modificação (`ci`, `paired_ratio`, `noise_floor`, `verdict`).
- **Métrica pré-registrada:** M = Σ f_m(op) × média(op).
- **Bootstrap:** pareado e estratificado por operação × repetição, B = 2000.
- **IC t:** sobre log ρ nas 5 repetições.
- **Q1 e U2:** em todas as implantações, são estimados nas mesmas 3 instâncias por repetição, porque o plano reduzido usou instâncias
  rotativas.

## 1. Critério H1 — braço A (4.1.12, RF3)

| mix | SchemaLens | vs | razão M | IC bootstrap 95 % | IC t (log, 5 rep.) | rep. favoráveis | piso A/A | H1 | A/B/E | nota |
|---|---|---|---|---|---|---|---|---|---|---|
| W1 | h1(Wi) | MZF = DDDD | 0,468 | [0,433; 0,497] | [0,402; 0,514] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W1 | h1(Wi) | REF = RRRR | 0,014 | [0,013; 0,015] | [0,013; 0,015] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W1 | h1(Wi) | DEN = DDDD | 0,468 | [0,433; 0,497] | [0,402; 0,514] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W1 | SL-única | MZF = DDDD | 0,456 | [0,438; 0,474] | [0,420; 0,486] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W1 | SL-única | REF = RRRR | 0,014 | [0,013; 0,014] | [0,013; 0,015] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W1 | SL-única | DEN = DDDD | 0,456 | [0,438; 0,474] | [0,420; 0,486] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W2 | h1(Wi) | MZF = DDDR | 0,468 | [0,454; 0,480] | [0,448; 0,491] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W2 | h1(Wi) | REF = RRRR | 0,014 | [0,013; 0,014] | [0,013; 0,015] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W2 | h1(Wi) | DEN = DDDD | 0,054 | [0,038; 0,075] | [0,050; 0,058] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W2 | SL-única | MZF = DDDR | 0,468 | [0,454; 0,480] | [0,448; 0,491] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W2 | SL-única | REF = RRRR | 0,014 | [0,013; 0,014] | [0,013; 0,015] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W2 | SL-única | DEN = DDDD | 0,054 | [0,038; 0,075] | [0,050; 0,058] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W3 | h1(Wi) | MZF = DDRR | 0,454 | [0,444; 0,465] | [0,446; 0,463] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W3 | h1(Wi) | REF = RRRR | 0,014 | [0,013; 0,014] | [0,013; 0,015] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W3 | h1(Wi) | DEN = DDDD | 0,008 | [0,005; 0,011] | [0,007; 0,008] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W3 | SL-única | MZF = DDRR | 0,454 | [0,444; 0,465] | [0,446; 0,463] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W3 | SL-única | REF = RRRR | 0,014 | [0,013; 0,014] | [0,013; 0,015] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W3 | SL-única | DEN = DDDD | 0,008 | [0,005; 0,011] | [0,007; 0,008] | 5/5 | 18,8 % | COMPETITIVE | A_FASTER |  |
| W4 | h1(Wi) | MZF = DRRR | 0,457 | [0,444; 0,469] | [0,431; 0,487] | 5/5 | 18,7 % | COMPETITIVE | A_FASTER |  |
| W4 | h1(Wi) | REF = RRRR | 0,014 | [0,014; 0,015] | [0,013; 0,015] | 5/5 | 18,7 % | COMPETITIVE | A_FASTER |  |
| W4 | h1(Wi) | DEN = DDDD | 0,002 | [0,001; 0,003] | [0,002; 0,002] | 5/5 | 18,7 % | COMPETITIVE | A_FASTER |  |
| W4 | SL-única | MZF = DRRR | 0,457 | [0,444; 0,469] | [0,431; 0,487] | 5/5 | 18,7 % | COMPETITIVE | A_FASTER |  |
| W4 | SL-única | REF = RRRR | 0,014 | [0,014; 0,015] | [0,013; 0,015] | 5/5 | 18,7 % | COMPETITIVE | A_FASTER |  |
| W4 | SL-única | DEN = DDDD | 0,002 | [0,001; 0,003] | [0,002; 0,002] | 5/5 | 18,7 % | COMPETITIVE | A_FASTER |  |
| W5 | h1(Wi) | MZF = RRRR | 0,777 | [0,704; 0,857] | [0,362; 2,065] | 3/5 | 82,7 % | COMPETITIVE | TIE | indistinguível no nível de ruído (piso A/A 83 %) |
| W5 | h1(Wi) | REF = RRRR | 0,777 | [0,704; 0,857] | [0,362; 2,065] | 3/5 | 82,7 % | COMPETITIVE | TIE | indistinguível no nível de ruído (piso A/A 83 %) |
| W5 | h1(Wi) | DEN = DDDD | 0,000 | [0,000; 0,000] | [0,000; 0,000] | 5/5 | 82,7 % | COMPETITIVE | A_FASTER |  |
| W5 | SL-única | MZF = RRRR | 0,670 | [0,614; 0,733] | [0,277; 1,937] | 3/5 | 82,7 % | COMPETITIVE | TIE | indistinguível no nível de ruído (piso A/A 83 %) |
| W5 | SL-única | REF = RRRR | 0,670 | [0,614; 0,733] | [0,277; 1,937] | 3/5 | 82,7 % | COMPETITIVE | TIE | indistinguível no nível de ruído (piso A/A 83 %) |
| W5 | SL-única | DEN = DDDD | 0,000 | [0,000; 0,000] | [0,000; 0,000] | 5/5 | 82,7 % | COMPETITIVE | A_FASTER |  |

## 2. Critério H1 — braço B (4.1.1, RF3)

| mix | SchemaLens | vs | razão M | IC bootstrap 95 % | IC t (log, 5 rep.) | rep. favoráveis | piso A/A | H1 | A/B/E | nota |
|---|---|---|---|---|---|---|---|---|---|---|
| W1 | h1(Wi) | MZF = DDDD | 0,455 | [0,441; 0,469] | [0,438; 0,483] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W1 | h1(Wi) | REF = RRRR | 0,013 | [0,013; 0,014] | [0,013; 0,014] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W1 | h1(Wi) | DEN = DDDD | 0,455 | [0,441; 0,469] | [0,438; 0,483] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W1 | SL-única | MZF = DDDD | 0,455 | [0,447; 0,464] | [0,429; 0,510] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W1 | SL-única | REF = RRRR | 0,013 | [0,013; 0,014] | [0,013; 0,014] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W1 | SL-única | DEN = DDDD | 0,455 | [0,447; 0,464] | [0,429; 0,510] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W2 | h1(Wi) | MZF = DDDR | 0,450 | [0,440; 0,461] | [0,423; 0,506] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W2 | h1(Wi) | REF = RRRR | 0,013 | [0,013; 0,014] | [0,013; 0,014] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W2 | h1(Wi) | DEN = DDDD | 0,058 | [0,042; 0,079] | [0,056; 0,061] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W2 | SL-única | MZF = DDDR | 0,450 | [0,440; 0,461] | [0,423; 0,506] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W2 | SL-única | REF = RRRR | 0,013 | [0,013; 0,014] | [0,013; 0,014] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W2 | SL-única | DEN = DDDD | 0,058 | [0,042; 0,079] | [0,056; 0,061] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W3 | h1(Wi) | MZF = DDRR | 0,452 | [0,442; 0,462] | [0,423; 0,498] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W3 | h1(Wi) | REF = RRRR | 0,013 | [0,013; 0,014] | [0,013; 0,014] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W3 | h1(Wi) | DEN = DDDD | 0,008 | [0,006; 0,012] | [0,008; 0,009] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W3 | SL-única | MZF = DDRR | 0,452 | [0,442; 0,462] | [0,423; 0,498] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W3 | SL-única | REF = RRRR | 0,013 | [0,013; 0,014] | [0,013; 0,014] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W3 | SL-única | DEN = DDDD | 0,008 | [0,006; 0,012] | [0,008; 0,009] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W4 | h1(Wi) | MZF = DRRR | 0,453 | [0,446; 0,460] | [0,440; 0,478] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W4 | h1(Wi) | REF = RRRR | 0,014 | [0,014; 0,014] | [0,013; 0,015] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W4 | h1(Wi) | DEN = DDDD | 0,002 | [0,002; 0,003] | [0,002; 0,002] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W4 | SL-única | MZF = DRRR | 0,453 | [0,446; 0,460] | [0,440; 0,478] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W4 | SL-única | REF = RRRR | 0,014 | [0,014; 0,014] | [0,013; 0,015] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W4 | SL-única | DEN = DDDD | 0,002 | [0,002; 0,003] | [0,002; 0,002] | 5/5 | 8,6 % | COMPETITIVE | A_FASTER |  |
| W5 | h1(Wi) | MZF = RRRR | 1,281 | [1,046; 1,573] | [0,430; 3,162] | 3/5 | 102,2 % | COMPETITIVE | TIE | indistinguível no nível de ruído (piso A/A 102 %) |
| W5 | h1(Wi) | REF = RRRR | 1,281 | [1,046; 1,573] | [0,430; 3,162] | 3/5 | 102,2 % | COMPETITIVE | TIE | indistinguível no nível de ruído (piso A/A 102 %) |
| W5 | h1(Wi) | DEN = DDDD | 0,000 | [0,000; 0,000] | [0,000; 0,000] | 5/5 | 102,2 % | COMPETITIVE | A_FASTER |  |
| W5 | SL-única | MZF = RRRR | 0,973 | [0,798; 1,194] | [0,443; 2,013] | 3/5 | 102,2 % | COMPETITIVE | TIE | indistinguível no nível de ruído (piso A/A 102 %) |
| W5 | SL-única | REF = RRRR | 0,973 | [0,798; 1,194] | [0,443; 2,013] | 3/5 | 102,2 % | COMPETITIVE | TIE | indistinguível no nível de ruído (piso A/A 102 %) |
| W5 | SL-única | DEN = DDDD | 0,000 | [0,000; 0,000] | [0,000; 0,000] | 5/5 | 102,2 % | COMPETITIVE | A_FASTER |  |

## 3. Regret no espaço medido (H ∪ Ω_MZF(16) ∪ cópias), braço A

| mix | implantação | papel | rank | regret | I_best (empate c/ melhor) | I_near (≤ 5 %) | M (ms) |
|---|---|---|---|---|---|---|---|
| W1 | SL h1(W1) | h1 | 2/18 | 2,8 % | sim | sim | 59,64 |
| W1 | SL h1(W2–W4)=SL-única | SL_unica | 1/18 | 0,0 % | sim | sim | 58,01 |
| W1 | DDDD | MZF;DEN | 8/18 | 119,5 % | não | não | 127,33 |
| W1 | RRRR | REF | 17/18 | 7.105,3 % | não | não | 4.179,53 |
| W2 | SL h1(W2–W4)=SL-única | h1;SL_unica | 1/17 | 0,0 % | sim | sim | 45,21 |
| W2 | DDDD | DEN | 9/17 | 1.754,2 % | não | não | 838,33 |
| W2 | DDDR | MZF | 2/17 | 113,9 % | não | não | 96,71 |
| W2 | RRRR | REF | 12/17 | 7.091,6 % | não | não | 3.251,53 |
| W3 | SL h1(W2–W4)=SL-única | h1;SL_unica | 1/17 | 0,0 % | sim | sim | 38,64 |
| W3 | DDDD | DEN | 13/17 | 12.742,5 % | não | não | 4.962,42 |
| W3 | DDRR | MZF | 4/17 | 120,4 % | não | não | 85,17 |
| W3 | RRRR | REF | 8/17 | 7.094,2 % | não | não | 2.779,89 |
| W4 | SL h1(W2–W4)=SL-única | h1;SL_unica | 1/17 | 0,0 % | sim | sim | 9,93 |
| W4 | DDDD | DEN | 13/17 | 49.244,3 % | não | não | 4.899,47 |
| W4 | DRRR | MZF | 2/17 | 118,7 % | não | não | 21,71 |
| W4 | RRRR | REF | 8/17 | 6.932,8 % | não | não | 698,30 |
| W5 | SL h1(W2–W4)=SL-única | SL_unica | 1/18 | 0,0 % | sim | sim | 0,32 |
| W5 | SL h1(W5) | h1 | 2/18 | 16,1 % | sim | não | 0,37 |
| W5 | DDDD | DEN | 18/18 | 934.111,7 % | não | não | 2.957,53 |
| W5 | RRRR | MZF;REF | 3/18 | 49,3 % | sim | não | 0,47 |

O mesmo cálculo no braço B está em `out/REGRET.csv`.

## 4. Média e p95 ponderados por mistura (braço A)

| mix | implantação | média ponderada (ms) | p95 ponderado (ms) |
|---|---|---|---|
| W1 | SL h1(W1) | 59,64 | 153,95 |
| W1 | SL h1(W2–W4)=SL-única | 58,01 | 137,14 |
| W1 | DDDD | 127,33 | 291,44 |
| W1 | RRRR | 4.179,53 | 9.904,68 |
| W2 | SL h1(W2–W4)=SL-única | 45,21 | 106,82 |
| W2 | DDDR | 96,71 | 221,87 |
| W2 | RRRR | 3.251,53 | 7.705,48 |
| W2 | DDDD | 838,33 | 2.006,60 |
| W3 | SL h1(W2–W4)=SL-única | 38,64 | 91,46 |
| W3 | DDRR | 85,17 | 201,68 |
| W3 | RRRR | 2.779,89 | 6.591,20 |
| W3 | DDDD | 4.962,42 | 11.938,80 |
| W4 | SL h1(W2–W4)=SL-única | 9,93 | 23,36 |
| W4 | DRRR | 21,71 | 49,95 |
| W4 | RRRR | 698,30 | 1.654,51 |
| W4 | DDDD | 4.899,47 | 11.794,26 |
| W5 | SL h1(W5) | 0,37 | 0,61 |
| W5 | SL h1(W2–W4)=SL-única | 0,32 | 0,59 |
| W5 | RRRR | 0,47 | 1,32 |
| W5 | DDDD | 2.957,53 | 7.120,29 |

## 5. Reprodução de Mozaffari (braço R: 4.1.1, RF1, protocolo deles, nosso cliente simétrico)

**Critério,** declarado neste Step e aplicado a todas as linhas:
- REPRODUCED: |razão − 1| ≤ 0,25;
- PARTIAL: razão em [1/3; 3] ou, só na Fig. 7b, a ordenação Our/Ref/Den da mistura reproduzida;
- NOT_REPRODUCED: o resto;
- NOT_MEASURED: UIS, SF > 1 ou valores não transcritíveis.

| item | REPRODUCED | PARTIAL | NOT_REPRODUCED | NOT_MEASURED | NOT_APPLICABLE |
|---|---|---|---|---|---|
| Fig. 12 | 0 | 0 | 0 | 30 | 0 |
| Fig. 7b | 3 | 12 | 0 | 0 | 0 |
| Fig. 8b | 5 | 0 | 31 | 0 | 6 |
| Table III | 0 | 0 | 0 | 4 | 0 |
| Table IV | 0 | 4 | 1 | 10 | 0 |

### Fig. 7b (s por 100 operações, média de 10 execuções), com a coluna SchemaLens

| mix | Our (artigo) | Ref (artigo) | Den (artigo) | MZF(Wi) reprod. | REF reprod. | DEN reprod. | SchemaLens h1(Wi) | SL-única |
|---|---|---|---|---|---|---|---|---|
| W1 | 7,65 | 6.752,03 | 7,65 | 7,02 | 142,19 | 7,02 | 4,40 | 4,49 |
| W2 | 8,20 | 5.341,22 | 1.596,25 | 6,95 | 139,35 | 54,25 | 4,37 | 4,37 |
| W3 | 8,55 | 3.606,53 | 3.971,97 | 5,31 | 103,55 | 320,53 | 3,32 | 3,32 |
| W4 | 8,67 | 1.503,07 | 5.899,99 | 1,33 | 27,63 | 302,90 | 0,87 | 0,87 |
| W5 | 2,25 | 2,25 | 6.912,15 | 0,02 | 0,02 | 188,99 | 0,03 | 0,03 |

### Fig. 8b (s por operação)

| cenário | abordagem | artigo | reproduzido | razão | veredito |
|---|---|---|---|---|---|
| Q1 on schema of W1 | Our | 0,45 | 0,346 | 0,770 | REPRODUCED |
| Q1 on schema of W2 | Our | 0,45 | 0,442 | 0,983 | REPRODUCED |
| Q1 on schema of W3 | Our | 0,45 | 0,391 | 0,869 | REPRODUCED |
| Q1 on schema of W4 | Our | 0,45 | 0,378 | 0,840 | REPRODUCED |
| Q1 on schema of W5 | Our | NOT_IN_WORKLOAD | — | — | NOT_APPLICABLE |
| Q1 | Ref | 375,32 | 8,784 | 0,023 | NOT_REPRODUCED |
| Q1 | Den | 0,45 | 0,391 | 0,868 | REPRODUCED |
| Q2 on schema of W1 | Our | 0,02 | 0,001 | 0,051 | NOT_REPRODUCED |
| Q2 on schema of W2 | Our | 0,02 | 0,001 | 0,031 | NOT_REPRODUCED |
| Q2 on schema of W3 | Our | 0,02 | 0,001 | 0,027 | NOT_REPRODUCED |
| Q2 on schema of W4 | Our | 0,15 | 0,001 | 0,009 | NOT_REPRODUCED |
| Q2 on schema of W5 | Our | NOT_IN_WORKLOAD | — | — | NOT_APPLICABLE |
| Q2 | Ref | 0,15 | 0,017 | 0,116 | NOT_REPRODUCED |
| Q2 | Den | 0,02 | 0,001 | 0,041 | NOT_REPRODUCED |
| Q3 on schema of W1 | Our | 0,02 | 0,001 | 0,038 | NOT_REPRODUCED |
| Q3 on schema of W2 | Our | 0,02 | 0,001 | 0,031 | NOT_REPRODUCED |
| Q3 on schema of W3 | Our | 0,12 | 0,001 | 0,009 | NOT_REPRODUCED |
| Q3 on schema of W4 | Our | 0,12 | 0,001 | 0,006 | NOT_REPRODUCED |
| Q3 on schema of W5 | Our | NOT_IN_WORKLOAD | — | — | NOT_APPLICABLE |
| Q3 | Ref | 0,12 | 0,017 | 0,145 | NOT_REPRODUCED |
| Q3 | Den | 0,02 | 0,001 | 0,035 | NOT_REPRODUCED |
| Q4 on schema of W1 | Our | 0,02 | 0,001 | 0,040 | NOT_REPRODUCED |
| Q4 on schema of W2 | Our | 0,13 | 0,001 | 0,009 | NOT_REPRODUCED |
| Q4 on schema of W3 | Our | 0,13 | 0,001 | 0,009 | NOT_REPRODUCED |
| Q4 on schema of W4 | Our | 0,13 | 0,001 | 0,005 | NOT_REPRODUCED |
| Q4 on schema of W5 | Our | NOT_IN_WORKLOAD | — | — | NOT_APPLICABLE |
| Q4 | Ref | 0,13 | 0,025 | 0,194 | NOT_REPRODUCED |
| Q4 | Den | 0,02 | 0,001 | 0,037 | NOT_REPRODUCED |
| U1 on schema of W1 | Our | NOT_IN_WORKLOAD | — | — | NOT_APPLICABLE |
| U1 on schema of W2 | Our | 0,12 | 0,002 | 0,018 | NOT_REPRODUCED |
| U1 on schema of W3 | Our | 0,12 | 0,002 | 0,014 | NOT_REPRODUCED |
| U1 on schema of W4 | Our | 0,07 | 0,001 | 0,014 | NOT_REPRODUCED |
| U1 on schema of W5 | Our | 0,03 | 0,000 | 0,008 | NOT_REPRODUCED |
| U1 | Ref | 0,03 | 0,000 | 0,015 | NOT_REPRODUCED |
| U1 | Den | 0,14 | 0,002 | 0,013 | NOT_REPRODUCED |
| U2 on schema of W1 | Our | NOT_IN_WORKLOAD | — | — | NOT_APPLICABLE |
| U2 on schema of W2 | Our | 0,08 | 0,002 | 0,025 | NOT_REPRODUCED |
| U2 on schema of W3 | Our | 0,03 | 0,000 | 0,013 | NOT_REPRODUCED |
| U2 on schema of W4 | Our | 0,03 | 0,000 | 0,009 | NOT_REPRODUCED |
| U2 on schema of W5 | Our | 0,03 | 0,000 | 0,007 | NOT_REPRODUCED |
| U2 | Ref | 0,03 | 0,000 | 0,015 | NOT_REPRODUCED |
| U2 | Den | 392,62 | 9,407 | 0,024 | NOT_REPRODUCED |

**Diagnóstico:**
- **Desvio sistemático, não aleatório:** as **magnitudes** da Fig. 7b/8b para Ref (Q1, junção de ~37,8 mil leituras pontuais) e
  Den (U2, ~37,7 mil atualizações) ficam **~40–50× menores** aqui. Implica ~0,25 ms por requisição contra ~10 ms no ambiente deles.
- **Piso por operação:** as operações pequenas deles têm um piso de 20–150 ms, ausente aqui (statements preparados e sessão quente,
  contra strings montadas por chamada).
- **O que coincide:** Q1 Den (~0,45 s) é a única medida que bate dos dois lados, e Our W1/W2 coincidem no total.
- **Ordenação:** a ordem Our < {Ref, Den} de cada mistura é **reproduzida em todas as 5 misturas**.
- **Escolha do modelo:** a escolha MZF(Wi) pelo modelo de custo (DDDD, DDDR, DDRR, DRRR, RRRR) **é reproduzida exatamente** (Step 05).
- **Consequência (§0.4):** a comparação principal fica marcada **CONDITIONAL_ON_REPRODUCTION**. Valem os resultados relativos, não
  as magnitudes absolutas do artigo.

## 6. Escolha do modelo de custo × medição (τ de Kendall, braço A)

| mix | τ Kendall (custo Def. 5 × latência medida, 16 cfg.) | escolha deles | rank medido da escolha | melhor medido |
|---|---|---|---|---|
| W1 | 0,533 | DDDD | 6/16 | DDDR |
| W2 | 0,767 | DDDR | 1/16 | DDDR |
| W3 | 0,767 | DDRR | 3/16 | DRRR |
| W4 | 0,817 | DRRR | 1/16 | DRRR |
| W5 | 0,733 | RRRR | 1/16 | RRRR |

**τ de t(h) × medido:** não avaliável. |H| = 1 em todas as variantes, então há um único ponto por variante.

## 7. Pareto (leitura, escrita, armazenamento por réplica), braço A

| mix | implantação | papel | leitura (ms) | escrita (ms) | armaz. (MB/réplica) | Pareto |
|---|---|---|---|---|---|---|
| W1 | SL h1(W1) | h1 | 59,64 | 0,00 | 187,2 | não |
| W1 | SL h1(W2–W4)=SL-única | SL_unica | 58,01 | 0,00 | 185,6 | sim |
| W1 | DDDD | MZF;DEN | 127,33 | 0,00 | 145,9 | não |
| W1 | RRRR | REF | 4.179,53 | 0,00 | 71,9 | não |
| W2 | SL h1(W2–W4)=SL-única | h1;SL_unica | 45,15 | 0,06 | 185,6 | sim |
| W2 | DDDD | DEN | 99,05 | 739,28 | 145,9 | não |
| W2 | DDDR | MZF | 96,27 | 0,44 | 131,7 | sim |
| W2 | RRRR | REF | 3.251,44 | 0,09 | 71,9 | sim |
| W3 | SL h1(W2–W4)=SL-única | h1;SL_unica | 38,50 | 0,14 | 185,6 | sim |
| W3 | DDDD | DEN | 84,79 | 4.877,63 | 145,9 | não |
| W3 | DDRR | MZF | 84,61 | 0,56 | 132,9 | não |
| W3 | RRRR | REF | 2.779,65 | 0,24 | 71,9 | sim |
| W4 | SL h1(W2–W4)=SL-única | h1;SL_unica | 9,69 | 0,24 | 185,6 | sim |
| W4 | DDDD | DEN | 21,24 | 4.878,23 | 145,9 | não |
| W4 | DRRR | MZF | 20,78 | 0,93 | 132,9 | sim |
| W4 | RRRR | REF | 697,92 | 0,38 | 71,9 | sim |
| W5 | SL h1(W2–W4)=SL-única | SL_unica | 0,00 | 0,32 | 185,6 | sim |
| W5 | SL h1(W5) | h1 | 0,00 | 0,37 | 164,2 | sim |
| W5 | DDDD | DEN | 0,00 | 2.957,53 | 145,9 | não |
| W5 | RRRR | MZF;REF | 0,00 | 0,47 | 71,9 | sim |

## 8. Robustez (protocolo Mozaffari, s por 100 operações; braço R)

| esquema | 0 % | 10 % | 20 % | 30 % | 40 % | 50 % | 60 % | 70 % | 80 % | 90 % | 100 % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| MZF(W1) | 205,99 | 172,43 | 153,00 | 119,97 | 116,09 | 100,99 | 75,07 | 69,23 | 46,62 | 23,65 | 8,69 |
| MZF(W2) | 0,17 | 1,07 | 1,66 | 2,31 | 3,18 | 4,04 | 5,76 | 6,66 | 7,23 | 6,60 | 8,83 |
| MZF(W3) | 0,14 | 1,02 | 1,65 | 2,27 | 3,18 | 4,18 | 5,65 | 6,62 | 7,19 | 6,69 | 8,87 |
| MZF(W4) | 0,10 | 1,05 | 1,60 | 2,29 | 3,22 | 4,08 | 5,75 | 6,52 | 7,20 | 6,78 | 8,68 |
| MZF(W5) | 0,03 | 19,76 | 31,25 | 44,60 | 61,25 | 78,29 | 112,65 | 128,95 | 142,80 | 131,15 | 174,85 |
| SL-mix W1 | n/m | n/m | n/m | n/m | n/m | n/m | n/m | n/m | n/m | n/m | 5,60 |
| SL-mix W5 | 0,02 | n/m | n/m | n/m | n/m | n/m | n/m | n/m | n/m | n/m | n/m |
| SL-unica (= h1 W2-W4) | 0,03 | 0,65 | 1,03 | 1,46 | 2,03 | 2,55 | 3,62 | 4,11 | 4,61 | 4,30 | 5,69 |

**Afirmações qualitativas do artigo** (`out/ROBUSTNESS_CLAIMS.json`):
- **Fig. 9a/9b:** tendências reproduzidas. MZF(W1) cai com a fração de leituras; MZF(W5) sobe.
- **Fig. 10, "o esquema de W3 é o mais robusto":** **não distinguível**. DDDR, DDRR e DRRR ficam a ≤ 3 % um do outro em todas as
  proporções.
- **SL-única:** é mais rápido ou igual a todos os MZF(Wi) em todas as proporções (pior caso 5,69 s, contra 8,87 s de MZF(W3)).
- **SL-mix:** W1 só a 100 % de leituras, W5 só a 0 % (`NOT_MAINTAINABLE` fora disso).

## 9. Armazenamento

| mix | implantação | Tabela IV (MB) | forma (a), RF1 (MB) | forma (b), RF1 (MB) | forma (b), braço A por réplica (MB) |
|---|---|---|---|---|---|
| W1 | MZF(W1) | 364 | 147,1 | 147,1 | 145,9 |
| W1 | SL h1(W1) | — | 141,2 | 185,7 | 187,2 |
| W2 | MZF(W2) | 343 | 131,7 | 131,7 | 131,7 |
| W2 | SL h1(W2) | — | 141,6 | 186,1 | 185,6 |
| W3 | MZF(W3) | 310 | 133,0 | 133,0 | 132,9 |
| W3 | SL h1(W3) | — | 141,6 | 186,1 | 185,6 |
| W4 | MZF(W4) | 267 | 132,9 | 132,9 | 132,9 |
| W4 | SL h1(W4) | — | 141,6 | 186,1 | 185,6 |
| W5 | MZF(W5) | 232 | 71,9 | 71,9 | 71,9 |
| W5 | SL h1(W5) | — | 120,0 | 164,4 | 164,2 |

- **Forma (a):** só as tabelas da implantação, sem o arquivo de retenção C0. **Forma (b):** todas as tabelas, que é a forma
  comparável à Tabela IV.
- **Método da Tabela IV:** não descrito no artigo. Aqui o valor é o de bytes vivos das SSTables (`nodetool tablestats`, LZ4).
- **Tendência:** a queda monotônica W1 → W5 de MZF(Wi) é reproduzida. A magnitude não é.
- **SchemaLens:** guarda **mais** que MZF(Wi), porque o arquivo de retenção (EMENDA-B) inclui `titles` e `employees` completos. Na
  forma (a), fica próximo de MZF(Wi) em W1–W4 (141 MB contra 132–147 MB); em W5 fica acima (120 MB contra 72 MB).

## 10. Ablação C6-R (SF1, braço A; fora do critério H1)

| mix | implantação | rank (4) | regret | M (ms) |
|---|---|---|---|---|
| W1 | SL 0042ba907d | 3 | 5,1 % | 68,30 |
| W1 | SL 40c81f7198 | 1 | 0,0 % | 64,97 |
| W1 | SL h1(W2–W4)=SL-única | 4 | 5,3 % | 68,41 |
| W1 | SL 9da8d09b4b | 2 | 3,4 % | 67,16 |
| W2 | SL 0042ba907d | 4 | 1.338,7 % | 728,79 |
| W2 | SL 40c81f7198 | 1 | 0,0 % | 50,66 |
| W2 | SL h1(W2–W4)=SL-única | 2 | 5,2 % | 53,29 |
| W2 | SL 9da8d09b4b | 3 | 1.281,0 % | 699,55 |
| W3 | SL 0042ba907d | 4 | 10.204,7 % | 4.503,87 |
| W3 | SL 40c81f7198 | 1 | 0,0 % | 43,71 |
| W3 | SL h1(W2–W4)=SL-única | 2 | 4,1 % | 45,52 |
| W3 | SL 9da8d09b4b | 3 | 9.775,4 % | 4.316,22 |
| W4 | SL 0042ba907d | 4 | 38.904,7 % | 4.470,17 |
| W4 | SL 40c81f7198 | 1 | 0,0 % | 11,46 |
| W4 | SL h1(W2–W4)=SL-única | 2 | 1,6 % | 11,64 |
| W4 | SL 9da8d09b4b | 3 | 37.271,7 % | 4.283,01 |
| W5 | SL 0042ba907d | 4 | 1.003.713,2 % | 2.702,62 |
| W5 | SL 40c81f7198 | 2 | 86,9 % | 0,50 |
| W5 | SL h1(W2–W4)=SL-única | 1 | 0,0 % | 0,27 |
| W5 | SL 9da8d09b4b | 3 | 961.628,1 % | 2.589,31 |

- **C6-R em Q3 (`40c81f7198`):** cópia completa de `dept_name` mantida pelo índice reverso de `manages`. Fica marginalmente à frente
  de h1 em W1–W4 (dentro do piso A/A).
- **C6-R em Q4 (`0042ba907d`, `9da8d09b4b`):** herdam o custo de U2 da desnormalização de Mozaffari (~37,7 mil atualizações, ~13 s),
  com regret de 13× a 10⁴× nas misturas com U2.
- **Leitura:** sem C6-R, o espaço do SchemaLens não contém essas implantações. A ablação mostra que excluí-las não custou nada
  relevante ao h1.

## 11. Controle de versão (B = 4.1.1 × A = 4.1.12, mesma configuração RF3)

| mix | n implantações | mediana B/A | mín | máx | τ Kendall A×B (16 cfg.) |
|---|---|---|---|---|---|
| W1 | 25 | 0,959 | 0,915 | 1,093 | 0,617 |
| W2 | 23 | 0,960 | 0,881 | 1,070 | 0,733 |
| W3 | 23 | 0,964 | 0,873 | 1,067 | 0,817 |
| W4 | 23 | 0,963 | 0,872 | 1,067 | 0,800 |
| W5 | 25 | 0,956 | 0,708 | 1,648 | 0,767 |

## 12. Mecanismos

| bloco | implantação | op | média (ms) | p50 (ms) | p95 (ms) | linhas | requisições CQL |
|---|---|---|---|---|---|---|---|
| A_SF1 | RRRR | Q1 | 23.035,60 | 13.354,10 | 54.676,24 | 37.750 | 37.751,3 |
| A_SF1 | DDDD | Q1 | 704,70 | 400,11 | 1.614,79 | 36.845 | 1,0 |
| A_SF1 | SL h1(W2–W4)=SL-única | Q1 | 317,86 | 191,64 | 755,11 | 36.845 | 1,0 |
| A_SF1 | DDDD | U2 | 14.779,68 | 8.363,02 | 35.588,18 | — | 37.756,0 |
| A_SF1 | RRRR | U2 | 0,49 | 0,25 | 2,04 | — | 1,0 |
| A_SF1 | SL h1(W2–W4)=SL-única | U2 | 0,25 | 0,19 | 0,59 | — | 1,0 |
| C6R_SF1 | SL 9da8d09b4b | U2 | 12.943,86 | 7.233,03 | 31.741,03 | — | 37.756,0 |
| A_SF1 | DDDD | U1 | 1,99 | 1,79 | 3,31 | — | 3,3 |
| A_SF1 | SL h1(W2–W4)=SL-única | U1 | 0,33 | 0,25 | 0,59 | — | 1,0 |
| A_SF1 | RRRR | Q4 | 50,10 | 56,88 | 85,35 | 1 | 2,1 |
| A_SF1 | SL h1(W2–W4)=SL-única | Q4 | 1,23 | 1,34 | 2,09 | 1 | 2,1 |

**Q1, junção na aplicação (REF):** ~37,8 mil requisições serializadas, com mediana de 13 s e p95 de 55 s.

**Q1 por uma única leitura de partição:**
- SchemaLens h1: 0,32 s;
- DEN/MZF: 0,70 s, para o **mesmo** número de linhas.

As linhas da cópia de Mozaffari carregam os conjuntos `salaries`/`titles` (~9,5 salários por empregado); a cópia do SchemaLens só
projeta os atributos lidos. É esse fator ~2× que explica a razão h1/MZF ≈ 0,46 em W1–W4, porque Q1 domina a métrica.

**U2:** propaga para ~37,7 mil linhas sempre que a cópia `works` é desnormalizada (DEN; C6-R em Q4).

**Q4 por referência:** ~50 ms contra 1,2 ms no SchemaLens, com o mesmo número de requisições. Cada leitura pontual em `Departments`
lê uma linha que contém o conjunto `works_emp_no` (até ~85 mil elementos).

## Testes

`tests/test_step07.py`.
