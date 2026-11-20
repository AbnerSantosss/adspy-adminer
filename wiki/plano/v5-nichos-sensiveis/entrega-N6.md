---
tipo: entrega
data: 2026-10-23
tags: [plano-v5, nichos-sensiveis, revisao, entrega]
---

# N6: revisão final dos nichos sensíveis (entregue em 23/10/2026)

Fecha o [[plano-v5-nichos-sensiveis]]. Antes vieram [[entrega-N0]], [[entrega-N1]], [[entrega-N1b]],
[[entrega-N2]], [[entrega-N3]], [[entrega-N4]], [[entrega-N5a]] e [[entrega-N5b]]. As rotas estão
em [[contrato-api]] e a semente do léxico em [[dicionario-nichos-sensiveis]].

Resultado: **suíte completa 1675 ok, 11 pulados** (banco `adspy_test_b`, 4 min 41 s); `ruff check
adspy tests` limpo; frontend com tsc ok, eslint com 0 erros e os 16 avisos antigos. Depois da
mudança na mineração (abaixo), os testes do léxico e da mineração foram rodados de novo: 114 ok.
Sem commit.

## O que foi feito

1. **Processos zumbis do Chrome.** `init: true` na âncora `x-app` do `app/docker-compose.yml`. O
   worker de coleta acumulava 191 `chrome-headless <defunct>`.
2. **Disjuntor do bloqueio silencioso** em `adspy/ingest/tasks.py`. Ele dispara quando 5 coletas
   seguidas voltam vazias, sem erro, de alvos que já rendiam. Aí a coleta pausa por 1 hora e esses
   alvos voltam no fim da pausa, em vez de daqui a 24 horas. Testes em
   `tests/test_collect_breaker.py` (6 casos).
3. **Reinício dos workers** às 09:28 e da api depois do N5a. A semente foi aplicada no banco real
   (`lexicon_version` 2, 283 mudanças).
   - Reclassificação completa: 3.518 sensíveis e 4.151 duvidosos, de 24.622 criativos.
4. **Migração 0006** testada no banco limpo (c) e numa cópia do banco real. Ela desce e sobe de
   novo em ~2 s, sem erro. O banco real não foi rebaixado.
5. **Tarefas diárias enfileiradas à mão** às 11:20 (ids 36911, 36912 e 36913).
   - Problema: a rodada diária de 23/10 rodou à 00:17, ainda com o código antigo. Por isso
     `sensitive_keywords_sync`, `rollup_concepts` e `mine_lexicon` não entraram na fila, e a
     Cobertura e o "Lá fora × Brasil" apareciam vazios.
   - Os 3 jobs terminaram sem erro.
   - **822 palavras de coleta sensíveis em 27 nichos e 15 países**:
     - por país: BR 99, US 87, CA/AU/GB 83, MX/PE/AR/CL/CO 59, ES 57, PT 10, DE 9, IT 8 e FR 8;
     - por nicho: emagrecimento 195, desempenho masculino 153, calvície 120, próstata 42…
   - **83 conceitos que rodam lá fora e ainda não no Brasil**, como vinagre de maçã em jejum,
     cardo mariano, shilajit, garcinia e beta-sitosterol.
   - A primeira mineração deu 300 sugestões.
6. **Mineração mais limpa** (`adspy/lexicon/mine.py`, função `_term_words`).
   - A palavra solta que já faz parte de um termo de 2 ou mais palavras do mesmo idioma não vira
     mais sugestão. Exemplos: "hair" e "loss" de "hair loss"; "peso", "queda", "tratamento" e
     "medico".
   - Ela só volta quando sai como `forte` (lift ≥ 20, 90% num só nicho e 3 ou mais páginas), como
     "hiperplasia", "bexiga", "regrow", "fome" e "prostatica".
   - Teste novo: `test_palavra_de_dentro_de_um_termo_do_lexico_so_volta_se_for_forte`.
   - No banco real foram apagadas 108 sugestões pendentes que a regra nova descarta (só geradas pela
     máquina, nenhuma decidida por você). Restam 192 pendentes.
   - O worker geral foi reiniciado às 11:31 para carregar o código novo.

## Conferência visual da `/sensiveis` com dados reais

Tudo funcionando, no tema escuro, no claro e no celular (390 px, sem rolagem lateral; os filtros
viram o botão "Filtros").

| Aba | O que apareceu |
|---|---|
| Criativos | 2.443 sensíveis no ar (o padrão mostra só os ativos): Calvície 546, Emagrecimento 500, Desempenho masculino 197, Outros 1.484; Brasil 758, Exterior 1.694 |
| Ofertas | 1.063 |
| Anunciantes | 1.046 |
| Ângulos | 40. O selo "Novo na semana" aparece em todos porque a base começou em 18/10; é o esperado por enquanto |
| Lá fora × Brasil | 83 conceitos (depois das tarefas enfileiradas à mão) |
| Cobertura | Matriz nicho × país preenchida (antes mostrava "0 de 182") |
| Dicionário | Versão 2, 2.688 termos ligados, 10 desligados, 27 nichos. "Testar texto" com "v1agra" deu desempenho masculino, escrita disfarçada, risco alto e "pague na entrega" |

No dossiê (`/criativos/13991`), o cartão "Nicho sensível" aparece certo.

## Coleta

A Meta declarou bloqueio às 10:22 (run 241: "resposta GraphQL com erros e nenhum anúncio"). A
pausa padrão de 6 horas vai até as 16:22, e a coleta sensível começa depois disso. As runs 230 a
239 ficaram `partial`, com ~30 anúncios cada. Um `rollup_day` falhou às 06:05 porque rodou antes da
migração ("column products.sens_niches does not exist"); os seguintes passaram.

## Hipóteses que faltam

- **H3 (rendimento por país):** só depois de 7 dias de coleta sensível.
- **H5 (precisão na tela):** você confere 100 anúncios na `/sensiveis` (50 do Brasil e 50 de fora,
  pelo filtro "Onde roda"), com os botões Certo, Nicho errado e Não é sensível. Meta: 85% ou mais.
  Na amostra de 323 casos do N1b deu 94,6%.

## Limitações conhecidas (não feitas)

- **Facetas lentas quando a base crescer:** com mais de ~50 mil classificados, o filtro padrão passa
  da meta de 800 ms (~3 s com 200 mil). Ver [[entrega-N5a]].
- **Filtros antigos não seguem o Dicionário.** `adult_niche` e `health_niche` (em
  `_creative_filters.py` e `products.py`) e as categorias do v4 (`taxonomy.py`) leem a semente fixa
  (`adspy.lexicon.static`, guardada em cache). O que você mudar no Dicionário vale para a
  `/sensiveis`, mas não para esses filtros das telas gerais. Ficou assim de propósito: mexer neles
  arrisca mudar resultados das telas gerais.
- **Falta o botão no dossiê** para marcar como sensível um criativo que ficou "fora". O servidor já
  aceita `certo` com `niche`.
- **Título genérico nas ofertas:** 42 páginas do ClickFunnels têm o título "ClickFunnels™ -
  Marketing Funnels Made Easy", e outras têm "Home", "Home page" ou "Hotmart Club". Uma correção
  possível é ignorar títulos genéricos no enriquecimento e usar o domínio.
- **Funções privadas compartilhadas:** as rotas do léxico importam `_concept_for`, `_find_term` e
  `_SHORT` (`mine_tasks.py`) e `_host_path` (`tasks.py`).
- **Aviso do ruff na migração 0006** (ordem dos imports), igual ao das migrações 0003 a 0005; a
  pasta `alembic/` fica fora da checagem.

## Decisões que ficam com você

1. **Ligar o OCR das miniaturas:**
   1. somar `+ p["optional-dependencies"]["ocr"]` no alvo `worker` do `app/backend/Dockerfile`
      (linha 38);
   2. reconstruir os workers;
   3. ligar `sensitive_classify.ocr_enabled`.
2. **Teto da IA:** subir `ai_monthly_cap_usd` para US$ 8 a 10, ou baixar `ai_daily_max` para 100.
3. **Cadastrar a chave da IA e ligar `ai_enabled`**, para a IA resolver os ~4 mil duvidosos.
4. **Países e pesos da coleta.** Em CA, GB e AU, cada palavra só volta a cada ~95 dias.
5. **Aspas (frase exata)** em "pressão alta" e "dor no joelho".
6. **A fatia de 35%** da coleta diária ficou como no plano, porque não houve resposta.
