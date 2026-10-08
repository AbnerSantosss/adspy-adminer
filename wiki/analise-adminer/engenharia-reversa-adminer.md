---
tipo: tecnico
atualizado: 2026-09-27
tags: [engenharia-reversa, scraping, crowdsourcing, crawler, meta-ad-library, graphql, chrome-extension]
fontes: [https://adminer.pro/, analise-tecnica-de-rede, reverse-engineering-adspy]
---

# Engenharia Reversa do Adminer.pro: Como Funciona por Debaixo dos Panos

> [!WARNING] Revisado pelo PRD em 2026-09-28 — ver [[prd-adspy-proprio]] §5
> - A API oficial entrega anúncios comerciais **apenas da UE e Reino Unido**; no Brasil, só políticos.
> - A coleta atual da biblioteca passa pelo GraphQL interno, não mais por `async/search_ads`.
> - `collation_count` conta anúncios quase idênticos agrupados, não conjuntos de anúncios.
> - Esta página descreve uma **hipótese** de como o Adminer funciona, montada a partir de material público; não foi confirmada pela empresa.
> - O que as fontes oficiais confirmam está em [[como-a-adminer-funciona]]. Detalhes internos desta página (nomes de endpoint, filas, hash de mídia) continuam sendo suposição.

Ao analisar a operação do Adminer.pro e de plataformas semelhantes (AdSpy, Dropispy, Foreplay), descobre-se que uma ferramenta de espionagem de anúncios **nunca depende de um único método de coleta**. Ela utiliza uma **arquitetura híbrida de dois motores (Dual-Engine Ingestion)** complementada por uma **esteira de enriquecimento de dados em tempo real**.

```mermaid
flowchart TD
    subgraph "Motor 1: Crawlers Centralizados"
        C1[Meta Ad Library Scrapers] --> |Requisições Async / GraphQL| B1[Pool de Proxies Residenciais]
        B1 --> |Coleta de Anúncios Ativos| Q[Fila de Ingestão de Anúncios - RabbitMQ/Redis]
    end

    subgraph "Motor 2: Crowdsourcing via Extensão"
        E1[Usuários Navegando no Facebook] --> |Adminer Extractor Extensão| E2[Interceptador de Feed GraphQL]
        E2 --> |Métricas Reais: Likes, Comentários, Post ID| Q
    end

    subgraph "Esteira de Enriquecimento de Dados"
        Q --> W[Workers de Processamento]
        W --> |1. Baixar Criativo| S3[Storage S3 / CDN - Vídeos MP4 e Imagens]
        W --> |2. Visitar Landing Page| LP[Crawler Headless de URL Destino]
        LP --> |Detecção| DET[Checkout: CartPanda, Yampi, Shopify<br/>VSL: PandaVideo, VTurb<br/>Pixels: Meta, TikTok]
        W --> |3. Calcular Métricas de Escala| CALC[Algoritmo de Escala & Collation]
    end

    subgraph "Banco de Dados & Interface"
        DET --> DB[(PostgreSQL + ElasticSearch/Meilisearch)]
        CALC --> DB
        DB --> API[API REST / GraphQL]
        API --> UI[Dashboard Web do Usuário]
    end
```

---

## 1. O Dilema da Meta Ad Library Oficial vs. Scraping Assíncrono

A Meta oferece formalmente a **Ad Library API** (`graph.facebook.com/vX.X/ads_archive`), porém essa API tem 3 limitações fatais para qualquer AdSpy comercial:
1. **Foco quase exclusivo em anúncios políticos/questões sociais**: O acesso total a anúncios comerciais é restrito geograficamente (União Europeia via regras do DSA) e exige aprovações complexas de contas empresariais.
2. **Sem dados de engajamento social**: A API da Meta **nunca** retorna quantas curtidas, comentários ou compartilhamentos um anúncio comercial recebeu.
3. **Limites severos de taxa (Rate Limits)**: 200 a poucas centenas de requisições por hora por token, inviabilizando varreduras massivas de milhões de anúncios.

### Como o Adminer contorna isso no Backend:
O Adminer e ferramentas equivalentes consultam o endpoint **interno e assíncrono** da própria interface web da Biblioteca de Anúncios da Meta:
- **Endpoint interno**: `https://www.facebook.com/ads/library/async/search_ads/`
- **Método**: Requisições POST enviadas com `curl_cffi` ou clientes HTTP que emulam a assinatura TLS de navegadores reais (JA3/JA4 fingerprinting).
- **Dados retornados**:
  - `collation_id` e `collation_count`: Informa quantas instâncias e variações ativas desse mesmo anúncio estão no ar simultaneamente.
  - `snapshot_url`: URL do iframe que renderiza o criativo exato, texto e links.
  - `publisher_platform`: Facebook, Instagram, Messenger, Audience Network.
  - `start_date` / `end_date`: Carimbo exato de início de veiculação.
  - `page_id` e `page_name`: Dados do anunciante.

---

## 2. O Segredo do Crowdsourcing: A Extensão Chrome (Adminer Extractor)

O segundo motor — e o mais brilhante do ponto de vista de engenharia — é a **extensão de navegador**:

### Por que a extensão é crucial?
1. **Captura o que nenhum crawler comum consegue**: Enquanto navega no feed pessoal, o Facebook entrega anúncios hiper-segmentados, com **métricas sociais vivas**: número real de likes, comentários recentes, sentimentos e o link direto do post (`permalink`).
2. **IPs residenciais limpos e descentralizados**: Cada usuário com a extensão instalada atua involuntariamente como um nó de coleta de dados sem custo de proxies.
3. **Detecção de Criativos Ocultos**: Anúncios que ainda não foram catalogados em buscas públicas por palavras-chave na biblioteca são capturados no exato instante em que entram na timeline do usuário.

### Como a extensão opera internamente:
- Intercepta chamadas de rede no navegador (via `chrome.webRequest` ou sobrescrevendo `window.fetch`/`XMLHttpRequest`) destinadas ao endpoint `https://www.facebook.com/api/graphql/`.
- Quando o feed entrega um objeto do tipo `SponsoredFeedUnit` ou contendo `sponsored_data`, a extensão extrai:
  - Texto do criativo (message).
  - URL do vídeo (em formato MP4 de alta taxa de bits) ou imagem em alta resolução.
  - URL de destino do anúncio (com os parâmetros de UTM).
  - Reações (total_count, top_reactions).
  - Total de comentários e compartilhamentos.
- Envia esse payload formatado para a API central do Adminer via `POST /api/v1/ads/ingest`.

---

## 3. O Pipeline de Enriquecimento da Landing Page (URL Destino)

Assim que o anúncio é capturado, o link de destino não é apenas guardado como uma string; ele entra em uma fila de **Crawling de Funil**:

1. **Rastreamento de Redirecionamento (Redirect Follower)**: Anúncios frequentemente passam por encurtadores (`bit.ly`, cloakers ou domínios de pré-venda). O worker segue os redirecionamentos HTTP 301/302 até atingir a URL canônica final.
2. **Inspeção de Assinaturas de Checkout**:
   - Analisa o HTML, atributos `action` de formulários e scripts injetados.
   - Detecta: `Shopify` (`cdn.shopify.com`), `CartPanda` (`cartpanda.com`), `Yampi` (`yampi.io`), `WooCommerce`, `Kiwify`, `Hotmart`, etc.
3. **Inspeção de Players de VSL**:
   - Procura por tags `<script>` e `<iframe>` de serviços especializados de vídeo de alta retenção: `scripts.pandavideo.com.br`, `cdn.vturb.com.br`, `fast.wistia.net`, `player.vimeo.com`.
4. **Extração de Pixels**:
   - Identifica os IDs dos Pixels da Meta (`fbq('init', 'ID')`), TikTok Pixel e Google Tag Manager instalados na página.

---

## 4. Algoritmo de Agrupamento e Deduplicação

Para transformar milhões de anúncios em uma lista inteligível de produtos vencedores:
- **Hashing de Mídia (Perceptual Hash / pHash)**: Dois anunciantes diferentes podem estar rodando o mesmo vídeo do AliExpress com textos ligeiramente alterados. O Adminer calcula o hash perceptual da imagem ou do primeiro frame do vídeo para agrupar criativos idênticos.
- **Normalização de Domínio**: Agrupa todos os anúncios que apontam para o mesmo domínio ou slug de produto (ex: `lojaexemplo.com.br/products/removedor-de-cravos-ultrasonico`).
- **Mapeamento de Escala**: A contagem de quantos anúncios ativos apontam para a mesma oferta determina o **Score de Escala**.

---

## 5. Conexões na Wiki

- Como replicar essa arquitetura para uso próprio: [[arquitetura-sistema-proprio]]
- Detalhes de implementação do scraper de Ad Library: [[extracao-meta-ads-library]]
- Criação da extensão própria: [[extensao-chrome-captura-feed]]
- Lógica matemática de identificação de anúncios escalando: [[algoritmo-deteccao-escala-em-alta]]
- Módulo de crawler de landing pages e checkouts: [[enriquecimento-funil-e-checkout]]
