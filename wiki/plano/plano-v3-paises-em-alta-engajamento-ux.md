---
tipo: plano
atualizado: 2026-10-07
tags: [plano, v3, pais, em-alta, engajamento, pagina-de-venda, ux, filtros, dropshipping, adminer]
fontes: [auditoria do código em app/, banco real em 07/10/2026, adminer.pro, adminer.pro/dropshipping, adminer.pro/produtos-digitais]
---

# Plano v3 — País de verdade, "Em alta", engajamento, página de venda e UX dos filtros

> Resultado da auditoria de 07/10/2026 feita sobre o app construído nas fases F1–F5 ([[app-construido-guia-e-arquitetura]]), comparado com as três páginas da Adminer (início, dropshipping e produtos digitais). Objetivo do usuário: **achar criativos ativos em alta, por país, com foco em dropshipping de ofertas agressivas (sem deixar de ter todo o resto), ver engajamento quando existir e a página de destino de cada anúncio, com filtros que funcionam e uma interface organizada.**

Este plano é a **Fase 6 (F6)** do [[plano-de-implementacao]], detalhada em seis blocos (F6-A a F6-F). Segue as mesmas regras do plano v2: código em inglês, textos em português, nada de número inventado ([[analise-critica-e-decisoes-v2]]).

---

## 1. O que a auditoria encontrou

### 1.1 O que já funciona (conferido com o app ligado e o banco real)

| Função | Situação | Prova |
| :--- | :--- | :--- |
| Filtro de país na API | **Funciona** (`country=BR,US` com `overlap` no array `creatives.countries`) | `GET /api/creatives?country=BR` → 2.864; sem país → 2.875 |
| Filtro de país na tela | Existe (seleção única no topo da barra) | `FilterBar.tsx`, opções vêm de `/api/meta/options` (hoje: BR, MX, US) |
| Só anúncios ativos | Padrão da grade é `status=active` | `creatives.py` |
| Selos e nota (campeão, ascensão, validado) | Funcionam; abas rápidas Campeões / Em ascensão / Validados / Todos / Acervo | 108 campeões, 22 em ascensão, 285 validados, 2.460 em teste (ativos e qualificados) |
| Página de destino | Lida e mostrada: domínio, checkout, plataforma de loja/infoproduto, player de VSL, preço, captura de tela, suspeita de cloaker | 580 páginas `ok`, 48 `failed`; cartão mostra domínio + etiquetas do funil; dossiê tem aba Funil |
| Filtros de funil (checkout, plataforma, player) | Funcionam | Opções reais: Yampi, Shopify Checkout, Mercado Pago, Stripe; Hotmart, Kiwify; Shopify, WooCommerce, Nuvemshop; PandaVideo, VTurb, Vimeo, YouTube |
| Dias ativo, variações, páginas copiando, favoritos, coleções, receitas | Funcionam | Testes automáticos (922) e conferência manual |

### 1.2 O que **não** funciona como o usuário espera

1. **"Por país" hoje é "por país da busca", e só o Brasil está ligado.**
   - O país do criativo é o país usado na busca da Biblioteca de Anúncios, não o país-alvo real do anúncio. A Meta não entrega o país-alvo de anúncios comerciais fora da União Europeia: o campo `targeted_or_reached_countries` veio vazio em **5.170 de 5.170** anúncios do banco.
   - Só as 17 palavras-chave BR estão ativas; as 5 de US e 5 de MX estão **desligadas** desde a semente. Resultado: `country=US` e `country=MX` devolvem **0**. O filtro "funciona", mas não tem dado.
   - **11 criativos qualificados e ativos estão sem país** porque vieram da página `watch` coletada com `country=ALL`. Eles nunca aparecem em nenhum filtro de país.
   - A lista de países do filtro só mostra países que já têm criativo; não dá para escolher Argentina, Colômbia, Chile ou Peru (foco "Drop Latam" da Adminer).

2. **"Em alta" existe só em parte.**
   - A ordenação **"Maior crescimento"** aparece na tela, mas no back-end cai na ordenação por nota (`_order_by`: "growth, que ainda não tem série própria"). É um botão que mente.
   - Não há visão "novos nas últimas 24/48 h com muitas variações" (a aba Quentes é por produto e usa temperatura; o painel Hoje mostra até 12 "em ascensão").

3. **Engajamento: zero.** Não existe curtida, comentário nem compartilhamento, e nem pode existir pela Biblioteca de Anúncios (ver [[como-a-adminer-funciona]] §2). Mas o JSON bruto da Meta traz dados que **não estão sendo aproveitados**:
   - `impressions_with_index.impressions_text` (faixa, ex.: "400 mil a 450 mil") e `impressions_index` em **473 de 5.170** anúncios (9 %);
   - `total_active_time` (segundos no ar) em **293**;
   - `reach_estimate` e `spend` em só 2 (anúncios regulados pela União Europeia; não contam).
   - `page_like_count` (curtidas da **página**) já é gravado e não aparece no cartão.

4. **Página de destino**: aparece, mas falta ação rápida (abrir a página de venda a partir do cartão), falta filtro "só com página de venda lida", 48 páginas com falha sem botão de repetir em lote, assinaturas de VTEX, Wix e CartPanda ausentes, e a leitura de preço erra em páginas de catálogo (já anotado em [[resultado-fases-1-a-5-execucao]]).

5. **UX dos filtros**: a barra mistura filtros de negócio (país, formato, situação) com filtros de trabalho (só com anatomia, só com transcrição, coleção) num painel único de 15 campos; não há "tipo de oferta" (dropshipping × infoproduto), não há nicho, os nomes de formato vindos do banco aparecem em inglês (`PAGE_LIKE`, `DPA`, `DCO`), e a chave "Mostrar não qualificados" ocupa o lugar mais nobre da segunda linha. Filtros ativos de país/formato/selo não viram "chips" (só os de página, produto, concorrente e data).

### 1.3 O que a Adminer mostra e nós ainda não temos (pelas três páginas)

| Adminer | Nós hoje | Decisão |
| :--- | :--- | :--- |
| Filtro por país com foco em Brasil + Colômbia, Chile, México, Peru ("Drop Latam") e anúncios internacionais (EUA, Europa) | Só BR com dados | **Fazer** (F6-A): 15 mercados em 4 grupos, coletados desde a semana 1 |
| "Criativos poderosos" / anúncios mais quentes | Abas por selo; "crescimento" não implementado | **Fazer** (F6-B) |
| "Lojas vencedoras" (lojas/páginas que mais anunciam) | Tela Concorrentes exige cadastro manual; não há ranking de páginas | **Fazer** (F6-D) |
| Curtidas, comentários, compartilhamentos (via extensão no feed) | Nada | **Parcial**: faixa de impressões e tempo no ar (F6-C); extensão fica opcional (F6-C2) |
| Plataformas: Facebook, Instagram, YouTube, TikTok | Facebook + Instagram (plataformas do anúncio) | **Não fazer** agora: TikTok/YouTube são outra coleta |
| Adminer Trends (visitas, idade, gênero) | Nada | **Não fazer**: dado comprado de terceiro |
| Importar produto para Shopify, Central de fornecedores | Nada | **Não fazer**: fora do objetivo (modelar criativos) |
| Gerador de copy com IA | Bancada de Modelagem (anatomia + roteiro) | Já temos (melhor) |
| Esteira de testes | Esteira | Já temos |

---

## 2. Decisões deste plano (o usuário pode rever)

1. **País = mercado onde o anúncio foi encontrado.** É o mesmo que a Adminer faz na prática; a Meta não dá o país-alvo real fora da UE. A interface passa a chamar o filtro de **"Mercado"** e explica isso num tooltip.
2. **Internacional é objetivo central, não extra** (pedido do usuário em 07/10/2026: "quero pegar coisas internacionais também, assim como a Adminer faz"). Mercados em quatro grupos, todos coletados desde a semana 1:
   - **Brasil** (BR).
   - **Estados Unidos e inglês** (US, CA, UK, AU): dropshipping global em Shopify, ClickFunnels, Systeme, ClickBank, Digistore24.
   - **LATAM / espanhol** (MX, CO, CL, PE, AR): o "Drop Latam" da Adminer; checkouts Dropi, Shopify, Hotmart, Mercado Pago, pagamento contra entrega.
   - **Europa** (PT, ES, IT, DE, FR): aqui a Meta é obrigada por lei (DSA) a mostrar **país-alvo real, alcance por país e faixa de idade/gênero** de cada anúncio. É o único lugar onde "país" e "alcance" são dados de verdade, e o app passa a guardar isso quando vier (tarefa A-07).
   **Prioridade definida pelo usuário (07/10/2026): Estados Unidos e LATAM.** Europa e os outros países de língua inglesa (CA, UK, AU) ficam para a semana 2, com peso baixo, e podem ser desligados em Configurações.
   Cada mercado tem palavras-chave e pegadas de plataforma no idioma certo. O orçamento diário (15.000 anúncios) é dividido por grupo com pesos padrão **BR 40 %, Estados Unidos 25 %, LATAM 25 %, Europa + outros 10 %**, ajustável em Configurações. Mercado sem resultado por 7 dias vira aviso na aba Saúde, não some.
3. **Engajamento honesto**: mostramos só o que a Meta entrega (faixa de impressões, tempo no ar, curtidas da página). Quando não existe, aparece "sem dado", nunca zero. Curtidas e comentários de verdade só com a extensão (opcional, F6-C2).
4. **"Em alta"** = crescimento real de variações nas últimas 72 h / 7 dias usando `creative_snapshots`, que já existem desde a F2.
5. **"Ofertas agressivas"** vira uma **receita pronta e uma aba rápida**: vídeo + checkout de dropshipping (Yampi, CartPanda, Shopify, Appmax, Vega) + 5 ou mais variações + entre 3 e 45 dias no ar + gatilhos de urgência no texto (pagamento na entrega, frete grátis, últimas unidades, compre 1 leve 2, 50 % off).

---

## 3. Tarefas por bloco

Formato igual ao do [[plano-de-implementacao]]: `[ ]` tarefa, arquivos, critério de aceite. Marcar `[x]` ao concluir e registrar no [[log]].

> **Execução (07/10/2026):** blocos A a E concluídos e conferidos; F-01 e F-02 feitos. Ficaram abertos: **C-05** (extensão do Chrome, opcional, só se o usuário pedir), **F-03** e **F-04** (medidas que precisam de 7 dias de coleta nos mercados novos). Ressalvas do que foi entregue: em A-07 o dossiê mostra alcance total e por país da Europa, sem a quebra por idade e gênero; em F-02 a conferência no navegador usou Brasil (com dado) e Estados Unidos (ainda vazio), porque nenhum mercado internacional tem anúncio coletado ainda. Detalhes em [[resultado-fase-6-execucao]], no [[log]] e em [[estado-atual]].

### F6-A — País de verdade (prioridade 1)

- [x] **A-01 Ligar os mercados internacionais.** Ativar as palavras-chave US e MX existentes e semear os 14 mercados restantes, cada um com 6 a 10 termos no idioma local:
  - **inglês** (US, CA, UK, AU): "free shipping today", "cash on delivery", "buy 1 get 1", "50% off today only", "limited stock", "money back guarantee", "as seen on", "viral";
  - **espanhol** (MX, CO, CL, PE, AR, ES): "pago contra entrega", "envío gratis", "paga al recibir", "últimas unidades", "2x1", "garantía", "oferta por tiempo limitado";
  - **português de Portugal** (PT): "entrega grátis", "pague na entrega", "últimas unidades";
  - **italiano** (IT): "pagamento alla consegna", "spedizione gratuita", "ultimi pezzi"; **alemão** (DE): "Nachnahme", "kostenloser Versand", "nur heute"; **francês** (FR): "paiement à la livraison", "livraison gratuite", "dernières pièces".
  - Pegadas de plataforma por grupo: `myshopify`, `cartpanda`, `yampi`, `appmax` (BR); `shopify`, `clickfunnels`, `systeme.io`, `clickbank`, `digistore24` (inglês/Europa); `dropi`, `shopify`, `hotmart` (LATAM); `hotmart`, `kiwify` (BR/PT).
  - Arquivos: `seeds/data.py`, migração de dados (inserir só o que não existe), `format.ts` (nomes e bandeiras dos 15 países).
  - Aceite: `GET /api/creatives?country=US`, `?country=MX`, `?country=ES` devolvem mais de 0 depois de 2 dias de coleta; `/api/meta/options.countries` lista os 15 mercados com contagem.
- [x] **A-07 Aproveitar os dados ricos da Europa.** Para anúncios que a Meta mostra na UE (campos `targeted_or_reached_countries`, `reach_estimate`/`eu_total_reach`, `age_country_gender_reach_breakdown` no JSON bruto): gravar países-alvo reais em `ads.target_countries`, alcance total em `ads.eu_reach`, e no criativo `countries` passa a ser a **união** do mercado da busca com os países-alvo reais (marcados como "confirmado pela Meta" no dossiê). Dossiê ganha bloco "Alcance na Europa (dado da Meta)" com alcance e faixa de idade/gênero. Nada disso é estimado para fora da UE.
  - Arquivos: `collector/parse.py`, `ingest/upsert.py`, migração, `schemas/creatives.py`, `CreativeDossier`.
  - Aceite: fixture com anúncio da UE grava os campos; anúncio BR fica com `target_countries = null`.
- [x] **A-08 Idioma do criativo.** Detectar o idioma do texto do anúncio (biblioteca leve, sem IA paga) em `creatives.language`; filtro "Idioma" em "Mais filtros → Mercado" (um anúncio em português achado nos EUA é oferta para brasileiros nos EUA, caso comum em infoproduto).
  - Aceite: `?language=es` só devolve criativos em espanhol; teste com 5 textos.
- [x] **A-09 Receitas internacionais prontas.** Seeds: "Dropshipping EUA agressivo" (US, vídeo, Shopify/ClickFunnels, ≥5 variações, 3–45 dias), "Drop Latam contra entrega" (MX+CO+CL+PE, gatilho `pagamento_na_entrega`), "Europa com alcance confirmado" (PT+ES+IT+DE+FR, ordenado por alcance da UE), "Infoproduto em inglês" (US+UK+CA+AU, ClickBank/Digistore24/VSL).
- [x] **A-02 Orçamento por mercado.** Nova configuração `collect_market_weights` (grupo Coleta) com peso por país; o agendador (`jobs/scheduler.py`) distribui o orçamento diário na proporção e não deixa um mercado zerar o outro.
  - Aceite: teste do agendador com 3 mercados e orçamento 1.000 enfileira na proporção; tela Coleta mostra "anúncios lidos hoje por mercado".
- [x] **A-03 Corrigir o `country=ALL`.** Página `watch` coletada com `ALL` passa a gravar no criativo o `home_country` da página (quando conhecido) ou o marcador `GLOBAL`; o filtro de país trata `GLOBAL` como "aparece em todos os mercados". Rodar correção única nos 16 criativos sem país.
  - Arquivos: `ingest/upsert.py` (`ingest_ads`), `api/routes/creatives.py`, migração de dados.
  - Aceite: `select count(*) from creatives where cardinality(countries)=0` = 0; os 11 qualificados ativos aparecem no filtro BR.
- [x] **A-04 Lista de mercados fixa na interface.** `/api/meta/options.countries` devolve os mercados configurados (mesmo sem criativo ainda) **com a contagem de criativos ativos** por mercado; a tela mostra "🇦🇷 Argentina (0)" em vez de esconder.
  - Arquivos: `api/routes/meta.py`, `schemas/meta.py`, `FilterBar.tsx`, `format.ts` (nomes em português dos 9 países).
- [x] **A-05 Seletor de mercado global.** Um seletor "Mercado" na barra superior (`Topbar.tsx`) que vale para Criativos, Quentes e Hoje ao mesmo tempo, guardado em `localStorage` e na URL; "Todos os mercados" continua possível.
  - Aceite: trocar o mercado no topo muda as três telas; recarregar a página mantém a escolha.
- [x] **A-06 Produtos por mercado.** `products.countries` já existe; a tela Quentes passa a respeitar o seletor global e a mostrar bandeiras no cartão do produto.

### F6-B — "Em alta" de verdade (prioridade 1)

- [x] **B-01 Implementar a ordenação "Maior crescimento".** Coluna nova `creatives.growth_7d_pct` e `growth_72h_delta` (preenchidas na tarefa `score_creatives` a partir de `creative_snapshots`); `_order_by("growth")` usa a coluna. Enquanto não houver 7 dias de snapshots do criativo, ele vai para o fim com "sem dado".
  - Aceite: teste com 3 snapshots prova a ordem; a opção da tela deixa de cair na nota.
- [x] **B-02 Aba rápida "Em alta".** Nova aba entre Campeões e Em ascensão: `status=active`, `sort=growth`, `min_active_ads=3`, `started_after=hoje−14`. Tooltip: "Criativos de até 14 dias cujas variações mais cresceram nos últimos 7 dias."
- [x] **B-03 Aba rápida e receita "Ofertas agressivas".** Receita pronta (seed) + aba: `format=video`, `store_platform`/`checkout` de dropshipping, `min_active_ads=5`, `min_days=3`, `max_days=45`, `q` vazio mas com **chip de gatilhos** (ver B-04). Também a versão infoproduto: "VSL agressiva" (`info_platform` + `vsl_player` + `min_active_ads=3`).
- [x] **B-04 Gatilhos de urgência (texto).** Novo filtro `trigger` (lista fixa: `pagamento_na_entrega`, `frete_gratis`, `ultimas_unidades`, `compre_1_leve_2`, `desconto_50`, `garantia`, `acesso_imediato`), implementado como `search_text LIKE` com sinônimos por idioma (pt/es/en) em `seeds/data.py`. Aparece em "Mais filtros → Oferta".
  - Aceite: `?trigger=pagamento_na_entrega` casa "pagamento na entrega", "pague só quando receber", "pago contra entrega", "cash on delivery".
- [x] **B-05 Painel Hoje por mercado.** `GET /api/today` aceita `country`; o bloco "campeões novos em 24 h" e "em ascensão" respeitam o seletor global; novo bloco "Em alta agora" (top 6 de B-02).
- [x] **B-06 Nicho por categoria da página.** `pages.categories` (já gravado pela Meta: ex. "Loja de roupas", "Saúde/beleza") vira filtro `page_category` em Criativos e Quentes, com as 20 categorias mais comuns listadas em `/api/meta/options`. É o que a Adminer chama de "nicho".

### F6-C — Engajamento honesto (prioridade 2)

- [x] **C-01 Guardar o que a Meta entrega.** Em `collector/parse.py` e `ingest/upsert.py`: `impressions_text`, `impressions_index` (int, 0–100 pela ordem das faixas), `total_active_time_s`, `reach_estimate_text` (quando vier). Novas colunas em `ads` e agregado no criativo (`max_impressions_index`, `impressions_text` da maior faixa).
  - Aceite: migração + teste com o fixture `graphql-raw-sample.json`; `select count(*) from creatives where impressions_index is not null` ≈ 9 % da base.
- [x] **C-02 Mostrar e filtrar.** Cartão: linha "👁 400 mil a 450 mil impressões" quando existir (e nada quando não); dossiê: bloco "Alcance (dado da Meta)" com a faixa, o tempo no ar e as curtidas da página; filtro `min_impressions_index` em "Mais filtros → Engajamento"; ordenação "Mais impressões" (criativos sem dado vão para o fim).
- [x] **C-03 Sinal opcional na nota.** `impressions_index` entra como 5º sinal do score com peso padrão **0** (desligado); o usuário liga em Configurações → Nota se quiser. Mantém a regra "sinal ausente sai da conta".
- [x] **C-04 Curtidas da página no cartão.** `page.like_count` aparece no cartão como "👍 12 mil curtidas na página" (já está no banco).
- [ ] **C-05 (Opcional) Extensão do Chrome para curtidas/comentários reais.** Só se o usuário quiser: extensão própria que, enquanto ele navega no Facebook/Instagram, lê reações, comentários e compartilhamentos dos posts patrocinados e manda para `POST /api/engagement` (chave `ad_archive_id` ou URL do post). Especificação em [[extensao-chrome-captura-feed]]. Fora do MVP da F6; estimar depois de C-01 a C-04 rodarem 2 semanas.

### F6-D — Página de destino e lojas vencedoras (prioridade 2)

- [x] **D-01 Ação rápida no cartão.** Botão "Abrir página de venda" (ícone de link externo, `rel=noopener`) no cartão e no topo do dossiê; mostra o domínio sempre (hoje só quando há produto).
- [x] **D-02 Filtro "Página de venda".** `landing_status` = `lida` / `com erro` / `não lida` em "Mais filtros → Funil"; chip quando ativo.
- [x] **D-03 Repetir leituras com falha.** Botão "Reler as 48 páginas com erro" na aba Saúde (`POST /api/ops/retry-landings`); registro de `last_error` em `landing_pages`.
- [x] **D-04 Assinaturas que faltam.** VTEX, Wix, CartPanda, Appmax, Vega Checkout, Dropi (LATAM), ClickFunnels e Systeme (US) em `seeds/data.py` → `signatures`.
- [x] **D-05 Preço em página de catálogo.** Quando a página tem mais de um preço, gravar `price=null` e `price_note="catálogo"` em vez do primeiro preço; o cartão mostra "vários preços".
- [x] **D-06 Tela "Lojas vencedoras".** Nova tela (menu: Lojas) com ranking de **domínios/páginas** por criativos ativos, variações, campeões e mercados, com "acompanhar como concorrente" em 1 clique. API: `GET /api/stores?country=&sort=`. Reaproveita `page_daily_stats`.

### F6-E — UX dos filtros e da grade (prioridade 1, junto com A e B)

- [x] **E-01 Barra em três níveis.**
  - **Linha 1 (sempre visível):** Busca · **Mercado** (multi-seleção com bandeiras e contagem) · **Tipo de oferta** (Todos / Dropshipping / Infoproduto / Outros; mapeia para `store_platform`/`checkout` × `info_platform`/`vsl_player`, e "Outros" = sem funil detectado) · Formato · Situação (Ativos / Pausados / Todos).
  - **Linha 2 (chips):** todo filtro ativo vira chip removível (país, formato, selo, dias, variações, gatilho, funil, engajamento, página de venda, coleção…), mais "Limpar (n)".
  - **Mais filtros (gaveta lateral `Sheet`, não painel inline), em grupos:** Escala (selo, dias mín/máx, variações, páginas copiando, crescimento), Oferta (gatilhos, nicho/categoria, CTA), Funil (checkout, plataforma, player, página de venda), Engajamento (impressões mín., curtidas da página mín.), Meu trabalho (favoritos, coleção, só com vídeo/anatomia/transcrição), Avançado (mostrar não qualificados + tipo de destino).
- [x] **E-02 Nomes em português.** Formatos `PAGE_LIKE` → "Curtir página", `DPA` → "Catálogo dinâmico", `DCO` → "Dinâmico", `MULTI_IMAGES` → "Várias imagens"; esconder `PAGE_LIKE` por padrão (não é oferta).
- [x] **E-03 Abas com contagem.** "Campeões (108) · Em alta (…) · Em ascensão (22) · Validados (285) · Todos (2.875) · Acervo"; contagem respeita o mercado escolhido (`GET /api/creatives/counts`).
- [x] **E-04 Cartão.** Ordem: selo + bandeiras do mercado → miniatura (com duração do vídeo) → nota → dias / variações / páginas / impressões → texto → funil + domínio + preço → página anunciante + curtidas. Botões ao passar o mouse: Abrir página de venda, Favoritar, Coleção, Esteira.
- [x] **E-05 Ordenação honesta.** Só oferecer ordenações que o back-end implementa (B-01 resolve "crescimento"; "Mais impressões" entra com C-02).
- [x] **E-06 Estado vazio útil.** Quando um mercado não tem dado: "Ainda não coletamos anúncios do México. A coleta roda das 08:00 às 23:00; veja em Coleta → Palavras-chave" com link.
- [x] **E-07 Desempenho.** Dividir o pacote JS (hoje 1 MB) por rota (`React.lazy`); grade com 48 cartões continua paginada; miniaturas com `loading=lazy` (verificar).

### F6-F — Verificação e medidas

- [x] **F-01 Testes.** Cada tarefa com teste no contêiner (`pytest`, banco `adspy_test_<x>`); ruff, lint e build limpos; contagem final no [[log]].
- [x] **F-02 Conferência no navegador** de: filtro por mercado (BR, US, MX com dado), aba Em alta, Ofertas agressivas, chips, gaveta de filtros, cartão com impressões, Lojas vencedoras.
- [ ] **F-03 Medidas (7 dias depois de A-01):** anúncios/dia por mercado; % de qualificados por mercado; quantos criativos entram em "Em alta" por dia; % com faixa de impressões; bloqueios da Meta por mercado (H6 por país).
- [ ] **F-04 Hipótese nova H8:** a Meta entrega faixa de impressões para anúncios BR/US fora da UE em cerca de 9 % dos casos; verificar se a taxa muda por mercado e se vale como sinal (correlação com selo campeão).

---

## 4. Ordem de execução sugerida

| Semana | Blocos | Por quê |
| :--- | :--- | :--- |
| 1 | A-01 (só **US + MX, CO, CL, PE, AR**), A-02, A-03, A-04, B-01, E-02, E-05 | Liga Estados Unidos e LATAM no primeiro dia (a coleta precisa de dias para encher); tira o botão que mente |
| 1–2 | E-01, E-03, E-04, B-02, B-03, B-04, A-09 (receitas EUA e Drop Latam primeiro) | A interface nova já nasce com "Em alta", "Ofertas agressivas" e receitas internacionais |
| 2 | A-05, A-06, A-08, B-05, B-06; A-01 restante (PT, ES, IT, DE, FR, CA, UK, AU) e A-07 | Mercado como eixo em todas as telas; idioma; Europa entra por último |
| 3 | C-01 a C-04, D-01 a D-05 | Engajamento honesto e página de venda com ações |
| 4 | D-06, E-06, E-07, F-01 a F-04 | Lojas vencedoras, polimento, medição |
| depois | C-05 (extensão) | Só se as medidas mostrarem que falta sinal |

Execução pelo mesmo esquema das fases anteriores: orquestrador + subagentes (back-end, front-end, verificação), sem acessar a Meta nos testes, sem gastar IA.

---

## 5. O que este plano **não** promete (limites reais)

- **País-alvo real do anúncio**: a Meta só entrega para anúncios exibidos na União Europeia (A-07). Fora dela, "Mercado" é onde o anúncio foi achado, e é assim que a Adminer também faz.
- **Volume internacional**: a Meta bloqueia por IP quando a coleta cresce (H6). Com 15 mercados o orçamento de 15.000 anúncios/dia é dividido; se o bloqueio aumentar, a saída é VPS pessoal como segundo ponto de coleta (já previsto nas decisões do usuário), não aumentar a velocidade.
- **Curtidas, comentários e compartilhamentos**: não existem na Biblioteca de Anúncios. Só com extensão no feed (C-05) ou nunca.
- **Gasto e alcance**: só para anúncios regulados na UE (2 em 5.170). Não serão mostrados nem estimados.
- **TikTok e YouTube**: coletas diferentes, fora deste plano.
- **Vendas e tráfego do site**: dado de terceiro, fora do projeto.

---

## 6. Conexões na Wiki

- Plano-mãe: [[plano-de-implementacao]] (F6) · back-end: [[plano-backend]] · front-end: [[plano-frontend]]
- Como o app está hoje: [[app-construido-guia-e-arquitetura]] · [[resultado-fases-1-a-5-execucao]]
- Resultado desta execução: [[resultado-fase-6-execucao]]
- Adminer: [[como-a-adminer-funciona]] · [[funcionalidades-e-recursos]] · [[filtros-e-metricas-chave]]
- Critério de campeão: [[criativos-campeoes-e-modelagem]] · extensão: [[extensao-chrome-captura-feed]]
- Retomada: [[estado-atual]] · histórico: [[log]]
