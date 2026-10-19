---
tipo: auditoria
data: 2026-10-18
tags: [auditoria, filtros, score, produtos, plano-v4]
---

# Auditoria v4 — Filtros, notas, categorias e produtos

Relatório do subagente de filtros/produtos (somente leitura, com consultas ao banco vivo), 18/10/2026. Parte de [[plano-v4-inteligencia-de-oportunidades]]. Caminhos relativos a `app/backend/adspy/`.

> O banco foi recriado em 18/10: só há 1 dia de snapshots, então crescimento e recorrência estão em 0% por enquanto.

## 1. Filtros que existem
- `/creatives`: dataclass `CreativeFilters` em `api/routes/_creative_filters.py:138-180` (q, países, idioma, selo, nota mínima, dias ativo, variações, réplicas, plataforma, formato, `adult_niche`, `health_niche`, `has_eu_reach`...).
- `/products` (`api/routes/products.py:203-292`): q, country, min_temp, plataformas, niche, page_category, min/max_price (na moeda original), favorite, hidden, sort.
- Nicho = listas de termos em `seeds/data.py:363-815` aplicadas com `LIKE '%termo%'` em OU (`_creative_filters.py:82-113`, `products.py:152`). Pega pedaço de palavra ("calvo" em "calvoso") e não grava nada.

## 2. Notas que existem
- **Nota do criativo** (`scoring/creative.py`): longevidade 30, variações 35, crescimento 20, replicação 15, impressões 0; peso de sinal ausente é redistribuído. Explicação em `score_breakdown` (raw_label, weight, points, available, base_weight).
- Selos em `seeds/data.py:137-150`.
- **Nota de modelagem** (`api/routes/modelable.py:40-160`): pesos fixos no código.
- **Temperatura do produto** (`scoring/product.py`): 35/20/25/20.

## 3. Cobertura dos dados (banco vivo)
| Campo | Cobertura |
|---|---|
| start_date | 100% |
| variações | 79% dos criativos têm só 1 |
| phash | 99,8% |
| réplicas ≥ 2 | 2,9% |
| mais de 1 país | 0,3% (o campo guarda o país da busca, não o alcance) |
| impressões | 2,6% |
| `pages.categories` | 99% |
| idioma | 85% |

## 4. Defeito grave: selo Campeão falso
O grupo de mídia 568 tem **phash todo zero** (miniatura vazia/preta). Todos os criativos com essa miniatura viraram "réplicas" uns dos outros: 23 réplicas e **18 selos Campeão falsos**. Correção: ignorar no agrupamento phash com `bit_count ≤ 2` ou `≥ 62` (quase todo zero ou quase todo um).

## 5. Produtos
- Produto é chave da URL: o mesmo produto em lojas diferentes não se junta. Há produtos-lixo (`clickbank.com/start`, páginas de login, raízes de domínio).
- Preço: 534 de 3.996 produtos têm preço; 800 páginas de venda lidas, 3.172 pendentes. Brasil: 10 preços.
- Moeda pouco confiável (México e Argentina aparecem com COP ou PYG). Não há câmbio, custo, frete nem fornecedor. `my_products` e `brazil_match` vazios.

## 6. Ruído
48% de uma amostra é irrelevante para dropshipping. Na base inteira: modelos de catálogo com `{{product.` 10,8%, domínios de infoproduto 13%, serviço local ~430, finanças 170, imóveis 30. As categorias de página "Real Estate", "Doctor", "Medical Service", "Education" ajudam a excluir.

## 7. Categorias prioritárias
Impotência 48 (12 com selo Validado ou acima), libido 111, calvície 192 (quase nada em português), emagrecer black 80, emagrecimento em Quentes 154. As 84 palavras-chave de saúde nunca rodaram na coleta.

Proposta: taxonomia com termos em pt, es e en por categoria, com termos negativos; casamento por palavra inteira (`~* '\mtermo\M'`) no Python ao gravar; colunas `creatives.category`, `category_score`, `category_source`; `products.category` pela maioria dos criativos.

## 8. Opportunity Score proposto
Nota = Σ peso × fator (fator de 0 a 1). Explicação a partir da base 50: Δ = peso × (fator − 0,5). Confiança = soma dos pesos com dado real ÷ 100. Dado ausente = fator neutro 0,5 marcado como "estimado".

| Fator | Peso | Normalização |
|---|---|---|
| Longevidade | 14 | `ln(1+dias)/ln(91)` |
| Variações | 10 | `ln(1+n)/ln(31)` |
| Recorrência | 10 | `min(1, dias_vistos/5)` em 14 dias |
| Crescimento | 8 | `(g+50)/150` limitado a 0-1 |
| Criativos semelhantes | 8 | réplicas/cluster |
| Vários anunciantes | 12 | `ln(1+p)/ln(11)` |
| Países | 5 | `n/4` |
| Adequação ao Brasil | 15 | heurística (abaixo) |
| Margem viável | 8 | CPA máximo ÷ R$ 60 |
| Saturação | 5 | inverso |
| Risco regulatório | 5 | inverso: baixo 1, médio 0,5, alto 0 |

"Venda comprovada" só com evidência externa (`brazil_match.sold_count`/`source`, ou alcance publicado pela Meta na UE). O resto é "sinal de oportunidade".

- **Saturação no Brasil:** `0,5·ln(1+páginas_BR)/ln(21) + 0,3·min(1, idade/120) + 0,2·taxa_de_pausa`. Concorrência em sino, pico entre 3 e 8 páginas.
- **Adequação ao Brasil:** a favor — presença na América Latina ou em pt/es, preço até R$ 250, Shopify/Yampi/Cartpanda, categoria prioritária. Contra — marca registrada, tamanho/voltagem, assinatura, datas comemorativas dos EUA.
- **Risco regulatório:** alto para princípio ativo (tadalafila, sildenafila, minoxidil, finasterida, semaglutida, tirzepatida, sibutramina, ozempic — ANVISA RDC 96/2008); médio para alegação de suplemento (RDC 243/2018 e política da Meta); baixo para o resto.
- **CPA máximo:** `preço − custo − frete − preço·(gateway% + imposto% + plataforma%) − taxa_fixa − lucro_mínimo(30)`.

## 9. Filtros novos propostos
`category`, `category_min_conf`, `min_opportunity`, `sort=opportunity`, `evidence=comprovada|sinal`, `min_br_fit`, `max_risk`, `max_saturation`, `min_advertisers`/`max_advertisers`, `multi_market`, `exclude_noise=true` (padrão), `min_price_brl`/`max_price_brl`, `has_price`, `min_cpa_max`.
