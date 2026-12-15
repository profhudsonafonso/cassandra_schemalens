# Especificações da campanha S2/S3 com quatro máquinas (Steps 10–13)

Os documentos desta pasta definem a metodologia dos Steps 10 a 13: deadline lógico, subconjunto ou universo completo,
regras R1–R10, desvios D1–D17, paradas, transferência entre máquinas e cronograma.

Foram escritos **antes** das medições e entregues aos agentes de cada máquina. Os parâmetros que valeram de fato estão
congelados nos arquivos `PROTOCOL_*_FREEZE.json` de cada step, e os desvios declarados depois (D18, D19) estão nos
`PROTOCOL_DEVIATIONS.md` de cada pasta.

| Arquivo | Data | Usado em | Conteúdo |
|---|---|---|---|
| `SchemaLens_novo_protocolo_TPCx_TSBS.md` | 2026-12-04 | Steps 10 e 12 | especificação do protocolo com deadline lógico para TPCx e TSBS em S2/S3 (base das versões DL) |
| `prompts_escalas_S2_S3_v5.md` | 2026-12-04 | Step 10 (primeira versão) | divisão do trabalho entre A–D, transferências por SSH, prompts por máquina |
| `prompts_escalas_S2_S3_v6.md` | 2026-12-05 | Step 10 (versão usada) | v5 + Seção 6b (painel de estado); as Seções 4, 6 e 6b continuam valendo no Step 12 |
| `prompts_universo_completo_v7.md` | 2026-12-05 | Step 12 | universo completo do TPCx e do TSBS em S2/S3, regras R1–R10, pré-carga do S3, consolidação (tem precedência sobre a v6) |

Não está aqui o prompt do **Step 12-E** (transferência do TSBS S2 de A para D, protocolo TSBS-DL-1.2, consolidação do
Step 13 em D). Ele foi usado na máquina D; o que ele decidiu está em `../step12_tsbs_S2_full_hostD/PROTOCOL_DEVIATIONS.md`
(D19) e `../step13_final_full_universe/STEP13_FINAL_REPORT.md`.

## Anonimização

Estas são cópias dos originais, que ficaram fora do Git. Só foram trocados dados de infraestrutura; nenhuma regra ou
número mudou.

| Original | Substituído por |
|---|---|
| IPs das máquinas A, B, C e D | `<IP_A>`, `<IP_B>`, `<IP_C>`, `<IP_D>` |
| usuário da máquina B | `<usuario_B>` |
| usuário das máquinas A, C e D | `<usuario>` |
| `/home/<nome>` | `/home/<usuario>` ou `/home/<usuario_B>` |

SHA-256 dos originais (para conferência por quem os tiver) e das cópias:

| Arquivo | Original | Cópia | Linhas alteradas |
|---|---|---|---:|
| `SchemaLens_novo_protocolo_TPCx_TSBS.md` | `fc0dee59258f40f034a79be1d79276a61e0e7dc599bea814ae4d6a38d4526ff1` | idêntica | 0 |
| `prompts_escalas_S2_S3_v5.md` | `d51c9524f4c4aaf64c08fa7258ac2c229cbf0bdbf268d3df30c4e0e438acca09` | `f4314d3909e35106dc86d0c0545b5e604c8fbd88db4b59fd40d0756c707b8393` | 30 |
| `prompts_escalas_S2_S3_v6.md` | `1e63a4b94a6f58a858b06ab2f94a2e34b6ae557c4d70427658f742173681cce0` | `b07dbf8ac4ec3e4b61f8e625d5acf212b49a5ba7e513c889dbab590064d68df3` | 34 |
| `prompts_universo_completo_v7.md` | `605b64ecfbd43056b4cd71a1dfe5f0e934d5e48b9c936eb57022a80a67a11d17` | `e9b59133c54e8a5658c9cecee9df7df53300fdc5f50d4e0aa846191db3685977` | 12 |

Os prompts citam caminhos e comandos de máquina (`ssh`, `docker`, `systemctl`). Eles documentam como a campanha foi
conduzida; para reproduzir, adapte os marcadores ao seu ambiente.
