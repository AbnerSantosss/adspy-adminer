# Pacote L4 — Biblioteca de anúncios, Para modelar, Concorrentes, Coleções e Esteira

Leia antes: `registro/pacotes-v8/L0-layout-comum.md`.

## Arquivos de saída (só estes; em `app/frontend/src/pages`)
- `Creatives.tsx` (274 linhas)
- `Modelable.tsx` (410 linhas)
- `Competitors.tsx` (123 linhas)
- `Collections.tsx` (269 linhas)
- `Pipeline.tsx` (285 linhas)

## O que fazer
- Busca e filtros de cada tela → `Secao tom="filtros"` (sem caixa dentro de caixa; se os filtros são um componente importado que já desenha o próprio cartão, deixe como está e não envolva).
- Grade ou lista principal + contagem + ordenação + paginação → uma `Secao` com título:
  - Biblioteca: `tom="faixa"`, "Anúncios encontrados".
  - Para modelar: `tom="destaque"`, "Prontos para virar roteiro" (ajuste ao que a tela mostra); se houver grupos (por motivo ou por etapa), um tom por grupo.
  - Concorrentes: `tom="faixa"`, "Quem você acompanha"; formulário de adicionar concorrente → `filtros`.
  - Coleções: `tom="faixa"`; criar coleção → `filtros`.
  - Esteira de testes: se a tela for um quadro de colunas, cada coluna ou etapa vira `Secao compacta` com tom pelo sentido (em teste → `faixa`, validado ou vencedor → `positivo`, pausado ou descartado → `aviso` ou `filtros`); se for lista única, uma `faixa`.
