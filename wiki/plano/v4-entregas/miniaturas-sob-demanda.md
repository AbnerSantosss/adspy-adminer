---
tipo: entrega
data: 2026-10-18
tags: [plano-v4, miniaturas, media, frontend, entrega]
---

# Miniaturas sob demanda (entregue em 18/10/2026)

Pedido do usuário: miniatura em todas as telas, sem baixar tudo de uma vez — só o que aparece na tela. Parte de [[plano-v4-inteligencia-de-oportunidades]]; complementa [[t4-telas]].

## Como funciona
- **Backend:** `POST /api/media/thumbs/ensure` com `{"creative_ids":[...]}` (até 60; acima disso 422). Para cada criativo pega o link do anúncio mais recente, cria ou reaproveita a linha `media_assets` (kind `thumb`) e enfileira `fetch_thumb` com prioridade 5 e dedupe `fetch_thumb:<asset_id>` (pedir de novo não duplica). Miniatura pronta com arquivo no disco conta como `already_ok` e devolve a URL; arquivo sumido volta para a fila; `failed` não é tentado de novo; `expired` só volta com link diferente; sem link conta como `no_source`. Resposta: `queued`, `already_ok`, `no_source`, `failed`, `thumbs` (id → URL), `pending`, `unavailable`.
- **Frontend:** hook `useEnsureThumb` (`hooks/useEnsureThumbs.ts`) com IntersectionObserver (margem de 200 px); junta os ids visíveis em lotes de até 60 com 150 ms de espera; Skeleton enquanto carrega, ícone neutro sem fonte; pergunta de novo só os pendentes aos 4, 10 e 20 s; store compartilhado entre telas; `loading="lazy"` e `decoding="async"` em todas as imagens.
- **Produto sem imagem própria:** usa a miniatura do melhor criativo (`/api/today` ganhou `main_creative`; a página do produto escolhe a capa entre os principais criativos).

## Telas cobertas
Criativos (cartão normal e compacto), Hoje, Quentes, Recomendados, Modelar, cartão e página do produto, detalhe do criativo (player e storyboard), concorrentes, coleções, landing/funil, pipeline.

## Arquivos (em `app/`)
- Novos: `backend/adspy/media/ensure.py`, `backend/adspy/schemas/media.py`, `backend/adspy/api/routes/media.py`, `backend/tests/test_media_ensure.py` (10 testes), `frontend/src/hooks/useEnsureThumbs.ts`.
- Alterados: `schemas/today.py`, `routes/today.py`, `tests/test_api_today.py`; no frontend `CreativeThumb`, `CreativeCard`, `CompactCreativeCard`, `CreativePlayer`, `ProductCardView`, `RecommendedCard`, `PipelineSheet`, `CompetitorCreatives`, `LandingSummary`, `FunnelPanel`, páginas `CreativeDetail`, `ProductDetail`, `Today`, `Pipeline`, `Collections`, `lib/types.ts`.

## Verificação
Suíte 1303 ok, 11 pulados; ruff limpo; tsc, eslint e build ok. No banco real: 5 criativos sem miniatura → `queued=5`, baixadas em segundos (480×480); segunda chamada `already_ok=5`.

## Limitações
- Capas das coleções só mostram miniaturas já baixadas (as outras aparecem ao abrir a coleção).
- Cartão do pipeline só com produto, sem criativo, continua com ícone.
- Elemento em aba escondida fica com o brilho até aparecer.
- Miniatura cujo arquivo sumiu do disco reaparece só na próxima visita.
