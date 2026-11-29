# Pacote L2 — Nichos sensíveis (Escalando agora, Ofertas) e Produtos digitais

Leia antes: `registro/pacotes-v8/L0-layout-comum.md`.

## Arquivos de saída (só estes; em `app/frontend/src`)
- `components/sensitive/Escalando.tsx`
- `components/sensitive/escalando/SeletorDePais.tsx`
- `components/sensitive/escalando/NichosQuentes.tsx`
- `components/sensitive/OfertasSensiveis.tsx`
- `pages/Digital.tsx`
- `components/digital/FiltrosDigitais.tsx`

NÃO edite `lib/sensitive.ts`, `lib/digital.ts`, `pages/Sensitive.tsx`, `CartaoHot.tsx`, `CartaoDigital.tsx` (os cartões ficam como estão).

## O que fazer
- Escalando agora:
  - "Escolha o país" → `Secao tom="filtros"`.
  - "Nichos mais quentes em <país>" → `tom="quente"` (ícone de fogo; a dica "Clique num nicho..." vira descrição).
  - "Ofertas para modelar e vender rápido" (filtros de velocidade, ordenação, busca e a lista) → `tom="destaque"` com contagem de ofertas; controles no cabeçalho ou numa linha logo abaixo. Paginação dentro da seção da lista.
- OfertasSensiveis: a lista de ofertas dentro de `Secao tom="faixa"` com título e contagem.
- Produtos digitais:
  - seletor de país + abas de origem → `filtros`;
  - filtros (formato, língua, nicho, plataforma, preço) → dentro da mesma seção de filtros ou outra `filtros` compacta;
  - grade de cartões → `tom="destaque"`, título do tipo "Ofertas digitais em <país>", com contagem e ordenação em `acao`, paginação no fim;
  - aviso de classificação: deixe como está se já tiver visual próprio.
- Regra do usuário que continua valendo: país é filtro, um país por vez. Não mude esse comportamento.
