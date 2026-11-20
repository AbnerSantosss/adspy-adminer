---
tipo: entrega
data: 2026-10-23
tags: [plano-v5, nichos-sensiveis, backend, lexico, classificacao, entrega]
---

# N1 — Classificação dos nichos sensíveis (entregue em 23/10/2026)

Parte de [[plano-v5-nichos-sensiveis]]; usa a fundação de [[entrega-N0]] e o léxico de
[[dicionario-nichos-sensiveis]].
Resultado: suíte completa **1496 ok, 11 pulados** (banco `adspy_test_b`); `ruff check adspy tests`
limpo. No conjunto rotulado de 150 casos: **precisão 1,000 e cobertura 0,965**.
Nada foi gravado no banco real (só leitura e rollback) e nenhum contêiner foi reiniciado.

## O que foi feito

### Módulos novos em `app/backend/adspy/lexicon/`

- **`classify.py`**: função pura `classify_sensitive(fields, lexicon, cfg, *, lang)` →
  `SensitiveResult`.
  - Campos: `ad`, `link_description`, `page_name`, `page_category`, `ocr`, `landing` e `domain`.
  - Nota por nicho: `1 − ∏(1 − peso_termo × peso_campo)`, com um acerto por conceito em cada campo.
    Emoji sozinho não pontua, e cada negativo do nicho tira `negative_penalty`.
  - Status: `sensivel` a partir de `min_score`, `duvidoso` a partir de `ai_low`, `fora` abaixo.
  - Também devolve: nichos, subnichos, principal, formatos, ganchos, oferta, público, ingredientes,
    conceitos, `matched` (o "por que caiu aqui"), `obfuscated`, `ad_scores` e `ad_chars`.
  - Número colado na unidade de peso ("12kg", "-8kilos", "20lbs") é separado antes de casar.
- **`funnel.py`**: `detect_funnel(destination, landing, text_norm, lexicon, *, hits)` →
  `(tipo, sinais)`. As fontes são o destino do link, a página de venda (domínios de telemedicina,
  afiliado e quiz, caminho, plataforma COD, player de VSL, loja) e os termos fortes do texto.
  - Ordem de prioridade: telemedicina > whatsapp > cod_form > quiz > advertorial > presell > vsl >
    infoproduto > loja > lead_form > desconhecido.
- **`risk.py`**: `risk_flags(result, funnel, landing, text_norm, lexicon)` →
  `{flags, reg_risk, do_not_model, reasons}`.
  - As bandeiras de texto saem só do que o anunciante escreveu: anúncio, `link_description`,
    OCR e nome da página.
  - `desvio_pagina` marca a página de venda de nicho sensível quando o anúncio, com texto
    suficiente, não fala do nicho.
  - `reg_risk` = o maior entre a regra ANVISA do v4 e o nível das bandeiras.
- **`tasks.py`**: tarefa `classify_sensitive` (fila compute, prioridade 25; reclassificação 80).
  - Payloads: `{"creative_ids": [...], "count_hits"?: bool}` ou
    `{"reclassify": true, "after_id": int, "version"?: int}`.
  - API pública: `classify_creative_ids`, `reclassify_chain`, `check_version`,
    `enqueue_reclassify`, `enqueue_classify_sensitive`, `enqueue_for_landing`, `refresh_pages`,
    `refresh_products`, `track_candidate`, `tracks_sensitive`, `ad_text_score`,
    `tracking_context`, `classify_config`, `creative_fields`.
  - Constantes: `VERSION_DONE_KEY = "sensitive_reclassified_version"`, `KEEP_FLAGS`,
    `NICHE_COLUMNS`, `BATCH_SIZE = 500` e `RECLASSIFY_BATCH = 2000`.

### Regras de gravação (`classify_creative_ids`)

- Grava a linha em `creative_sensitive` quando a nota é ≥ 0,2.
  - Abaixo disso, a linha de regra é apagada. Se já houver texto de OCR, a linha fica como `fora`
    para não perder esse texto.
  - Texto igual não regrava.
- **Manual** é sempre preservado. **IA**: os nichos e as bandeiras dela (item `field="ia"`) ficam,
  a menos que a regra dê `sensivel` sozinha. `deepfake_suspeito` nunca é apagado pela regra.
- Envia para o OCR (`ocr_thumb`, fila media, dedupe `ocr_thumb:<id>`) quem tem miniatura e nota na
  faixa `ocr_band`. Envia para a IA (`ai_classify_sensitive`, fila analyze) quem fica duvidoso. Os
  dois só com a configuração ligada.
- Atualiza `pages.sens_niches` e `pages.sens_ads`. `sens_ads` conta os sensíveis que são
  qualificados ou acompanhados.
- Atualiza `products.sens_niches` e `sens_primary`, e na página de venda grava `funnel_type`,
  `funnel_signals` e `sens_niches`.
- Chama `adspy.enrich.snowball.promote_sensitive_pages` (do N2) para as páginas novas.
- Com `count_hits`, soma `hits_7d` por termo, e a contagem recomeça depois de 7 dias.
- **Versão do léxico**: `check_version` compara `lexicon_version` com
  `sensitive_reclassified_version`. Quando são diferentes, abre a reclassificação completa em elos
  de 2.000 ids, com dedupe. A corrente para sozinha se o léxico mudar no meio.

### Alterações em arquivos que já existiam

- `adspy/jobs/handlers.py`: entrou `"adspy.lexicon.tasks"` na lista de módulos com handler.
- `adspy/ingest/upsert.py`:
  - Um criativo **não qualificado** que leva ao WhatsApp, a lugar nenhum ou ao Messenger, e cujo
    texto já dá nota ≥ `min_score`, ganha `sens_tracked`. Ele recebe miniatura como os
    qualificados, e `qualified` não muda.
  - Uma vez acompanhado, o criativo continua acompanhado.
  - Os criativos novos geram a tarefa `classify_sensitive`.
  - Contadores novos: `sens_tracked` e `sens_enqueued`.
- `adspy/enrich/tasks.py`: depois de ler a página de venda, `enqueue_for_landing` reclassifica os
  criativos que levam a ela.
- `tests/test_ingest.py`: ajustado aos contadores e à tarefa nova.
- Semente `adspy/seeds/lexicon_sensitive.py`:
  - entraram `minoxidil oral` como remédio (R) em pt e es e `oral minoxidil` (R) em en;
  - entraram os negativos `mascota*` e `perro*` (es) em emagrecimento.

### Testes

- `tests/fixtures/sensitive_cases.jsonl`: 150 casos rotulados (pt, es e en; positivos,
  negativos, disfarces, funis e bandeiras).
- `tests/test_sensitive_classify.py`: **73 ok**, sem banco. Cobre precisão e cobertura (no
  total, por idioma e por nicho prioritário), negativos, disfarces, funis, bandeiras e as unidades.
- `tests/test_sensitive_tasks.py`: **17 ok** no banco b. Cobre gravação, promoção, apagar ou
  manter, preservação de manual e IA, OCR e IA, `sens_ads`, página de venda, `hits_7d`, versão,
  reclassificação em elos, enfileiramento, handler e ingestão WhatsApp → `sens_tracked`.

## Qualidade medida

### Conjunto rotulado (150 casos)

| Recorte | Resultado |
|---|---|
| Geral | precisão 1,000; cobertura 0,965 (109 de 113) |
| pt / es / en | 56/58 / 21/22 / 32/33 |
| desempenho masculino / calvície / emagrecimento | 15/16 / 13/14 / 15/17 |
| Funis e bandeiras | todos certos |

Os 4 casos perdidos são frases conjugadas ou oblíquas que o léxico não tem:
- "perdeu 15 quilos" fica duvidoso (0,6) e vai para a IA;
- "termina rápido";
- "se caía a puñados";
- "dropped 3 dress sizes".

### Base real (20.783 criativos, só leitura)

- Passada inteira com a função pura em 44,8 s, ou **2,15 ms por criativo**.
- Resultado da passada: 13.670 abaixo de 0,2; 347 fora; **1.616 duvidosos**; **5.150 sensíveis**
  (cerca de 25%).
  - Sensíveis por nicho: sono e ansiedade 869, emagrecimento 751, calvície 666, intestino 433,
    desempenho masculino 340, pele 336, articulações 258, próstata 215, neuropatia 209,
    diabetes 205, menopausa 179.
- Pela tarefa completa (500 sorteados, com rollback): **5,2 ms por criativo**, ou cerca de 2 min
  para a base inteira mais os commits.
  - 187 linhas: 136 sensíveis, 44 duvidosas e 7 fora; 91 páginas iriam para promoção.
  - Funil: loja 75, desconhecido 49, cod_form 30, whatsapp 15, infoproduto 7, vsl 6, quiz 3,
    advertorial 2.
  - Risco: baixo 93, alto 55, médio 39; 54 com "não modelar".

**A precisão na base real é bem menor que no conjunto rotulado nos nichos amplos.** Os falsos
positivos que apareceram nos exemplos:

- **Sono e ansiedade**: "stress", "estresse", "ansiedade" e "sleep better" sozinhos (em anúncio
  de proteção patrimonial, de IA generativa e outros).
- **Intestino**: "gut health" em ração de cachorro, fórmula infantil e café.
- **Fertilidade/SOP**: "endometriose" e "lipedema" em anúncio de academia.
- **Desempenho masculino**: "Try This To Get Hard In 9 Seconds" caiu em intestino.
- **Duvidosos**: dominados por termos médios genéricos ("medidas", "kg", "size", "cinta",
  "faja", "barba", "grosor", "cintura" e os emojis 🔥/💦), que aparecem em moda, móveis e
  ferragens.
- **Anúncios de catálogo** (`{{product.brand}}`): classificados só pela página de venda.
- **`desvio_pagina`**: saiu em 51 de 187 linhas, o que parece excesso.

## Desvios do plano

- Uma linha que tem texto de OCR fica como `fora` em vez de ser apagada.
- `promote_sensitive_pages` é importado na hora da chamada, para não criar import circular com
  `enrich/snowball.py`.
- O dedupe da reclassificação e do `classify_sensitive` usa um resumo dos ids.
- Em `risk.py`, `min_score` e o próprio léxico quase não são usados: as bandeiras saem dos acertos
  já casados.

## Pendências

1. **Reiniciar os workers e a api.** Eles subiram às 06:46, antes de `handlers.py` ganhar
   `adspy.lexicon.tasks` (por volta das 07:14). O worker rejeita tarefa sem handler, por isso
   **nada foi enfileirado no banco real**. Depois do reinício:
   - `run_seeds` aplica a semente nova e o léxico vai para a versão 2;
   - a ingestão passa a enfileirar `classify_sensitive`;
   - a primeira tarefa abre sozinha a reclassificação completa. Também dá para enfileirar
     `{"reclassify": true, "after_id": 0}` à mão.
2. **Rebaixar ou dar contexto aos termos genéricos do léxico.** O léxico é do N0 e se edita na
   tela do léxico. Os candidatos são "stress", "estresse", "ansiedade" e "sleep better" sozinhos,
   "gut health", "medidas", "size", "kg" sozinho, "cinta", "faja", "barba", "cintura" e os emojis
   🔥/💦. Também vale incluir negativos de pet, bebê e café em intestino.
3. Rever o limiar de `desvio_pagina` (51 de 187) antes de ele valer como "não modelar".
4. Anúncio de catálogo (`{{product.*}}`) deveria pesar menos a página de venda.
5. A linha antiga "minoxidil oral" (tipo T) continua ativa no banco real ao lado da R nova. É
   inofensivo; dá para desativar pela tela do léxico.
6. "perdi _ kg" com curinga não foi transcrito pelo N0. A separação de número e unidade cobre
   parte disso.
7. Texto curto sai com `detect_language` igual a None, e aí só valem os termos sem idioma. A IA
   cobre esses casos.
8. Existe um arquivo vazio `app/backend/adspy/enrich/=`, criado às 07:34, que não fui eu que criei
   de propósito. Parece um redirecionamento de shell errado; pode ser apagado.
