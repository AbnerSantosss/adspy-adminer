---
tipo: auditoria
data: 2026-10-18
tags: [auditoria, arquitetura, backend, plano-v4]
---

# Auditoria v4 — Arquitetura e backend

Relatório do subagente de arquitetura (somente leitura), 18/10/2026. Parte de [[plano-v4-inteligencia-de-oportunidades]]. Caminhos relativos a `app/backend/adspy/`.

## 1. Módulos
- `collector/` (Playwright na Biblioteca de Anúncios; `fixture.py` para testes), `ingest/` (`upsert.py` grava pages/ads/creatives/landing_pages; `product_key` em `urlnorm.py`), `enrich/` (`landing.py` lê título, preço, moeda, pixels; `tasks.py:68` cria/associa `Product`), `scoring/` (`creative.py` nota/selo, `product.py` temperatura — funções puras; `tasks.py` `score_creatives`), `stats/rollup.py` (`score_products` dentro do `rollup_day`), `media/`, `modeling/` (`llm.py`, `transcribe.py`, `analyze.py`, `brief.py`, `export_md.py`), `ops/`, `jobs/` (`queue.py`, `worker.py`, `scheduler.py` — que também tem `get_setting`/`set_setting` l.136-148, `handlers.py` com `@register("tipo")`), `api/` (`main.py` monta `ROUTERS` em `/api`), `schemas/` (pydantic por router), `settings_meta.py`, `markets.py`, `seeds/data.py`, `config.py`.

## 2. Fluxo e fila
Scheduler → `collect_keyword`/`collect_page` (fila `collect`) → `upsert` → `fetch_thumb` (media, 20), `enrich_landing` (enrich, 50), `score_creatives` (compute, 15) → `promote_media`, `transcribe` → `rollup_day` (ops) calcula temperatura. `analyze_creative`/`modeling_brief` (analyze) só sob pedido.
Fila = tabela `jobs`, `SKIP LOCKED`, `priority, id` (menor primeiro), `dedupe_key` único entre pendentes, 2^n min de espera, `requeue_stuck` 30 min.
Workers: `worker-coleta` (collect), `worker-geral` (media,compute,analyze,ops + scheduler), `worker-enrich` (enrich).

## 3. Banco (Postgres 16)
- `creatives`: `score`, `score_breakdown` JSONB, `confidence`, `badge`/`peak_badge`, `qualified`, `is_active`, `countries[]`, `language`, `growth_7d_pct`, `growth_72h_delta`, `impressions_index`, `replicas`, `media_cluster_id`, `search_text` (calculada, GIN trigram), `product_id`, `landing_page_id`.
- `products`: `price`, `currency` (moeda original, **sem conversão para BRL**), `niche` (texto livre manual), `countries`, `temperature`, `temp_breakdown`, `confidence`, `favorite`, `hidden`, `brazil_match` JSONB (`price_brl` manual).
- `landing_pages`: price, currency, price_note, checkout, store_platform, info_platform, vsl_player, pixels, text_excerpt, status.
- `creative_analyses`, `modeling_briefs`, `my_products` (`name` + `data` JSONB; `price` é texto; sem custo/frete), `settings` (key PK + value JSONB), snapshots diários, pages, keywords, collect_runs, collections, pipeline_cards, saved_filters, media_assets, jobs.
- Volume 18/10: ~13,5 mil ads, 12,1 mil creatives, 4 mil products/landing_pages.
- Nicho: **não há coluna de nicho detectado**; listas de termos em `seeds/data.py:363-815` (`ADULT_NICHES` com `impotencia`, `calvicie`; `HEALTH_NICHES` com `emagrecer`; `NICHES`) aplicadas na consulta com `LIKE '%termo%'` (`api/routes/_creative_filters.py:82-113`, `api/routes/products.py:152`).
- Alembic: `backend/alembic/versions/`, head **0004**; convenção `NNNN_descricao_em_portugues.py`, upgrade/downgrade à mão.

## 4. API e configurações
- Routers: creatives, products, today, modelable, modeling, settings (`/settings`, `/settings/ai-key` GET/PUT/DELETE/test, `/settings/ai-provider`, `/settings/rescore`), collections, competitors, pages, keywords, stores, pipeline, saved_filters, signatures, jobs, runs, meta, ops, health. Auxiliares `_shared.py`, `_creative_filters.py` (dataclass `CreativeFilters`).
- Schemas `XxxIn/XxxPatch/XxxOut/XxxList(items,total,page,page_size)`; erros em pt-BR (`api/main.py:36-56`).
- Configuração nova: padrão em `SETTINGS_DEFAULTS_STATIC` (`seeds/data.py:136`) + `SettingMeta` (`settings_meta.py:62`) + grupo em `GROUPS` e no `GRUPOS` do frontend (`pages/Settings.tsx:30`, tipo `SettingGroup` em `lib/types.ts:514`). Seed só insere raízes que faltam; subchave nova cai no padrão na leitura.

## 5. Segurança
Chave de IA em texto puro em `settings` (vai nos backups); API mostra mascarada; API sem autenticação, publicada só em 127.0.0.1. `.env` fora do git e do instalador.

## 6. Testes
59 arquivos em `backend/tests`; `conftest.py` usa banco `adspy_test` com `Base.metadata.create_all` (não Alembic), TRUNCATE antes de cada teste; IA simulada com `llm.set_client_factory`. Último resultado: 1022 ok, 11 pulados.

## 7. Riscos
1. Testes usam `create_all`: migração errada passa nos testes → conferir `alembic upgrade head` à mão.
2. `score_breakdown`/`temp_breakdown` são contrato da interface; **não reaproveitar `score`** para o Opportunity Score (comanda selos, prioridade de páginas, mídia).
3. Preço em moeda original; filtros de preço não convertem; não há câmbio.
4. Nicho por `LIKE` em OU escala mal.
5. `/creatives/counts` faz 9 COUNTs; listagens com COUNT+OFFSET.
6. Faltam índices (`creatives.landing_page_id`, `products.landing_page_id`, ordenações de produtos).
7. Fila `analyze` compartilhada com Whisper.
8. `get_setting` mora em `jobs/scheduler.py` (acoplamento).
9. `my_products.price` é texto; `temperature_weights` não editável.
10. Muitas mudanças sem commit.

## 8. Encaixe recomendado
- **Precificação:** `pricing/calc.py` (puro), `pricing/fx.py` (câmbio em `settings.fx_rates`), migração com colunas numéricas, `POST /pricing/simulate`, `GET /products/{id}/pricing`, raiz `pricing_defaults`, grupo `precificacao`.
- **Opportunity Score:** `scoring/opportunity.py` (puro, sinal ausente redistribuído), colunas `products.opportunity`, `opp_breakdown`, `niche_tags[]` (GIN), índice; detecção de nicho em `enrich/niche.py`; raízes `opportunity_weights`, `priority_niches`; tarefa `score_opportunities` (compute) no fim do `score_products` e no `/settings/rescore`.
- **Veredito de IA:** `modeling/opportunity.py`, tabela `opportunity_analyses`, somar custo em `monthly_spent_usd`, rotas `POST/GET /products/{id}/opportunity-analysis`.
- **Resultados reais (futuro):** tabela `campaign_results` com `predicted` JSONB.
