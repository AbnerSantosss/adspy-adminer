---
tipo: entrega
data: 2026-10-23
tags: [plano-v5, nichos-sensiveis, backend, coleta, agendador, entrega]
---

# N2 — Coleta dos nichos sensíveis (entregue em 23/10/2026)

Parte de [[plano-v5-nichos-sensiveis]]; os termos vêm de [[dicionario-nichos-sensiveis]] (carregados
pelo N0, ver [[entrega-N0]]) e a classificação é a do N1 ([[entrega-N1]]).
Resultado: suíte completa **1 594 passaram, 8 falharam, 11 puladas** (banco `adspy_test_c`,
262 s); as 8 falhas são todas de `test_sensitive_classify.py` e `test_sensitive_tasks.py`
(classificação, OCR e IA, de N1/N1b/N3, ainda em ajuste quando rodei), nenhuma nos arquivos do
N2. `test_sensitive_collect.py` + agendador + ingestão + bola de neve: 143 passaram.
`ruff check adspy tests` limpo.
Nenhuma migração nova. Banco real: só leitura, mais as coletas avulsas de medição (gravadas em
arquivo, não no banco).

## O que foi feito

### Palavras sensíveis — `adspy/lexicon/keywords.py` (novo)

- **`sync_keywords(session, now)`** e a tarefa **`sensitive_keywords_sync`** (fila `ops`):
  transforma os termos do léxico marcados para coleta (`lexicon_terms.collect`) em palavras-chave
  por país, com `sens_niche`, `sens_key`, `source = 'dicionario'`, `max_ads` de
  `default_max_ads` (100) e `exact_phrase` quando o dicionário pôs o termo entre aspas (ou, com
  `exact_phrase_multiword` ligado, todo termo de 2+ palavras).
  - País de cada idioma (§11): pt → BR (Portugal só com a lista própria `PT_SHARED`/`PT_ONLY`),
    es → MX, CO, CL, PE, AR, ES (`contraentrega` só CO e PE), en → US, CA, GB, AU,
    it/fr/de → IT, FR, DE; sempre filtrado por `sensitive_countries`.
  - Limite de 25 palavras por nicho prioritário e idioma e 6 por nicho comum (`niche_cap`).
  - Pegadas (dimensões `oferta` e `funil`, nicho `pegadas`) só com `footprint_keywords` ligado.
  - Produtos descobertos (termo `produto` conferido, 2+ palavras ou 6+ letras): viram palavra nos
    países do `concept_markets` e do mesmo idioma, até `max_auto_keywords_day` (20) por dia.
  - Palavra cadastrada à mão nunca é tocada nem duplicada: só ganha `sens_niche`/`sens_key` e
    continua na coleta geral. Palavra gerida que deixou de valer é desligada; só ela é religada.
  - `keywords.niche` (filtro geral) = `adulto` para desempenho, próstata, calvície e eróticos;
    `saude` para o resto; nenhum para as pegadas.
- **`enqueue_keyword_tally` + `sensitive_keyword_tally`** (fila `ops`): 10 min depois de cada
  coleta de palavra sensível (dedupe `sens_tally:{run}:{tentativa}`), espera a classificação dos
  criativos novos terminar (de 5 em 5 min, no máximo 12 vezes) e conta quantos anúncios lidos
  eram sensíveis. Mantém `ads_sensitive_total`, `zero_runs` e `recent_yield` (últimas 3 coletas);
  nas palavras geridas aplica:
  - **rodízio**: intervalo de `yield_intervals_days` — alto (≥ 30%) 2 dias, médio (10–30%)
    4 dias, baixo (< 10%) 7 dias;
  - **poda**: depois de `prune_after_runs` (3) coletas com menos de `prune_min_sensitive` (2)
    sensíveis no total, `auto_paused_at` e reteste em `prune_retry_days` (14); no reteste, achar
    algum sensível despausa. Palavra manual só ganha os números, nunca é podada.
  - **coleta vazia não conta** (correção feita depois da medição): coleta com 0 anúncios lidos
    numa palavra que já trouxe anúncios antes é provável bloqueio silencioso da Meta (ver
    Medições). Ela fica fora do rendimento e da poda e mantém o `next_run_at` que a ingestão
    marcou. Palavra que nunca trouxe nada continua sendo podada normalmente.
- Histórico das últimas coletas na configuração `sensitive_keyword_history` (ver Desvios).

### Agendador — `adspy/jobs/scheduler.py`

- **Fatia sensível** (`sensitive_budgets`): orçamento diário × `daily_share_pct` (35%) × peso do
  grupo (`sensitive_collect.market_weights`: BR 40, US 20, latam 20, Europa 15, outros 5).
  Com 15 000: BR 2 100, US 1 050, latam 1 050, Europa 787, outros 262 = 5 249.
- **`SensitivePlan` / `sensitive_plan`**: fatia, já lido hoje, na fila e o que ainda vence hoje
  por grupo. A coleta geral fica com o orçamento menos `total_need` — o que a sensível não vai usar
  volta para a geral no mesmo dia.
- **Piso** (`_sensitive_floor`, prioridade 5, `floor_max_ads` 80): BR e US
  (`floor_by_niche_countries`) uma coleta por nicho prioritário por dia; os demais países de
  `sensitive_countries` uma por dia, com o nicho girando a cada dia e país (`floor_rotating`).
  O piso pega a palavra mais atrasada do nicho, vencida ou não.
- **`_enqueue_sensitive_keywords`**: palavras sensíveis vencidas (não manuais, não podadas),
  da mais atrasada para a menos, até a fatia do grupo. Palavra manual com `sens_niche` continua na
  geral.
- **`_enqueue_sensitive_pages`**: páginas da bola de neve sensível (`sens_promoted_at`) usam no
  máximo metade da fatia do grupo (`SENSITIVE_PAGE_SHARE`), com `max_ads` = anúncios ativos vistos
  × 1,5, entre 50 e 300 (`sensitive_page_max_ads`).
- **`job_max_ads`**: a tarefa de palavra lê o `max_ads` da palavra ou o teto do payload (piso),
  o menor.
- **`sensitive_sync_wanted` + `run_daily_tasks`**: a sincronização roda na rodada diária quando a
  coleta sensível está ligada e há léxico carregado.
- **Correção encontrada pelos testes** (`_enqueue_keywords`, passo das fatias da coleta geral):
  o estouro de uma palavra geral grande (500 anúncios) comia a reserva da coleta sensível, e as
  palavras sensíveis que vencem à noite ficavam sem saldo (na simulação de um dia: BR 940 e US 840
  em vez de ~1 100). Agora a geral pula o país quando a palavra seguinte furaria a reserva
  sensível; sem reserva sensível o comportamento antigo continua igual.

### Coletor e ingestão

- `collector/meta_browser.py`: `build_url(country, *, term=None, page_id=None, exact_phrase=False)`
  — frase exata vira `q="frase"` com `search_type=keyword_exact_phrase`; o resto continua
  `keyword_unordered`. `collect_keyword(..., exact_phrase=False)`. Linha de comando para medição:
  `python -m adspy.collector.meta_browser --term X --country BR --max-ads 50 [--exact] --out a.jsonl`
  (também `--page-id`, `--max-minutes`, `--save-raw`, `--headed`). `collector/fixture.py` aceita
  o mesmo parâmetro.
- `ingest/tasks.py`: `collect_keyword` usa `job_max_ads`, passa `exact_phrase=True` só quando a
  palavra tem `exact_phrase` e, para palavra com `sens_niche`, agenda a contagem
  (`enqueue_keyword_tally`); `collect_page` usa `sensitive_page_max_ads` nas páginas sensíveis.
- `jobs/handlers.py`: `adspy.lexicon.keywords` em `HANDLER_MODULES` (só essa linha).

### Bola de neve sensível — `enrich/snowball.py`

- `promote_sensitive_pages(session, page_ids, now)` (chamada pela classificação do N1): página em
  `none` com `sens_ads >= promote_min_sensitive_ads` (3) passa a `auto` com `sens_promoted_at` e
  intervalo `page_interval_h` (48 h). Teto próprio `max_auto_pages` (300), separado do teto das
  páginas de funil; com o teto cheio, sai a sensível de menor `sens_ads` se a nova tiver mais.
- `_evict_candidate` (teto do funil) ignora as páginas sensíveis.

### Cobertura — `adspy/lexicon/coverage.py` (novo)

- `matrix(session, since) -> list[Cell]`: nicho × país com palavras ativas e pausadas, coletas e
  anúncios lidos desde `since`, criativos sensíveis novos (nicho principal) e o último erro de
  coleta. Só leitura; serve a tela do N5 e o relatório do N6.

### Assinaturas novas (§9.1) — nenhuma entrou

Regra: cada assinatura conferida em pelo menos 2 páginas reais. O banco real não guarda o HTML
das páginas de venda, então a conferência foi pelas URLs de landing e pelos links de 19 575
criativos. Checkouts já detectados: Yampi 271, Mercado Pago 167, Shopify Checkout 65,
CartPanda 38, Stripe Checkout 31, Appmax 4. **Payt, Ticto, Kirvano, Greenn, Hubla, Logzz, Coinzz,
CheckoutChamp/Konnektive, Sticky.io, Releasit, EasySell, Lastlink, Doppus, Zouti, Limelight e
MaxWeb: zero** páginas. Funnelish: 1 página só (`muchi.funnelish.com`, não chega a 2). As menções
em texto (Kirvano 2, Greenn 1, Ticto 1) são listas de integrações de duas ferramentas
(bkdash.com.br, spedy.com.br), não páginas de venda. `seeds/data.py` ficou intocado. Rever depois
que a coleta sensível rodar alguns dias (é ela que vai trazer esses checkouts).

### Testes — `tests/test_sensitive_collect.py` (novo, 56 casos)

Regras puras (países por idioma, faixa de rendimento, intervalo, tamanho mínimo, nicho geral,
`job_max_ads`, URL de frase exata); sincronização (criação por país e idioma, frase exata, limites
25/6, pegadas só com a chave, manual não duplicada e etiquetada, desliga/religa só geridas,
produtos com limite diário, coleta desligada, tarefa com commit e `last_report`); contagem
(faixas, coleta repetida, poda e reteste, coleta vazia fora da poda, manual só números, espera
da classificação com dedupe e desistência); ingestão (frase exata com `max_ads` 80, tarefa de
contagem 10 min depois, palavra geral sem contagem); agendador (piso BR/US por nicho, rodízio
diário, manual na geral, coleta desligada, fatias padrão, simulação de um dia, sincronização
diária condicional); bola de neve (teto próprio e troca, páginas pela fatia sensível);
`coverage.matrix`.

Simulação de um dia inteiro (orçamento 15 000): sensível BR 2 140, US 1 140, latam 1 100,
Europa 800, outros 340 (os pisos de 80 fazem os grupos pequenos passarem um pouco da fatia); geral
BR 1 500, US 1 500, latam 2 500, Europa 2 500, outros 1 500; total do dia 15 020.

## Sincronização no banco real (simulada, desfeita no fim)

Os workers estão com o código de 06:46 de 23/10 (sem `classify_sensitive` nem as tarefas do N2),
então a sincronização **não** foi gravada: rodei `sync_keywords` numa transação desfeita no fim
(conferido: 0 palavras sensíveis no banco depois). Resultado:

- **722 palavras novas** (20 delas de produtos descobertos) + **100 manuais** etiquetadas com
  nicho (80 coincidiam com termos do dicionário e não foram duplicadas). 405 de frase exata.
- Por país (ativas, com as manuais): BR 99, US 87, CA 83, GB 83, AU 83, MX 59, CO 59, CL 59,
  PE 59, AR 59, ES 57, PT 10, DE 9, IT 8, FR 8.
- Por nicho: emagrecimento 195, desempenho masculino 153, calvície 120, próstata 42, intestino 28,
  pele 27, articulações 25, menopausa 22 … eróticos 2.
- Plano do primeiro dia: fatias BR 2 100, US 1 050, latam 1 050, Europa 787, outros 262 (5 249);
  demanda (tudo vence no primeiro dia) BR 7 900, US 7 100, latam 23 100, Europa 9 200,
  outros 24 900. A geral fica com 9 751 (BR 3 900, US 2 437, latam 2 437, Europa 682,
  outros 292).

**Ponto de atenção — cobertura dos grupos pequenos.** Com 100 anúncios por coleta, cada palavra
gerida volta a ser coletada a cada ~4 dias no BR, ~7 nos EUA, ~12 na Europa, **~22 na América
Latina e ~95 em CA/GB/AU** (249 palavras para 262 anúncios por dia, quase todos tomados pelos 3
pisos de 80). A poda corta as improdutivas depois de 3 coletas, mas em "outros" isso levaria
meses. Sugestão (decisão manual, nada automático): começar com `sensitive_countries` menor
(por exemplo, sem CA e AU) ou dar mais peso a latam/outros em `sensitive_collect.market_weights`.
Quando as páginas sensíveis entrarem (até metade da fatia), o ciclo dobra.

**Para ligar de verdade:** reiniciar os workers (para carregarem o código novo). A rodada diária
seguinte roda `sensitive_keywords_sync` sozinha (`sensitive_collect.enabled` já está `true` e o
léxico está carregado); dá para adiantar enfileirando a tarefa `sensitive_keywords_sync`.

## Medições (§10 do plano)

37 coletas avulsas de até 50 anúncios, pelo worker de coleta, gravadas em arquivo (nada no
banco), com pausa entre elas. Os anúncios foram classificados em memória com o léxico do banco e o
classificador do N1 como estava às ~9 h (o N1b ainda ajustava a precisão); os dois lados de cada
comparação usaram o mesmo código, então a comparação vale, mas os percentuais absolutos podem
mudar um pouco com o ajuste final.

### H1 — a busca simples acha o anúncio disfarçado?

BR, busca comum, 50 anúncios por termo:

| Termo | Sensíveis | Disfarçados | Destino WhatsApp |
|---|---|---|---|
| emagrecer | 31 (62%) | 0 | 6 |
| ozempic | 44 (88%) | 1 | 5 |
| diabetes | 22 (44%) | 0 | 9 |
| próstata | 16 (32%) | 0 | 20 |
| ereção | 13 (26%) | 0 | 17 |

Só 1 disfarçado em 250 (0,4%). As buscas pelo disfarce: `emagr3cer` trouxe 28 anúncios (fim da
lista), **28 sensíveis, 28 disfarçados, 28 com destino WhatsApp, nenhum em comum** com emagrecer
e ozempic, e **todos da mesma página**; `3magrecer` trouxe 11 (livros, nenhum sensível) e
`0zempic` 2 (1 sensível, sem disfarce).

**Decisão:** a busca simples não acha o anúncio disfarçado; quem acha é a **bola de neve por
página** (a página que disfarça uma vez disfarça em todos os anúncios). Grafia disfarçada **não**
vira palavra-chave (o volume é mínimo e cai numa página só). Sugestão ao N4: grafia disfarçada
repetida em 2 ou mais páginas vira sugestão manual.

### H2 — frase exata ou busca comum nos termos de 2+ palavras?

BR, 50 anúncios por modo (sensíveis / total único):

| Termo | Comum | Exata | Diferença | Em comum |
|---|---|---|---|---|
| queda de cabelo | 10/50 (20%) | 14/50 (28%) | +8 | 27 |
| perder peso | 17/50 (34%) | 15/50 (30%) | −4 | 29 |
| gordura abdominal | 25/50 (50%) | 21/50 (42%) | −8 | 23 |
| ejaculação precoce | 16/50 (32%) | 15/50 (30%) | −2 | 25 |
| pressão alta | 5/50 (10%) | 16/50 (32%) | +22 | 11 |
| dor no joelho | 22/50 (44%) | 27/50 (54%) | +10 | 20 |
| fungo na unha | 41/50 (82%) | 14/18 (77,8%) | −4 | 0 |
| **Total** | **136/350 (38,9%)** | **122/318 (38,4%)** | média +3,1 | |

A exata traz mais anúncios com a frase literal (queda 6 → 13, gordura 7 → 14, pressão 0 → 12,
joelho 11 → 21), mas no total o percentual é o mesmo e o volume sensível cai 10% (`fungo na unha`
exata só tem 18 anúncios: −66% de volume). Nos EUA, `weight loss` deu 10/46 (21,7%) contra 6/27
(22,2%), as duas incompletas (começo do bloqueio abaixo); `hair loss` e `erectile dysfunction`
voltaram vazias.

**Decisão:** `exact_phrase_multiword` **continua `false`**. As 405 palavras que o dicionário pôs
entre aspas continuam exatas. Sugestão manual: pôr aspas em "pressão alta" e "dor no joelho" no
dicionário (são as duas em que a exata ganhou de longe).

### H7 — as pegadas de oferta (pague na entrega, chama no zap…) valem como palavra?

As 9 coletas novas (BR: pague na entrega, chama no zap, pagamento na entrega; CO: pago contra
entrega, contraentrega, paga al recibir; US: cash on delivery, pay on delivery, pay when you
receive) caíram no bloqueio silencioso e voltaram vazias, então não valem. Usei duas medições só
de leitura no banco real:

1. **Criativos já gravados com a pegada no texto** (corpo, título ou descrição), classificados em
   memória: pague na entrega 59 (9 sensíveis, 15,3%); pagamento na entrega 70 (6, 8,6%); chama no
   zap 2 (0); pago contra entrega 1 587 (128, 8,1%); contraentrega 192 (9, 4,7%); paga al recibir
   470 (41, 8,7%); cash on delivery 4 (0); pay on delivery e pay when you receive 0. **Total:
   2 384 criativos, 193 sensíveis (8,1%).**
2. **Histórico das próprias pegadas**: várias já são palavras gerais no banco real (coletas 1 a
   178). Criativos novos gravados na janela de cada coleta (aproximado: a janela pega também o
   que outros workers gravaram no mesmo minuto): pagamento na entrega (BR, 2 coletas, 959
   criativos) 4,0%; pago contra entrega (MX/CO/CL/PE/AR, 6 coletas, 4 762) 6,9%; paga al recibir
   (5 coletas, 409) 7,8%; cash on delivery (US, 2 coletas) 0 anúncios lidos. Os nichos que
   aparecem são neuropatia, sono e ansiedade, emagrecimento, varizes, calvície e articulações.

**Decisão:** `footprint_keywords` **continua `false`**: as pegadas rendem 4–9% de sensíveis, bem
abaixo dos 20% que justificariam gastar a fatia sensível nelas, e as principais já rodam na
coleta geral. O script para refazer a medição direta está pronto (ver Pendências).

### H8 — miniaturas dos sensíveis (`sens_tracked`) precisam de teto?

`sens_tracked` por dia no banco real, só com a coleta geral: 18/10 458, 19/10 141, 20/10 3,
22/10 54, 23/10 44; miniatura média de 34 587 bytes. Nas medições válidas (H1 + H2), 99 de 991
anúncios (~10%) virariam `sens_tracked`. Com 5 249 anúncios por dia na fatia sensível, isso dá
no máximo ~525 por dia (só criativo novo conta, então menos), mais os ~50–460 da geral: **bem
abaixo de 1 500. Sem teto.** Disco: ~23–35 MB por dia.

### Achado: bloqueio silencioso da Meta

Das ~08:47 às ~09:03 de 23/10, **todas** as buscas (as do coletor real e as minhas) voltaram com
0 anúncios em ~6 s, com `fim_da_lista`, status `ok` e nenhum aviso de bloqueio. No banco real,
as coletas 203 a 223 (clickbank US, testosterona, libido, hair loss US, próstata, queda de
cabelo, emagrecer, diabetes BR…) ficaram todas com 0; a 224 (belly fat US, 09:03) já trouxe 25
anúncios e a 225 seguia rodando normalmente às 09:10. O coletor não reconhece isso como
bloqueio: as palavras gerais ganharam o próximo horário (+intervalo) sem ter trazido nada. As
minhas medições podem ter contribuído (o coletor real fazia coletas de 500 a cada ~3 min ao
mesmo tempo).

- **Feito no N2:** a contagem das palavras sensíveis ignora essa coleta vazia (ver "coleta vazia
  não conta" acima), então o bloqueio não poda palavra boa nem estraga o rendimento.
- **Não feito (sugestão):** um disjuntor no coletor — N coletas vazias seguidas de palavras que já
  renderam pausam a coleta por X minutos, como já acontece no bloqueio declarado.
- Observação: há muitos processos `[chrome-headless] <defunct>` no worker de coleta (o processo
  principal do contêiner não recolhe os filhos). Não mexi (não podia reiniciar nem matar
  processos).

## Desvios do plano

- **Histórico das coletas** na configuração `sensitive_keyword_history` (JSON por palavra) em vez
  de coluna em `collect_runs`: o N2 não podia criar migração. Uma migração futura pode mover.
- **Termos F e T fora das listas obrigatórias** (§11 do dicionário) não viram palavra: só os
  marcados `collect` (as listas obrigatórias), por orçamento — já são 722 palavras.
- **"Nome repetido em títulos e páginas de venda"** (§2 do plano) não vira palavra sozinho: só o
  termo `produto` conferido. A descoberta por repetição fica com a mineração do N4.
- **Portugal** só com a lista própria (`PT_SHARED` + `PT_ONLY`), não com todo o pt do Brasil.
- **Páginas sensíveis** limitadas a 50% da fatia do grupo (o plano não fixava a parte).
- **Sincronização diária condicional** (`sensitive_sync_wanted`): não roda com a coleta desligada
  ou sem léxico.
- `market_budgets()` sem argumento continua mostrando o orçamento cheio (é o que a tela de
  execuções usa); o agendador passa só a parte da geral.
- Os **pisos por país** podem passar a fatia de grupos pequenos (outros: 3 pisos × 80 = 240 de 262;
  na simulação, 340).
- O esquema de `adspy_test_c` foi recriado uma vez durante os testes (banco só de teste).

## Pendências

- Reiniciar os workers e conferir a primeira sincronização real e a matriz de cobertura no dia
  seguinte.
- Rever as assinaturas de checkout depois de alguns dias de coleta sensível.
- Decidir o tamanho de `sensitive_countries`/pesos (ponto de atenção acima).
- **H7 direta**: as 9 coletas das pegadas caíram no bloqueio silencioso. A decisão saiu das
  medições indiretas (4–9%). Se quiser confirmar, com a coleta real trazendo anúncios: copiar
  `n2_coleta_h7.py` (scratchpad da sessão; no contêiner está em `/tmp/n2med/coleta_h7.py`) e
  rodar `docker compose exec -T worker-coleta sh -c 'cd /app && python /tmp/n2med/coleta_h7.py'`;
  depois `python /tmp/n2med/analise.py /tmp/n2med/h7b`. Ele para sozinho depois de 2 coletas
  vazias seguidas. (`/tmp` do contêiner some quando ele é recriado.)
- **Disjuntor do bloqueio silencioso** no coletor (sugestão acima, não implementada): vale para
  a coleta geral também, que hoje perde a vez das palavras durante o bloqueio.
- Pôr aspas em "pressão alta" e "dor no joelho" no dicionário (H2), decisão manual.
- Disfarces (H1): grafia disfarçada repetida em 2+ páginas como sugestão manual, para o N4.

## Arquivos

- Novos: `app/backend/adspy/lexicon/keywords.py`, `app/backend/adspy/lexicon/coverage.py`,
  `app/backend/tests/test_sensitive_collect.py`.
- Alterados: `app/backend/adspy/jobs/scheduler.py`, `app/backend/adspy/collector/meta_browser.py`,
  `app/backend/adspy/collector/fixture.py`, `app/backend/adspy/ingest/tasks.py`,
  `app/backend/adspy/enrich/snowball.py`, `app/backend/adspy/jobs/handlers.py` (1 linha).
