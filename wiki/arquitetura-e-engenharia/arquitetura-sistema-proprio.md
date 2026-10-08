---
tipo: tecnico
atualizado: 2026-09-27
tags: [arquitetura, microservicos, uso-proprio, scraping, fast-api, postgresql, nextjs]
fontes: [engenharia-de-software, benchmark-adspy]
---

# Arquitetura do Sistema Próprio de AdSpy e Mineração

> [!WARNING] Revisado pelo PRD em 2026-09-28 — ver [[prd-adspy-proprio]] §10 e §13
> - Roda **somente no PC** via Docker; a VPS pessoal é plano B para bloqueio de IP ou coleta 24 h.
> - Novos componentes: **snapshots diários**, **monitor de concorrentes**, **recuperação de atraso** ao ligar o PC e **resumo diário por e-mail**.
> - Fila com ARQ (no lugar de Celery); sem motor de busca separado.
> - Mídia baixada de forma seletiva (watchlist, favoritos ou score ≥ 50), com cota de disco.

Esta página estabelece o desenho arquitetural para o desenvolvimento de uma **ferramenta própria de inteligência de anúncios (estilo Adminer.pro)**, otimizada especificamente para **uso pessoal/equipe interna**. 

Ao projetar para uso próprio (e não para um SaaS aberto com dezenas de milhares de clientes simultâneos), eliminamos custos astronômicos com frotas de proxies massivos e servidores distribuídos caros, priorizando **eficiência, precisão, baixo custo e automação local**.

---

## 1. Visão Geral da Arquitetura (Topologia)

```mermaid
graph TD
    subgraph "Camada de Ingestão (Data Collection)"
        Ext[Extensão Chrome Pessoal<br/>Interceptação de Feed] --> |HTTP POST /api/ingest/feed| API[Backend API - FastAPI / Node]
        Cron[Agendador de Tarefas / Celery / Cron] --> |Dispara Varreduras| Scrap[Scraper Assíncrono Meta Library<br/>curl_cffi / Playwright]
        Scrap --> |JSON Bruto de Anúncios| API
    end

    subgraph "Fila de Processamento & Workers"
        API --> Redis[(Redis Queue)]
        Redis --> W1[Worker de Enriquecimento de LP<br/>Detecção Checkout/VSL]
        Redis --> W2[Worker de Download de Mídia<br/>MP4 e Thumbnails]
        Redis --> W3[Worker de Métricas & Escala<br/>Cálculo do Score]
    end

    subgraph "Camada de Persistência & Storage"
        W1 & W2 & W3 --> DB[(PostgreSQL + pgvector / Full-Text)]
        W2 --> MinIO[(Storage Local / S3 / MinIO<br/>Criativos em MP4)]
    end

    subgraph "Camada de Visualização & Consumo"
        DB --> API
        API --> WebUI[Dashboard Web Interativo<br/>Next.js 15 / React / Tailwind]
        WebUI --> User((Você / Operador))
    end
```

---

## 2. Componentes do Sistema

### 1. Ingestão Híbrida Inteligente
Como o sistema é para uso pessoal, a combinação de duas fontes fornece 100% da cobertura necessária com custo quase zero de infraestrutura:
- **A. Coleta Ativa por Palavras-Chave e Nichos (Backend Scraper)**:
  - Scripts que rodam periodicamente (ex: 2 a 3 vezes ao dia ou sob demanda).
  - Consultam o endpoint assíncrono da Meta Ad Library para termos quentes: `"frete gratis"`, `"desconto exclusivo"`, `"compre 1 leve 2"`, `"pagamento na entrega"`, `"link na bio"`, `"últimas unidades"`.
  - Captura os anúncios com **múltiplas versões ativas** (`collation_count >= 3`).
- **B. Coleta Passiva no Navegador (Extensão Pessoal)**:
  - Extensão leve instalada no seu Chrome/Brave diário.
  - Enquanto você ou sua equipe navega no Facebook, a extensão filtra posts orgânicos, exibe apenas anúncios e envia os metadados reais (com likes e comentários reais) para o seu backend.

### 2. Mensageria e Fila de Trabalho (Redis / Celery ou BullMQ)
Para evitar que requisições de scraping travem o dashboard:
- As tarefas de raspagem de URLs de destino (Landing Pages) e download de criativos são colocadas em uma fila assíncrona.
- Se uma página de destino demorar 10 segundos para responder ou estiver temporariamente fora do ar, o worker tenta novamente com timeout e não afeta o restante do sistema.

### 3. Motor de Enriquecimento de Funil
O worker recebe o link de destino (`link_url`) do anúncio e executa:
1. Resolução de redirecionamento (descobre o domínio real da loja ou página de VSL).
2. Download e parse do HTML.
3. Classificação automática via regex/assinaturas para identificar:
   - Plataforma de Checkout (`Shopify`, `CartPanda`, `Yampi`, `WooCommerce`, `Kiwify`, `Hotmart`, etc.).
   - Player de VSL (`PandaVideo`, `VTurb`, `Wistia`).
   - Pixels de Rastreamento (Meta Pixel ID, TikTok Pixel ID).
4. Gravação dos dados higienizados no PostgreSQL.

### 4. Storage de Criativos (Local ou Object Storage)
- **Problema**: A Meta expira links diretos de CDN de vídeo após alguns dias ou semanas.
- **Solução**: Quando um anúncio atinge o status de "Escalando" ou for favoritado, o worker faz o download do arquivo `.mp4` para um storage local (ou bucket S3/Cloudflare R2 gratuito de até 10GB).
- Isso garante que você nunca perca o criativo minerado, mesmo que o anunciante original pause a campanha.

### 5. Dashboard Web (Interface do Usuário)
- Uma aplicação moderna estilo Adminer/Foreplay:
  - **Grade de Anúncios (Masonry Grid)**: Cards exibindo o vídeo/imagem com autoplay ao passar o mouse.
  - **Filtros Laterais Rápidos**: Dias ativo, Checkout, VSL, Tipo de Mídia, Palavras-chave.
  - **Aba "Quentes / Escalando"**: Ordenada automaticamente pelo Score de Escala.
  - **Esteira de Testes (Kanban)**: Arraste anúncios e produtos para testar na sua própria loja.
  - **Botão de 1 Clique**: Download do MP4, cópia do texto e link da página do concorrente.

---

## 3. Estimativa de Recursos e Custos para Uso Próprio

Diferente de um SaaS comercial que exige milhares de dólares mensais, a arquitetura para **uso próprio** pode rodar com:

| Recurso | Opção Recomendada | Custo Estimado |
| :--- | :--- | :--- |
| **Servidor / Backend** | VPS simples (ex: Hetzner / DigitalOcean / Contabo 4 vCPU, 8GB RAM) ou rodando localmente no seu PC (Docker) | R$ 30 - 80 / mês (ou R$ 0 local) |
| **Banco de Dados** | PostgreSQL rodando em Docker no próprio VPS | R$ 0 |
| **Fila & Cache** | Redis rodando em Docker | R$ 0 |
| **Proxies para Scraping** | Proxies residenciais sob demanda (apenas pay-per-GB, ex: IPRoyal / Webshare / BrightData pay-as-you-go) | R$ 25 - 50 / mês (apenas para consultas externas) |
| **Armazenamento de Mídia** | Cloudflare R2 (10 GB grátis, sem taxa de saída) ou Disco Local | R$ 0 |
| **Extensão Chrome** | Extensão em modo desenvolvedor (descompactada) | R$ 0 |
| **TOTAL** | Operação completa de alta capacidade | **< R$ 100 / mês** |

---

## 4. Conexões na Wiki

- Especificação do scraper da Meta: [[extracao-meta-ads-library]]
- Especificação da extensão de feed: [[extensao-chrome-captura-feed]]
- Lógica de cálculo dos criativos em alta: [[algoritmo-deteccao-escala-em-alta]]
- Mapeamento e extração de checkouts e VSL: [[enriquecimento-funil-e-checkout]]
- Tecnologias e bibliotecas exatas: [[stack-tecnologica-recomendada]]
- Modelo físico do banco de dados: [[modelagem-banco-de-dados]]
- Plano de execução passo a passo (MVP): [[roadmap-desenvolvimento-mvp]]
