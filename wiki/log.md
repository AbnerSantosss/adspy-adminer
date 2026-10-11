# Log da Wiki

## [2026-09-27] setup | Wiki criada
- Estrutura inicial criada com as categorias: `analise-adminer`, `arquitetura-e-engenharia`, `guias-de-implementacao` e `referencias`.
- Projeto: Clone Adminer / AdSpy Próprio (Mineração de Anúncios Meta Ads e Dropshipping para Uso Pessoal).

## [2026-09-27] ingest | Estudo Completo Adminer.pro & Arquitetura de AdSpy Próprio
- Fontes processadas:
  - `https://adminer.pro/`
  - `https://adminer.pro/dropshipping`
  - `https://adminer.pro/blog`
  - Repositórios GitHub de engenharia reversa da Meta Ad Library (`MetaAdsCollector`, Apify, `curl_cffi`)
  - Documentação de extensões Chrome Manifest V3
  - Assinaturas de detecção de checkout nacional (CartPanda, Yampi, Shopify, Kiwify) e VSLs (PandaVideo, VTurb)
- Páginas criadas:
  - `wiki/analise-adminer/o-que-e-o-adminer-pro.md`
  - `wiki/analise-adminer/funcionalidades-e-recursos.md`
  - `wiki/analise-adminer/engenharia-reversa-adminer.md`
  - `wiki/analise-adminer/filtros-e-metricas-chave.md`
  - `wiki/arquitetura-e-engenharia/arquitetura-sistema-proprio.md`
  - `wiki/arquitetura-e-engenharia/extracao-meta-ads-library.md`
  - `wiki/arquitetura-e-engenharia/extensao-chrome-captura-feed.md`
  - `wiki/arquitetura-e-engenharia/algoritmo-deteccao-escala-em-alta.md`
  - `wiki/arquitetura-e-engenharia/enriquecimento-funil-e-checkout.md`
  - `wiki/arquitetura-e-engenharia/stack-tecnologica-recomendada.md`
  - `wiki/guias-de-implementacao/roadmap-desenvolvimento-mvp.md`
  - `wiki/guias-de-implementacao/modelagem-banco-de-dados.md`
  - `wiki/guias-de-implementacao/scripts-e-snippets-de-codigo.md`
  - `wiki/referencias/links-e-fontes-pesquisadas.md`
  - `wiki/index.md`
- Configuração de Agentes:
  - Criado `GEMINI.md` com instruções de leitura mandatória da wiki para Antigravity / Gemini CLI.
  - Criado `CLAUDE.md` com instruções equivalentes de leitura mandatória para Claude Code.
- Decisões e Insights Críticos:
  - O Adminer opera em um modelo híbrido: um crawler que consulta o endpoint assíncrono interno da Meta (`async/search_ads`) para extrair duplicações (`collation_count`) + extensão Chrome (*Adminer Extractor*) que intercepta o feed do usuário para coletar métricas sociais vivas (curtidas, comentários e compartilhamentos).
  - Para uso próprio, modelamos uma arquitetura enxuta baseada em Python (FastAPI + `curl_cffi`), PostgreSQL, Redis e Next.js 15, rodando com custo inferior a R$ 100/mês ou R$ 0 localmente com Docker.
  - O algoritmo da "Aba Quentes" foi matematicamente formulado combinando longevidade do anúncio, contagem de duplicações, velocidade recente de publicação e multiplicador de tecnologias validadas (CartPanda, Yampi, PandaVideo, VTurb).

## [2026-09-27] update | Interface da Biblioteca de Anúncios em Alta e Modal 360° do Produto
- Página criada: `wiki/arquitetura-e-engenharia/interface-biblioteca-e-modal-produto.md`
- Páginas atualizadas:
  - `wiki/index.md` (adicionado link para a nova especificação e atualizado contador de páginas para 13)
  - `wiki/guias-de-implementacao/scripts-e-snippets-de-codigo.md` (adicionado código React / Next.js dos componentes `AdCard` com badge de temperatura e `ProductDetailModal` com dossiê 360°)
- Detalhes implementados:
  - Definição da UI/UX da Biblioteca de Anúncios com Seletor de País (Brasil, EUA, etc.), barra de pesquisa instantânea por palavra-chave e filtros de temperatura.
  - Mapeamento explícito de Temperatura em °C: 90°C–100°C (Fervendo / Hiper Escala), 75°C–89°C (Muito Quente), 50°C–74°C (Aquecendo / Validado), < 50°C (Em Teste).
  - Especificação e código completo do Modal de Detalhes do Produto: player de vídeo em alta definição com download em 1 clique, painel de métricas de escala, carrossel com todos os criativos cruzados do mesmo produto, cópia rápida de textos/copies e link direto da loja.

## [2026-09-28] prd | PRD v1.0 do AdSpy Próprio
- Página criada: `wiki/prd-adspy-proprio.md`
- Página atualizada: `wiki/index.md` (seção "0. Documento de Produto")
- Método: leitura completa da wiki + pesquisa web (base de conhecimento do Adminer, limitações da API oficial, scrapers atuais, precedente legal, trackers de Shopify).
- Correções de premissas registradas no PRD (§5), ainda **não propagadas** para as páginas originais:
  - Coleta atual usa o GraphQL interno (`AdLibrarySearchPaginationQuery`), não mais `async/search_ads`; exige spike técnico.
  - `collation_count` = anúncios quase idênticos agrupados, não "conjuntos de anúncios".
  - API oficial só cobre anúncios comerciais da UE/Reino Unido; fora do caminho crítico.
  - Aba Quentes passa a ser calculada por **oferta**, com snapshots diários e crescimento em 7 dias.
  - Multiplicador tecnológico removido do score; pesos renormalizados quando falta engajamento.
  - Extensão Chrome movida da Fase 1 para fase final opcional (risco de conta).
  - Estimativa de pedidos retirada da v1.
- Novo módulo priorizado: Monitor de Concorrentes (watchlist com diff diário).
- Pendências: responder às 6 questões em aberto (§13) e atualizar as páginas afetadas pelas correções.

## [2026-09-28] update | PRD v1.1 com decisões do usuário + correções propagadas
- `wiki/prd-adspy-proprio.md` atualizado para v1.1:
  - Países: Brasil, Estados Unidos e América Latina (MX, AR, CO, CL, PE).
  - Execução somente no PC (Docker); VPS pessoal como plano B.
  - Foco em dropshipping físico e infoproduto.
  - Alertas por e-mail (resumo diário).
  - Coleta 100% própria, sem provedor terceirizado.
  - Novos requisitos: RF-109 (recuperação de atraso), RF-110 (países), RF-205 (tolerância a lacunas de snapshot), RF-408 (assinaturas EUA/LATAM).
- Aviso de revisão adicionado no topo de 8 páginas, apontando para o PRD:
  - `extracao-meta-ads-library`, `algoritmo-deteccao-escala-em-alta`, `interface-biblioteca-e-modal-produto`, `extensao-chrome-captura-feed`, `arquitetura-sistema-proprio`, `engenharia-reversa-adminer`, `roadmap-desenvolvimento-mvp`, `modelagem-banco-de-dados`.
  - O corpo dessas páginas **não foi reescrito**; DDL, fórmulas e snippets antigos continuam lá e serão refeitos nas fases correspondentes.
- Em aberto: tamanho da watchlist inicial e listas de palavras-chave em inglês e espanhol.
- Próximo passo: Fase 0 (spike de coleta).

## [2026-09-28] pesquisa | Como a Adminer funciona + IA DeepSeek + ponto de retomada
- Páginas criadas:
  - `wiki/analise-adminer/como-a-adminer-funciona.md` (apuração nas fontes oficiais da Adminer)
  - `wiki/estado-atual.md` (ponto de retomada, pedido pelo usuário)
- Páginas atualizadas: `wiki/prd-adspy-proprio.md` (v1.2), `wiki/index.md`, `wiki/analise-adminer/engenharia-reversa-adminer.md` (aviso).
- Conclusão da pesquisa: a tese do usuário está certa no essencial. A Adminer trabalha com anúncios públicos organizados e bem apresentados, sem dado secreto. Ressalva: curtidas e comentários não existem na Biblioteca de Anúncios e vêm do feed (extensão); tráfego, vendas e impressões têm origem não divulgada.
- Mudanças no PRD:
  - IA com **DeepSeek** como fornecedor padrão, opcional (RF-904 a RF-906).
  - Primeira versão da aba Quentes pode ordenar por quantidade de criativos e de anúncios ativos por produto; Score v2 vira refinamento.
  - Corrigido resto de texto "alertas Telegram" para e-mail na Fase 5.
- Próximo passo: Fase 0 (teste de coleta), aguardando autorização do usuário.

## [2026-09-28] fase-0 | Teste de coleta concluído com sucesso
- Autorizado pelo usuário ("ok pode seguir").
- Código criado: `spike/coleta_teste.py` (Playwright, sem login). Saídas em `spike/saida/`.
- Página criada: `wiki/guias-de-implementacao/resultado-fase-0-coleta.md`.
- Páginas atualizadas: `wiki/index.md`, `wiki/estado-atual.md`, aviso em `extracao-meta-ads-library.md`.
- Resultado: 501 anúncios do Brasil em 148 s, sem login e sem erro; 92% com contagem de variações, 98% com link de destino. EUA e México também funcionaram.
- Confirmado: a página usa `AdLibrarySearchPaginationQuery`; o endpoint `async/search_ads` não aparece.
- Lições: descartar anúncios de catálogo (DPA) de grandes varejistas; escolher bem os termos; tratar funil WhatsApp; `page_like_count` disponível.
- Próximo passo: Fase 1 (fundação: Docker, banco, API, coletor agendado).
- Complemento: busca por página de concorrente (`view_all_page_id`) também testada e funcionando; o tamanho do grupo fica só no primeiro anúncio de cada `collation_id`.

## [2026-09-28] pausa | Trabalho parado a pedido do usuário
- `wiki/estado-atual.md` reescrita com objetivo final, onde parou e lista de pendências.
- `CLAUDE.md` atualizado: ler `wiki/estado-atual.md` ao iniciar e **começar toda sessão mostrando as pendências**.
- Nada ficou pela metade. Próximo passo: Fase 1, aguardando autorização, links de concorrentes e palavras-chave do usuário.

## [2026-10-04] plano | Análise crítica e Plano de Execução v2 (back-end, front-end e implementação)
- Pedido do usuário: analisar o que existe, melhorar e criar planos de front-end, back-end e implementação em `.md`, para outra IA executar, com foco em **modelar criativos campeões de vendas** como a Adminer faz.
- Lido: wiki inteira, `spike/coleta_teste.py` e os dados brutos de `spike/saida/` (501 anúncios).
- Páginas criadas em `wiki/plano/`:
  - `analise-critica-e-decisoes-v2.md` (sete problemas, decisões, hipóteses H1–H7)
  - `criativos-campeoes-e-modelagem.md` (método: três níveis, sinais, selos, nota, temperatura, Bancada de Modelagem)
  - `plano-backend.md` (DDL, coletor, ingestão, funil, mídia, notas, IA, fila, API)
  - `plano-frontend.md` (stack, componentes, telas)
  - `plano-de-implementacao.md` (fases F1–F6, tarefas com verificação, regras para a IA executora)
- Páginas atualizadas: `wiki/index.md`, `wiki/estado-atual.md`, `GEMINI.md` (ponteiro para o plano).
- Principais decisões:
  - O **criativo** vira a entidade central (tabela `creatives`, chave `collation_id`); a Bancada de Modelagem (transcrição, anatomia por IA, roteiro modelado, ficha `.md`) entra no MVP.
  - Medido nos dados reais: só ~18% dos anúncios da busca por palavra-chave levam a site próprio. Criados: classificação de destino, rendimento por palavra-chave e bola de neve por página.
  - Pausa só é gravada após coleta completa da página. Miniatura baixada para todo criativo qualificado.
  - Stack simplificada: fila em tabela do PostgreSQL (sem Redis/ARQ), Vite + React (sem Next.js), 4 contêineres.
  - Fases em fatias verticais: a F1 já termina com tela. MVP = F1 a F4.
- Nenhum código de app foi escrito. Próximo passo: executar a F1 do [[plano-de-implementacao]].

## [2026-10-04] execução | Fase 1 concluída: fundação, coleta real, API e primeira tela
- Pedido: executar o [[plano-de-implementacao]] F1 → F5 como agente orquestrador, com subagentes escrevendo o código em `app/`.
- Feito (F1-01 a F1-11): Docker Compose com `db`, `api`, `worker-coleta`, `worker-geral` (portas só em 127.0.0.1; banco em 5455); SQLAlchemy + Alembic com todas as tabelas do [[plano-backend]]; fila em tabela `jobs`; `parse`/`destination`/`urlnorm`; ingestão idempotente (`upsert.py`); coletores `fixture` e `meta_browser` (porte do spike com fim de lista por `has_next_page`, detecção de bloqueio, 15 min); agendador com janela, orçamento e pausa; miniaturas WebP 480 px; API mínima; front Vite + React com grade de criativos e tela Coleta.
- Verificado: 234 testes no contêiner (`docker compose run --rm -T api pytest -q`), ruff limpo, `GET /api/health` 200, grade em `http://127.0.0.1:8000/criativos` com 64 criativos qualificados reais e miniaturas; rodada real de 200 anúncios (`pagamento na entrega`, BR) em 106 s via fila: 9 novos, 39 qualificados, sem bloqueio.
- Hipóteses (seção 9 do plano): H1 ✔ coleta roda no contêiner; H3 ✔ `page_info.has_next_page` existe; H2 preliminar ✔ 98/99 `collation_id` iguais em 6 dias; H4 parcial (links de 6 dias expiram, links frescos ok); H6 iniciada (436 anúncios no dia, sem bloqueio).
- Desvios: banco na porta 5455; `frontend/dist` servido por montagem no compose; `routes/__init__.py` descobre routers automaticamente; só uma palavra-chave semente ativa (limite de volume); 2 dias de H2/H6 e medição de H4 ficam pendentes.
- Entregue: `app/` completo da F1, `app/README.md` (coletor e plano B), fixtures em `app/backend/tests/fixtures/`, plano e [[estado-atual]] atualizados.

## [2026-10-04] execução | Fase 2 concluída: nota e selo, prova de pausa, concorrentes, configurações e dossiê
- Pedido: continuar o [[plano-de-implementacao]] (F2-01 a F2-05) como orquestrador, com três subagentes em paralelo (back-end nota/pausa/config; back-end concorrentes/rollup/H5; front-end).
- Feito: `scoring/creative.py` (funções puras dos quatro sinais, renormalização, confiança, selos, `peak_badge`, nota congelada em pausado) + tarefa `score_creatives` ao fim de cada coleta; prova de pausa em `upsert.py` (só coleta completa de página; trava dos 50 % marca o run como `partial` e não pausa nada); `/api/pages` (lista, detalhe com série diária, PATCH acompanhamento, coletar agora); `/api/settings` (GET/PATCH/reset/rescore, 21 itens com rótulos em pt-BR em `settings_meta.py`); `/api/competitors` (CRUD, ligar página por número/link/link da biblioteca, diff 1|7 dias, séries); `stats/rollup.py` + tarefa `rollup_day` agendada uma vez por dia; front: `BadgeSelo`, `ScoreBreakdown`, abas rápidas, "Mais filtros", favoritar/não é campeão, telas Concorrentes/Concorrente/Página anunciante, aba Páginas, Configurações por grupo, dossiê com aba Evidência. Orquestrador: `score_breakdown`/`peak_badge` expostos no card da grade; teste do "Rodar agora" ajustado ao payload `manual`.
- Verificado: 388 testes no contêiner, ruff limpo, `npm run build` e lint limpos; `POST /api/settings/rescore` no banco real → 9 campeões (média 74,4), 9 validados, 1 em ascensão, 48 em teste; criativo 417: nota 85,12, "Campeão: 11 variações ativas há 77 dias", crescimento e replicação marcados como "sem dado"; `/criativos?badge=campeao` lista 9 campeões; Configurações carrega os 4 grupos da API; concorrente de teste ligado à página Varejo Original, `diff?days=7` → 6 novos; `page_daily_stats` com 336 páginas no dia.
- Hipótese H5 ✔ (seção 9): `country=ALL` carrega e devolve 77 anúncios contra 36 de BR na mesma página, completa, sem bloqueio (2 rodadas reais, < 100 anúncios cada).
- Desvios: trava dos 50 % registra `status=partial` (plano deixava em aberto); dedupe da nota por página/ids em vez de por run; tarefas diárias só ligam no tick real (`now=None`) para não quebrar os testes do agendador; chaves de coleta em `settings` ainda não são lidas pelo agendador (pendência registrada no [[estado-atual]]).
- Entregue: F2 marcada `[x]` no plano, H5 preenchida, [[estado-atual]] atualizado; app em `http://127.0.0.1:8000` com selos, nota, concorrentes e configurações.

## [2026-10-04] execução | Fase 3 concluída: página de venda, produtos e temperatura, mídia e storyboard, réplicas, Quentes
- Pedido: continuar o [[plano-de-implementacao]] (F3-01 a F3-08) como orquestrador, com quatro subagentes em paralelo (funil/produtos/captura; mídia/pHash; temperatura/API; front-end) e a rodada real H7 feita pelo orquestrador.
- Feito: `enrich/` (assinaturas com cache, `fetch_landing`, `extract` de título/preço/imagem, Shopify `product.json`, `enrich_landing` automático para qualificados, `revalidate_landings` diário, bola de neve `maybe_promote_page` com teto e saída, `render_landing` com suspeita de cloaker); `scoring/product.py` (temperatura pura com pesos, trava de 74 °C, faixas) e `stats/rollup.py` completo (`product_daily_stats`, contadores, `score_products`, rollup de hora em hora); `media/` (`download.py` vídeo/imagens/cards, `storyboard.py` 0,5/1,5/3 s + mudanças de cena, `phash.py` com grupos ≤ 6 bits e `replicas`, `promote_media`, `cleanup_media`, pHash também na miniatura); `/api/products` (lista com filtros e ordenações, detalhe com séries, PATCH, render/enrich), filtros de funil e `has_video_archived` em `/api/creatives`, `archive` e `enrich` por criativo, dossiê com `landing_page`, mídias de todos os tipos, irmãos e réplicas, `/api/meta/options` com opções vindas do banco, `/api/health` com uso de disco; front: `Thermometer`, `FunnelTags`, `FunnelPanel`, telas Quentes e Produto, `CreativePlayer` com storyboard clicável ("gancho visual"), abas Funil e Irmãos e réplicas, "Arquivar vídeo", chave "Mostrar não qualificados".
- Verificado: 652 testes no contêiner (11 pulados; eram 388), ruff limpo, lint e build do front limpos; base real: 47 páginas de venda `ok` / 5 `failed`, 52 → 277 produtos (23 com preço, 26 com imagem antes do H7), 7 → 64 páginas promovidas a `auto`, 14 vídeos (105 MB) + 110 quadros + 31 pHash, 5 capturas de página; `/media/7/7/video-0.mp4` responde 206 a requisição parcial; telas `/produtos` e `/produtos/50` conferidas no navegador (termômetro 69 °C "Aquecendo", funil, gráfico, criativos e páginas).
- Hipóteses e medidas (seção 9): H7 ✔ pegadas rendem 82–96 % de qualificados contra 16–19,5 % dos termos de oferta (5 rodadas de 100, sem bloqueio) — `kiwify`, `hotmart`, `yampi` e `myshopify` ligados a 100/dia, `cartpanda` desligado (só 4 anúncios); M1: plataforma 20/20 sem falso positivo, preço 11/20 coerentes (erra em página de catálogo); M2 não avaliável (1 grupo, correto).
- Desvios: pegadas com 100 anúncios por rodada em vez de 200 (regra de baixo volume); `render_landing` só manual; sem `landing_pages.last_error` (erro fica em `jobs.last_error`); pHash calculado na miniatura dentro de `fetch_thumb`; removida pasta-lixo `app/backend/C:` criada por conversão de caminho do Git Bash na F1.
- Entregue: F3 marcada `[x]` no plano, H7/M1/M2 preenchidas, [[estado-atual]] atualizado; app em `http://127.0.0.1:8000` com Quentes, produto, vídeo e storyboard.

## [2026-10-04] execução | Fase 4 concluída (MVP): transcrição, IA, anatomia, roteiro modelado, fichas e coleções
- Pedido: executar a F4 do [[plano-de-implementacao]] (orquestrador + subagentes M, N e I3), sem acessar a Meta nos testes e sem gastar com IA.
- Feito (back-end): `modeling/transcribe.py` com `faster-whisper` `small` (adaptador próprio lendo WAV via ffmpeg, porque o PyAV 19 quebra o leitor interno), tarefa `transcribe` com disparo automático para selo validado ou superior; `modeling/llm.py` (cliente único, custo por chamada, teto mensal, 409 em português sem chave; valor de exemplo no `.env` conta como sem chave; chave recusada falha sem repetir); `modeling/analyze.py` (esquema de 16 campos do [[plano-backend]] §11.2, tradução quando não é português); `modeling/brief.py` (roteiro com 5 seções obrigatórias, repete uma vez se faltar seção); `my_products`, `modeling_briefs`, coleções e `export_md.py` (ficha `.md` com mídias copiadas, frontmatter em pt-BR, links `![[...]]`). Rotas: `/creatives/{id}/transcribe|analyze|brief|briefs|export`, `/my-products`, `/collections` (itens, lote, exportar coleção), filtros `has_analysis`, `has_transcript`, `collection_id`, `/health` com bloco `ai` e `paths`, grupo "IA" em `/settings`.
- Feito (interface): dossiê com abas Anatomia, Transcrição e Roteiros, diálogo "Modelar para o meu produto", "Exportar ficha", menu "Coleção"; telas Coleções e detalhe da coleção; seleção múltipla com barra de lote; Configurações com IA, Meus produtos, Exportação e Mídia; renderizador de Markdown próprio (sem injetar HTML).
- Verificado: 776 testes no contêiner (eram 652), ruff limpo, lint e build do front limpos; `/api/health` com `ai.enabled=false` e `POST /analyze` → 409; transcrição real de 3 criativos (7, 53, 417); coleção de teste exportada para `app/data/export/`; telas conferidas no navegador; linhas de exemplo removidas do banco (gasto do mês US$ 0,00).
- Medida M3 (seção 9): transcrição em 0,18–0,33× a duração do vídeo (14,6–17,6 s para vídeos de 53–81 s); modelo `small` fica.
- Incidente: um `POST /analyze` disparado por engano pelo orquestrador chegou à DeepSeek com a chave de exemplo (401, custo zero); a tarefa foi apagada e a detecção de chave corrigida (`looks_like_api_key`).
- Pendências do usuário: chave real da DeepSeek no `.env`, produtos próprios, pasta do Obsidian, avaliação da anatomia em 10 campeões (F4-03) e teste de ponta a ponta (F4-07). Técnicas: lentidão do navegador em telas de grade com a máquina carregada; lote (arquivar/transcrever/exportar) e CRUD de produtos testados só por API e testes automáticos.
- Entregue: F4 marcada `[x]` no plano (exceto itens 👤), M3 preenchida, [[estado-atual]] com "MVP concluído"; app em `http://127.0.0.1:8000`.

---

## [2026-10-04] execução | Fase 5 concluída: Hoje, Esteira, resumo diário, saúde, backup, receitas, assinaturas e guia
- Pedido: executar a F5 do [[plano-de-implementacao]] (orquestrador + subagentes O, P e Q em paralelo), sem acessar a Meta nos testes, sem e-mail real e sem gastar com IA.
- Feito (back-end, agente O): `GET /api/today` (campeão novo = é campeão hoje e não era ontem, recalculado com os dados de ontem; `delta_24h` do produto a partir de `product_daily_stats`, nulo sem histórico), `/api/pipeline` (6 etapas, posições densas, 409 "Já está na esteira."), `/api/saved-filters` (5 receitas prontas realinhadas aos filtros que existem — as `has_*` do plano não filtravam), `/api/signatures` (CRUD; trecho literal, não regex; cache do `enrich` invalidado).
- Feito (back-end, agente P): `ops/digest.py` (`send_digest` 08:00 só com SMTP; sem SMTP grava `data/export/resumo-AAAA-MM-DD.html`; `POST /api/ops/digest/test`), `/api/health` completo (taxa de erro 7 dias, orçamento, disco, backup, SMTP, `alerts`; `degraded` com 3 falhas seguidas), `/api/jobs` + `retry`/`retry-failed`, `POST /api/ops/resume-collect`, `ops/backup.py` (`pg_dump -Fc` 03:30, 14 cópias, `postgresql-client` só no estágio worker), `ops/cleanup.py` (substitui o purge horário de 7 dias), agendador lendo `collect_window`/`collect_daily_ad_budget` de `settings`, grupo "Operação" em Configurações, `app/README.md` reescrito em português simples.
- Feito (interface, agente Q): telas Hoje e Esteira (arrastar e soltar nativo + "Mover para", painel lateral), aba Saúde com "Liberar agora", "Tentar de novo", "Repetir todas" e "Fazer backup agora", botão Receitas em Criativos ("Salvar como receita"), seções E-mail ("Enviar teste") e Assinaturas em Configurações, "Mandar para a esteira" no cartão, no dossiê e no produto.
- Verificado: 922 testes no contêiner (eram 776), ruff limpo, lint e build do front limpos; `docker compose config` ok; `pg_dump 16.15` no worker; 2 backups reais em `app/data/backups`; restauração em banco vazio com contagens iguais (815 criativos, 549 páginas, 277 produtos, 847 mídias); `resumo-2026-10-04.html` em pt-BR com dados reais; telas Hoje, Saúde e Esteira conferidas no navegador sem erro de console (capturas de tela travaram com a máquina carregada; conferência pelo texto da página); esteira exercitada de ponta a ponta (criar, arrastar, anotar, tirar) e deixada vazia como estava.
- Correção do orquestrador: `creative_ids_for_keys` passou a devolver ids ordenados (ordem do Postgres sem `ORDER BY` fazia `test_pause_proof` falhar às vezes).
- Desvios: `POST /api/ops/backup` enfileira a tarefa e espera o worker (a imagem da API não tem `pg_dump`); retry individual devolve 409 se já há tarefa igual na fila; "campeão novo" e "delta 24 h" são aproximações porque não existe data de mudança de selo nem histórico de temperatura.
- Pendências do usuário: SMTP no `.env`, ligar o Docker Desktop na inicialização, copiar backups para fora do disco; pendências técnicas: salvar/apagar receita, editar assinatura e "Enviar teste" só testados por API (navegador travou); pacote JS de 1 MB sem divisão.
- Entregue: F5 marcada `[x]` no plano, [[estado-atual]] com F1–F5 concluídas; app em `http://127.0.0.1:8000` rodando sozinho, avisando e fazendo backup.

---

## [2026-10-04] documentação | Execução das Fases 1 a 5 salva na wiki e ligada no índice
- Pedido do usuário: salvar tudo na wiki e linkar tudo no índice.
- Páginas criadas em `wiki/guias-de-implementacao/`:
  - `app-construido-guia-e-arquitetura.md` (como usar, contêineres, mapa do código, telas, fluxo, operação)
  - `resultado-fases-1-a-5-execucao.md` (verificações, hipóteses H1–H7, pendências, desvios, incidente)
- Páginas atualizadas: `wiki/index.md` (nova seção 0.0 "App construído", link para o log, contagem de páginas). Conferido: nenhuma página da wiki ficou fora do índice.
- Já estavam salvos pelo orquestrador: seção 9 do plano de implementação, `estado-atual.md` e as entradas de cada fase neste log.

---

## [2026-10-04] documentação | Mapa de pastas do projeto salvo no guia do app
- Pedido do usuário: salvar tudo na wiki (depois de perguntar onde ficam as pastas).
- Feito: nova seção 7 "Onde fica cada coisa" em [[app-construido-guia-e-arquitetura]] (app, mídia, fichas, backups, `.env`, planos, wiki, `spike/`, `registro/`). Conferido que [[index]], [[estado-atual]] e o log já apontam para as duas páginas do app.
- Entregue: nada mais pendente de salvar; o ponto de retomada continua em [[estado-atual]].

---

## [2026-10-07] auditoria + plano | Plano v3 (F6 detalhada): mercados internacionais, "Em alta", engajamento, página de venda, UX
- Pedido do usuário: conferir se o app tem filtro de país, pega criativos ativos em alta, mostra engajamento e página de destino, com filtros funcionando e UX organizada; criar plano com base na Adminer (início, dropshipping, produtos digitais). Depois: "quero pegar coisas internacionais também, assim como a Adminer faz", prioridade "Estados Unidos e LATAM".
- Feito: app ligado (`docker compose up -d`), auditoria com API e SQL no banco real (3.959 criativos, 5.170 anúncios). Achados: filtro de país funciona mas só BR tem dado (US/MX desligados), 11 ativos sem país por `country=ALL`, ordenação "crescimento" não implementada, engajamento inexistente na Biblioteca (só faixa de impressões em 9 % e tempo no ar em 293, não guardados), página de venda ok (580/48), UX com 15 filtros num painel e formatos em inglês.
- Entregue: [[plano-v3-paises-em-alta-engajamento-ux]] em `wiki/plano/` com blocos F6-A (15 mercados em 4 grupos, EUA e LATAM primeiro, Europa com dados ricos da DSA depois), F6-B ("Em alta" real, aba "Ofertas agressivas", gatilhos de urgência, nicho), F6-C (engajamento honesto; extensão opcional), F6-D (página de venda e tela Lojas vencedoras), F6-E (barra em 3 níveis, chips, gaveta, nomes em português), F6-F (testes e medidas), ordem por semanas e limites. [[index]] e [[estado-atual]] atualizados. Nenhum código alterado.

---

## [2026-10-07] código | F6 executada: mercados internacionais, "Em alta", alcance da Meta, lojas vencedoras e filtros novos
- Pedido do usuário: "leia o contexto da conversa e execute o plano" ([[plano-v3-paises-em-alta-engajamento-ux]]), com prioridade para Estados Unidos e LATAM.
- Feito no back-end (`app/backend/adspy`): migração `0002`; `markets.py` com 15 mercados em 5 grupos (Brasil, EUA, LATAM, Europa, outros); orçamento diário dividido por mercado (`collect_market_weights`); `country=ALL` corrigido; crescimento real por criativo (`growth_7d_pct`, `growth_72h_delta`) e ordenação "Maior crescimento"; faixa de impressões, tempo no ar e alcance europeu guardados (`impressions_text`, `impressions_index`, `eu_reach`, `target_countries`); idioma do criativo; gatilhos de urgência; categoria da página; filtros novos (tipo de oferta, gatilho, categoria, idioma, situação da página de venda, impressões, curtidas); `GET /api/creatives/counts`, `GET /api/stores`, `GET /api/runs/markets`, `POST /api/ops/retry-landings`, `GET /api/today?country=`; sinal opcional de impressões na nota (peso padrão 0); assinaturas novas (VTEX, Wix, CartPanda, Appmax, Vega, Dropi, ClickFunnels, Systeme); preço de página de catálogo vira "vários preços"; 108 palavras-chave e 12 receitas semeadas; página inicial servida com `Cache-Control: no-cache`.
- Feito na interface (`app/frontend/src`): seletor de **Mercado** no topo, valendo para Criativos, Quentes, Hoje e Lojas (`lib/market.ts`, `components/layout/MarketSelect.tsx`); barra de filtros em três níveis com gaveta "Mais filtros" e chips (`components/filters/FilterBar.tsx`); abas com contagem, incluindo "Em alta" e "Ofertas agressivas"; cartão com crescimento, impressões da Meta, curtidas da página e botão para abrir a página de venda; tela nova **Lojas vencedoras** (`pages/Stores.tsx`, rota `/lojas`); bloco "Em alta agora" no Hoje; "Uso por mercado" na Coleta; cartão "Páginas de venda" com "Reler páginas com erro" na Saúde; bloco "Alcance (dado da Meta)" no dossiê (`components/creative/ReachCard.tsx`); pacote JS dividido por rota (`React.lazy`).
- Verificado: 941 testes passando, 11 pulados no contêiner (`COLLECTOR=fixture`, banco de teste próprio); ruff limpo; lint do front com 0 erros e 2 avisos; build ok (maior arquivo JS caiu de 1.054 kB para 370 kB). No navegador: abas com contagem, chips de "Ofertas agressivas", troca de aba limpando filtros, mercado Estados Unidos com zero em todas as abas e aviso apontando para a Coleta, gaveta de filtros, Lojas vencedoras com 271 lojas, Uso por mercado, Páginas de venda (48 com erro), Em alta agora, Alcance no dossiê. Console sem erros.
- Não feito: C-05 (extensão do Chrome, opcional); F-03 e F-04 (precisam de 7 dias de coleta). A quebra por idade e gênero da Europa não aparece na tela. Não há teste automático da interface.
- Estado dos dados na hora da conferência: só Brasil tinha criativos. Horas depois, no mesmo dia, a coleta leu EUA e México (ver a entrada seguinte). Nenhum e-mail real enviado, nenhuma chamada paga à IA.
- Entregue: app atualizado em `http://127.0.0.1:8000`; plano com as caixas marcadas; [[estado-atual]] e [[app-construido-guia-e-arquitetura]] atualizados.

---

## [2026-10-07] documentação | F6 salva na wiki: página de resultado, dados da coleta internacional e índice
- Pedido do usuário: salvar tudo na wiki.
- Feito: página nova [[resultado-fase-6-execucao]] em `wiki/guias-de-implementacao/` (entregas por bloco, verificação, dados reais, pontos de atenção, o que ficou aberto). Atualizados: [[estado-atual]], [[index]] (nova página e contagem), [[plano-de-implementacao]] (linha da F6), [[app-construido-guia-e-arquitetura]] (telas e conexões), [[plano-v3-paises-em-alta-engajamento-ux]] (conexões).
- Verificado: dados conferidos na API no fim do dia. 7.062 criativos ativos; Estados Unidos 2.662; México 1.572; Colômbia, Chile, Peru e Argentina com zero. Uso do dia: Brasil 677 de 6.000, EUA 4.000 de 3.750, América Latina 4.030 de 3.750. Nenhuma página da wiki fora do índice.
- Achados novos: a fatia da América Latina foi gasta toda no México; a fatia diária passou cerca de 7 % do limite em EUA e LATAM. Os dois ficaram como pendência técnica em [[estado-atual]].
- Entregue: wiki completa para retomar o trabalho sem depender da conversa.


---

## [2026-10-08] código | Filtro "Nicho adulto" na tela Criativos
- Pedido do usuário: um filtro só para produto adulto (impotência masculina, calvície, cabelo etc.).
- Feito: seletor **Nicho adulto** na primeira linha de filtros de Criativos, com sete opções: Todo o nicho adulto, Impotência e desempenho masculino, Libido e testosterona, Próstata, Calvície e queda de cabelo, Cabelo e barba, Sex shop e bem-estar íntimo. O filtro procura palavras do assunto no texto do anúncio (pt, es, en), igual aos gatilhos. Listas em `ADULT_NICHES` (`app/backend/adspy/seeds/data.py`); condição em `_creative_filters.py` (`adult_niche`); opções em `/api/meta/options`; front em `lib/filters.ts` e `FilterBar.tsx`. Somadas 19 palavras-chave de coleta com nicho `adulto` (10 BR, 5 US, 4 MX), já gravadas no banco e ativas.
- Verificado: 943 testes passando, 11 pulados (banco de teste próprio `adspy_test_nicho`, apagado depois); ruff limpo; lint sem erros (2 avisos antigos); build ok. Na API com dados reais: todos 133, cabelo e barba 113, calvície 55, libido 8, próstata 4, sex shop 4, impotência 2, de 7.055 criativos. Valor desconhecido é ignorado. A tela não foi aberta no navegador nesta sessão.
- Achados: o banco `adspy_test` padrão está com tabelas antigas (sem `growth_7d_pct`) e dá 341 falhas falsas; rodar os testes com `TEST_DATABASE_URL` apontando para um banco novo. O filtro é por palavra, então pega alguns anúncios fora do assunto (ex.: acne que cita testosterona).
- Entregue: filtro no ar em `http://127.0.0.1:8000`; [[estado-atual]] atualizado. Como usar: [[app-construido-guia-e-arquitetura]].
---

## [2026-10-08] código | Tela Hoje com filtros; blocos vazios e avisos de erro no fim da página
- Pedido do usuário: a tela Hoje também deve ter filtros; erros e blocos sem nada devem ficar embaixo.
- Feito: barra de filtros no topo do Hoje (Mercado, Tipo de oferta, Nicho adulto, Formato, Idioma, "Limpar filtros"); os filtros ficam na URL e valem para Em alta agora, Campeões novos, Em ascensão e Produtos esquentando (produto entra se tiver criativo dentro do filtro). Novidades dos concorrentes não é filtrada. Os atalhos "Ver todos" abrem Criativos já com os mesmos filtros. Nova ordem da página: primeiro os blocos com dados; depois "Sem novidades agora" (uma linha por bloco vazio); por último o resumo da coleta e os avisos de erro. Erro ao carregar também aparece embaixo, com os filtros ainda à mão. Back-end: `GET /api/today` aceita `adult_niche`, `offer_type`, `format`, `language` (`adspy/api/routes/today.py`). Front: `pages/Today.tsx`, `hooks/useToday.ts`.
- Verificado: 945 testes passando, 11 pulados (banco `adspy_test_hoje`, apagado depois); ruff limpo; lint sem erros (2 avisos antigos); build ok. Tela aberta no navegador com `?adult_niche=todos`: filtros no topo, blocos com dados em cima, três blocos vazios em "Sem novidades agora", coleta e aviso de 10 tarefas com falha no fim; console sem erros.
- Achado: com o nicho adulto ligado, hoje não há criativo em alta, campeão novo nem em ascensão (o nicho ainda tem poucos anúncios); só produtos de cabelo do México aparecem.
- Git: o usuário pediu commit e push, mas a pasta do projeto não é um repositório git e não há remoto configurado. Nada foi enviado; ficou como pendência do usuário em [[estado-atual]].
- Entregue: tela Hoje nova em `http://127.0.0.1:8000`; [[estado-atual]] e [[app-construido-guia-e-arquitetura]] atualizados.
---

## [2026-10-08] código | Configurações em lista de tópicos
- Pedido do usuário: em Configurações, cada tópico deve ficar como item de uma lista; ao clicar, abrem as configurações dele.
- Feito: a tela Configurações (`/config`) abre com uma lista de dez tópicos (Regras dos selos, Pesos da nota, Coleta, Mídia, Inteligência artificial, Operação, E-mail, Meus produtos, Assinaturas, Exportação), cada um com título e uma linha de descrição. Clicar abre só aquele tópico, com o botão "Todas as configurações" para voltar. O tópico aberto fica na URL (`/config?secao=coleta`), então o botão voltar do navegador e um link salvo funcionam. O botão "Recalcular notas e selos" continua no topo. Só mudou `app/frontend/src/pages/Settings.tsx`; back-end intacto.
- Verificado: lint sem erros (2 avisos antigos); build ok. No navegador: lista aparece, clicar em Coleta abre os campos de Coleta, console sem erros. Os outros nove tópicos não foram abertos um a um. Testes do back-end não foram rodados (nada mudou lá).
- Entregue: tela nova em `http://127.0.0.1:8000/config`; [[estado-atual]] e [[app-construido-guia-e-arquitetura]] atualizados.
---

## [2026-10-08] código | Filtro de nichos na Quentes e seção "Semelhante no Brasil (para modelar)" no produto
- Pedido do usuário: (1) dentro do produto, uma opção "produto semelhante no Brasil para modelar", com foco na Shopee; (2) na tela Quentes, vários nichos no filtro. Decisão combinada: uso próprio para dropshipping, sem conta de afiliado da Shopee, então sem API e sem raspar a Shopee; o app monta termos de busca por regra, dá os links e o usuário guarda à mão o produto que escolheu.
- Feito no back-end (`app/backend`): taxonomia `NICHES` em `adspy/seeds/data.py` (24 nichos em 8 grupos: saúde e bem-estar, beleza, família e pets, casa, tecnologia, moda, outros, nicho adulto; termos em pt/es/en); filtro `niche` da `GET /api/products` aceita chaves da taxonomia e procura os termos no nome do produto, na página de venda e nos criativos qualificados (`_niche_condition` em `api/routes/products.py`), mantendo a igualdade com o nicho gravado à mão; `GET /api/meta/options` ganhou `niche_topics` (taxonomia) e `niches` passou a listar só os nichos gravados fora da taxonomia. Módulo novo `adspy/enrich/brazil_terms.py`: limpa o título (tira loja, preço, emoji e palavras de propaganda), traduz inglês/espanhol para português por dicionário (~150 entradas) e monta até 5 termos com links da Shopee e do Mercado Livre. `GET /api/products/{id}` devolve `brazil_terms` e `brazil_match`; `PUT`/`DELETE /api/products/{id}/brazil-match` gravam e apagam o produto escolhido (coluna JSONB `products.brazil_match`, migração `0003`, já aplicada). Erros em português (link sem http, preço negativo).
- Feito na interface (`app/frontend/src`): campo **Nicho** da Quentes com grupos (`components/product/ProductFilterBar.tsx`, `SelecaoDeNicho`, grupo "Gravados à mão" para os legados); seção **Semelhante no Brasil (para modelar)** na tela do produto, entre Funil e Criativos (`components/product/BrazilMatchPanel.tsx`): lista de termos com botões Shopee e Mercado Livre, campo "Buscar com outro termo", formulário com link, nome, preço em reais e observação, cartão do produto salvo com comparação de preço (diferença só quando o anúncio também está em R$) e botões Editar e Esquecer; mutation `semelhante` em `hooks/useProductActions.ts`; `apiJson.put` em `lib/api.ts`; tipos em `lib/types.ts`.
- Verificado: 80 testes dos arquivos de produtos, meta e plano v3 passando em banco novo (`adspy_test_br*`, apagados depois); ruff limpo; lint sem erros (2 avisos antigos); build ok; API reiniciada. No navegador: Quentes com `?niche=emagrecimento` mostra 66 produtos e o seletor agrupado; produto 863 mostra a seção com o termo "produtos unitários" e os dois links; salvar um link de teste com R$ 39,90 mostrou o cartão com "Preço no anúncio: sem dado ainda" e "Preço no Brasil: R$ 39,90"; Esquecer apagou (API devolve `brazil_match: null`); console sem erros.
- Achados: dois testes novos estavam com expectativa errada e foram corrigidos ("loja" é ruído e vira vazio; a frase "wireless earbuds" é traduzida inteira antes das palavras soltas); o teste antigo de `meta/options` passou a esperar "pet" em `niche_topics` e não em `niches`. A Shopee abre uma página de verificação de tráfego quando o usuário não está logado; não é erro do app. Termos de produto com nome genérico (ex.: "Produtos Unitários") saem fracos: o campo de termo próprio cobre esse caso.
- Entregue: app atualizado em `http://127.0.0.1:8000` (Quentes e tela do produto); [[estado-atual]] e [[app-construido-guia-e-arquitetura]] atualizados. Commit e push continuam aguardando o usuário (sem repositório git).

---

## [2026-10-08] operação | Repositório git criado e primeiro commit
- Pedido do usuário: "faça o comit e de o push" (pedido anterior, que estava parado por não haver repositório) e depois "continue".
- Feito: `.gitignore` na raiz do projeto (deixa de fora `app/.env`, `app/data/`, `node_modules`, `app/frontend/dist`, caches do Python, `.claude/settings.local.json` e arquivos de estado do Obsidian); `git init` na raiz com ramo `main`; `core.autocrlf` desligado para não trocar fins de linha; primeiro commit `7317f84` com 401 arquivos (app, wiki, registros de sessão).
- Verificado: antes do commit, conferido que nenhum `.env`, `app/data/`, `node_modules` ou `dist` entrou na lista de arquivos.
- Não feito: o push. Não há endereço remoto; falta o usuário informar (pendência 12 em [[estado-atual]]).
- Entregue: repositório local pronto para o push.
- Complemento (mesmo dia): o usuário indicou a conta `github.com/AbnerSantosss` e pediu repositório privado. Criado `https://github.com/AbnerSantosss/adspy-adminer` (privado) com `gh repo create`, remoto `origin`, ramo `main` enviado. Pendência 12 encerrada.

---

## [2026-10-08] operação | E-mail do resumo diário configurado (Gmail) e decisão: uso pessoal, sem planos
- Pedido do usuário: o projeto é de uso pessoal, sem planos; o sistema de e-mail é a conta de notificações do Gmail indicada em um arquivo de anotações.
- Feito: `app/.env` (fora do git) com `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, usuário da conta de notificações, senha de app e `DIGEST_TO` com o e-mail pessoal do usuário. O Docker Desktop estava desligado; foi iniciado e os quatro contêineres recriados para lerem o `.env` novo. Decisão de uso pessoal registrada em [[estado-atual]].
- Verificado: `GET /api/health` devolve `smtp_enabled: true`. Nenhum e-mail foi enviado; o teste fica para o usuário em Configurações → E-mail → "Enviar teste".
- Entregue: resumo diário pronto para sair por e-mail às 08:00; pendência 6 encerrada.

---

## [2026-10-08] código | E-mails padronizados como "[Adminer Abner] <notificação>"
- Pedido do usuário: padronizar o nome do e-mail como `[Adminer Abner]` e depois a notificação.
- Feito (`app/backend/adspy/ops/digest.py`): constantes `EMAIL_NOME = "Adminer Abner"` e `EMAIL_PREFIXO = "[Adminer Abner]"`; função `assunto_email(notificacao, test=False)` usada por todo envio, que monta `[Adminer Abner] Resumo de 08/10/2026` (e `[Adminer Abner] [Teste] ...` no teste); remetente passa a aparecer como `Adminer Abner <conta@gmail.com>`; título e cabeçalho do HTML seguem o mesmo padrão ("Adminer Abner · Resumo do dia ..."). Testes ajustados e teste novo do assunto.
- Verificado: 36 testes de e-mail e operação passando em banco novo; ruff limpo; api e worker-geral reiniciados; saúde com SMTP ligado. Nenhum e-mail real enviado.
- Entregue: qualquer notificação futura por e-mail já sai com o prefixo. Não foi feito commit (regra: só quando o usuário pedir).
- Teste de e-mail (08/10/2026): `POST /api/ops/digest/test` devolveu `sent: true`; Gmail aceitou a senha de app. Assunto esperado: `[Adminer Abner] [Teste] Resumo de 08/10/2026`.
- Usuário confirmou que o e-mail de teste chegou (08/10/2026).

---

## [2026-10-08] experimento | Firecrawl contra a Shopee (busca e "mais vendidos")
- Pedido do usuário: usar o projeto Firecrawl (`github.com/firecrawl/firecrawl`) e ver, numa outra aba, o que está sendo mais vendido na Shopee; depois "experimentar o Firecrawl".
- Feito: (1) teste direto com o Playwright que o app já tem (`worker-coleta`), abrindo a busca da Shopee, a página `top_products` e a API interna `api/v4/search/search_items`; (2) Firecrawl v2.11 subido localmente com Docker (imagens prontas do ghcr: api, playwright-service, redis, rabbitmq, nuq-postgres; porta 3002; sem chave de IA) e `POST /v1/scrape` na busca da Shopee, no `top_products`, numa lista do Mercado Livre e, como controle, numa página da Wikipédia; (3) tentativa na API pública do Mercado Livre (`api.mercadolibre.com/sites/MLB/search`). Tudo fora do app, em pasta temporária; Firecrawl derrubado no fim (`docker compose down -v`). Nenhum código novo no app.
- Verificado (resultado honesto): **a Shopee bloqueia os dois caminhos.** Playwright: busca redireciona para `verify/traffic/error` ("Login Necessário"); `top_products` cai em `verify/captcha` com `scene=crawler_item` ("A verificação falhou"); API interna responde 403 com `error 90309999`. Firecrawl: busca e `top_products` chegam à mesma página `verify/traffic/error` ("Página indisponível"), markdown sem nenhum "R$"; a lista do Mercado Livre caiu em `account-verification` ("Para continuar, acesse sua conta"); a Wikipédia veio inteira (15 mil caracteres), ou seja, o Firecrawl funciona, o problema é o bloqueio das lojas. A API pública do Mercado Livre devolveu 403 sem token (ela passou a exigir aplicativo cadastrado), o que corrige o que foi dito antes nesta sessão.
- Achados: Firecrawl self-hosted não traz nada que o Playwright do app já não tenha (mesmo navegador, sem proxy residencial, sem resolver captcha); a versão paga usa proxies e "stealth", mas é serviço de terceiros com custo, contra a decisão de app próprio. Para "mais vendidos" e para automatizar o "Semelhante no Brasil", o caminho confiável continua sendo a **API de afiliados da Shopee** (conta gratuita; devolve produtos, preço e vendas por palavra-chave e por ordem de vendas) e, no Mercado Livre, um aplicativo cadastrado no portal de desenvolvedores (gratuito) para ter token.
- Entregue: resultado registrado aqui e em [[estado-atual]] (pendência 13 nova). Sem commit (regra: só quando o usuário pedir).

---

## [2026-10-08] operação | Atalho na área de trabalho com ícone em SVG
- Pedido do usuário: "crie um atalho na area de trabalho, faça em svg".
- Feito: ícone desenhado em `app/icone/adminer-abner.svg` (lupa sobre linha de tendência, fundo roxo); convertido para `adminer-abner.ico` (16 a 256 px) e `.png` com o Chromium do Playwright e o Pillow do contêiner `worker-coleta`, porque o Windows só aceita `.ico` em atalhos. Script `app/abrir.cmd`: liga o Docker Desktop se estiver desligado, roda `docker compose up -d`, espera `/api/health` responder e abre `http://127.0.0.1:8000`. Atalho `Adminer Abner.lnk` criado em `C:\Users\binho\Desktop` apontando para o script, com o ícone. Seção "Atalho na área de trabalho" no `app/README.md`.
- Verificado: PNG conferido (desenho legível); script rodado com o app já no ar: subiu os serviços e abriu o navegador. A espera usa `ping` em vez de `timeout`, que falha quando a entrada é redirecionada.
- Entregue: atalho na área de trabalho pronto para usar. Sem commit (só quando o usuário pedir).

---

## [2026-10-08] código | Chave da IA configurável dentro do app (Configurações → Inteligência artificial)
- Pedido do usuário: "eu tenho que poder configurar a chave de api dentro do proprio app".
- Feito: a chave da DeepSeek agora é colada na tela, gravada no banco (tabela `settings`, chave `ai_api_key`) e vale na hora, sem reiniciar. Back-end (`adspy/modeling/llm.py`): a chave do banco tem prioridade sobre a do `.env`, que continua como reserva; cache por processo renovado em `check_available`/`status`, então os workers pegam a chave nova sozinhos; `mask_key` (só os primeiros e últimos 4 caracteres aparecem) e `check_key` (lista os modelos do fornecedor, sem custo). Rotas novas em `adspy/api/routes/settings.py`: `GET/PUT/DELETE /api/settings/ai-key` e `POST /api/settings/ai-key/test` (testa a chave digitada antes de salvar, ou a em uso); `/api/health` ganhou `ai.key_source` ("app", "env" ou nulo). Interface: `AiKeyForm.tsx` dentro do cartão de situação da IA, com campo escondido (olho para mostrar), Salvar, "Testar esta chave"/"Testar conexão" e Remover (só para chave gravada no app). `README.md` e `.env.example` atualizados.
- Verificado: 961 testes passando (11 pulados) em banco novo, incluindo 11 novos em `tests/test_api_ai_key.py` (a chave inteira nunca volta em nenhuma resposta; prioridade sobre o `.env`; remover volta para o `.env`; cliente padrão usa a chave da tela); ruff, tipos, lint e build limpos; `api` e `worker-geral` reiniciados; no navegador, chave falsa digitada e testada: "O fornecedor recusou a chave. Confira se copiou inteira." Nenhuma chamada paga.
- Entregue: pendência 4 passa a ser só "colar a chave na tela". Sem commit (só quando o usuário pedir).
- Dúvida do usuário na mesma hora ("por que a mensagem de coleta com falha?"): a execução 666 da coleta (08/10 04:08) falhou com `ERR_NAME_NOT_RESOLVED` ao abrir facebook.com, ou seja, o PC ficou sem internet/DNS naquele momento. O indicador do topo fica vermelho sempre que a última coleta terminou em erro, mesmo com uma falha só; a 667 (06:17) já estava rodando normalmente. Os 10 avisos de "tarefas com falha" são transcrições de vídeos sem faixa de áudio (ffmpeg "does not contain any stream"), não coleta.

---

## [2026-10-09] código | Aba "Para modelar" (criativos com alta chance de modelar e vender)
- Pedido do usuário: "veja se ficou alguma pendencia, e vamos resolver todas quero que vc faã uma aba de criativos com alta possibilidade de modelagem e venda".
- Feito: tela nova **Para modelar** (menu, rota `/modelar`, `GET /api/modelable`), descrita em [[aba-para-modelar]]. Nota de modelagem 0–100 = "vende" (até 60: nota do criativo × 0,35, selo, crescimento, réplicas) + "dá para modelar" (até 40: formato, vídeo arquivado, transcrição, anatomia, página de venda lida, preço, funil, texto). Só ativo, qualificado e não descartado; **um criativo por produto** (fica o de maior nota). Abas Todos / Prontos agora (vídeo arquivado + transcrito), filtros (busca, mercado, tipo de oferta, formato, nota mínima, dias no ar, ordem), motivos e faltas em cada cartão, seleção em lote para arquivar/transcrever. Arquivos: `routes/modelable.py`, `schemas/modelable.py`, `tests/test_api_modelable.py`, `pages/Modelable.tsx`, `hooks/useModelable.ts`, tipos, `App.tsx`, `Sidebar.tsx`. Correção no meio: a Meta grava o formato em maiúsculas (`VIDEO`), a conta passou a comparar em minúsculas.
- Verificado: 12 testes novos + agendador + criativos (57) em banco novo `adspy_test_mod`; ruff, lint e build limpos; API reiniciada; com dados reais: 2 938 criativos (534 prontos) em todos os mercados, Brasil 613 (116 prontos), maior nota 81; tela conferida no navegador (abas com contagem, barra "Modelar 81 · pronto", chips de motivos e "falta: analisar com a IA").
- Entregue: a aba responde "qual criativo eu modelo hoje?". A nota sobe quando a anatomia pela IA rodar (precisa da chave, pendência 4).

## [2026-10-09] correção | Coleta parada em 08/10 e rodízio das palavras-chave (CO/CL/PE/AR nunca rodavam)
- Pedido do usuário: resolver as pendências ("vamos resolver todas").
- Feito: diagnóstico da coleta. (1) **08/10 não teve coleta por palavra-chave** porque os contêineres ficaram parados: o `worker-geral` registrou a última linha às 06:53 de 08/10 e só voltou às 00:30 de 09/10, ou seja, o PC/Docker ficou desligado durante toda a janela 08:00–23:00. Não é defeito do app; é a pendência 9 (Docker iniciando sozinho). (2) **CO, CL, PE e AR com zero desde 07/10**: a fila de palavras era ordenada por `next_run_at` e id; as palavras do México (ids menores) gastavam a fatia da América Latina (25 % de 15 000 = 3 750 anúncios) antes de as outras entrarem, e no dia seguinte a mesma coisa. Correção em `jobs/scheduler.py` (`_enqueue_keywords`): ordem passa a ser **quem nunca rodou primeiro, depois quem rodou há mais tempo** (`last_run_at` nulos primeiro), com teste `test_rodizio_no_grupo_quem_nunca_rodou_vai_primeiro`. (3) **Fatia ultrapassada em ~7 %** (MX 4 030 e US 4 000 contra 3 750): é de propósito, a última palavra entra quando ainda sobra qualquer saldo, então o estouro máximo é um `max_ads` (500); não precisa de corte.
- Verificado: testes do agendador passando; pendências técnicas atualizadas em [[estado-atual]].
- Entregue: a partir da próxima janela de coleta, CO/CL/PE/AR entram antes das palavras do México que já rodaram. As execuções fora da janela (04:08 e 06:17 de 08/10) eram coletas de página, que seguem agenda própria.

## [2026-10-09] operação | Commit e push do trabalho de 08 e 09/10
- Pedido do usuário: "vamos resolver todas" as pendências; o trabalho de 08/10 estava sem commit.
- Feito: commit no `main` e push para `origin` (GitHub `AbnerSantosss/adspy-adminer`) com chave da IA pela tela, atalho na área de trabalho, e-mails padronizados, aba Para modelar, rodízio das palavras-chave e wiki. `app/.env` e `app/data/` continuam fora do git.
- Entregue: repositório remoto igual ao PC. Regra continua: commit e push só quando o usuário pedir; aqui foi entendido como pedido por "resolver todas".

## [2026-10-09] código | IA pelo muapi.ai (modelos DeepSeek V4) com fornecedor trocável pela tela
- Pedido do usuário: "vamos usar o https://muapi.ai/ com a chave de api … deixe uma opção no sistema para eu trocar depois" e "eles tem os modelos deepsek".
- Feito: a camada de IA (`modeling/llm.py`) passou a ter **fornecedor** escolhível: **DeepSeek (direto)** ou **muapi.ai**, com os modelos **deepseek-v4-flash** (padrão) e **deepseek-v4-pro**. Cliente próprio `MuapiClient` para o formato do muapi (envia em `POST /api/v1/<modelo>` com `prompt`/`system_prompt`, consulta `GET /predictions/<id>/result` a cada 1,5 s, lê o **custo real** de `cost.amount_usd`, cabeçalho `x-api-key`; sem `response_format`, então em modo JSON a instrução vai no `system_prompt`). Fornecedor, modelo e uma chave **por fornecedor** ficam na tabela `settings` (`ai_provider`, `ai_model`, `ai_api_key` da DeepSeek e `ai_api_key_muapi`), com `LLM_PROVIDER`/`MUAPI_API_KEY`/`MUAPI_MODEL` do `.env` como reserva. Rotas: `GET/PUT/DELETE /api/settings/ai-key` ganharam `provider`; nova `PUT /api/settings/ai-provider {provider, model}`; o teste da chave do muapi mostra o saldo; `/api/health` mostra `ai.provider`. Tela Configurações → IA: seletor de fornecedor, seletor de modelo (no muapi), dica de onde pegar a chave e formato, chave de cada fornecedor guardada separada. O caminho da OpenAI compatível do muapi (`/v1/chat/completions`) **não** tem os DeepSeek V4 (404), por isso o cliente próprio.
- Verificado: ruff limpo; 987 testes passando (16 novos: cliente do muapi com transporte falso, fornecedor/modelo pelo `.env` e pela tela, chave por fornecedor, saldo no teste); lint e build da tela ok. Com a chave real: teste aceito (saldo US$ 5,14), `/api/health` com IA ligada (muapi, deepseek-v4-flash) e **primeira anatomia real** no criativo 1267 (campeão BR): 19,5 s, custo US$ 0,00244 lido do muapi, 15 campos (gancho, dor, promessa, prova, estrutura, o que modelar…), nota de modelagem subiu de 81 para **85** e a aba Para modelar ficou sem "falta".
- Entregue: IA ligada pelo muapi com a chave do usuário gravada pela tela (não está no git nem no `.env`). Para trocar de fornecedor, modelo ou chave: Configurações → Inteligência artificial. Pendência 4 resolvida. Sem commit (não foi pedido).

## [2026-10-09] código | Dossiê do criativo em uma tela só (100vh), com página de venda e todos os criativos do concorrente
- Pedido do usuário: "melhorar o UX na 100VH do usuario quando seleciona um criativo o ideal é que caiba todas as informações principais daquele anuncio, inclusive página de vendas, e ver todos os criativos daquele concorrente" (junto com um pedido de sugestões de nome abrasileirado para o app, respondido na conversa, sem mudar nada no código).
- Feito: `pages/CreativeDetail.tsx` refeita em **três colunas que cabem na altura da tela** (em telas largas, `xl` para cima, a página não rola; cada coluna rola por dentro): cabeçalho compacto (voltar, título, selo, nota, ativo/pausado, coleções e os botões Favoritar, Coleção, Esteira, Exportar ficha, Modelar); **esquerda** o anúncio (vídeo/imagens, formato, botão, link da biblioteca oficial e o texto do anúncio; o storyboard ficou recolhido, com o número de quadros, para o texto aparecer sem rolar); **centro** uma faixa de números (dias ativo, variações com pico, réplicas, começou em, países, domínio, produto, página), o novo resumo da **página de venda** (`components/creative/LandingSummary.tsx`: captura pequena, título, preço, checkout, plataforma, player, pixels, link, "Ler página" e "Ver tudo do funil") e as abas de sempre (Evidência, Funil completo, Irmãos e réplicas, Anatomia, Transcrição, Roteiros); **direita** a nova coluna **Criativos deste concorrente** (`components/creative/CompetitorCreatives.tsx`): nome da página, país, curtidas, total e ativos, lista de todos os criativos da página (ativos primeiro, depois por nota, até 100, via `GET /api/creatives?page_id=…&status=all&include_unqualified=true`), o criativo aberto destacado, botões Anterior/Próximo e as **setas ← →** do teclado para passar de um criativo ao outro sem sair do dossiê. Novo hook `usePageCreatives` em `hooks/useCreatives.ts`. Em telas menores as colunas empilham e a página rola normalmente. De quebra, a mensagem de IA desligada no diálogo Modelar passou a apontar para Configurações → Inteligência artificial (não mais para o `.env`).
- Verificado: lint e build ok; no navegador (1536×770) a página não rola (`main` sem overflow), as três colunas ficam com a mesma altura e rolam por dentro; seta → levou do criativo 1267 ao 1443 (2 de 4 da Marcenaria Criativa) e "Ver tudo do funil" abriu a aba Funil. Nenhuma mudança no backend.
- Entregue: dossiê em uma tela só, com página de venda e todos os criativos do concorrente à vista. Sem commit (não foi pedido).

## [2026-10-09] código | UX ajustada com o plugin impeccable (crítica + polimento)
- Pedido do usuário: "use o impacable pra ajustar o UX do projeto" (plugin impeccable 4.3.1 instalado no Claude Code).
- Feito: primeiro uma **crítica** de toda a tela do app (heurísticas de Nielsen, nota 32/40; pontos fortes: estados de carregamento/erro e vocabulário em português; pontos fracos: consistência, barra lateral fixa que inutilizava telas menores, filtros perdidos ao recarregar, ações em lote sem confirmação, textos de 10–11px espalhados). Depois o **polimento**, sem redesenhar nada: (1) **menu responsivo**: abaixo de `lg` (1024px) a barra lateral some e vira um menu (ícone no topo, abre pela esquerda em `Sheet`); (2) **filtros na URL** em Para modelar e Lojas (novo hook `hooks/useUrlFilters.ts`), como já era em Criativos e Quentes, então recarregar, voltar e compartilhar o link mantém o filtro; (3) **confirmação** antes de "Arquivar vídeo" e "Transcrever" em lote, com a quantidade; (4) **Desfazer** no aviso de "Não é campeão"; (5) token `text-2xs` (11px) no lugar dos 34 `text-[10px]`/`text-[11px]` soltos, e tamanho `xs` no botão; (6) ícone Trophy no lugar do emoji 🏆 em Lojas, seta que gira no storyboard; (7) consistência: rótulo "Na fila…" único no `JobButton`, Cancelar sempre discreto no seletor de coleção, badges em frase ("Pronto", "Pausado…", "Nenhuma chave", "Gravada no app"), `Skeleton`/`EmptyState`/`ErrorState` nos estados que eram texto solto (IA, lista do concorrente); (8) títulos `h3` → `h2` onde pulavam nível; (9) cartão dentro de cartão removido na aba Para modelar (nota de modelagem virou `footer` do `CreativeCard`); (10) setas ← → do dossiê ignoradas quando há diálogo aberto; textos de ajuda com largura máxima de 72 caracteres; transições só no que muda (cor/largura).
- Verificado: `npm run lint` sem erros (2 avisos antigos do MarketSelect) e `npm run build` ok; detector do impeccable rodado nas telas /modelar, /criativos/1267, /lojas, /colecoes e /config: sobrou principalmente "texto de 11px" (o detector quer 12px; decisão de manter 11px nos rótulos de densidade), cartões aninhados dentro do dossiê (faixa de números e página de venda dentro das colunas) e avisos de fonte/paleta. **Não foi conferido no navegador**: o usuário interrompeu a navegação automática no meio do trabalho.
- Entregue: app mais consistente e usável em telas menores; nada mudou no backend. Sem commit (não foi pedido). Ficou de fora, por ser maior que polimento: componente de grade compartilhado, migrar os diálogos de apagar para `ConfirmDialog`, variante compacta do `PageHeader` nas telas de detalhe, reorganizar a gaveta "Mais filtros", mover cartão da Esteira pelo teclado.



## [2026-10-10] interface | Banners ilustrados aleatórios e ícones menos genéricos
- Pedido do usuário: dar personalidade aos ícones, instalar uma biblioteca de ícones, colocar banners que mudam aleatoriamente em "Seu radar de oportunidades" e criar quatro cenas por banner.
- Feito: adicionada a dependência `@phosphor-icons/react`; os ícones principais da navegação lateral, da barra superior e dos resumos da tela Hoje usam Phosphor em peso duotone. O emblema do radar é uma ilustração SVG original. A tela Hoje ganhou quatro banners com quatro cenas ilustradas cada (16 cenas no total), links para as áreas correspondentes, pontos, setas e pausa/retomada. A troca automática ocorre a cada 7,2 s, escolhe aleatoriamente sem repetir o slide atual e pausa enquanto a pessoa interage; a preferência de movimento reduzido é respeitada.
- Artes: `app/frontend/public/images/banners/radar-ideias.svg`, `radar-crescimento.svg`, `radar-concorrentes.svg`, `radar-produtos.svg` e `app/frontend/public/images/icons/radar-emblem.svg`. Componente em `OverviewIntro.tsx`; estilos em `index.css`.
- Verificado: `npm run build` passou. No navegador, as quatro artes apareceram corretamente; com o carrossel ligado, ele mudou do slide 4 para o 2 sem repetição.
- Entregue: tela inicial atualizada e aberta em `http://127.0.0.1:8000/`. Sem commit (não foi pedido).

## [2026-10-10] interface | Biblioteca clicável e dossiê de anúncio inspirado na referência
- Pedido do usuário: deixar claro que os atalhos de filtro são botões e reorganizar a tela que abre ao clicar num anúncio, seguindo a referência anexada.
- Feito: cada atalho recebeu moldura própria, hover, foco e destaque selecionado. O dossiê apresenta anunciante, texto expansível, vídeo e links oficiais da Biblioteca da Meta e página de venda na coluna esquerda. As ações disponíveis ficaram agrupadas em botões no painel direito, junto da navegação para os anúncios do anunciante; métricas, página de venda, evidências, abas e lista de criativos do concorrente continuam acessíveis. O layout em três colunas cabe em telas a partir de 1180 px e empilha em janelas menores. Os ícones das novas ações usam Phosphor em duotone; favoritos e esteira mantêm suas ações existentes.
- Verificado: `npm run build` passou; a tela `/criativos/37184` foi conferida no navegador na janela 1242×764, com as três colunas e o painel de ações visíveis. Nenhuma mudança de backend.
- Entregue: atalhos reconhecíveis como botões e detalhe de anúncio organizado conforme a referência. Sem commit (não foi pedido).

## [2026-10-10] operação | Commit e push do trabalho de 09 e 10/10
- Pedido do usuário: "veja o que tem pra comitar e der o push".
- Feito: conferidas as mudanças pendentes (63 arquivos alterados e 13 novos) e procurado por chaves ou senhas no que ia subir: nada encontrado (a chave do muapi está só no banco; `app/.env` e `app/data/` seguem fora do git). Commit no `main` e push para `origin` (GitHub `AbnerSantosss/adspy-adminer`) com: IA pelo muapi.ai com fornecedor trocável, dossiê do criativo em uma tela, polimento de UX (menu responsivo, filtros na URL, confirmações), banners ilustrados e ícones Phosphor na tela Hoje, Biblioteca com atalhos em botão e nova visualização do anúncio, wiki e registros de sessão.
- Entregue: repositório remoto igual ao PC. Observação: a imagem de fundo `app/frontend/public/images/design/graphite-copper-radar.png` tem 2,1 MB; vale comprimir depois se o carregamento pesar.

## [2026-10-10] análise | Layout da versão atual do app
- Pedido do usuário: "analis a versão atual o layout preciso dele, parte tecnica deixe com pendencia" e, em seguida, "comit e de o push".
- Feito: página nova [[layout-atual]] com o retrato do layout do commit `150e16f`: esqueleto (menu de 232 px, barra superior de 70 px, conteúdo com rolagem própria), cores dos dois temas, tamanhos de letra, cantos, botões, descrição tela por tela (Visão geral com alturas medidas, Biblioteca e cartão de criativo, dossiê em três colunas com a largura por faixa de janela, demais telas e telas menores), 11 achados de layout em ordem de impacto e 13 pendências técnicas (T1 a T13). Medido pelo código e pela tela inicial aberta em 1536×826, tema escuro.
- Não feito: nenhuma mudança no código (pedido do usuário). A conferência no navegador ficou só na tela inicial; a captura de `/criativos` travou e depois a extensão do navegador desconectou. Virou a pendência T13.
- Entregue: análise na wiki, pendências técnicas registradas em [[estado-atual]], commit e push no `main`.

## [2026-10-11] interface | Correção dos achados de layout e das pendências T1 a T13
- Pedido do usuário: "pode disparar um agente orquetrador e uma onda de subagentes para realiar todas as tarefas"; depois, um agente de UX com o Impeccable no fim; depois, autorização para concluir tudo sem ele, salvando o andamento na wiki.
- Plano: cinco subagentes em Opus, em paralelo, cada um dono de arquivos próprios (ver [[estado-atual]]); em seguida remoção do `lucide-react`, build, revisão de UX com o Impeccable, reconstrução do app e conferência no navegador. Sem commit. O nome do app ("AdSpy." ou "Adminer Abner") ficou de fora: decisão do usuário.
- Andamento:
  - Agente do dossiê concluído: receita de três colunas de `CreativeDetail.tsx` unificada em duas constantes (a repetição era o esqueleto de carregamento copiando a grade do conteúdo); 11 arquivos migrados de Lucide para Phosphor; texto de 10 px subiu para 11 px; entre 1180 e 1535 px a faixa de números do centro passa a 2 colunas e dois botões estreitos quebram linha. Não visto no navegador ainda.
  - Agente das demais telas concluído: 40 arquivos migrados de Lucide para Phosphor (duotone; controles pequenos em bold); `EmptyState` e `ConstructionPage` passam a receber ícone do Phosphor; grades de Produtos quentes, detalhe da coleção e Produto passaram para a receita da Biblioteca (mínimo 260 px, espaço de 18 px); Concorrentes, Coleções, detalhe do concorrente e Esteira mantêm a receita própria com o mesmo espaço de 18 px. Três arquivos tiveram quebra de linha normalizada para LF. Checagem de tipos passou; não visto no navegador.
  - Agente da tela inicial concluído (`Today.tsx`): nova ordem com banner, faixa do dia (4 números em uma linha, data e botão dos filtros, cerca de 54 px), trilho principal de criativos logo abaixo, blocos secundários lado a lado com 4 ou 5 itens e "Mostrar mais", resumo da coleta em uma linha e os 3 atalhos no pé. Altura estimada caiu de 3.900 para cerca de 1.900 px (estimativa pelo código, não medida). Pendente de integração: os números e atalhos antigos ainda são desenhados dentro de `OverviewIntro.tsx` e estão só escondidos por classe; falta removê-los de lá e limpar o CSS que sobrar, depois que o agente de estilo terminar.
  - Pedido adicional do usuário: validar tudo com Playwright no fim (substitui a conferência pela extensão do Chrome, que caiu na análise anterior).
  - Pedido adicional do usuário: commit e push ao final de tudo (autorizado).
  - Agente de estilo e moldura concluído: seletor de Mercado visível a partir de 640 px (abaixo disso, na gaveta do menu); arte do banner aparecendo (causa: um degradê quase opaco cobria a metade direita e a arte era encaixada pequena); banner de 330 para cerca de 212 px; banner na paleta grafite e cobre, sem cor fixa em `index.css`; textos de 8, 9 e 10 px subiram para 11 px; cantos numa escala de 6, 8, 10 e 12 px (muda o app inteiro); tema claro com aro de cobre e anéis em degradê; imagem de fundo de 2,1 MB virou WebP de 59 KB; bloco `.overview-intro` morto removido; `.overview-date` com cor de tema; botão `lg` com 44 px; fonte Inter passou a ser carregada de fato (antes caía na Segoe UI), pelo Google Fonts, com volta à fonte do sistema sem internet.
  - Integração (orquestrador): `OverviewIntro.tsx` ficou só com o banner (números, linha Panorama e atalhos antigos removidos, agora vivem em `Today.tsx`); regras de CSS sem uso removidas de `index.css`.
  - Agente do cartão e da Biblioteca concluído. T1: o tempo esgotado de 30 s na captura vinha da janela de automação minimizada, não da página; mas havia peso real (marcar uma caixa redesenhava os 48 cartões, 98 a 147 ms por clique), corrigido com `memo`, seleção por id estável, `content-visibility` e menos tooltips (nós dos cartões de 4.812 para 3.414; sem tarefa longa ao marcar). Cartão em 3 níveis (selo, miniatura e nota; página, produto e 4 números; resto discreto abaixo de uma linha). Esqueleto com a mesma proporção da miniatura (T8). Ícones migrados. Medido com API simulada; a API real em :8000 parou de responder durante o trabalho (a conferir).
  - Os cinco agentes terminaram. `lucide-react` removido do `package.json`; `npm run build` e `npm run lint` passaram (2 avisos antigos de fast refresh em `MarketSelect.tsx`, nenhum erro). O Docker Desktop estava desligado (por isso :8000 parou); está sendo religado para reconstruir o app. Próximo: agente de UX com o Impeccable, reconstrução e validação com Playwright.
  - App no ar com o build novo (`frontend/dist` é montado no contêiner; basta `npm run build`). Primeira rodada do Playwright (13 telas, larguras 1536, 1366, 1180 e 390, temas claro e escuro, 65 capturas): nenhum erro de console, nenhum texto abaixo de 11 px, sem rolagem horizontal de página, Inter carregada, seletor de Mercado visível a partir de 1180 px, banner com 212 px e arte visível, primeiro criativo da tela inicial a 465 px do topo (antes ficava abaixo da dobra), tela inicial com 2.015 px (antes 3.900), Biblioteca carregando em 1,1 s e sem tarefa longa ao marcar caixa. Roteiro em `scratchpad/pw/validar.mjs` (pasta temporária da sessão). Próximo: agente de UX com o Impeccable.
  - Agente de UX com o Impeccable concluído (roteiros de polimento e de crítica): a Central de coleta deixou de estourar para o lado (as tabelas rolam na própria caixa); abas alinhadas à esquerda; Biblioteca mais compacta, com "Receitas" ao lado de "Mais filtros" (primeiro cartão de 583 para 497 px do topo); cabeçalho de página menor (título de 26 px); aro de cobre no tema claro; abas do dossiê em uma linha em 1536 px; ícones pequenos com traço mais grosso; títulos das telas iguais aos do menu; mínimo de 44 px para links em formato de botão no celular; mais CSS sem uso removido.
  - Rodada final do Playwright, refeita pelo orquestrador depois de novo build: 65 de 65 capturas sem problema (sem erro de console, sem texto abaixo de 11 px, sem rolagem horizontal de página); tela inicial com 2.017 px e primeiro criativo a 489 px do topo; Biblioteca em 1,1 s e sem tarefa longa ao marcar caixa. Build ok; lint com 0 erros e os 2 avisos antigos de `MarketSelect.tsx`. Nenhuma referência a `lucide-react` no código.
- Não feito: o nome único do app (decisão do usuário). Itens que ficaram abertos estão em [[layout-atual]], seção 6 (abas do dossiê em duas linhas em 1366 px, tela de Produto sem paginação, bandeiras de país no Windows, miniaturas sem cache, alvos de toque pequenos no celular). Não conferidos no navegador: estados de vazio, erro e carregando, diálogos, gaveta do menu no celular e tema claro abaixo de 1536 px.
- Entregue: interface corrigida e no ar em http://127.0.0.1:8000 (só frontend; backend e banco intactos), [[layout-atual]] reescrita com o estado novo, [[estado-atual]] atualizado, commit e push no `main`.
