# Desvios do protocolo — relatório final do TSBS (Step 12)

Este relatório não mede nada: ele junta S2 (máquina D) e S3 (máquina C). Os desvios de cada campanha estão em:

- `../step12_tsbs_S2_full_hostD/PROTOCOL_DEVIATIONS.md` (TSBS-DL-1.2: D1;D2*;D3;D8;D9;D11;D12;D14;D18;D19);
- `../step12_tsbs_S3_full_hostC/PROTOCOL_DEVIATIONS.md` (TSBS-DL-1.1: D1;D2*;D3;D8;D9;D11;D12;D13;D15;D16;D17).

Decisões próprias desta consolidação:

| ID | Decisão | Motivo |
|---|---|---|
| F1 | Relatório final montado em D, não em A | D19: a máquina A está instável (quedas de energia); o prompt do Step 12-E passa a consolidação para D |
| F2 | Pacote de S3 recebido de C direto na INBOX de D | C mandaria para A; A está indisponível |
| F3 | Pareto de S3 na Tabela 6 | entrou primeiro com 2 objetivos, porque os tempos de carga de B faltavam. Em 2026-12-14 B voltou e C recalculou o R10 sem medição nova (S12C-PARETO3-RESOLVED, pacote v2). A Tabela 6 passou a usar 3 objetivos; única mudança: retenção estrita da alinhada em S3, de 0,60 para 0,67. A regra não foi alterada |
| F4 | Crescimento S2→S3 calibrado por r_C/D por coorte (piloto S1 em C e D), e não por C/A | S2 medido em D (freeze 1.2, `S2_S3_growth`) |
| F5 | Top-3 de S0/S1 tirado de `PRESERVATION_AUDIT.csv` (Step 8), coluna `top3_preservation` | a Tabela 1 do Step 11 não traz essa coluna |
| F6 | Retenção de Pareto com tolerância em S0/S1 tirada da tabela `tab:8d-par` do Step 8D (coluna noise-aware) | a Tabela 1 do Step 11 traz só a retenção estrita |
