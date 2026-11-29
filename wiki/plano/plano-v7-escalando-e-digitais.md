---
tipo: plano
data: 2026-11-29
status: executado em 29/11/2026 (commit e0766ce)
tags: [plano-v7, nichos-sensiveis, escalando, eua, franca, produtos-digitais, ebook]
---

# Plano v7 — Escalando agora (EUA e França) e Produtos digitais

Pedido do usuário em 29/11/2026: focar nos nichos sensíveis, no que está escalando quente nos EUA e na França, para
achar o que tem mais chance de modelar e vender rápido; e criar uma seção de produtos que dá para transformar em
ebook, ganhando só com a modelagem do criativo.

Regra do usuário no meio do trabalho: **o país é filtro, as listas não se misturam.** Cada tela mostra um país por
vez (seletor), com EUA e França primeiro.

Continua o [[plano-v5-nichos-sensiveis]]. Método de trabalho: sessão orquestra, cinco agentes Opus com esforço alto,
um pacote por agente em `registro/pacotes-v7/`.

## 1. Coleta puxada para EUA e França

- `settings.sensitive_collect` (seed e banco de verdade):
  - pesos de mercado: Brasil 25, EUA 35, LATAM 10, Europa 25, outros 5;
  - piso por nicho em BR, US e **FR**;
  - `focus_countries = ["US", "FR"]`: no rodízio das palavras sensíveis, país em foco recebe 3 coletas para cada 1 dos
    outros (`FOCUS_FACTOR = 3` em `jobs/scheduler.py`).
- Dicionário em francês: `seeds/lexicon_sensitive_fr.py` (1.764 termos, 220 palavras de coleta, 27 nichos e 6
  dimensões). Termos franceses também ligados aos conceitos já existentes (GLP-1 natural, cortisol, berberina, sal
  azul e outros) em `seeds/lexicon_sensitive.py`.
- Resultado no banco: dicionário na versão 4; palavras de coleta ativas na França **8 → 168**; os 86.456 criativos
  já classificados foram reclassificados com o dicionário novo.

## 2. Tela "Escalando agora" (`/sensiveis?visao=escalando`)

- Rotas: `GET /api/sensitive/hot/overview?country=US` e `GET /api/sensitive/hot/offers?country=US&...`
  (`api/routes/sensitive_hot.py`). Um país por chamada; país vazio, repetido ou inválido devolve 422.
- Nota "modelar e vender rápido" (`scoring/hot.py`, 0 a 100):
  - tração agora, até 50 pontos: anúncios ativos, criativos novos em 7 dias, crescimento em 7 dias e em 72 horas;
  - prova sem saturação, até 25: 7 a 60 dias no ar e poucos anunciantes;
  - facilidade de copiar, até 25: funil simples, preço e checkout conhecidos, conceito ou gancho identificado;
  - "não modelar" limita a nota a 25.
  - Velocidade: Rápido a partir de 70, Médio a partir de 45, senão Difícil.
- Calor do nicho (0 a 100): fatia de criativos novos, crescimento médio, anúncios ativos e número de anunciantes.
- Tela: seletor de país, faixa "Nichos mais quentes", lista de ofertas com motivos e avisos em texto simples.

## 3. Seção "Produtos digitais" (`/digitais`)

- Tabela `creative_digital` (migração 0009). Classificador por regras, sem IA e sem custo (`digital/classify.py`):
  - **Já é digital**: ebook, guia, receita, protocolo, desafio, planilha, curso; plataformas de infoproduto;
  - **Vira ebook**: ângulo de truque ou receita num produto físico (ex.: "pink salt trick", "astuce du sel rose").
  - Entende português, inglês, espanhol e francês. Nota `ebook_score` de 0 a 100.
- Tarefa `digital_classify` (fila `compute`), em lotes de 2.000. O agendador roda todo dia para os criativos novos e,
  na segunda-feira, repassa o acervo inteiro.
- Rotas: `GET /api/digital/offers`, `/facets`, `/status` e `POST /api/digital/backfill`. `model_score` = 60% da nota
  de ebook + 40% de tração. A ideia de ebook e o gancho saem por regra.
- Tela: seletor de país, abas "Tudo / Já é digital / Vira ebook", filtros de formato, língua, nicho, plataforma e preço.
  A língua fica na URL (`?lingua=en`) e volta a "Todas" ao trocar de país.

## 4. Conferido

- Testes: coleta e agendador, dicionário, nota e rotas de escalando, classificador e rotas de digitais. Ruff limpo.
  Frontend: `tsc`, `eslint` e `npm run build` sem erro.
- No navegador: `/sensiveis?visao=escalando` (EUA e França) e `/digitais` (França), sem erro no console.

## 5. O que ficou em aberto

- França ainda tem pouco acervo (168 ofertas sensíveis, nenhuma "Rápido"): a coleta reforçada começa a encher a
  partir das próximas rodadas. Se continuar sem "Rápido" com acervo maior, baixar os cortes em `scoring/hot.py`.
- ~~A lista dos EUA em Produtos digitais traz anúncio em espanhol sem botão de língua.~~ Resolvido em 29/11/2026:
  botões de língua na tela (EUA: inglês 417, espanhol 100).
- 10 termos repetidos antigos no dicionário (não franceses) continuam lá.
- 20 testes de `test_brief.py`, `test_export_md.py` e `test_llm.py` falham por causa da coluna `mode` de
  `modeling_briefs`, de outra frente de trabalho ainda sem migração no banco de teste. Não vem deste plano.

Páginas: [[plano-v5-nichos-sensiveis]], [[estado-atual]].
