# Fichas exportadas

Aqui caem as fichas em Markdown dos criativos que você exporta no app (botão "Exportar ficha" no dossiê
ou exportação de uma coleção). Cada produto vira uma subpasta, com a ficha `.md` e a mídia copiada ao lado.
O resumo diário sem e-mail também é gravado aqui (`resumo-AAAA-MM-DD.html`).

- Esta pasta faz parte do cofre do Obsidian (a raiz do projeto), então as fichas aparecem direto nele.
- Fica fora de `wiki/` de propósito: a wiki tem índice e lint próprios.
- O app grava aqui pelo Docker: `app/docker-compose.yml` monta `../fichas` como `/fichas` e define `EXPORT_DIR=/fichas`.
- Só este README vai para o Git; as fichas são dados seus (como `app/data/`).
