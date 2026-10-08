---
tipo: tecnico
atualizado: 2026-09-27
tags: [banco-de-dados, postgresql, ddl, schema, sql, indices, modelagem]
fontes: [engenharia-de-software, postgresql-docs]
---

# Modelagem de Banco de Dados Relacional (PostgreSQL)

> [!WARNING] Esquema ampliado em 2026-09-28 — ver [[prd-adspy-proprio]] §9.1
> - Tabelas novas: `offers`, `ad_snapshots`, `entity_daily_stats`, `competitors`, `competitor_pages`, `tracked_keywords`, `scrape_runs`, `media_assets`, `tech_signatures`.
> - `ads`: novos campos `country`, `headline`, `publisher_platforms`, `offer_id`, `first_seen_at`, `last_seen_at`, `score_breakdown`; `start_date` passa a aceitar nulo.
> - `landing_pages`: novos campos `price`, `currency`, `cloaker_suspect`.
> - `test_pipeline` passa a apontar para `offer_id`.
> - O DDL abaixo ainda é o original e será reescrito na Fase 1.

Esta página apresenta o esquema físico completo de banco de dados para a plataforma própria de AdSpy. O modelo foi projetado para suportar **altíssima velocidade de filtragem**, desduplicação nativa por hashes e persistência estruturada de criativos, métricas e páginas de destino.

---

## 1. Diagrama Entidade-Relacionamento (ERD)

```mermaid
erDiagram
    ADVERTISERS ||--o{ ADS : veicula
    LANDING_PAGES ||--o{ ADS : recebe_trafego
    ADS ||--o{ TEST_PIPELINE : adicionado_a

    ADVERTISERS {
        bigint id PK
        varchar page_id UK
        varchar page_name
        varchar profile_picture_url
        varchar fanpage_url
        timestamp created_at
    }

    LANDING_PAGES {
        uuid id PK
        varchar url_hash UK
        text raw_url
        text canonical_url
        varchar domain
        varchar title
        varchar checkout_platform
        varchar vsl_player
        varchar meta_pixel_id
        varchar tiktok_pixel_id
        timestamp last_checked_at
    }

    ADS {
        uuid id PK
        varchar ad_archive_id UK
        varchar collation_id
        integer collation_count
        bigint advertiser_id FK
        uuid landing_page_id FK
        text ad_text
        varchar cta_text
        varchar media_type
        text raw_media_url
        text local_media_url
        text thumbnail_url
        integer likes_count
        integer comments_count
        integer shares_count
        timestamp start_date
        boolean is_active
        varchar source
        numeric scaling_score
        jsonb raw_metadata
        timestamp created_at
        timestamp updated_at
    }

    TEST_PIPELINE {
        uuid id PK
        uuid ad_id FK
        varchar stage
        text notes
        varchar priority
        timestamp created_at
    }
```

---

## 2. Script DDL Completo (Pronto para Execução no PostgreSQL)

Execute este script no seu banco de dados PostgreSQL para criar todas as tabelas, extensões e índices otimizados:

```sql
-- 1. Habilitar extensões úteis
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm"; -- Permite busca textual ultra-rápida por similaridade

-- 2. Tabela de Anunciantes (Páginas do Facebook / Perfis)
CREATE TABLE IF NOT EXISTS advertisers (
    id BIGSERIAL PRIMARY KEY,
    page_id VARCHAR(100) UNIQUE NOT NULL,
    page_name VARCHAR(255) NOT NULL,
    profile_picture_url TEXT,
    fanpage_url TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- 3. Tabela de Landing Pages e Funis
CREATE TABLE IF NOT EXISTS landing_pages (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    url_hash VARCHAR(64) UNIQUE NOT NULL, -- SHA-256 da URL canônica para desduplicação
    raw_url TEXT NOT NULL,
    canonical_url TEXT NOT NULL,
    domain VARCHAR(255) NOT NULL,
    title VARCHAR(500),
    checkout_platform VARCHAR(50), -- CartPanda, Yampi, Shopify, WooCommerce, Kiwify, etc.
    vsl_player VARCHAR(50),        -- PandaVideo, VTurb, Wistia, Vimeo, YouTube, None
    meta_pixel_id VARCHAR(100),
    tiktok_pixel_id VARCHAR(100),
    is_active BOOLEAN DEFAULT TRUE,
    last_checked_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- 4. Tabela Principal de Anúncios (Ads)
CREATE TABLE IF NOT EXISTS ads (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    ad_archive_id VARCHAR(100) UNIQUE, -- ID único na Meta Ad Library (quando disponível)
    collation_id VARCHAR(100),        -- ID de agrupamento da Meta
    collation_count INTEGER DEFAULT 1, -- Quantidade de duplicações ativas deste criativo
    advertiser_id BIGINT REFERENCES advertisers(id) ON DELETE SET NULL,
    landing_page_id UUID REFERENCES landing_pages(id) ON DELETE SET NULL,
    
    -- Conteúdo do Criativo
    ad_text TEXT,
    cta_text VARCHAR(100),
    media_type VARCHAR(20) DEFAULT 'video', -- video, image, carousel
    raw_media_url TEXT,                     -- URL original na CDN da Meta
    local_media_url TEXT,                   -- Caminho permanente no seu storage local/S3
    thumbnail_url TEXT,
    
    -- Métricas Sociais (especialmente capturadas via extensão)
    likes_count INTEGER DEFAULT 0,
    comments_count INTEGER DEFAULT 0,
    shares_count INTEGER DEFAULT 0,
    
    -- Datas e Status
    start_date TIMESTAMP WITH TIME ZONE NOT NULL,
    end_date TIMESTAMP WITH TIME ZONE,
    is_active BOOLEAN DEFAULT TRUE,
    source VARCHAR(50) DEFAULT 'meta_library', -- meta_library, chrome_extension, manual
    
    -- Pontuação de Escala (0 a 100)
    scaling_score NUMERIC(5,2) DEFAULT 0.00,
    
    -- Metadados brutos em JSON para contingência e campos novos
    raw_metadata JSONB DEFAULT '{}'::jsonb,
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- 5. Tabela da Esteira de Testes (Kanban de Validação do Produto)
CREATE TABLE IF NOT EXISTS test_pipeline (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    ad_id UUID NOT NULL REFERENCES ads(id) ON DELETE CASCADE,
    stage VARCHAR(50) DEFAULT 'minerado', -- minerado, em_analise, criativos_prontos, subido, validado, descartado
    notes TEXT,
    priority VARCHAR(20) DEFAULT 'media', -- baixa, media, alta, urgente
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
```

---

## 3. Criação de Índices de Alta Performance

Como uma ferramenta de AdSpy realiza muitas buscas combinadas (ex: *"vídeos ativos há mais de 10 dias com checkout CartPanda ordenados por score de escala"*), os índices adequados são vitais:

```sql
-- Índice composto para a "Aba Quentes" (Escalando)
CREATE INDEX IF NOT EXISTS idx_ads_quentes 
ON ads (is_active, scaling_score DESC, collation_count DESC)
WHERE is_active = TRUE;

-- Índice para filtro por data de início (Longevidade / Dias Ativo)
CREATE INDEX IF NOT EXISTS idx_ads_start_date 
ON ads (start_date DESC);

-- Índice GIN Trigram para busca textual em tempo real no texto dos anúncios
CREATE INDEX IF NOT EXISTS idx_ads_text_trgm 
ON ads USING gin (ad_text gin_trgm_ops);

-- Índice para filtragem rápida por tecnologia de Checkout e VSL
CREATE INDEX IF NOT EXISTS idx_lp_checkout_vsl 
ON landing_pages (checkout_platform, vsl_player);

-- Índice no domínio para agrupar anúncios do mesmo anunciante/loja
CREATE INDEX IF NOT EXISTS idx_lp_domain 
ON landing_pages (domain);
```

---

## 4. Conexões na Wiki

- Como os dados são inseridos via scripts: [[scripts-e-snippets-de-codigo]]
- Como o `scaling_score` é calculado e gravado: [[algoritmo-deteccao-escala-em-alta]]
- Como o enriquecimento preenche a tabela `landing_pages`: [[enriquecimento-funil-e-checkout]]
- Roadmap de desenvolvimento da Fase 2: [[roadmap-desenvolvimento-mvp]]
