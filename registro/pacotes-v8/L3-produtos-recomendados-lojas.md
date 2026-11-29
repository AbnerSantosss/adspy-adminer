# Pacote L3 — Produtos quentes, Recomendados e Lojas vencedoras

Leia antes: `registro/pacotes-v8/L0-layout-comum.md`.

## Arquivos de saída (só estes; em `app/frontend/src/pages`)
- `Products.tsx` (188 linhas)
- `Recommended.tsx` (580 linhas)
- `Stores.tsx` (343 linhas)

## O que fazer
- Em cada tela, o bloco de busca e filtros → `Secao tom="filtros"` (substitui o cartão que hoje envolve os filtros; sem caixa dentro de caixa). Aviso solto no topo (ex.: "Sem coleta deste produto de cerca de 7 dias atrás...") continua como está.
- A linha "N produtos encontrados" + "Ordenar por" e a grade de cartões → uma `Secao` só: a contagem vai em `contagem`, a ordenação em `acao`, a paginação no fim da seção.
  - Produtos quentes: `tom="quente"`, título "Mais quentes agora" (ícone de fogo).
  - Recomendados: `tom="positivo"`, título "Recomendados para modelar"; os contadores de veredito (para modelar, validar antes, não recomendados) ficam numa linha logo abaixo do cabeçalho; "Nichos prioritários" e "Pronto para o Brasil" continuam nos filtros.
  - Lojas vencedoras: `tom="destaque"`, título "Lojas que mais vendem agora" (ajuste ao que a tela mostra de fato).
- Se a tela tiver mais de um grupo de cartões (ex.: destaques e depois o resto), cada grupo é uma seção de tom diferente.
