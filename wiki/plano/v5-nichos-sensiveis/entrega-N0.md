---
tipo: entrega
data: 2026-10-23
tags: [plano-v5, nichos-sensiveis, backend, banco, lexico, entrega]
---

# N0 — Fundação dos nichos sensíveis (entregue em 23/10/2026)

Parte de [[plano-v5-nichos-sensiveis]]; o conteúdo do léxico vem de [[dicionario-nichos-sensiveis]].
Resultado: suíte completa **1366 ok, 11 pulados** (banco `adspy_test_a`); `ruff check adspy tests` limpo;
frontend `npm run build` ok e `npm run lint` com 0 erros (os 16 avisos `react-refresh` já existiam).
Banco real migrado para a **0006 (head)** e semente carregada.

## O que foi feito

- **Migração** `alembic/versions/0006_nichos_sensiveis.py` (rev 0006, desce para 0005).
  - Tabelas novas: `lexicon_terms` (único por expressão `ux_lexicon_terms_expr` em
    `(dimension, coalesce(niche,''), lang, term, kind)`), `lexicon_suggestions`, `creative_sensitive`
    (1:1 com o criativo) e `concept_markets`.
  - Colunas novas:
    - `creatives.sens_tracked` (índice parcial);
    - `keywords`: `sens_niche`, `sens_key`, `source`, `exact_phrase`, `ads_sensitive_total`,
      `recent_yield`, `zero_runs`, `auto_paused_at`;
    - `pages`: `sens_niches` (GIN), `sens_ads`, `sens_promoted_at`;
    - `products`: `sens_niches` (GIN), `sens_primary`;
    - `landing_pages`: `funnel_type`, `funnel_signals`, `sens_niches`.
  - O downgrade tira só o que a 0006 criou.
- **Modelos**: `adspy/models/sensitive.py` (`LexiconTerm`, `LexiconSuggestion`, `CreativeSensitive`,
  `ConceptMarket`). As colunas novas entraram em `creatives.py` e `pages.py`, e a exportação em
  `models/__init__.py`.
- **Pacote `adspy/lexicon/`**:
  - `normalize.py` (520 linhas): `normalize_plain`, `normalize_term`, `deobfuscate` e
    `build_vocabulary`. Desfaz leet, letras "fancy", caracteres invisíveis, emojis no meio da
    palavra, letras esticadas e palavras soletradas com separador.
  - `match.py` (333 linhas): `compile_lexicon(rows, version)` gera um `Lexicon` com índice pela
    primeira palavra e por prefixo.
    - `match_terms(texto_norm, lex, lang=, field=, original=, plain=)` devolve `Hit`s.
    - `match_text(texto, lex, lang=, field=)` devolve `(hits, tinha_disfarce)`.
    - `Lexicon.terms_for(nicho, keys=, kinds=)`.
  - `static.py` (200 linhas): a semente estática, compilada uma vez.
    - `subject_terms(spec)`: termos do LIKE dos filtros.
    - `category_terms()` e `with_lexicon(categoria, spec)`: ligação com a taxonomia do v4.
    - `EXCLUDED_TERMS`.
  - `store.py` (69 linhas): `load_lexicon(session)` lê o banco, com cache por `lexicon_version`, e
    usa a semente estática quando a tabela está vazia. Também tem `get_version`,
    `bump_lexicon_version` e `clear_cache`.
- **Semente** `adspy/seeds/lexicon_sensitive.py` (1695 linhas): o dicionário transcrito em
  **2.661 linhas**, das quais 2.643 ativas e 18 inativas; 10 duplicatas foram resolvidas.
  - Por dimensão: nicho 2042, gancho 190, formato 169, risco 107, oferta 81, público 39 e funil 33.
  - 265 termos marcados `collect` e 69 não conferidos (`verified=False`).
- **Carga** `seeds/run.py::seed_lexicon` é idempotente e roda em `run_seeds` depois das configurações.
  - Cria as linhas que faltam, inclusive uma que tenha sido apagada.
  - Só corrige linhas com `source='semente'` e ativas: termo do usuário ou desativado fica como está.
  - Sobe `lexicon_version` quando algo muda.
- **Configurações** (`seeds/data.py` e `settings_meta.py`, grupo "Nichos sensíveis" na tela):
  - `sensitive_collect`: fatia diária de 35%, pesos por mercado br 40, us 20, latam 20, europe 15 e
    others 5, piso BR/US com rodízio, intervalos por rendimento, poda, promoção de página, WhatsApp
    e `footprint_keywords` (desligado);
  - `sensitive_classify`: `min_score` 0,7, `ai_low` 0,35, IA e OCR desligados com teto diário,
    `ocr_band` [0,2, 0,7], pesos por campo, `negative_penalty` e `hide_do_not_model`;
  - `sensitive_countries`: 15 países, normalizados e validados como lista de países;
  - `lexicon_version`: interna, sem tela.
  - Regras entre itens (`cross_errors`) devolvem **422** no `PATCH /api/settings`:
    - `ai_low` precisa ser menor ou igual a `min_score`;
    - no OCR, o valor "a partir de" precisa ser menor ou igual ao "até";
    - pelo menos uma fatia de mercado precisa ser maior que zero.
  - O assunto ganhou a ligação `lexicon` em `seeds/data.py`.
- **Filtros e taxonomia**:
  - `adult_niche` e `health_niche` (`_creative_filters.py`) e o filtro de produtos (`products.py`)
    usam `subject_terms`, que junta os termos antigos com os do léxico.
  - `taxonomy.py` passa cada categoria do v4 por `with_lexicon`.
  - O rótulo de `pele_antiidade` virou "Pele: rugas, manchas, acne e verrugas", porque o nicho
    pele do léxico inclui verrugas, psoríase e acne.
- **Frontend**: grupo `sensiveis` em `Settings.tsx` e no tipo `SettingGroup` (`types.ts`).

## Testes

- `tests/test_lexicon.py`: 22 testes, sem banco. Cobrem disfarces, guarda de termo curto, prefixo,
  termo maior vencendo o menor, idioma, `subject_terms` sem regressão e `with_lexicon`.
- `tests/test_lexicon_seed.py`: 6 testes.
  - A carga é idempotente e a versão vai de 0 a 1; também funciona sem as configurações.
  - Corrige só semente ativa; recria linha apagada.
  - `load_lexicon` usa a semente estática quando a tabela está vazia; o cache vale até a versão mudar.
- `tests/test_migration_0006.py`: roda as migrações 0001 a 0006 num esquema à parte (`mig0006`), sem
  passar pelo `alembic/env.py`, que aponta para o banco real.
  - Compara com os modelos (`compare_metadata`) nos objetos da 0006.
  - Testa o único por expressão: nulo conta como `''`.
  - Faz downgrade e upgrade de novo, tudo numa transação desfeita no fim.
- `tests/test_api_settings.py`: + países normalizados e validados; + regras entre itens.
- Testes ajustados:
  - `test_plano_v3.py::test_filtro_nicho_black_saude`: verruga agora entra em pele e em "todos";
    "Tartarugas de pelúcia" guarda o caso de "rugas" dentro de outra palavra.
  - `test_seeds.py`: `LexiconTerm` entrou na lista de modelos.

## Migração e semente

- **Banco de testes `adspy_test_a`**, pelo alembic de verdade: upgrade head, downgrade -1 (volta à
  0005) e upgrade head de novo, tudo ok.
  - Semente: 2661 termos e versão 1. A segunda carga não mudou nada.
  - Depois o esquema foi limpo.
- **Banco real** (com `lock_timeout` de 15 s): 0005 → **0006**.
  - `python -m adspy.seeds`: 4 configurações novas e 2661 termos; o resto ficou igual.
  - `lexicon_version` = 1; 2643 termos ativos.
  - Os 20.783 criativos ficaram intocados; `sens_tracked` = 0.
  - A API respondeu 200 em `/api/creatives` e `/api/settings`.

## Efeito medido no banco real (só leitura, nada gravado)

Os números abaixo foram medidos antes de tirar "cataratas" e "nervosismo", explicado mais adiante. Com
os dois fora, caem no máximo 6 trocas e 4 criativos no filtro de sono.

Taxonomia antes e depois do léxico, 20.783 criativos, sem os de categoria manual:

- **221 mudam de categoria.** Destinos principais:
  - emagrecimento: 28 de outros, 21 de moda, 16 de skincare, 14 de fitness, 12 de sono e 11 de casa;
  - desempenho masculino: 10 de sono e 8 de outros.
- Por categoria:
  - sobem: emagrecimento 297 → 422, desempenho masculino 564 → 590, dor articular 498 → 515,
    calvície 428 → 434 e diabetes 251 → 257;
  - descem: sono 575 → 551, outros 6577 → 6530 e moda 3323 → 3289.
- Ruído: 23 deixam de ser ruído e 1 passa a ser.

Filtros, contando quantos criativos cada um pega (antes → depois). **Nenhum filtro diminuiu.**

- **Adulto**: impotência 119 → 121, próstata 203 → 209, calvície 433 → 460; libido, cabelo e
  barba e íntimo ficaram iguais.
  - Todos: 1506 → 1524.
- **Saúde**: emagrecer 282 → 459, articulações 277 → 306, memória 90 → 126, sono 290 → 315,
  pele 403 → 473, menopausa 188 → 218, varizes 79 → 90 e audição 25 → 32.
  - Os demais subiram de 0 a 8.
  - Todos: 1936 → 2167.

### Quais termos puxaram as trocas

| Termo | Categoria | Trocas |
|---|---|---|
| bloating | emagrecimento | 48 |
| retención de líquidos | emagrecimento | 17 |
| sugar cravings | emagrecimento | 17 |
| inchaço | emagrecimento | 17 |
| GLP-1 | emagrecimento | 12 |
| tingling | dor articular | 11 |
| chronic pain | dor articular | 10 |
| barriga de cortisol | emagrecimento | 9 |
| lipedema | emagrecimento | 9 |
| numbness | dor articular | 7 |
| baixa testosterona | desempenho masculino | 7 |

Também aparecem Wegovy, Zepbound, transplante capilar, jato urinário fraco, hiperplasia prostática,
A1C e hemoglobina glicada.

Conferi exemplos de cada troca:

- **A maioria é acerto.** São anúncios de próstata, neuropatia (formigamento, hormigueo), GLP-1,
  drenagem e retenção, testosterona e zumbido que antes caíam em outros, moda, casa ou sono.
- **Dois termos eram ruído e foram tirados da taxonomia e dos filtros**, entrando em `EXCLUDED_TERMS`:
  - "cataratas": nos 2 criativos do banco era o passeio às Cataratas do Iguaçu;
  - "nervosismo": nos 4 criativos do banco eram curso de oratória, aula de canto e um romance.
  - O léxico continua com os dois para a classificação (N1).
  - Suíte refeita depois disso: 1366 ok.
- **Ficaram, por serem do dicionário, mas com aviso:**
  - "bloating" e "inchaço" levam para emagrecimento também anúncio de intestino e de gel para
    hematoma;
  - "losing weight" pegou um anúncio de ração para gato.

## Desempenho

- Casamento: cerca de 1,2 milhão de textos por minuto.
- O import da taxonomia leva cerca de 1,9 s, porque compila a semente uma vez.
- Classificação da taxonomia num lote de 2000 criativos reais: **108 criativos/s com o léxico,
  contra 131 sem**, 18% mais lenta.
  - Reclassificar os 20.783 levaria cerca de 3 min e 15 s.

## Decisões

- **Semente**:
  - "perdi _ kg" ficou de fora.
  - Inativos: manual, found, hers, keeps, roman, calibrate, Prima, té (es) e sobre (es).
  - "gas" (en) virou médio.
  - Turquia virou B; cortisol alto e insulina/insulin ficaram médios.
  - Guarda de termo curto forçada: TODAY, Record, Band, Encontro, Fantástico, Eliana, Einstein,
    Mais Você, Domingão, G1 e low T.
  - Nas duplicatas, vence a primeira.
- **As pegadas de coleta** (`collect`) só viram palavra de busca com `footprint_keywords` ligado.
- **Taxonomia**: ficam de fora
  - termo médio ou de truque de uma palavra;
  - produto que aparece em mais de um nicho;
  - produto não conferido;
  - palavra que um prefixo da mesma categoria já pega com peso igual ou maior.
- **Filtros LIKE**: ficam de fora produto, termo com menos de 5 letras e termo com palavra de até 2
  letras na ponta.
  - `EXCLUDED_TERMS` tira termos amplos demais.
  - Na calvície, também ficam de fora `couro_cabeludo` e `cabelos_brancos`.
- **Casamento**:
  - um termo menor coberto por um maior do mesmo trecho cede ao maior;
  - "R$ 197" vira "r 197";
  - "p3s0" não resolve: é ambíguo, por causa do 3.
- **Filtros e taxonomia leem a semente estática, não o banco.** O que o usuário editar no léxico
  pela tela vale para a classificação (N1), mas não chega a esses dois.

## Desvios e avisos

- Arquivos tocados fora da lista do N0:
  - `api/routes/settings.py`, para o 422 das regras entre itens;
  - `api/routes/products.py`, para o filtro de produtos usar o léxico;
  - os testes `test_api_settings.py`, `test_seeds.py` e `test_plano_v3.py`.
- "Band of brothers" casa o risco `band`: é um falso positivo aceito, porque o risco só pesa junto
  com outros sinais.
- Problema que já existia: o nicho `pet` (taxonomia v4) tem termos de software. Não mexi.
- O `ruff` em `alembic/` acusa erros que já existiam.
- **Ordem de deploy.** Os modelos foram editados antes da migração do banco real. Nesse intervalo,
  o worker rodou código novo contra o banco antigo, e **1 job `rollup_day` (id 32706, dia
  2026-10-23) falhou às 06:15** com `column products.sens_niches does not exist`.
  - Ele roda de novo a cada hora; não mexi em jobs.
  - Depois da migração não houve mais esse erro.
- **Incidente (não causado por mim).** Às 06:26 todos os contêineres reiniciaram juntos, inclusive
  `app-projeto-db-1`, que é de outro projeto, e o histórico de eventos do Docker foi zerado. Isso
  indica reinício do Docker Desktop ou do WSL. Não rodei nenhum restart.

## Pendências para os próximos

- **N1**: usar `store.load_lexicon(session)`, que tem cache por versão. Chamar
  `bump_lexicon_version` sempre que o léxico mudar.
- **N2**: as linhas `collect=True` (265) e as configurações de `sensitive_collect` estão prontas.
- Os 69 termos não conferidos ficam fora da taxonomia até alguém conferir.
- Os filtros e a taxonomia não seguem as edições do léxico no banco.
