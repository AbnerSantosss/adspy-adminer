# Pacote E — visão "Escalando agora" na tela de nichos sensíveis

Leia antes: `registro/pacotes-v7/00-regras-comuns.md`.

## Objetivo
Nova visão dentro de `/sensiveis`: por país (EUA e França primeiro), quais nichos estão mais quentes e quais ofertas têm mais chance de modelar e vender rápido. O usuário é leigo: texto simples.

## Contrato da API (pronto; leia)
`app/backend/adspy/schemas/sensitive_hot.py` — copie os tipos para TypeScript (datas chegam como string ISO). `ProductRef`/`PageRef`/`OfferLanding` já têm equivalentes em `src/lib/types.ts` (grep e importe).
- `GET /sensitive/hot/overview?country=US` → `HotOverview`
- `GET /sensitive/hot/offers?country=US&niche=&funnel=&speed=rapido|medio|dificil&min_active_ads=&max_days=&hide_do_not_model=true&q=&sort=nota|crescimento|novos|ativos|recentes&page=&page_size=` → `HotOfferList`
O backend está sendo escrito em paralelo: programe contra o contrato.

## Arquivos de saída (só estes; em `app/frontend/src`)
- `lib/sensitiveHot.ts` — tipos, chamadas (`getHotOverview`, `getHotOffers`) e rótulos.
- `hooks/useSensitiveHot.ts` — hooks react-query.
- `components/sensitive/Escalando.tsx` — `export function Escalando()`, sem props: guarda o próprio estado na URL com chaves próprias (`pais`, `hn` para nicho, `hv` velocidade, `ho` ordenação, `hp` página, `hq` busca), sem apagar os outros parâmetros da URL (a página usa `visao=...`).
- `components/sensitive/escalando/*.tsx` — subcomponentes, se precisar.
NÃO edite `pages/Sensitive.tsx`, `lib/sensitive.ts`, `lib/api.ts`, `lib/types.ts`: a sessão principal liga a aba.

## Referências (leia só o trecho necessário)
- `src/lib/api.ts`: `api<T>()` e `qs()` (primeiras ~80 linhas e o trecho de `getSensitiveOffers`).
- `src/hooks/useSensitive.ts`: padrão dos hooks.
- `src/components/sensitive/OfertasSensiveis.tsx`: modelo de cartão de oferta, paginação, esqueleto, vazio e erro; reaproveite os componentes que ele importa (`Comuns`, `SensitiveBits`, `CountryTags`, `CreativeThumb`, `Pagination`, `EmptyState`, `Button`, `formatNumber`, `formatPrice`, `formatRelative`).
- `src/lib/sensitive.ts`: `rotuloNicho`, `rotuloDaFaceta` e como o "foco" (`product_id`, `landing_page_id`, `page_id`) e os países vão para a URL (grep por `FocoSensivel`, `lerFiltros` e a função que escreve os filtros), para o botão "Ver criativos" levar à visão `criativos` já filtrada pela oferta E pelo país.

## Tela
1. Seletor de país em destaque: de `overview.countries`, EUA e França sempre primeiro (mesmo com zero), depois Brasil, depois por tamanho; com contagem de ofertas. Um país por vez, na URL (`?pais=US`). Nunca "todos" — regra do usuário.
2. Faixa "Nichos mais quentes em <país>": cartões pequenos ou linhas com nome do nicho, barra de calor (`heat`), ofertas, anúncios ativos, criativos novos em 7 dias e crescimento. Clicar num nicho filtra a lista de baixo (clicar de novo tira).
3. Lista "Ofertas para modelar e vender rápido": filtros de velocidade (Rápido / Médio / Difícil), ordenação, busca, chave "Esconder não modelar" (ligada por padrão). Cartão: miniatura, título, domínio, selo de velocidade com a nota, nicho, anúncios ativos, criativos, anunciantes, novos em 7 dias, crescimento em 7 dias (e variação em 72 h), dias no ar, funil, checkout, VSL, preço em R$, conceitos/ganchos como etiquetas, `reasons` (tom positivo) e `warnings` (tom de alerta), outros países onde roda (`countries`). Ações: "Ver criativos" e "Abrir página de venda" (nova aba).
4. Estados: carregando (esqueleto), erro, vazio ("Ainda não há oferta sensível coletada em <país>"). Responsivo, claro e escuro com os tokens/classes dos componentes vizinhos; nada de cor fixa nova.

## Conferir
`npx tsc --noEmit -p tsconfig.app.json` sem erro nos seus arquivos e `npx eslint` nos seus arquivos sem erro. (Erro em arquivo de outro agente: ignore e diga na entrega.)
