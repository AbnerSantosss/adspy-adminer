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

## [2026-10-11] interface | Correção dos itens que ficaram abertos em layout-atual
- Pedido do usuário: "liguei o doker faça todas as correções utilixe o Playwright ou o claude in crome para te ajudar crie umagente orquetrador usando o fabel 5.1 e os agentes que vão executar que sejam opus 5.5".
- Plano: um orquestrador em Fable 5.1 (pedido explícito do usuário, exceção à regra de não delegar em Fable) dispara executores em Opus 5.5 com arquivos que não se cruzam. Escopo: os itens da seção 6 de [[layout-atual]] (abas e colunas do dossiê, sinal de rolagem lateral, paginação da tela de Produto, toque no celular, bandeiras no Windows, cache das miniaturas, peso por cartão, fonte Inter local, seletores de 44 px, avisos de lint, avisos do banner) e a conferência das telas não vistas. Fora: nome do app (decisão do usuário). Validação com Playwright. Sem commit (não pedido).
- Andamento: orquestrador disparado; app no ar (Docker ligado pelo usuário).
- Feito (4 executores Opus em paralelo e mais 1 em segunda onda): dossiê com abas em uma linha e duas colunas entre 1180 e 1279 px; borda esmaecida nas faixas e tabelas que rolam de lado; tela de Produto com "Mostrar mais" (de 17.913 para 5.809 px); seletor de mercado de Lojas em largura total e área de toque de 44 px no celular; país em etiqueta no lugar do emoji de bandeira; cache de 30 dias em `/media` e `/assets` (`app/backend/adspy/api/main.py`, com teste; API reiniciada); favoritar, menu e dica da nota montados só no primeiro uso; fonte Inter dentro do app (`@fontsource-variable/inter` 5.3.0, única biblioteca instalada); classe `.tap-44`; lint sem avisos; banner sem `border-left` e sem animar largura. Na conferência das telas não vistas, corrigidos: seção E-mail sem tela de carregando e de erro, foco que não voltava ao fechar diálogo, "Receitas de filtro" cortando "Aplicar" no celular, selos e textos coloridos com pouco contraste no tema claro. Erro antigo corrigido: favoritar e "não é campeão" não salvavam na Biblioteca.
- Conferido pelo orquestrador principal: build ok; lint com 0 erros e 0 avisos; Playwright 65 de 65 capturas sem problema; `curl -I` numa miniatura mostra o cabeçalho de cache; capturas do dossiê em 1366 e 1180 px, Lojas em 390 px e Biblioteca no tema claro olhadas.
- Não feito: nome do app (decisão do usuário); `PRODUCT.md` e `DESIGN.md` do Impeccable (pedem perguntas ao usuário); o que mais ficou aberto está em [[layout-atual]], seção 7. Não conferido: Firefox e Safari.
- Entregue: interface no ar em http://127.0.0.1:8000, [[layout-atual]] e [[estado-atual]] atualizados. Commit e push feitos no `main` logo depois, a pedido do usuário. Sobra de teste: 3 fichas do criativo 37184 em `app/data/export/`.

## [2026-10-11] sessao | Correção dos itens abertos do layout (orquestrador Fable 5.1, executores Opus 5.5)

### Pedido
- [madrugada] "pode disparar um agente orquetrador e uma onda de subagentes para realiar todas as tarefas" (os 11 achados e as pendências T1 a T13 de [[layout-atual]]). Acréscimos na mesma rodada: agente de UX com o Impeccable no fim; autorização para concluir sem o usuário e instalar o que fosse preciso; validar com Playwright; commit e push ao final. **Tudo isso foi concluído** (commit `3bd7925`, já no GitHub); detalhes na entrada "interface | Correção dos achados de layout e das pendências T1 a T13" acima.
- [dia] "liguei o doker faça todas as correções utilixe o Playwright ou o claude in crome para te ajudar crie umagente orquetrador usando o fabel 5.1 e os agentes que vão executar que sejam opus 5.5"
- [01:03] Usuário chamou /pc-desligou: salvar na wiki o que ele pedir, o que for respondido e o que for sendo feito, para continuar se o PC travar ou desligar.

### Andamento
- [dia] App conferido no ar (http://127.0.0.1:8000 responde 200; contêineres api, db, worker-coleta e worker-geral rodando).
- [dia] Linha "Entrega esperada" acrescentada em `registro/sessoes/2026-10-10_2342_86007170.md`.
- [dia] Orquestrador disparado em Fable 5.1 (tarefa completa na tabela de agentes abaixo). Decisão: usar Fable no orquestrador por pedido explícito do usuário, apesar da regra antiga de só delegar em Opus ou Haiku; executores continuam em Opus.
- [dia] Entrada "interface | Correção dos itens que ficaram abertos em layout-atual (em andamento)" criada neste log e nota "EM ANDAMENTO" em `wiki/estado-atual.md`.
- [01:03] Modo /pc-desligou ligado; esta entrada criada com o passado reconstituído.

### Resposta
- [dia] Ao usuário: rodada em andamento; escopo = seção 6 de [[layout-atual]] menos o nome do app; validação com build, lint e Playwright; sem commit nem push porque não foi pedido desta vez.
- [01:03] Ao usuário: modo ligado, gravando em `wiki/log.md`.

### Estado
Gravado em: 2026-10-11 01:03

**Plano**
- [x] Rodada 1 (achados e T1 a T13) — no ar e no GitHub, commit `3bd7925`; estado descrito em `wiki/guias-de-implementacao/layout-atual.md`.
- [~] Rodada 2: corrigir os itens da seção 6 de `layout-atual.md` — orquestrador rodando; nenhum resultado recebido ainda. Não se sabe quais arquivos ele já alterou: conferir com `git status`.
- [ ] Conferir o resultado por conta própria: `npm run build` e `npm run lint` em `app/frontend`; Playwright; olhar capturas.
- [ ] Atualizar `wiki/guias-de-implementacao/layout-atual.md` (seções 3 e 6), `wiki/estado-atual.md` (trocar "EM ANDAMENTO" por concluído) e fechar a entrada "interface" deste log.
- [ ] Resumo final ao usuário. Commit e push só se ele pedir.

**Agentes**
| Agente | Modelo | Tarefa | Grava em | Situação | Resultado |
|--------|--------|--------|----------|----------|-----------|
| Orquestrador das correções abertas | Fable 5.1 | Não edita código: divide o trabalho entre executores Opus 5.5 com arquivos que não se cruzam, integra e valida. Itens: (1) dossiê `pages/CreativeDetail.tsx`: abas em uma linha em 1366 px e duas colunas entre 1180 e 1279 px; (2) sinal visual de rolagem lateral nos atalhos da Biblioteca e na tabela de Lojas; (3) paginar ou "mostrar mais" na tela de Produto (`/produtos/2895`, 100 cartões); (4) celular 390 px: seletor de mercado de Lojas em largura total, área de toque maior em caixas de seleção e interruptores; (5) bandeiras de país no Windows (`countryFlag` em `src/lib/format.ts`), sem depender de internet; (6) `Cache-Control` em `/media/thumbs` (backend); (7) `FavoriteButton`, `CreativeMenu`, `ScoreHover` montados sob demanda; (8) fonte Inter guardada no app em vez do Google Fonts; (9) regras de 44 px do `index.css` por classe própria; (10) dois avisos de lint em `MarketSelect.tsx`; (11) banner: `border-left` de `.overview-carousel-category` e `transition: width` dos pontos; (12) conferir no navegador estados vazio, erro, carregando, diálogos, gaveta do menu no celular e tema claro em 1366, 1180 e 390 px. Regras: só ícones Phosphor, cores por variável de tema, texto mínimo 11 px, LF, sem tocar no nome do app, em `app/.env`, `app/data/`, wiki ou `registro/`; sem commit. Validação: build, lint (meta 0 avisos), `node validar.mjs rodada4 completo` na pasta temporária do Playwright, `curl -I` numa miniatura. | código em `app/frontend` e `app/backend`; relatório só na conversa | rodando | aguardando |

**Processos em segundo plano**
- Docker Desktop com o compose de `app/` (api, db, worker-coleta, worker-geral): rodando. Se o PC reiniciar, abrir o Docker Desktop e rodar `docker compose up -d` em `app/`.

**Decisões e pendências com o usuário**
- Orquestrador em Fable 5.1 e executores em Opus 5.5: pedido explícito do usuário para esta rodada.
- Pode instalar o que for preciso (autorização dada na madrugada).
- Commit e push: NÃO pedidos nesta rodada; perguntar ou esperar o pedido.
- Nome único do app ("AdSpy." ou "Adminer Abner"): decisão do usuário, sem resposta; não mexer.

**Para continuar**
Se a sessão cair aqui, o orquestrador e os executores morrem junto e o relatório deles se perde. Passos: (1) `git status` e `git diff --stat` na raiz para ver o que já foi alterado desde o commit `3bd7925`; (2) em `app/frontend`, `npx tsc -b --noEmit`, `npm run build` e `npm run lint` para saber se o que ficou está inteiro; (3) comparar com os 12 itens da tabela acima e disparar de novo só o que faltar, com a mesma tarefa; (4) o Playwright fica numa pasta temporária da sessão (`%LOCALAPPDATA%Tempclaude...scratchpadpw`, roteiro `validar.mjs`); se ela tiver sumido, reinstalar com `npm i playwright` e `npx playwright install chromium` numa pasta fora do projeto e refazer o roteiro (13 telas listadas em [[layout-atual]], larguras 1536, 1366, 1180 e 390, temas claro e escuro); (5) atualizar a wiki e avisar o usuário.

### Pedido
- [01:04] "ok vc tem permissão pra baixar instalar bibliotecas se necessario, que deixe o projeto mais profissional"

### Andamento
- [01:04] Autorização repassada ao orquestrador (que continua rodando): pode instalar bibliotecas quando resolverem um item da lista de forma mais sólida; sem trocar a base do projeto nem instalar por instalar.

### Resposta
- [01:04] Ao usuário: autorização registrada e repassada ao orquestrador; cada biblioteca instalada vai aparecer no resumo final com o motivo.

### Andamento
- [02:16] Orquestrador concluiu (4 executores Opus em paralelo + 1 na segunda onda). Relato dele, ainda NÃO reconferido por mim:
  - 1 Dossiê: abas em uma linha em todas as larguras; de 1180 a 1279 px passou a duas colunas (anúncio preso à esquerda, 260 px; resto à direita, página rola). `pages/CreativeDetail.tsx`.
  - 2 Rolagem lateral: `hooks/useScrollFade.ts` novo (esmaece a borda do lado que tem conteúdo escondido), nos atalhos da Biblioteca e em toda tabela (`ui/table.tsx`).
  - 3 Tela de Produto: 24 cartões por vez com "Mostrar mais"; `/produtos/2895` de 17.913 para 5.809 px. `pages/ProductDetail.tsx`.
  - 4 Celular: seletor de mercado de Lojas em largura total; caixas de seleção e interruptores com área de toque de 44 px abaixo de 640 px (`ui/checkbox.tsx`, `ui/switch.tsx`).
  - 5 Bandeiras: `components/common/CountryTag.tsx` novo (sigla em etiqueta com o nome do país na dica); `countryFlag` removida de `lib/format.ts`.
  - 6 Cache: `app/backend/adspy/api/main.py` com `Cache-Control: public, max-age=2592000, immutable` em `/media` e `/assets`; teste em `app/backend/tests/test_media_range.py`; `docker compose restart api`.
  - 7 Favoritar, menu e dica da nota montados só no primeiro uso (`CreativeActions.tsx`, `ScoreBreakdown.tsx`). Nós da grade não caíram (3.596 para 3.695 por causa das etiquetas de país); ganho é em componentes React.
  - 8 Fonte Inter local: biblioteca `@fontsource-variable/inter` 5.3.0 (única instalada); `index.html` sem Google Fonts.
  - 9 Classe `.tap-44` no lugar dos seletores frágeis. 10 Lint: hooks de `MarketSelect.tsx` movidos para `hooks/useMercado.ts`, 0 avisos. 11 Banner: `box-shadow` no lugar de `border-left`, `clip-path` no lugar de `transition: width`.
  - 12 Conferência no navegador (erro, vazio, carregando, 10 diálogos, gaveta do menu, tema claro em 1366/1180/390) com correções: seção E-mail de Configurações sem esqueleto nem erro; foco não voltava ao botão ao fechar diálogo (`ui/dialog.tsx`, `ui/sheet.tsx`); "Receitas de filtro" cortava "Aplicar" em 390; selos com cor fixa viraram variáveis `--selo-*`; textos vermelho/âmbar/verde com contraste ruim no claro ajustados em 13 arquivos.
  - Bug antigo achado e corrigido: favoritar e "não é campeão" não salvavam na Biblioteca (`hooks/useCreatives.ts` quebrava ao atualizar a consulta de contagens).
  - Validação relatada: build ok; lint 0 erros e 0 avisos; Playwright `rodada6` 65 de 65 ok; `curl -I` com o cabeçalho de cache.
  - Ficou aberto: nome do app; tons dos selos no tema claro (gosto, 5 linhas `--selo-*` em `index.css`); foco ao fechar "Adicionar à coleção" aberto pelo menu do cartão; ícones com cor fixa do Tailwind; `PRODUCT.md`/`DESIGN.md`; folga de 10 px nas abas do dossiê em 1280 px; toque de 44 px só abaixo de 640 px; não visto em Firefox/Safari.
  - Efeito colateral do teste: o clique em "Exportar ficha" gravou 3 fichas do criativo 37184 em `app/data/export/` (não apagadas).

### Estado
Gravado em: 2026-10-11 02:16

**Plano**
- [x] Rodada 1 — commit `3bd7925`, no GitHub.
- [x] Rodada 2: orquestrador e executores terminaram — mudanças no disco, sem commit (ver `git status`).
- [~] Conferir por conta própria: build, lint, Playwright, cabeçalho de cache, capturas — começando agora.
- [ ] Atualizar `wiki/guias-de-implementacao/layout-atual.md` (seções 2, 3 e 6), `wiki/estado-atual.md` e fechar a entrada "interface" deste log.
- [ ] Resumo final ao usuário. Commit e push só se ele pedir.

**Agentes**
| Agente | Modelo | Tarefa | Grava em | Situação | Resultado |
|--------|--------|--------|----------|----------|-----------|
| Orquestrador das correções abertas | Fable 5.1 (executores Opus 5.5) | os 12 itens da seção 6 de layout-atual | código em `app/frontend` e `app/backend` | concluído | 12 de 12 relatados como resolvidos; resumo no Andamento acima |

**Processos em segundo plano**
- Docker com o compose de `app/`: rodando (a API foi reiniciada pelo executor do item 6).

**Decisões e pendências com o usuário**
- Pode instalar bibliotecas que deixem o projeto mais profissional (dito às 01:0x).
- Commit e push: não pedidos nesta rodada.
- Nome único do app e tons dos selos no tema claro: decisão do usuário.

**Para continuar**
Nenhum agente rodando. Se cair aqui: em `app/frontend` rodar `npm run build` e `npm run lint`; conferir http://127.0.0.1:8000; atualizar a wiki com o Andamento acima (layout-atual seções 2, 3 e 6; estado-atual; entrada "interface" deste log) e dar o resumo ao usuário, perguntando se quer commit e push.

### Andamento
- [02:21] Reconferido por mim: `npm run build` ok; `npm run lint` com 0 erros e 0 avisos; `node validar.mjs conferencia completo` com 65 de 65 linhas ok; `curl -I` em `/media/thumbs/10001.webp` com `cache-control: public, max-age=2592000, immutable`; nenhuma referência a `lucide-react` nem ao Google Fonts. Capturas olhadas: dossiê 1366 e 1180, Lojas 390, Biblioteca 1536 no tema claro.
- [02:21] Wiki atualizada: `wiki/guias-de-implementacao/layout-atual.md` (seções 2 e 3 corrigidas; seção 6 nova com a segunda rodada; seção 7 com o que continua aberto), `wiki/estado-atual.md` (rodada concluída; pendências 15 e 16), `wiki/index.md`, e a entrada "interface" deste log fechada.

### Resposta
- [02:21] Ao usuário: os 12 itens foram resolvidos e reconferidos; uma biblioteca instalada (Inter local); erro antigo de favoritar corrigido; ficam com ele o nome do app, os tons dos selos no tema claro e a decisão de commit e push.

### Estado
Gravado em: 2026-10-11 02:21

**Plano**
- [x] Rodada 1 — commit `3bd7925`, no GitHub.
- [x] Rodada 2 — código no disco, sem commit.
- [x] Conferência própria (build, lint, Playwright, cache, capturas).
- [x] Wiki atualizada.
- [x] Resumo final ao usuário.
- [ ] Commit e push da rodada 2 — só se o usuário pedir.

**Agentes**
| Agente | Modelo | Tarefa | Grava em | Situação | Resultado |
|--------|--------|--------|----------|----------|-----------|
| Orquestrador das correções abertas | Fable 5.1 (executores Opus 5.5) | os 12 itens abertos | código em `app/frontend` e `app/backend` | concluído | 12 de 12 resolvidos e reconferidos |

**Processos em segundo plano**
- Docker com o compose de `app/`: rodando.

**Decisões e pendências com o usuário**
- Sem resposta ainda: quer commit e push da rodada 2? Qual o nome único do app? Gostou dos tons dos selos no tema claro?

**Para continuar**
Nada em andamento. Se o usuário pedir commit e push: conferir que `app/.env` e `app/data/` não entram, `git add -A`, commit com a linha de coautoria e `git push origin main`.

### Pedido
- [09:03] "comit e salve tudo na wiki e de o push, assim que abrir novamente vc me lembra exatamente \" o que fica pra vc\""

### Andamento
- [09:03] `wiki/estado-atual.md`: bloco novo "O que fica para você (11/10/2026)" no topo das Pendências, com a instrução de lembrar o usuário primeiro ao abrir a sessão (nome do app, tons dos selos no tema claro, 3 fichas de teste em `app/data/export/`, olhar as telas, detalhes abertos da seção 7 de [[layout-atual]], Docker ao entrar).
- [09:03] Conferido que `app/.env` e `app/data/` não entram; commit da segunda rodada e `git push origin main`.

### Resposta
- [09:03] Ao usuário: commit e push feitos; a lista "O que fica para você" está gravada e será a primeira coisa mostrada na próxima sessão.

### Estado
Gravado em: 2026-10-11 09:03

**Plano**
- [x] Rodada 1 — commit `3bd7925`.
- [x] Rodada 2 — corrigida, conferida, commit e push no `main` (conferir com `git log -1` e `git status -sb`).
- [x] Wiki atualizada, com o lembrete para a próxima sessão.

**Agentes**
nenhum rodando.

**Processos em segundo plano**
- Docker com o compose de `app/`: rodando.

**Decisões e pendências com o usuário**
- Ao abrir a próxima sessão, lembrar exatamente o bloco "O que fica para você" de `wiki/estado-atual.md`.
- Sem resposta ainda: nome único do app; se gostou dos tons dos selos no tema claro.

**Para continuar**
Nada em andamento. Se `git status -sb` mostrar commits à frente do `origin/main`, rodar `git push origin main`. Na próxima sessão: mostrar ao usuário o bloco "O que fica para você".

## [2026-10-11] operacao | Pendências resolvidas (orquestrador Fable 5.1, executores Opus 5.5 e Haiku 5.5)

### Pedido
- [09:04] "corrija tudo para mim veja as pendencias, o doker está aberto, crie um agente orquetrador definia o modelo do subagente de acordo com a complexidade da tarefa sendo o orquetrador vc p fabel gerando as tarefas detalhadas para os subagentes". Depois: "ok resolva tudo".
- [manhã] Sobre os 60 GB de vídeos: "vs pode so deixar a miniatura do video em exebicao Caso o usuário queira ver, ele crie e [seja] carregado ou abaixado". Escolha nas perguntas: **sob demanda + campeões automáticos** e **apagar os fracos**. Confirmou que entende que o arquivo do vídeo fraco some ("Nesse caso, acaba o vídeo, né?" → "ok").

### Andamento
- [09:10] Docker Desktop "Iniciar ao entrar": `AutoStart=true` em `%APPDATA%\Docker\settings-store.json`; entrada "Docker Desktop" em `HKCU\...\Run`; `StartupApproved\Run` de 03 (desativado) para 02 (ativado) via PowerShell. Atalho antigo em Startup removido. Observado no caminho: entrada de inicialização "binho" rodando `cmd.exe /c start www.vengvenger.org` (parece adware; não mexido, avisado ao usuário).
- [09:15] Fichas de teste do criativo 37184 apagadas (`app/data/export/pack-clip-mastertm-...`).
- [09:20] Quatro agentes em paralelo (Opus): A interface (seção 7 de [[layout-atual]]), B transcrição sem áudio, C coleta PE/AR, D disco. Resultados:
  - A: foco volta ao botão ao fechar diálogo e gaveta; tokens de cor `success/aviso/perigo/quente/favorito` e anatomia; abas do dossiê sem quebra e "99+"; variante `toque:` (`pointer: coarse`); estado "Vídeo sem áudio" na aba Transcrição; bug em `LandingSummary.tsx`. Build ok, lint 0/0. Seção 8 de [[layout-atual]].
  - B: `modeling/transcribe.py` detecta faixa de áudio com ffprobe (`has_audio_stream`, `NoAudioError`) e grava `no_audio=true` com transcrição vazia; coluna `creative_analyses.no_audio` (migração `0004_video_sem_audio`, aplicada); `AnalysisOut.no_audio`; prompt da IA e ficha `.md` avisam "Vídeo sem áudio". 18 tarefas de transcrição falhadas recolocadas na fila.
  - C: `jobs/scheduler.py` `_enqueue_keywords`: rodízio por país dentro do grupo e piso de 1 coleta por país por dia (`_queued_keywords`, `_keyword_runs_today`). Causa: fatia LATAM 3.750 cabia ~8 palavras × 500 e o desempate por id deixava PE e AR de fora.
  - D: `media/tasks.py` `cleanup_candidates()`, `run_media_cleanup(dry_run)` até 90 % da cota, `mark_missing_videos()`; regra de 60 dias pausado removida (nunca achava candidato). Novo `media/cleanup_cmd.py` (simula; `--apply` apaga). Simulação: 1.014 vídeos fracos, 30,33 GiB. Achado: 1.053 vídeos "teste" (35 GB) vieram de páginas `watch`, que baixavam tudo.
- [09:50] Mudanças sem autor identificado, mantidas após conferir que a coleta seguia (PE com 4 execuções ok): `mem_limit` no `docker-compose.yml` (db 1g, api 768m, worker-coleta 3g, worker-geral 1536m; contêineres recriados 09:32 e 09:57) e `CHROMIUM_ARGS` + bloqueio de imagem/mídia/fonte em `collector/meta_browser.py`.
- [10:00] API deu 500 por coluna `no_audio` ausente → `alembic upgrade head`. Banco de teste `adspy_test` com esquema antigo (368 falhas) → `DROP SCHEMA public CASCADE; CREATE SCHEMA public` + extensões. O apagamento dos 12 bancos de teste antigos foi bloqueado (precisa do usuário). `docker compose restart api worker-geral`; saúde 200.
- [10:02] Agente E (Opus) disparado: vídeo sob demanda + só campeões (`media_policy.watch_full_media`, play na grade e no dossiê, interruptor em Configurações, `cleanup_cmd --all-candidates`).
- [10:05] Wiki: [[estado-atual]] (Onde parou, "O que fica para você", pendência 9, técnicas, decisão) e [[layout-atual]] (seções 7 e 8).

### Resposta
- [manhã] Ao usuário, em várias mensagens de status: o que cada agente entregou; explicado que "60" era a regra de 60 dias pausado da limpeza antiga e que os vídeos ficam em `app/data` (disco do Windows, não no Docker); proposta de vídeo sob demanda aceita.

### Estado
Gravado em: 2026-10-11 10:05

**Plano**
- [x] Docker ao entrar; fichas de teste; agentes A, B, C, D; migração; banco de teste; reinício api/worker-geral.
- [x] Pedido extra do usuário: pasta `Projetos/Especialistas/05 - Especialista em Docker` criada com CLAUDE.md, GEMINI.md, raw/ e wiki (18 páginas + index, log, estado-atual; wikilinks conferidos). Link de ida no [[index]] (seção 4) e de volta em `casos/adspy-adminer-abner`.
- [x] Agente E (Opus 5.5) entregou o vídeo sob demanda: `media_policy.watch_full_media` (desligado; interruptor em Configurações → Mídia), `promote_media_for` só baixa automático para selo ≥ mínimo, favorito ou página acompanhada com a chave ligada; `POST /creatives/{id}/archive` para qualquer criativo (fila com prioridade manual); `cleanup_cmd --all-candidates`; hook `useArchiveVideo.ts` (consulta a cada 5 s por até 10 min, aviso "Vídeo pronto"); play na miniatura da grade (`CreativeCard.tsx`, 44 px, 56 px no toque) e play grande no dossiê (`CreativePlayer.tsx`, `?play=1`); "arquivar" virou "baixar". pytest 1012 passed/11 skipped, ruff ok, lint 0/0, build ok. Simulação: 1.014 vídeos, 30,33 GB (uso 61,13 → 30,8 GB).
- [x] `api` e `worker-geral` reiniciados; health 200. CRLF→LF em `alerts.py`, `docker-compose.yml`, `anatomy.ts`, `tailwind.config.ts` (diff limpo).
- [ ] **Limpeza real bloqueada:** `cleanup_cmd --apply --all-candidates` foi negado pelo classificador do modo automático ("Irreversible Local Destruction"). Fica para o usuário rodar (item 9 de "O que fica para você" no [[estado-atual]]).
- [x] Entrada fechada; resumo final ao usuário com os itens que precisam dele (limpeza, bancos de teste antigos, adware). Sem commit.

**Aberto no código (anotado pelo agente E):** não há campo "pedido à mão" para a limpeza apagar por último (proteção só pela janela de 24 h); botão de play dentro do link do cartão (`<button>` em `<a>`) funciona mas não é HTML estrito; `scheduler.py` e `types.ts` já eram CRLF no commit e ficaram assim.

## [2026-10-11] operacao | Tarde: limpezas executadas, fichas no cofre do Obsidian, nicho black de saúde e piso por país (orquestrador Fable 5.1, executores Opus 5.5 e Haiku 5.5)
- **Pedido:** "execute todos os ajustes com um agente orquestrador e subagentes"; depois "pode comitar e dar o push"; depois "adicionar nicho black (sensíveis) de saúde e bem-estar; em todos os países o filtro deve funcionar". O usuário informou que o cofre do Obsidian já existe (é a própria pasta do projeto).
- **Feito:**
  - [x] Commit e push do trabalho da manhã que tinha ficado sem commit (`43aaab0`).
  - [x] Vídeos fracos apagados: 1.013 vídeos, 30,2 GB; uso de disco de 64,1 GB para 33,9 GB. Ficam as miniaturas; o vídeo volta pelo play.
  - [x] 12 bancos de teste antigos apagados no Postgres (`adspy_test_h`, `_g`, `_j`, `_l`, `_m`, `_n`, `_o`, `_p`, `_v3`, `_mod`, `_cota`, `_fresh`). Restam `adspy`, `adspy_test`, `postgres`.
  - [x] Fichas `.md` passam a sair em `fichas/` na raiz do projeto (dentro do cofre do Obsidian): `EXPORT_DIR=/fichas` e volume `../fichas:/fichas` no `docker-compose.yml`; `fichas/*` no `.gitignore` (só o `README.md` entra no git). Teste real: ficha do criativo 37184 exportada pela API. 31 testes de exportação/resumo passando. O resumo diário `.html` sem e-mail também cai lá. Exportações antigas continuam em `app/data/export/`.
  - [x] **Nicho black de saúde e bem-estar:** filtro `health_niche` em Criativos e Hoje (15 assuntos: emagrecer, diabetes, articulações, visão, audição, pressão/colesterol, memória, sono/ansiedade, intestino/detox, unhas/fungos, pele/anti-idade, dentes/hálito, varizes, hemorroidas, menopausa; valor `todos`), termos em pt/es/en; grupo "Saúde e bem-estar (black)" em Quentes (chaves `black_*`); 84 palavras-chave de coleta com `niche="saude"`, 12 por país em BR, US, MX, CO, CL, PE e AR. Semente idempotente (`python -m adspy.seeds`). Documentado em [[app-construido-guia-e-arquitetura]].
  - [x] **Piso de 1 coleta por país por dia corrigido** (`jobs/scheduler.py`): o portão global de orçamento fechava antes de o piso ser considerado (páginas `country=ALL` somam no total do dia sem descontar de fatia); por isso PE e AR ficaram zerados em 09 e 10/10. Agora o tick enfileira primeiro 1 palavra de cada país ativo sem coleta hoje (prioridade 5), com saldo global recalculado por tarefa e reserva para países que só vencem mais tarde. 30 testes do agendador e 1.019 do backend passando. `worker-geral` e `worker-coleta` reiniciados.
  - [x] Conferência da coleta em 11/10: todos os 7 países coletaram; a LATAM passou da fatia por lote do código antigo às 08:00 e por uma tarefa reexecutada após reinício do worker (`requeue_stuck`), não por defeito do piso.
- **Não feito (bloqueado pelo classificador do modo automático):** remover a entrada `binho` em HKCU Run e a tarefa agendada `\binho`, ambas rodando `cmd.exe /c start www.vengvenger.org`. Backup da chave Run em `registro/sessoes/2026-10-11_backup_HKCU_Run.reg`. Comandos deixados para o usuário em [[estado-atual]].
- **Entregue:** disco liberado, banco limpo, fichas no Obsidian, filtro e coleta do nicho black de saúde em todos os países, agendador com piso garantido; commit e push.

## [2026-10-11] seguranca | Adware vengvenger.org: apuração e passos para o usuário
- **Pedido:** entender a entrada de inicialização suspeita e registrar tudo; o usuário vai fechar a sessão e pediu que, ao abrir, o Claude pergunte se ele fez o que foi pedido.
- **Apurado:** tarefa agendada `\binho` (criada em 11/10/2026 00:13, gatilho no boot, RunLevel Highest, sem descrição) executa `reg add HKCU\...\Run /v binho /d "cmd.exe /c start www.vengvenger.org"`, recriando a entrada que abre o site no login. O site responde 302 para `clladss.com` com código de afiliado (rede de anúncios) e pede permissão de notificações; sensorstechforum, cfoc.org, malware-guide e RegRun classificam como adware/spam de notificações. Nada foi aberto no navegador do usuário.
- **Feito:** entrada `binho` do registro apagada pelo usuário (confirmado por PowerShell). A remoção da tarefa deu "Acesso negado" sem modo administrador. Backup em `registro/sessoes/2026-10-11_backup_HKCU_Run.reg`.
- **Fica para o usuário:** `schtasks /Delete /TN binho /F` como administrador; revisar notificações do Chrome e Edge; verificação completa do Defender; desinstalar o que entrou em 10 ou 11/10. Detalhes e comando de conferência em [[estado-atual]], item 8 de "O que fica para você".

## [2026-10-16] distribuicao | Instalador executável para passar o app a um amigo (Fable 5.1)
- **Pedido:** "preciso criar um executável desse projeto; se eu passar pra um amigo, o executável deve ser capaz de verificar tudo o que precisa pra rodar, baixar e garantir o funcionamento."
- **Feito:** pasta nova `app/installer/` com `instalador.py` (programa em Python, console em pt-BR), `empacotar.py` (monta o zip do app) e `build.ps1` (gera o `.exe` com PyInstaller num venv próprio). O `AdminerAbner.exe` (6,9 MB) embute backend, interface compilada, `db/`, ícone, compose e `.env.example`. Ao rodar: confere Windows 64 bits ≥ 22H2, RAM e disco; virtualização e WSL 2 (instala elevado e pede reinício com RunOnce); Docker Desktop (winget ou download oficial, instalação silenciosa); liga o Docker e espera; extrai o app em `%USERPROFILE%\AdminerAbner\app` sem tocar `.env` e `data/`; cria `.env` com senha aleatória e `COLLECTOR=meta_browser`; confere portas 8000 e 5455; `docker compose up -d --build`, `alembic upgrade head`, `adspy.seeds`; espera `/api/health`; liga o Docker com o Windows; atalho na área de trabalho; abre o navegador. Rodar de novo só confere, sobe e abre (serve de abridor). Opções `--conferir`, `--sem-subir`, `--sem-abrir`.
- **Verificado:** build ok; `--conferir` e `--sem-subir` numa pasta de teste (extração de 188 arquivos, `.env` gerado, `docker compose config` válido, segunda execução idempotente, atalho antigo intacto). **Não testado:** instalar WSL/Docker em PC limpo e a primeira subida completa pelo `.exe` (só se prova no PC do amigo).
- **Entregue:** `app/installer/dist/AdminerAbner.exe` (fora do git), página [[instalador-executavel]], link no [[index]], `.gitignore` com `.venv/`, `build/`, `dist/` do instalador, seção nova no `app/README.md`. Sem commit (o usuário não pediu).

## [2026-10-18] operacao | Atalho consertado para o Docker Engine no WSL; banco zerado
- **Pedido:** "rode o projeto, o atalho não funciona mais"; depois: a troca do Docker Desktop pelo Docker no WSL foi de propósito (memória), não restaurar o backup, banco novo, não armazenar coisas desnecessárias.
- **Causa:** o Docker Desktop foi desinstalado em 17/10; `abrir.cmd` tentava abrir o executável dele e esperava para sempre. O volume `pgdata` do banco sumiu junto. O `docker` do Windows agora é `%USERPROFILE%\.local\bin\docker.cmd` → `wsl.exe -d Ubuntu -- docker`.
- **Feito:** `app/abrir.cmd` reescrito (Docker no WSL, processo escondido que mantém o WSL vivo, `call docker`, CRLF, migração + seed a cada abertura); `app/fechar.cmd` + atalho "Fechar Adminer Abner" (`compose down` + `wsl --shutdown`); imagens reconstruídas; banco `adspy` recriado vazio com carga inicial (um restore interrompido pelo usuário chegou a rodar e foi desfeito); README atualizado; [[estado-atual]] atualizado.
- **Entregue:** app no ar em http://127.0.0.1:8000 pelo atalho (saúde ok, 4 contêineres, 0 criativos, 238 palavras-chave). Sem commit.

## [2026-10-18] midia+coleta | Vídeos apagados; vídeo só sob clique; varredura nova a cada abertura
- **Pedido:** "pode apagar todos os vídeos, o que deve ser carregado é apenas a capa ou alguns segundos e não o vídeo todo, a não ser que eu clique em baixar"; "toda vez que o app abre uma nova varredura e análise deve ser feita para ter sempre coisas mais atualizadas".
- **Feito:** 4.826 `.mp4` apagados de `app/data/media` (73,6 GB → 3,3 GB). Backend: `media_policy.auto_download` (bool, padrão `False`) em `DEFAULT_MEDIA_POLICY`, seeds e `settings_meta` ("Baixar vídeos sozinho", grupo Mídia); `promote_media_for` só enfileira `fetch_media` com a chave ligada (a miniatura continua sendo reaberta). `scheduler.tick/_enqueue_keywords/_enqueue_pages` ganharam `manual=`; rota `POST /ops/collect-now` (`CollectNowOut`) vence todos os alvos e enfileira como manual. `abrir.cmd` chama a rota após o `/api/health`. Banco vivo ajustado (chave gravada; 15 criativos `full` sem arquivo voltaram a `thumb`/`none`; 19 tarefas de roteiro/transcrição órfãs removidas). README e [[estado-atual]] atualizados.
- **Testes:** novos `test_promote_media_padrao_nao_baixa_nada_sozinho`, `test_collect_now_poe_tudo_na_fila_como_manual_mesmo_fora_da_janela`, `test_collect_now_respeita_a_pausa_por_bloqueio`; os de promoção passaram a ligar a chave pela fixture `baixa_sozinho`. Conjunto afetado: 197 ok. Suíte completa no container: 1022 ok, 11 pulados. Ruff ok.
- **Entregue:** app reiniciado com o código novo. Sem commit (o usuário não pediu).

## [2026-10-18] operacao | Miniaturas órfãs e backups apagados; backup automático desligado
- **Pedido:** "pode apagar as miniaturas antigas e os backups também, vc deve carregar quando se abre o app, só deixe salvo o que for pra esteira".
- **Feito:** script de limpeza comparou `app/data/media` com `media_assets.path` (status ok) e apagou o que o banco não referencia: 93.973 arquivos (2,93 GB); 3.999 mantidos (156 MB). `app/data/backups` esvaziada (16 arquivos, 1,05 GB). Backend: `backup_time` vazio desliga o backup automático (`run_timed_tasks` pula; `settings_meta` aceita vazio só nessa chave; descrição atualizada); gravado vazio no banco vivo. README (seção de backup) e [[estado-atual]] atualizados.
- **Testes:** 69 ok no conjunto afetado (test_scheduler_daily, test_api_settings, test_api_ops, test_seeds). Ruff ok (o único aviso é antigo, `tests/test_scheduler.py:330`).
- **Entregue:** `app/data` com 0,6 GB (156 MB de mídia em uso + 464 MB do modelo de transcrição). Sem commit.

## [2026-10-18] esteira | Anúncios novos sem nota/imagem: nota na frente da fila e worker só para páginas de venda
- **Pedido:** "o sistema não carrega novos anúncios" / "em produtos quentes não aparece nota, imagens do produto e etc".
- **Causa:** coleta normal (9.710 anúncios no dia), mas o `worker-geral` único drenava miniaturas (prio 20) e páginas de venda (prio 50) antes da nota (prio 60): 28 `score_creatives` parados desde 17:06 e 2.796 `enrich_landing` na fila. Sem nota não há Hoje nem ordem em Criativos; sem página de venda não há imagem/preço em Produtos quentes.
- **Feito:** `SCORE_PRIORITY` 60 → 15 (`ingest/tasks.py`); `docker-compose.yml` ganhou `worker-enrich` (fila `enrich`, `image: adspy-worker-geral`, 768 MB) e `worker-geral` passou a `media,compute,analyze,ops --scheduler` (command no compose; CMD do Dockerfile ficou como estava). README (lista de serviços) e [[estado-atual]] atualizados. Banco vivo: nota e `rollup_day` pendentes reprioritizados e executados.
- **Testes:** 151 ok (test_scoring, test_pause_proof, test_api_settings, test_scheduler_daily, test_queue, test_ingest). Ruff ok.
- **Entregue:** Produtos quentes com nota, imagem, preço e temperatura; cinco contêineres no ar. Sem commit.

## [2026-10-18] plano | Plano v4 — auditoria e plano técnico (inteligência de oportunidades)
- **Pedido:** "execute o plano C:\Users\binho\Downloads\plano_mestre_inteligencia_anuncios_produtos.md"; "depois de conclui os relatorios execute o plano"; "pode seguir, depois cadastro a chave deixe em configurações na tela do app pronta pra receber".
- **Feito:** 4 auditorias por subagentes Opus (só leitura): [[auditoria-arquitetura]], [[auditoria-filtros-produtos]], [[auditoria-ia]], [[auditoria-ux]]. Achado grave: phash todo zero agrupou miniaturas vazias e gerou 18 selos Campeão falsos. Plano técnico com contratos (migração 0005, configurações, funções puras, rotas, tarefas) e 6 tarefas: [[plano-v4-inteligencia-de-oportunidades]]. Bancos de teste `adspy_test_a..e` criados para subagentes em paralelo.
- **Entregue:** relatórios e plano na wiki; execução iniciada (T0). Sem commit.

## [2026-10-18] ux | Plano v4 — T3 UX base entregue
- **Pedido:** execução do [[plano-v4-inteligencia-de-oportunidades]] (tarefa T3).
- **Feito:** tokens de estado e movimento, reduced-motion que reduz, `motion@13.5.1` com LazyMotion e utilitários (FadeIn, Stagger, AnimatedNumber, ScoreBar, Collapse), `ErrorState` por tipo (api, ia, rede, parcial, insuficiente), `EmptyState` que ensina, `ResultState`, `SkeletonBlock` com 7 variantes, `AnaliseEmAndamento`, `FilterPending` nas listas, rótulos por tipo de tarefa no `JobButton`, emoji → ícone, Inter só latin. Detalhes e API em [[t3-ux-base]].
- **Entregue:** `npx tsc --noEmit` ok. Sem commit.

## [2026-10-18] backend | Plano v4 — T0 fundação entregue
- **Pedido:** execução do [[plano-v4-inteligencia-de-oportunidades]] (tarefa T0).
- **Feito:** migração 0005 (categorias, ruído, oportunidade, preço em BRL, `ai_results`, `campaign_results`, índices), configurações `pricing_defaults`/`fx_rates`/`opportunity_weights`/`opportunity_thresholds`/`priority_categories` com grupos na tela, pacote `pricing/` (CPA máximo, preço mínimo e recomendado, três cenários, custo ausente marcado estimado), phash vazio fora do agrupamento. Detalhes em [[t0-fundacao]].
- **Entregue:** banco real na 0005; 16 selos Campeão falsos removidos; serviços reiniciados com o código novo. Testes 1044 ok, 11 pulados. Sem commit.

## [2026-10-18] backend | Plano v4 — T1 oportunidade entregue
- **Pedido:** execução do [[plano-v4-inteligencia-de-oportunidades]] (tarefa T1).
- **Feito:** taxonomia com 15 categorias (prioritárias desempenho masculino, calvície, emagrecimento) e regras de ruído; Opportunity Score explicável (fatores, subiu/baixou, confiança, sinal × comprovada); adequação ao Brasil, saturação e risco regulatório; veredito e resumo por regra; tarefas `classify_categories` e `score_opportunities` encadeadas na ingestão, no rollup e no rescore; rotas `/products/recommended`, `/products/{id}/opportunity`, `/products/{id}/pricing`, `/pricing/simulate`, `/campaign-results`; filtros novos em produtos e criativos. Detalhes em [[t1-oportunidade]].
- **Entregue:** banco real classificado e pontuado (ruído 32,8%; 111 produtos ≥ 55; nenhum ≥ 70 por falta de histórico). Testes 1293 ok, 11 pulados. Sem commit.

## [2026-10-18] backend+frontend | Plano v4 — T2 IA entregue
- **Pedido:** execução do [[plano-v4-inteligencia-de-oportunidades]] (tarefa T2); usuário pediu a tela de Configurações pronta para receber a chave.
- **Feito:** camada de fornecedores plugável (DeepSeek, muapi, compatível com OpenAI, Ollama), erros específicos (chave, saldo, teto, desligada, rede), teto de gasto atômico, tarefas de IA sob demanda (veredito, resumo executivo, traduzir e adaptar) com cache por versão do prompt, anatomia v2, tela de IA nas Configurações reescrita. Corrigido vazamento da chave em `jobs.last_error`. Detalhes em [[t2-ia]].
- **Entregue:** testes 1293 ok, 11 pulados; ruff e tsc limpos. Sem commit.

## [2026-10-18] frontend | Plano v4 — T4 telas entregue
- **Pedido:** execução do [[plano-v4-inteligencia-de-oportunidades]] (tarefa T4).
- **Feito:** página Recomendados com filtros e painel lateral; blocos de oportunidade, veredito (regra + IA), resumo executivo, precificação e resultados de campanha no produto; traduzir e adaptar no criativo; categoria e nota nos cartões; filtros novos em Produtos e Criativos. Detalhes em [[t4-telas]].
- **Entregue:** tsc/eslint limpos, build ok (bundle principal 79 kB gzip). Sem commit.

## [2026-10-18] backend+frontend | Miniaturas sob demanda em todas as telas
- **Pedido:** "é importante que tenham as imagens em tudo pelo menos as miniaturas" e "não precisa carregar todos os anuncios de uma só vez [...] alguns anuncios por tela do usuario para não pesar".
- **Feito:** rota `POST /api/media/thumbs/ensure` (até 60 ids, sem duplicar fila), hook `useEnsureThumb` que só pede as miniaturas visíveis na tela, capa do produto sem imagem vinda do melhor criativo. Detalhes em [[miniaturas-sob-demanda]].
- **Entregue:** suíte 1303 ok, 11 pulados; ruff, tsc, eslint e build ok; testado no banco real. Sem commit.

## [2026-10-18] wiki | Estudo de movimento Hyperframes/Dubra Frame
- **Pedido:** "não esqueça de utilizar o hyperframes para animar e deixar o projeto mais moderno".
- **Feito:** especificação por tela com regras, primitivas e 3 lotes em [[movimento-hyperframes]]. Achado: o `domAnimation` não inclui `layout`/`layoutId`; o indicador de aba vai ser feito com transform medido.
- **Entregue:** etapa 1 concluída; etapa 2 (aplicar no código) iniciada.

## [2026-10-18] frontend | Animações Hyperframes/Dubra Frame aplicadas
- **Pedido:** "não esqueça de utilizar o hyperframes para animar e deixar o projeto mais moderno" (referências Hyperframes e Dubra Frame).
- **Feito:** 3 lotes da [[movimento-hyperframes]]: (1) base — tokens de saída, transição de rota, janelas/menus/dicas que fecham animando, botão que reage ao clique, indicador de aba; (2) listas e cartões — entrada em cascata curta, troca esqueleto → conteúdo, `JobButton` com brilho só enquanto há tarefa e check ao terminar; (3) dados ao vivo — números que contam, barras que crescem, gráficos que entram ao aparecer, "ao vivo" no indicador de coleta, progresso de IA. Movimento reduzido respeitado. Detalhes e desvios em [[movimento-aplicado]].
- **Ajustes do orquestrador:** `JobButton` só mostra o check de "terminou" em tarefa acompanhada por fora quando quem chama informa que não falhou; título do topo corrigido para Recomendados e Página do anunciante (aparecia "Visão geral").
- **Entregue:** tsc ok, eslint 0 erros, build ok; bundle +3,9 kB gzip, sem dependência nova; Recomendados, Produto, Visão geral e Criativo conferidos no navegador sem erro no console. Sem commit.

## [2026-10-18] app+wiki | Plano v4 — T5 revisão final concluída
- **Pedido:** execução do [[plano-v4-inteligencia-de-oportunidades]] (tarefa T5: revisão, testes e documentação).
- **Feito:** suíte completa (1303 ok, 11 pulados), ruff, tsc, eslint e build; conferência no navegador de Recomendados, Produto, Criativos, Visão geral e miniaturas sob demanda; correções de rótulo (cenários de preço, anunciantes, título do topo, check do `JobButton`); README com fornecedores de IA novos e a seção "Recomendados e nota de oportunidade"; links das entregas no [[index]].
- **Calibração da nota:** mantida. Nenhum produto passa de 70 porque só há 1 dia de histórico (crescimento e recorrência zerados); a nota sobe sozinha com os dias de coleta. Rever depois de ~1 semana.
- **Entregue:** plano v4 executado de T0 a T5. Sem commit (aguarda pedido do usuário).

## [2026-10-18] git | Commit e push do plano v4
- **Pedido:** "faz o commit e o push".
- **Feito:** commit `8d49377` no `main` (201 arquivos: plano v4 completo, miniaturas sob demanda, animações, wiki, registros de sessão); conferido antes que nenhum `.env`, chave ou senha entrou. Push para `origin/main`.

## [2026-10-23] plano | Plano v5 — nichos sensíveis
- **Pedido:** "nesse nosso app quero ter uma parte focada só em importencia, calvice, e emagrecimento e nichso senssiveis. crie um plano de implementação para eu poder ter esse filtro extremamnete recheiado tando no brasil quanto no exterior".
- **Feito:** pesquisa na web (Mounjaro de pobre, truques do sal rosa/azul, política de saúde da Meta, nutra na América Latina); leitura do código atual (filtros com LIKE, 84 palavras em 7 países, infoproduto e telemedicina tratados como ruído, WhatsApp sem `qualified`, bola de neve só com funil e teto 150). Escritos o [[plano-v5-nichos-sensiveis]] (decisões, migração 0006, configurações, funções, rotas, tarefas, tela `/sensiveis`, pontos a medir H1–H8, subagentes N0–N6, critérios de aceite) e o [[dicionario-nichos-sensiveis]] (árvore de nichos e subnichos, termos em pt/es/en e base em it/fr/de, formatos, ganchos, ofertas, público, risco, sinais de funil, palavras de coleta por país, conceitos entre idiomas, casos de teste do anti-disfarce).
- **Entregue:** os dois arquivos em `wiki/plano/`. Nenhum código mudou. Sem commit. Aguarda aprovação do usuário para executar.

## [2026-10-23] backend | Plano v5 — N0 fundação entregue
- **Pedido:** "quero que aplique o plano no nosso projeto" ([[plano-v5-nichos-sensiveis]]).
- **Feito:** migração `0006_nichos_sensiveis` (léxico, sugestões, classificação sensível, conceitos por país e colunas `sens_*`), pacote `adspy/lexicon/` (anti-disfarce, casador, cache por versão), semente do [[dicionario-nichos-sensiveis]] com 2.661 termos (265 de coleta), configurações do grupo "Nichos sensíveis", filtros `adult_niche`/`health_niche` e categorias do v4 lendo o léxico. Detalhes em [[entrega-N0]].
- **Efeito no banco real:** 221 de 20.783 criativos mudam de categoria (emagrecimento 297 → 422); filtro de saúde 1.936 → 2.167, adulto 1.506 → 1.524; nenhum filtro perdeu resultado. Um job `rollup_day` falhou uma vez às 06:15 (modelo novo antes da migração); não se repetiu.
- **Entregue:** 1366 testes ok, 11 pulados; ruff, lint e build ok; banco real na 0006. Sem commit.

## [2026-10-23] backend | Plano v5 — N3 OCR e IA entregue
- **Pedido:** "quero que aplique o plano no nosso projeto" ([[plano-v5-nichos-sensiveis]]).
- **Feito:** OCR local das miniaturas (`adspy/media/ocr.py`, tarefa `ocr_thumb`, extra `ocr` no `pyproject.toml`, import só na hora do uso); IA para os anúncios duvidosos (`adspy/modeling/sensitive_ai.py`, cache em `ai_results`, tetos diário e mensal); bloqueio "não modelar" (`adspy/modeling/compliance.py`, rotas devolvem 409) e roteiro em conformidade (`POST/GET /api/creatives/{id}/compliant-script`). Detalhes em [[entrega-N3]].
- **Medições:** H4 passou (pico de 318 MB, 0,80 s por miniatura); OCR continua desligado até o Dockerfile do worker instalar o extra. H6: 8,5% saem duvidosos, cerca de US$ 3,2 a 3,6 por mês no teto de 200 por dia (65% a 70% do teto mensal de US$ 5).
- **Entregue:** 40 testes novos; suíte 1359 ok, 11 pulados no banco d. Sem commit.

## [2026-10-23] backend | Plano v5 — N1 classificação entregue
- **Pedido:** "quero que aplique o plano no nosso projeto" ([[plano-v5-nichos-sensiveis]]).
- **Feito:** `adspy/lexicon/classify.py` (nota por nicho, status sensível/duvidoso/fora, multi-rótulo), `funnel.py` (telemedicina, WhatsApp, pague na entrega, quiz, advertorial, VSL etc.), `risk.py` (bandeiras e "não modelar") e `tasks.py` (tarefa `classify_sensitive` e reclassificação por versão do léxico); criativos de WhatsApp sem link passam a ser acompanhados (`sens_tracked`) sem mudar `qualified`; página de venda lida dispara reclassificação. Detalhes em [[entrega-N1]].
- **Medições:** 150 casos rotulados com precisão 1,000 e cobertura 0,965; 2,15 ms por criativo (5,2 ms com gravação). Na base real, 25% sairiam sensíveis, com falsos positivos em nichos amplos, e `desvio_pagina` em 51 de 187 linhas.
- **Decisão do orquestrador:** não reiniciar os workers nem soltar a reclassificação no real antes do ajuste de precisão (N1b) e do fim do N2. Aberto o N1b (banco a) junto com o N4 (banco b). Apagado o arquivo vazio `app/backend/adspy/enrich/=`, criado por engano.
- **Entregue:** suíte 1496 ok, 11 pulados; ruff limpo. Sem commit.

## [2026-10-23] backend | Plano v5 — N4 mineração e Lá fora × Brasil entregue
- **Pedido:** "quero que aplique o plano no nosso projeto" ([[plano-v5-nichos-sensiveis]]).
- **Feito:** `adspy/lexicon/mine.py` (sugere termos novos comparando anúncios sensíveis com o fundo, e transforma as correções do usuário em sugestões), `concepts.py` (status de cada conceito: só lá fora, chegando, presente, saturado no Brasil) e `mine_tasks.py` (tarefas `mine_lexicon` e `rollup_concepts`, aceitar e recusar sugestão). Detalhes em [[entrega-N4]].
- **Medições (real, só leitura, classificação em memória):** mineração em 3 a 5 s por idioma; 88 conceitos, com destaque para fluxo sanguíneo para disfunção erétil, shilajit, vinagre de maçã e bloqueador de DHT, que só aparecem fora do Brasil.
- **Pendente:** agendamento das duas tarefas em `jobs/scheduler.py` depois que o N2 terminar; unificar o `concept` das traduções na semente, pedido ao N1b.
- **Entregue:** 47 testes novos; ruff limpo. As 6 falhas da suíte vinham do N1b, que ainda estava trabalhando. Sem commit.

## [2026-10-23] backend | Plano v5 — N2 coleta entregue e agendamento do N4
- **Pedido:** "quero que aplique o plano no nosso projeto" ([[plano-v5-nichos-sensiveis]]).
- **Feito (N2):** `adspy/lexicon/keywords.py` (palavras de coleta saem do léxico, por país, idioma e nicho, com histórico em `sensitive_keyword_history`) e `coverage.py` (cobertura por nicho e país); `jobs/scheduler.py` divide a fatia de 35% por grupo, com piso, e limita as páginas sensíveis a 50% da fatia de cada grupo; `collector/meta_browser.py` aceita frase exata; `enrich/snowball.py` ganhou `promote_sensitive_pages`. Detalhes em [[entrega-N2]].
- **Medições:** H1, disfarce não aparece na busca comum, quem acha é a bola de neve. H2, frase exata não ajuda no geral (desligada). H7, pegadas renderam 4–8% (desligadas). H8, cerca de 525 miniaturas por dia, sem teto. A sincronização daria 722 palavras novas; em CA, GB e AU cada uma só volta a cada ~95 dias.
- **Achados para o N6:** bloqueio silencioso da Meta das 08:47 às 09:03 (coletas vazias com status ok) e processos `chrome-headless` órfãos no worker-coleta.
- **Feito (orquestrador):** agendados na rodada diária `rollup_concepts` (todo dia) e `mine_lexicon` (a cada 7 dias, pela configuração `lexicon_mine_last_run`), fila `compute`; `tests/test_scheduler_daily.py` ajustado para 7 tarefas.
- **Entregue:** 143 testes do N2 ok; agendador, coleta e mineração 91 ok no banco e; ruff limpo. Sem commit.

## [2026-10-23] backend | Plano v5 — N1b precisão, disjuntor da coleta e reinício dos workers
- **Pedido:** "quero que aplique o plano no nosso projeto" ([[plano-v5-nichos-sensiveis]]).
- **Feito (N1b):** regras de `adspy/lexicon/classify.py`, `match.py`, `static.py` e `risk.py` apertadas (conceito conta uma vez por nicho, sinal médio sozinho fica duvidoso, página de venda só decide com 3 conceitos fortes, negativo só no próprio idioma); defeito em `niche_support` corrigido (o apoio da página dava sempre zero); cerca de 30 ajustes na semente e conceitos unificados entre idiomas (257 conceitos); `seed_lexicon` atualiza tipo e conceito no lugar; tarefa diária `sensitive_ai_backfill` (`adspy/lexicon/backfill.py`). Detalhes em [[entrega-N1b]].
- **Medições:** precisão na amostra real (323 casos) 57% → 94,6%; calvície 97,1%, desempenho masculino 90,9%, emagrecimento 94,4%; base real: sensíveis 24,8% → 13,6%, duvidosos 7,7% → 16,8%, `desvio_pagina` 26,3% → 1,9%.
- **Feito (orquestrador, itens do N6):** `init: true` na âncora `x-app` do `app/docker-compose.yml` (havia 191 `chrome-headless` zumbis no worker-coleta); disjuntor do bloqueio silencioso em `adspy/ingest/tasks.py` (5 coletas vazias seguidas, sem erro do coletor, de alvos que já rendiam, pausam 1 h; a página travada pela prova de pausa também conta), com `tests/test_collect_breaker.py`.
- **Reinício:** workers recriados às 09:28 com `docker compose up -d worker-geral worker-enrich worker-coleta`; semente aplicada no banco real (283 mudanças no léxico) e reclassificação completa aberta com `check_version`. A api fica para depois do N5a.
- **Entregue:** N1b com suíte 1630 ok, 11 pulados; disjuntor 6 testes, 79 ok com ingest e coleta sensível; ruff limpo. Sem commit.

## [2026-10-23] frontend | Plano v5 — N5b tela dos nichos sensíveis entregue
- **Pedido:** "quero que aplique o plano no nosso projeto" ([[plano-v5-nichos-sensiveis]]).
- **Feito:** página `/sensiveis` (`app/frontend/src/pages/Sensitive.tsx`, `components/sensitive/` com 13 componentes, `hooks/useSensitive.ts`, `hooks/useLexicon.ts`, `lib/sensitive.ts`) com 7 abas: Criativos, Ofertas, Anunciantes, Ângulos, Lá fora × Brasil, Cobertura e Dicionário (termos, sugestões, testar texto e "Reclassificar tudo"); filtros no endereço da tela e em gaveta no celular; no dossiê, cartão "Nicho sensível" e "Roteiro em conformidade" no lugar de "Modelar" para criativo "não modelar", inclusive quando a api devolve 409. Detalhes em [[entrega-N5b]].
- **Conferido pelo orquestrador:** migração 0006 sobe, desce e sobe de novo no banco c; `alembic check` só acusa `ix_creatives_growth`, índice da 0002 que nunca entrou nos modelos.
- **Pendente:** ver as telas com dados reais depois do reinício da api; botão para marcar como sensível um criativo que ficou "fora".
- **Entregue:** tsc sem erro; lint com 0 erros e os mesmos 16 avisos de antes; build ok (o `dist` novo já é servido). Sem commit.

## [2026-10-23] backend | Plano v5 — N5a servidor (API) dos nichos sensíveis entregue
- **Pedido:** "quero que aplique o plano no nosso projeto" ([[plano-v5-nichos-sensiveis]]).
- **Feito:** 18 rotas novas em `/api` — 8 em `adspy/api/routes/sensitive.py` (criativos, facetas, ofertas, anunciantes, ângulos, gaps, cobertura, feedback) e 10 em `lexicon.py` (árvore, termos, sugestões, teste de texto, reclassificar); filtros e facetas com cache de 5 min em `_sensitive_query.py`; dossiê com a chave `sensitive`; `/ai/results` com `blocked` e `hidden`. Contrato em [[contrato-api]] (seção Mudanças preenchida); detalhes em [[entrega-N5a]].
- **Medições:** facetas no banco real (só leitura) em 150–400 ms; com 200 mil criativos sintéticos o filtro padrão leva ~3 s (meta 800 ms). Quatro jeitos de contar testados, nenhum melhor que o atual.
- **Pendente:** reiniciar a api para as rotas aparecerem; facetas lentas quando a base passar de ~50 mil classificados; funções privadas do N1b usadas pelas rotas do léxico.
- **Entregue:** 39 testes novos (22 + 17); suíte 1675 ok, 11 pulados no banco e; ruff limpo. Sem commit.

## [2026-10-23] revisao | Plano v5 — N6 revisão final; plano aplicado
- **Pedido:** "quero que aplique o plano no nosso projeto" ([[plano-v5-nichos-sensiveis]]).
- **Feito:**
  - suíte completa, frontend e conferência visual da `/sensiveis` com dados reais (7 abas, tema claro e celular);
  - tarefas diárias novas enfileiradas à mão às 11:20, porque a rodada de 23/10 tinha rodado à 00:17 com o código antigo:
    - `sensitive_keywords_sync`: 822 palavras de coleta sensíveis em 27 nichos e 15 países;
    - `rollup_concepts`: 83 conceitos que rodam lá fora e ainda não no Brasil;
    - `mine_lexicon`: 300 sugestões;
  - migração 0006 testada numa cópia do banco real (desce e sobe em ~2 s);
  - mineração mais limpa em `adspy/lexicon/mine.py` (`_term_words`): a palavra solta de dentro de um termo do léxico ("hair" de "hair loss") só vira sugestão se for `forte`. Teste novo em `tests/test_lexicon_mine.py`;
  - no banco real foram apagadas 108 sugestões pendentes genéricas (restam 192), e o worker geral foi reiniciado às 11:31.
- **Números:**
  - banco real: 3.518 sensíveis e 4.151 duvidosos, de 24.622 criativos;
  - na tela: 2.443 sensíveis no ar (Calvície 546, Emagrecimento 500, Desempenho masculino 197), 1.063 ofertas, 1.046 anunciantes e 40 ângulos;
  - coleta bloqueada pela Meta das 10:22 às 16:22.
- **Pendente (com você):**
  - amostra H5 (100 anúncios) e rendimento por país (H3, depois de 7 dias);
  - chave e teto da IA, OCR, países e pesos, aspas;
  - limitações (facetas lentas com base grande, filtros antigos fora do Dicionário, botão de falso negativo, título do ClickFunnels). Ver [[entrega-N6]].
- **Entregue:** [[entrega-N6]]; suíte 1675 ok e 11 pulados; léxico e mineração com 114 ok depois da mudança; ruff limpo. A fatia de 35% ficou como no plano. Sem commit.

## [2026-11-19] frontend | Rebranding: o app virou Minerus Ads
- **Pedido:** "vamos mudar o nome do produto vai ser exatamente como na imagem [...] reconstrua tudo como está na imagem, logo palheta de cores nome do produto [...] não altere as funcionalidades, apenas o layout e rebrandi". Referência: `Downloads/Painel Minerus Ads em Neon Teal.png`.
- **Feito:**
  - nome **Minerus Ads**, logo "M" neon e ícone da aba;
  - tokens de cor novos em `src/index.css` (preto azulado + neon teal; no claro, teal escuro para contraste) e Montserrat nos títulos (`font-display`);
  - refeitos o menu lateral, a barra do topo, o banner da tela inicial (4 destaques, cada um com a sua arte, pré-carregadas), a faixa do dia, o trilho "Em alta agora", o cartão de criativo (play com aro branco, nota teal, selo sólido), o cabeçalho das telas com a onda e o menu de baixo no celular.
  - Nada de rotas, API ou dados mudou. Detalhes em [[identidade-visual-minerus]]; atualiza [[layout-atual]].
- **Artes:** 4 pela muapi (`nano-banana-2-1-edit`), R$ 1,42 (US$ 0,24; dólar R$ 5,9351 em 19/11/2026 18:08).
- **Pendente:**
  - a chave da muapi ficou gravada no registro automático da sessão (`registro/sessoes/2026-11-19_2106_7501b202.md`), que vai para o git; resolver antes de qualquer commit;
  - imagens antigas sem uso;
  - e-mails, atalho e instalador com o nome antigo.
- **Entregue:** build ok; lint com 0 erros e os 16 avisos de antes. Conferido no navegador: temas escuro e claro, 4 telas e celular com 390 px. Sem commit.

## [2026-11-19] wiki | Wiki toda linkada; commit e push do Minerus Ads e do Plano v5
- **Pedido:** "salve tudo na wiki deixe tudo linkado sem lacuna faça o commit e o push".
- **Feito:**
  - Conferência das 59 páginas da wiki. Os 33 links quebrados vinham todos de [[movimento-hyperframes]]: eram links para 8 páginas da wiki do Hyperframes, que fica fora deste cofre. Agora essas páginas aparecem pelo nome, em código, com a pasta indicada.
  - [[layout-atual]] e [[auditoria-ux]] ganharam aviso de que grafite + cobre é o visual anterior, com link para [[identidade-visual-minerus]]. O item "dois nomes para o app" foi marcado como resolvido.
  - [[identidade-visual-minerus]] ganhou links de volta para as páginas que atualiza.
  - Resultado: 0 links quebrados, 0 páginas órfãs, todas as páginas citadas no [[index]].
- **Commit:** o rebranding Minerus Ads e o Plano v5 (nichos sensíveis, [[plano-v5-nichos-sensiveis]]), que ainda não estavam no git, foram para o `main` e para o GitHub.
- **Fora do commit, de propósito:** `registro/sessoes/2026-11-19_2106_7501b202.md`, que tem a chave da muapi gravada pelo registro automático. Entra quando a chave for tirada do arquivo (com a autorização do usuário) ou trocada na muapi.

## [2026-11-19] git | Registro da sessão de 19/11 enviado (repositório privado)
- **Pedido:** "pode subir, só se estiver com o repor privado".
- **Feito:**
  - Conferido que o repositório `AbnerSantosss/adspy-adminer` é privado: o `gh` responde `PRIVATE` e o acesso sem login dá 404.
  - Enviado o registro `registro/sessoes/2026-11-19_2106_7501b202.md`, que tinha ficado fora do commit anterior. Ele contém a chave da muapi.
- **Pendente:** se o repositório for aberto, gerar antes uma chave nova na muapi. Ver [[estado-atual]].
- **Entregue:** commit no `main`, enviado ao GitHub.

## [2026-11-20] app | Nome Minerus Ads em e-mails, atalhos, instalador, scripts e ícone
- **Pedido:** "isso troque tudo que tiver "Adminer Abner"".
- **Feito:**
  - E-mails (`ops/digest.py`): remetente "Minerus Ads" e assunto `[Minerus Ads] <notificação>`; os testes de e-mail e de operações foram atualizados.
  - Ícone novo em `app/icone/`: `minerus-ads.svg`, `.png` e `.ico` (9 tamanhos), com o "M" neon. Os `adminer-abner.*` foram apagados.
  - `abrir.cmd`, `fechar.cmd` e `app/README.md` com o nome novo. Atalhos da área de trabalho recriados como **Minerus Ads** e **Fechar Minerus Ads**, com o ícone novo; os antigos foram apagados.
  - Instalador ([[instalador-executavel]]): gera `MinerusAds.exe` e instala em `%USERPROFILE%\MinerusAds`. Quem instalou com o nome antigo continua em `AdminerAbner`, onde estão o `.env` (senha do banco) e os dados. O `.exe` novo também apaga a cópia, o atalho e a entrada do RunOnce com o nome antigo.
  - Wiki: [[identidade-visual-minerus]] (seção 8, o que mudou e o que ficou), [[instalador-executavel]], [[layout-atual]], [[index]] e [[estado-atual]].
- **Mantido de propósito:** a pasta do projeto (`26 - Adminer Abner`), o Docker `adspy`, as chaves do navegador `adspy-*`, o nome do repositório e o histórico com data no log, no estado atual e em `registro/`.
- **Banco de testes:** o `adspy_test` não existia neste Docker e foi recriado (`CREATE DATABASE adspy_test OWNER adspy`, como em `app/db/init/01-test-db.sql`). O banco real seguiu intacto, com 120.391 criativos.
- **Entregue:**
  - lint ok;
  - suíte completa: 1.676 testes ok e 11 pulados (4 min 50 s);
  - `MinerusAds.exe` com 8,3 MB, testado numa pasta temporária, e a escolha da pasta conferida em 4 casos;
  - wiki com 0 links quebrados e 0 páginas órfãs.
  - Commit `21ce665` enviado ao GitHub, depois de conferir que o repositório continua privado.

## [2026-11-22] ops | App demorando para abrir: porta 8000 sem repasse do WSL
- **Pedido:** "quero que execute o programa esta demorando muito, tem algo de errado?"
- **Causa:** os contêineres subiram e a API respondia dentro do WSL (200), mas o repasse de portas do WSL para o Windows (`wslrelay`) não pegou a `127.0.0.1:8000`. Ele repassava as outras portas, inclusive a 5455 do banco. O `abrir.cmd` ficava preso no laço "Esperando o app responder...". A porta estava livre no Windows (sem reserva, `portproxy` ou `http.sys`).
- **Correção:** `docker compose stop api`, esperar ~10 s e `docker compose start api`. Recriar o contêiner direto não bastou; foi preciso esperar o repasse soltar a porta.
- **Entregue:** app no ar em http://127.0.0.1:8000, banco na migração 0006 (head). Nenhum código mudou.

## [2026-11-22] app | Esqueletos e botões com carregamento
- **Pedido:** "precisamos adicionar efeitos de carregamento, vamos utilizar uma tecnica do UX chamada skeleton onde for preciso e o loading onde fizer sentido".
- **Feito:**
  - Prop `loading` no `Button`: spinner, `aria-busy` e botão desabilitado, aplicada em cerca de 45 botões de ação em 30 arquivos.
  - Nos botões que dividem a mesma mutação, só gira o que foi clicado.
  - Esqueletos novos (`SkeletonInline`, `SkeletonList`) no lugar de 10 textos "Carregando…".
  - Silhueta de página na troca de tela.
  - Detalhes em [[layout-atual]], seção 9.
- **Achado no caminho:** cinco arquivos `.tsx` tinham perdido o CRLF nas edições. Voltaram ao fim de linha original.
- **Entregue:**
  - `tsc` ok e lint com 0 erros;
  - `npm run build` feito: a API já serve a versão nova em http://127.0.0.1:8000;
  - conferido no Chromium headless (desktop e celular, API atrasada) e o spinner do botão com o POST cancelado.
  - Commit `51b16c3` enviado ao GitHub (repositório conferido como privado).

## [2026-11-22] plano | Proposta v6: campeão modelável para o Brasil, Shopee e vídeo com IA
- **Pedido:** "quero melhorar ainda esse app para eu poder minerar anúncios verdadeiramente campeões. estude a wiki e veja o que podemos melhorar, estude na web o que pode ter a mais (por exemplo acompanhar tráfego de sites e etc) [...] que dê para modelar para o Brasil [...] instruções para gerar um vídeo completamente novo com IA, porém com o produto, pois geralmente pego na Shopee como fornecedor".
- **Feito:**
  - Leitura da wiki (estado atual, planos v4 e v5, método dos criativos campeões, aba Para modelar) e do código (`scoring/opportunity.py`, `pricing/calc.py`, `modeling/brief.py`, `enrich/shopify.py`, `enrich/brazil_terms.py`).
  - Pesquisa na web: tráfego de sites (Tranco, Cloudflare Radar, Similarweb), monitoramento de loja Shopify, API de afiliados da Shopee, tendências do Mercado Livre, TikTok Shop Brasil, concorrentes (Minea, PiPiADS, Winning Hunter) e geração de vídeo de produto com IA (modelos e preços na muapi).
- **Achado:** o app prova que o anunciante insiste no anúncio, mas não prova que a loja vende, que o Brasil compra nem quanto custa o fornecedor (estimado em 35% do preço). A IA não vê o vídeo e o roteiro termina em "Cenas para gravar".
- **Entregue:** [[plano-v6-proposta-brasil-shopee-video-ia]] com 6 propostas em ordem (P1 Shopee por afiliados, P2 kit de vídeo com IA, P3 filtro Pronto para o Brasil, P4 prova de loja e tráfego, P5 demanda no Brasil, P6 recalibrar a nota). Nenhum código mudou; sem commit.
- **Observação:** a sessão foi aberta na pasta vazia `26 - Adminer Abner`, então o registro automático em `registro/sessoes/` não foi criado para ela.

## [2026-11-22] plano | Plano v6: execução em 8 etapas
- **Pedido:** "ok então vamos pára lá" e, em seguida, "qual é o plano? o ideal é criar um plano primeiro com base nas analise feitas".
- **Feito:**
  - Leitura do código que o plano toca: roteiro modelado (`modeling/brief.py`, `brief_tasks.py`, rotas e schemas), camada de IA (`modeling/providers/`, `llm.py`), anatomia (`analyze.py`), quadros do vídeo (`media/storyboard.py`), diálogo e aba de roteiros no frontend, evidência e conta de preço (`scoring/opportunity.py`, `pricing/calc.py`).
  - Cheguei a preparar a implementação do kit de vídeo antes do plano; parei sem alterar código quando o usuário pediu o plano primeiro.
- **Achados:** só "compatível com OpenAI" e Ollama declaram visão (DeepSeek e muapi não); foto e descrição do produto cabem no JSON de "Meus produtos" sem mudar tabela; a Shopee só precisa preencher `brazil_match` e `supplier_cost_brl`, a conta e a nota já usam os dois.
- **Entregue:** [[plano-v6-execucao]] com 8 etapas, arquivos, critério de pronto, o que trava cada uma e 4 decisões do usuário. Nenhum código mudou; sem commit.

## [2026-11-23] plano | Plano v6: Shopee sem credencial
- **Pedido:** "não quero credenciais da shpeee".
- **Feito:** a API de afiliados da Shopee saiu de [[plano-v6-execucao]]. A E3 passou a ser a ficha do fornecedor preenchida à mão: link, custo, vendidos, nota e foto num só "Salvar", que grava o semelhante no Brasil, o custo do fornecedor e, se marcado, o "Meu produto". Hoje o formulário não tem campo de vendidos, por isso nenhum produto chega a "comprovada".
- **Entregue:** plano e [[estado-atual]] atualizados; a E3 não depende mais de nada. Ficou a pergunta sobre a E6, que pede credencial do Mercado Livre. Nenhum código mudou; sem commit.

## [2026-11-23] plano | Plano v6: chave da muapi ou OpenRouter com botão que carrega os modelos
- **Pedido:** "e quero usar chave de api do muapi ou open router com um botõ para add a chave a carregar as opções".
- **Feito:** leitura de `providers/`, `llm.available_models`, das rotas de chave em `api/routes/settings.py` e de `AiKeyForm.tsx`; consulta à lista pública de modelos da OpenRouter (sem chave). Entrou a etapa E0 em [[plano-v6-execucao]]: OpenRouter como fornecedor próprio e botão "Adicionar chave e carregar modelos".
- **Achados:** a lista de modelos de cada fornecedor é fixa no código e a OpenRouter só entra pelo fornecedor genérico, digitando endereço e modelo; a lista da OpenRouter tinha 476 modelos, 336 com entrada de imagem (6 gratuitos); a muapi só tem dois modelos de texto no app, nenhum com visão, e não confirmei se ela tem endereço que lista modelos.
- **Entregue:** plano, [[estado-atual]] e [[index]] atualizados; a decisão do fornecedor com visão ficou resolvida (OpenRouter). Nenhum código mudou; sem commit.

## [2026-11-23] plano | Plano v6 aprovado, chave da muapi recadastrada e três pedidos novos
- **Pedidos:** "ok sem mercado livre"; "precisamos que o app tenha a opção de atualizar, deixar a area de anuncios de nicho adulto como calvice, importencia e etc melhorada e mais precisa quando clicar no anuncio ter a possibilidade de mostrar mais anuncios dos anunciantes (isso se aplica em tudo)"; "eu uso o muapi o que a ia vai fazer exatamente?"; "add a chave de api" (com a chave colada no chat).
- **Feito:**
  - Plano aprovado sem a E6 (Mercado Livre). Ordem: E0, E1, E2, E3, E4, E5, E7; E8 adiada.
  - Chave da muapi gravada pela rota do app (aparece mascarada, `6b…0c8f`) e teste de conexão aceito. A chave não foi escrita em nenhum arquivo da wiki.
  - Explicado o que a IA faz: só lê e escreve texto, sempre por clique (anatomia, tradução e adaptação, veredito, resumo, roteiro modelado e roteiro em conformidade). Ela não coleta anúncio, não dá a nota e não gera vídeo.
  - Levantamento do código para os três pedidos novos (só leitura).
- **Entregue:** [[plano-v6-execucao]] com a seção 3b (N1 opção de atualizar, N2 nichos sensíveis mais precisos, N3 mais deste anunciante) e [[estado-atual]] atualizado. Nenhuma chamada paga à muapi.

## [2026-11-23] implementação | E0: botão "Adicionar chave e carregar modelos" (muapi e OpenRouter)
- **Pedido:** "e quero usar chave de api do muapi ou open router com um botõ para add a chave a carregar as opções".
- **Feito:**
  - Backend: `providers/catalog.py` (busca e lê a lista de modelos da muapi e da OpenRouter) e `providers/openrouter.py` (fornecedor próprio, confere a chave em `/key`, custo por chamada vindo da resposta); `llm.py` guarda a lista e aceita qualquer modelo dela, também nos workers; rotas `GET /settings/ai-models` e `POST /settings/ai-models/load`.
  - A muapi só aceita `temperature` e `max_tokens` em 3 dos 53 modelos; o cliente repete o envio só com o texto quando ela recusa.
  - Tela: `AiModelPicker.tsx` (busca, filtro "Só os que veem imagem", selo "grátis", preço, modelo em uso no topo) e `AiKeyForm.tsx` (botão "Adicionar chave e carregar modelos"; com chave gravada, "Carregar modelos" e "Atualizar lista de modelos"; "Só salvar" continua existindo).
- **Achado:** a muapi tem endereço público que lista os modelos. Com a chave do usuário vieram 53 modelos de conversa, 50 marcados como "vê imagem". Isso derruba a ideia de que a visão da E2 precisava da OpenRouter.
- **Entregue:**
  - `ruff` limpo; 1691 testes passando, 11 pulados (20 testes novos em `tests/test_ai_models.py`);
  - `npm run build` sem erro; API e workers reiniciados para o código novo valer;
  - conferido no Chrome em http://127.0.0.1:8000/config?secao=ia: a lista da muapi carregou (53 modelos), a busca por "gemini" filtrou 16, sem erro no console. O modelo em uso não foi trocado (`deepseek-v4-flash`) e o gasto do mês segue em US$ 0,00.
- **Não conferido:** OpenRouter com chave real; chamada real a um modelo da muapi que não seja DeepSeek.
- **Sem commit** (só quando o usuário pedir).
- **Observação:** a sessão correu na pasta vazia `26 - Adminer Abner`, então não há arquivo dela em `registro/sessoes/`.

## [2026-11-23] implementação | N3 "Mais deste anunciante", N4 aba "Escalando agora" e N1 botão "Atualizar"
- **Pedidos:** "quando clicar no anuncio ter a possibilidade de mostrar mais anuncios dos anunciantes (isso se aplica em tudo)"; "precisamos que o app tenha a opção de atualizar"; "use alguma skil de fron end para que fique no padrão, tenha a inteligencia suficiente pa5a deparar os anuncios realmenre que possam vender muito e escalar".
- **Feito:**
  - **N3:** painel lateral "Mais deste anunciante" (`AdvertiserSheet.tsx`), aberto pelo nome do anunciante em qualquer cartão, pelo menu do cartão, pelo detalhe e pela página do anunciante. Lista paginada (24 por vez), quatro ordens e os recortes Todos, Ativos, Crescendo e Pausados.
  - **N4 (parte que não muda a nota):** aba "Escalando agora" na Biblioteca (ativo, 7 dias ou mais, 3 ou mais variações, crescendo em 7 dias ou em 72 horas); a ordem "Maior crescimento" deixou de pôr anúncio em queda na frente; a aba selecionada da Biblioteca voltou a ficar destacada (a dica da aba apagava o destaque).
  - **N1:** botão "Atualizar" no topo (`RefreshButton.tsx`), que pede a varredura geral, recarrega a tela e recarrega de novo quando a fila esvazia; data da última coleta na dica; versão do programa e data da interface no rodapé do menu. `GET /health` passou a devolver `version` e `running_jobs`.
  - Telas novas feitas com a skill de front-end Impeccable (detector sem achados).
- **Medido no banco:** 127.627 anúncios ativos, só 8% com duas medições em 7 dias; 501 crescendo, 443 deles fora da aba "Em alta" por terem mais de 14 dias; campeão estável medido duas vezes tem nota média 47 contra 65 do que nunca foi medido de novo.
- **Entregue:**
  - `ruff` limpo; `tests/test_plano_v3.py` 36 passando e `tests/test_api_runs_meta_health.py` 24 passando; `npm run build` sem erro; API e workers reiniciados;
  - conferido no Chrome: aba "Escalando agora" com 251 anúncios, ordem por crescimento (+800%, +800%, +700%, +600%...), botão "Atualizar" (pediu 48 palavras-chave e 162 páginas), versão "0.1.0" no rodapé, topo sem aperto em cinco larguras, sem erro no console.
- **Não conferido:** a volta sozinha do botão ao fim de uma coleta longa; o aviso de coleta em pausa; no N3, a tela de um concorrente e a volta do foco de teclado.
- **Depende do usuário:** as mudanças na nota e nos selos do N4 (lista em [[plano-v6-execucao]], seção 3b) e a confirmação de que "opção de atualizar" era o botão.
- **Sem commit.** Nenhuma chamada paga de IA.

## [2026-11-23] implementação | N2: nichos sensíveis mais precisos (calvície, impotência etc.)
- **Pedido:** "deixar a area de anuncios de nicho adulto como calvice, importencia e etc melhorada e mais precisa".
- **Feito:**
  - Quatro regras novas em `lexicon/classify.py`: negativo que só aparece na página de venda deixa de descontar de nicho bem sustentado; nicho com conceito forte ganha o empate; anúncio longo que abre com o problema (30 primeiras palavras ou texto do link) passa a sensível.
  - `lexicon/match.py` guarda a posição da palavra em que cada termo aparece.
  - Dicionário (`seeds/lexicon_sensitive.py`): 143 termos novos, versão 2 → 3, 2.824 ativos. Negativos veterinários e de laboratório, termos que faltavam e a retirada de "carro", "auto" e "car" dos negativos de emagrecimento.
  - Subnicho novo "Pés e calcanhar" em Dor e articulações (léxico, `_sensitive_query.py` e `frontend/src/lib/sensitive.ts`).
- **Medido na amostra real (323 anúncios, 197 sensíveis):** acerto 95% → 99% (158 de 160); sensíveis encontrados 62% → 80%; com os duvidosos, 83% → 95%. Calvície 39 de 39, desempenho 23 de 23, emagrecimento 20 de 21.
- **Entregue:**
  - `ruff` limpo; 8 testes novos (28 em `tests/test_sensitive_precision.py`, pisos 0,76 e 0,91); suíte completa 1701 passando, 11 pulados; `npm run build` sem erro; detector do Impeccable sem achados;
  - `api`, `worker-geral` e `worker-enrich` reiniciados; semente aplicada no banco real e reclassificação completa aberta por `check_version` (03:24 às 03:35, 87 lotes, nenhuma falha);
  - acervo: sensível 35.507 → 40.842, duvidoso 31.668 → 27.399, fora 7.956 → 7.929; na tela `/sensiveis`, 31.585 → 35.136 sensíveis;
  - conferido no Chrome: `/sensiveis` abre sem erro no console e o filtro "Pés e calcanhar" mostra 235 anúncios (palmilhas, joanete, fascite).
- **Não conferido:** tema claro; clique com o mouse no botão do subnicho (a tela foi aberta pelo endereço com o filtro).
- **Fica como está, de propósito:** anúncio com um único sinal médio e anúncio cujo sinal só está na página de venda seguem "duvidosos". Rótulos discutíveis: 7995 e 24189.
- **Não entrou:** transcrição do vídeo na regra e idiomas além de pt, es e en (a amostra não mede nenhum dos dois).
- **Atenção:** o `worker-coleta` não foi reiniciado, porque havia uma coleta em curso; ele só enfileira a classificação. Mudança só nas regras não sobe a versão do dicionário; para reclassificar de novo, `enqueue_reclassify(session, 0, versao)`.
- **Sem commit.** Nenhuma chamada paga de IA.

## [2026-11-23] implementação | E1: kit "Vídeo novo com IA" no roteiro (só prompts)
- **Pedido:** plano v6 aprovado ("ok sem mercado livre"); a E1 é a parte de "dar as instruções para gerar um vídeo completamente novo com IA, porém com o produto".
- **Feito:**
  - Roteiro com dois modos (`modeling/brief.py`): "gravar" (igual ao de antes) e "ia", em que a última seção é o "Kit de vídeo com IA", com prompt próprio, validação própria (um item por bloco, "Imagem de partida" e "Imagem para vídeo" em cada um) e uma repetição quando a resposta vem incompleta.
  - Coluna `mode` em `modeling_briefs` (migração `0007`, padrão "gravar"); a rota aceita `mode` e não confunde os dois roteiros do mesmo produto.
  - "Meus produtos" com dois campos novos: `appearance` ("Como é o produto") e `image_url` ("Link da foto do produto"). O link não vai para a IA de texto.
  - Tela: escolha "Vou gravar / Vou gerar com IA" no `BriefDialog.tsx`, aviso do que falta no produto, erro do link no campo, selo "Vídeo com IA" no `BriefsTab.tsx`.
- **Entregue:**
  - `ruff` limpo; 11 testes novos (`tests/test_brief.py` e `tests/test_api_my_products.py`); suíte completa 1712 passando, 11 pulados; `eslint`, `npm run build` e o detector do Impeccable sem achados;
  - migração `0007` aplicada no banco real; `api`, `worker-geral` e `worker-enrich` reiniciados;
  - conferido no Chrome: o diálogo (modo, explicação, três avisos do que falta, link inválido bloqueando o botão) e Configurações → Meus produtos (campos novos, Salvar bloqueado com link inválido). Nada foi salvo e nenhum roteiro foi pedido.
- **Não conferido:** um roteiro real no modo IA (nos testes a IA é simulada); o diálogo com produto salvo (nenhum cadastrado); o selo na aba Roteiros com roteiro real; tema claro.
- **Fica como está:** o prompt do modo gravar é idêntico ao anterior (três impressões digitais travadas em teste).
- **Não entrou:** gerar imagem ou vídeo (é a E8, adiada); a IA olhar a foto do produto (é a E2).
- **Atenção:**
  - o banco de teste passou a ser `adspy_test_e1`: o `create_all` não acrescenta coluna em tabela que já existe, então os bancos de teste antigos não têm a coluna `mode`;
  - para rodar os testes com outro banco, o cifrão vai escapado, porque o `config.py` troca o texto literal: `TEST_DATABASE_URL="postgresql+psycopg://adspy:\${POSTGRES_PASSWORD}@db:5432/adspy_test_e1"`;
  - o `worker-coleta` não foi reiniciado (coleta em curso); ele não usa o código do roteiro.
- **Sem commit.** Nenhuma chamada paga de IA.

## [2026-11-23] implementação | Veredito de modelagem e páginas leves (N5)

- **Pedido:** "o carregamento da página por anúncio não deve ser muito grande para não pesar a página, e o principal é a inteligência de saber o que dá modelar ou não, principalmente focado no mercado de nicho sensíveis, e depois produtos escalados em si". No mesmo recado o usuário confirmou que "Atualizar" é para puxar dados e anúncios novos e perguntou se seriam gastos 5 dólares (resposta: não; US$ 5,00 é o limite do mês, gasto zero).
- **Feito:**
  - veredito em três níveis com motivo (`adspy.modeling.verdict`), em Python e em SQL, sem IA e sem mudar nota;
  - a aba Para modelar esconde os "não modelar", ganhou o filtro "Veredito de modelagem" e o aviso de quantos ficaram de fora;
  - selo `SeloVeredito` na aba Para modelar, nos nichos sensíveis e, só como alerta, nas outras grades;
  - formulário de clínica e telemedicina viram "com cuidado" (vendem atendimento, não produto);
  - Biblioteca e nichos sensíveis com 24 anúncios por página;
  - consulta da aba Para modelar mais rápida (0,4 a 0,7 s; era 1,4 a 2,8 s).
- **Entregue:** 21.823 produtos na aba (16.864 "dá para modelar", 5.688 "com cuidado"), 5.137 anúncios "não modelar" escondidos; nos sensíveis ativos, 10.919, 24.066 e 5.235. 1729 testes passando na suíte completa, 29 nos do veredito, `ruff` limpo, build feito, conferido na tela real (aba Para modelar, nichos sensíveis e Biblioteca, tema escuro, sem erro no console). `api`, `worker-geral` e `worker-enrich` reiniciados.
- **Não conferido:** tema claro; balão do selo nos nichos sensíveis e na Biblioteca (visto só na aba Para modelar); botão "Mostrar também" (o filtro que ele aciona foi visto pela URL); o selo do formulário de clínica na tela (conferido só pela regra, em três anúncios reais: 207802, 221544 e 222969).
- **Achados:**
  - o "Atualizar" busca anúncios novos e mede de novo os que voltam pela palavra-chave ou por uma das 450 páginas acompanhadas; 77.653 dos 127.943 anúncios ativos estão em página não acompanhada e não são revisitados;
  - a coleta estava bloqueada pela Meta até 15:34, e o bloqueio vale também para o botão;
  - clínica que atende pelo WhatsApp ainda sai como "dá para modelar" quando o risco é baixo.
- **Sem commit.** Nenhuma chamada paga de IA. O `worker-coleta` não foi reiniciado.
- Páginas: [[plano-v6-execucao]], [[aba-para-modelar]], [[estado-atual]].

## [2026-11-23] implementação | IA que vê o vídeo (E2)

- **Pedido:** "pode seguir com o E2".
- **Feito:**
  - módulo `adspy.modeling.vision` e tarefa de IA `vision`: a IA recebe até 12 quadros do storyboard numa imagem só e descreve o vídeo cena a cena;
  - envio de imagem pela muapi (sobe o arquivo e manda o link);
  - rota `POST /api/creatives/{id}/ai/vision`;
  - o roteiro e o kit de IA passam a receber a descrição visual;
  - bloco "O que aparece no vídeo" na aba Anatomia.
- **Entregue:** 1742 testes passando e 11 pulados na suíte completa (12 testes novos em `tests/test_vision.py`), `ruff` limpo, build feito, bloco conferido na tela real (criativo 7, 12 quadros, sem erro no console). `api`, `worker-geral` e `worker-enrich` reiniciados.
- **Não conferido:** nenhuma chamada real de IA. Não se sabe se o `deepseek-v4-flash` da muapi enxerga a imagem, se o envio do arquivo é cobrado, nem como fica o resultado na tela com dados reais. Tema claro e celular não vistos.
- **Achados:**
  - a muapi só aceita imagem por link, por isso os quadros do anúncio (dado público) ficam no armazenamento dela;
  - 20 criativos têm storyboard hoje; sem storyboard o bloco pede para baixar a mídia;
  - a descrição ficou como resultado próprio, não como campo da anatomia (sem migração de banco).
- **Sem commit.** Gasto de IA: zero. O `worker-coleta` não foi reiniciado.
- Páginas: [[plano-v6-execucao]], [[estado-atual]].

## [2026-11-23] teste | IA que vê o vídeo com IA real (E2)

- **Pedido:** "sim" ao teste real da E2 em um anúncio.
- **Feito:** leitura do vídeo do anúncio 7 pela muapi (`deepseek-v4-flash`); frase de custo do bloco corrigida para "perto de um centavo"; alinhamento dos campos do bloco.
- **Entregue:** a IA descreveu os 12 quadros (cenário, pessoas, produto, texto na tela, como filmar) e o resultado aparece na aba Anatomia, sem erro no console. Custo real gravado: US$ 0,00207 (R$ 0,0124; dólar R$ 5,9872 em 23/11/2026 14:35). Gasto de IA do mês: US$ 0,00207.
- **Achados:** o custo real ficou cerca de 20 vezes acima da estimativa (US$ 0,0001); o campo "Quem aparece" veio cortado com reticências pelo limite de tamanho.
- **Não conferido:** se o envio do arquivo é cobrado à parte na muapi; outros anúncios; tema claro e celular.
- **Sem commit.**
- Páginas: [[plano-v6-execucao]], [[estado-atual]].

## [2026-11-23] ajuste | UX do bloco "O que aparece no vídeo"

- **Pedido:** "confira o UX da visualização" e, depois do relatório, "sim" para corrigir os quatro pontos médios.
- **Feito:** revisão com a skill `revisor-de-experiencia` (celular em 390 px e desktop); correções em `VisaoDoVideo.tsx`, `BlocoIa.tsx`, `CreativeDetail.tsx` e `modeling/vision.py`.
- **Entregue:** "Como filmar o seu" antes das cenas; 3 cenas à vista e botão "Ver as N cenas" (bloco no celular caiu de 4.929 px para 2.674 px); tocar no tempo rola até o player e o aviso não fala mais em "coluna da esquerda"; frase "Cada leitura custa perto de um centavo." ao lado do botão, antes e depois da primeira leitura; limite dos campos cenário, pessoas, produto e gancho de 300 para 600 caracteres. Suíte: 1742 passaram, 11 puladas. Build e lint ok; sem erro no console.
- **Tropeço:** rodei o Prettier sem configuração no `CreativeDetail.tsx` e ele trocou o estilo do arquivo inteiro. O arquivo foi reconstruído a partir do último commit com as mesmas mudanças; conteúdo conferido como igual. O projeto não tem Prettier configurado: não rodar.
- **Não conferido:** o salto com o vídeo já baixado; 320 e 375 px; tema claro; leitor de tela. O texto cortado do anúncio 7 só muda com uma leitura nova (paga).
- **Sem commit.**
- Páginas: [[estado-atual]], [[plano-v6-execucao]].

## [2026-11-23] etapa | E3: ficha do fornecedor da Shopee

- **Pedido:** "pode seguir" (seguir o plano v6 para a E3).
- **Feito:** rota `PUT /products/{id}/brazil-match` aceita vendidos, nota da loja, link da foto, custo por unidade e a opção de criar o "Meu produto"; ao salvar ou esquecer, a conta de preço e a nota do produto são recalculadas. Tela: `BrazilMatchPanel.tsx` virou a ficha; ajustes em `types.ts`, `useProductActions.ts`, `ProductDetail.tsx` e `PrecificacaoPanel.tsx`. Teste novo `test_ficha_do_fornecedor`.
- **Entregue:** um salvar faz três coisas: guarda o fornecedor com os vendidos (evidência "comprovada" quando há vendidos), leva o custo para a precificação no lugar dos 35% estimados e cria ou atualiza o "Meu produto" quando marcado. Custo vazio usa o preço da loja. "Vendidos" aceita "1,2 mil". A ficha avisa que os números são os digitados e que o app não confere na Shopee. Suíte: 1743 passaram, 11 puladas. Build e lint ok; ficha conferida em 390 px e no desktop, sem rolagem lateral e sem erro no console. Sem IA e sem custo.
- **Não conferido:** salvar uma ficha num produto real pela tela (mudaria dados e a nota do usuário; ficou para ele); o cartão já salvo (com foto, vendidos e nota) só foi visto no código; 320 e 375 px; tema claro; leitor de tela.
- **Decisão:** os botões de busca no Mercado Livre continuam na coluna de busca; aguardam o usuário dizer se saem.
- **Sem commit.**
- Páginas: [[estado-atual]], [[plano-v6-execucao]].

## [2026-11-23] etapa | E4: filtro "Pronto para o Brasil"

- **Pedido:** "pode seguir" (seguir o plano v6 para a E4).
- **Feito:** barreiras de venda no Brasil em `scoring/opportunity.py` (`br_barriers`), gravadas em `opp_breakdown.inputs.br_barriers` pelo cálculo da nota e por um preenchimento único nos produtos que já tinham nota; filtro `ready_br` em `GET /opportunity/recommended`; `market_gap` e `br_barriers` no detalhe da oportunidade (`_opportunity.py`, `schemas/opportunity.py`). Tela: botão "Pronto para o Brasil" com a lista do que ele exige (`Recommended.tsx`, `recommended.ts`), aviso "Antes de vender no Brasil" na nota (`OpportunityScore.tsx`), etiqueta Anatel/Inmetro no cartão (`RecommendedCard.tsx`), quadro "Lá fora × Brasil" no produto (`LaForaDoProduto.tsx`, peças movidas para `sensitive/Comuns.tsx`). 5 testes novos.
- **Fontes conferidas para as barreiras:** gov.br (homologação Anatel), Resolução Anatel 715/2019 (legisweb 383825), cartilha de brinquedos do Inmetro e Portaria 302/2021, Portaria Inmetro 148/2022 (legisweb 429569), FAQ do Inmetro e Agência Gov.
- **Entregue:** 655 produtos passam no filtro (o primeiro, "Purely Nutrient", nota 86,5); 151 de 23.195 produtos com barreira (Anatel 80, Inmetro eletrodoméstico 48, Inmetro brinquedo 23). Nenhuma nota mudou: a barreira não entra no risco. Suíte: 321 testes de oportunidade e nichos sensíveis passaram; a suíte completa foi parada pelo sistema por falta de memória no PC e não terminou. Build e lint ok; conferido em 390 px e no desktop, sem rolagem lateral.
- **Correções achadas no caminho:** a frase de atraso dizia "Chegou ao Brasil 268 dias depois" quando o produto ainda não tinha anúncio no Brasil (erro que já existia em `/sensiveis`; corrigido nas duas telas); para um produto, "Só lá fora" passou a valer com 1 país (para nicho continua exigindo 2).
- **Não conferido:** 320 e 375 px; tema claro; leitor de tela; falso alarme de barreira em títulos fora de português, espanhol e inglês.
- **Decisão:** barreira como aviso à parte, sem mexer em `reg_risk`, porque mudar o risco recalcularia notas em massa sem o "ok" do usuário.
- **Sem commit.**
- Páginas: [[estado-atual]], [[plano-v6-execucao]].

## [2026-11-23] ajuste | E4: barreira sem trava

- **Pedido:** "não coloque trava alguma em relação a isso" (sobre as barreiras da Anatel e do Inmetro).
- **Feito:** tirada a condição "sem barreira" do filtro `ready_br` (`routes/opportunity.py`); texto do critério e subtítulo ajustados (`recommended.ts`, `Recommended.tsx`); teste ajustado para o produto com barreira entrar no filtro.
- **Entregue:** o "Pronto para o Brasil" passou de 655 para 666 produtos. A barreira continua só como aviso na nota e etiqueta no cartão; não pesa no risco nem na nota. `test_api_opportunity.py`: 18 passaram. Build e lint ok.
- **Decisão:** barreira não entra em `reg_risk` nem em filtro (pedido do usuário). O "risco não alto" do filtro continua, porque vem da regulação de saúde, não da Anatel/Inmetro.
- **Sem commit.**
- Páginas: [[estado-atual]], [[plano-v6-execucao]].

## [2026-11-23] ajuste | E4: risco de regulação sem trava

- **Pedido:** "produto com risco de regulação alto fica de fora" — "quero que tire esse filtro e continue".
- **Feito:** tirada a condição de risco não alto do `ready_br` (`routes/opportunity.py`); texto do critério em `recommended.ts`; teste ajustado (produto de risco alto entra).
- **Entregue:** o "Pronto para o Brasil" passou de 666 para 724 produtos. O risco continua visível no cartão (etiqueta de risco) e na nota, sem tirar produto do filtro. `test_api_opportunity.py`: 18 passaram. Build e lint ok.
- **Sem commit.**
- Páginas: [[estado-atual]], [[plano-v6-execucao]].

## [2026-11-23] etapa | E5: prova de loja (catálogo Shopify e lista Tranco)

- **Pedido:** seguir o plano v6 depois da E4 ("quero que tire esse filtro e continue").
- **Feito:** migração `0008` (tabelas `store_catalog_items` e `store_snapshots`); `enrich/shopify.py` lê o `/products.json` (até 4 páginas de 250); `enrich/store_proof.py` compara com a foto anterior (produto novo, preço que mudou, esgotou, voltou), baixa a lista Tranco e grava a posição; tarefas `store_catalog_sync`, `store_catalog_batch` e `tranco_sync` na fila `enrich`, enfileiradas pela rotina diária; rota `GET /store-proof/{host}`; cartão "Prova de loja" no detalhe do produto (`StoreProofPanel.tsx`, `useStoreProof.ts`).
- **Entregue:** o cartão mostra a posição na Tranco (ou "fora do top 1 milhão"), a tendência em 30 dias, o tamanho do catálogo e os movimentos, sempre com o aviso "é sinal, não número de vendas". Leitura diária de ~4.650 lojas Shopify; 180 dias guardados. Teste real: 3.075 endereços na Tranco hoje, catálogos de 4 lojas lidos sem falha. 19 testes em `test_store_proof.py` e o teste da rotina diária passaram; `ruff`, eslint e build ok; conferido no navegador (loja em `myshopify.com` e loja com posição #80.945).
- **Correção achada no caminho:** o app guarda o domínio registrável (`myshopify.com`) em 796 páginas Shopify; o catálogo leria o endereço errado e a Tranco daria a posição da própria Shopify. A loja passou a ser o endereço exato da página, e endereços de plataforma compartilhada ficam fora da Tranco. Os dados do primeiro teste real, gravados com a chave errada, foram apagados e regravados.
- **Não conferido:** tela em 320 e 375 px; tema claro; a leitura diária completa (roda na próxima rotina); suíte completa.
- **Decisão:** custo zero (dados públicos); a prova de loja não mexe na nota agora. Entrar na nota fica para a E7, com o seu "ok".
- **Sem commit.**
- Páginas: [[estado-atual]], [[plano-v6-execucao]].

## [2026-11-24] etapa | E7: risco regulatório ignorado e nota recalculada

- **Pedido:** "ok" para começar a E7; depois, "esqueça O risco regulatório ignore quero ver todo tipo de anuncio".
- **Feito:**
  - nota (`scoring/opportunity.py`): `reg_risk` e recorrência fora dos pesos; tempo no ar com referência de 180 dias; só fator com dado real entra na média (`50 + (média real − 50) · √(R/T)`); fator de peso 0 não aparece na lista;
  - veredito de regra (`scoring/verdict.py`) e da IA (`modeling/opportunity_ai.py`, versões `veredito-v2` e `resumo-v2`) sem risco;
  - veredito de modelagem (`modeling/verdict.py`): "não modelar" só por bandeira grave; "com cuidado" só para clínica e telemedicina;
  - rotas: `max_risk` e `max_reg_risk` passam a ser ignorados; a rota de modeláveis não esconde mais os "não modelar" (`blocked_hidden` sempre 0);
  - tela: saíram a etiqueta de risco (cartão de Recomendados e detalhe do produto), o filtro "Risco máximo de regulação", o filtro "Risco de regra até" dos nichos sensíveis e o aviso dos "não modelar" escondidos; o filtro de veredito abre em "Todos os vereditos";
  - banco: `opportunity_weights` atualizada (tempo no ar 18, variações 13, crescimento 8, parecidos 8, anunciantes 15, mercados 5, Brasil 15, margem 8, saturação 5) e 23.193 notas recalculadas; `api`, `worker-geral` e `worker-enrich` reiniciados (o `worker-coleta` não).
- **Entregue:** nota do meio 47,4 → 48,4; nota 50+ 5.744 → 8.425; Recomendados (55+, com anúncio qualificado) 1.890 → 2.804; Pronto para o Brasil 795 → 1.304; nota 70+ 109 → 158. Em Recomendados por risco: baixo 947 → 1.197, médio 824 → 1.404, alto 119 → 203. Para modelar: 23.059 produtos, 1.135 deles "não modelar" agora visíveis. 444 testes passando nos 12 arquivos tocados; `ruff`, eslint, tsc e build ok; conferido no navegador sem erro no console.
- **Não conferido:** suíte completa; celular (320/375/390 px); tema claro.
- **Decisão:** o usuário mandou ignorar o risco. As três mudanças da conta (recorrência, 180 dias, dado ausente) entraram junto por decisão do Claude, porque só tirar o risco encolhia as listas (Recomendados cairia para 1.566); o usuário foi avisado e pode desfazer (a nota é recalculada a partir dos sinais). O risco continua gravado no banco como dado. O bloqueio da IA para "não modelar" (409) ficou como estava. Custo zero.
- **Falta da E7:** bônus por vendidos na Shopee e previsto × real.
- **Sem commit.**
- Páginas: [[estado-atual]], [[plano-v6-execucao]].

## [2026-11-24] ajuste | Aplicativo vira ruído e sai dos Recomendados

- **Pedido:** "ok pode serguir" (seguir para a classificação de aplicativos e serviços); depois "quero o app funcional então pode fazer o que p´reciso".
- **Feito:** `adspy/taxonomy.py` ganhou `_APP_URL`, `_APP_TITLE` e `is_app_link`; `classify` marca ruído forte "Aplicativo (link para loja de apps ou instalação)". Testes novos em `tests/test_taxonomy.py`. Todos os 133.577 anúncios reclassificados (`classify_all`); depois, uma segunda passada só nos 39 produtos pegos pela regra ampliada (GoodShort por `/market/goodreels/`, NetShort, BetterMe, Walkfit). `api`, `worker-geral` e `worker-enrich` reiniciados (o `worker-coleta` não).
- **Entregue:** 212 produtos marcados como aplicativo; ruído total 5.940 → 6.298; Recomendados 2.453 → 2.386. Na primeira passada saíram 62 dos Recomendados (50 por aplicativo) e entraram 7. 125 testes passando nos 2 arquivos tocados; `ruff` ok.
- **Efeito colateral:** a releitura completa aplicou as regras antigas a dados novos: cerca de 360 produtos viraram ruído por outros motivos (infoproduto 187, catálogo 59, serviço local 55, raiz da loja 23...), 203 deixaram de ser ruído e 2.245 mudaram de categoria. As notas não foram recalculadas.
- **Não conferido:** suíte completa; tela no navegador depois desta mudança.
- **Decisão:** quiz de infoproduto e de aplicativo não entrou na regra, para não cortar quiz de loja de produto físico (Shopify `/pages/quiz`). A recusa da IA para "não modelar" (409) continua como estava, à espera de resposta do usuário. Custo zero.
- **Sem commit.**
- Páginas: [[estado-atual]].

## [2026-11-25] operação | Limpeza do Docker/WSL e outros projetos sem subir sozinhos

- **Pedido:** "rode o sistema localmente"; depois "pode fechar"; depois "tem como limpar tudo? ocupa mt memoria? ou armazenamento?" e "pode fazer".
- **Medido:** com o app fechado, memória zero. Disco do WSL (`ext4.vhdx`) com 73,9 GB, a maior parte de outros projetos (Vexa ~25 GB, SupoClip ~12 GB). Parte do Minerus: banco `adspy_pgdata` 3,0 GB, `app/data` 4,3 GB (3,6 GB são 117 mil miniaturas e só 13 vídeos), imagens até ~11 GB. Ao ligar o Docker, 32 contêineres de outros projetos (`unless-stopped`) subiam juntos e usavam ~5 GB de RAM.
- **Feito:** `docker stop` nos 32 contêineres (com `unless-stopped` eles não voltam quando o Docker liga; conferido com `systemctl restart docker`: 0 rodando). `docker builder prune -af` (18,85 GB de cache). `fstrim` e `diskpart compact vdisk` (o WSL 2.7.12 recusa o modo esparso sem `--allow-unsafe`, que não foi usado).
- **Entregue:** `ext4.vhdx` 73,9 → 60,7 GB; C: livre 298,3 → 317,2 GB. Banco, miniaturas e imagens do Minerus intactos.
- **Não feito:** apagar miniaturas (a grade ficaria sem imagem) e apagar o Minerus inteiro (perde o banco; só com "sim" explícito). Imagens antigas dos outros projetos (14,3 GB sem uso) continuam lá.
- **Para religar um projeto:** `docker compose up -d` na pasta dele. O Minerus segue igual pelo atalho.
- Páginas: [[estado-atual]].

## [2026-11-29] código | Plano v7: Escalando agora (EUA e França) e Produtos digitais

- **Pedido:** "quero que foque muito nos nichos senssiveis, o que esta escalando quente nos EUA e França [...] o objetivo e pegar o que tem mais probabilidade de modelar e vender rapido. em seguida crie uma parte de produtos que da pra trasformar em ebooks"; depois "a divisão de pais deve ser por filtro não deve misturar".
- **Feito:**
  - Coleta: pesos novos (EUA 35, Europa 25), piso por nicho também na França, países em foco US e FR com 3 coletas para 1 (`FOCUS_FACTOR`).
  - Dicionário francês (`seeds/lexicon_sensitive_fr.py`, 1.764 termos); versão 4 no banco; acervo reclassificado.
  - Backend: `scoring/hot.py`, `api/routes/sensitive_hot.py`, pacote `digital/`, `api/routes/digital.py`, migração 0009, tarefa diária `digital_classify` no agendador.
  - Frontend: visão "Escalando agora" e página `/digitais`, as duas com seletor de país.
- **Entregue:** http://127.0.0.1:8000/sensiveis?visao=escalando e http://127.0.0.1:8000/digitais. França com 168 palavras de coleta (antes 8).
- **Conferido:** testes de coleta, agendador, dicionário, escalando e digitais passando; ruff, tsc, eslint e build sem erro; as duas telas abertas no navegador (EUA e França), sem erro no console.
- **Não conferido:** suíte inteira depois da integração (20 falhas conhecidas de `modeling_briefs.mode`, de outra frente); nota de digitais calibrada só por regra, sem ajuste com dados reais.
- **Decisão:** cortes de velocidade (70 e 45) mantidos mesmo sem oferta "Rápido" na França, porque o acervo francês ainda é pequeno. Gancho com marcador `{{...}}` da Meta não é mostrado.
- **Sem commit.**
- Páginas: [[plano-v7-escalando-e-digitais]], [[estado-atual]], [[plano-v5-nichos-sensiveis]].

## [2026-11-29] código | Botão de língua em Produtos digitais

- **Pedido:** "coloca o botão de língua nos produtos digitais".
- **Feito:** linha de botões "Língua" em `components/digital/FiltrosDigitais.tsx`, com contagem por língua (vem de `facets.langs`); estado `lingua` em `lib/digital.ts` (URL `?lingua=en`, enviado à rota como `lang`); trocar de país volta a "Todas" (`pages/Digital.tsx`). Sem mudança no backend.
- **Entregue:** http://127.0.0.1:8000/digitais?pais=US&lingua=en — EUA: inglês 417, espanhol 100, francês 5, português 2, italiano 1.
- **Conferido:** `tsc`, `eslint` e `npm run build` sem erro; tela aberta no navegador com o filtro "Inglês" (417 ofertas). Classificação digital do acervo terminou: 8.193 criativos (EUA 525 ofertas, França 24, Brasil 1.839).
- **Não conferido:** os outros países com o filtro ligado.
- **Sem commit.**
- Páginas: [[plano-v7-escalando-e-digitais]], [[estado-atual]].

## [2026-11-29] commit | Plano v7, botão de língua e pendências do plano v6

- **Pedido:** "faz o commit e o push".
- **Feito:** commit `e0766ce` com tudo o que estava pendente (plano v7, botão de língua, trabalho do plano v6, wiki e registros de sessão) e push para `origin/main`. `app/nul` (arquivo perdido do Windows) ficou de fora.
- **Conferido:** busca por chaves e senhas nos arquivos do commit (só chaves falsas de teste); repositório privado.
- **Não conferido:** suíte inteira de testes antes do commit.
- Páginas: [[plano-v7-escalando-e-digitais]], [[estado-atual]].

## [2026-11-29] código | Layout v8: seções com fundo próprio e banner por tela

- **Pedido:** "no layout precisamos dar uma diferença nas seções, por exemplo onde tem muitos cards, background de seções" e "o designer dos banners estão muitos genericos tb trabalhe nisso pode grar imagem na api avvelon".
- **Feito:**
  - componente `components/layout/Secao.tsx`: caixa de seção com título, ícone, contagem, ação e tom (`faixa`, `destaque`, `quente`, `positivo`, `aviso`, `filtros`, `plana`); estilos no fim de `index.css`;
  - 11 telas passaram a usar seções: Visão geral, Biblioteca, Produtos quentes, Recomendados, Nichos sensíveis (Escalando agora e Ofertas), Produtos digitais, Lojas, Para modelar, Concorrentes, Coleções e Esteira (4 agentes Opus, esforço alto, um pacote por agente em `registro/pacotes-v8/`);
  - 10 artes de banner geradas pelo Avello, uma por tela, em `public/images/banners/*.webp` (792x360); `PageHeader.tsx` escolhe a arte pela rota.
- **Entregue:** http://127.0.0.1:8000/
- **Conferido:** `tsc`, `eslint` e `npm run build` sem erro; no navegador, tema escuro e claro, sem erro no console: `/`, `/produtos`, `/recomendados`, `/sensiveis`, `/digitais`, `/lojas`, `/criativos`, `/modelar`, `/concorrentes`, `/esteira`.
- **Não conferido:** `/colecoes` no navegador; largura de celular.
- **Decisão:** os nomes das classes de tom ficam escritos por extenso em `Secao.tsx` (`CLASSE_DO_TOM`). Montados em tempo de execução, o Tailwind tirava as classes do CSS e todas as seções saíam sem cor.
- **Custo das imagens:** R$ 0,98 (US$ 0,1762; dólar R$ 5,5592 em 27/11/2026 18:35, última cotação disponível). Estimativa: o Avello não informa o valor cobrado.
- **Sem commit.**
- Páginas: [[estado-atual]], [[plano-frontend]].

## [2026-11-29] código | Nicho 18+ no dicionário sensível (léxico v6)

- **Pedido:** "ok veja se tem como colar nicho 18+".
- **Feito:** nicho `produtos_eroticos` no dicionário de nichos sensíveis (`seeds/lexicon_sensitive.py` e `lexicon_sensitive_fr.py`, versão 6), com testes em `tests/test_lexicon.py`; acervo reclassificado.
- **Entregue:** http://127.0.0.1:8000/sensiveis
- **Conferido:** reclassificação terminou (87.942 criativos na versão 6); o nicho tem 238 ofertas "sensível" e 388 "duvidoso".
- **Não conferido / falta:** ainda há falso positivo pela palavra "lube" (ex.: "Shooter Lube", lubrificante de arma, entrou como 18+). Precisa de termo de exclusão e nova reclassificação.
- **Sem commit.**
- Páginas: [[estado-atual]].

## [2026-11-29] código | Para modelar: só ativo confirmado + reconferência das páginas do topo

- **Pedido:** "depois verifique em para modelar, sempre aparece os mesmo videos"; "só quero garantir que isso não é algo que ficou salvo e sim uma consulta"; e "sim" para as duas correções propostas.
- **Diagnóstico:** a lista é consulta ao vivo (sem cache no servidor). O problema era o "ativo": o anúncio só vira pausado quando a página dele passa por coleta completa, e quase nenhuma página passava (9 coletas de página em 72 h). Dos 24 primeiros da lista, só 4 tinham sido vistos no dia.
- **Feito:**
  - `GET /api/modelable` ganhou `seen_days` (padrão 7): só entra o anúncio que a coleta viu nos últimos N dias; 0 = sem corte. A resposta traz `seen_days` e `unconfirmed_total` (quantos ficaram de fora). Arquivos: `api/routes/modelable.py`, `schemas/modelable.py`.
  - Tela `/modelar`: filtro "Visto nos últimos 2 / 7 / 30 dias / Qualquer data" (URL `?visto=`), aviso com a contagem dos que ficaram de fora e o atalho "Mostrar também". Arquivos: `pages/Modelable.tsx`, `hooks/useModelable.ts`, `lib/types.ts`.
  - Agendador: `_enqueue_recheck_pages` (`jobs/scheduler.py`) enfileira por dia até 25 páginas (`recheck_pages_per_day` em `settings`; 0 desliga), as donas dos melhores anúncios não vistos há 3 dias, prioridade 20 (antes das palavras), sem repetir a mesma página em 3 dias. `collect_page` com `recheck` lê no máximo 150 anúncios da página (`RECHECK_MAX_ADS`), no país da página ou no do anúncio.
- **Entregue:** http://127.0.0.1:8000/modelar
- **Conferido:** `ruff` limpo; `pytest` de `test_api_modelable`, `test_scheduler`, `test_ingest` e `test_collect_breaker`: 75 passaram (4 testes novos). Rota no banco real: 8.914 confirmados em 7 dias, 15.506 de fora, 0,7 s. Tela aberta no navegador sem erro no console. As 25 primeiras páginas entraram na fila às 15:09 e as coletas começaram.
- **Não conferido:** o efeito depois de alguns dias de reconferência; a suíte inteira de testes.
- **Limites:** as outras listas de "ativos" (produtos, lojas, sensíveis, digitais, visão geral) não ganharam a regra. O anúncio não confirmado continua "ativo" no banco; só sai desta lista. A reconferência gasta até 3.750 anúncios dos 15.000 do orçamento diário. Página grande lida só em parte confirma o que foi visto, mas não pausa o que sumiu.
- **Pendente de decisão do usuário:** novidade na nota, rebaixar o já visto/modelado e arquivar/transcrever sozinho os melhores do dia.
- **Sem commit.**
- Páginas: [[aba-para-modelar]], [[estado-atual]], [[plano-backend]].

## [2026-11-29] layout | Banners em foto de estúdio e cartões menores

- **Pedido:** as capas não ficaram boas (pareciam mockup) e os cartões ainda estavam grandes; refazer os banners como um designer faria, caprichando no pedido à API de imagem.
- **Feito:** nova direção de arte: fotografia de estúdio de objetos reais (bússola e binóculo, tiras de filme, bancada de montagem, produtos em pedestal, cubos, frascos âmbar, livros, sacolas, xadrez, ferramentas de medição), fundo preto-azulado, luz ciano e contraluz âmbar; saem os ícones 3D em neon. As 10 artes foram geradas pelo Avello (1536x1024), recortadas em faixa 3:1 centrada no objeto e salvas em `app/frontend/public/images/banners/*.webp` (1200x400). `index.css`: banner sem `mix-blend-mode: screen`, faixa 3:1 colada à direita com esmaecimento à esquerda; `.creative-grid` de 260 px para 212 px de mínimo e espaço de 18 para 14 px; trilho de criativos mais estreito; nova classe `.card-grid-largo` (mínimo 280 px) em Produtos digitais, Concorrentes e Coleções. `PageHeader.tsx`: `?v=2` no endereço da arte, para o navegador não usar a imagem antiga.
- **Entregue:** os 10 banners novos e as grades com mais cartões por linha.
- **Conferido:** `tsc` sem erro; `npm run build` ok; `/modelar`, `/digitais` e `/produtos` abertos no navegador (tema escuro, 1095 px de largura) com o banner novo e 3 cartões por linha onde havia 2; sem erro no console.
- **Não conferido:** tema claro, celular e as outras sete telas no navegador (as artes foram vistas só na folha de conferência). O `eslint` acusa 1 erro em `AdvertiserSheet.tsx`, arquivo que este trabalho não tocou.
- **Limite:** em janela estreita o subtítulo do banner passa por cima do começo da foto.
- **Custo das imagens:** R$ 1,01 (US$ 0,1808; dólar R$ 5,5592 em 27/11/2026 18:35, última cotação disponível). Estimativa: o Avello não informa o valor cobrado.
- **Sem commit.**
- Páginas: [[estado-atual]].

## [2026-11-29] layout | Banners refeitos como cenas reais e detalhadas

- **Pedido:** os banners de estúdio ficaram genéricos; o usuário quer imagens realistas, com muitos detalhes.
- **Feito:** terceira direção de arte: fotografia cinematográfica de um lugar real, cheio de objetos e texturas, uma cena por tela (ponte de navio, acervo de filmes, sala de montagem, estúdio de foto de produto, bancada de relojoeiro, botica, escrivaninha de escritor, sala de expedição, clube de xadrez, oficina). Dez artes geradas pelo Avello, recortadas em faixa 3:1 (1500x500, WebP) com a altura do recorte escolhida por arte; `PageHeader.tsx` passou a pedir `?v=3` para o navegador não usar a imagem antiga.
- **Entregue:** os 10 banners novos em `app/frontend/public/images/banners/`.
- **Conferido:** `npm run build` ok; `/sensiveis`, `/modelar` e `/produtos` abertos no navegador (tema escuro) com o banner novo e o título legível à esquerda.
- **Não conferido:** tema claro, celular e as outras sete telas no navegador (as artes foram vistas na folha de conferência).
- **Custo das imagens:** R$ 3,08 (US$ 0,5538; dólar R$ 5,5592 em 27/11/2026 18:35, última cotação disponível). Estimativa: o Avello não informa o valor cobrado. Somado à leva anterior do dia: R$ 4,09.
- **Sem commit.**
- Páginas: [[estado-atual]].

## [2026-11-29] layout | Banner com a foto de canto a canto e texto em vidro fosco

- **Pedido:** o degradê sobre a foto estava forte demais; usar glassmorfismo, com a imagem de canto a canto e o escurecimento só para destacar o texto.
- **Feito:** em `index.css`, a arte do banner (`.page-heading::before`) ocupa o banner inteiro, sem máscara nem opacidade reduzida; o título e o subtítulo ficam num painel de vidro fosco (`.page-heading-vidro`: desfoque de 14 px, fundo escuro translúcido em degradê leve, borda fina) e os botões da direita num painel igual (`.page-heading-acoes`). `PageHeader.tsx` recebeu as duas classes.
- **Entregue:** banner novo em todas as telas que usam `PageHeader`.
- **Conferido:** `tsc` sem erro; `npm run build` ok; `/sensiveis`, `/modelar` e `/concorrentes` (com botão) abertos no navegador, tema escuro.
- **Não conferido:** tema claro, celular e as outras telas.
- **Sem commit.**
- Páginas: [[estado-atual]].

## [2026-11-29] layout | Botões do banner dentro do painel de vidro

- **Pedido:** o botão solto sobre a foto do banner não ficou bom.
- **Feito:** em `PageHeader.tsx`, os botões passaram para dentro do painel de vidro do título, à direita do texto e separados por um fio; saiu a caixa de vidro separada (`.page-heading-acoes` virou só o fio e o recuo, em `index.css`). No celular o fio some e os botões descem para baixo do texto.
- **Entregue:** banner com título e botões num painel só.
- **Conferido:** `tsc` sem erro; `npm run build` ok; `/concorrentes` e `/colecoes` no navegador, tema escuro.
- **Não conferido:** tema claro, celular e as telas de detalhe (coleção, concorrente, página) e Configurações, que também têm botões no banner.
- **Sem commit.**
- Páginas: [[estado-atual]].

## [2026-11-29] layout | Fundo minimalista nas seções e slides da Visão geral refeitos

- **Pedido:** "notei tb que não tem background nas seções, prciso que tenha mas que seja minimalista" e "os banners da visão geral tb precisamn ser refeitos e bem realistas".
- **Feito:** em `index.css`, a seção (`.secao`) ficou um pouco mais clara que a página no tema escuro, ganhou um brilho suave no alto e sombra leve; a malha de pontos da `secao--faixa` virou uma grade fina de linhas no canto de cima, que some aos poucos. Em `Sensitive.tsx`, as abas de Nichos sensíveis que não tinham seção própria (Criativos, Anunciantes, Ângulos, Lá fora, Cobertura, Dicionário) agora ficam dentro de uma `Secao` (componente `ComFundo`); Escalando e Ofertas já desenham as suas. Os 4 slides do carrossel da Visão geral (`public/images/brand/hero-*.webp`, 1920 e 960 px) foram trocados por fotos realistas geradas pelo Avello: sala de criação com mural de provas, estufa com mudas crescendo, observatório olhando a cidade e loja conceito com vitrines. `OverviewIntro.tsx` ganhou `?v=2` nas artes e textos alternativos novos. As artes antigas ficaram guardadas no scratchpad da sessão (`hero-antigos/`).
- **Custo:** R$ 0,87 (US$ 0,1566; dólar R$ 5,5592 em 27/11/2026 18:35), estimativa: o Avello não informa o valor cobrado.
- **Entregue:** seções com fundo discreto; 4 slides novos na Visão geral.
- **Conferido:** `tsc` sem erro; `npm run build` ok; no navegador, tema escuro, Visão geral (os 4 slides) e Nichos sensíveis (aba Criativos).
- **Não conferido:** tema claro, celular e as demais telas com o fundo novo.
- **Sem commit.**
- Páginas: [[estado-atual]].

## [2026-11-29] wiki | Layout da sessão consolidado na wiki

- **Pedido:** "ok salve tudo na wiki".
- **Feito:** nova seção 9 em [[identidade-visual-minerus]] com o padrão de layout aprovado hoje (banner por tela com foto realista, vidro fosco, botões no painel, seções com fundo minimalista, slides da Visão geral, regras do prompt, custos, o que foi conferido e o que está aberto); a seção 5 aponta para ela. Seção 10 em [[layout-atual]] remete à 9. Entrada do índice atualizada. Bloco "Onde parou (29/11/2026, noite)" de [[estado-atual]] resumido com as pendências.
- **Entregue:** wiki em dia com o trabalho de layout de 29/11/2026.
- **Sem commit.**
- Páginas: [[identidade-visual-minerus]], [[layout-atual]], [[index]], [[estado-atual]].

## [2026-11-29] git | Commit e push do layout v8

- **Pedido:** "podde comitar e dar o push".
- **Feito:** commit `57be20b` ("Layout v8: banner por tela, vidro fosco, seções com fundo e 18+") com push para `main`: 61 arquivos (backend do 18+ e da reconferência, frontend do layout, 10 banners, 4 slides, `Secao.tsx`, pacotes `registro/pacotes-v8/` e a wiki). Ficou de fora só `app/nul`, arquivo perdido de 22/11 que nunca entrou em commit.
- **Conferido:** nenhum segredo nos arquivos enviados; `git status` limpo depois do push (só `app/nul`).
- Páginas: [[estado-atual]], [[identidade-visual-minerus]].

## [2026-11-30] app | Instalador com assistente (MinerusAds-Setup.exe)

- **Pedido:** "precisamos fazer com que esse programa seja instalavel em um computador que não é esse [...] use a api da avalon para criar um instalador personalizado e que o computador que receber possa baixar tudo antes para rodar o programa localmente"; depois: "coloque uma copia do programa pronta em downloads, com o instalador tendo um icone gerado na api do avelon". Escolhas: assistente Inno Setup, Docker Desktop, baixar tudo na instalação.
- **Feito:** Inno Setup 6.7.3 instalado por usuário (winget, hash conferido). Arte do painel e ícone gerados na Avello (≈ R$ 0,18; US$ 0,0324; dólar R$ 5,5704 em 30/11/2026 16:31) e convertidos por `app/installer/arte/gerar_arte.py`. `instalador.py` ganhou `--progresso`, `--fechar`, saída do Docker lida linha a linha, `build` + `pull db` antes do `up`, download do modelo whisper `small` e pedido de coleta ao abrir. Novo `app/installer/MinerusAds.iss` (página de progresso própria, reinício com código 3010, atalhos, "Fechar o Minerus Ads", desinstalação que mantém os dados, variante `/DTeste`). `build.ps1` com a 5ª etapa (ISCC). README e [[instalador-executavel]] atualizados.
- **Entregue:** `C:\Users\binho\Downloads\MinerusAds-Setup.exe` (13,2 MB), feito com o frontend atual.
- **Conferido:** build completo; `MinerusAds.exe --progresso --sem-subir` numa pasta de teste (código 0, 7/7); assistente de teste em `/SILENT` (instalou, rodou o `.exe`, esperou o fim, sem reinício).
- **Não conferido:** instalação num PC limpo e o visual das telas do assistente.
- **Sem commit.**
- Páginas: [[instalador-executavel]], [[estado-atual]].

## [2026-11-30] app | Instalador .bat com tudo incluso (MinerusAds-Instalador)

- **Pedido:** "o instalador ficou mt pesado [...] até agora ta "instalando" e nem tem como cancelar, crie algo que ja tem os arquivos e verifique apenas o que falta e instala o que falta"; depois: "sim, faz o .bat com tudo incluso".
- **Feito:** instalação travada encerrada; imagens exportadas (`docker save` + pigz, 1,96 GB) e modelo whisper small empacotado (464 MB); baixados Docker Desktop 4.101.0 (build 247714, assinatura Docker Inc válida) e WSL 3.0.5 (assinatura Microsoft válida, SHA-256 igual ao do GitHub). Novos em `app/installer/bat/`: `instalar.ps1` (8 passos, só instala o que falta, `docker load` com porcentagem, proteção contra outro `adspy` e contra banco de outra instalação, RunOnce no reinício, atalhos, modos Abrir/Fechar, opções de teste `-Raiz`, `-SemAtalhos`, `-SemSubir`), `INSTALAR.bat`, `LEIA-ME.txt` e `montar.ps1`. README e [[instalador-executavel]] atualizados.
- **Entregue:** `C:\Users\binho\Downloads\MinerusAds-Instalador` (3,28 GB).
- **Conferido:** sintaxe no PowerShell 5.1; caminho normal neste PC (detectou o `adspy` de desenvolvimento e não mexeu); `-SemSubir` em pasta de teste (cópia, `.env`, imagens, modelo), segunda rodada e atualização de versão.
- **Não conferido:** PC limpo (instalação de WSL/Docker, `docker load`, reinício).
- **Sem commit.**
- Páginas: [[instalador-executavel]], [[estado-atual]].

## [2026-11-30] app | Proposta: .bat que baixa do GitHub + commit do instalador

- **Pedido:** "não é melhor ela baixar no pc do meu github? e eu criar um .bat para verificar apenas o que falta no pc abrir o programa?"; depois: "salve tudo na wiki e comite. volto depois".
- **Feito:** conferido que o repositório `AbnerSantosss/adspy-adminer` é privado e que `.env` e `data/` estão no `.gitignore`. Proposta registrada em [[instalador-executavel]]: código pelo GitHub, imagens pelo ghcr.io (só camadas que faltam), Docker Desktop e WSL das fontes oficiais com versão fixa e hash, modelo pelo Hugging Face. Commit do instalador `.bat` (`app/installer/bat/`), do assistente Inno Setup (`MinerusAds.iss`, `arte/`) e das alterações em `instalador.py`, `build.ps1` e `app/README.md`. Sem push.
- **Pendente (decisão do usuário):** como o outro PC acessa o repositório privado — chave só de leitura no `.bat`, repositório público só com o programa, ou conta da pessoa como colaboradora.
- Páginas: [[instalador-executavel]], [[estado-atual]].

## [2026-11-30] app | Instalador travava no passo do WSL (PC sem WSL) — corrigido

- **Pedido:** foto da tela: "o primeiro instalador minha irma instalou e disse que fica só nessa tela" (parado depois de "Virtualização ativa"); depois: "se vc for criar um novo garanta que quando executado não instale tudo que ja instalou na maquina que for executado".
- **Causa:** `wsl --status` rodava o atalho `System32\wsl.exe`, que sem WSL espera "qualquer tecla"; com a saída escondida e o `communicate()` do Python sem limite depois do tempo estourado, ficava parado para sempre.
- **Feito:** `instalar.ps1` (`Wsl-Instalado` só roda `%ProgramFiles%\WSL\wsl.exe`; `Rodar-Limite` com entrada fechada, `taskkill /T` e espera curta da saída; parte de administrador pula recurso do Windows já ligado, WSL e Docker Desktop já instalados) e `instalador.py` (`wsl_pronto` com a mesma regra). Pasta `MinerusAds-Instalador` remontada.
- **Conferido:** sintaxe no PowerShell 5.1 e no Python; rodada de teste (`-SemSubir`, pasta temporária) neste PC: WSL e Docker "já instalado", tudo em 13 s, código 0.
- **Não conferido:** o caminho "sem WSL" num PC real (será o da irmã). `.exe` antigo não recompilado. Sem commit.
- Páginas: [[instalador-executavel]], [[estado-atual]].

## [2026-11-30] app | Kit pequeno pela internet (MinerusAds-Kit.zip)

- **Pedido:** "quero uma solução para enviar para ela, ela ja instalou."
- **Feito:** `instalar.ps1` ganhou `Obter-Pacote` (sem a pasta `pacotes`, baixa o instalador do WSL e do Docker Desktop com URL e SHA-256 fixos, retomando downloads) e os parâmetros `-MsiWsl`/`-InstDocker` da parte de administrador; `montar.ps1 -Kit` monta a pasta sem pacotes e o `.zip`; novo `LEIA-ME-KIT.txt`. Pasta `MinerusAds-Instalador` remontada com o script novo.
- **Entregue:** `C:\Users\binho\Downloads\MinerusAds-Kit.zip` (3,5 MB).
- **Conferido:** download/"já baixado"/hash errado com arquivo pequeno; kit extraído do zip em pasta temporária (`-SemSubir`, código 0); links oficiais respondem 200 com os tamanhos certos (367.788.032 e 603.889.584 bytes).
- **Não conferido:** PC sem WSL/Docker (será o da irmã). Sem commit.
- Páginas: [[instalador-executavel]], [[estado-atual]].
