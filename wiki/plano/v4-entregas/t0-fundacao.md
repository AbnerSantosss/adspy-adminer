---
tipo: entrega
data: 2026-10-18
tags: [plano-v4, backend, banco, precificacao, entrega]
---

# T0 — Fundação (entregue em 18/10/2026)

Parte de [[plano-v4-inteligencia-de-oportunidades]]. Suíte completa 1044 ok, 11 pulados; tsc ok; ruff só o aviso antigo em `tests/test_scheduler.py:330`.

- **Migração** `0005_inteligencia_de_oportunidades` (head no banco real; upgrade → downgrade -1 → upgrade ok; modelo conferido com `compare_metadata`). Colunas de categoria/ruído em `creatives`; categoria, `niche_tags` (GIN), `opportunity`, `opp_breakdown`, `opp_confidence`, `opp_scored_at`, `evidence_level`, `br_fit`, `saturation`, `reg_risk`, `is_noise`, `noise_reason`, `price_brl`, `pricing_input`, `pricing` em `products`; tabelas `ai_results` (único `ux_ai_results_subject`) e `campaign_results` (`refunds` = número de pedidos reembolsados). Modelos `AiResult`, `CampaignResult` em `adspy/models/opportunity.py`.
- **Configurações** `pricing_defaults`, `fx_rates` (+`updated_at` gravado ao salvar), `opportunity_weights` (não pode zerar todos), `opportunity_thresholds`, `priority_categories` (tipo novo "list"); grupos `precificacao` e `oportunidade` na tela.
- **`adspy/pricing/`**: `fx.to_brl`, `to_decimal`, `rate_for`; `calc.compute`, `DEFAULTS`, `round_up_90`, `COST_LABELS`, `SCENARIOS`. Conferido: 149,90 − 69,90 − 30 → CPA máximo 50,00; cenários de lucro 19,25 / 35,00 / 48,50. `cac_max = cpa_max` (sem recompra). Preço recomendado arredonda para cima até o próximo final ,90.
- **Phash vazio**: `media/phash.py` `is_degenerate_phash`, `release_degenerate_clusters`; `assign_cluster` devolve `int | None`; hash degenerado não conta réplica. Banco real: cluster 568 (32 criativos) desfeito, **16 Campeões falsos removidos** (781 → 765); os 2 que ficaram são legítimos pela longevidade.
