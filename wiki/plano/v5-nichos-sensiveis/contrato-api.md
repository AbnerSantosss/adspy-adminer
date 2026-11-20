---
tipo: contrato
data: 2026-10-23
tags: [plano-v5, nichos-sensiveis, api, contrato]
---

# Contrato da API dos nichos sensíveis (N5a → N5b)

Parte de [[plano-v5-nichos-sensiveis]]. Escrito pelo N5a (servidor) para o N5b (tela) ler em
paralelo. Os nomes dos nichos e subnichos vêm de [[dicionario-nichos-sensiveis]]; a classificação
é a de [[entrega-N1]] e [[entrega-N1b]]; a comparação entre países é a de [[entrega-N4]].
Se algo mudar depois desta primeira versão, a mudança entra na seção **Mudanças** no fim, com data
e hora.

## Regras gerais

- Todas as rotas ficam em `/api`. Ex.: `GET /api/sensitive/creatives`.
- Listas na query aceitam as duas formas: `niche=calvicie&niche=emagrecimento` ou
  `niche=calvicie,emagrecimento`.
- Booleanos na query: `true` ou `false`.
- Paginação: `page` (começa em 1) e `page_size`. A resposta de lista tem sempre
  `{items, total, page, page_size}`.
- Erros seguem o padrão do FastAPI: `{"detail": "texto em pt-BR"}` (404, 409, 422). Erro de
  validação de tipo (ex.: `page=abc`) volta 422 com `detail` em lista, como no resto do app.
- Datas: `date` = `"2026-10-23"`; `datetime` = ISO com fuso (`"2026-10-23T09:30:00-03:00"`).
- `T | null` quer dizer que o campo pode vir `null`.

## Filtros comuns (`SensitiveFilters`)

Valem para `GET /sensitive/creatives`, `/sensitive/facets`, `/sensitive/offers`,
`/sensitive/advertisers` e `/sensitive/angles`. Nenhum é obrigatório.

A base é sempre: criativo com linha em `creative_sensitive` **e** (`qualified` ou
`sens_tracked`).

| Parâmetro | Tipo | Padrão | O que faz |
|---|---|---|---|
| `tab` | `desempenho_masculino \| calvicie \| emagrecimento \| outros \| todos` | `todos` | Aba do topo. Um nicho prioritário = esse nicho; `outros` = algum nicho fora dos três prioritários. |
| `market` | `br \| exterior \| tudo` | `tudo` | `br` = roda no Brasil; `exterior` = roda em algum país que não é o Brasil. Criativo `GLOBAL` (país desconhecido) entra nos dois. |
| `countries[]` | código de país (`BR`, `US`, `UK` vira `GB`) | — | Roda em algum dos países. `GLOBAL` sempre entra. |
| `lang[]` | `pt`, `es`, `en`… | — | Idioma do anúncio (`creatives.language`). |
| `niche[]` | chave de nicho | — | Tem algum dos nichos. |
| `subniche[]` | chave de subnicho | — | Tem algum dos subnichos. |
| `status[]` | `sensivel \| duvidoso` | `sensivel` | `duvidoso` só aparece quando pedido. Outro valor → 422. |
| `min_score` | número 0–1 | — | Nota de confiança mínima. |
| `funnel[]` | `telemedicina, whatsapp, cod_form, quiz, advertorial, presell, vsl, infoproduto, loja, lead_form, desconhecido` | — | Tipo de funil. |
| `format[]` | chave da dimensão `formato` (`capsula, gotas, gummy, cha, po_sache, spray, gel_creme, oleo_serum, adesivo, shampoo, caneta_injecao, aparelho, protocolo_programa, telemedicina, procedimento`) | — | Formato do **produto**, não o formato do anúncio. |
| `ingredient[]` | chave de ingrediente | — | |
| `concept[]` | chave de conceito (ângulo/mecanismo) | — | |
| `hook[]` | chave da dimensão `gancho` | — | |
| `offer[]` | chave da dimensão `oferta` | — | |
| `audience[]` | chave da dimensão `publico` | — | |
| `risk[]` | bandeira de risco (`remedio_controlado, glp1, promessa_cura, noticia_falsa, celebridade, deepfake_suspeito, cloaking_suspeito, desvio_pagina, prescricao_online, selo_orgao, autoridade_medica, antes_depois`) | — | Tem alguma das bandeiras. |
| `max_reg_risk` | `baixo \| medio \| alto` | — | Risco regulatório até esse nível (vazio conta como `baixo`). |
| `hide_do_not_model` | bool | configuração `sensitive_classify.hide_do_not_model` (hoje `false`) | Esconde os "não modelar". |
| `obfuscated` | bool | — | `true` = só os que escrevem disfarçado (`v1agra`); `false` = só os que não. |
| `cloaker` | bool | — | Página de venda com suspeita de cloaking. |
| `media_type[]` | `video \| imagem \| carrossel` | — | `video` = VIDEO, MULTI_VIDEOS; `imagem` = IMAGE; `carrossel` = CAROUSEL, MULTI_IMAGES, MULTI_MEDIAS, DCO, DPA. |
| `platform[]` | `facebook, instagram, audience_network, messenger, threads, whatsapp` | — | Sem diferença entre maiúscula e minúscula. |
| `checkout[]` | nome em minúsculo (`hotmart, kiwify, shopify, ...`) | — | Plataforma de checkout **ou** de loja da página de venda. |
| `has_vsl` | bool | — | `true` = tem player de VSL ou funil `vsl`. |
| `activity` | `active \| inactive \| all` | `active` | No ar, fora do ar ou todos. |
| `min_days_active`, `max_days_active` | inteiro | — | Dias no ar. |
| `min_replicas` | inteiro | — | Variações (réplicas) mínimas. |
| `min_active_ads` | inteiro | — | Anúncios ativos mínimos no criativo. |
| `min_page_sens_ads` | inteiro | — | O anunciante tem pelo menos N anúncios sensíveis (`pages.sens_ads`). |
| `growth_min` | número (%) | — | Crescimento em 7 dias mínimo. |
| `growing` | bool | — | Só os "Em alta". |
| `badge[]` | selo do app (`campeao`, `escalando`…) | — | |
| `min_price_brl`, `max_price_brl` | número | — | Preço em R$. |
| `new_since` | `hoje \| 7d \| 30d` | — | Visto pela primeira vez desde (fuso do app). |
| `q` | texto | — | Busca no texto do anúncio (cada palavra precisa aparecer). |
| `page_id`, `product_id`, `landing_page_id` | inteiro (id interno) | — | Aprofundar: criativos de um anunciante, produto ou página de venda. |

## `GET /api/sensitive/creatives`

Query: filtros comuns + `sort` + `page` (1) + `page_size` (40, máx. 100).

`sort`: `score` (padrão) | `recentes` | `dias_ativo` | `variacoes` | `crescimento` | `anunciantes`.

Resposta `SensitiveList`:

```json
{"items": [SensitiveCard], "total": 1234, "page": 1, "page_size": 40}
```

`SensitiveCard` = todos os campos do `CreativeCard` de `/api/creatives` (mesmos nomes e tipos)
**mais**:

| Campo | Tipo | O que é |
|---|---|---|
| `sensitive` | `SensitiveInfo` | Bloco da classificação (abaixo). |
| `page_sens_ads` | `int` | Anúncios sensíveis do anunciante. |
| `page_tracking` | `str` | `none \| watch \| auto` (acompanhamento do anunciante). |

`SensitiveInfo` (o mesmo bloco aparece no dossiê `/api/creatives/{id}`):

| Campo | Tipo | O que é |
|---|---|---|
| `status` | `str` | `sensivel \| duvidoso \| fora` |
| `score` | `float` | Confiança 0–1. |
| `niches` | `list[str]` | Nichos. |
| `subniches` | `list[str]` | Subnichos. |
| `primary_niche` | `str \| null` | Nicho principal. |
| `primary_subniche` | `str \| null` | Subnicho principal. |
| `scores` | `dict[str, float]` | Nota por nicho. |
| `funnel_type` | `str \| null` | Tipo de funil. |
| `formats` | `list[str]` | Formato do produto. |
| `ingredients` | `list[str]` | |
| `concepts` | `list[str]` | Ângulos/mecanismos. |
| `hooks` | `list[str]` | Ganchos. |
| `offer_flags` | `list[str]` | Ofertas. |
| `audience` | `list[str]` | Público. |
| `risk_flags` | `list[RiskFlag]` | Bandeiras com motivo. |
| `reg_risk` | `str \| null` | `baixo \| medio \| alto` |
| `do_not_model` | `bool` | Marcado "não modelar". |
| `do_not_model_reasons` | `list[str]` | Motivos em pt-BR (vazio quando pode modelar). |
| `obfuscated` | `bool` | Escreve disfarçado. |
| `matched` | `list[MatchedTerm]` | Termos que bateram (o "por quê"). |
| `method` | `str` | `regra \| ia \| manual` |
| `user_verdict` | `str \| null` | `certo \| nicho_errado \| nao_sensivel` |
| `lexicon_version` | `int` | Versão do léxico usada. |
| `classified_at` | `datetime \| null` | |
| `has_ocr` | `bool` | Já tem texto lido da imagem. |

`RiskFlag`: `{flag: str, label: str (pt-BR), level: "alto"|"medio"|"baixo", blocks: bool (bandeira
grave, liga o "não modelar"), terms: list[str] (termos que acenderam, pode vir vazio)}`.

`MatchedTerm`: `{term: str, field: str, weight: float, kind: str, dimension: str,
niche: str|null, key: str|null, concept: str|null, via_deobfuscation: bool, flags: list[str]}`.
`field` é onde bateu: `ad`, `link_description`, `page_name`, `page_category`, `ocr`, `landing`,
`domain`, ou `ia` (veio da IA; aí `flags` pode trazer bandeiras sugeridas pela IA).

Exemplo curto:

```json
{"items": [{"id": 77, "creative_key": "…", "display_format": "VIDEO", "countries": ["BR"],
  "...": "demais campos do CreativeCard",
  "page_sens_ads": 14, "page_tracking": "none",
  "sensitive": {"status": "sensivel", "score": 0.91, "niches": ["calvicie"],
    "subniches": ["calvicie_masculina"], "primary_niche": "calvicie",
    "primary_subniche": "calvicie_masculina", "scores": {"calvicie": 0.91},
    "funnel_type": "vsl", "formats": ["capsula"], "ingredients": ["biotina"], "concepts": [],
    "hooks": ["segredo_revelado"], "offer_flags": ["kit"], "audience": ["homem"],
    "risk_flags": [{"flag": "promessa_cura", "label": "promessa de cura", "level": "alto",
      "blocks": true, "terms": ["cura definitiva"]}],
    "reg_risk": "alto", "do_not_model": true, "do_not_model_reasons": ["promessa de cura"],
    "obfuscated": false, "matched": [{"term": "calvície", "field": "ad", "weight": 1.0,
      "kind": "forte", "dimension": "nicho", "niche": "calvicie", "key": "calvicie_masculina",
      "concept": null, "via_deobfuscation": false, "flags": []}],
    "method": "regra", "user_verdict": null, "lexicon_version": 3,
    "classified_at": "2026-10-23T08:00:00-03:00", "has_ocr": false}}],
 "total": 1, "page": 1, "page_size": 40}
```

Erros: 422 em valor fora da lista (`status`, `market`, `tab`, `sort`, `media_type`, `activity`,
`new_since`, `max_reg_risk`).

## `GET /api/sensitive/facets`

Query: os mesmos filtros comuns (sem `sort` e paginação). A contagem de cada grupo ignora o
**próprio** grupo e respeita todos os outros (ex.: com `niche=calvicie`, a contagem de `niche`
mostra quantos teria cada nicho com os demais filtros; a de `funnel` já vem só de calvície).
Cache de 5 minutos por conjunto de filtros; limpo quando o usuário corrige um criativo ou mexe no
léxico.

Resposta `SensitiveFacets`:

```json
{
  "total": 1234,
  "market": {"br": 800, "exterior": 600, "tudo": 1234},
  "tabs": {"desempenho_masculino": 300, "calvicie": 250, "emagrecimento": 500,
           "outros": 400, "todos": 1234},
  "groups": {
    "country": [{"value": "BR", "count": 800}],
    "lang": [], "niche": [], "subniche": [], "status": [], "funnel": [], "format": [],
    "ingredient": [], "concept": [], "hook": [], "offer": [], "audience": [], "risk": [],
    "reg_risk": [], "media_type": [], "platform": [], "checkout": [], "badge": [],
    "new_since": [{"value": "hoje", "count": 3}, {"value": "7d", "count": 40},
                  {"value": "30d", "count": 200}]
  },
  "toggles": {"do_not_model": 12, "obfuscated": 5, "cloaker": 2, "has_vsl": 90, "growing": 30},
  "cached": false,
  "generated_at": "2026-10-23T09:40:00-03:00"
}
```

- `groups.<grupo>` é uma lista `[{value: str, count: int}]` em ordem de contagem (maior primeiro),
  no máximo 200 valores por grupo. Grupo sem dado vem `[]`.
- `market` e `country` ignoram juntos `market` e `countries[]`. `tabs` ignora `tab` e `niche[]`.
- `status` conta só `sensivel` e `duvidoso`.
- `platform` vem em minúsculo; `checkout` junta checkout e loja; `reg_risk` vazio conta como
  `baixo`.
- `toggles.<x>`: quantos dos criativos (com os outros filtros) têm aquilo ligado. Para
  `do_not_model`, ignora `hide_do_not_model`.

## `GET /api/sensitive/offers`

Ofertas: os criativos filtrados agrupados por produto (ou, sem produto, pela página de venda).
Criativo sem produto e sem página de venda não entra.

Query: filtros comuns + `sort` (`criativos` padrão | `anunciantes` | `ativos` | `recentes`) +
`page` (1) + `page_size` (40, máx. 100).

Item `SensitiveOffer`:

| Campo | Tipo | O que é |
|---|---|---|
| `key` | `str` | `p:<product_id>` ou `l:<landing_page_id>`. |
| `product` | `ProductRef \| null` | Mesmo formato do card de criativo. |
| `landing` | `OfferLanding \| null` | `{id, domain, final_url, title, checkout, store_platform, vsl_player, funnel_type, cloaker_suspect}` |
| `creatives` | `int` | Criativos que passam no filtro. |
| `advertisers` | `int` | Anunciantes distintos. |
| `active_ads` | `int` | Soma dos anúncios ativos. |
| `countries` | `list[str]` | Países (sem `GLOBAL`). |
| `niches` | `list[str]` | Nichos que aparecem. |
| `funnel_types` | `list[str]` | Funis que aparecem. |
| `first_seen` | `datetime` | Primeira vez vista. |
| `last_seen` | `datetime` | Última vez vista. |
| `price_brl` | `float \| null` | Preço em R$. |
| `checkout` | `str \| null` | Checkout ou loja. |
| `top_creative_id` | `int` | Criativo de maior nota (para abrir). |
| `thumb_url` | `str \| null` | Miniatura do criativo de maior nota. |
| `do_not_model` | `bool` | Algum criativo da oferta é "não modelar". |

Resposta: `{items: [SensitiveOffer], total, page, page_size}`. Para ver os criativos de uma
oferta: `GET /api/sensitive/creatives?product_id=…` ou `?landing_page_id=…`.

## `GET /api/sensitive/advertisers`

Anunciantes com pelo menos um criativo que passa nos filtros.

Query: filtros comuns + `sort` (`sens_ads` padrão | `criativos` | `ativos` | `recentes`) +
`page` (1) + `page_size` (40, máx. 100).

Item `SensitiveAdvertiser`:

| Campo | Tipo | O que é |
|---|---|---|
| `page` | `PageRef` | `{id, page_id, name, like_count, categories}` |
| `sens_ads` | `int` | Anúncios sensíveis do anunciante (todos). |
| `sens_niches` | `list[str]` | Nichos do anunciante. |
| `creatives` | `int` | Criativos que passam no filtro. |
| `active_ads` | `int` | Soma dos anúncios ativos desses criativos. |
| `countries` | `list[str]` | Países (sem `GLOBAL`). |
| `last_seen` | `datetime` | |
| `tracking` | `str` | `none \| watch \| auto` |
| `sens_promoted_at` | `datetime \| null` | Quando virou "acompanhado" sozinho por ser sensível. |
| `competitor_id` | `int \| null` | Concorrente ligado. |
| `next_collect_at` | `datetime \| null` | Próxima coleta. |
| `top_creative_id` | `int` | |
| `thumb_url` | `str \| null` | |

Resposta: `{items: [SensitiveAdvertiser], total, page, page_size}`.

**Ação "acompanhar"** (rota que já existe, sem rota nova): `PATCH /api/pages/{page.id}` com
`{"tracking": "watch"}` (ou `"none"` para parar). Devolve a página atualizada. Ver os criativos do
anunciante: `GET /api/sensitive/creatives?page_id=…`.

## `GET /api/sensitive/angles`

Ranking de ângulos (conceitos de truque e produto) por nicho, respeitando os filtros comuns
(inclusive `market` e `countries[]`).

Query: filtros comuns + `kinds[]` (padrão `truque,produto`; aceita também `remedio`,
`ingrediente`) + `sort` (`criativos` padrão | `ativos` | `crescimento` | `novos`) + `limit` (50,
máx. 200).

Resposta:

```json
{"items": [{"concept": "cha_bariatrico", "label": "chá bariátrico", "kind": "truque",
  "niche": "emagrecimento", "creatives": 40, "active_ads": 120, "pages": 12,
  "new_7d": 9, "prev_7d": 4, "growth_7d_pct": 125.0,
  "countries": [{"country": "BR", "creatives": 30}, {"country": "MX", "creatives": 10}]}],
 "total": 1}
```

`label` é o texto de exibição do termo do léxico; `niche` pode vir `null`; `growth_7d_pct` vem
`null` quando não havia nenhum na semana anterior. `countries` em ordem de criativos.

## `GET /api/sensitive/gaps`

A visão "Lá fora × Brasil" (saída de `concepts.load_gaps`, tabela `concept_markets`).

Query: `status[]` (`so_fora, chegando, saturado_br, presente`; padrão: todos), `niche` (um só),
`limit` (100, máx. 500), `examples` (3, máx. 10).

Resposta:

```json
{"items": [{"concept": "cha_bariatrico", "label": "chá bariátrico", "niche": "emagrecimento",
  "status": "so_fora", "opportunity": 0.82, "gap_days": null, "home": "BR",
  "home_ads_active": 0, "home_creatives": 0, "home_pages": 0,
  "home_first_seen": null, "home_last_seen": null,
  "abroad_ads_active": 55, "abroad_creatives": 20, "abroad_pages": 7,
  "abroad_first_seen": "2026-09-01", "abroad_last_seen": "2026-10-22",
  "abroad_countries": ["MX", "US"],
  "countries": [{"country": "MX", "ads_active": 40, "creatives": 15, "pages": 5,
    "first_seen": "2026-09-01", "last_seen": "2026-10-22"}],
  "examples": [101, 102],
  "example_cards": [{"id": 101, "thumb_url": "/media/…", "title": "…", "body_text": "…",
    "page_name": "…", "countries": ["MX"]}],
  "members": ["cha bariatrico", "té bariátrico"]}],
 "total": 1, "updated_at": "2026-10-23T03:00:00-03:00"}
```

`updated_at` = última atualização de `concept_markets` (`null` se ainda vazia: mostrar "ainda sem
dados"). Erro: 422 com `status` fora da lista.

## `GET /api/sensitive/coverage`

Matriz nicho × país da coleta (`coverage.matrix`).

Query: `hours` (24, mín. 1, máx. 720) — janela de "coletas" e "anúncios vistos".

Resposta:

```json
{"since": "2026-10-22T09:40:00-03:00", "niches": ["calvicie", "emagrecimento"],
 "countries": ["BR", "MX"],
 "cells": [{"niche": "calvicie", "country": "BR", "keywords_active": 12, "keywords_paused": 2,
   "runs": 5, "ads_seen": 300, "sensitive_new": 40, "last_error": null,
   "last_error_at": null}]}
```

## `POST /api/sensitive/creatives/{id}/feedback`

Corpo:

```json
{"verdict": "certo | nicho_errado | nao_sensivel", "niche": "calvicie", "subniche": "barba"}
```

- `certo`: confirma. Status vira `sensivel`. Se o criativo ainda não tinha classificação, `niche`
  é obrigatório.
- `nicho_errado`: `niche` obrigatório; `subniche` opcional (precisa ser do nicho). Vira esse nicho.
- `nao_sensivel`: status vira `fora`, nichos ficam vazios.
- A correção fica gravada (`method = "manual"`) e a reclassificação automática não desfaz.

Resposta 200: o `SensitiveCard` atualizado do criativo.
Erros: 404 criativo não existe; 422 `verdict` inválido, `niche` faltando, nicho ou subnicho que
não existe no léxico.

## `GET /api/creatives/{id}` (rota que já existe)

O dossiê (`CreativeDetail`) ganha o campo `sensitive: SensitiveInfo | null` (o mesmo bloco de
cima; `null` quando o criativo ainda não foi classificado). Nada mais muda.

## `GET /api/ai/results` (rota que já existe)

Para criativo "não modelar":
- `AiResultsOut.blocked`: `{detail: str, blocked: "do_not_model", reasons: list[str]} | null`.
- Em cada item, `hidden: bool`. Item de tradução e adaptação (`translate_adapt`) de criativo
  bloqueado vem com `hidden: true` e `output: null` (não mostrar cópia).
- O roteiro em conformidade continua em `POST/GET /api/creatives/{id}/compliant-script`.

## Léxico

### `GET /api/lexicon/tree`

Resposta:

```json
{"version": 3,
 "groups": ["Masculino", "Peso e metabolismo", "Íntimo e feminino", "Dor e corpo",
            "Cabeça e sentidos"],
 "niches": [{"niche": "calvicie", "group": "Masculino", "priority": true,
   "terms": 80, "inactive": 2, "ads": 250,
   "subniches": [{"key": "calvicie_masculina", "terms": 40, "ads": 200},
                 {"key": null, "terms": 10, "ads": 0}]}],
 "dimensions": [{"dimension": "formato", "terms": 60,
   "keys": [{"key": "capsula", "terms": 8, "ads": 120}]}]}
```

- `terms` = termos ligados; `inactive` = desligados. `ads` = criativos sensíveis
  (`status = sensivel`) com esse nicho/subnicho/chave.
- `key: null` em `subniches` = termos do nicho sem subnicho (aparecem só se existirem).
- `priority: true` = abas próprias no topo (desempenho_masculino, calvicie, emagrecimento).
- Nicho que existe no léxico mas não na árvore do dicionário vai para o grupo `"Outros"`.

### `GET /api/lexicon/terms`

Query: `dimension`, `niche`, `key`, `lang`, `kind`, `source` (`semente|minerado|usuario|coleta`),
`verified` (bool), `active` (bool), `collect` (bool), `q` (busca no termo e na exibição),
`page` (1), `page_size` (50, máx. 200). Ordem: `dimension, niche, key, kind, term`.

Resposta: `{items: [LexiconTermOut], total, page, page_size}`.

`LexiconTermOut`: `{id: int, concept: str|null, dimension: str, niche: str|null, key: str|null,
lang: str, term: str, display: str|null, kind: str, weight: float, is_prefix: bool,
short_guard: bool, collect: bool, exact_phrase: bool, verified: bool, source: str, active: bool,
hits_7d: int, last_hit_at: datetime|null, created_at: datetime, updated_at: datetime}`.

### `POST /api/lexicon/terms` → 201

Corpo:

```json
{"dimension": "nicho", "niche": "calvicie", "key": "barba", "lang": "pt",
 "term": "barba falhada", "display": "barba falhada", "kind": "forte",
 "weight": null, "is_prefix": false, "collect": false, "exact_phrase": false,
 "verified": true, "concept": null}
```

- Obrigatórios: `term`, `kind`, `lang`. `dimension` padrão `nicho`.
- `niche` obrigatório quando `dimension = nicho`; nas outras dimensões é ignorado (fica `null`).
- `weight` `null` = peso padrão do tipo. Faixa 0–2.
- `term` é guardado normalizado (minúsculo, sem acento); `display` padrão = o texto digitado.
- `source` vira `usuario`. Guarda curta liga sozinha em termo de até 3 letras.
- `lang`: `pt, es, en, it, fr, de, *`. `kind`: `forte, medio, baixo, remedio, truque, produto,
  ingrediente, negativo, emoji`. `dimension`: `nicho, formato, gancho, oferta, publico, risco,
  funil`.

Resposta: `{"term": LexiconTermOut, "lexicon_version": 4}` (a versão sobe a cada mudança).
Erros: 409 termo igual já existe (mesma dimensão, nicho, idioma, termo e tipo); 422 campo
inválido ou termo vazio.

### `PATCH /api/lexicon/terms/{id}`

Corpo: qualquer subconjunto de `display, kind, weight, key, niche, concept, is_prefix,
short_guard, collect, exact_phrase, verified, active` (e `term`, que é normalizado de novo).
Resposta 200: `{"term": LexiconTermOut, "lexicon_version": 5}`.
Erros: 404, 409 (virou duplicata), 422.

### `DELETE /api/lexicon/terms/{id}`

Termo da semente (`source = semente`) só é **desligado** (`active = false`), para a carga da
semente não recriá-lo. Os outros são apagados.
Resposta 200: `{"id": 10, "deleted": true, "deactivated": false, "lexicon_version": 6}`.
Erro: 404.

### `GET /api/lexicon/suggestions`

Query: `status` (`pendente` padrão | `aceita` | `recusada` | `todas`), `niche`, `lang`,
`origin`, `page` (1), `page_size` (50, máx. 200). Ordem: maior `support`.

Item `LexiconSuggestionOut`: `{id, term, display, lang, niche_guess, key_guess, kind_guess,
support: int, pages: int, lift: float|null, countries: list[str], examples: list[int],
origin: str, status: str, created_at, decided_at: datetime|null}`.

Resposta: `{items, total, page, page_size}`.

### `POST /api/lexicon/suggestions/{id}/accept`

Corpo (tudo opcional; sobrepõe o palpite): `{"niche": "calvicie", "key": "barba",
"kind": "forte", "collect": true, "display": "…", "dimension": "nicho", "lang": "pt"}`.
Resposta 200: `{"suggestion": LexiconSuggestionOut, "term": LexiconTermOut | null,
"lexicon_version": 7}`.
Erros: 404 sugestão não existe; 409 já aceita; 422 dado inválido (nicho faltando, tipo
desconhecido…).

### `POST /api/lexicon/suggestions/{id}/reject`

Sem corpo. Resposta 200: `{"suggestion": LexiconSuggestionOut}`. Erros: 404; 409 já aceita.

### `POST /api/lexicon/test`

Testa um texto no classificador, sem gravar nada.

Corpo: `{"text": "…", "url": "https://…" | null, "lang": "pt" | null, "page_name": null,
"link_description": null}`. `text` obrigatório (até 20.000 caracteres).

Resposta:

```json
{"status": "sensivel", "score": 0.9, "primary_niche": "calvicie",
 "primary_subniche": "calvicie_masculina",
 "niches": [{"niche": "calvicie", "score": 0.9, "subniches": ["calvicie_masculina"]}],
 "matched": [MatchedTerm], "funnel_type": "vsl", "funnel_signals": ["…"],
 "risk_flags": [RiskFlag], "reg_risk": "alto", "do_not_model": true, "reasons": ["…"],
 "formats": [], "ingredients": [], "concepts": [], "hooks": [], "offer_flags": [],
 "audience": [], "obfuscated": false, "lexicon_version": 7}
```

Erro: 422 texto vazio.

### `POST /api/lexicon/reclassify`

Sem corpo. Enfileira a reclassificação de tudo com a versão atual do léxico.
Resposta 200: `{"queued": true, "job_id": 123}` (`queued: false` e o `job_id` da que já está na
fila quando já havia uma igual).

## Configurações

Sem rota nova: `GET /api/settings` e `PATCH /api/settings` já trazem o grupo `sensiveis`
(`sensitive_collect`, `sensitive_classify`, `sensitive_countries`).

## Mudanças

### 2026-10-23, depois da primeira versão (N5a, ao terminar os testes)

Nada que já estava escrito mudou de nome ou de tipo. São esclarecimentos de como o servidor ficou:

- **`[]` nos nomes dos filtros só quer dizer "lista".** Na query o nome vai sem colchetes:
  `niche=calvicie&niche=pele` ou `niche=calvicie,pele`. `niche[]=…` não é lido.
- **`sort` de `/sensitive/creatives`** usa as mesmas ordens da grade principal: `score` é a nota
  do app (`Creative.score`), não o `sensitive.score`; `variacoes` ordena por anúncios ativos do
  criativo (`active_ads`); `anunciantes` ordena por réplicas (`replicas`, quantas páginas rodam o
  mesmo criativo).
- **`members` em `/sensitive/gaps`** são as **chaves** dos conceitos agrupados (ex.:
  `cha_bariatrico`), não o texto para exibir. O texto para mostrar é o `label`.
- **`funnel_signals`** (no bloco `sensitive` e no teste de texto) são os motivos do funil que foi
  escolhido em `funnel_type`, não de todos os funis considerados.
- **Árvore do léxico (`GET /api/lexicon/tree`):** o `ads` de cada chave de dimensão conta os
  criativos `sensivel` que têm aquela chave na coluna da classificação: `formato` → `formats`,
  `gancho` → `hooks`, `oferta` → `offer_flags`, `publico` → `audience`, `risco` → `risk_flags`
  (pelo nome da bandeira), `funil` → `funnel_type`. Chave `null` conta 0.
- **Feedback `certo`:** grava `score = 1.0` e status `sensivel`. O `niche` é exigido sempre que o
  criativo ainda não tem nicho (mesmo que já tenha linha de classificação com status `fora`).
- **Dossiê:** confirmado que a chave `sensitive` sempre vem (com `null` quando não há
  classificação); o teste antigo do dossiê foi atualizado para isso.
- **409 de duplicata** vale também no `PATCH` de termo (quando a edição deixa o termo igual a
  outro que já existe).
- **Campos que podem vir `null`** (o N5b já trata): `MatchedTerm.kind`, `.dimension`, `.niche`,
  `.key` e `.concept` (quando o item gravado não tem o campo); `AngleOut.kind` e `.niche`;
  `DimensionKey.key` (termo da dimensão sem chave). O item da IA em `matched` vem com
  `field = "ia"`, `kind = "ia"`, `dimension = "nicho"`, o motivo da IA em `term`, a confiança em
  `weight` e as bandeiras sugeridas em `flags`.
- **Tempo das facetas:** ver [[entrega-N5a]]. No banco real de hoje (2.443 criativos no filtro
  padrão) leva 150–400 ms. Com 200 mil criativos sintéticos o filtro padrão leva cerca de 3 s na
  primeira vez (a meta era 800 ms); com filtro de nicho, mercado ou aba cai para 0,6–1,1 s. A mesma
  combinação de filtros repetida em 5 minutos sai do cache.
