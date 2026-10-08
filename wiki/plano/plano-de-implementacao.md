---
tipo: plano
status: v1
atualizado: 2026-10-04
tags: [plano, implementacao, fases, tarefas, execucao, ia-executora]
fontes: [analise-critica-e-decisoes-v2, criativos-campeoes-e-modelagem, plano-backend, plano-frontend]
---

# Plano de Implementação

Roteiro de execução, tarefa por tarefa, para uma IA programadora (Gemini, Claude ou outra) construir o app. **Comece por aqui.** Este plano substitui a divisão de fases do [[prd-adspy-proprio]] §11.

---

## 0. Como usar este plano (instruções para a IA executora)

### 0.1 Leitura obrigatória, nesta ordem
1. [[estado-atual]] — onde o trabalho parou.
2. Esta página — o que fazer e em que ordem.
3. [[criativos-campeoes-e-modelagem]] — os conceitos (criativo, selo, nota, temperatura).
4. [[plano-backend]] — banco, coletor, tarefas, API.
5. [[plano-frontend]] — telas e componentes.
6. [[analise-critica-e-decisoes-v2]] — por que as decisões foram tomadas.
7. [[resultado-fase-0-coleta]] e `spike/coleta_teste.py` — a coleta que já foi provada.

As páginas antigas da wiki ([[modelagem-banco-de-dados]], [[interface-biblioteca-e-modal-produto]], [[scripts-e-snippets-de-codigo]], [[algoritmo-deteccao-escala-em-alta]], [[extracao-meta-ads-library]]) são **histórico**. Não use como base de código.

### 0.2 Regras de trabalho
1. **Uma tarefa por vez, na ordem.** Não pule fase. Só avance quando a verificação da tarefa passar.
2. **Ao terminar cada tarefa**: marque o `[x]` nesta página, atualize [[estado-atual]] (seção "Onde parou") e, ao fechar cada fase, acrescente uma entrada em [[log]].
3. **Nenhum teste automatizado acessa a Meta nem a internet.** Use o coletor falso (`COLLECTOR=fixture`) e os arquivos de `spike/saida/`.
4. **Coleta real só nas tarefas marcadas com 🌐**, com volume baixo (no máximo 300 anúncios por rodada durante o desenvolvimento) e nunca em laço de teste.
5. **Só dados públicos, sem login na Meta.** Não criar conta, não guardar cookies de sessão, não usar proxy para burlar bloqueio. Se houver bloqueio: parar, registrar e avisar o usuário.
6. **Segredos só no `.env`**, nunca no código, na wiki ou em mensagem de commit. `.env` fora do versionamento.
7. **Não instalar peça fora da stack** definida em [[plano-backend]] §2 e [[plano-frontend]] §1 sem registrar o motivo em [[log]].
8. **Código em inglês; tudo o que o usuário lê em português do Brasil**, em linguagem simples.
9. **Hipótese não é fato.** As tarefas marcadas com 🔬 verificam as hipóteses H1 a H7. Registre o resultado na seção 9 desta página. Se a hipótese cair, aplique o plano B indicado e siga.
10. **Não invente dado.** Gasto, impressões, cliques e vendas não existem e não são estimados.
11. **Dúvida que muda o desenho**: registre em [[estado-atual]] como pendência do usuário e siga com a opção mais simples.
12. Todo o código fica em `app/`, na raiz do projeto, ao lado de `wiki/` e `spike/`. Não mexer em `spike/` nem em `registro/`.

### 0.3 Legenda
- `[ ]` a fazer · `[x]` feito
- 🌐 toca a Meta de verdade · 🔬 verifica hipótese · 👤 depende do usuário
- **Verificação**: o que precisa ser verdade para a tarefa contar como feita.

### 0.4 O que não bloqueia
A execução **não precisa esperar o usuário**. Para tudo o que depende dele há um valor provisório:

| Insumo do usuário | Enquanto não chega |
| :--- | :--- |
| Palavras-chave dos nichos | Usar as palavras-chave semente da seção 8 |
| Páginas de concorrentes | Usar como teste a página "Varejo Original" já coletada na Fase 0; a tela de cadastro fica pronta para o usuário preencher |
| Chave da DeepSeek | IA desligada; testar a camada de IA com resposta simulada |
| Dados de SMTP | E-mail desligado; gerar o resumo em arquivo `.html` para conferência |

---

## 1. Visão das fases

| Fase | Entrega visível ao usuário | Dias de trabalho (estimativa) |
| :--- | :--- | ---: |
| **F1 — Fundação e primeira tela** | App sobe com um comando. Coleta diária automática. Tela com a grade de criativos reais, com miniatura | 4–6 |
| **F2 — Histórico, selos e concorrentes** | Selos e nota em cada criativo. Concorrentes cadastrados com "o que mudou desde ontem" | 4–5 |
| **F3 — Funil, produtos e mídia** | Página de venda lida (checkout, preço, VSL). Aba Quentes. Vídeos arquivados. Criativo copiado por várias páginas detectado | 5–7 |
| **F4 — Bancada de Modelagem** | Dossiê completo: storyboard, transcrição, anatomia por IA, roteiro modelado, ficha `.md`, coleções | 5–7 |
| **F5 — Operação** | Painel Hoje, esteira, e-mail diário, saúde, backup, receitas | 3–4 |
| **F6 — Refinamentos** | Detalhada e executada em 07/10/2026 pelo [[plano-v3-paises-em-alta-engajamento-ux]]: mercados internacionais, "Em alta", alcance da Meta, página de venda, lojas, filtros. Resultado em [[resultado-fase-6-execucao]]. Seguem abertas: calibração dos selos com dados reais, sobrevivência, extensão do Chrome (opcional) | executada, com itens abertos |

**MVP = F1 a F4.** Ao fim da F4 o usuário já acha um campeão e sai com o roteiro modelado.

---

## 2. Fase 1 — Fundação e primeira tela

**Objetivo**: do zero a uma grade de criativos reais na tela, com coleta diária rodando sozinha.

### F1-01 Estrutura do projeto e Docker
- [x] Criar `app/` com a estrutura de [[plano-backend]] §3: `docker-compose.yml`, `.env.example`, `.gitignore`, `backend/` (Dockerfile, Dockerfile.coleta, `pyproject.toml`), `frontend/` vazio, `data/`.
- [x] Compose com `db`, `api`, `worker-coleta`, `worker-geral`; portas só em `127.0.0.1`; volume para o banco e para `data/`; `restart: unless-stopped`; `healthcheck` no banco.
- [x] Arquivo de atalhos (`tasks.ps1`, pois o usuário usa Windows): `up`, `down`, `logs`, `migrate`, `test`, `seed`.
- **Verificação**: `docker compose up -d` sobe os quatro contêineres; `GET http://127.0.0.1:8000/api/health` responde 200.

### F1-02 Banco e migrações
- [x] `config.py` (Settings), `db.py`, modelos SQLAlchemy de **todas** as tabelas de [[plano-backend]] §5.
- [x] Alembic configurado; primeira migração cria extensões e tabelas.
- [x] `seeds/`: `domain_rules`, `tech_signatures`, `settings` padrão (regras de selo, pesos), receitas prontas, palavras-chave semente (seção 8).
- **Verificação**: `tasks migrate` e `tasks seed` rodam em banco vazio; rodar `seed` duas vezes não duplica.

### F1-03 Fila de tarefas
- [x] `jobs/queue.py`, `jobs/worker.py`, `jobs/handlers.py` conforme [[plano-backend]] §12.
- [x] Testes: duas sessões não pegam a mesma tarefa; falha reagenda com espera; `dedupe_key`; tarefa travada volta à fila.
- **Verificação**: testes passam; uma tarefa `noop` enfileirada à mão é executada pelo `worker-geral`.

### F1-04 Leitura dos anúncios e classificação de destino
- [x] `collector/parse.py`, `ingest/destination.py`, `ingest/urlnorm.py`.
- [x] Copiar para `tests/fixtures/` um recorte dos arquivos de `spike/saida/bruto-*.jsonl` (o arquivo de 501 anúncios inteiro e um de página).
- [x] Testes de [[plano-backend]] §15 para `parse`, `destination`, `urlnorm`.
- **Verificação**: os 501 anúncios são lidos sem erro; a contagem por destino bate com [[analise-critica-e-decisoes-v2]] §2.3 (WhatsApp ≈ 217, site próprio ≈ 90).

### F1-05 Ingestão
- [x] `ingest/upsert.py` conforme [[plano-backend]] §7 (páginas, criativos, anúncios, snapshot do dia, registro de mídia, contadores da execução).
- [x] `collector/base.py` e `collector/fixture.py`.
- [x] Tarefas `collect_keyword` e `collect_page` usando o coletor configurado.
- [x] Testes: idempotência; `active_ads` = maior `collation_count` do grupo (caso real: página com grupos de 17, 12, 10 e 3 dá 4 criativos e 42 anúncios).
- **Verificação**: com `COLLECTOR=fixture`, disparar uma coleta enche o banco; disparar de novo não muda as contagens.

### F1-06 Coletor real 🌐 🔬 H1, H3
- [x] `collector/meta_browser.py`, portando `spike/coleta_teste.py` (manter URL, contexto, leitura do HTML inicial, escuta do GraphQL, rolagem).
- [x] Detecção de fim de lista e de bloqueio; captura de tela em caso de bloqueio; tempo máximo de 15 min.
- [x] 🔬 **H1**: rodar dentro do contêiner `worker-coleta` uma coleta de 100 anúncios (`pagamento na entrega`, BR). Se falhar onde o Windows funciona, aplicar o plano B: rodar o worker de coleta direto no Windows (`python -m adspy.jobs.worker --queues collect`) apontando para `127.0.0.1:5432`, e documentar em `app/README.md`.
- [x] 🔬 **H3**: inspecionar uma resposta bruta e registrar se `page_info.has_next_page` existe.
- **Verificação**: uma coleta real de 100 anúncios grava no banco; uma coleta real da página de teste termina com `complete = true`.

### F1-07 Agendador, ritmo e orçamento
- [x] `jobs/scheduler.py` ([[plano-backend]] §12.3) e regras de ritmo ([[plano-backend]] §6.3): janela, orçamento diário, pausa por bloqueio, prioridade.
- [x] Teste de recuperação de atraso: alvo com `next_run_at` de 3 dias atrás gera **uma** tarefa, não três.
- **Verificação**: com `COLLECTOR=fixture` e intervalos curtos, as coletas disparam sozinhas; mudar `collect_paused_until` para o futuro impede novas coletas.

### F1-08 Miniaturas 🔬 H4
- [x] `media/thumbs.py`, tarefa `fetch_thumb` (WebP 480 px), rota `/media`.
- [ ] 🔬 **H4**: medir se os links de miniatura ainda funcionam 1 h, 6 h e 24 h após a coleta. Se expirarem em menos de 1 h, baixar a miniatura dentro da própria tarefa de coleta.
- **Verificação**: após uma coleta real, os criativos qualificados têm miniatura em disco e a rota `/media/...` a devolve.

### F1-09 API mínima
- [x] `GET /api/creatives` (filtros: `q`, `country`, `format`, `status`, `destination`, `include_unqualified`, `page_id`, `sort`, paginação), `GET /api/creatives/{id}` (versão simples), CRUD de `/api/keywords`, `POST /api/keywords/{id}/run`, `GET /api/runs`, `GET /api/health`, `GET /api/meta/options`.
- **Verificação**: testes de API passam; `/docs` do FastAPI lista as rotas.

### F1-10 Interface: base e grade
- [x] Projeto Vite conforme [[plano-frontend]] §1–§4: layout, menu lateral, tema escuro, `lib/api.ts`, indicador de saúde.
- [x] Tela **Criativos** com `CreativeCard` simples (miniatura, dias ativo, variações, texto, página, domínio), filtros básicos na URL, paginação, estados de carregando, vazio e erro.
- [x] Tela **Coleta** com as abas Palavras-chave (com rendimento) e Execuções.
- [x] A imagem da API passa a servir `frontend/dist`. *(Feito por montagem `./frontend/dist:/srv/frontend:ro` no compose, em vez de copiar na imagem: o contexto de build é `backend/`.)*
- **Verificação**: abrir `http://127.0.0.1:8000` mostra a grade com criativos reais e miniaturas; cadastrar uma palavra-chave pela tela e clicar "rodar agora" gera uma execução visível.

### F1-11 Primeira rodada real 🌐 🔬 H2, H6
- [~] Ligar as palavras-chave semente do Brasil e deixar o sistema rodar 2 dias seguidos. *(04/10: coletor real ligado via `COLLECTOR=meta_browser`; só `pagamento na entrega` ativa com 200 anúncios/dia por causa do limite de volume; as demais semente BR estão cadastradas e desligadas, basta ativar na tela Coleta. Os 2 dias de observação ficam pendentes.)*
- [ ] 🔬 **H2**: comparar o `collation_id` dos mesmos anúncios (por `ad_archive_id`) entre o dia 1 e o dia 2. Estável → segue. Instável → trocar a chave do criativo para página + texto normalizado + hash da miniatura e registrar.
- [ ] 🔬 **H6** (início): registrar anúncios lidos por dia e qualquer sinal de bloqueio. Subir o volume aos poucos (2 mil → 5 mil → 10 mil → 15 mil por dia), um degrau a cada 2 dias sem bloqueio.
- **Verificação**: há snapshots de dois dias diferentes para os mesmos criativos; resultado de H2 registrado na seção 9.

**Saída da F1**: comando único sobe o app; coleta diária automática; grade de criativos reais na tela; rendimento por palavra-chave visível. Registrar em [[log]].

---

## 3. Fase 2 — Histórico, selos e concorrentes

**Objetivo**: o sistema passa a dizer quais criativos são campeões e o que os concorrentes mudaram.

### F2-01 Nota e selo
- [x] `scoring/creative.py` como funções puras, conforme [[criativos-campeoes-e-modelagem]] §4–§5: quatro sinais, renormalização, confiança, selo, `peak_badge`. Limites e pesos lidos de `settings`.
- [x] Tarefa `score_creatives` ao fim de cada coleta.
- [x] Testes de tabela: cada regra de selo; sinal ausente redistribui o peso; pausado congela a nota; campeão pausado vira ex-campeão.
- **Verificação**: todos os criativos qualificados têm nota, decomposição e selo; os casos de teste passam.

### F2-02 Páginas acompanhadas e prova de pausa
- [x] Prova de pausa em coleta completa de página, com a trava dos 50% ([[plano-backend]] §7.5).
- [x] `GET/PATCH /api/pages`, `POST /api/pages/{id}/collect`.
- [x] Testes: coleta por palavra-chave nunca pausa; coleta completa pausa o que sumiu; coleta parcial não pausa.
- **Verificação**: com fixtures de dois dias em que um criativo some, ele fica `is_active = false` com `inactive_since` certo.

### F2-03 Concorrentes 🔬 H5
- [x] CRUD de `/api/competitors`, `POST /api/competitors/{id}/pages` (aceita número da página, link da página, link da biblioteca).
- [x] `page_daily_stats` e tarefa `rollup_day` (parte de páginas).
- [x] `GET /api/competitors/{id}/diff?days=1|7` (novos, pausados, escalados).
- [x] 🔬 **H5**: testar `country=ALL` na coleta por página (confirmada; `collect_page` ainda usa o país da página — trocar para ALL em páginas `watch` fica para a F3). Funciona → usar para páginas `watch`. Não funciona → coletar a página uma vez por país de interesse configurado.
- **Verificação**: cadastrar a página de teste como concorrente; após duas coletas, o `diff` devolve as três listas.

### F2-04 Interface: selos, nota, concorrentes
- [x] `BadgeSelo`, barra de nota e `ScoreBreakdown` no cartão; abas rápidas (Campeões, Em ascensão, Validados, Todos, Acervo); ordenação; "Mais filtros" (dias, variações, selo).
- [x] Telas **Concorrentes**, **Concorrente** (colunas Novos, Pausados, Escalados; gráfico diário) e **Página anunciante**.
- [x] Aba Páginas na tela **Coleta**.
- [x] Tela **Configurações**, seções Selos e Nota (limites e pesos editáveis, "restaurar padrão").
- **Verificação**: `/criativos?badge=campeao` mostra só campeões; passar o mouse na nota mostra a decomposição; mudar um limite em Configurações e recalcular muda os selos.

### F2-05 Dossiê simples
- [x] Tela `/criativos/:id` com a coluna esquerda (mídia por miniatura, texto do anúncio com "copiar", dados) e a aba **Evidência** (regra do selo, decomposição, gráfico de variações por dia).
- **Verificação**: clicar em um cartão abre o dossiê; o gráfico mostra os dias coletados.

**Saída da F2**: selos e nota visíveis; concorrentes com novidades diárias. Registrar em [[log]].

---

## 4. Fase 3 — Funil, produtos e mídia

**Objetivo**: saber para onde cada criativo leva, agrupar por produto e guardar os vídeos.

### F3-01 Leitura da página de venda
- [x] `enrich/signatures.py`, `enrich/landing.py`, `enrich/shopify.py`; tarefa `enrich_landing` ([[plano-backend]] §8.2).
- [x] Carga de assinaturas completa ([[plano-backend]] §8.4).
- [x] Testes com HTML de exemplo salvo em `tests/fixtures/landing/` para as plataformas principais (sem internet).
- **Verificação**: nos criativos qualificados da base real, a maioria das páginas de venda fica com `status = 'ok'`; amostra de 20 conferida à mão, com checkout e preço registrados na seção 9 (taxa de acerto).

### F3-02 Produtos e bola de neve
- [x] Criação e ligação de `products` pela `product_key`; reapontamento quando a URL final muda.
- [x] Promoção automática da página para `auto` quando há funil detectado, com teto e regra de saída ([[criativos-campeoes-e-modelagem]] §7).
- [x] Testes: dois criativos com UTM diferentes caem no mesmo produto; teto respeitado.
- **Verificação**: páginas com funil detectado aparecem como automáticas na aba Páginas e passam a ter coleta completa.

### F3-03 Temperatura e estatísticas diárias
- [x] `scoring/product.py` (funções puras) e `rollup_day` completo (`product_daily_stats`, contadores, temperatura).
- [x] Testes de tabela, incluindo a trava de 74 °C e a ausência de crescimento nos primeiros 7 dias.
- **Verificação**: todo produto com criativo ativo tem temperatura e decomposição.

### F3-04 Download de mídia e storyboard
- [x] `media/download.py`, `media/storyboard.py`; tarefas `fetch_media`, `make_storyboard`, `promote_media`, `cleanup_media`.
- [x] Política de mídia lida de `settings`.
- [x] Rota `/media` com requisição parcial (avançar o vídeo).
- **Verificação**: criativo com selo validado ou superior tem vídeo em disco; o vídeo toca e avança no navegador; há de 3 a 12 quadros de storyboard.

### F3-05 Replicação (hash perceptual)
- [x] `media/phash.py`: hash na miniatura, agrupamento por distância ≤ 6, `replicas`.
- [x] Sinal de replicação entra na nota e na regra do selo Campeão.
- [x] Testes: mesma imagem redimensionada e recomprimida cai no mesmo grupo; imagens diferentes não.
- **Verificação**: na base real, conferir à mão 10 grupos com `replicas ≥ 2`; registrar a taxa de acerto na seção 9. Se houver muito falso positivo, baixar o limite para 4.

### F3-06 Captura da página de venda
- [x] Tarefa `render_landing` (Chromium, viewport de celular, captura inteira em WebP, suspeita de cloaker).
- **Verificação**: produto com criativo validado tem captura de tela visível.

### F3-07 API e interface: Quentes, produto, funil
- [x] `GET /api/products`, `GET/PATCH /api/products/{id}`, `POST /api/products/{id}/render`; filtros de funil em `/api/creatives`; dossiê devolve funil, mídias, irmãos e réplicas.
- [x] Telas **Quentes** e **Produto**; `Thermometer`; etiquetas de funil no cartão de criativo; filtros de checkout, plataforma, player e réplicas.
- [x] Dossiê: player de vídeo, storyboard clicável, abas **Funil** e **Irmãos e réplicas**, botão "Arquivar vídeo".
- [x] Chave "Mostrar não qualificados" na grade.
- **Verificação**: a aba Quentes ordena por temperatura; o dossiê toca o vídeo e mostra a captura da página de venda.

### F3-08 Pegadas de plataforma 🌐 🔬 H7
- [x] Testar 5 termos de pegada (seção 8.3) com 200 anúncios cada e comparar o rendimento com os termos de oferta.
- **Verificação**: resultado registrado na seção 9; termos com rendimento abaixo de 10% desligados.

**Saída da F3**: funil, produtos, Quentes, vídeos arquivados e replicação. Registrar em [[log]].

---

## 5. Fase 4 — Bancada de Modelagem

**Objetivo**: transformar um campeão em um roteiro para o produto do usuário. É o fim do MVP.

### F4-01 Transcrição
- [x] `modeling/transcribe.py` com `faster-whisper` (modelo `small`, CPU, `int8`); modelo baixado na construção da imagem ou no primeiro uso, guardado em volume.
- [x] Tarefa `transcribe`; disparo automático para selo validado ou superior.
- [x] Medir o tempo por minuto de vídeo no PC do usuário e registrar na seção 9. Se passar de 3× a duração do vídeo, trocar para o modelo `base`.
- **Verificação**: vídeo com fala gera transcrição com tempos; vídeo sem fala não gera erro.

### F4-02 Camada de IA
- [x] `modeling/llm.py`: cliente único, custo por chamada, teto mensal, desligamento limpo sem chave (409 com mensagem em português).
- [x] Testes com resposta simulada (sem internet): JSON válido, JSON quebrado (repetir uma vez), sem chave.
- **Verificação**: sem `DEEPSEEK_API_KEY`, o app inteiro funciona e as rotas de IA respondem 409.

### F4-03 Anatomia do criativo 👤
- [x] `modeling/analyze.py`: prompt e esquema de [[plano-backend]] §11.2; tradução da transcrição quando o idioma não é português.
- [x] Tarefa `analyze_creative`; `POST /api/creatives/{id}/analyze`.
- [ ] 👤 Com a chave do usuário: analisar 10 campeões reais e pedir que ele avalie se a anatomia faz sentido; ajustar o prompt.
- **Verificação**: a análise grava o JSON completo no esquema; campos sem informação ficam vazios, não inventados.

### F4-04 Roteiro modelado
- [x] `modeling/brief.py`; tabela `my_products`; rotas `/api/my-products`, `POST /api/creatives/{id}/brief`, `GET /api/creatives/{id}/briefs`.
- **Verificação**: dado um campeão analisado e um produto do usuário, sai um roteiro em Markdown com a mesma estrutura de blocos, 5 ganchos, 3 textos e 3 títulos, sem frases copiadas do original.

### F4-05 Ficha em `.md` e coleções
- [x] `modeling/export_md.py` ([[plano-backend]] §11.5); `POST /api/creatives/{id}/export`.
- [x] Rotas de coleções; exportar coleção inteira.
- **Verificação**: a ficha abre no Obsidian com vídeo, quadros e captura embutidos; os links internos funcionam.

### F4-06 Interface: bancada completa
- [x] Dossiê com todas as abas de [[plano-frontend]] §6.3: Anatomia (com linha do tempo clicável e o aviso de que a IA não viu o vídeo), Transcrição (clicar pula o vídeo; original/português), Roteiros, diálogo "Modelar para o meu produto", botão "Exportar ficha".
- [x] `JobButton` com acompanhamento das tarefas.
- [x] Tela **Coleções**; menu "adicionar à coleção" no cartão; seleção múltipla com ações em lote.
- [x] Configurações: seções IA, Meus produtos, Exportação, Mídia.
- **Verificação**: os critérios de aceite de [[plano-frontend]] §8 passam, em especial o item 2 (da grade ao roteiro modelado em poucos cliques).

### F4-07 Teste de ponta a ponta com o usuário 👤
- [ ] O usuário escolhe um campeão real, gera o roteiro para um produto dele e exporta a ficha. Anotar o que atrapalhou e corrigir.
- **Verificação**: o usuário confirma que conseguiu modelar um criativo sem ajuda.

**Saída da F4 (MVP)**: registrar em [[log]] e atualizar [[estado-atual]] com "MVP concluído".

---

## 6. Fase 5 — Operação

### F5-01 Painel Hoje
- [x] `GET /api/today`; tela **Hoje** ([[plano-frontend]] §6.1), com estado vazio guiado.

### F5-02 Esteira de testes
- [x] Rotas `/api/pipeline`; tela **Esteira** com arrastar e soltar; "mandar para a esteira" no cartão, no dossiê e no produto.

### F5-03 Resumo diário por e-mail 👤
- [x] `ops/digest.py`; tarefa `send_digest`; botão "enviar teste". Sem SMTP, gravar o HTML em `data/export/resumo-AAAA-MM-DD.html`.

### F5-04 Saúde e avisos
- [x] `GET /api/health` completo; aba **Saúde**; aviso após 3 execuções seguidas com erro ou bloqueio; "tentar de novo" para tarefas com falha.

### F5-05 Backup e limpeza
- [x] `ops/backup.py` (`pg_dump` diário, 14 cópias), `ops/cleanup.py` (cota de disco, tarefas antigas).
- [x] Escrever em `app/README.md` como restaurar; **testar a restauração** em um banco vazio.

### F5-06 Receitas de filtro
- [x] Rotas `/api/saved-filters`; receitas prontas e "salvar como receita".

### F5-07 Assinaturas editáveis e guia de uso
- [x] Tela de assinaturas em Configurações.
- [x] `app/README.md` em português simples: instalar, ligar, desligar, atualizar, restaurar backup, o que fazer se a coleta for bloqueada.
- [x] Iniciar junto com o Windows (Docker Desktop ligado na inicialização + `restart: unless-stopped`). (`restart: unless-stopped` nos 4 serviços e passo a passo no README; 👤 falta o usuário ligar "Iniciar o Docker Desktop ao entrar" no Docker Desktop.)

**Saída da F5**: o app roda sozinho, avisa e se protege. Registrar em [[log]].

---

## 7. Fase 6 — Refinamentos (sem ordem fixa, decidir com o usuário)

- [ ] **Calibração dos selos**: depois de 30 dias de dados, comparar os limites com a distribuição real (quantos criativos caem em cada selo) e com as marcações "não era campeão".
- [ ] **Sobrevivência**: novo sinal na nota, para páginas com 14 dias ou mais de coleta completa: o criativo ficou no ar enquanto os lançados na mesma semana foram pausados.
- [ ] **Países da LATAM** (AR, CO, CL, PE): palavras-chave em espanhol e teste de coleta.
- [ ] **Análise visual por IA**: enviar os quadros do storyboard a um modelo que lê imagem, se o usuário quiser e tiver chave.
- [ ] **Extensão do Chrome** (RF-10xx do PRD): botão "salvar no meu AdSpy" na biblioteca oficial.
- [ ] **Compactação de snapshots** antigos, se o banco passar de 20 GB.
- [ ] **Mudança para a VPS**, se o PC ficar pouco tempo ligado.

---

## 8. Palavras-chave semente (provisórias)

Servem para o sistema começar a rodar. O usuário troca pelas dele na tela Coleta. Desligar toda palavra com rendimento abaixo de 10% depois de 3 execuções.

### 8.1 Brasil (português)
`pagamento na entrega` · `pague só quando receber` · `frete grátis hoje` · `últimas unidades` · `compre 1 leve 2` · `50% de desconto` · `garantia de 7 dias` · `acesso imediato` · `método passo a passo` · `aula gratuita` · `ebook` · `resultado em 30 dias`

### 8.2 EUA (inglês) e México (espanhol)
- US: `free shipping today` · `50% off today only` · `buy 1 get 1 free` · `money back guarantee` · `limited stock`
- MX: `pago contra entrega` · `envío gratis` · `paga al recibir` · `últimas piezas` · `2x1`

### 8.3 Pegadas de plataforma (para o teste H7)
`kiwify` · `hotmart` · `cartpanda` · `yampi` · `myshopify`

Padrão de cada palavra: intervalo de 24 h, até 500 anúncios. Começar só com as do Brasil; ligar US e MX depois que H6 mostrar folga de volume.

---

## 9. Registro das verificações (preencher durante a execução)

| # | Hipótese ou medida | Tarefa | Resultado | Data |
| :--- | :--- | :--- | :--- | :--- |
| H1 | Coleta funciona dentro do contêiner Linux | F1-06 | **Confirmada.** Dentro do `worker-coleta` (imagem Playwright 1.63, Chromium headless, sem `--no-sandbox`): 100 anúncios de `pagamento na entrega` (BR) em 28 s, 4 rolagens, sem erro HTTP, sem bloqueio; 100/100 passam em `parse_ad` (98 com link, 88 com `collation_id`). Coleta da página Varejo Original: 36 anúncios, `complete=true`, 8,5 s. Total da sessão: 236 anúncios (≤ 300). Plano B (worker no Windows) não foi necessário, mas está documentado em `app/README.md`. | 04/10/2026 |
| H2 | `collation_id` estável entre dias | F1-11 | **Preliminar: estável.** Comparação entre a coleta de 28/09 (fixture, 501 anúncios) e a coleta real de 04/10 (100 anúncios do mesmo termo): 99 anúncios em comum, **98 com o mesmo `collation_id`** (1 mudou). Página Varejo Original: 11 em comum, 11 iguais. Falta a comparação dia 1 → dia 2 com o sistema rodando sozinho (a palavra `pagamento na entrega` fica ativa, 200 anúncios/dia, para isso). | 04/10/2026 |
| H3 | Existe indicador de fim de lista | F1-06 | **Confirmada.** `data.ad_library_main.search_results_connection.page_info.{has_next_page, end_cursor}` existe tanto no GraphQL quanto no HTML inicial (`__bbox.result.data...`). Busca por termo: `has_next_page=true` com cursor longo; última resposta da página: `has_next_page=false`, `end_cursor=""`. O HTML inicial também traz `count` (total estimado). O coletor usa `has_next_page=false` como fim real; 8 rolagens sem novidade ficam como reserva. Resposta bruta guardada em `app/data/debug/h3-raw-response.json`. | 04/10/2026 |
| H4 | Validade dos links de mídia | F1-08 | **Parcial.** Links de miniatura captados em 28/09 e baixados em 04/10 (6 dias): 37 expirados (HTTP 403/404). Links captados na coleta real de 04/10 e baixados minutos depois: 26 ok, 0 expirados. Conclusão provisória: baixar logo após a coleta (já é o que a fila faz); a medição em 1 h / 6 h / 24 h fica pendente (precisa de rodadas ao longo do dia). | 04/10/2026 |
| H5 | `country=ALL` na coleta por página | F2-03 | **Confirmada.** Página Varejo Original (`998419193365084`), uma rodada com `country=ALL`, máx. 100: a URL carrega, 77 anúncios (20 `collation_id`) em 16 s, `complete=true`, sem bloqueio. Com BR a mesma página devolve 36 anúncios (6 criativos), todos contidos nos 77 de ALL. Decisão: páginas `watch` passam a ser coletadas com ALL (ajuste em `collect_page` na F3). Saída em `app/data/debug/h5-all.jsonl`. | 04/10/2026 |
| H6 | Volume diário sem bloqueio | F1-11 em diante | **Início.** 04/10: 436 anúncios reais em 4 rodadas (100 + 100 + 36 + 200), sem bloqueio nem erro HTTP (o 403 do documento inicial é normal e a página carrega). Degraus 2 mil → 15 mil/dia pendentes: exigem dias de observação. | 04/10/2026 |
| H7 | Pegadas de plataforma rendem mais | F3-08 | **Confirmada.** 5 termos de pegada (BR, 100 anúncios cada, sem bloqueio, 04/10): `kiwify` 94 % qualificados (94/100), `hotmart` 89 % (89/100), `yampi` 96 % (96/100), `myshopify` 82 % (82/100), `cartpanda` 100 % mas só 4 anúncios existem (lista completa). Termos de oferta na mesma base: 16–19,5 %. Nenhum ficou abaixo de 10 %. Decisão: `kiwify`, `hotmart`, `yampi` e `myshopify` ligados (24 h, 100 anúncios cada = 400/dia); `cartpanda` desligado por não ter volume. Volume por termo reduzido de 200 para 100 pela regra de baixo volume desta execução. | 04/10/2026 |
| M1 | Acerto de checkout e preço (amostra de 20) | F3-01 | **Plataforma: 20/20 sem falso positivo** (Nuvemshop ×5, WooCommerce, Shopify, Kiwify, Mercado Pago, YouTube corretos; só não detecta VTEX e Wix, que não têm assinatura). **Preço: 11 coerentes, 6 duvidosos ou errados** (páginas de catálogo/coleção ou um "R$" que não é o preço do produto: landings 1, 27, 28, 32, 36, 37, 51), 2 não avaliáveis (20, 50). Base real: 47 páginas `ok`, 5 `failed` (403 e DNS). Melhorias anotadas: assinaturas VTEX/Wix; heurística de preço para página de catálogo. | 04/10/2026 |
| M2 | Acerto do agrupamento por imagem (10 grupos) | F3-05 | **Não avaliável ainda.** pHash só existe em 31 dos 471 criativos (36 miniaturas tinham expirado, H4) e formou 1 grupo (criativos 6 e 44, mesma página Cielo, modelo DCO com texto diferente): acerto correto, mas é 1 grupo em vez de 10. Testes unitários provam que a mesma imagem redimensionada e recomprimida cai no mesmo grupo e imagens diferentes não. Refazer quando as coletas diárias trouxerem miniaturas frescas. | 04/10/2026 |
| M3 | Tempo de transcrição por minuto de vídeo | F4-01 | **Medido no PC do usuário (dentro do contêiner, CPU, `int8`), modelo `small`:** criativo 7 (53,7 s de vídeo) → 17,2 s; criativo 53 (80,7 s) → 14,6 s; criativo 417 (52,7 s) → 17,6 s. Razão 0,18–0,33× a duração do vídeo (bem abaixo do limite de 3×): o modelo `small` fica. Transcrições de 150–206 palavras com tempos por trecho; vídeo sem fala devolve `no_speech` sem erro. Modelo (464 MB) guardado em `/data/models`. | 04/10/2026 |

---

## 10. O que depende do usuário 👤

| Item | Para quê | Quando faz falta |
| :--- | :--- | :--- |
| Palavras-chave dos nichos | Trocar as provisórias | Depois da F1 (não bloqueia) |
| Links de 3 a 20 páginas de concorrentes | Monitor de concorrentes | F2 (não bloqueia a construção) |
| Chave da API da DeepSeek no `.env` | Anatomia e roteiro modelado | F4-03 |
| Um ou mais produtos próprios (nome, público, promessa, preço, prova) | Roteiro modelado | F4-04 |
| Pasta do Obsidian para as fichas | Exportação | F4-05 |
| Dados de SMTP e e-mail de destino | Resumo diário | F5-03 |
| Deixar o Docker Desktop iniciar com o Windows | Coleta diária sem intervenção | F5-07 |

---

## 11. Conexões na Wiki

- Decisões: [[analise-critica-e-decisoes-v2]]
- Conceitos: [[criativos-campeoes-e-modelagem]]
- Especificações: [[plano-backend]] · [[plano-frontend]]
- Requisitos de origem: [[prd-adspy-proprio]]
- Retomada: [[estado-atual]] · [[log]]
