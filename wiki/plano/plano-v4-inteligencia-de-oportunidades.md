---
tipo: plano
data: 2026-10-18
status: em execução
tags: [plano, v4, oportunidade, precificacao, ia, ux]
---

# Plano v4 — Inteligência de oportunidades

Origem: plano mestre do usuário (`Downloads/plano_mestre_inteligencia_anuncios_produtos.md`). Transforma o app de "achar criativos campeões" em "dizer **quais produtos vale modelar para o Brasil**, por quê, por quanto vender e quanto pagar por venda".

Auditorias que embasam este plano (etapa 1):
- [[auditoria-arquitetura]] — banco, fila, rotas, onde encaixar.
- [[auditoria-filtros-produtos]] — filtros, notas, cobertura dos dados, ruído, fórmula do Opportunity Score.
- [[auditoria-ia]] — provedores de IA, anatomia, modelos locais, custo.
- [[auditoria-ux]] — frontend, estados, Impeccable, Hyperframes, Dubra Frame.

## 1. Decisões

1. **Opportunity Score é nota nova, separada.** `creatives.score` continua igual (comanda selos, prioridade de páginas e mídia). O novo fica em `products.opportunity` + `opp_breakdown`.
2. **Números em código, texto pela IA.** Preço, margem, CPA máximo e cenários são calculados por funções puras (`adspy/pricing/`). A IA só interpreta o criativo e redige veredito e resumo a partir dos números já calculados; nunca inventa número.
3. **Dado ausente não vira zero.** Fator neutro 0,5, marcado `estimated: true`, e a confiança da nota cai. Custo ausente é estimado pelas configurações e aparece como "estimado".
4. **Sinal ≠ venda comprovada.** `evidence_level = "comprovada"` só com evidência externa (vendas informadas no Semelhante no Brasil ou alcance publicado pela Meta na UE). O resto é "sinal".
5. **Veredito existe sem IA.** Regra: Modelar / Validar / Descartar a partir de nota, risco, margem e confiança. Quando a IA está ligada, o veredito dela aparece ao lado, com os motivos.
6. **Chave nunca no frontend.** Fica no banco (`settings`), a API devolve só a versão mascarada. A tela de Configurações fica pronta para o usuário cadastrar fornecedor, modelo, endereço e chave.
7. **IA sob demanda e com teto.** Nada de veredito em massa automático; custo de toda chamada soma no gasto do mês; resultado guardado com `input_hash` + `prompt_version` (não paga duas vezes pela mesma coisa).
8. **Categorias gravadas, não procuradas.** A categoria é detectada em Python ao gravar (palavra inteira, termos pt/es/en, negativos) e fica em coluna indexada. O filtro antigo por `LIKE` continua funcionando.
9. **Ruído escondido por padrão.** `is_noise` (catálogo `{{product.`, serviço local, imóveis, finanças, infoproduto puro quando o foco é físico, URL-lixo) com `exclude_noise=true` como padrão nas listas novas.

## 2. Contratos compartilhados (todos os subagentes seguem)

### 2.1 Migração `0005_inteligencia_de_oportunidades`
- `creatives`: `category text`, `category_score real`, `category_source text` (`regra|ia|manual`), `is_noise bool default false`, `noise_reason text`. Índice em `category`.
- `products`: `category text`, `niche_tags text[] default '{}'` (GIN), `opportunity real`, `opp_breakdown jsonb`, `opp_confidence real`, `opp_scored_at timestamptz`, `evidence_level text`, `br_fit real`, `saturation real`, `reg_risk text` (`baixo|medio|alto`), `is_noise bool default false`, `noise_reason text`, `price_brl numeric(12,2)`, `pricing_input jsonb default '{}'` (custos informados pelo usuário), `pricing jsonb` (último cálculo). Índices em `opportunity desc nulls last`, `category`.
- Índices que faltavam: `creatives.landing_page_id`, `products.landing_page_id`.
- Tabela `ai_results`: `id`, `subject_type` (`creative|product`), `subject_id`, `task`, `prompt_version`, `input_hash`, `provider`, `model`, `status` (`ok|erro`), `output jsonb`, `error text`, `cost_usd numeric(10,5)`, `created_at`. Único em (`subject_type`,`subject_id`,`task`,`input_hash`).
- Tabela `campaign_results` (futuro: previsto × real): `id`, `product_id` fk null, `creative_id` fk null, `name`, `started_on`, `ended_on`, `spend_brl`, `impressions`, `clicks`, `conversions`, `revenue_brl`, `refunds`, `predicted jsonb` (score, CPA máximo e cenário no momento do teste), `notes`, `created_at`. CTR, CPC, CPA, conversão e lucro são calculados na leitura.

### 2.2 Configurações novas (raízes em `SETTINGS_DEFAULTS_STATIC` + `SettingMeta`)
- `pricing_defaults` (grupo **Precificação**): `min_profit_brl` 30, `gateway_pct` 4,99, `gateway_fixed_brl` 0,49, `tax_pct` 6, `platform_pct` 0, `refund_pct` 3, `chargeback_pct` 0,5, `operation_brl` 3, `shipping_brl` 25, `supplier_cost_ratio` 0,35 (estimativa de custo quando não informado: % do preço), `expected_cpa_brl` 45, `target_margin_pct` 25, `max_price_brl` 250.
- `fx_rates` (grupo Precificação): `{USD: 5.40, EUR: 5.90, GBP: 6.90, MXN: 0.29, ARS: 0.0055, COP: 0.0013, CLP: 0.0057, PEN: 1.45, BRL: 1}` + `updated_at`. Editável.
- `opportunity_weights` (grupo **Opportunity Score**): pesos da [[auditoria-filtros-produtos]] §8 (longevity 14, variations 10, recurrence 10, growth 8, similar 8, advertisers 12, markets 5, br_fit 15, margin 8, saturation 5, reg_risk 5).
- `opportunity_thresholds`: `model_min` 70, `validate_min` 50, `min_confidence` 0,45, `recommended_min` 55.
- `priority_categories`: `["desempenho_masculino", "calvicie", "emagrecimento"]`.
- `ai_routing` e campos de provedor (grupo **IA**): definidos pelo subagente de IA (T3).

### 2.3 Funções puras (assinaturas)
- `adspy.pricing.fx.to_brl(amount, currency, rates) -> (Decimal|None, estimated: bool)`.
- `adspy.pricing.calc.compute(sale_price_brl, inputs: dict, defaults: dict) -> dict` com: `sale_price`, `costs` (cada item com `value` e `estimated`), `total_cost`, `min_price`, `recommended_price`, `price_range {low, high}`, `profit`, `margin_pct`, `cpa_max`, `cac_max`, `break_even_cpa`, `viable` (CPA máximo > 0), `estimated_fields`, `scenarios {conservador, moderado, otimista}` (cada um: `cpa`, `profit`, `margin_pct`, `roas`, `viable`). Exemplo que vira teste: preço 149,90, custo total 69,90, lucro mínimo 30 → CPA máximo 50,00.
- `adspy.scoring.opportunity.compute(signals: dict, weights: dict) -> dict` com `score` 0-100, `confidence` 0-1, `factors[]` (`key`, `label`, `weight`, `factor`, `points`, `delta`, `estimated`, `explain`), `ups[]`, `downs[]` (os 3 que mais subiram/baixaram), `evidence_level`.
- `adspy.scoring.verdict.rule_verdict(score, confidence, reg_risk, pricing, thresholds) -> {verdict: modelar|validar|descartar, label, reasons[]}`.
- `adspy.taxonomy.classify(text, page_categories, url) -> {category, score, matched[], is_noise, noise_reason}`.

### 2.4 Rotas novas
- `GET /products/recommended` (filtros: category, min_opportunity, evidence, max_risk, min_br_fit, max_saturation, min/max_price_brl, has_price, min_cpa_max, country, exclude_noise, sort) → itens com nome, categoria, país, criativo principal (thumb), opportunity + confiança, ups/downs, br_fit, concorrência, saturação, preço original e em BRL, pricing (resumo), risco, veredito de regra, veredito de IA se houver.
- `GET /products/{id}/opportunity` → breakdown completo + pricing completo + resumo executivo (regra; IA se houver).
- `GET/PUT /products/{id}/pricing` (PUT grava `pricing_input` e recalcula); `POST /pricing/simulate` (sem gravar).
- `POST /products/{id}/ai/{task}` (enfileira `opportunity_verdict` ou `executive_summary`); `POST /creatives/{id}/ai/translate-adapt`; `GET /ai/results?subject_type=&subject_id=`.
- `GET/POST/PATCH/DELETE /campaign-results`.
- Filtros novos em `/creatives` e `/products`: `category`, `min_opportunity`, `exclude_noise`, `sort=opportunity` (produtos), `min_price_brl/max_price_brl`.

### 2.5 Tarefas na fila
- `classify_categories` (compute): classifica criativos/produtos sem categoria ou alterados; roda após `upsert` em lote e sob demanda.
- `score_opportunities` (compute): roda no fim do `score_products` (rollup) e no `/settings/rescore`.
- `ai_task` (analyze): executa `opportunity_verdict`, `executive_summary`, `translate_adapt`.

## 3. Tarefas e subagentes

Cada subagente é Opus, trabalha só nos arquivos da sua área, roda os testes no **seu banco de testes próprio** (`adspy_test_a` a `adspy_test_e`, já criados) e não faz commit.

| # | Área | Subagente | Depende de | Arquivos principais |
|---|---|---|---|---|
| T0 | Fundação: migração 0005, modelos, configurações novas (backend + tela), `pricing/` puro, correção do phash vazio | Opus "fundação" (banco `a`) | — | `alembic/versions/0005_*`, `models/*`, `seeds/data.py`, `settings_meta.py`, `pricing/`, `scoring/creative.py` ou agrupamento de mídia, `pages/Settings.tsx` (grupos), `lib/types.ts` (SettingGroup) |
| T1 | Categorias, ruído, Opportunity Score, veredito de regra, rotas de recomendados/oportunidade/precificação, filtros novos, `campaign_results` | Opus "oportunidade" (banco `b`) | T0 | `taxonomy.py`, `scoring/opportunity.py`, `scoring/verdict.py`, `scoring/opportunity_tasks.py`, `api/routes/recommended.py`, `api/routes/pricing.py`, `api/routes/campaign_results.py`, `_creative_filters.py`, `products.py`, schemas |
| T2 | IA: provedores plugáveis, 401, roteamento, tarefas novas, `ai_results`, teto atômico, tela de IA pronta para a chave | Opus "ia" (banco `c`) | T0 | `modeling/providers/`, `modeling/llm.py`, `modeling/opportunity_ai.py`, `modeling/analyze.py`, `api/routes/ai.py`, `api/routes/settings.py` (IA), `components/settings/*IA*`, `lib/api.ts` (só funções de IA) |
| T3 | UX base: tokens, movimento, `ErrorState` por tipo, skeletons específicos, feedback de filtro, rótulos de tarefa, reduced-motion, vícios do Impeccable | Opus "ux-base" | T0 (só a parte de tela) | `index.css`, `tailwind.config`, `components/common/*`, `components/ui/*`, lib `motion` |
| T4 | Telas: aba **Recomendados**, `OpportunityScore`, `Veredito`, `PrecificacaoPanel`, `ResumoExecutivo`, `AnaliseEmAndamento`, integração em ProductDetail / CreativeDetail / cartões, filtros novos na interface | Opus "telas" (banco `d`) | T1, T2, T3 | `pages/Recommended.tsx`, `components/opportunity/*`, `ProductDetail.tsx`, `CreativeDetail.tsx`, `Products.tsx`, `App.tsx`, menu, `lib/api.ts`, `lib/types.ts` |
| T5 | Revisão, integração e regressão | orquestrador + Opus "qa" (banco `e`) | T1–T4 | testes, `alembic upgrade head` no banco real, ruff, build, conferência visual |

Paralelismo: T0 sozinho → T1, T2 e T3 em paralelo → T4 → T5.

## 4. Critérios de aceite
- `alembic upgrade head` e `downgrade -1` ok no banco real; suíte inteira verde; `ruff` limpo; `npm run build` ok.
- Exemplo do plano mestre bate: 149,90 − 69,90 − 30 = CPA máximo R$ 50,00.
- Os 18 Campeões falsos do phash vazio somem depois do rescore.
- Aba Recomendados lista produtos com nota, motivos (subiu/baixou), preço em BRL, CPA máximo, lucro, margem, risco e veredito; sem IA ligada tudo funciona com veredito de regra.
- Configurações: grupos Precificação, Opportunity Score e IA editáveis; IA aceita fornecedor, modelo, endereço e chave, com botão de teste; chave nunca aparece inteira.
- Estados de carregamento, vazio, erro de API, falha de IA, resultado parcial e informação insuficiente aparecem com texto específico.

## 5. Fora do escopo agora
Análise visual por quadros (precisa provedor com visão — fica preparado no roteamento), Ollama instalado no PC (fica configurável), coleta de preço de fornecedor (AliExpress etc.), comparação automática previsto × real (a tabela fica pronta; a tela de lançamento manual entra em T1/T4).
