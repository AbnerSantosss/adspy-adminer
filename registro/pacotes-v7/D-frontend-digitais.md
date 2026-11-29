# Pacote D — tela "Produtos digitais"

Leia antes: `registro/pacotes-v7/00-regras-comuns.md`.

## Objetivo
Página nova `/digitais`: mostra, por país, as ofertas digitais e os ângulos que viram ebook, ordenadas pela chance de modelar e vender rápido. O usuário é leigo: texto simples.

## Contrato da API (pronto; leia)
`app/backend/adspy/schemas/digital.py` — copie os tipos para TypeScript (datas chegam como string ISO). `ProductRef`, `PageRef` estão em `app/backend/adspy/schemas/creatives.py` (linhas 12–30) e `OfferLanding`/`FacetValue` em `app/backend/adspy/schemas/sensitive.py`; os equivalentes TS já existem em `src/lib/types.ts` (procure com grep e importe de lá em vez de recriar).
Rotas (o prefixo `/api` já é posto pelo auxiliar `api()`):
- `GET /digital/offers?country=US&origin=&format=&niche=&platform=&lang=&min_ebook_score=&max_price_brl=&q=&sort=modelar|crescimento|recentes|anunciantes|ativos&page=&page_size=` → `DigitalOfferList`
- `GET /digital/facets?country=US` → `DigitalFacets`
- `GET /digital/status` → `DigitalStatus`; `POST /digital/backfill?full=false` → `DigitalBackfillOut`
O backend está sendo escrito em paralelo: você não consegue testar contra ele. Programe contra o contrato.

## Arquivos de saída (só estes; todos em `app/frontend/src`)
- `lib/digital.ts` — tipos, chamadas (`getDigitalOffers`, `getDigitalFacets`, `getDigitalStatus`, `postDigitalBackfill`) e rótulos em português (formatos, origem, velocidade).
- `hooks/useDigital.ts` — hooks react-query.
- `pages/Digital.tsx` — `export default function Digital()`.
- `components/digital/*.tsx` — o que precisar (cartão da oferta, seletor de país, filtros).
NÃO edite `App.tsx`, `Sidebar.tsx`, `lib/api.ts`, `lib/types.ts`: a sessão principal liga a rota e o menu.

## Referências (leia só o trecho necessário)
- `src/lib/api.ts`: auxiliares `api<T>()` e `qs()` (grep por `export` nas primeiras 80 linhas e o trecho de `getSensitiveOffers`).
- `src/hooks/useSensitive.ts`: padrão dos hooks.
- `src/components/sensitive/OfertasSensiveis.tsx`: modelo do cartão de oferta, paginação, esqueleto, estado vazio e erro. Reaproveite os componentes comuns que ele importa (`CountryTags`, `EmptyState`, `Pagination`, `CreativeThumb`, `Button`, `SkeletonSwap`, `formatNumber`, `formatPrice`, `formatRelative`, e os de `components/sensitive/Comuns`).
- `src/pages/Sensitive.tsx`: cabeçalho de página e leitura de filtros pela URL.
- Para nome de país e bandeira, veja como `components/common/CountryTag` faz.

## Tela
1. Cabeçalho: "Produtos digitais" + uma frase explicando ("Ofertas que vendem ebook, guia, receita ou desafio — e ângulos de anúncio que dá para transformar em ebook. Modele o criativo e venda o seu.").
2. Seletor de país em destaque (abas ou botões): vem de `facets.countries`, com EUA e França sempre primeiro (mesmo com zero), depois Brasil, depois os outros por tamanho; mostra a contagem de ofertas. Um país por vez; guardado na URL (`?pais=US`). Nunca "todos".
3. Abas de origem com contagem: "Tudo", "Já é digital" (`digital`) e "Vira ebook" (`angulo`).
4. Filtros: formato (chips), nicho, plataforma, preço máximo em R$, busca, ordenação. Tudo na URL.
5. Grade de cartões: miniatura (`CreativeThumb` com `top_creative_id`/`thumb_url`), título, domínio, selo de velocidade (Rápido / Médio / Difícil) com a nota `model_score`, formato, nicho, preço (original e em R$), plataforma, anúncios ativos, criativos, anunciantes, criativos novos em 7 dias, crescimento, dias no ar, `ebook_idea` em destaque ("Ideia de ebook"), `reasons` (lista curta, tom positivo) e `warnings` (lista curta, tom de alerta), `hook` em itálico. Ações: "Ver anúncios" (link para a biblioteca filtrando pelo produto/página — veja como `OfertasSensiveis` monta o foco e para onde leva; se a oferta for `g:`, link para o anunciante como os outros cartões fazem) e "Abrir página de venda" (nova aba, `landing.final_url`).
6. Estados: carregando (esqueleto), erro, vazio. Se `status.classified === 0` ou `status.running`, mostre um aviso com botão "Classificar agora" (chama o backfill) e o progresso (`pending`).
7. Acessível e responsivo (grade 1/2/3 colunas), modo claro e escuro como o resto do app (use as classes/tokens que os componentes vizinhos usam; nada de cor fixa nova).

## Conferir
`npx tsc --noEmit -p tsconfig.app.json` sem erro nos seus arquivos e `npx eslint` nos seus arquivos sem erro. (Se o tsc acusar erro em arquivo de outro agente, ignore e diga na entrega.)
