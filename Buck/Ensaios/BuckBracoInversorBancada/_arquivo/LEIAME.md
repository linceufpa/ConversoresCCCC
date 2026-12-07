# _arquivo

Material antigo/redundante tirado da raiz em 2026-11-25. Nada aqui é usado pelos scripts ou `.qmd`.

- `firmware_v0/` — primeira versão do firmware de identificação (PRBS 25/35 % em torno de 30 %),
  anterior à pasta `Firmware/`. Era o `main.c`/`Perifericos_setup.*` soltos na raiz.
- `zips/`
  - `FirmwareBuck.zip` e `FirmwareBuck_v2_medicao.zip` — **idênticos** (mesmo MD5); firmware v2. Pode apagar um.
  - `FirmwareBuck_v3_calibrado.zip` — idêntico à pasta `../Firmware/` atual.
  - `FirmwareBuck_PI.zip`, `FirmwareBuck_RST.zip` — idênticos a `../Firmware_PI/` e `../Firmware_RST/`.
  - Ou seja: só o v2 não existe em outro lugar. Os demais podem ser apagados (ou regerados com `zip -r`).
