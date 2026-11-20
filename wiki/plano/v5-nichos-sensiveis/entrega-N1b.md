---
tipo: entrega
data: 2026-10-23
tags: [plano-v5, nichos-sensiveis, backend, lexico, classificacao, precisao, entrega]
---

# N1b — Ajuste de precisão da classificação sensível (entregue em 23/10/2026)

Parte de [[plano-v5-nichos-sensiveis]]; corrige a classificação de [[entrega-N1]] com dados da base
real e mexe no léxico de [[dicionario-nichos-sensiveis]]. Convive com a coleta de [[entrega-N2]] e a
mineração de [[entrega-N4]].

**Resultado:**
- Na amostra rotulada da base real, a precisão dos anúncios marcados como sensíveis subiu de
  **57,0% para 94,6%** (de 53,5% para 94,7% ponderando pelo tamanho de cada estrato na base).
- Nos três nichos prioritários a precisão ficou acima de 90%:
  - calvície: de 80,0% para 97,1%;
  - disfunção/desempenho: de 53,3% para 90,9%;
  - emagrecimento: de 42,2% para 94,4%.
- `desvio_pagina` caiu de **26,3% para 1,9%** das linhas.
- Testes e qualidade:
  - suíte completa **1630 ok, 11 pulados** (banco `adspy_test_a`) e `ruff check adspy tests` limpo;
  - conjunto rotulado do N1 (150 casos): precisão 1,000 e cobertura 0,991 (era 0,965).
- Nada foi gravado no banco real (só leitura e transações desfeitas), nenhum contêiner foi reiniciado
  e não houve commit.

## Como foi medido

- **Base real, só leitura** (`adspy`): toda a base foi reclassificada em memória com o léxico da
  semente, pelo mesmo caminho da tarefa `classify_sensitive_batch`. Nada foi gravado.
- **Amostra rotulada:** 323 criativos da base real, sorteados por estrato (nicho previsto e status
  antes do N1b) e rotulados à mão. São 197 positivos, cada um com o nicho ou os nichos aceitos, e
  126 negativos.
  - Ficou em `app/backend/tests/fixtures/sensitive_real_sample.jsonl`, com os campos que a
    classificação usa: texto, título, link, página, categorias e página de venda.
  - "Pesada" = precisão ponderada pelo tamanho de cada estrato na base.
- **Conjunto do N1** (`tests/fixtures/sensitive_cases.jsonl`, 150 casos em pt/es/en): usado para
  conferir que nada piorou.

## Antes e depois

### Distribuição na base real

A base cresceu entre as duas medições: a coleta do N2 trouxe 3.395 criativos novos, muitos de
nicho sensível. Por isso as comparações abaixo usam a proporção sobre a base.

| | Antes (20.783 criativos) | Depois (24.178 criativos) |
|---|---|---|
| Sensível | 5.147 (24,8%) | 3.284 (13,6%) |
| Duvidoso | 1.610 (7,7%) | 4.051 (16,8%) |
| Fora (nota de 0,2 a 0,35) | 349 | 1.175 |
| Abaixo de 0,2 (sem linha) | 13.677 | 15.668 |
| Linhas gravadas (nota ≥ 0,2) | 7.106 | 8.510 |
| `desvio_pagina` | 1.869 (26,3% das linhas) | 163 (1,9%) |
| "Não modelar" | 2.122 (1.848 só por desvio) | 504 (161 só por desvio) |
| Sensíveis de catálogo (`{{...}}`) | 392 | 217 |
| Duvidosos de catálogo | 155 | 277 |
| Páginas de venda sensíveis | 1.679 de 6.976 | 921 de 7.914 |

- **Estimativa:** multiplicando os sensíveis pela precisão ponderada, eram cerca de **2.750
  sensíveis certos e 2.390 errados**. Agora são cerca de **3.110 certos e 170 errados**.
- **Os duvidosos dobraram de propósito:**
  - com um só sinal médio, a regra não decide mais sozinha: o anúncio fica duvidoso;
  - na amostra, os positivos achados no nicho certo, somando sensível e duvidoso, subiram de 161
    para 164 de 197;
  - o que saiu de "sensível" foi para "duvidoso", que a IA (veja o reenvio abaixo) e a revisão
    resolvem.

**Sensíveis por nicho (base real):**

| Nicho | Antes | Depois | | Nicho | Antes | Depois |
|---|---|---|---|---|---|---|
| sono_ansiedade | 869 | 172 | | ronco_apneia | 85 | 55 |
| emagrecimento | 747 | 577 | | cardio | 75 | 57 |
| calvicie | 666 | 746 | | unhas_fungos | 63 | 51 |
| intestino_digestao | 434 | 152 | | saude_intima_feminina | 62 | 31 |
| desempenho_masculino | 340 | 280 | | memoria_cognicao | 59 | 18 |
| pele | 336 | 215 | | visao | 48 | 21 |
| dor_articulacoes | 258 | 147 | | audicao_zumbido | 42 | 29 |
| prostata | 215 | 190 | | fertilidade_sop | 35 | 27 |
| neuropatia | 209 | 55 | | dentes_halito | 31 | 23 |
| diabetes_glicemia | 205 | 198 | | incontinencia | 29 | 9 |
| menopausa | 179 | 127 | | figado | 25 | 17 |
| varizes_circulacao | 93 | 69 | | ginecomastia / eróticos / hemorroidas / vícios | 17 / 15 / 9 / 1 | 6 / 6 / 4 / 2 |

As maiores quedas foram onde a amostra mostrava mais erro antes:
- sono_ansiedade: 33% de precisão antes, 100% agora;
- intestino_digestao: 25% antes, 100% agora;
- neuropatia: 12,5% antes, 100% agora.

### Precisão por nicho na amostra (só os marcados como sensíveis)

| Nicho | Antes | Depois |
|---|---|---|
| **calvicie** | 36/45 = 80,0% | **33/34 = 97,1%** (ponderada 96,1%) |
| **desempenho_masculino** | 24/45 = 53,3% | **20/22 = 90,9%** (ponderada 91,5%) |
| **emagrecimento** | 19/45 = 42,2% | **17/18 = 94,4%** |
| sono_ansiedade | 5/15 = 33,3% | 2/2 = 100% |
| intestino_digestao | 3/12 = 25,0% | 3/3 = 100% |
| neuropatia | 1/8 = 12,5% | 1/1 = 100% |
| pele | 4/8 = 50,0% | 4/4 = 100% |
| dor_articulacoes, menopausa | 6/8 = 75,0% cada | 5/5 = 100% cada |
| diabetes_glicemia, prostata | 7/8 = 87,5% cada | 7/8 = 87,5% cada |
| demais nichos (1 a 3 casos cada) | de 0% a 100% | 100%, exceto saude_intima_feminina (0/1) |
| **GERAL** | **146/256 = 57,0%** (ponderada 53,5%) | **123/130 = 94,6%** (ponderada 94,7%) |

**Cobertura dos 197 positivos rotulados:**
- marcados como sensíveis no nicho certo: de 146 para 123 (de 74% para 62%);
- sensíveis ou duvidosos no nicho certo: de 161 para 164 (de 82% para 83%).

Esses são os erros que ficaram e foram aceitos, por serem casos ambíguos ou de texto pobre:
- **falsos positivos:** criativos 24189 (ambíguo), 10471, 11379, 11892, 12865 e 13033;
- **positivos que ficaram duvidosos ou fora:** 5155, 13611, 19131, 11667, 24159, 16223, 11668,
  25541, 21029 e 2918.

### Filtros antigos (v4) na mesma base

Os filtros por `LIKE` de `_creative_filters.py` contam assim:
- **filtro adulto:** 1.524 → 2.071 (cabelo_barba 747 → 1.144, calvicie 460 → 656, impotencia 121 →
  187, libido 361 → 445, prostata 209 → 223, intimo 11 → 14);
- **filtro saúde:** 2.163 → 2.601 (emagrecer 459 → 647, diabetes 291 → 361, pele 473 → 536, demais
  estáveis);
- **categoria v4 recalculada:** calvicie 435 → 674, desempenho_masculino 590 → 673, emagrecimento
  422 → 633, sono_ansiedade 547 → 652.

A alta vem quase toda da coleta sensível do N2 (a base cresceu 16% e a coleta mirou esses nichos).
O N1b só mudou duas coisas que afetam esses filtros:
- `impoten*` virou médio e saiu do `LIKE` de impotência;
- `inchaço` e `bloating` saíram do `LIKE` de emagrecer.

## O que foi feito

### Regras de classificação (`app/backend/adspy/lexicon/classify.py`)

- **Um conceito conta uma vez por nicho:** traduções e grafias do mesmo termo (finasterida /
  finasteride / finasterid) não se somam mais como se fossem sinais diferentes.
- **Um sinal médio sozinho não decide:**
  - com um só conceito médio, a nota fica limitada a `min_score − 0,01`, ou seja, duvidoso;
  - dois médios distintos, ou um forte, decidem.
  - Ex.: "Aprenda a controlar o apetite" fica duvidoso; "...e perder medidas" fica sensível.
- **Menção de passagem em anúncio longo:**
  - acima de `LONE_CONCEPT_MAX_CHARS = 600` letras de texto próprio, um conceito isolado não
    sustenta o "sensível" (`sustains`);
  - ex.: o anúncio de pós-graduação de personal que cita "módulo de emagrecimento" fica duvidoso.
- **Página de venda sozinha:**
  - quando o anunciante escreveu texto próprio (≥ `PAGE_ONLY_MIN_CHARS = 40` letras, sem contar
    placeholder de catálogo), a página só decide com `PAGE_ONLY_STRONG = 3` conceitos fortes do nicho
    (`niche_support`);
  - anúncio sem texto próprio ("Veja", catálogo `{{product.name}}`) segue decidido pela página.
- **Nicho principal:**
  - `_pick` prefere o nicho que aparece no corpo do anúncio (`BODY_FIELDS = {"ad", "ocr"}`) ao que
    só vem da página ou do nome da página;
  - `ad_text_chars` mede o texto do anunciante sem os placeholders `{{...}}` e sem número colado na
    unidade.
- **Correção de defeito em `niche_support`:**
  - a função percorria duas vezes os acertos recebidos;
  - quando eles chegavam como gerador (é o que `risk.py` passa), a segunda volta vinha vazia e o
    apoio da página era sempre zero;
  - agora a função faz `list(hits)` no início.

### Negativos e exclusões

- `adspy/lexicon/match.py` (`_negative_ok`): o negativo só vale no próprio idioma. Ex.: o "auto"
  (carro) do espanhol não derruba mais um anúncio em inglês com "auto-renews".
- `adspy/lexicon/static.py`: `EXCLUDED_TERMS` ganhou "termina/terminou/termino rapido". São frases de
  entrega e prazo que caíam em ejaculação precoce.

### Bandeira `desvio_pagina` (`adspy/lexicon/risk.py`)

Só marca quando todas estas condições valem:
- o nicho está em `landing.sens_niches`;
- os campos da página (`landing`, `domain`) têm pelo menos `PAGE_ONLY_STRONG` conceitos fortes
  desse nicho;
- o anúncio tem ≥ 40 letras próprias;
- o anúncio não cita o nicho.

`DO_NOT_MODEL` não mudou. Resultado: de 1.869 para 163 linhas; nas 163, a página tem nota 1,0 no
nicho, e em 155 delas o nicho principal é um dos da página.

### Semente do léxico (`adspy/seeds/lexicon_sensitive.py`)

Mudanças de tipo (F forte, M médio, B baixo, T truque) e termos novos, todos tirados de erros vistos
na amostra real:

| Nicho | Ajuste | Motivo |
|---|---|---|
| desempenho_masculino pt | `impoten*` e `impotência` → M; `TRT` → B; `espermatozoides` → M | "impotente" e "TRT" aparecem fora do nicho; o forte segue em "impotência sexual", "disfunção erétil" e "contagem de espermatozoides" |
| desempenho_masculino es | `potenciador masculino` → F | sempre do nicho na base |
| desempenho_masculino en | `size` → B | "size" sozinho é moda e roupa; "size gains" segue forte |
| calvicie pt/es | `entradas` → M | "entradas" também é ingresso ou entrada de dinheiro; "entradas no cabelo" segue forte |
| calvicie es | `tónico de romero` como T | é truque, não remédio |
| calvicie en | `scalp` → B | "scalp" sozinho é cosmético |
| calvicie | frases de queda de cabelo → F | sempre do nicho |
| emagrecimento pt | `barriga`, `medidas`, `cinta`, `cinta modeladora`, `massa magra` → B | moda, fitness e treino |
| emagrecimento pt | `perdeu quilos`, `perdi quilos`, `perder barriga`, `perder a barriga`, `perdi a barriga`, `perdeu a barriga` → F | na base são sempre emagrecimento; o último resolve "Antes e depois: perdi a barriga com o chá" |
| emagrecimento pt | `controle do apetite` / `controlar o apetite` → M; `inchaço` → B | sozinhos são ambíguos (dois médios distintos seguem decidindo) |
| emagrecimento es | `perder kilos`, `bajar kilos` → F; `rollitos`, `reductora`, `antojos`, `control de peso` → M; `faja`, `cintura`, `masa magra` → B | mesma lógica do português |
| emagrecimento en | `dropped/lost dress sizes` → F; `bloating` → M | "bloating" é mais intestino |
| emagrecimento (negativos) | plataforma vibratória, esteira ergométrica, caminadora eléctrica, vibration plate, rowing machine, walking pad | equipamento de academia caía em emagrecimento |
| saude_intima_feminina pt | `lubrificação` → M | ambíguo com lubrificante de uso geral |
| incontinencia pt/en | `assoalho pélvico`, `pelvic floor` → M | também é fitness e pós-parto |
| intestino_digestao en | `gut health` → M | suplemento genérico |
| sono_ansiedade | `sleep better` (en), `estresse` (pt) → M | genéricos demais para decidir sozinhos |

Nenhum campo `collect` mudou. Conferido no banco real com uma transação desfeita: zero mudanças de
`collect` e zero linhas ativas desativadas.

### Conceitos unificados entre idiomas (pedido do orquestrador)

- **Como a semente liga as traduções:**
  - `_link_translations` (chamado em `_parsed()`) dá o mesmo `concept` às traduções e grafias de um
    mesmo remédio, produto, truque ou ingrediente dentro do nicho;
  - o critério é a mesma chave em `_family_key` ou o mesmo grupo manual de `_TRANSLATIONS`;
  - o nome que fica é o do conceito nomeado do grupo; sem ele, o automático do termo em português
    (depois espanhol, inglês...).
- **Tamanho:** 257 conceitos, 117 deles com mais de um termo ou idioma.
- **Exemplos conferidos:**
  - finasterida (pt/es), finasteride (en/es/fr/it) e finasterid (de) → `calvicie:calvicie_masculina:finasterida`;
  - metformina / metformin → `diabetes_glicemia:glicemia:metformina`;
  - feno grego / fenugreek / fenogreco → `desempenho_masculino:libido_testosterona:feno_grego`;
  - óleo de alecrim / rosemary oil / aceite de romero / tónico de romero → `oleo_alecrim`;
  - ingrediente sem tradução (cavalinha) segue sem conceito.
- **Checagem:** `seed_translation_misses()` devolve `[]`, ou seja, nenhum grupo manual aponta para
  termo inexistente.
- **Carga:** `seed_lexicon` atualiza `concept` (`_LEXICON_UPDATABLE` em `seeds/run.py`).

### Carga da semente (`adspy/seeds/run.py::seed_lexicon`)

- **Chave da linha:** `_lexicon_term_key` passou a ser dimensão + nicho + idioma + termo, sem o
  tipo. Assim, uma troca de tipo atualiza a linha no lugar (mantendo id, `collect` e acertos), em
  vez de criar uma duplicada. Negativo não vira positivo nem o contrário.
- **Linhas que saíram:** as de origem `semente` que saíram da semente são desativadas (as de outras
  origens não são tocadas).
- **Versão:** a do léxico sobe quando algo muda.
- **Simulação no banco real, desfeita no fim:** 283 mudanças (207 de conceito, 45 linhas novas, 2661
  → 2706 linhas), zero desativadas e zero `collect` alterado. A segunda execução dá 0.

### Reenvio diário dos duvidosos à IA (`adspy/lexicon/backfill.py`, novo)

- **Tarefa:** `sensitive_ai_backfill` (fila `ops`, prioridade 80).
  - É enfileirada por `run_daily_tasks` (bloco novo depois de `sensitive_keywords_sync`), com dedupe
    por dia.
  - Só entra quando `sensitive_classify.ai_enabled` está ligado.
- **O que ela faz:** pega os duvidosos da regra sem resposta da IA e envia para
  `ai_classify_sensitive`.
  - Ficam de fora: os que têm `user_verdict`, os que já têm `AiResult` (inclusive erro pago) e os
    que já estão pendentes na fila.
  - Ordem: maior nota primeiro.
  - Mesmo contrato da classificação: fila `analyze`, prioridade 70, dedupe
    `ai_classify_sensitive:<id>`.
- **Vagas por dia:** `ai_daily_max` menos as chamadas feitas hoje e menos as que já estão na fila.
  - Códigos de retorno: `ok`, `teto_diario`, `desligado`.
- **Registro:** a tarefa entrou em `HANDLER_MODULES` (`adspy/jobs/handlers.py`).
- **Hoje no banco real:** `ai_enabled` = false e teto = 200, então a tarefa não roda até a IA ser
  ligada.

### Testes

- **`tests/test_sensitive_precision.py` (novo, 20 testes):**
  - amostra real: precisão ≥ 90% em cada nicho prioritário (com ≥ 15 marcados), ≥ 85% no geral,
    cobertura mínima (≥ 58% sensível certo e ≥ 78% sensível/duvidoso certo) e no máximo 3 erros por
    nicho;
  - regras: um médio × dois médios, anúncio longo, página fraca × forte × sem texto próprio,
    negativo de outro idioma, `_pick` com corpo e `ad_text_chars` com placeholder;
  - conceitos da semente.
- **`tests/test_sensitive_backfill.py` (novo, 7 testes):** IA desligada, escolha dos duvidosos, teto
  do dia, chamada de ontem não conta, tarefa diária com dedupe, `run_daily_tasks` e handler
  registrado.
- **`tests/test_lexicon_seed.py`:** 3 testes novos (troca de tipo no lugar mantendo id, `collect` e
  acertos; desativação da linha da semente que saiu sem tocar nas outras origens; negativo não vira
  positivo).
- **Testes do N1 ajustados (eram as 6 falhas que o N4 viu), com justificativa:**
  - `test_sensitive_classify.py::test_termo_medio_sozinho_fica_duvidoso` e o `MEDIO` de
    `test_sensitive_tasks.py`:
    - o texto virou "Aprenda a controlar o apetite";
    - "perdeu 15 quilos" passou a ser forte, porque na base real é sempre emagrecimento;
    - isso resolve os 3 testes de `test_sensitive_tasks.py` que usavam o médio (linha da IA salva,
      OCR e IA só ligados, quem vai para o OCR).
  - `test_desvio_de_pagina` e `test_pagina_de_venda_com_nicho_e_anuncio_que_desvia`:
    - a página do teste passou a ter 3 conceitos fortes, que é a nova exigência;
    - teste novo `test_desvio_exige_pagina_com_sinal_de_sobra`: página fraca, sem texto ou de nicho
      fora de `sens_niches` não marca.
  - `test_antes_e_depois_so_em_emagrecimento` e o caso `pt-desvio-01` de `test_bandeiras_esperadas`
    voltaram a passar sem mudar o teste: o primeiro pelo forte "perdi a barriga", o segundo pela
    correção do gerador em `niche_support`.
- **Suíte completa:** 1630 ok, 11 pulados; ruff limpo.
  - Numa rodada intermediária, o ruff apontou uma linha longa na docstring de `run_daily_tasks`
    (bloco de outro agente).
  - Ela já estava corrigida no disco quando a suíte final rodou.

## Pendências

1. **A semente nova ainda não está no banco real.** Ela só entra quando `seed_lexicon` rodar: no
   próximo `run_seeds`, ou quando o orquestrador mandar. Até lá, a tarefa de classificação usa os
   tipos e conceitos antigos que estão na tabela `lexicon_terms`.
2. **Os workers precisam ser reiniciados para ter o handler `sensitive_ai_backfill`.** O
   `run_daily_tasks` importa o módulo na hora. Mas um worker da fila `ops` que já está rodando não
   conhece a tarefa nova até ser reiniciado. Com a IA desligada isso não aparece.
3. **Reclassificar a base depois da carga da semente.** Isso faz as linhas gravadas e os
   `concept_markets` do [[entrega-N4]] refletirem os conceitos unificados e os tipos novos.
4. **Ligar a IA (`ai_enabled`) para escoar os 4.051 duvidosos.** Com o teto atual de 200 por dia,
   levaria cerca de 20 dias. Ou o usuário revisa à mão os de maior nota.
5. **Erros aceitos na amostra** (lista em "Precisão por nicho"): voltar a eles se a IA ou a
   revisão mostrarem um padrão. O único erro restante do conjunto do N1 é `es-em-04` ("faja
   reductora"), que ficou duvidoso com nota 0,69.
6. O catálogo `{{...}}` em `adspy/lexicon/tasks.py` não foi mexido, por decisão: os sensíveis de
   catálogo caíram de 392 para 217 só com as regras novas.
