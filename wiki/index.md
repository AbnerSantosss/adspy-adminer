---
tipo: index
atualizado: 2026-10-11
---

# Wiki — Clone Adminer / AdSpy Próprio (Inteligência de Meta Ads)

Esta wiki é a base de conhecimento central, persistente e estruturada contendo o **estudo aprofundado de engenharia reversa do [Adminer.pro](https://adminer.pro/)** e a **especificação técnica completa para o desenvolvimento da nossa própria plataforma de inteligência de anúncios (Meta Ads & Dropshipping)** para **uso pessoal**.

O objetivo do projeto é minerar anúncios do Meta Ads em tempo real, identificar ofertas e produtos que estão sendo **escalados no tráfego pago**, monitorar concorrentes, extrair criativos em alta definição (vídeos MP4) e estruturar uma esteira de testes sem custos de assinaturas comerciais externas.

---

## 🗺️ Mapa de Navegação da Wiki

### 0. Documento de Produto
- [[prd-adspy-proprio]] — **PRD v1.0**: objetivos, requisitos por módulo, score v2, mudanças no modelo de dados, fases de entrega e riscos. Contém a revisão crítica que corrige premissas das demais páginas.

- [[estado-atual]] — **Ponto de retomada**: onde o trabalho parou, decisões do usuário e próximos passos. Ler logo após o index e o log.

- [[log]] — **Histórico cronológico** de tudo o que foi feito, com pedido, ações e entregas.

### 0.0 App construído (Fases 1 a 5 em 04/10/2026, Fase 6 em 07/10/2026) — **o que existe hoje**
O código está em `app/` (guia de uso em `app/README.md`). Interface em http://127.0.0.1:8000 com `docker compose up -d` dentro de `app/`.
- [[app-construido-guia-e-arquitetura]] — Como ligar e usar, os 4 contêineres, mapa do código, o que cada tela faz, fluxo de ponta a ponta, operação (backup, e-mail, bloqueio).
- [[instalador-executavel]] — **Instalador executável (16/10/2026; renomeado em 20/11/2026).** `MinerusAds.exe` para passar a um amigo: confere Windows/WSL 2/Docker Desktop, instala o que faltar, copia o app embutido, cria o `.env`, sobe tudo e abre o navegador; como gerar com `app/installer/build.ps1`; o que foi e o que não foi testado; quem instalou com o nome antigo continua na pasta `AdminerAbner`.
- [[identidade-visual-minerus]] — **Identidade visual Minerus Ads (19/11/2026, revista em 29/11/2026).** Nome, logo, paleta preto azulado + neon teal, Montserrat nos títulos, cartões, celular; seção 9: banner com foto realista por tela, título e botões em vidro fosco, seções com fundo minimalista e slides novos da Visão geral.
- [[layout-atual]] — **Layout atual do app (revisto em 11/10/2026).** Esqueleto, medidas, cores, letras, cada tela, o que foi resolvido dos 11 achados e das pendências T1 a T13, a segunda rodada de correções e o que continua aberto.
- [[aba-para-modelar]] — **Tela "Para modelar" (09/10/2026).** Criativos com alta chance de modelar e vender: nota de modelagem 0–100 (vende até 60 + dá para modelar até 40), um por produto, abas Todos/Prontos agora, filtros, o que falta em cada cartão.
- [[resultado-fase-6-execucao]] — **Resultado da Fase 6 (07/10/2026).** Entregas por bloco (mercados, Em alta, alcance da Meta, página de venda e lojas, filtros), verificação, dados reais da coleta internacional, pontos de atenção e o que ficou aberto.
- [[resultado-fases-1-a-5-execucao]] — Resultado da execução: testes e verificações, hipóteses H1–H7 e medidas, pendências (do usuário e técnicas), desvios do plano e incidente.

### 0.1 Plano de Execução v2 (04/10/2026) — **base atual para construir o app**
Onde estas páginas e as seções 2 e 3 abaixo divergirem, **valem estas**.
- [[plano-de-implementacao]] — **Comece por aqui.** Roteiro tarefa por tarefa (fases F1 a F6), regras para a IA executora, palavras-chave semente, registro das hipóteses.
- [[plano-v3-paises-em-alta-engajamento-ux]] — **Plano v3 / F6 (07/10/2026), executado no mesmo dia.** Auditoria do app pronto + tarefas: mercados internacionais (EUA e LATAM primeiro, Europa depois), "Em alta" real, engajamento honesto (faixa de impressões), página de venda e lojas vencedoras, UX dos filtros.
- [[plano-v4-inteligencia-de-oportunidades]] — **Plano v4 (18/10/2026), em execução.** Opportunity Score explicável, categorias prioritárias (desempenho masculino, calvície, emagrecimento), precificação com CPA máximo e lucro mínimo de R$ 30, IA com veredito e adaptação para o Brasil, aba Recomendados, UX de estados. Auditorias: [[auditoria-arquitetura]], [[auditoria-filtros-produtos]], [[auditoria-ia]], [[auditoria-ux]]. Entregas: [[t0-fundacao]], [[t1-oportunidade]], [[t2-ia]], [[t3-ux-base]], [[t4-telas]], [[miniaturas-sob-demanda]], [[movimento-hyperframes]], [[movimento-aplicado]].
- [[plano-v5-nichos-sensiveis]] — **Plano v5 (23/10/2026), aplicado em 23/10/2026** (tela `/sensiveis`). Relatórios: [[entrega-N0]], [[entrega-N1]], [[entrega-N1b]], [[entrega-N2]], [[entrega-N3]], [[entrega-N4]], [[entrega-N5a]], [[entrega-N5b]] e a revisão final [[entrega-N6]]; rotas em [[contrato-api]]. Área própria só de nichos sensíveis (impotência/desempenho masculino, próstata, calvície, emagrecimento e outros nichos black de saúde) no Brasil e em mais 14 países: léxico único no banco em 6 idiomas com anti-disfarce, classificação por nicho e subnicho, tipo de funil (inclusive WhatsApp, infoproduto e telemedicina), coleta com fatia própria e bola de neve por anunciante, mais de 20 filtros com contagem, visão "Lá fora × Brasil", bandeiras de risco e roteiro em conformidade. Semente do léxico: [[dicionario-nichos-sensiveis]].
- [[plano-v6-proposta-brasil-shopee-video-ia]] — **Plano v6 (22/11/2026), proposta que deu origem ao plano de execução aprovado em 23/11/2026** (a Shopee por API e o Mercado Livre saíram; ver [[plano-v6-execucao]]). Seis melhorias em ordem: fornecedor na Shopee pela API de afiliados (custo real e vendidos no Brasil), kit "vídeo novo com IA" com IA que vê o vídeo, filtro "Pronto para o Brasil", prova de loja (catálogo Shopify e tráfego do site), demanda no Brasil (tendências do Mercado Livre) e recalibragem da nota. Nada implementado.
- [[plano-v6-execucao]] — **Plano v6, execução (22/11/2026), aprovado em 23/11/2026 e em andamento.** Como e em que ordem: E0 chave de IA com botão que carrega os modelos (**feita em 23/11/2026**), pedidos novos (N3 mais deste anunciante, N4 aba "Escalando agora" e N1 botão "Atualizar", **feitos em 23/11/2026**; N2 nichos sensíveis mais precisos), E1 kit de prompts de vídeo com IA, E2 IA que vê o vídeo, E3 ficha do fornecedor da Shopee preenchida à mão, sem credencial, E4 filtro Pronto para o Brasil, E5 prova de loja, E7 nota. E6 (Mercado Livre) retirada; E8 (gerar clipes) adiada. Traz os arquivos de cada etapa, o que trava cada uma e as decisões do usuário.
- [[plano-v7-escalando-e-digitais]] — **Plano v7 (29/11/2026), executado no mesmo dia.** Coleta puxada para EUA e França (dicionário em francês, 168 palavras), visão "Escalando agora" em `/sensiveis` com nota de modelar e vender rápido por país, e seção nova "Produtos digitais" (`/digitais`): o que já é ebook e o que vira ebook.
- [[analise-critica-e-decisoes-v2]] — Revisão do projeto: sete problemas encontrados, decisões novas (criativo no centro, stack simplificada), hipóteses H1–H7.
- [[criativos-campeoes-e-modelagem]] — O método: produto → criativo → anúncio, sinais de venda, selos, nota do criativo, temperatura do produto, Bancada de Modelagem.
- [[plano-backend]] — Banco de dados (DDL), coletor, ingestão, funil, mídia, notas, transcrição e IA, fila de tarefas, API.
- [[plano-frontend]] — Stack, componentes e todas as telas (Hoje, Criativos, dossiê/bancada, Quentes, Concorrentes, Coleções, Esteira, Coleta, Configurações).

### 1. Análise da Plataforma Concorrente (Adminer.pro)
- [[como-a-adminer-funciona]] — O que as fontes oficiais confirmam sobre a origem dos dados da Adminer e o que isso muda no nosso projeto.
- [[o-que-e-o-adminer-pro]] — Visão geral da plataforma, público-alvo, proposta de valor e diferenciais frente aos concorrentes internacionais (AdSpy, Dropispy, Foreplay).
- [[funcionalidades-e-recursos]] — Dissecação de todos os módulos: Biblioteca de Anúncios, Aba Quentes, Score IA, Extensão Adminer Extractor, Análise de Funil e Esteira de Testes.
- [[engenharia-reversa-adminer]] — Como a ferramenta opera por debaixo dos panos: arquitetura híbrida de dois motores (crawlers centrais + crowdsourcing via extensão) e pipeline de enriquecimento.
- [[filtros-e-metricas-chave]] — As 3 leis da mineração de tráfego pago, filtros essenciais (dias ativo, duplicações/conjuntos, checkouts e players de VSL) e receitas práticas de busca.

### 2. Arquitetura e Engenharia do Sistema Próprio
- [[arquitetura-sistema-proprio]] — Topologia e diagrama de microsserviços otimizados para uso próprio: Ingestão, Fila Redis, Workers, Storage de Mídia e Dashboard Web.
- [[extracao-meta-ads-library]] — Engenharia reversa da Meta Ad Library (`async/search_ads`), payload de requisições, evasão de WAF com `curl_cffi` e extração de `collation_count`.
- [[extensao-chrome-captura-feed]] — Arquitetura da Extensão Chrome Manifest V3: modo Turbo Feed (oculta posts orgânicos), auto-scroll inteligente e captura de métricas sociais vivas (curtidas, comentários, compartilhamentos).
- [[algoritmo-deteccao-escala-em-alta]] — A fórmula matemática e os pesos do **Score de Escala (0 a 100)** para alimentar a **Aba Quentes** com produtos em pico de tração.
- [[enriquecimento-funil-e-checkout]] — Worker de inspeção de landing pages: resolução de redirecionamentos, download de criativos MP4 e detecção de checkouts (Shopify, CartPanda, Yampi, Kiwify) e VSLs (PandaVideo, VTurb).
- [[interface-biblioteca-e-modal-produto]] — Especificação da interface da biblioteca de anúncios em alta, seletor de países (Brasil/EUA), busca por palavras-chave e Modal de Detalhes 360° do Produto com Termômetro (°C).
- [[stack-tecnologica-recomendada]] — Seleção tecnológica pragmática e de baixo custo (< R$ 100/mês): Python FastAPI, PostgreSQL, Redis, Next.js 15, Tailwind e Cloudflare R2 / MinIO.

### 3. Guias de Implementação e Código
- [[roadmap-desenvolvimento-mvp]] — Plano de ação faseado do zero ao MVP operacional em 5 etapas sequenciais.
- [[modelagem-banco-de-dados]] — Esquema relacional DDL completo em PostgreSQL (`ads`, `advertisers`, `landing_pages`, `test_pipeline`) com índices otimizados para busca rápida.
- [[scripts-e-snippets-de-codigo]] — Códigos prontos para copiar e executar: Scraper da Meta em Python, Analisador de Landing Page, Extensão Chrome, Endpoint FastAPI e Componentes React do Card e Modal.

- [[resultado-fase-0-coleta]] — Resultado do teste real de coleta (Fase 0): números, estrutura dos dados e lições.

### 4. Referências e Fontes
- [[links-e-fontes-pesquisadas]] — Catálogo de links oficiais do Adminer, repositórios open-source no GitHub (`MetaAdsCollector`, `curl_cffi`, Apify) e documentações técnicas.
- [Especialista em Docker](<../../Especialistas/05 - Especialista em Docker/wiki/index.md>) — Wiki irmã (fora deste vault) com Docker Desktop no Windows, Compose, Postgres, Playwright em contêiner, backup, limpeza de disco e o caso deste app (`casos/adspy-adminer-abner`). Criada em 11/10/2026.

---

## 📊 Status da Wiki
- **Total de Páginas**: 15 páginas técnicas e conceituais + 6 páginas de Plano de Execução (v2 e v3) + 3 páginas do App Construído + PRD + Estado Atual + Index e Log
- **Páginas históricas (não usar como base de código)**: [[arquitetura-sistema-proprio]], [[stack-tecnologica-recomendada]], [[modelagem-banco-de-dados]], [[interface-biblioteca-e-modal-produto]], [[algoritmo-deteccao-escala-em-alta]], [[roadmap-desenvolvimento-mvp]], [[scripts-e-snippets-de-codigo]], [[extracao-meta-ads-library]]
- **Fontes Analisadas e Ingeridas**:
  - `https://adminer.pro/`
  - `https://adminer.pro/dropshipping`
  - `https://adminer.pro/blog`
  - Repositórios de engenharia reversa da Meta Ad Library no GitHub
  - Documentação do Chrome Extensions Manifest V3
  - Padrões de detecção de checkouts brasileiros (Yampi, CartPanda, Kiwify) e VSLs (PandaVideo, VTurb)
- **Última Atualização**: 2026-10-16
