# Step 12: TSBS S2 na máquina A (campanha interrompida; nenhum dado entra em métrica)

Esta pasta guarda a campanha TSBS S2 (TSBS-DL-1.1 e 1.1a) que começou na máquina A. As quedas de energia em A
interromperam a campanha várias vezes (`runs/S2_full/INTERRUPTIONS.json`). Pela decisão D19, a campanha S2 inteira foi
refeita na máquina D, em `../step12_tsbs_S2_full_hostD/` (TSBS-DL-1.2).

**Nenhum número desta pasta entra em métrica, tabela ou relatório.** Ela está versionada para auditoria:
- os freezes de protocolo `PROTOCOL_TSBS_DL_1_1*_FREEZE.json`, que deram base ao TSBS-DL-1.2;
- o código e o oráculo S2, `oracle_S2/EXPECTED.json.gz`, idêntico ao usado em D;
- os logs e o monitor das tentativas.

As respostas brutas (`runs/**/responses/*.pkl.gz`) e o tar de pré-carga S3 (`outbox/*.tar`) ficaram fora do Git. O
SHA-256 de cada um está em `../RAW_EXCLUDED_FROM_GIT_step08d_13.sha256`.

Esta pasta foi copiada de A para D (fase E0 do Step 12-E), com os hashes conferidos em
`../step13_final_full_universe/manifests/`. A cópia em A não foi alterada.
