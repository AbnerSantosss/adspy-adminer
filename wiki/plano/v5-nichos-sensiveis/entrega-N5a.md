---
tipo: entrega
data: 2026-10-23
tags: [plano-v5, nichos-sensiveis, backend, api, entrega]
---

# N5a: servidor (API) dos nichos sensíveis (entregue em 23/10/2026)

Parte de [[plano-v5-nichos-sensiveis]]. Parte da base de [[entrega-N0]] e usa a classificação de
[[entrega-N1]] e [[entrega-N1b]], a IA de [[entrega-N3]] e a comparação entre países de
[[entrega-N4]]. As rotas, os campos e os erros estão em [[contrato-api]] (a seção **Mudanças** de
lá diz o que ficou diferente da primeira versão). As telas que usam essas rotas são do
[[entrega-N5b]].

Resultado: suíte completa **1675 ok, 11 pulados** (banco `adspy_test_e`); `ruff check adspy tests`
limpo. Nenhuma migração nova. O banco real foi só lido.

## Rotas

Todas em `/api`. Os roteadores entram sozinhos pela descoberta automática de
`adspy/api/routes/__init__.py`, sem editar o `main.py`.

**Nichos sensíveis** (`adspy/api/routes/sensitive.py`), 8 rotas:

| Rota | O que faz |
|---|---|
| `GET /sensitive/creatives` | Grade dos criativos classificados, com filtros, ordem e paginação. |
| `GET /sensitive/facets` | Contagens de cada filtro (cada grupo ignora o próprio filtro), abas e mercado. |
| `GET /sensitive/offers` | Ofertas (produto ou página de venda) com criativos, anunciantes e ativos. |
| `GET /sensitive/advertisers` | Anunciantes com anúncios sensíveis. |
| `GET /sensitive/angles` | Ângulos e mecanismos (conceitos), com crescimento em 7 dias e países. |
| `GET /sensitive/gaps` | "Lá fora × Brasil" (tabela `concept_markets`), com cartões de exemplo. |
| `GET /sensitive/coverage` | Matriz nicho × país da coleta. |
| `POST /sensitive/creatives/{id}/feedback` | Correção manual (`certo`, `nicho_errado`, `nao_sensivel`). |

**Léxico** (`adspy/api/routes/lexicon.py`), 10 rotas:

| Rota | O que faz |
|---|---|
| `GET /lexicon/tree` | Árvore dos nichos, subnichos e dimensões, com termos e anúncios. |
| `GET /lexicon/terms` | Lista de termos com filtros e busca sem acento. |
| `POST /lexicon/terms` | Cria termo (sobe a versão do léxico). |
| `PATCH /lexicon/terms/{id}` | Edita termo. |
| `DELETE /lexicon/terms/{id}` | Apaga termo; termo da semente só é desligado. |
| `GET /lexicon/suggestions` | Sugestões da mineração. |
| `POST /lexicon/suggestions/{id}/accept` | Aceita (vira termo). |
| `POST /lexicon/suggestions/{id}/reject` | Recusa. |
| `POST /lexicon/test` | Testa um texto no classificador sem gravar nada. |
| `POST /lexicon/reclassify` | Enfileira a reclassificação, sem repetir uma que já está na fila. |

**Rotas que já existiam e mudaram:**
- `GET /creatives/{id}` (dossiê) ganhou a chave `sensitive` (`null` sem classificação).
- `GET /ai/results` ganhou `blocked` e, em cada item, `hidden` para criativo "não modelar"
  (tradução e adaptação de criativo bloqueado vem com `output: null`).

## Arquivos

Novos:
- `app/backend/adspy/api/routes/sensitive.py` e `lexicon.py` (as rotas).
- `app/backend/adspy/api/routes/_sensitive_query.py`: filtros comuns (`SensitiveFilters`), o bloco
  `sensitive` do cartão e do dossiê e as facetas com cache de 5 minutos. O `_` no nome tira o
  módulo da descoberta de rotas e evita importação circular com `creatives.py`.
- `app/backend/adspy/schemas/sensitive_block.py`, `sensitive.py` e `lexicon.py`.
- `app/backend/tests/test_api_sensitive.py` (22 testes) e `test_api_lexicon.py` (17, contando o
  parametrize).

Alterados:
- `app/backend/adspy/api/routes/creatives.py` e `schemas/creatives.py` (dossiê com `sensitive`).
- `app/backend/adspy/api/routes/ai.py` e `schemas/ai.py` (`blocked`, `hidden`).
- `app/backend/tests/test_api_creatives.py`: o teste do dossiê espera a chave nova `sensitive`.

## Testes

- `test_api_sensitive.py`, **22 ok**: grade e filtros; 422 em valor fora da lista; abas e
  mercado; dimensões; "esconder não modelar" pela configuração; idioma, busca e tipo de mídia;
  ordem e paginação; bloco `sensitive`; facetas e cache; ofertas; anunciantes; ângulos; gaps;
  cobertura; feedback nos três vereditos e sem classificação; dossiê; IA bloqueada.
- `test_api_lexicon.py`, **17 ok**: árvore vazia e com contagens; criar, editar e apagar com a
  versão subindo de 1 a 4; 409 de duplicata no POST e no PATCH; filtros e busca sem acento
  (`q=Quéda`); termo da semente só desliga; 422 no POST; termo curto (`DHT`) com proteção e peso
  padrão; dimensão `gancho` sem nicho; sugestões (listar, aceitar, recusar, 409, 404, aceitar
  recusada); teste de texto sem gravar; reclassificação sem repetir e job novo depois de mudança;
  mudança no léxico limpa o cache das facetas.
- Suíte completa: **1675 ok, 11 pulados**, em 4 min 20 s.

## Desempenho das facetas

A meta do plano era abrir as facetas em menos de 800 ms.

**No banco real de hoje** (só leitura, transação `READ ONLY`), está dentro da meta:

| Filtro | Criativos | Tempo |
|---|---|---|
| padrão | 2.443 | 150–235 ms |
| nicho calvície | 546 | 90–110 ms |
| mercado BR | 758 | 170–180 ms |
| sensível + duvidoso | 5.852 | 330–400 ms |

**Com 200 mil criativos sintéticos** (no banco de teste, 184 mil classificados), passa da meta:

| Filtro | Criativos | Tempo |
|---|---|---|
| padrão | 69.203 | ~3,1 s |
| sensível + duvidoso | 92.151 | ~3,9 s |
| nicho calvície | 23.135 | ~1,1 s |
| mercado BR + risco | 11.576 | ~0,8 s |
| aba emagrecimento + gancho + idioma | 1.923 | ~0,6 s |

O que o `EXPLAIN` mostrou: a contagem de 22 grupos de uma vez (`GROUPING SETS`) e o `unnest` das
listas de cada criativo levam a maior parte do tempo. O Postgres está com `work_mem` de 4 MB e
`shared_buffers` de 128 MB.

Tentativas que **não** melhoraram (resultados iguais, tempo igual ou pior), por isso a consulta
ficou como estava:
- uma agregação por grupo com `UNION ALL` sobre uma CTE: 2,5–3 s;
- `work_mem` de 64 MB na transação: sem ganho;
- um fluxo único de pares (grupo, valor) com `LATERAL`: passou de 10 minutos, descartado;
- contar no Python: cerca de 3 vezes mais lento.

A mesma combinação de filtros repetida em até 5 minutos sai do cache e volta na hora.

## Decisões

- **Funções privadas do N1b.** Para não copiar lógica, as rotas do léxico importam
  `_concept_for`, `_find_term` e `_SHORT` de `adspy/lexicon/mine_tasks.py` e `_host_path` de
  `adspy/lexicon/tasks.py`.
- **409 garantido no `_save` do termo.** A busca de duplicata roda com `db.no_autoflush`. Sem isso
  o autoflush gravava o termo repetido antes da checagem e o erro virava 500 em vez de 409.
- **Feedback** confere o nicho antes de criar a linha de classificação, para não deixar linha pela
  metade quando a resposta é 422.
- **`sort=score`** usa a nota do app (`Creative.score`), igual à grade principal.

## Pendências

- **Reiniciar a API** para as rotas novas aparecerem no app em uso. Não reiniciei porque a regra
  desta etapa era não mexer no contêiner. As telas do [[entrega-N5b]] dependem disso.
- **Facetas com base grande.** Hoje está rápido. Quando a base ativa classificada passar de umas
  50 mil linhas, o filtro padrão vai passar de 1 s. Saídas possíveis: contagem pronta por noite
  (tabela materializada), mais memória para o Postgres (`work_mem`, `shared_buffers`), ou contar
  os grupos mais caros (conceito, ingrediente) só quando o painel deles for aberto.
- **Funções privadas do N1b.** Se o N1b renomear `_concept_for`, `_find_term`, `_SHORT` ou
  `_host_path`, as rotas do léxico quebram (os testes pegam). O ideal é torná-las públicas.
- **Falso negativo pelo dossiê.** O servidor já aceita `certo` com `niche` num criativo `fora`
  (vira `sensivel`); falta o botão na tela (pendência do [[entrega-N5b]]).
