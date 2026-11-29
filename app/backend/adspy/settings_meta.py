"""Metadados das configurações editáveis (`GET/PATCH /api/settings`).

A tabela `settings` guarda valores JSONB por chave (`badge_rules`, `score_weights`...). Para a tela
de Configurações, cada valor editável vira um item próprio, identificado pelo caminho com pontos:
`badge_rules.campeao.any.0.min_days` (número depois de `any` é a posição na lista). Aqui ficam
rótulo, descrição (pt-BR), grupo, tipo e limites de cada item. Os padrões vêm de
`adspy.seeds.data.SETTINGS_DEFAULTS_STATIC` (a mesma fonte da carga inicial).
"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass
from typing import Any

from adspy.markets import MARKET_CODES
from adspy.seeds.data import SETTINGS_DEFAULTS_STATIC

GROUPS: list[tuple[str, str]] = [
    ("selos", "Selos"),
    ("nota", "Nota"),
    ("coleta", "Coleta"),
    ("midia", "Mídia"),
    ("precificacao", "Precificação"),
    ("oportunidade", "Opportunity Score"),
    ("sensiveis", "Nichos sensíveis"),
    ("ia", "IA"),
    ("operacao", "Operação"),
]

BADGE_OPTIONS = ("teste", "validado", "ascensao", "campeao")
# roteamento da IA por tarefa: "padrao" (fornecedor ativo) ou um fornecedor de
# `adspy.modeling.providers.SPECS` (um teste confere que as listas batem)
AI_ROUTE_OPTIONS = ("padrao", "deepseek", "muapi", "openrouter", "openai_compat", "ollama")
AI_TASK_LABELS: tuple[tuple[str, str], ...] = (
    ("anatomy", "anatomia do anúncio"),
    ("translate_adapt", "tradução e adaptação"),
    ("opportunity_verdict", "veredito da oportunidade"),
    ("executive_summary", "resumo executivo"),
)
_WINDOW_RE = re.compile(r"^(\d{1,2}):(\d{2})-(\d{1,2}):(\d{2})$")
_TIME_RE = re.compile(r"^(\d{1,2}):(\d{2})$")
TIME_KEYS = frozenset({"digest_time", "backup_time"})
_SLUG_RE = re.compile(r"^[a-z0-9_]+$")
# listas de países (códigos de `adspy.markets`, em maiúsculas) em vez de lista de nomes
COUNTRY_LIST_KEYS = frozenset(
    {
        "sensitive_countries",
        "sensitive_collect.floor_by_niche_countries",
        "sensitive_collect.focus_countries",
    }
)


@dataclass(frozen=True)
class SettingMeta:
    key: str  # caminho com pontos; o primeiro trecho é a chave da tabela `settings`
    label: str
    description: str
    group: str
    type: str  # number | text | bool | list (lista de textos) | json
    unit: str | None = None
    min: float | None = None
    max: float | None = None
    options: tuple[str, ...] | None = None
    decimal: bool = False  # número com casas decimais (padrão inteiro quando o padrão é inteiro)

    @property
    def root(self) -> str:
        return self.key.split(".", 1)[0]

    @property
    def path(self) -> list[str | int]:
        return [int(p) if p.isdigit() else p for p in self.key.split(".")[1:]]


def _n(
    key: str, label: str, description: str, group: str, unit: str | None = None,
    lo: float = 0, hi: float | None = None, *, decimal: bool = False,
) -> SettingMeta:
    return SettingMeta(key, label, description, group, "number", unit, lo, hi, decimal=decimal)


def _brl(key: str, label: str, description: str, hi: float = 100_000) -> SettingMeta:
    """Valor em reais da precificação (aceita centavos)."""
    return _n(key, label, description, "precificacao", "R$", 0, hi, decimal=True)


def _pct(key: str, label: str, description: str) -> SettingMeta:
    """Percentual sobre o preço de venda (0 a 100, aceita casas decimais)."""
    return _n(key, label, description, "precificacao", "%", 0, 100, decimal=True)


# moedas com câmbio editável (o real é sempre 1 e não aparece na tela)
FX_CURRENCIES: tuple[tuple[str, str], ...] = (
    ("USD", "dólar americano"),
    ("EUR", "euro"),
    ("GBP", "libra esterlina"),
    ("MXN", "peso mexicano"),
    ("ARS", "peso argentino"),
    ("COP", "peso colombiano"),
    ("CLP", "peso chileno"),
    ("PEN", "sol peruano"),
)

# pesos do Opportunity Score: (chave, nome curto, explicação)
_OPP_WEIGHTS: tuple[tuple[str, str, str], ...] = (
    ("longevity", "tempo no ar",
     "Quanto mais tempo os anúncios do produto estão no ar, mais pontos (conta até 180 dias)."),
    ("variations", "variações", "Quantos anúncios iguais estão ativos ao mesmo tempo."),
    ("recurrence", "recorrência",
     "Em quantos dos últimos 14 dias o produto apareceu na coleta. Vem desligado (peso 0): "
     "mede a coleta, não o anúncio."),
    ("growth", "crescimento", "Se o número de anúncios do produto está subindo na semana."),
    ("similar", "criativos semelhantes",
     "Quantas vezes a mesma imagem ou vídeo aparece em anúncios diferentes."),
    ("advertisers", "vários anunciantes",
     "Quantas páginas diferentes anunciam o mesmo produto (sinal de que vende)."),
    ("markets", "países", "Em quantos países o produto está sendo anunciado."),
    ("br_fit", "adequação ao Brasil",
     "Preço, idioma, plataforma da loja e categoria combinam com o público brasileiro."),
    ("margin", "margem viável",
     "Quanto sobra para pagar anúncio por venda (CPA máximo) depois dos custos."),
    ("saturation", "saturação (menos é melhor)",
     "Quanto o produto já está batido no Brasil. Produto saturado perde pontos."),
)


SETTINGS_META: list[SettingMeta] = [
    # ---------------------------------------------------------------- selos
    _n("badge_rules.campeao.any.0.min_days", "Campeão: regra 1, dias no ar",
       "Regra 1 do selo Campeão: o criativo precisa estar no ar há pelo menos este número de "
       "dias (junto com o mínimo de variações abaixo).", "selos", "dias", 0, 3650),
    _n("badge_rules.campeao.any.0.min_variations", "Campeão: regra 1, variações ativas",
       "Regra 1 do selo Campeão: mínimo de variações (anúncios iguais) ativas agora.",
       "selos", "variações", 1, 1000),
    _n("badge_rules.campeao.any.1.min_days", "Campeão: regra 2, dias no ar",
       "Regra 2 do selo Campeão: dias no ar mínimos. Esta regra aceita menos variações, mas "
       "exige mais tempo.", "selos", "dias", 0, 3650),
    _n("badge_rules.campeao.any.1.min_variations", "Campeão: regra 2, variações ativas",
       "Regra 2 do selo Campeão: mínimo de variações ativas agora.", "selos", "variações", 1,
       1000),
    _n("badge_rules.campeao.any.2.min_replicas", "Campeão: regra 3, páginas que copiaram",
       "Regra 3 do selo Campeão: em quantas páginas diferentes a mesma mídia aparece.",
       "selos", "páginas", 2, 1000),
    _n("badge_rules.campeao.any.2.min_days", "Campeão: regra 3, dias no ar",
       "Regra 3 do selo Campeão: dias no ar mínimos (junto com a replicação).", "selos",
       "dias", 0, 3650),
    _n("badge_rules.ascensao.max_days", "Em ascensão: idade máxima",
       "O criativo só pode ser 'Em ascensão' se estiver no ar há no máximo este número de dias.",
       "selos", "dias", 1, 3650),
    _n("badge_rules.ascensao.any.0.min_variations", "Em ascensão: variações ativas",
       "Mínimo de variações ativas para decolar (basta isto OU o crescimento abaixo).",
       "selos", "variações", 1, 1000),
    _n("badge_rules.ascensao.any.1.min_growth_pct", "Em ascensão: crescimento em 7 dias",
       "Crescimento mínimo do número de variações em 7 dias (basta isto OU as variações "
       "acima). Só vale com 7 dias de histórico.", "selos", "%", 0, 100000),
    _n("badge_rules.validado.min_days", "Validado: dias no ar",
       "Dias mínimos no ar para o selo Validado.", "selos", "dias", 0, 3650),
    _n("badge_rules.validado.min_variations", "Validado: variações ativas",
       "Mínimo de variações ativas para o selo Validado.", "selos", "variações", 1, 1000),
    # ---------------------------------------------------------------- nota
    _n("score_weights.longevity", "Peso: tempo no ar",
       "Quanto o tempo no ar vale na nota. Os pesos são proporcionais: não precisam somar 100.",
       "nota", "peso", 0, 1000),
    _n("score_weights.variations", "Peso: variações",
       "Quanto o número de variações ativas vale na nota.", "nota", "peso", 0, 1000),
    _n("score_weights.growth", "Peso: crescimento",
       "Quanto o crescimento de variações em 7 dias vale na nota.", "nota", "peso", 0, 1000),
    _n("score_weights.replication", "Peso: replicação",
       "Quanto a cópia da mesma mídia por outras páginas vale na nota.", "nota", "peso", 0,
       1000),
    _n("score_weights.impressions", "Peso: impressões (opcional)",
       "Quanto a faixa de impressões publicada pela Meta vale na nota. Zero deixa desligado. "
       "A Meta só publica esse dado para poucos anúncios; quem não tem fica fora da conta.",
       "nota", "peso", 0, 1000),
    # ---------------------------------------------------------------- coleta
    SettingMeta(
        "collect_window", "Janela de coleta",
        "Horário em que as coletas podem rodar, no formato HH:MM-HH:MM (ex.: 08:00-23:00). "
        "Vazio libera o dia todo.", "coleta", "text",
    ),
    _n("collect_daily_ad_budget", "Orçamento diário de anúncios",
       "Máximo de anúncios lidos por dia, somando todas as coletas.", "coleta", "anúncios", 100,
       1_000_000),
    _n("collect_default_interval_h", "Intervalo padrão de coleta",
       "De quantas em quantas horas uma página nova acompanhada é coletada.", "coleta", "horas",
       1, 720),
    _n("collect_market_weights.br", "Fatia da coleta: Brasil",
       "Parte do orçamento diário de anúncios reservada ao Brasil. As fatias são "
       "proporcionais: não precisam somar 100. Zero desliga o grupo.", "coleta", "peso", 0,
       1000),
    _n("collect_market_weights.us", "Fatia da coleta: Estados Unidos",
       "Parte do orçamento diário reservada aos Estados Unidos.", "coleta", "peso", 0, 1000),
    _n("collect_market_weights.latam", "Fatia da coleta: América Latina",
       "Parte do orçamento diário reservada a México, Colômbia, Chile, Peru e Argentina.",
       "coleta", "peso", 0, 1000),
    _n("collect_market_weights.europe", "Fatia da coleta: Europa",
       "Parte do orçamento diário reservada a Portugal, Espanha, Itália, Alemanha e França.",
       "coleta", "peso", 0, 1000),
    _n("collect_market_weights.others", "Fatia da coleta: Canadá, Reino Unido e Austrália",
       "Parte do orçamento diário reservada aos outros países de língua inglesa.", "coleta",
       "peso", 0, 1000),
    _n("auto_pages_limit", "Teto de páginas automáticas",
       "Quantas páginas o sistema pode acompanhar sozinho (bola de neve).", "coleta", "páginas",
       0, 10000),
    # ---------------------------------------------------------------- mídia
    _n("media_policy.max_gb", "Espaço máximo de mídia",
       "Limite de disco para vídeos e imagens arquivados.", "midia", "GB", 1, 100000),
    SettingMeta(
        "media_policy.auto_download", "Baixar vídeos sozinho",
        "Desligado, o sistema guarda só a capa (miniatura) de cada anúncio; o vídeo completo "
        "só é baixado quando você clica em baixar/play. Ligado, baixa sozinho os criativos com "
        "o selo mínimo abaixo (e os favoritos).",
        "midia", "bool",
    ),
    SettingMeta(
        "media_policy.archive_min_badge", "Selo mínimo para arquivar a mídia",
        "Com \"baixar vídeos sozinho\" ligado, o vídeo é baixado para criativos com este selo "
        "ou melhor (e para os favoritos). Os outros você baixa pelo play.",
        "midia", "text", options=BADGE_OPTIONS,
    ),
    SettingMeta(
        "media_policy.watch_full_media", "Baixar todos os vídeos das páginas acompanhadas",
        "Só vale com \"baixar vídeos sozinho\" ligado. Desligado, as páginas acompanhadas "
        "baixam só os campeões; o resto você baixa pelo play.",
        "midia", "bool",
    ),
    # ---------------------------------------------------------------- precificação
    _brl("pricing_defaults.min_profit_brl", "Lucro mínimo por venda (R$)",
         "Quanto você quer ganhar, no mínimo, em cada venda, depois de pagar produto, frete, "
         "taxas e anúncio. É a base do CPA máximo: preço − custos − este lucro."),
    _brl("pricing_defaults.expected_cpa_brl", "CPA esperado por venda (R$)",
         "Quanto você espera gastar em anúncio para fazer uma venda. Usado no lucro previsto, no "
         "preço mínimo e nos cenários."),
    _brl("pricing_defaults.shipping_brl", "Frete por venda (R$)",
         "Custo médio de envio de um pedido, quando o produto não tem frete informado."),
    _n("pricing_defaults.supplier_cost_ratio", "Custo do produto estimado (fração do preço)",
       "Quando você não informa quanto paga ao fornecedor, o custo é estimado como esta fração "
       "do preço de venda. 0,35 quer dizer 35%. O valor aparece marcado como estimado.",
       "precificacao", "fração", 0, 1, decimal=True),
    _pct("pricing_defaults.gateway_pct", "Taxa do gateway de pagamento (%)",
         "Percentual que o gateway (Mercado Pago, Pagar.me, Appmax...) cobra de cada venda."),
    _brl("pricing_defaults.gateway_fixed_brl", "Tarifa fixa do gateway por venda (R$)",
         "Valor fixo que o gateway cobra por transação, além do percentual.", 1000),
    _pct("pricing_defaults.tax_pct", "Imposto sobre a venda (%)",
         "Imposto pago sobre o faturamento (ex.: Simples Nacional)."),
    _pct("pricing_defaults.platform_pct", "Taxa da plataforma da loja (%)",
         "Percentual cobrado pela plataforma da loja (Shopify, Yampi, Cartpanda...) por venda. "
         "Zero se a plataforma cobra só mensalidade."),
    _pct("pricing_defaults.refund_pct", "Reembolsos esperados (% do preço)",
         "Parte do faturamento que volta para o cliente em devoluções e reembolsos."),
    _pct("pricing_defaults.chargeback_pct", "Chargeback esperado (% do preço)",
         "Parte do faturamento perdida em contestação de cartão."),
    _brl("pricing_defaults.operation_brl", "Custo de operação por venda (R$)",
         "Embalagem, atendimento, ferramentas e outros gastos divididos por pedido."),
    _pct("pricing_defaults.target_margin_pct", "Margem desejada (%)",
         "Margem de lucro que o preço recomendado procura alcançar, já descontado o anúncio."),
    _brl("pricing_defaults.max_price_brl", "Preço máximo para o Brasil (R$)",
         "Acima deste preço o produto fica caro para compra por impulso no Brasil. Também limita "
         "a faixa de preço sugerida."),
    *(
        _n(f"fx_rates.{moeda}", f"Câmbio: {nome} ({moeda} → R$)",
           f"Quantos reais vale 1 {moeda}. Usado para mostrar em reais o preço dos produtos de "
           "fora. Atualize de vez em quando.", "precificacao", "R$", 0, 100_000, decimal=True)
        for moeda, nome in FX_CURRENCIES
    ),
    # ---------------------------------------------------------------- Opportunity Score
    *(
        _n(f"opportunity_weights.{chave}", f"Peso: {nome}",
           texto + " Os pesos são proporcionais: não precisam somar 100.", "oportunidade",
           "peso", 0, 1000)
        for chave, nome, texto in _OPP_WEIGHTS
    ),
    _n("opportunity_thresholds.model_min", "Nota mínima para Modelar",
       "Produto com Opportunity Score a partir deste valor (e margem aceitável) "
       "recebe o veredito Modelar.", "oportunidade", "pontos", 0, 100),
    _n("opportunity_thresholds.validate_min", "Nota mínima para Validar",
       "Entre esta nota e a de Modelar, o veredito é Validar (testar pequeno antes). Abaixo, "
       "Descartar.", "oportunidade", "pontos", 0, 100),
    _n("opportunity_thresholds.recommended_min", "Nota mínima para aparecer em Recomendados",
       "Só produtos com Opportunity Score a partir deste valor aparecem na aba Recomendados.",
       "oportunidade", "pontos", 0, 100),
    _n("opportunity_thresholds.min_confidence", "Confiança mínima da nota",
       "De 0 a 1: quanto da nota precisa vir de dado real (e não de estimativa) para o produto "
       "ser recomendado. 0,45 quer dizer 45%.", "oportunidade", "fração", 0, 1, decimal=True),
    SettingMeta(
        "priority_categories", "Categorias prioritárias",
        "Categorias que você quer achar primeiro: ganham pontos na adequação ao Brasil. Separe "
        "por vírgula, em minúsculas e sem acento (ex.: desempenho_masculino, calvicie, "
        "emagrecimento).", "oportunidade", "list",
    ),
    # ---------------------------------------------------------------- nichos sensíveis
    SettingMeta(
        "sensitive_collect.enabled", "Coletar nichos sensíveis",
        "Ligado, parte da coleta diária vai para as palavras dos nichos sensíveis (impotência, "
        "calvície, emagrecimento e afins). Desligado, essas palavras param de rodar.",
        "sensiveis", "bool",
    ),
    _n("sensitive_collect.daily_share_pct", "Fatia da coleta para nichos sensíveis",
       "Quanto do orçamento diário de anúncios vai para as palavras dos nichos sensíveis.",
       "sensiveis", "%", 0, 100),
    *(
        _n(f"sensitive_collect.market_weights.{grupo}", f"Nichos sensíveis: fatia {nome}",
           texto + " As fatias são proporcionais: não precisam somar 100. Zero desliga o "
           "grupo.", "sensiveis", "peso", 0, 1000)
        for grupo, nome, texto in (
            ("br", "Brasil", "Parte da coleta sensível reservada ao Brasil."),
            ("us", "Estados Unidos", "Parte da coleta sensível reservada aos Estados Unidos."),
            ("latam", "América Latina",
             "Parte da coleta sensível para México, Colômbia, Chile, Peru e Argentina."),
            ("europe", "Europa",
             "Parte da coleta sensível para Portugal, Espanha, Itália, Alemanha e França."),
            ("others", "Canadá, Reino Unido e Austrália",
             "Parte da coleta sensível para os outros países de língua inglesa."),
        )
    ),
    SettingMeta(
        "sensitive_collect.floor_by_niche_countries", "Países com piso por nicho",
        "Em cada um destes países, todo nicho sensível tem pelo menos uma coleta garantida por "
        "ciclo. Use os códigos de país separados por vírgula (ex.: BR, US).",
        "sensiveis", "list",
    ),
    SettingMeta(
        "sensitive_collect.focus_countries", "Países em foco",
        "Países que recebem mais coletas dentro da fatia do seu grupo: três coletas para cada "
        "uma dos outros países. Use os códigos separados por vírgula (ex.: US, FR).",
        "sensiveis", "list",
    ),
    SettingMeta(
        "sensitive_collect.floor_rotating", "Piso rotativo nos outros países",
        "Ligado, os outros países também recebem o piso, um nicho por vez, em rodízio.",
        "sensiveis", "bool",
    ),
    _n("sensitive_collect.floor_max_ads", "Anúncios por coleta do piso",
       "Máximo de anúncios lidos em cada coleta garantida pelo piso.", "sensiveis", "anúncios",
       1, 5000),
    _n("sensitive_collect.default_max_ads", "Anúncios por palavra sensível",
       "Máximo de anúncios lidos por coleta de uma palavra dos nichos sensíveis.", "sensiveis",
       "anúncios", 1, 5000),
    *(
        _n(f"sensitive_collect.yield_intervals_days.{faixa}", f"Intervalo: rendimento {nome}",
           f"De quantos em quantos dias roda uma palavra sensível de rendimento {nome} (quanto "
           "dos anúncios dela caem num nicho sensível).", "sensiveis", "dias", 1, 90)
        for faixa, nome in (("alto", "alto"), ("medio", "médio"), ("baixo", "baixo"))
    ),
    SettingMeta(
        "sensitive_collect.exact_phrase_multiword", "Busca de frase exata",
        "Ligado, as palavras de duas ou mais palavras são buscadas como frase exata na "
        "Biblioteca de Anúncios (menos ruído, menos resultados).", "sensiveis", "bool",
    ),
    _n("sensitive_collect.max_auto_pages", "Teto de páginas sensíveis automáticas",
       "Quantas páginas de nichos sensíveis o sistema pode acompanhar sozinho.", "sensiveis",
       "páginas", 0, 10000),
    _n("sensitive_collect.promote_min_sensitive_ads", "Anúncios para acompanhar a página",
       "Uma página passa a ser acompanhada quando tem pelo menos este número de anúncios de "
       "nicho sensível.", "sensiveis", "anúncios", 1, 1000),
    _n("sensitive_collect.page_interval_h", "Intervalo das páginas sensíveis",
       "De quantas em quantas horas uma página sensível acompanhada é coletada.", "sensiveis",
       "horas", 1, 720),
    _n("sensitive_collect.max_auto_keywords_day", "Palavras novas por dia",
       "Quantas palavras sensíveis novas o sistema pode criar sozinho por dia.", "sensiveis",
       "palavras", 0, 1000),
    _n("sensitive_collect.prune_after_runs", "Avaliar a palavra depois de",
       "Depois de quantas coletas uma palavra sensível automática é avaliada (e desligada se "
       "rendeu pouco).", "sensiveis", "coletas", 1, 100),
    _n("sensitive_collect.prune_min_sensitive", "Mínimo de anúncios sensíveis da palavra",
       "Na avaliação, a palavra que trouxe menos que isto de anúncios sensíveis é desligada.",
       "sensiveis", "anúncios", 0, 1000),
    _n("sensitive_collect.prune_retry_days", "Tentar de novo depois de",
       "Uma palavra desligada por render pouco volta a ser tentada depois deste número de dias.",
       "sensiveis", "dias", 1, 365),
    SettingMeta(
        "sensitive_collect.track_whatsapp", "Acompanhar anúncios que levam ao WhatsApp",
        "Ligado, anúncio de nicho sensível com link de WhatsApp conta para acompanhar a página.",
        "sensiveis", "bool",
    ),
    SettingMeta(
        "sensitive_collect.footprint_keywords", "Coletar por pegadas de venda",
        "Ligado, também roda palavras de pegada de venda (“pague na entrega”, “chama no zap”...), "
        "que trazem muito anúncio fora dos nichos.", "sensiveis", "bool",
    ),
    _n("sensitive_classify.min_score", "Nota mínima para nicho sensível",
       "De 0 a 1: a partir desta nota o criativo entra em nicho sensível. 0,7 quer dizer 70%.",
       "sensiveis", "fração", 0, 1, decimal=True),
    _n("sensitive_classify.ai_low", "Nota mínima para a IA olhar",
       "De 0 a 1: criativo com nota entre esta e a nota mínima fica como duvidoso (e vai para a "
       "IA, se ligada). Precisa ser menor ou igual à nota mínima.", "sensiveis", "fração", 0, 1,
       decimal=True),
    SettingMeta(
        "sensitive_classify.ai_enabled", "Usar a IA nos duvidosos",
        "Ligado, a IA classifica os criativos duvidosos. Entra no teto mensal de gasto com IA.",
        "sensiveis", "bool",
    ),
    _n("sensitive_classify.ai_daily_max", "Criativos por dia para a IA",
       "Máximo de criativos duvidosos mandados para a IA por dia.", "sensiveis", "criativos",
       0, 100000),
    SettingMeta(
        "sensitive_classify.ocr_enabled", "Ler o texto das imagens (OCR)",
        "Ligado, o sistema lê o texto escrito nas imagens dos criativos na faixa de nota abaixo.",
        "sensiveis", "bool",
    ),
    _n("sensitive_classify.ocr_daily_max", "Imagens lidas por dia (OCR)",
       "Máximo de imagens lidas por dia.", "sensiveis", "imagens", 0, 1_000_000),
    _n("sensitive_classify.ocr_band.0", "OCR: nota a partir de",
       "De 0 a 1: só lê a imagem de criativo com nota a partir deste valor.", "sensiveis",
       "fração", 0, 1, decimal=True),
    _n("sensitive_classify.ocr_band.1", "OCR: nota até",
       "De 0 a 1: só lê a imagem de criativo com nota até este valor (acima, já é sensível).",
       "sensiveis", "fração", 0, 1, decimal=True),
    *(
        _n(f"sensitive_classify.field_weights.{campo}", f"Peso do campo: {nome}",
           f"Quanto um termo achado {onde} vale na nota (1 = vale inteiro).", "sensiveis",
           "peso", 0, 5, decimal=True)
        for campo, nome, onde in (
            ("ad", "texto do anúncio", "no texto do anúncio"),
            ("link_description", "descrição do link", "na descrição do link"),
            ("page_name", "nome da página", "no nome da página"),
            ("ocr", "texto da imagem", "no texto lido da imagem"),
            ("landing", "página de venda", "na página de venda"),
            ("domain", "domínio", "no domínio do link"),
            ("page_category", "categoria da página", "na categoria da página"),
        )
    ),
    _n("sensitive_classify.negative_penalty", "Desconto dos termos negativos",
       "De 0 a 1: quanto um termo negativo (ex.: “vibrador de concreto”) tira da nota do "
       "nicho.", "sensiveis", "fração", 0, 1, decimal=True),
    SettingMeta(
        "sensitive_classify.hide_do_not_model", "Esconder o que não deve ser modelado",
        "Ligado, os criativos marcados como “não modelar” (remédio controlado, falsa notícia, "
        "celebridade) somem das listas sensíveis.", "sensiveis", "bool",
    ),
    SettingMeta(
        "sensitive_countries", "Países dos nichos sensíveis",
        "Países onde as palavras dos nichos sensíveis são coletadas. Use os códigos de país "
        "separados por vírgula (ex.: BR, US, MX).", "sensiveis", "list",
    ),
    # ---------------------------------------------------------------- IA
    SettingMeta(
        "ai_on", "Usar a IA",
        "Desligado, nenhuma análise por IA roda (o app segue com o veredito por regras). A chave "
        "continua guardada.", "ia", "bool",
    ),
    SettingMeta(
        "ai_monthly_cap_usd", "Teto mensal de gasto com IA",
        "Quando o gasto estimado do mês (anatomias, roteiros, vereditos, resumos e traduções) "
        "chega a este valor, a IA paga para até o mês seguinte ou até você aumentar o limite. A "
        "IA local (Ollama) não conta.", "ia", "number", "US$", 0, 1000, decimal=True,
    ),
    *(
        SettingMeta(
            f"ai_routing.{tarefa}", f"Fornecedor: {rotulo}",
            "Qual fornecedor faz esta tarefa. “padrao” usa o fornecedor escolhido acima.",
            "ia", "text", options=AI_ROUTE_OPTIONS,
        )
        for tarefa, rotulo in AI_TASK_LABELS
    ),
    # ---------------------------------------------------------------- operação
    SettingMeta(
        "digest_time", "Horário do resumo diário",
        "Hora (HH:MM) em que o resumo por e-mail é enviado, uma vez por dia. Só vale se o e-mail "
        "estiver configurado no .env.", "operacao", "text",
    ),
    SettingMeta(
        "backup_time", "Horário do backup",
        "Hora (HH:MM) do backup diário do banco. Prefira um horário fora da janela de coleta. "
        "Vazio desliga o backup automático (o botão de backup manual continua funcionando).",
        "operacao", "text",
    ),
    _n("backup_keep", "Backups guardados",
       "Quantas cópias do banco ficam em disco; as mais antigas são apagadas.", "operacao",
       "cópias", 1, 365),
    _n("cleanup_done_days", "Guardar tarefas concluídas",
       "Tarefas concluídas com mais dias que isto são apagadas da fila.", "operacao", "dias", 1,
       3650),
    _n("cleanup_failed_days", "Guardar tarefas com falha",
       "Tarefas com falha com mais dias que isto são apagadas (antes disso dá para tentar de "
       "novo na aba Saúde).", "operacao", "dias", 1, 3650),
]
META_BY_KEY: dict[str, SettingMeta] = {m.key: m for m in SETTINGS_META}
ROOTS: list[str] = list(dict.fromkeys(m.root for m in SETTINGS_META))


# --------------------------------------------------------------------------- caminhos


def get_path(obj: Any, path: list[str | int], default: Any = None) -> Any:
    for p in path:
        try:
            obj = obj[p]
        except (KeyError, IndexError, TypeError):
            return default
    return obj


def set_path(obj: Any, path: list[str | int], value: Any) -> None:
    """Grava `value` em `obj[path...]`, criando dicts no caminho se faltarem."""
    for p in path[:-1]:
        try:
            obj = obj[p]
        except (KeyError, IndexError):
            obj[p] = {}
            obj = obj[p]
    obj[path[-1]] = value


DECIMAL_ROOTS = frozenset(m.root for m in SETTINGS_META if m.decimal and not m.path)


def default_root(root: str) -> Any:
    """Valor padrão (cópia) da chave inteira da tabela `settings`."""
    valor = copy.deepcopy(SETTINGS_DEFAULTS_STATIC[root])
    # item decimal de chave simples: sempre decimal, para o tipo bater com o valor gravado
    return float(valor) if root in DECIMAL_ROOTS else valor


def default_of(meta: SettingMeta) -> Any:
    valor = get_path(SETTINGS_DEFAULTS_STATIC[meta.root], meta.path)
    return float(valor) if meta.decimal and valor is not None else valor


# --------------------------------------------------------------------------- validação


def coerce(meta: SettingMeta, value: Any) -> Any:
    """Valida e normaliza o valor pelo tipo. Levanta ValueError com mensagem em pt-BR."""
    if meta.type == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("informe um número.")
        if value != value or value in (float("inf"), float("-inf")):
            raise ValueError("informe um número válido.")
        if meta.decimal:
            value = float(value)
        elif isinstance(default_of(meta), int):
            if value != int(value):
                raise ValueError("informe um número inteiro.")
            value = int(value)
        if meta.min is not None and value < meta.min:
            raise ValueError(f"o menor valor permitido é {meta.min:g}.")
        if meta.max is not None and value > meta.max:
            raise ValueError(f"o maior valor permitido é {meta.max:g}.")
        return value
    if meta.type == "bool":
        if not isinstance(value, bool):
            raise ValueError("use verdadeiro ou falso.")
        return value
    if meta.type == "text":
        if not isinstance(value, str):
            raise ValueError("informe um texto.")
        texto = value.strip()
        if meta.options is not None and texto not in meta.options:
            raise ValueError("escolha uma destas opções: " + ", ".join(meta.options) + ".")
        if meta.key == "collect_window" and texto:
            achou = _WINDOW_RE.match(texto)
            if not achou:
                raise ValueError("use o formato HH:MM-HH:MM, por exemplo 08:00-23:00.")
            h1, m1, h2, m2 = (int(g) for g in achou.groups())
            if m1 > 59 or m2 > 59 or h1 * 60 + m1 > 1440 or h2 * 60 + m2 > 1440:
                raise ValueError("horário fora do dia: use de 00:00 a 24:00.")
        if meta.key in TIME_KEYS and (texto or meta.key != "backup_time"):  # backup vazio = off
            achou = _TIME_RE.match(texto)
            if not achou or int(achou.group(1)) > 23 or int(achou.group(2)) > 59:
                raise ValueError("use o formato HH:MM, por exemplo 08:00.")
            texto = f"{int(achou.group(1)):02d}:{achou.group(2)}"
        return texto
    if meta.type == "list":
        if isinstance(value, str):
            value = value.split(",")
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise ValueError("informe uma lista de textos separados por vírgula.")
        if meta.key in COUNTRY_LIST_KEYS:
            paises = list(dict.fromkeys(v.strip().upper() for v in value if v.strip()))
            ruins = [v for v in paises if v not in MARKET_CODES]
            if ruins:
                raise ValueError(
                    "país desconhecido (" + ", ".join(ruins) + "). Use: "
                    + ", ".join(MARKET_CODES) + "."
                )
            if not paises and meta.key == "sensitive_countries":
                raise ValueError("informe pelo menos um país.")
            return paises
        itens = list(dict.fromkeys(v.strip().lower() for v in value if v.strip()))
        ruins = [v for v in itens if not _SLUG_RE.match(v)]
        if ruins:
            raise ValueError(
                "use só letras minúsculas sem acento, números e _ (" + ", ".join(ruins) + ")."
            )
        return itens
    return value  # json: qualquer valor


def cross_errors(root: str, value: Any) -> list[str]:
    """Regras entre itens da mesma chave, conferidas com o valor já juntado às mudanças.
    Devolve as mensagens de erro em pt-BR (lista vazia = ok)."""
    erros: list[str] = []
    if not isinstance(value, dict):
        return erros
    if root == "sensitive_classify":
        lo, hi = value.get("ai_low"), value.get("min_score")
        if isinstance(lo, (int, float)) and isinstance(hi, (int, float)) and lo > hi:
            erros.append(
                "A nota mínima para a IA olhar precisa ser menor ou igual à nota mínima para "
                "nicho sensível."
            )
        faixa = value.get("ocr_band")
        if (
            isinstance(faixa, list)
            and len(faixa) == 2
            and all(isinstance(v, (int, float)) for v in faixa)
            and faixa[0] > faixa[1]
        ):
            erros.append("No OCR, a nota “a partir de” precisa ser menor ou igual à nota “até”.")
    if root == "sensitive_collect":
        pesos = value.get("market_weights")
        if isinstance(pesos, dict) and sum(float(v or 0) for v in pesos.values()) <= 0:
            erros.append(
                "Pelo menos uma fatia de mercado dos nichos sensíveis precisa ser maior que zero."
            )
    return erros
