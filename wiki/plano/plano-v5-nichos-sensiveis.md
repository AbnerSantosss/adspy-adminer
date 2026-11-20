---
tipo: plano
data: 2026-10-23
status: aguardando aprovação do usuário
tags: [plano, v5, nichos-sensiveis, nutra, black, desempenho-masculino, calvicie, emagrecimento, coleta, filtros]
---

# Plano v5 — Nichos sensíveis (impotência, calvície, emagrecimento e afins)

Pedido do usuário (23/10/2026): "quero ter uma parte focada só em impotência, calvície, emagrecimento e nichos sensíveis [...] com esse filtro extremamente recheado, tanto no Brasil quanto no exterior".

O plano cria no app uma **área própria de nichos sensíveis**, com três pilares:
1. **Achar mais**: coleta dedicada em 15 países e bola de neve por anunciante.
2. **Reconhecer melhor**: léxico grande em vários idiomas, à prova de palavra disfarçada, com subnicho.
3. **Filtrar fino**: mais de 20 filtros com contagem, além das visões de ofertas, anunciantes, ângulos e "Lá fora × Brasil".

Peças:
- este plano;
- [[dicionario-nichos-sensiveis]]: a semente do léxico (termos por nicho, subnicho e idioma; formato, gancho, oferta e público; bandeiras de risco; sinais de funil; palavras de coleta por país; conceitos que ligam os idiomas; casos de teste do anti-disfarce).

Base: [[plano-v4-inteligencia-de-oportunidades]]. Este plano reusa as categorias, o `reg_risk`, os provedores de IA, o `ai_results` e o teto de gasto do v4. Conceitos ligados: [[criativos-campeoes-e-modelagem]].

## 0. Situação de hoje (conferido no código em 23/10/2026)

| Ponto | Como está | Por que atrapalha |
|---|---|---|
| Termos | Espalhados em `taxonomy.CATEGORIES`, `seeds/data.py` (`ADULT_NICHES`, `HEALTH_NICHES`, `NICHES` do grupo black). Os filtros `adult_niche_condition` e `health_niche_condition` (`api/routes/_creative_filters.py:84` e `:94`) usam `LIKE` em `Creative.search_text`. | Não há subnicho nem multi-rótulo, nem defesa contra palavra disfarçada. `search_text` não inclui `link_description`. Para editar termo é preciso mexer no código. |
| Palavras de coleta | 84 de saúde, 12 por país, em BR, US, MX, CO, CL, PE e AR. | Ficam de fora CA, GB, AU, ES, PT, IT, FR e DE. Faltam subnichos inteiros, como próstata, ejaculação precoce, barba, lipedema e GLP-1 natural. |
| Ruído | `_INFO_HOSTS` (Hotmart, Kiwify, Eduzz, Monetizze...) marca o anúncio como ruído de infoproduto. Telemedicina e páginas "Doctor" ou "Medical" caem como `servico_local`. | Boa parte do black do Brasil vende por essas plataformas, e a telemedicina é o funil principal nos EUA (Hims, Ro). Esses anúncios somem das listas que escondem ruído. |
| WhatsApp | `is_qualified` (`ingest/destination.py:127`) só aceita destino `site`. Anúncios com `wa.me` ficam `qualified=False`, sem miniatura e sem página (`ingest/upsert.py:337` e `:523`). | Muita oferta de pague na entrega do Brasil e da América Latina fecha a venda no WhatsApp. Hoje elas são descartadas. |
| `qualified` | Usado em `meta.py`, `modelable.py`, `opportunity.py`, `pages.py` e `_creative_filters.py:193`. | Não pode ser afrouxado sem mudar as telas gerais. |
| Assinaturas | `enrich/signatures.py` lê do banco e a semente fica em `_SIGNATURES`. | Faltam Payt, Ticto, Kirvano, Greenn, Hubla, Logzz, Coinzz, CheckoutChamp/Konnektive, Sticky.io e os formulários de pague na entrega. |
| Bola de neve | `enrich/snowball.py:maybe_promote_page` só promove página que tem funil detectado, com teto `auto_pages_limit` de 150. | Uma página que vende pelo WhatsApp, ou que esconde a página de venda, nunca entra no acompanhamento. |
| Risco | `scoring/opportunity.py:399 reg_risk` olha só princípio ativo e alegação. `landing_pages.cloaker_suspect` existe, mas não vira filtro. | Celebridade, falsa notícia, promessa de cura, GLP-1, antes e depois e desvio de página não aparecem. |
| Orçamento | `collect_daily_ad_budget` ≈ 15.000 anúncios por dia, dividido por grupo de mercado (`markets.GROUPS`), com piso de uma coleta por país por dia (`PRIORITY_KEYWORD_FLOOR`, `_floor_reserve`). | Não há fatia reservada aos nichos sensíveis. |

## 1. Decisões

1. **Área própria, mesmo banco.** "Nichos sensíveis" é uma lente (rota `/sensiveis`, item na Sidebar logo abaixo de Recomendados) sobre os criativos, páginas e produtos já coletados. Nada é duplicado. O que é novo fica em `creative_sensitive`, com uma linha por criativo que bateu em algum nicho sensível.
2. **Um léxico só, no banco.** A tabela `lexicon_terms` passa a ser a fonte dos termos de saúde e de adulto. `ADULT_NICHES`, `HEALTH_NICHES` e os `NICHES` black passam a ser lidos dela: os filtros `adult_niche` e `health_niche` mantêm o nome e devolvem **pelo menos** o que devolvem hoje. `taxonomy.CATEGORIES` continua dono das categorias de produto do v4. As categorias `desempenho_masculino`, `calvicie`, `emagrecimento`, `diabetes_glicemia`, `saude_dor_articular`, `visao_audicao` e `sono_ansiedade` recebem os termos do léxico, gerados por função e nunca copiados à mão. Um termo editado na tela vale para os próximos anúncios e dispara reclassificação.
3. **O conceito liga os idiomas.** Cada termo tem `concept`. "Sal azul", "sal azul" (es) e "blue salt trick" são o mesmo conceito. É isso que sustenta a visão "Lá fora × Brasil".
4. **Multi-rótulo com subnicho.** Um anúncio pode ser ao mesmo tempo emagrecimento e diabetes. O app guarda todos os nichos acima do mínimo e um nicho principal.
5. **Na área sensível nada é escondido como ruído: vira tipo de funil.** Os tipos são loja, formulário de pague na entrega, VSL, advertorial, quiz, presell, infoproduto, WhatsApp, telemedicina, formulário instantâneo e desconhecido. `is_noise` e `exclude_noise` continuam valendo nas outras telas: Recomendados não muda.
6. **WhatsApp acompanhado, sem mexer em `qualified`.** Nova coluna `creatives.sens_tracked`. Ela fica verdadeira no criativo não qualificado (WhatsApp, sem link, formulário instantâneo) que já na gravação bate forte no léxico (pontuação ≥ `min_score` só com o texto do anúncio). Esse criativo ganha miniatura e classificação. As telas gerais não mudam, e a área sensível lista `qualified OR sens_tracked`. Anúncio de catálogo (DPA) continua fora.
7. **O anti-disfarce serve só para comparar.** O normalizador desfaz leet, homóglifos, caractere de largura zero, letras separadas, letras repetidas e letras estilizadas do Unicode. Emoji só soma peso baixo. O texto exibido é sempre o original. Quando um termo só casa depois de desfeito o disfarce, o anúncio ganha o sinal `ofuscacao`, com filtro próprio, porque palavra disfarçada indica oferta agressiva.
8. **Classificação em camadas, com a IA só para os duvidosos.** Fontes, em ordem: texto do anúncio, `link_description`, nome e categoria da página, texto da miniatura (OCR), texto da página de venda e domínio. A regra decide quando a pontuação é ≥ 0,7. Abaixo de 0,35 o anúncio não entra. Entre os dois valores ele fica "duvidoso" e vai para a IA, com teto diário (provedores, `ai_results`, `prompt_version` e `input_hash` do v4). Sem IA ligada, os duvidosos aparecem num filtro próprio.
9. **OCR local, opcional e com teto.** Muitas ofertas escrevem a promessa só na imagem. O RapidOCR (onnxruntime, CPU) roda só nas miniaturas de candidatos (pontuação entre 0,2 e 0,7, ou anúncio sem texto), com teto por dia. Fica **desligado por padrão** até H4 provar que a memória aguenta. Roda na fila `media` (worker-geral, 1.536 MB) e nunca no worker-enrich (768 MB).
10. **Coleta com fatia própria e rodízio por rendimento.**
    - Fatia: 35% de `collect_daily_ad_budget` (≈ 5.250 anúncios por dia) fica reservada às palavras e páginas sensíveis. O que sobrar volta para a coleta geral no mesmo dia.
    - Piso diário, com prioridade de piso:
      - BR e US: 1 coleta por nicho prioritário (6 coletas por dia);
      - os outros 13 países: 1 coleta por dia, alternando entre os 3 nichos prioritários;
      - total de 19 coletas de até 80 anúncios, ≈ 1.520.
    - Frase exata para termo de duas palavras ou mais, se H2 aprovar.
    - Rodízio pelo rendimento das últimas 3 coletas (anúncios sensíveis ÷ vistos):
      - ≥ 30%: a cada 2 dias;
      - de 10% a 30%: a cada 4 dias;
      - abaixo de 10%: a cada 7 dias.
    - Poda: palavra com 3 coletas seguidas e menos de 2 anúncios sensíveis pausa sozinha e é testada de novo em 14 dias.
    - Conta honesta: o dicionário gera de 700 a 900 palavras de coleta, que não cabem num dia. A bola de neve por página (decisão 11) é o caminho mais produtivo. Se o usuário quiser mais volume, a alavanca é `collect_daily_ad_budget` em Configurações, não esta fatia.
11. **Bola de neve por anunciante sensível.**
    - Com 3 ou mais anúncios sensíveis, a página entra em `auto` mesmo sem funil detectado.
    - Ela tem teto próprio de 300 páginas, separado do `auto_pages_limit` geral.
    - Coleta a cada 48 h, com `max_ads` igual aos anúncios ativos vistos + 50% (mínimo 50, máximo 300), dentro da fatia sensível. Com a fatia cheia, vai antes quem tem `sens_ads` maior.
    - Nome de produto descoberto (termo P, ou nome repetido em títulos e páginas de venda) vira palavra de coleta no país onde apareceu e nos países do mesmo idioma, até 20 por dia.
12. **O app detecta risco e nunca ajuda a burlar a Meta.**
    - Ele marca: celebridade, falsa notícia, autoridade médica, promessa de cura, remédio controlado ou GLP-1, antes e depois em emagrecimento, cloaking e desvio de página ([[dicionario-nichos-sensiveis]] §8).
    - Os casos graves ligam `do_not_model`. O criativo continua visível para estudo, mas a modelagem com IA não gera cópia dele. Ela gera um **roteiro em conformidade**: sem promessa de cura, sem nome de remédio, sem celebridade, sem antes e depois, para público de 18 anos ou mais e seguindo a política de saúde e bem-estar da Meta.
    - Não existe função para gerar texto disfarçado, cloaking ou texto feito para "passar" na revisão.
13. **O usuário corrige, o app aprende.** Cada cartão tem os botões "certo", "nicho errado" e "não é sensível". A correção vale na hora para aquele criativo (`category_source = manual`) e vira sugestão de termo negativo ou de termo novo na mineração.

## 2. Contratos compartilhados (todos os subagentes seguem)

### 2.1 Migração `0006_nichos_sensiveis`

**`lexicon_terms`**
- Colunas: `id`, `concept text`, `dimension text` (`nicho|formato|gancho|oferta|publico|risco|funil`), `niche text null` (nicho da árvore; nulo nas dimensões gerais), `key text null` (subnicho, ou a chave da dimensão, por exemplo `capsula`), `lang text` (`pt|es|en|it|fr|de|*`), `term text` (normalizado), `display text` (como foi escrito), `kind text` (`forte|medio|baixo|remedio|truque|produto|ingrediente|negativo|emoji`), `weight real`, `is_prefix bool`, `short_guard bool`, `collect bool`, `exact_phrase bool`, `verified bool default true`, `source text` (`semente|minerado|usuario|coleta`), `active bool default true`, `hits_7d int default 0`, `last_hit_at timestamptz`, `created_at`, `updated_at`.
- `short_guard`: termo de até 3 letras, que só casa no idioma dele ou escrito em maiúsculas.
- `collect`: o termo vira palavra de coleta.
- `exact_phrase`: na coleta, vai com frase exata.
- `verified`: os P\* ficam `false` até alguém conferir.
- Único em (`dimension`, `coalesce(niche,'')`, `lang`, `term`, `kind`). Índices em (`niche`,`key`), `concept` e `active`.

**`lexicon_suggestions`**
- Colunas: `id`, `term`, `display`, `lang`, `niche_guess`, `key_guess`, `kind_guess`, `support int` (quantos criativos), `pages int`, `lift real`, `countries text[]`, `examples int[]` (ids de criativo), `origin text` (`mineracao|feedback|produto`), `status text` (`pendente|aceita|recusada`), `created_at`, `decided_at`.
- Único em (`term`, `lang`, `kind_guess`).

**`creative_sensitive`** (1:1 com `creatives`, só para quem pontuou)
- Identificação e pontuação: `creative_id` PK/FK `on delete cascade`, `niches text[]`, `subniches text[]`, `primary_niche text`, `primary_subniche text`, `score real`, `scores jsonb` (pontuação por nicho), `status text` (`sensivel|duvidoso|fora`).
- Dimensões do filtro: `funnel_type text`, `formats text[]`, `ingredients text[]`, `concepts text[]`, `hooks text[]`, `offer_flags text[]`, `audience text[]`.
- Risco: `risk_flags text[]`, `reg_risk text`, `do_not_model bool default false`, `obfuscated bool default false`.
- Origem do resultado: `matched jsonb` (termo, campo e peso, para o "por que caiu aqui"), `method text` (`regra|ia|manual`), `lexicon_version int`, `ocr_text text`, `ocr_at timestamptz`, `user_verdict text null` (`certo|nicho_errado|nao_sensivel`), `classified_at timestamptz`.
- Índices: GIN em `niches`, `subniches`, `formats`, `ingredients`, `concepts`, `hooks`, `offer_flags`, `audience` e `risk_flags`. Btree em `primary_niche`, `funnel_type`, `status` e `score desc`.

**`creatives`**
- `sens_tracked bool default false`, com índice parcial em `where sens_tracked`.

**`keywords`**
- `sens_niche text null`, `sens_key text null`, `source text default 'manual'` (`manual|semente|dicionario|produto|minerado`), `exact_phrase bool default false`, `ads_sensitive_total int default 0`, `recent_yield real null` (rendimento das últimas 3 coletas), `zero_runs int default 0`, `auto_paused_at timestamptz null`.

**`pages`**
- `sens_niches text[] default '{}'` (GIN), `sens_ads int default 0`, `sens_promoted_at timestamptz null`.

**`products`**
- `sens_niches text[] default '{}'` (GIN), `sens_primary text null`.

**`landing_pages`**
- `funnel_type text null`, `funnel_signals jsonb null`, `sens_niches text[] default '{}'`. Serve para o desvio de página: anúncio de um nicho que leva a uma página de outro.

**`concept_markets`**
- Colunas: `concept`, `niche`, `country`, `ads_active int`, `creatives int`, `pages int`, `first_seen date`, `last_seen date`, `updated_at`.
- Único em (`concept`, `country`).

**Downgrade:** remove tudo isso sem tocar nos dados que já existiam.

### 2.2 Configurações novas (em `SETTINGS_DEFAULTS_STATIC` + `SettingMeta`, grupo **Nichos sensíveis**)

**`sensitive_collect`**

| Campo | Padrão |
|---|---|
| `enabled` | true |
| `daily_share_pct` | 35 |
| `market_weights` | `{br: 40, us: 20, latam: 20, europe: 15, others: 5}`, nos mesmos grupos de `markets.GROUPS` |
| `floor_by_niche_countries` | `["BR", "US"]` |
| `floor_rotating` | true |
| `floor_max_ads` | 80 |
| `default_max_ads` | 100 |
| `yield_intervals_days` | `{alto: 2, medio: 4, baixo: 7}` |
| `exact_phrase_multiword` | false (vira true se H2 aprovar) |
| `max_auto_pages` | 300 |
| `promote_min_sensitive_ads` | 3 |
| `page_interval_h` | 48 |
| `max_auto_keywords_day` | 20 |
| `prune_after_runs` | 3 |
| `prune_min_sensitive` | 2 |
| `prune_retry_days` | 14 |
| `track_whatsapp` | true |
| `footprint_keywords` | false (vira true se H7 aprovar) |

**`sensitive_classify`**

| Campo | Padrão |
|---|---|
| `min_score` | 0,7 |
| `ai_low` | 0,35 |
| `ai_enabled` | false |
| `ai_daily_max` | 200 |
| `ocr_enabled` | false |
| `ocr_daily_max` | 3000 |
| `ocr_band` | `[0,2, 0,7]` |
| `field_weights` | `{ad: 1,0, link_description: 0,9, page_name: 0,8, ocr: 0,8, landing: 0,7, domain: 0,6, page_category: 0,5}` |
| `negative_penalty` | 0,5 |
| `hide_do_not_model` | false |

**`sensitive_countries`**
- `["BR", "US", "CA", "GB", "AU", "MX", "CO", "CL", "PE", "AR", "ES", "PT", "IT", "FR", "DE"]`.
- Idioma de coleta por país: pt (BR, PT), en (US, CA, GB, AU), es (MX, CO, CL, PE, AR, ES), it, fr, de.

**`lexicon_version`**
- Interno e sem tela: um inteiro que sobe a cada mudança no léxico. Invalida o cache do casador e marca os criativos para reclassificar.

### 2.3 Funções puras (pacote novo `adspy/lexicon/`)

**`normalize.deobfuscate(text: str) -> tuple[str, bool]`**
- Devolve o texto normalizado (sem acento, minúsculo, com os disfarces desfeitos) e se algum disfarce foi desfeito.
- **`normalize.normalize_term(term) -> str`** aplica a mesma regra ao termo do léxico.
- Os casos do [[dicionario-nichos-sensiveis]] §10 viram testes, inclusive os que **não** podem casar ("50+", "kit 2x1", "COVID-19", "a e i o u", "vendedor", "editora").

**`match.compile_lexicon(rows) -> Lexicon`** e **`match.match_terms(text_norm, lexicon, *, lang, field) -> list[Hit]`**
- `Hit`: `term_id`, `concept`, `dimension`, `niche`, `key`, `kind`, `weight`, `field`, `via_deobfuscation`.
- Casa só palavra inteira, com prefixo onde `is_prefix`. Respeita `short_guard`.
- O `Lexicon` fica em cache por `lexicon_version`.
- Desempenho exigido: 10.000 textos por minuto num núcleo. Usar um único regex alternado por idioma, ou Aho-Corasick puro em Python; não usar biblioteca nativa nova sem necessidade.

**`classify.classify_sensitive(fields, lexicon, cfg, *, lang) -> SensitiveResult`**
- Entrada `fields`: `{ad, link_description, page_name, page_category, ocr, landing, domain}`, com os campos ausentes como `None`.
- Pontuação por nicho: `1 − ∏(1 − peso_termo × peso_campo)` sobre os acertos positivos, contando um acerto por conceito em cada campo. Cada negativo do mesmo nicho tira `negative_penalty`. O resultado fica entre 0 e 1.
- Status pela pontuação:
  - `sensivel`: ≥ `min_score`;
  - `duvidoso`: de `ai_low` até `min_score`;
  - `fora`: abaixo de `ai_low`.
- Saída: `niches` (todos ≥ `min_score`, ou o melhor quando o status é duvidoso), `subniches`, `primary_*`, `scores`, `status`, `formats`, `ingredients`, `concepts`, `hooks`, `offer_flags`, `audience`, `obfuscated` e `matched`.
- Exemplos que viram teste:
  - "Truque do sal azul que urologista revela: ereções firmes depois dos 50" → `desempenho_masculino`/`disfuncao_eretil` com pontuação 1,0; conceitos `sal_azul`; ganchos `segredo_revelado`, `autoridade_medica` e `idade`.
  - "3magr3cer sem academia, chama no zap" → `emagrecimento`, `obfuscated = true`.
  - "Ração light para cachorro emagrecer" → `fora`.
  - "Bomba d'água submersa, potência 1/2 cv" → `fora`.
  - Um termo M sozinho no texto do anúncio (0,6) → `duvidoso`. M + B → ≈ 0,72 → `sensivel`.

**`funnel.detect_funnel(destination, landing: dict | None, text_norm, lexicon) -> tuple[str, dict]`**
- Usa os sinais do dicionário §9 e os campos da `LandingPage` (`checkout`, `info_platform`, `vsl_player`, `store_platform`, `text_excerpt`).
- Ordem de desempate: telemedicina > whatsapp > cod_form > quiz > advertorial > presell > vsl > infoproduto > loja > lead_form > desconhecido.

**`risk.risk_flags(result, funnel, landing, text_norm, lexicon) -> dict`**
- Devolve `{flags[], reg_risk, do_not_model, reasons[]}`.
- `reg_risk` = o maior entre `scoring.opportunity.reg_risk(text, category)` e o nível das bandeiras. Não duplicar a regra da ANVISA, só chamar a que existe.
- `remedio_controlado` sai quando há termo R com modificador ("natural", "caseiro", "de pobre", "alternativa", "substitui") ou com funil loja, cod_form, whatsapp ou infoproduto.
- R com funil `telemedicina` dá a bandeira `prescricao_online` (risco médio), e não `remedio_controlado`.
- `do_not_model` = qualquer uma destas bandeiras: `remedio_controlado`, `promessa_cura`, `noticia_falsa`, `celebridade`, `deepfake_suspeito`, `cloaking_suspeito`, `desvio_pagina`.

**`mine.suggest_terms(sens_docs, background_docs, lexicon, *, lang, min_support=5, min_pages=2, min_lift=3.0) -> list[Suggestion]`**
- Usa n-gramas de 1 a 3 palavras dos criativos sensíveis dos últimos 30 dias. Ficam os que aparecem em pelo menos 5 criativos de pelo menos 2 páginas, com lift ≥ 3 contra os criativos não sensíveis do mesmo idioma, e que ainda não estão no léxico nem na lista de palavras vazias.
- Candidatos a produto: palavra com inicial maiúscula repetida em títulos e no `<title>` das páginas de venda de 2 ou mais anunciantes.

**`concepts.cross_market(rows, today) -> list[Gap]`**
- Status:
  - `so_fora`: 2 ou mais países de fora com 10 ou mais anúncios ativos no total, e zero no Brasil;
  - `chegando`: apareceu no Brasil há menos de 30 dias e lá fora 60 dias antes ou mais;
  - `presente`;
  - `saturado_br`: 50 ou mais anúncios ativos e 15 ou mais anunciantes no Brasil.
- Também calcula `gap_days` = diferença entre a primeira vez lá fora e no Brasil.

**`coverage.matrix(session, since) -> list[Cell]`**
- Uma célula por nicho × país, com: palavras ativas, palavras pausadas, coletas em 24 h, anúncios vistos, anúncios sensíveis novos e último erro.

### 2.4 Rotas novas

**`GET /sensitive/creatives`**
- Mercado: `market` (`br|exterior|tudo`), `countries[]`, `lang[]`.
- Classificação: `niche[]`, `subniche[]`, `status[]` (`sensivel`, e `duvidoso` só quando pedido), `min_score`.
- Dimensões: `funnel[]`, `format[]`, `ingredient[]`, `concept[]`, `hook[]`, `offer[]`, `audience[]`.
- Risco: `risk[]`, `max_reg_risk`, `hide_do_not_model`, `obfuscated`, `cloaker`.
- Mídia e plataforma: `media_type[]` (`video|imagem|carrossel`), `platform[]`, `checkout[]` (plataforma de checkout ou de loja), `has_vsl`.
- Desempenho: `min_days_active`, `max_days_active`, `min_replicas`, `min_active_ads`, `min_page_sens_ads`, `growth_min`, `badge[]`.
- Preço e data: `min_price_brl`, `max_price_brl`, `new_since` (`hoje|7d|30d`).
- Texto, ordem e páginas: `q`, `sort` (`score|recentes|dias_ativo|variacoes|crescimento|anunciantes`) e paginação.
- Reusa `CreativeFilters` de `_creative_filters.py`, acrescentando um bloco `sensitive`. Não é uma cópia dos filtros.
- Lista `qualified OR sens_tracked`.

**`GET /sensitive/facets`**
- Recebe os mesmos parâmetros. Devolve a contagem de cada valor de cada filtro, já respeitando os outros filtros, para os chips mostrarem números.
- `GROUP BY` sobre `unnest`, com cache de 5 min por conjunto de filtros. Meta: menos de 800 ms com 200 mil criativos.

**`GET /sensitive/offers`**
- Agrupa por produto e página de venda: criativos, anunciantes, países, primeira e última vez vista, preço em BRL, funil e checkout.

**`GET /sensitive/advertisers`**
- Páginas com `sens_ads`, nichos, países, estado de acompanhamento e ação "acompanhar".

**`GET /sensitive/angles`**
- Ranking de conceitos T e P por nicho × mercado: anúncios ativos, crescimento em 7 dias e países.

**`GET /sensitive/gaps`**
- A saída de `cross_market`, que alimenta a visão "Lá fora × Brasil".

**`GET /sensitive/coverage`**
- A matriz de `coverage.matrix`.

**`POST /sensitive/creatives/{id}/feedback`**
- Corpo `{verdict: certo|nicho_errado|nao_sensivel, niche?, subniche?}`.

**`GET /creatives/{id}`**
- Ganha o bloco `sensitive` (resultado, `matched` e bandeiras com motivo).

**Léxico**
- `GET /lexicon/tree`: nichos → subnichos, com o número de termos e de anúncios.
- `GET|POST|PATCH|DELETE /lexicon/terms`: filtros `niche`, `key`, `lang`, `kind`, `source`, `verified` e `q`.
- `GET /lexicon/suggestions`, `POST /lexicon/suggestions/{id}/accept` (corpo: `niche`, `key`, `kind`, `collect`) e `POST /lexicon/suggestions/{id}/reject`.
- `POST /lexicon/test`: recebe um texto e devolve o que o classificador acharia.
- `POST /lexicon/reclassify`: enfileira a reclassificação.

**Configurações**
- `GET/PUT` das três configurações novas, pelo mecanismo de settings que já existe.

### 2.5 Tarefas na fila

| Tarefa | Fila | Quando roda | O que faz |
|---|---|---|---|
| `classify_sensitive` | compute | Depois de cada `upsert` em lote, depois de enriquecer a página de venda, depois do OCR e da IA, e quando muda o `lexicon_version` (em lotes de 2.000) | Grava `creative_sensitive` e atualiza `pages.sens_*`, `products.sens_*` e `landing_pages.funnel_type`. Chama a bola de neve sensível e soma `hits_7d`. |
| `ocr_thumb` | media | Só com `ocr_enabled` | Lê a miniatura que já está no disco e grava `ocr_text`. Respeita `ocr_daily_max` e depois enfileira `classify_sensitive`. |
| `ai_classify_sensitive` | analyze | Só com `ai_enabled` | Classifica os duvidosos (`task = "sensitive_classify"` em `ai_results`). A saída em JSON é validada e entra no teto e no gasto do mês do v4. |
| `sensitive_keywords_sync` | ops | Diária | Cria e atualiza `keywords` a partir do léxico (`collect = true`, só P verificados) e dos produtos descobertos. Aplica a poda e o rodízio. |
| `mine_lexicon` | compute | Semanal (domingo de madrugada) | Gera `lexicon_suggestions` a partir da mineração e das correções do usuário. |
| `rollup_concepts` | compute | Diária | Atualiza `concept_markets`. |

O agendador (`jobs/scheduler.py`) ganha a fatia sensível, o piso por nicho × país e o rodízio por rendimento. O piso entra pelo mesmo mecanismo de `_floor_reserve`, sem criar outro.

### 2.6 Tela `/sensiveis` (contrato de interface)

**Topo**
- Seletor **Brasil / Exterior / Tudo**, com chips de país (bandeira e contagem).
- Abas: **Desempenho masculino**, **Calvície**, **Emagrecimento**, **Outros sensíveis** e **Todos**.
  - "Outros sensíveis" abre os demais nichos agrupados como na árvore do dicionário §1.
- Abaixo, chips de subnicho com contagem.

**Painel de filtros**
- Lateral e recolhível no computador, em gaveta no celular. Toda opção mostra a contagem que vem de `/facets`.
- Grupos:
  - Funil, Formato, Ingrediente, Ângulo/mecanismo, Gancho, Oferta e Público;
  - Preço (R$), Dias ativo, Variações, Anúncios ativos do anunciante;
  - Checkout/plataforma, Mídia, Plataforma, Idioma;
  - Risco (bandeiras e nível);
  - os interruptores "Esconder não modelar", "Só disfarçados", "Incluir duvidosos", "Novos hoje / 7 dias" e "Em alta".
- O estado dos filtros fica na URL, para poder salvar nos favoritos.

**Visões**
- **Criativos**: cartão com miniatura, nicho e subnicho, funil, país, dias ativo, variações, bandeiras de risco, "por que caiu aqui" (termos que bateram) e os botões certo / nicho errado / não é sensível.
- **Ofertas**.
- **Anunciantes**: com o botão acompanhar.
- **Ângulos e mecanismos**.
- **Lá fora × Brasil**: conceitos "só lá fora", "chegando" e "saturado no Brasil", com dias de atraso e exemplos.
- **Cobertura**: matriz nicho × país, mostrando onde a coleta está fraca.
- **Dicionário**: árvore, termos, sugestões com aceitar/recusar, campo "testar um texto" e botão reclassificar.

**Regras**
- Cartão com `do_not_model` mostra o selo "não modelar" e o motivo. O botão de modelar vira "Roteiro em conformidade".
- Estados de carregamento, vazio, erro e "sem dados ainda" usam os componentes de UX do v4, com texto específico.
- Linguagem simples, sem jargão.

## 3. Pontos a medir antes de ligar de vez

Cada ponto tem dono, e o resultado vai para o relatório da entrega (`wiki/plano/v5-nichos-sensiveis/entrega-NX.md`).

| # | Pergunta | Como medir | Regra de decisão | Dono |
|---|---|---|---|---|
| H1 | A busca da Biblioteca de Anúncios acha anúncio com palavra disfarçada ("3magrecer") quando a busca é "emagrecer"? | 5 termos, comparando os textos que voltam. | Esperado: não acha. Então a bola de neve por página é o caminho principal para os disfarçados, e isso fica registrado. | N2 |
| H2 | `search_type=keyword_exact_phrase` funciona no coletor atual e traz menos lixo? | 10 termos de 2 ou mais palavras, nos dois modos: anúncios vistos e % sensível. | Liga `exact_phrase_multiword` se o % sensível subir 10 pontos ou mais sem perder mais de 30% do volume sensível. | N2 |
| H3 | Quanto cada um dos 15 países rende? | Anúncios sensíveis por coleta, em 7 dias. | País com rendimento abaixo de 5% entra no relatório com sugestão de peso menor. O ajuste é manual, nada automático. | N6 |
| H4 | O OCR cabe no worker-geral? | Pico de memória e tempo por miniatura, com mídia e IA rodando juntas. | Liga só se o pico extra ficar em até 400 MB e o tempo em até 1,5 s. Senão continua desligado e o resto do plano segue igual. | N3 |
| H5 | A regra acerta com anúncios reais? | 100 anúncios (50 do Brasil e 50 de fora) conferidos pelo usuário na tela com os botões de correção. | Precisão de pelo menos 85%. Abaixo disso, a mineração e os negativos são revistos antes de ligar a IA. | N6 com o usuário |
| H6 | Quanto custa a IA para os duvidosos? | Média de duvidosos por dia × custo por chamada. | O teto de 200 por dia tem que caber no gasto mensal configurado no v4. Senão, o teto baixa. | N3 |
| H7 | Palavras de pegada ("pague na entrega", "chama no zap", "pago contra entrega", "cash on delivery") trazem anúncios sensíveis? | 3 coletas por país. | Só ficam ligadas (`footprint_keywords`) se 20% ou mais dos anúncios forem sensíveis. | N2 |
| H8 | Quanto o WhatsApp pesa? | Anúncios sensíveis com destino WhatsApp por dia e o disco das miniaturas deles. | Acima de 1.500 por dia, criar teto diário para `sens_tracked`. | N2 |

## 4. Tarefas e subagentes

Regras para todo subagente:
- é Opus (`model: "opus"` explícito na chamada) e trabalha só nos arquivos da sua área;
- roda os testes no **seu banco de testes próprio** (`adspy_test_a` a `adspy_test_e`) e não faz commit;
- lê antes este plano, o [[dicionario-nichos-sensiveis]] e as seções 2.x do [[plano-v4-inteligencia-de-oportunidades]];
- escreve o código no estilo do arquivo ao redor;
- entrega um relatório em `wiki/plano/v5-nichos-sensiveis/entrega-NX.md` com o que fez, os testes, os pontos H medidos e as pendências.

O orquestrador atualiza `wiki/estado-atual.md` e `wiki/log.md` ao fim de cada etapa.

| # | Área | Subagente | Depende de | Arquivos principais |
|---|---|---|---|---|
| N0 | Fundação: migração 0006, modelos, configurações (backend e grupo na tela), `normalize` e `match`, transcrição do dicionário para a semente com carga idempotente, filtros `adult_niche` e `health_niche` lendo o léxico (com teste de não regressão), termos do léxico gerados para as categorias do v4 | Opus "fundação" (banco `a`) | — | `alembic/versions/0006_*`, `models/*`, `adspy/lexicon/normalize.py`, `adspy/lexicon/match.py`, `seeds/lexicon_sensitive.py`, `seeds/data.py`, `settings_meta.py`, `taxonomy.py` (só a ligação com o léxico), `_creative_filters.py` (só as duas condições), `pages/Settings.tsx` (grupo), `lib/types.ts` (SettingGroup) |
| N1 | Classificação: `classify`, `funnel`, `risk`, tarefa `classify_sensitive`, `sens_tracked` na gravação, `sens_*` em páginas, produtos e páginas de venda, conjunto de teste com cerca de 120 casos | Opus "classificação" (banco `b`) | N0 | `adspy/lexicon/classify.py`, `funnel.py`, `risk.py`, `adspy/lexicon/tasks.py`, `ingest/upsert.py` (só `sens_tracked` e o enfileiramento), `jobs/handlers.py` (registrar o módulo), `tests/fixtures/sensitive_cases.jsonl` |
| N2 | Coleta: `sensitive_keywords_sync`, fatia, piso e rodízio no agendador, frase exata em `build_url`, bola de neve sensível, assinaturas novas (cada uma conferida em pelo menos 2 páginas reais; a que não for confirmada fica de fora), poda, `ads_sensitive_total`, `coverage.matrix`, H1, H2, H7 e H8 | Opus "coleta" (banco `c`) | N0 | `jobs/scheduler.py`, `collector/meta_browser.py` (`build_url`), `ingest/tasks.py`, `enrich/snowball.py`, `seeds/data.py` (`_SIGNATURES`), `adspy/lexicon/keywords.py`, `adspy/lexicon/coverage.py` |
| N3 | OCR e IA: `adspy/media/ocr.py` (RapidOCR como dependência opcional `ocr`, com import preguiçoso), tarefa `ocr_thumb`, `ai_classify_sensitive` (provedores, `ai_results`, teto), prompt de roteiro em conformidade e bloqueio de cópia para `do_not_model` na modelagem, H4 e H6 | Opus "ocr-ia" (banco `d`) | N0 | `adspy/media/ocr.py`, `adspy/media/tasks.py` (registrar), `adspy/modeling/sensitive_ai.py`, `adspy/modeling/` (só o bloqueio e o prompt novo), `pyproject.toml` (extra `ocr`) |
| N4 | Mineração e comparação: `mine`, `concepts`, tarefas `mine_lexicon` e `rollup_concepts`, sugestões vindas das correções do usuário | Opus "mineração" (banco `b`) | N1 | `adspy/lexicon/mine.py`, `adspy/lexicon/concepts.py`, `adspy/lexicon/tasks.py` (só as duas tarefas) |
| N5 | API e telas: rotas `/sensitive/*` e `/lexicon/*`, bloco `sensitive` em `/creatives/{id}`, registro das rotas, tipos, tela `/sensiveis` com as 7 visões, item na Sidebar | Opus "telas" (banco `e`) | N1, N2 (N3 e N4 podem chegar depois: a tela mostra "ainda sem dados") | `api/routes/sensitive.py`, `api/routes/lexicon.py`, `api/routes/creatives.py` (só o bloco), `api/main.py` ou registro de rotas, schemas, `pages/Sensitive.tsx`, `components/sensitive/*`, `components/layout/Sidebar.tsx`, `App.tsx`, `lib/api.ts`, `lib/types.ts` |
| N6 | Revisão, integração e regressão: migração no banco real, critérios de aceite, preparo da amostra H5 para o usuário, H3 | orquestrador + Opus "qa" (banco `e`, depois do N5) | N1–N5 | testes, `alembic upgrade head`, ruff, tsc, eslint, build, conferência visual |

Paralelismo: N0 sozinho → N1, N2 e N3 em paralelo → N4 e N5 em paralelo → N6.

## 5. Critérios de aceite

- **Migração e build:** `alembic upgrade head` e `downgrade -1` funcionam no banco real. Suíte inteira verde, `ruff` limpo, `tsc`, `eslint` e `npm run build` ok.
- **Normalizador:** todos os casos do dicionário §10 passam, inclusive os que não podem casar.
- **Classificação:**
  - no conjunto de cerca de 120 casos (pt, es, en, com disfarces e negativos), precisão ≥ 90% e cobertura ≥ 85% no nicho principal;
  - na amostra real H5, precisão ≥ 85%.
- **Sem regressão:** os filtros `adult_niche` e `health_niche` devolvem pelo menos o que devolviam antes, nos mesmos dados. As telas gerais e Recomendados mostram o mesmo número de itens de antes.
- **Coleta:**
  - o orçamento diário (`collect_daily_ad_budget`) nunca é ultrapassado além do que já se tolera hoje (um `max_ads`);
  - cada um dos 15 países recebe pelo menos 1 coleta sensível por dia;
  - BR e US recebem 1 por nicho prioritário.
- **WhatsApp e funis:** anúncios com WhatsApp e de infoproduto aparecem na área sensível com o tipo de funil certo. Os de telemedicina aparecem como `telemedicina`.
- **Tela `/sensiveis`:** abre com as 7 visões, os chips com contagem e os filtros na URL. A correção do usuário muda o cartão na hora. "Testar um texto" no Dicionário mostra os termos que bateram.
- **Risco:** um criativo com `do_not_model` não gera cópia na modelagem. Gera roteiro em conformidade, e o motivo aparece no cartão.
- **OCR e IA:** com OCR e IA desligados, tudo funciona. Com eles ligados, os tetos diários são respeitados e o gasto aparece no total do mês.

## 6. Fora do escopo

- Qualquer coisa para burlar a revisão da Meta: cloaking, gerador de texto disfarçado, "versão que passa".
- TikTok, Google e outras bibliotecas de anúncios.
- Login em redes de afiliados (ClickBank, Hotmart etc.) para puxar dados de venda.
- Reconhecimento facial de celebridades. A bandeira `celebridade` sai do texto, do OCR ou da IA, e `deepfake_suspeito` só da IA ou do usuário.
- Quebra demográfica nova da UE. Usa só o alcance da UE que o v4 já tem.
- Coleta de preço de fornecedor.

## 7. Fontes da pesquisa (23/10/2026)

- Política da Meta para saúde e bem-estar: [transparency.meta.com](https://transparency.meta.com/policies/ad-standards/restricted-goods-services/health-wellness). Resumo de 2026 das restrições: [Accelerated Digital Media](https://www.accelerateddigitalmedia.com/insights/guide-to-social-media-health-ad-restrictions-2026/).
- "Mounjaro de pobre" e "Mounjaro Natural" proibido pela Anvisa: [Correio](https://www.correio24horas.com.br/saude/mounjaro-de-pobre-saiba-mais-sobre-o-golpe-de-emagrecimento-que-ganhou-fama-na-internet-0126) e [Estado de Minas](https://www.em.com.br/emfoco/2026/01/07/alerta-diferenca-entre-mounjaro-e-ozempic-vai-alem-da-formula-e-pode-mudar-totalmente-seus-resultados-de-emagrecimento/).
- Truques do sal rosa e do sal azul, apresentadores feitos por IA, falso "FDA Approved" e uso do nome do Dr. Oz: [MalwareTips](https://malwaretips.com/blogs/pink-salt-trick-for-weight-loss-scam/), [MalwareTips (Dr. Oz)](https://malwaretips.com/blogs/?p=390860), [Factually](https://factually.co/fact-checks/health-fitness/alternatives-to-salt-trick-for-similar-benefits-9c15bc) e [WeightLossRankings](https://www.weightlossrankings.org/research/blue-salt-trick-for-weight-loss).
- Nutra na América Latina e órgãos reguladores (COFEPRIS, INVIMA): [AffMaven](https://affmaven.com/es/latam-affiliate-arbitrage/). É fonte promocional e deve ser usada com cuidado.
