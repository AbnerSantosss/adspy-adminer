---
tipo: entrega
data: 2026-10-18
tags: [plano-v4, backend, oportunidade, categorias, entrega]
---

# T1 — Oportunidade (entregue em 18/10/2026)

Parte de [[plano-v4-inteligencia-de-oportunidades]]. Baseado em [[auditoria-filtros-produtos]]. Suíte completa 1293 ok, 11 pulados (banco `adspy_test_b`). Sem migração nova.

## Arquivos (backend)
Novos: `adspy/taxonomy.py` (15 categorias + ruído, `classify`), `scoring/opportunity.py` (nota, br_fit, saturação, risco, `brl()`), `scoring/verdict.py` (`rule_verdict`, `rule_summary`), `scoring/opportunity_tasks.py` (`classify_categories`, `score_opportunities`, `classify_all`, `score_opportunities_all`, `score_product_ids`, `enqueue_classify`, `enqueue_opportunities`), `schemas/opportunity.py`, `api/routes/_opportunity.py`, `api/routes/opportunity.py` (precisa vir antes de `products.py` na ordem alfabética), `api/routes/pricing.py`, `api/routes/campaign_results.py`. Testes: `test_taxonomy` (86), `test_opportunity` (69), `test_opportunity_tasks` (23), `test_api_opportunity` (16).
Alterados: `jobs/handlers.py`, `/settings/rescore`, `ingest/tasks._enqueue_score` (+classificação), `stats/rollup.score_products` (+oportunidade), filtros/campos em `_creative_filters.py`, `creatives.py`, `products.py`, `schemas/creatives.py`, `schemas/products.py`.

## Rotas
- `GET /api/products/recommended` — filtros `q`, `category` (lista ou vírgula), `min_opportunity` (padrão = `recommended_min` 55), `evidence` (comprovada|sinal), `max_risk`, `min_br_fit`, `max_saturation`, `min/max_price_brl`, `has_price`, `min_cpa_max`, `country`, `exclude_noise` (padrão true), `favorite`; `sort` opportunity|confidence|br_fit|saturation|price_brl|cpa_max|active_ads|newest; `page`, `page_size` ≤100 → `{items,total,page,page_size}`.
- `GET /api/products/{id}/opportunity` — `factors`, `ups`, `downs`, `inputs`, `pricing` completo, `verdict`, `rule_summary`, `ai_verdict`, `ai_summary`, `br_fit_reasons`, `reg_risk_terms`.
- `GET/PUT /api/products/{id}/pricing` (PUT troca todo `pricing_input`, `{}` volta ao padrão, aceita `sale_price_brl`; recalcula na hora); `POST /api/pricing/simulate` (com `product_id` opcional).
- `/api/campaign-results` CRUD; leitura com `metrics` (CTR, CPC, CPM, CPA, conversão, ticket, ROAS, reembolso, lucro, margem) e `comparison.outcome` melhor|dentro|pior|sem_dados.
- `/products` e `/creatives`: `category`, `exclude_noise` (padrão false), `min/max_price_brl`; `/products`: `min_opportunity`, `sort=opportunity`. Cartões com `category`, `is_noise`, `opportunity`, `price_brl`, `evidence_level`.

Item de `/products/recommended` (banco real, resumido):
```json
{"id":5134,"title":"BodyWise | Estimula el crecimiento de tu cabello...","domain":"shopytic.org","image_url":null,
 "category":"calvicie","category_label":"Calvície e queda de cabelo","countries":["CL"],
 "main_creative":{"id":2250,"thumb_url":"/media/thumbs/2250.webp","score":76.35,"badge":"campeao"},
 "opportunity":63.8,"confidence":0.92,
 "ups":[{"key":"br_fit","label":"Adequação ao Brasil","delta":7.5,"explain":"Boa adequação ao Brasil"}],
 "downs":[{"key":"recurrence","label":"Recorrência (14 dias)","delta":-3.0,"explain":"Visto ativo em 1 dia dos últimos 14"}],
 "br_fit":1.0,"competition":5,"saturation":0.3,"price":29990.0,"currency":"CLP","price_brl":170.94,"price_estimated":false,
 "pricing":{"sale_price":170.94,"recommended_price":288.9,"min_price":204.89,"cpa_max":27.85,"profit":12.85,"margin_pct":7.52,"viable":true,"reason":null,"estimated_fields":["supplier","shipping","..."]},
 "reg_risk":"medio","evidence_level":"sinal","is_noise":false,
 "verdict":{"verdict":"validar","label":"Interessante, mas exige validação","reasons":["Nota 64: boa, mas abaixo de 70 para modelar direto","Risco regulatório médio: revisar as alegações"]},
 "ai_verdict":null,"active_ads":24,"favorite":false,"scored_at":"2026-10-18T20:34:34-03:00"}
```
`factors[]`: `{key,label,weight,value,factor,points,delta,estimated,explain}`. `rule_summary`: `{potencial, por_que_funciona[], riscos[], preco_recomendado_brl, cpa_maximo_brl, veredito, texto, fonte:"regra", result_id, created_at}`.

## Banco real (18/10)
- 12.248 criativos classificados em 59 s; ruído 4.017 (32,8%: catálogo dinâmico 1.825, infoproduto 726, página de serviço 514, serviço local 332, raiz de loja 327, imóveis 152, link sem produto 76, finanças 65).
- Prioritárias (criativos): desempenho masculino 499, calvície 270, emagrecimento 142.
- 3.993 produtos com nota; 1.186 ruído; 111 com ≥55; **0 com ≥70**; todos "sinal"; 935 validar, 3.058 descartar. Top: floripacalistenia (68,8), Peonias (65,0), BodyWise calvície (63,8), ComfyFeet (63,5).
- Leitura: o banco tem só 1 dia de histórico, então recorrência e crescimento puxam a nota para baixo. Ver ajuste em T5.
