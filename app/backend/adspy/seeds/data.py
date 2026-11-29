"""Dados iniciais (plano-backend §5, §7.3, §8.4 e plano-de-implementacao §8)."""

from __future__ import annotations

# ---------------------------------------------------------------- regras de domínio (§7.3)
DOMAIN_RULES: dict[str, list[str]] = {
    "whatsapp": ["api.whatsapp.com", "wa.me", "whatsapp.com", "wa.link"],
    "social": [
        "instagram.com", "facebook.com", "fb.com", "fb.me", "m.me", "messenger.com",
        "tiktok.com", "youtube.com", "youtu.be", "t.me",
    ],
    "app": ["play.google.com", "apps.apple.com", "onelink.me", "app.adjust.com"],
    "marketplace": [
        "shopee.com.br", "mercadolivre.com.br", "mercadolibre.com", "amazon.com.br",
        "amazon.com", "aliexpress.com", "shein.com", "magazineluiza.com.br", "temu.com",
        "ebay.com", "walmart.com",
    ],
}

# ---------------------------------------------------------------- assinaturas de tecnologia
# Cada item: (nome, categoria, [padrões no HTML], [padrões na URL final])
_SIGNATURES: list[tuple[str, str, list[str], list[str]]] = [
    # --- plataformas de loja ---
    ("Shopify", "store_platform",
     ["cdn.shopify.com", "window.Shopify", "/cart.js", "myshopify.com"],
     ["myshopify.com"]),
    ("WooCommerce", "store_platform",
     ["wp-content/plugins/woocommerce", "woocommerce-checkout", "wc-ajax"], []),
    ("Nuvemshop/Tiendanube", "store_platform",
     ["nuvemshop.com.br", "tiendanube.com", "d26lpennugtm8s.cloudfront.net", "LS.store"],
     ["lojavirtualnuvem.com.br", "mitiendanube.com", "nuvemshop.com.br"]),
    ("Tray", "store_platform",
     ["tray.com.br", "traycdn.com.br", "tcdn.com.br", "trayCommerce"],
     ["tray.com.br", "commercesuite.com.br"]),
    ("Loja Integrada", "store_platform",
     ["lojaintegrada.com.br", "awsli.com.br", "cdn.awsli.com.br"],
     ["lojaintegrada.com.br"]),
    ("ClickFunnels", "store_platform",
     ["clickfunnels.com", "cf-assets", "cfAnalytics"],
     ["clickfunnels.com"]),
    ("VTEX", "store_platform",
     ["vteximg.com.br", "vtexassets.com", "vtex.com.br", "io.vtex.com"],
     ["vtexcommercestable.com.br", "myvtex.com"]),
    ("Wix", "store_platform",
     ["static.wixstatic.com", "wixstores", "parastorage.com"],
     ["wixsite.com"]),
    ("Dropi", "store_platform",
     ["dropi.co", "app.dropi", "dropi.mx", "dropi.cl", "dropi.pe"],
     ["dropi.co", "dropi.mx", "dropi.cl", "dropi.pe"]),
    ("Systeme.io", "store_platform",
     ["systeme.io", "d1yei2z3i6k35z.cloudfront.net"],
     ["systeme.io"]),
    # --- checkouts ---
    ("Shopify Checkout", "checkout",
     ["checkout.shopify.com", "Shopify.Checkout"], ["/checkouts/", "checkout.shopify.com"]),
    ("CartPanda", "checkout",
     ["cartpanda.com", "cdn.cartpanda.com", "api.cartpanda.com", "cartpanda-checkout"],
     ["cartpanda.com"]),
    ("Yampi", "checkout",
     ["yampi.io", "api.yampi.com.br", "yampi-checkout", "d335luupugisy2.cloudfront.net"],
     ["yampi.io", "yampi.com.br"]),
    ("Appmax", "checkout",
     ["appmax.com.br", "checkout.appmax.com.br", "appmax-payment"],
     ["appmax.com.br"]),
    ("Vega Checkout", "checkout",
     ["vegacheckout.com.br", "api.vegacheckout"], ["vegacheckout.com.br"]),
    ("Mercado Pago", "checkout",
     ["mercadopago.com", "sdk.mercadopago.com", "mercadopago.com.br", "MercadoPago("],
     ["mercadopago.com.br", "mercadopago.com"]),
    ("Stripe Checkout", "checkout",
     ["checkout.stripe.com", "js.stripe.com", "buy.stripe.com"],
     ["checkout.stripe.com", "buy.stripe.com"]),
    # --- plataformas de infoproduto e afiliados ---
    ("Kiwify", "info_platform",
     ["kiwify.com.br", "pay.kiwify.com.br", "kiwify-checkout"],
     ["kiwify.com.br"]),
    ("Hotmart", "info_platform",
     ["hotmart.com", "pay.hotmart.com", "hotmart-widget"],
     ["hotmart.com"]),
    ("PerfectPay", "info_platform",
     ["perfectpay.com.br", "go.perfectpay.com.br"], ["perfectpay.com.br"]),
    ("Monetizze", "info_platform",
     ["monetizze.com.br", "app.monetizze.com.br"], ["monetizze.com.br"]),
    ("Eduzz", "info_platform",
     ["eduzz.com", "sun.eduzz.com"], ["eduzz.com"]),
    ("Braip", "info_platform",
     ["braip.com", "ev.braip.com"], ["braip.com"]),
    ("Cakto", "info_platform",
     ["cakto.com.br", "pay.cakto.com.br"], ["cakto.com.br"]),
    ("ClickBank", "info_platform",
     ["clickbank.net", "hop.clickbank.net", "cbtb.clickbank"],
     ["clickbank.net"]),
    ("Digistore24", "info_platform",
     ["digistore24.com", "digistore24-app.com"], ["digistore24.com"]),
    ("BuyGoods", "info_platform",
     ["buygoods.com", "buygoods.com/checkout"], ["buygoods.com"]),
    ("Samcart", "info_platform",
     ["samcart.com", "checkout.samcart.com"], ["samcart.com"]),
    ("ThriveCart", "info_platform",
     ["thrivecart.com", "tinder.thrivecart.com"], ["thrivecart.com"]),
    # --- players de VSL ---
    ("PandaVideo", "vsl_player",
     ["scripts.pandavideo.com.br", "player-vz-", "b-vz-", "pandavideo.com.br/embed"], []),
    ("VTurb", "vsl_player",
     ["scripts.vturb.com.br", "cdn.vturb.com.br", "smartplayer"], []),
    ("Wistia", "vsl_player",
     ["fast.wistia.net", "wistia_embed", "wistia.com"], []),
    ("Vimeo", "vsl_player",
     ["player.vimeo.com", "vimeo.com/api"], []),
    ("YouTube", "vsl_player",
     ["youtube.com/embed", "youtu.be"], []),
    # --- pixels ---
    ("Meta", "pixel", ["fbq("], []),
    ("TikTok", "pixel", ["ttq."], []),
    ("Google", "pixel", ["gtag("], []),
]


def _build_signatures() -> list[dict]:
    itens: list[dict] = []
    for nome, categoria, html, url in _SIGNATURES:
        for padrao in html:
            itens.append(
                {"name": nome, "category": categoria, "pattern": padrao, "match_in": "html"}
            )
        for padrao in url:
            itens.append(
                {"name": nome, "category": categoria, "pattern": padrao, "match_in": "url"}
            )
    return itens


TECH_SIGNATURES: list[dict] = _build_signatures()

# ---------------------------------------------------------------- settings padrão
SETTINGS_DEFAULTS_STATIC: dict[str, object] = {
    "badge_rules": {
        "campeao": {
            "any": [
                {"min_days": 14, "min_variations": 5},
                {"min_days": 30, "min_variations": 3},
                {"min_replicas": 3, "min_days": 7},
            ]
        },
        "ascensao": {
            "max_days": 10,
            "any": [{"min_variations": 4}, {"min_growth_pct": 50}],
        },
        "validado": {"min_days": 7, "min_variations": 2},
    },
    # `impressions` é o sinal opcional (plano v3, C-03): 0 = desligado
    "score_weights": {
        "longevity": 30, "variations": 35, "growth": 20, "replication": 15, "impressions": 0,
    },
    "temperature_weights": {
        "active_ads": 35,
        "active_creatives": 20,
        "growth": 25,
        "velocity": 20,
    },
    "media_policy": {
        "max_gb": 50, "archive_min_badge": "validado", "watch_full_media": False,
        "auto_download": False,
    },
    # Coleta (editáveis na tela de Configurações). Os padrões espelham o .env, que só vale como
    # padrão: o agendador lê estas chaves da tabela `settings`.
    "collect_window": "08:00-23:00",
    "collect_daily_ad_budget": 15000,
    # fatia do orçamento diário por grupo de mercado (ver `adspy/markets.py`)
    "collect_market_weights": {"br": 40, "us": 25, "latam": 25, "europe": 7, "others": 3},
    "collect_default_interval_h": 24,
    "auto_pages_limit": 150,
    "collect_paused_until": None,
    "collect_budget_used": {"day": None, "ads": 0},
    # IA (plano v4 T2): interruptor "Usar a IA" (só vale com chave), teto do mês e fornecedor por
    # tarefa ("padrao" = o escolhido na tela). `ai_enabled` é legado e não é mais gravado.
    "ai_on": True,
    "ai_monthly_cap_usd": 5,
    "ai_routing": {
        "anatomy": "padrao", "translate_adapt": "padrao", "opportunity_verdict": "padrao",
        "executive_summary": "padrao",
    },
    # Precificação (plano v4, grupo `precificacao`): custos por venda usados quando o produto não
    # tem o custo informado. Percentuais sobre o preço de venda; valores em R$.
    "pricing_defaults": {
        "min_profit_brl": 30, "gateway_pct": 4.99, "gateway_fixed_brl": 0.49, "tax_pct": 6,
        "platform_pct": 0, "refund_pct": 3, "chargeback_pct": 0.5, "operation_brl": 3,
        "shipping_brl": 25, "supplier_cost_ratio": 0.35, "expected_cpa_brl": 45,
        "target_margin_pct": 25, "max_price_brl": 250,
    },
    # câmbio para reais (R$ por 1 unidade da moeda), editável; `updated_at` = última edição
    "fx_rates": {
        "USD": 5.40, "EUR": 5.90, "GBP": 6.90, "MXN": 0.29, "ARS": 0.0055, "COP": 0.0013,
        "CLP": 0.0057, "PEN": 1.45, "BRL": 1, "updated_at": None,
    },
    # Opportunity Score (plano v4, grupo `oportunidade`; auditoria-filtros-produtos §8)
    "opportunity_weights": {
        "longevity": 18, "variations": 13, "recurrence": 0, "growth": 8, "similar": 8,
        "advertisers": 15, "markets": 5, "br_fit": 15, "margin": 8, "saturation": 5,
    },
    "opportunity_thresholds": {
        "model_min": 70, "validate_min": 50, "min_confidence": 0.45, "recommended_min": 55,
    },
    "priority_categories": ["desempenho_masculino", "calvicie", "emagrecimento"],
    # Operação (grupo `operacao` da tela de Configurações)
    "digest_time": "08:00",
    "backup_time": "03:30",
    "backup_keep": 14,
    "cleanup_done_days": 30,
    "cleanup_failed_days": 90,
    # Nichos sensíveis (plano v5 §2.2, grupo `sensiveis` da tela de Configurações)
    "sensitive_collect": {
        "enabled": True,
        "daily_share_pct": 35,
        # fatia da cota sensível por grupo de mercado (mesmos grupos de `markets.GROUPS`)
        # plano v7: foco em EUA e França (a França está no grupo `europe`)
        "market_weights": {"br": 25, "us": 35, "latam": 10, "europe": 25, "others": 5},
        "floor_by_niche_countries": ["BR", "US", "FR"],
        # países que recebem mais vezes a vez no rodízio das fatias (3 coletas para 1 dos outros)
        "focus_countries": ["US", "FR"],
        "floor_rotating": True,
        "floor_max_ads": 80,
        "default_max_ads": 100,
        "yield_intervals_days": {"alto": 2, "medio": 4, "baixo": 7},
        "exact_phrase_multiword": False,
        "max_auto_pages": 300,
        "promote_min_sensitive_ads": 3,
        "page_interval_h": 48,
        "max_auto_keywords_day": 20,
        "prune_after_runs": 3,
        "prune_min_sensitive": 2,
        "prune_retry_days": 14,
        "track_whatsapp": True,
        "footprint_keywords": False,
    },
    "sensitive_classify": {
        "min_score": 0.7,
        "ai_low": 0.35,
        "ai_enabled": False,
        "ai_daily_max": 200,
        "ocr_enabled": False,
        "ocr_daily_max": 3000,
        "ocr_band": [0.2, 0.7],
        "field_weights": {
            "ad": 1.0, "link_description": 0.9, "page_name": 0.8, "ocr": 0.8, "landing": 0.7,
            "domain": 0.6, "page_category": 0.5,
        },
        "negative_penalty": 0.5,
        "hide_do_not_model": False,
    },
    "sensitive_countries": [
        "BR", "US", "CA", "GB", "AU", "MX", "CO", "CL", "PE", "AR", "ES", "PT", "IT", "FR", "DE",
    ],
    # interno, sem tela: sobe a cada mudança no léxico (`adspy.lexicon.store`)
    "lexicon_version": 0,
    "schedule": {
        "rollup_day": {"next_run_at": None},
        "send_digest": {"next_run_at": None},
        "backup_db": {"next_run_at": None},
        "cleanup_media": {"next_run_at": None},
        "revalidate_landing": {"next_run_at": None},
    },
}

# ---------------------------------------------------------------- receitas de filtro prontas
# Os nomes dos parâmetros seguem os filtros de GET /api/creatives (plano-backend §13.1).
# A API não tem "campo preenchido"; "plataforma preenchida" vira a lista de todas as plataformas
# conhecidas da categoria (as mesmas assinaturas acima), o que dá o mesmo resultado.


def _signature_names(category: str) -> list[str]:
    return [nome for nome, cat, _html, _url in _SIGNATURES if cat == category]


SAVED_FILTERS: list[dict] = [
    {
        "name": "Campeões de dropshipping BR",
        "scope": "creatives",
        "params": {
            "badge": ["campeao"],
            "country": ["BR"],
            "store_platform": _signature_names("store_platform"),
        },
    },
    {
        "name": "Infoproduto com VSL",
        "scope": "creatives",
        "params": {
            "info_platform": _signature_names("info_platform"),
            "vsl_player": _signature_names("vsl_player"),
        },
    },
    {
        "name": "Decolando agora",
        "scope": "creatives",
        "params": {"badge": ["ascensao"]},
    },
    {
        "name": "Copiados por várias páginas",
        "scope": "creatives",
        "params": {"min_replicas": 3},
    },
    {
        "name": "Campeões dos EUA",
        "scope": "creatives",
        "params": {"badge": ["campeao"], "country": ["US"]},
    },
    # --- plano v3 ---
    {
        "name": "Em alta",
        "scope": "creatives",
        "params": {"sort": "growth", "min_active_ads": 3, "max_days": 14},
    },
    {
        "name": "Ofertas agressivas",
        "scope": "creatives",
        "params": {
            "format": ["video"], "offer_type": "dropshipping", "min_active_ads": 5,
            "min_days": 3, "max_days": 45,
        },
    },
    {
        "name": "VSL agressiva",
        "scope": "creatives",
        "params": {
            "info_platform": _signature_names("info_platform"),
            "vsl_player": _signature_names("vsl_player"),
            "min_active_ads": 3,
        },
    },
    {
        "name": "Dropshipping EUA agressivo",
        "scope": "creatives",
        "params": {
            "country": ["US"], "format": ["video"],
            "store_platform": ["Shopify", "ClickFunnels"], "min_active_ads": 5,
            "min_days": 3, "max_days": 45,
        },
    },
    {
        "name": "Drop Latam contra entrega",
        "scope": "creatives",
        "params": {
            "country": ["MX", "CO", "CL", "PE"], "trigger": ["pagamento_na_entrega"],
        },
    },
    {
        "name": "Europa com alcance confirmado",
        "scope": "creatives",
        "params": {
            "country": ["PT", "ES", "IT", "DE", "FR"], "has_eu_reach": True,
            "sort": "eu_reach",
        },
    },
    {
        "name": "Infoproduto em inglês",
        "scope": "creatives",
        "params": {"country": ["US", "GB", "CA", "AU"], "offer_type": "infoproduto"},
    },
]

# ---------------------------------------------------------------- gatilhos de urgência (B-04)
# Filtro `trigger` de GET /api/creatives: cada gatilho casa qualquer um dos termos em
# `creatives.search_text` (texto em minúsculas, com os acentos originais; por isso cada termo
# aparece com e sem acento).
TRIGGERS: dict[str, dict] = {
    "pagamento_na_entrega": {
        "label": "Pagamento na entrega",
        "terms": [
            "pagamento na entrega", "pague na entrega", "pague só quando receber",
            "pague so quando receber", "pague ao receber", "pague quando receber",
            "pago contra entrega", "pago contraentrega", "contra entrega", "contraentrega",
            "paga al recibir", "pagas al recibir", "pago al recibir", "cash on delivery",
            "pay on delivery", "pagamento alla consegna", "nachnahme",
            "paiement à la livraison", "paiement a la livraison",
        ],
    },
    "frete_gratis": {
        "label": "Frete grátis",
        "terms": [
            "frete grátis", "frete gratis", "entrega grátis", "entrega gratis",
            "portes grátis", "portes gratis", "envío gratis", "envio gratis",
            "free shipping", "free delivery", "spedizione gratuita", "kostenloser versand",
            "livraison gratuite",
        ],
    },
    "ultimas_unidades": {
        "label": "Últimas unidades",
        "terms": [
            "últimas unidades", "ultimas unidades", "últimas peças", "ultimas peças",
            "ultimas pecas", "estoque limitado", "últimas piezas", "ultimas piezas",
            "stock limitado", "limited stock", "almost sold out", "selling out",
            "while supplies last", "ultimi pezzi", "dernières pièces", "dernieres pieces",
            "solange der vorrat",
        ],
    },
    "compre_1_leve_2": {
        "label": "Compre 1 leve 2",
        "terms": [
            "compre 1 leve 2", "compre um leve dois", "leve 2 pague 1", "pague 1 leve 2",
            "2x1", "2 x 1", "compra 1 lleva 2", "lleva 2 paga 1", "buy 1 get 1",
            "buy one get one", "bogo",
        ],
    },
    "desconto_50": {
        "label": "50% de desconto",
        "terms": [
            "50% de desconto", "50% off", "50 % off", "50% de descuento", "50% descuento",
            "metade do preço", "metade do preco", "mitad de precio", "half price", "-50%",
            "50% rabatt", "50% di sconto", "50% de réduction", "50% de reduction",
        ],
    },
    "garantia": {
        "label": "Garantia",
        "terms": [
            "garantia", "garantía", "dinheiro de volta", "money back", "guarantee",
            "devolución", "devolucion", "garanzia", "garantie", "remboursé", "rimborsati",
        ],
    },
    "acesso_imediato": {
        "label": "Acesso imediato",
        "terms": [
            "acesso imediato", "acesso vitalício", "acesso vitalicio", "download imediato",
            "acceso inmediato", "acceso de por vida", "instant access", "lifetime access",
            "instant download",
        ],
    },
}

# ---------------------------------------------------------------- nicho adulto
# Filtro `adult_niche` de GET /api/creatives. Funciona como os gatilhos: cada assunto casa
# qualquer um dos termos em `creatives.search_text`. Os termos são trechos de texto, sem limite
# de palavra; por isso nada de termo curto que apareça dentro de outra palavra ("hair" casaria
# "chair"). O valor `todos` liga todos os assuntos de uma vez.
# `lexicon` (plano v5): {nicho do léxico: [subnichos] ou None = todos}. Os filtros somam aos
# `terms` os termos fortes do léxico ligado (`adspy.lexicon.static.subject_terms`).
ADULT_NICHE_ALL = "todos"
ADULT_NICHES: dict[str, dict] = {
    "impotencia": {
        "label": "Impotência e desempenho masculino",
        "lexicon": {"desempenho_masculino": ["disfuncao_eretil", "ejaculacao_precoce"]},
        "terms": [
            "impotência", "impotencia", "disfunção erétil", "disfuncao eretil", "ereção",
            "erecao", "ereções", "erecoes", "desempenho masculino", "potência masculina",
            "potencia masculina", "vigor masculino", "desempenho na cama", "na hora h",
            "azulzinho", "ejaculação precoce", "ejaculacao precoce", "disfunción eréctil",
            "disfuncion erectil", "erección", "ereccion", "rendimiento masculino",
            "eyaculación precoz", "eyaculacion precoz", "erectile", "erection",
            "male enhancement", "male performance", "premature ejaculation", "viagra",
            "tadalafil", "tadalafila", "sildenafil",
        ],
    },
    "libido": {
        "label": "Libido e testosterona",
        "lexicon": {"desempenho_masculino": ["libido_testosterona"]},
        "terms": [
            "libido", "líbido", "testosterona", "testosterone", "apetite sexual",
            "desejo sexual", "deseo sexual", "sex drive", "vida sexual", "vida íntima",
            "vida intima",
        ],
    },
    "prostata": {
        "label": "Próstata",
        "lexicon": {"prostata": None},
        "terms": ["próstata", "prostata", "prostate"],
    },
    "calvicie": {
        "label": "Calvície e queda de cabelo",
        "lexicon": {"calvicie": ["calvicie_masculina", "queda_feminina", "transplante_protese"]},
        "terms": [
            "calvície", "calvicie", "calvo", "careca", "queda de cabelo", "queda capilar",
            "cabelo ralo", "entradas no cabelo", "crescimento capilar", "tônico capilar",
            "tonico capilar", "minoxidil", "finasterida", "alopecia", "caída del cabello",
            "caida del cabello", "caída de cabello", "caida de cabello",
            "crecimiento del cabello", "hair loss", "hair growth", "hair regrowth",
            "thinning hair", "balding", "baldness", "receding hairline",
        ],
    },
    "cabelo_barba": {
        "label": "Cabelo e barba",
        "lexicon": {"calvicie": ["barba"]},
        "terms": [
            "cabelo", "cabello", "capilar", "barba", "beard", "haircare", "hair care",
            "hair serum", "hair oil", "hair treatment", "your hair", "healthy hair",
            "thicker hair",
        ],
    },
    "intimo": {
        "label": "Sex shop e bem-estar íntimo",
        "lexicon": {"produtos_eroticos": None},
        "terms": [
            "sex shop", "sexshop", "vibrador", "lubrificante íntimo", "lubrificante intimo",
            "brinquedo erótico", "brinquedo erotico", "produtos eróticos",
            "produtos eroticos", "prazer a dois", "juguete sexual", "juguetes sexuales",
            "lubricante íntimo", "lubricante intimo", "sex toy", "vibrator",
        ],
    },
}

# ---------------------------------------------------------------- nicho black (saúde e bem-estar)
# Filtro `health_niche` de GET /api/creatives e GET /api/today. Mesmo esquema do nicho adulto:
# cada assunto casa qualquer um dos termos (pt, es e en) em `creatives.search_text`; trechos de
# texto em minúsculo, sem termo curto que apareça dentro de outra palavra ("rugas" casaria
# "verrugas", "memória" casaria "cartão de memória"). O valor `todos` liga todos os assuntos.
HEALTH_NICHE_ALL = "todos"
HEALTH_NICHES: dict[str, dict] = {
    "emagrecer": {
        "label": "Emagrecimento e gordura abdominal",
        "lexicon": {"emagrecimento": None},
        "terms": [
            "emagrec", "perder peso", "perda de peso", "gordura abdominal", "gordura localizada",
            "seca barriga", "barriga chapada", "queimar gordura", "queima de gordura",
            "inibidor de apetite", "termogênico", "termogenico", "bajar de peso",
            "grasa abdominal", "quemar grasa", "quemador de grasa", "quema grasa", "adelgaz",
            "lose weight", "weight loss", "belly fat", "fat burner", "burn fat",
            "appetite suppressant", "ozempic", "mounjaro", "semaglutid", "tirzepatid",
        ],
    },
    "diabetes": {
        "label": "Diabetes e glicose",
        "lexicon": {"diabetes_glicemia": None},
        "terms": [
            "diabetes", "diabétic", "diabetic", "glicose", "glicemia", "açúcar no sangue",
            "acucar no sangue", "azúcar en la sangre", "azucar en la sangre", "glucosa",
            "blood sugar", "insulina", "insulin",
        ],
    },
    "articulacoes": {
        "label": "Dores e articulações",
        "lexicon": {"dor_articulacoes": None, "neuropatia": None},
        "terms": [
            "dor no joelho", "dor nos joelhos", "dor nas articulações", "dor nas articulacoes",
            "dores nas articulações", "dores nas articulacoes", "artrose", "artrite",
            "dor nas costas", "nervo ciático", "nervo ciatico", "neuropatia", "dolor de rodilla",
            "dolor articular", "dolor en las articulaciones", "dolor de espalda",
            "articulaciones", "artritis", "neuropatía", "ciática", "joint pain", "knee pain",
            "back pain", "sciatica", "arthritis", "neuropathy",
        ],
    },
    "visao": {
        "label": "Visão",
        "lexicon": {"visao": None},
        "terms": [
            "visão embaçada", "visao embacada", "vista cansada", "enxergar melhor",
            "perda de visão", "perda de visao", "catarata", "glaucoma", "degeneração macular",
            "visión borrosa", "vision borrosa", "pérdida de visión",
            "blurry vision", "eyesight", "vision loss", "macular degeneration",
        ],
    },
    "audicao": {
        "label": "Audição e zumbido",
        "lexicon": {"audicao_zumbido": None},
        "terms": [
            "zumbido no ouvido", "zumbido nos ouvidos", "zumbido en los oídos",
            "zumbido en los oidos", "zumbido en el oído", "zumbido en el oido", "tinnitus",
            "perda auditiva", "pérdida auditiva", "perdida auditiva", "hearing loss",
            "ringing in your ears", "ringing in the ears",
        ],
    },
    "pressao": {
        "label": "Pressão alta e colesterol",
        "lexicon": {"cardio": ["pressao", "colesterol"]},
        "terms": [
            "pressão alta", "pressao alta", "hipertensão", "hipertensao", "presión arterial",
            "presion arterial", "presión alta", "presion alta", "hipertensión",
            "high blood pressure", "blood pressure", "hypertension", "colesterol",
            "cholesterol",
        ],
    },
    "memoria": {
        "label": "Memória e cérebro",
        "lexicon": {"memoria_cognicao": None},
        "terms": [
            "perda de memória", "perda de memoria", "memória fraca", "memoria fraca",
            "esquecimento", "neblina mental", "nootrópico", "nootropico",
            "pérdida de memoria", "perdida de memoria", "niebla mental", "memory loss",
            "brain fog", "nootropic", "alzheimer", "demência", "demencia", "dementia",
        ],
    },
    "sono_ansiedade": {
        "label": "Sono e ansiedade",
        "lexicon": {"sono_ansiedade": None},
        "terms": [
            "insônia", "insonia", "insomnio", "insomnia", "dormir melhor", "dormir mejor",
            "sleep better", "fall asleep", "deep sleep", "ansiedade", "ansiedad", "anxiety",
            "melatonina", "melatonin", "crise de pânico", "ataque de pánico",
        ],
    },
    "intestino": {
        "label": "Intestino e detox",
        "lexicon": {"intestino_digestao": None},
        "terms": [
            "intestino preso", "prisão de ventre", "prisao de ventre", "inchaço abdominal",
            "inchaco abdominal", "barriga inchada", "flora intestinal", "probiótico",
            "probiotico", "detox", "desintoxica", "parasitas", "estreñimiento",
            "estrenimiento", "hinchazón abdominal", "hinchazon abdominal", "vientre plano",
            "parásitos", "parasitos", "constipation", "bloating", "probiotic", "gut health",
            "leaky gut", "parasite",
        ],
    },
    "unhas_fungos": {
        "label": "Fungos nas unhas e nos pés",
        "lexicon": {"unhas_fungos": None},
        "terms": [
            "fungo nas unhas", "fungos nas unhas", "micose de unha", "micose nas unhas",
            "onicomicose", "frieira", "pé de atleta", "hongos en las uñas",
            "hongos en las unas", "hongos en los pies", "onicomicosis", "pie de atleta",
            "nail fungus", "toenail fungus", "athlete's foot",
        ],
    },
    "pele_antiidade": {
        "label": "Pele: rugas, manchas, acne e verrugas",
        "lexicon": {"pele": None},
        "terms": [
            "colágeno", "colageno", "collagen", "flacidez", "anti-idade", "antiidade",
            "anti idade", "rugas no rosto", "contra rugas", "linhas de expressão",
            "linhas de expressao", "manchas na pele", "melasma", "celulite",
            "arrugas", "antiarrugas", "antienvejecimiento", "manchas en la piel", "celulitis",
            "wrinkles", "anti-aging", "anti aging", "sagging skin", "dark spots", "cellulite",
            "stretch marks",
        ],
    },
    "dentes_halito": {
        "label": "Dentes, gengiva e hálito",
        "lexicon": {"dentes_halito": None},
        "terms": [
            "mau hálito", "mau halito", "halitose", "gengiva", "clareamento dental",
            "dentes amarelados", "mal aliento", "halitosis", "encías",
            "blanqueamiento dental", "bad breath", "gum disease", "receding gums",
            "teeth whitening",
        ],
    },
    "varizes": {
        "label": "Varizes e circulação",
        "lexicon": {"varizes_circulacao": None},
        "terms": [
            "varizes", "vasinhos", "pernas pesadas", "má circulação", "ma circulacao",
            "várices", "varices", "arañitas vasculares", "piernas cansadas",
            "mala circulación", "mala circulacion", "varicose", "spider veins",
            "poor circulation",
        ],
    },
    "hemorroidas": {
        "label": "Hemorroidas",
        "lexicon": {"hemorroidas": None},
        "terms": [
            "hemorroida", "hemorróida", "hemorroide", "hemorróide", "fissura anal",
            "almorrana", "fisura anal", "hemorrhoid",
        ],
    },
    "menopausa": {
        "label": "Menopausa",
        "lexicon": {"menopausa": None},
        "terms": [
            "menopausa", "climatério", "climaterio", "calorões", "caloroes", "ondas de calor",
            "menopausia", "bochornos", "sofocos", "menopause", "hot flashes",
        ],
    },
}

# ---------------------------------------------------------------- nichos de produto (Quentes)
# Filtro `niche` de GET /api/products. Cada nicho casa qualquer um dos termos no texto do
# produto (título do produto, título e trecho da página de venda) ou no texto dos anúncios
# qualificados dele (`creatives.search_text`). Mesma regra dos gatilhos: trechos de texto em
# minúsculo, sem termo curto que apareça dentro de outra palavra. `group` agrupa o seletor.
# Os assuntos do nicho adulto entram aqui também, com os mesmos termos de ADULT_NICHES, e os do
# nicho black de saúde e bem-estar (HEALTH_NICHES) entram no fim, num grupo próprio.
NICHES: dict[str, dict] = {
    "emagrecimento": {
        "label": "Emagrecimento",
        "group": "Saúde e bem-estar",
        "terms": [
            "emagrec", "perder peso", "perda de peso", "queima de gordura", "queimar gordura",
            "gordura localizada", "barriga", "detox", "termogênico", "termogenico",
            "inibidor de apetite", "seca barriga", "bajar de peso", "quemar grasa",
            "quema grasa", "adelgaz", "weight loss", "lose weight", "fat burn", "belly fat",
            "slimming", "keto",
        ],
    },
    "saude_suplementos": {
        "label": "Saúde e suplementos",
        "group": "Saúde e bem-estar",
        "terms": [
            "suplemento", "vitamina", "colágeno", "colageno", "ômega 3", "omega 3", "imunidade",
            "diabetes", "glicose", "pressão alta", "pressao alta", "colesterol", "fígado",
            "figado", "intestino", "digestão", "digestao", "memória", "memoria", "ansiedade",
            "suplemento alimenticio", "supplement", "vitamin",
            "collagen", "blood sugar", "gut health", "immune",
        ],
    },
    "dor_articulacoes": {
        "label": "Dor, coluna e articulações",
        "group": "Saúde e bem-estar",
        "terms": [
            "dor nas costas", "dor na coluna", "dor no joelho", "dor nas articulações",
            "dor nas articulacoes", "articulação", "articulacao", "artrose", "artrite",
            "corretor postural", "corretor de postura", "postura", "joelheira", "cinta lombar",
            "hérnia de disco", "hernia de disco", "massageador", "ciático", "ciatico",
            "dolor de espalda", "dolor de rodilla", "articulaciones", "corrector de postura",
            "back pain", "knee pain", "joint pain", "posture corrector", "massager",
            "neck pain", "sciatica",
        ],
    },
    "sono_relaxamento": {
        "label": "Sono e relaxamento",
        "group": "Saúde e bem-estar",
        "terms": [
            "insônia", "insonia", "dormir melhor", "dormir bem", "sono profundo", "melatonina",
            "ronco", "travesseiro", "anti ronco", "antirronco", "relaxamento", "estresse",
            "dormir mejor", "insomnio", "ronquidos", "almohada", "sleep", "insomnia", "snoring",
            "pillow", "melatonin",
        ],
    },
    "visao_audicao": {
        "label": "Visão e audição",
        "group": "Saúde e bem-estar",
        "terms": [
            "visão", "visao", "enxergar", "óculos", "oculos", "catarata", "audição", "audicao",
            "aparelho auditivo", "zumbido no ouvido", "surdez", "visión", "vision", "audífono",
            "audifono", "hearing aid", "eyesight", "tinnitus", "glasses",
        ],
    },
    "fitness": {
        "label": "Fitness e exercício",
        "group": "Saúde e bem-estar",
        "terms": [
            "treino", "academia", "musculação", "musculacao", "ganho de massa", "massa muscular",
            "whey", "creatina", "pré-treino", "pre-treino", "pré treino", "elástico de treino",
            "elastico de treino", "faixa elástica", "faixa elastica", "abdominal", "glúteo",
            "gluteo", "entrenamiento", "gimnasio", "masa muscular", "workout", "gym",
            "muscle", "resistance band", "fitness",
        ],
    },
    "beleza_pele": {
        "label": "Beleza e pele",
        "group": "Beleza",
        "terms": [
            "rugas", "antirrugas", "anti-rugas", "anti rugas", "manchas na pele", "melasma",
            "flacidez", "rejuvenesc", "skincare", "sérum", "serum", "ácido hialurônico",
            "acido hialuronico", "retinol", "vitamina c", "clareador", "acne", "espinhas",
            "cravos", "olheiras", "pele", "cílios", "cilios", "sobrancelha", "unhas", "esmalte",
            "arrugas", "antiarrugas", "manchas", "piel", "pestañas", "wrinkle", "anti-aging",
            "anti aging", "dark spots", "skin care", "eyelash", "nails",
        ],
    },
    "maquiagem_perfume": {
        "label": "Maquiagem e perfumes",
        "group": "Beleza",
        "terms": [
            "maquiagem", "batom", "base líquida", "base liquida", "rímel", "rimel",
            "máscara de cílios", "perfume", "fragrância", "fragrancia", "colônia", "colonia",
            "maquillaje", "labial", "makeup", "lipstick", "mascara", "fragrance",
        ],
    },
    "cabelo_barba": {
        "label": "Cabelo e barba",
        "group": "Beleza",
        "terms": ADULT_NICHES["cabelo_barba"]["terms"],
        "lexicon": ADULT_NICHES["cabelo_barba"]["lexicon"],
    },
    "calvicie": {
        "label": "Calvície e queda de cabelo",
        "group": "Beleza",
        "terms": ADULT_NICHES["calvicie"]["terms"],
        "lexicon": ADULT_NICHES["calvicie"]["lexicon"],
    },
    "pet": {
        "label": "Pet (cães e gatos)",
        "group": "Família e pets",
        "terms": [
            "cachorro", "cão ", "cães", "gato", "gatos", "pet ", "pets", "petisco", "coleira",
            "ração", "racao", "pulgas", "carrapato", "arranhador", "caixa de areia", "perro",
            "perros", "mascota", "mascotas", "puppy", "dog ", "dogs", "cat ", "cats", "kitten",
            "your pet", "flea",
        ],
    },
    "infantil_bebe": {
        "label": "Infantil e bebê",
        "group": "Família e pets",
        "terms": [
            "bebê", "bebe ", "bebês", "criança", "crianca", "crianças", "criancas", "infantil",
            "brinquedo", "brinquedos", "fralda", "mamadeira", "chupeta", "carrinho de bebê",
            "carrinho de bebe", "berço", "berco", "montessori", "bebé", "niño", "niños",
            "juguete", "juguetes", "baby", "toddler", "kids", "toy ", "toys", "stroller",
        ],
    },
    "gestante_maternidade": {
        "label": "Gestante e maternidade",
        "group": "Família e pets",
        "terms": [
            "gestante", "gestantes", "grávida", "gravida", "gravidez", "amamentação",
            "amamentacao", "pós-parto", "pos-parto", "pós parto", "maternidade", "embarazo",
            "embarazada", "lactancia", "pregnancy", "pregnant", "breastfeeding", "postpartum",
        ],
    },
    "casa_cozinha": {
        "label": "Casa e cozinha",
        "group": "Casa",
        "terms": [
            "cozinha", "panela", "frigideira", "air fryer", "airfryer", "utensílio", "utensilio",
            "organizador", "organização", "organizacao", "decoração", "decoracao", "luminária",
            "luminaria", "cortina", "tapete", "travesseiro", "lençol", "lencol", "colchão",
            "colchao", "cocina", "sartén", "sarten", "decoración", "kitchen",
            "frying pan", "organizer", "home decor", "mattress", "bedding",
        ],
    },
    "limpeza": {
        "label": "Limpeza",
        "group": "Casa",
        "terms": [
            "limpeza", "limpa ", "limpar", "esfregão", "esfregao", "mop ", "rodo", "vassoura",
            "aspirador", "robô aspirador", "robo aspirador", "tira manchas", "desengordurante",
            "limpieza", "limpiar", "trapeador", "aspiradora", "cleaning", "cleaner", "vacuum",
            "stain remover", "mop",
        ],
    },
    "jardim_ferramentas": {
        "label": "Jardim e ferramentas",
        "group": "Casa",
        "terms": [
            "ferramenta", "ferramentas", "furadeira", "parafusadeira", "chave de fenda", "jardim",
            "jardinagem", "mangueira", "cortador de grama", "roçadeira", "rocadeira", "horta",
            "herramienta", "herramientas", "taladro", "jardín", "jardin", "tool ", "tools",
            "drill", "garden", "lawn", "hose",
        ],
    },
    "eletronicos_gadgets": {
        "label": "Eletrônicos e gadgets",
        "group": "Tecnologia",
        "terms": [
            "fone de ouvido", "fone bluetooth", "bluetooth", "sem fio", "carregador", "cabo usb",
            "power bank", "powerbank", "smartwatch", "relógio inteligente", "relogio inteligente",
            "caixa de som", "projetor", "câmera", "camera", "drone", "tablet", "celular",
            "smartphone", "gadget", "auriculares", "audífonos", "inalámbrico", "inalambrico",
            "cargador", "reloj inteligente", "earbuds", "headphones", "wireless", "charger",
            "speaker", "projector", "smart watch",
        ],
    },
    "automotivo": {
        "label": "Automotivo",
        "group": "Tecnologia",
        "terms": [
            "carro", "carros", "automotivo", "veículo", "veiculo", "pneu", "para-brisa",
            "parabrisa", "volante", "suporte veicular", "suporte para celular no carro", "moto ",
            "motocicleta", "capacete", "auto ", "coche", "vehículo", "vehiculo", "car ",
            "cars", "vehicle", "motorcycle", "windshield", "dash cam",
        ],
    },
    "moda_acessorios": {
        "label": "Moda e acessórios",
        "group": "Moda",
        "terms": [
            "tênis", "tenis", "sapato", "sapatos", "sandália", "sandalia", "bota", "botas",
            "camiseta", "camisa", "calça", "calca", "vestido", "jaqueta", "legging", "bolsa",
            "mochila", "relógio", "relogio", "óculos de sol", "oculos de sol", "joia", "jóia",
            "colar", "pulseira", "anel", "brinco", "zapatillas", "zapatos", "bolso",
            "reloj", "sneakers", "shoes", "dress", "jacket", "handbag", "backpack", "watch",
            "necklace", "bracelet", "earrings",
        ],
    },
    "intimo_modelador": {
        "label": "Íntimo e modeladores",
        "group": "Moda",
        "terms": [
            "cinta modeladora", "modelador", "modeladora", "sutiã", "sutia", "calcinha",
            "lingerie", "cueca", "meia", "meias", "faja", "sostén", "sosten", "shapewear",
            "waist trainer", "bra ", "bras", "panties", "socks",
        ],
    },
    "infoprodutos": {
        "label": "Cursos e infoprodutos",
        "group": "Outros",
        "terms": [
            "curso", "cursos", "aula", "aulas", "ebook", "e-book", "método", "metodo", "mentoria",
            "treinamento online", "passo a passo", "acesso imediato", "renda extra",
            "trabalhar em casa", "ganhar dinheiro", "curso online", "clase", "clases",
            "mentoría", "ganar dinero", "course", "masterclass", "make money", "work from home",
            "side hustle",
        ],
    },
    "ferramentas_digitais": {
        "label": "Apps e ferramentas digitais",
        "group": "Outros",
        "terms": [
            "aplicativo", "app ", "software", "plataforma", "ferramenta online", "assinatura",
            "inteligência artificial", "inteligencia artificial", "chatgpt", "automação",
            "automacao", "aplicación", "aplicacion", "saas",
            "artificial intelligence", "ai tool", "subscription",
        ],
    },
    "impotencia": {
        "label": "Impotência e desempenho masculino",
        "group": "Nicho adulto",
        "terms": ADULT_NICHES["impotencia"]["terms"],
        "lexicon": ADULT_NICHES["impotencia"]["lexicon"],
    },
    "libido": {
        "label": "Libido e testosterona",
        "group": "Nicho adulto",
        "terms": ADULT_NICHES["libido"]["terms"],
        "lexicon": ADULT_NICHES["libido"]["lexicon"],
    },
    "prostata": {
        "label": "Próstata",
        "group": "Nicho adulto",
        "terms": ADULT_NICHES["prostata"]["terms"],
        "lexicon": ADULT_NICHES["prostata"]["lexicon"],
    },
    "intimo": {
        "label": "Sex shop e bem-estar íntimo",
        "group": "Nicho adulto",
        "terms": ADULT_NICHES["intimo"]["terms"],
        "lexicon": ADULT_NICHES["intimo"]["lexicon"],
    },
}
HEALTH_NICHE_GROUP = "Saúde e bem-estar (black)"
for _chave, _assunto in HEALTH_NICHES.items():
    # chave com prefixo para não colidir com os nichos de produto comuns (ex.: "emagrecimento")
    NICHES[f"black_{_chave}"] = {
        "label": _assunto["label"],
        "group": HEALTH_NICHE_GROUP,
        "terms": _assunto["terms"],
        "lexicon": _assunto["lexicon"],
    }

# palavras-chave de coleta do nicho adulto: (termo, país, idioma, ativa), gravadas com
# `niche="adulto"`. Sem elas o filtro fica quase vazio, porque as demais palavras-chave não
# trazem esse tipo de anúncio.
ADULT_KEYWORD_NICHE = "adulto"
SEED_ADULT_KEYWORDS: list[tuple[str, str, str, bool]] = [
    *[
        (t, "BR", "pt", True)
        for t in (
            "desempenho masculino", "impotência", "testosterona", "libido", "próstata",
            "queda de cabelo", "calvície", "minoxidil", "crescimento capilar", "barba",
        )
    ],
    *[
        (t, "US", "en", True)
        for t in ("hair loss", "hair growth", "male enhancement", "testosterone", "prostate")
    ],
    *[
        (t, "MX", "es", True)
        for t in ("caída del cabello", "minoxidil", "testosterona", "próstata")
    ],
]

# palavras-chave de coleta do nicho black de saúde e bem-estar, gravadas com `niche="saude"`,
# em todos os mercados que nascem ligados (BR, US e os cinco da América Latina). Mesmo motivo
# das adultas: sem elas o filtro `health_niche` fica quase vazio.
HEALTH_KEYWORD_NICHE = "saude"
HEALTH_KEYWORDS_PT = [
    "emagrecer", "perder peso", "diabetes", "glicose alta", "dor nas articulações",
    "zumbido no ouvido", "visão embaçada", "pressão alta", "perda de memória",
    "fungo nas unhas", "varizes", "menopausa",
]
HEALTH_KEYWORDS_EN = [
    "lose weight", "belly fat", "blood sugar", "joint pain", "tinnitus", "eyesight",
    "high blood pressure", "memory loss", "nail fungus", "wrinkles", "sleep better",
    "gut health",
]
HEALTH_KEYWORDS_ES = [
    "bajar de peso", "grasa abdominal", "azúcar en la sangre", "diabetes", "dolor de rodilla",
    "zumbido en los oídos", "vista cansada", "presión alta", "hongos en las uñas", "várices",
    "menopausia", "estreñimiento",
]
SEED_HEALTH_KEYWORDS: list[tuple[str, str, str, bool]] = [
    *[(t, "BR", "pt", True) for t in HEALTH_KEYWORDS_PT],
    *[(t, "US", "en", True) for t in HEALTH_KEYWORDS_EN],
    *[
        (t, pais, "es", True)
        for pais in ("MX", "CO", "CL", "PE", "AR")
        for t in HEALTH_KEYWORDS_ES
    ],
]

# ---------------------------------------------------------------- palavras-chave semente
KEYWORDS_BR = [
    "pagamento na entrega", "pague só quando receber", "frete grátis hoje",
    "últimas unidades", "compre 1 leve 2", "50% de desconto", "garantia de 7 dias",
    "acesso imediato", "método passo a passo", "aula gratuita", "ebook",
    "resultado em 30 dias",
]
KEYWORDS_US = [
    "free shipping today", "50% off today only", "buy 1 get 1 free",
    "money back guarantee", "limited stock",
]
KEYWORDS_MX = ["pago contra entrega", "envío gratis", "paga al recibir", "últimas piezas", "2x1"]

# --- plano v3 (A-01): mercados internacionais. Estados Unidos e América Latina nascem ligados;
# Europa, Canadá, Reino Unido e Austrália nascem desligados (o usuário liga em Coleta).
KEYWORDS_EN = [
    "free shipping today", "cash on delivery", "buy 1 get 1 free", "50% off today only",
    "limited stock", "money back guarantee", "as seen on", "viral",
]
KEYWORDS_ES = [
    "pago contra entrega", "envío gratis", "paga al recibir", "últimas unidades", "2x1",
    "garantía", "oferta por tiempo limitado",
]
# pegadas de plataforma: o nome da plataforma aparece no endereço da página de venda
FOOTPRINTS: dict[str, list[str]] = {
    "BR": ["myshopify", "cartpanda", "yampi", "appmax", "hotmart", "kiwify"],
    "US": ["myshopify", "clickfunnels", "systeme.io", "clickbank", "digistore24"],
    "MX": ["dropi", "myshopify", "hotmart"],
    "CO": ["dropi", "myshopify", "hotmart"],
    "CL": ["dropi", "myshopify"],
    "PE": ["dropi", "myshopify"],
    "AR": ["myshopify", "hotmart"],
    "PT": ["hotmart", "kiwify"],
}
KEYWORDS_BY_MARKET: dict[str, list[str]] = {
    "BR": FOOTPRINTS["BR"],
    "US": ["cash on delivery", "as seen on", "viral", *FOOTPRINTS["US"]],
    "MX": ["garantía", "oferta por tiempo limitado", *FOOTPRINTS["MX"]],
    "CO": [*KEYWORDS_ES, *FOOTPRINTS["CO"]],
    "CL": [*KEYWORDS_ES, *FOOTPRINTS["CL"]],
    "PE": [*KEYWORDS_ES, *FOOTPRINTS["PE"]],
    "AR": [*KEYWORDS_ES, *FOOTPRINTS["AR"]],
    "ES": KEYWORDS_ES,
    "PT": [
        "entrega grátis", "pague na entrega", "últimas unidades", "portes grátis",
        "50% de desconto", "satisfação garantida", *FOOTPRINTS["PT"],
    ],
    "IT": [
        "pagamento alla consegna", "spedizione gratuita", "ultimi pezzi", "50% di sconto",
        "soddisfatti o rimborsati", "offerta limitata",
    ],
    "DE": [
        "Nachnahme", "kostenloser Versand", "nur heute", "50% Rabatt",
        "Geld-zurück-Garantie", "solange der Vorrat reicht",
    ],
    "FR": [
        "paiement à la livraison", "livraison gratuite", "dernières pièces",
        "50% de réduction", "satisfait ou remboursé", "offre limitée",
    ],
    "CA": KEYWORDS_EN,
    "GB": KEYWORDS_EN,
    "AU": KEYWORDS_EN,
}


def _market_keywords() -> list[tuple[str, str, str, bool]]:
    from adspy.markets import MARKETS

    return [
        (termo, m.code, m.language, m.seed_active)
        for m in MARKETS
        for termo in KEYWORDS_BY_MARKET.get(m.code, [])
    ]


# (termo, país, idioma, ativa)
SEED_KEYWORDS: list[tuple[str, str, str, bool]] = list(
    dict.fromkeys(
        [(t, "BR", "pt", True) for t in KEYWORDS_BR]
        + [(t, "US", "en", True) for t in KEYWORDS_US]
        + [(t, "MX", "es", True) for t in KEYWORDS_MX]
        + _market_keywords()
    )
)
