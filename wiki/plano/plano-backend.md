---
tipo: plano
status: v1
atualizado: 2026-10-04
tags: [plano, backend, api, banco, coletor, jobs, fastapi, postgresql]
fontes: [analise-critica-e-decisoes-v2, criativos-campeoes-e-modelagem, resultado-fase-0-coleta, spike/coleta_teste.py]
---

# Plano do Back-end

Especificação para a IA executora. Diz **o que construir e como deve se comportar**. A ordem de construção está em [[plano-de-implementacao]]. Os conceitos (criativo, selo, nota, temperatura) estão em [[criativos-campeoes-e-modelagem]].

Convenções: código, tabelas e rotas em **inglês**; textos que o usuário vê, mensagens de log e comentários em **português do Brasil**.

---

## 1. Visão geral

```text
┌──────────────────────────── PC do usuário (Docker Compose) ────────────────────────────┐
│                                                                                         │
│  worker-coleta ──(Playwright, deslogado)──► Biblioteca de Anúncios da Meta              │
│       │                                                                                 │
│       ▼                                                                                 │
│  PostgreSQL 16  ◄──── worker-geral (funil, mídia, notas, transcrição, IA, e-mail)       │
│       ▲                       │                                                         │
│       │                       ▼                                                         │
│      api (FastAPI) ───► /data/media (volume em disco)                                   │
│       │                                                                                 │
│       └── serve /api, /media e a interface (arquivos estáticos)  ──►  navegador         │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

| Contêiner | Imagem base | Função |
| :--- | :--- | :--- |
| `db` | `postgres:16` | Banco e fila de tarefas |
| `api` | `python:3.12-slim` | API HTTP, arquivos de mídia, interface compilada |
| `worker-coleta` | `mcr.microsoft.com/playwright/python` (mesma versão do pacote `playwright` fixado) | Só a fila `collect`. Um navegador por vez |
| `worker-geral` | `python:3.12-slim` + `ffmpeg` + Chromium do Playwright | Filas `enrich`, `media`, `compute`, `analyze`, `ops` |

Portas publicadas **somente em `127.0.0.1`**: API em `8000`, banco em `5432` (para depuração e para o plano B da hipótese H1).

---

## 2. Stack e dependências

| Uso | Escolha |
| :--- | :--- |
| Linguagem | Python 3.12 |
| API | FastAPI + Uvicorn, rotas síncronas |
| Banco | SQLAlchemy 2 (modo síncrono) + `psycopg` 3 + Alembic |
| Validação e configuração | Pydantic 2 + `pydantic-settings` (lê `.env`) |
| Coleta | `playwright` (API síncrona, Chromium) |
| HTTP | `httpx` |
| HTML | `selectolax` |
| Domínio registrável | `tldextract` |
| Imagem e hash | `Pillow` + `imagehash` |
| Vídeo | `ffmpeg` e `ffprobe` (binários) |
| Transcrição | `faster-whisper` (modelo `small`, CPU, `int8`) |
| IA | `openai` (cliente compatível) apontando para a API da DeepSeek |
| E-mail | `smtplib` da biblioteca padrão |
| Testes | `pytest` |
| Qualidade | `ruff` |

Não usar: Redis, Celery, ARQ, ORM assíncrono, motor de busca externo.

---

## 3. Estrutura de pastas

```text
app/                              (raiz do código; fica ao lado de wiki/ e spike/)
├── docker-compose.yml
├── .env.example
├── .gitignore                    (.env, data/, node_modules, __pycache__)
├── Makefile                      (ou tasks.ps1: up, down, migrate, test, seed)
├── backend/
│   ├── Dockerfile
│   ├── Dockerfile.coleta
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── alembic/versions/
│   ├── adspy/
│   │   ├── config.py             (Settings)
│   │   ├── db.py                 (engine, sessão)
│   │   ├── models/               (um arquivo por grupo de tabelas)
│   │   ├── schemas/              (modelos Pydantic da API)
│   │   ├── api/
│   │   │   ├── main.py           (app, estáticos, /media)
│   │   │   └── routes/           (creatives, products, pages, competitors, keywords,
│   │   │                          collections, pipeline, runs, health, settings, ai)
│   │   ├── collector/
│   │   │   ├── base.py           (Protocol Collector, CollectResult)
│   │   │   ├── meta_browser.py   (coletor real, vindo do spike)
│   │   │   ├── fixture.py        (coletor falso: lê spike/saida/*.jsonl)
│   │   │   └── parse.py          (JSON bruto → AdRecord)
│   │   ├── ingest/
│   │   │   ├── destination.py    (classificação de destino)
│   │   │   ├── upsert.py         (anúncios, criativos, páginas, snapshots)
│   │   │   └── urlnorm.py        (normalização de URL e chave de produto)
│   │   ├── enrich/
│   │   │   ├── landing.py        (leitura da página de venda)
│   │   │   ├── signatures.py     (detecção por assinatura)
│   │   │   └── shopify.py        (atalho /products/<handle>.json)
│   │   ├── media/
│   │   │   ├── download.py
│   │   │   ├── thumbs.py
│   │   │   ├── phash.py
│   │   │   └── storyboard.py
│   │   ├── scoring/
│   │   │   ├── creative.py       (nota e selo)
│   │   │   ├── product.py        (temperatura)
│   │   │   └── rollup.py         (estatísticas diárias)
│   │   ├── modeling/
│   │   │   ├── transcribe.py
│   │   │   ├── llm.py            (camada de IA, custo por chamada)
│   │   │   ├── analyze.py        (anatomia do criativo)
│   │   │   ├── brief.py          (roteiro modelado)
│   │   │   └── export_md.py      (ficha para o Obsidian)
│   │   ├── jobs/
│   │   │   ├── queue.py          (enfileirar, pegar, concluir, falhar)
│   │   │   ├── worker.py         (laço do worker)
│   │   │   ├── scheduler.py      (o que venceu → enfileira)
│   │   │   └── handlers.py       (registro tipo → função)
│   │   ├── ops/
│   │   │   ├── digest.py         (e-mail diário)
│   │   │   ├── backup.py
│   │   │   └── cleanup.py
│   │   └── seeds/                (assinaturas, regras de domínio, palavras-chave)
│   └── tests/
│       ├── fixtures/             (cópias pequenas de spike/saida)
│       └── ...
├── frontend/                     (ver plano-frontend)
└── data/                         (volume; fora do versionamento)
    ├── media/
    ├── backups/
    └── export/
```

---

## 4. Configuração (`.env`)

```dotenv
POSTGRES_PASSWORD=            # obrigatório; gerar um valor aleatório na instalação
DATABASE_URL=postgresql+psycopg://adspy:${POSTGRES_PASSWORD}@db:5432/adspy
MEDIA_DIR=/data/media
EXPORT_DIR=/data/export       # o docker-compose sobrepõe com /fichas (pasta fichas/ na raiz do projeto)
TZ=America/Sao_Paulo

COLLECTOR=meta_browser        # ou "fixture" para desenvolver sem tocar na Meta
COLLECT_DAILY_AD_BUDGET=15000 # teto de anúncios lidos por dia
COLLECT_WINDOW=08:00-23:00    # janela em que a coleta pode rodar
AUTO_PAGES_LIMIT=150

DEEPSEEK_API_KEY=             # vazio = IA desligada
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-chat

SMTP_HOST=
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=
DIGEST_TO=
```

Regras: nenhum segredo no código nem na wiki; `.env` fora do versionamento; o app sobe e funciona com IA e SMTP vazios. Os limites de selo e os pesos da nota **não** ficam no `.env`: ficam na tabela `settings`, editáveis pela tela.

---

## 5. Modelo de dados

Este DDL é a referência. A IA executora cria os modelos SQLAlchemy equivalentes e gera a migração com Alembic. Substitui [[modelagem-banco-de-dados]].

```sql
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS unaccent;

-- Concorrentes cadastrados pelo usuário
CREATE TABLE competitors (
  id          BIGSERIAL PRIMARY KEY,
  name        TEXT NOT NULL,
  notes       TEXT,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Páginas anunciantes
CREATE TABLE pages (
  id                 BIGSERIAL PRIMARY KEY,
  page_id            TEXT NOT NULL UNIQUE,          -- id da página na Meta
  name               TEXT NOT NULL,
  profile_uri        TEXT,
  like_count         INTEGER,
  categories         TEXT[],
  picture_path       TEXT,
  home_country       TEXT,                          -- país em que foi vista primeiro
  tracking           TEXT NOT NULL DEFAULT 'none',  -- none | auto | watch
  competitor_id      BIGINT REFERENCES competitors(id) ON DELETE SET NULL,
  collect_interval_h INTEGER NOT NULL DEFAULT 24,
  next_collect_at    TIMESTAMPTZ,
  last_complete_collect_at TIMESTAMPTZ,
  priority           NUMERIC(6,2) NOT NULL DEFAULT 0, -- melhor nota de criativo ativo
  first_seen_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_pages_due ON pages (next_collect_at) WHERE tracking <> 'none';

-- Palavras-chave varridas
CREATE TABLE keywords (
  id            BIGSERIAL PRIMARY KEY,
  term          TEXT NOT NULL,
  country       TEXT NOT NULL,
  language      TEXT NOT NULL,                      -- pt | en | es
  niche         TEXT,
  active        BOOLEAN NOT NULL DEFAULT TRUE,
  interval_h    INTEGER NOT NULL DEFAULT 24,
  max_ads       INTEGER NOT NULL DEFAULT 500,
  next_run_at   TIMESTAMPTZ,
  last_run_at   TIMESTAMPTZ,
  ads_seen_total      INTEGER NOT NULL DEFAULT 0,   -- acumulados, para o rendimento
  ads_qualified_total INTEGER NOT NULL DEFAULT 0,
  UNIQUE (term, country)
);

-- Cada execução de coleta
CREATE TABLE collect_runs (
  id           BIGSERIAL PRIMARY KEY,
  kind         TEXT NOT NULL,                       -- keyword | page
  keyword_id   BIGINT REFERENCES keywords(id) ON DELETE SET NULL,
  page_id      BIGINT REFERENCES pages(id) ON DELETE SET NULL,
  country      TEXT NOT NULL,
  started_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  finished_at  TIMESTAMPTZ,
  status       TEXT NOT NULL DEFAULT 'running',     -- running | ok | partial | blocked | error
  complete     BOOLEAN NOT NULL DEFAULT FALSE,      -- chegou ao fim da lista?
  ads_seen     INTEGER NOT NULL DEFAULT 0,
  ads_new      INTEGER NOT NULL DEFAULT 0,
  ads_qualified INTEGER NOT NULL DEFAULT 0,
  error        TEXT
);

-- Páginas de destino
CREATE TABLE landing_pages (
  id             BIGSERIAL PRIMARY KEY,
  url_key        TEXT NOT NULL UNIQUE,              -- domínio registrável + caminho normalizado
  first_url      TEXT NOT NULL,
  final_url      TEXT,
  domain         TEXT NOT NULL,
  path_norm      TEXT NOT NULL DEFAULT '/',
  http_status    INTEGER,
  title          TEXT,
  price          NUMERIC(12,2),
  currency       TEXT,
  checkout       TEXT,                              -- nome da plataforma de checkout
  info_platform  TEXT,                              -- Kiwify, Hotmart etc.
  vsl_player     TEXT,
  store_platform TEXT,                              -- Shopify, WooCommerce, Nuvemshop etc.
  pixels         JSONB NOT NULL DEFAULT '{}',
  text_excerpt   TEXT,                              -- até 6.000 caracteres do texto visível
  screenshot_path TEXT,
  cloaker_suspect BOOLEAN NOT NULL DEFAULT FALSE,
  status         TEXT NOT NULL DEFAULT 'pending',   -- pending | ok | failed | skipped
  last_checked_at TIMESTAMPTZ
);
CREATE INDEX ix_lp_domain ON landing_pages (domain);

-- Produtos (ofertas)
CREATE TABLE products (
  id               BIGSERIAL PRIMARY KEY,
  product_key      TEXT NOT NULL UNIQUE,            -- mesma regra do url_key, no nível do produto
  landing_page_id  BIGINT REFERENCES landing_pages(id) ON DELETE SET NULL,
  domain           TEXT NOT NULL,
  title            TEXT,
  price            NUMERIC(12,2),
  currency         TEXT,
  image_path       TEXT,
  niche            TEXT,
  countries        TEXT[] NOT NULL DEFAULT '{}',
  active_creatives INTEGER NOT NULL DEFAULT 0,
  active_ads       INTEGER NOT NULL DEFAULT 0,
  pages_count      INTEGER NOT NULL DEFAULT 0,
  temperature      NUMERIC(5,2) NOT NULL DEFAULT 0,
  confidence       TEXT NOT NULL DEFAULT 'baixa',
  temp_breakdown   JSONB NOT NULL DEFAULT '{}',
  favorite         BOOLEAN NOT NULL DEFAULT FALSE,
  hidden           BOOLEAN NOT NULL DEFAULT FALSE,
  first_seen_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_products_hot ON products (temperature DESC) WHERE NOT hidden;

-- Criativos (entidade central)
CREATE TABLE creatives (
  id              BIGSERIAL PRIMARY KEY,
  creative_key    TEXT NOT NULL UNIQUE,             -- collation_id, ou 'solo:<ad_archive_id>'
  page_id         BIGINT NOT NULL REFERENCES pages(id) ON DELETE CASCADE,
  product_id      BIGINT REFERENCES products(id) ON DELETE SET NULL,
  landing_page_id BIGINT REFERENCES landing_pages(id) ON DELETE SET NULL,
  display_format  TEXT NOT NULL,                    -- VIDEO | IMAGE | CAROUSEL | DCO | DPA | MULTI_IMAGES
  body_text       TEXT,
  title           TEXT,
  link_description TEXT,
  caption         TEXT,
  cta_text        TEXT,
  link_url        TEXT,
  destination     TEXT NOT NULL,                    -- site | whatsapp | social | app | marketplace | sem_link
  qualified       BOOLEAN NOT NULL DEFAULT FALSE,
  countries       TEXT[] NOT NULL DEFAULT '{}',
  platforms       TEXT[] NOT NULL DEFAULT '{}',
  start_date      DATE,                             -- menor start_date entre os anúncios
  is_active       BOOLEAN NOT NULL DEFAULT TRUE,
  inactive_since  DATE,
  first_seen_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_seen_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  active_ads      INTEGER NOT NULL DEFAULT 1,       -- variações ativas
  peak_active_ads INTEGER NOT NULL DEFAULT 1,
  media_phash     BIT(64),
  media_cluster_id BIGINT,                          -- mesma mídia em páginas diferentes
  replicas        INTEGER NOT NULL DEFAULT 1,       -- páginas distintas no cluster
  score           NUMERIC(5,2) NOT NULL DEFAULT 0,
  score_breakdown JSONB NOT NULL DEFAULT '{}',
  confidence      TEXT NOT NULL DEFAULT 'baixa',
  badge           TEXT NOT NULL DEFAULT 'teste',    -- campeao | ascensao | validado | teste | ex_campeao
  peak_badge      TEXT NOT NULL DEFAULT 'teste',
  favorite        BOOLEAN NOT NULL DEFAULT FALSE,
  not_champion    BOOLEAN NOT NULL DEFAULT FALSE,   -- marcação manual "não era campeão"
  media_status    TEXT NOT NULL DEFAULT 'none',     -- none | thumb | full | failed
  search_text     TEXT GENERATED ALWAYS AS (
                    lower(coalesce(body_text,'') || ' ' || coalesce(title,'') || ' ' || coalesce(caption,''))
                  ) STORED
);
CREATE INDEX ix_creatives_grid   ON creatives (qualified, is_active, score DESC);
CREATE INDEX ix_creatives_badge  ON creatives (badge) WHERE qualified;
CREATE INDEX ix_creatives_page   ON creatives (page_id);
CREATE INDEX ix_creatives_prod   ON creatives (product_id);
CREATE INDEX ix_creatives_start  ON creatives (start_date);
CREATE INDEX ix_creatives_cluster ON creatives (media_cluster_id);
CREATE INDEX ix_creatives_search ON creatives USING gin (search_text gin_trgm_ops);

-- Anúncios (registro de apoio)
CREATE TABLE ads (
  id             BIGSERIAL PRIMARY KEY,
  ad_archive_id  TEXT NOT NULL UNIQUE,
  creative_id    BIGINT NOT NULL REFERENCES creatives(id) ON DELETE CASCADE,
  page_id        BIGINT NOT NULL REFERENCES pages(id) ON DELETE CASCADE,
  start_date     DATE,
  end_date       DATE,
  is_active      BOOLEAN NOT NULL DEFAULT TRUE,
  first_seen_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_seen_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  raw            JSONB NOT NULL                     -- JSON bruto da Meta (RF-108)
);
CREATE INDEX ix_ads_creative ON ads (creative_id);

-- Fotografia diária do criativo. Só existe linha em dia em que houve observação.
CREATE TABLE creative_snapshots (
  creative_id BIGINT NOT NULL REFERENCES creatives(id) ON DELETE CASCADE,
  day         DATE NOT NULL,
  is_active   BOOLEAN NOT NULL,
  active_ads  INTEGER NOT NULL,
  PRIMARY KEY (creative_id, day)
);

CREATE TABLE product_daily_stats (
  product_id       BIGINT NOT NULL REFERENCES products(id) ON DELETE CASCADE,
  day              DATE NOT NULL,
  active_creatives INTEGER NOT NULL,
  active_ads       INTEGER NOT NULL,
  new_creatives    INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (product_id, day)
);

CREATE TABLE page_daily_stats (
  page_id          BIGINT NOT NULL REFERENCES pages(id) ON DELETE CASCADE,
  day              DATE NOT NULL,
  active_creatives INTEGER NOT NULL,
  active_ads       INTEGER NOT NULL,
  new_creatives    INTEGER NOT NULL DEFAULT 0,
  paused_creatives INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (page_id, day)
);

-- Arquivos de mídia
CREATE TABLE media_assets (
  id           BIGSERIAL PRIMARY KEY,
  creative_id  BIGINT NOT NULL REFERENCES creatives(id) ON DELETE CASCADE,
  kind         TEXT NOT NULL,                       -- thumb | video | image | keyframe | lp_screenshot
  position     INTEGER NOT NULL DEFAULT 0,          -- ordem no carrossel ou no storyboard
  source_url   TEXT,                                -- link da Meta; atualizado a cada avistamento
  path         TEXT,                                -- caminho relativo a MEDIA_DIR
  bytes        BIGINT,
  width        INTEGER,
  height       INTEGER,
  duration_s   NUMERIC(8,2),
  time_s       NUMERIC(8,2),                        -- instante do quadro, para keyframe
  status       TEXT NOT NULL DEFAULT 'pending',     -- pending | ok | failed | expired
  downloaded_at TIMESTAMPTZ,
  UNIQUE (creative_id, kind, position)
);

-- Transcrição e análise
CREATE TABLE creative_analyses (
  creative_id   BIGINT PRIMARY KEY REFERENCES creatives(id) ON DELETE CASCADE,
  transcript    TEXT,
  segments      JSONB,                              -- [{start, end, text}]
  language      TEXT,
  transcript_pt TEXT,                               -- tradução, quando o original não é português
  anatomy       JSONB,                              -- ver §11.2
  model         TEXT,
  cost_usd      NUMERIC(10,5) NOT NULL DEFAULT 0,
  transcribed_at TIMESTAMPTZ,
  analyzed_at   TIMESTAMPTZ
);

-- Roteiros modelados
CREATE TABLE modeling_briefs (
  id          BIGSERIAL PRIMARY KEY,
  creative_id BIGINT NOT NULL REFERENCES creatives(id) ON DELETE CASCADE,
  my_product  JSONB NOT NULL,                       -- {nome, publico, promessa, preco, prova, observacoes}
  output_md   TEXT NOT NULL,
  model       TEXT,
  cost_usd    NUMERIC(10,5) NOT NULL DEFAULT 0,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Meus produtos (para preencher o roteiro modelado sem redigitar)
CREATE TABLE my_products (
  id    BIGSERIAL PRIMARY KEY,
  name  TEXT NOT NULL,
  data  JSONB NOT NULL
);

-- Coleções (swipe file)
CREATE TABLE collections (
  id BIGSERIAL PRIMARY KEY, name TEXT NOT NULL UNIQUE, notes TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE collection_items (
  collection_id BIGINT NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
  creative_id   BIGINT NOT NULL REFERENCES creatives(id) ON DELETE CASCADE,
  note TEXT, added_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (collection_id, creative_id)
);

-- Esteira de testes
CREATE TABLE pipeline_cards (
  id         BIGSERIAL PRIMARY KEY,
  product_id BIGINT REFERENCES products(id) ON DELETE CASCADE,
  creative_id BIGINT REFERENCES creatives(id) ON DELETE SET NULL,
  stage      TEXT NOT NULL DEFAULT 'minerado',      -- minerado | em_analise | criativos_prontos | subido | validado | descartado
  position   INTEGER NOT NULL DEFAULT 0,
  priority   TEXT NOT NULL DEFAULT 'media',
  notes      TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Assinaturas de tecnologia (editáveis)
CREATE TABLE tech_signatures (
  id       BIGSERIAL PRIMARY KEY,
  name     TEXT NOT NULL,
  category TEXT NOT NULL,                           -- checkout | info_platform | store_platform | vsl_player | pixel
  pattern  TEXT NOT NULL,                           -- trecho literal procurado
  match_in TEXT NOT NULL DEFAULT 'html',            -- html | url
  active   BOOLEAN NOT NULL DEFAULT TRUE
);

-- Regras de domínio (classificação de destino)
CREATE TABLE domain_rules (
  domain      TEXT PRIMARY KEY,                     -- domínio registrável ou host
  destination TEXT NOT NULL                         -- whatsapp | social | app | marketplace | site
);

-- Receitas de filtro salvas
CREATE TABLE saved_filters (
  id BIGSERIAL PRIMARY KEY, name TEXT NOT NULL, scope TEXT NOT NULL,  -- creatives | products
  params JSONB NOT NULL, builtin BOOLEAN NOT NULL DEFAULT FALSE
);

-- Fila de tarefas
CREATE TABLE jobs (
  id          BIGSERIAL PRIMARY KEY,
  queue       TEXT NOT NULL,                        -- collect | enrich | media | compute | analyze | ops
  kind        TEXT NOT NULL,
  payload     JSONB NOT NULL DEFAULT '{}',
  dedupe_key  TEXT,
  status      TEXT NOT NULL DEFAULT 'pending',      -- pending | running | done | failed
  priority    INTEGER NOT NULL DEFAULT 100,         -- menor roda antes
  run_after   TIMESTAMPTZ NOT NULL DEFAULT now(),
  attempts    INTEGER NOT NULL DEFAULT 0,
  max_attempts INTEGER NOT NULL DEFAULT 3,
  locked_at   TIMESTAMPTZ,
  last_error  TEXT,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  finished_at TIMESTAMPTZ
);
CREATE INDEX ix_jobs_pick ON jobs (queue, priority, run_after) WHERE status = 'pending';
CREATE UNIQUE INDEX ux_jobs_dedupe ON jobs (dedupe_key) WHERE status IN ('pending','running');

-- Configurações editáveis e estado do sistema
CREATE TABLE settings (
  key   TEXT PRIMARY KEY,
  value JSONB NOT NULL
);
```

Chaves iniciais de `settings`: `badge_rules`, `score_weights`, `temperature_weights`, `media_policy`, `collect_paused_until`, `collect_budget_used` (`{day, ads}`), `ai_enabled`, `export_dir`.

---

## 6. Coletor

### 6.1 Interface (trocável, RNF-09)

```python
@dataclass
class CollectResult:
    ads: list[dict]          # JSON bruto de cada anúncio, como a Meta devolve
    complete: bool           # True se a lista chegou ao fim
    blocked: bool            # True se houve sinal de bloqueio
    http_errors: list[int]
    duration_s: float

class Collector(Protocol):
    def collect_keyword(self, term: str, country: str, max_ads: int) -> CollectResult: ...
    def collect_page(self, page_id: str, country: str, max_ads: int = 3000) -> CollectResult: ...
```

Implementações: `MetaBrowserCollector` (real) e `FixtureCollector` (lê `tests/fixtures/*.jsonl`). A variável `COLLECTOR` escolhe. **Todo teste automatizado usa o `FixtureCollector`; nenhum teste acessa a Meta.**

### 6.2 `MetaBrowserCollector` (portar de `spike/coleta_teste.py`)

Manter exatamente o que foi provado:
- URL: `https://www.facebook.com/ads/library/?active_status=active&ad_type=all&country=<PAIS>&media_type=all` mais `q=<termo>&search_type=keyword_unordered` ou `view_all_page_id=<id>&search_type=page`.
- Contexto: `locale` e `timezone_id` conforme o país; viewport 1366×900; sem login, sem cookies guardados.
- Primeira leva: blocos `script[type="application/json"]` que contêm `search_results_connection`.
- Demais levas: ouvir respostas de `/api/graphql`, tirar o prefixo `for (;;);`, ler linha a linha e procurar `search_results_connection` recursivamente.
- Anúncios em `edges[].node.collated_results[]`.
- Rolagem: 2.500 a 4.000 px, pausa aleatória de 2 a 4 s, tentar o botão "Ver mais".
- A página responde 403 no carregamento e ainda assim funciona: **403 no documento inicial não é bloqueio**.

Acrescentar:
- **Fim da lista**: se a conexão trouxer `page_info.has_next_page = false`, marcar `complete = True` (hipótese H3). Senão, `complete = True` quando houver 8 rolagens seguidas sem anúncio novo **e** o total for menor que `max_ads`.
- **Bloqueio** (`blocked = True`) quando: zero anúncios no HTML inicial e zero após 5 rolagens; ou redirecionamento para tela de login; ou texto de verificação/captcha na página; ou 3 respostas GraphQL seguidas com status diferente de 200. Guardar captura de tela em `data/media/_debug/`.
- Tempo máximo por execução: 15 minutos.

### 6.3 Regras de ritmo e orçamento (RF-105)
- Uma coleta por vez (fila `collect` com um único worker).
- Pausa aleatória de 20 a 60 s entre execuções.
- Antes de cada execução: conferir `collect_paused_until`, a janela `COLLECT_WINDOW` e o orçamento do dia (`collect_budget_used`).
- Ao detectar bloqueio: gravar `collect_paused_until = agora + 6 h`, encerrar a execução como `blocked`, não tentar de novo antes disso. Segundo bloqueio no mesmo dia: pausar 24 h.
- Ordem de prioridade na fila: páginas `watch` (10) → palavras-chave (50) → páginas `auto` por `priority` decrescente (100).

---

## 7. Ingestão

Função `ingest_run(run_id, result)`, em uma transação por lote de 200 anúncios.

### 7.1 De JSON bruto para registro (`parse.py`)
Campos confirmados no teste (ver [[resultado-fase-0-coleta]] §3): `ad_archive_id`, `collation_id`, `collation_count`, `page_id`, `page_name`, `is_active`, `start_date`, `end_date`, `publisher_platform`, e dentro de `snapshot`: `body.text`, `title`, `link_description`, `caption`, `cta_text`, `cta_type`, `link_url`, `display_format`, `videos[]` (`video_hd_url`, `video_sd_url`, `video_preview_image_url`), `images[]`, `cards[]`, `page_like_count`, `page_profile_uri`, `page_profile_picture_url`, `page_categories`.

Regras:
- Link: `snapshot.link_url`; se vazio, primeiro `cards[].link_url`.
- Texto: `snapshot.body.text`; se vazio, primeiro `cards[].body`.
- `start_date` e `end_date` vêm em segundos desde 1970; converter para data no fuso `America/Sao_Paulo`.
- Miniatura de origem: `videos[0].video_preview_image_url`, ou a primeira imagem, ou a imagem do primeiro card.

### 7.2 Chave do criativo
`creative_key = collation_id` quando existir; senão `solo:<ad_archive_id>`.

`active_ads` do criativo naquela execução = **maior `collation_count` entre os anúncios com a mesma chave**; se todos vierem vazios, a quantidade de anúncios distintos vistos com a chave (mínimo 1).

### 7.3 Classificação de destino (`destination.py`)
Pelo host do link, nesta ordem:
1. Sem link → `sem_link`.
2. Consta em `domain_rules` → o tipo cadastrado.
3. Senão → `site`.

Carga inicial de `domain_rules`:
- `whatsapp`: `api.whatsapp.com`, `wa.me`, `whatsapp.com`, `wa.link`
- `social`: `instagram.com`, `facebook.com`, `fb.com`, `fb.me`, `m.me`, `messenger.com`, `tiktok.com`, `youtube.com`, `youtu.be`, `t.me`
- `app`: `play.google.com`, `apps.apple.com`, `onelink.me`, `app.adjust.com`
- `marketplace`: `shopee.com.br`, `mercadolivre.com.br`, `mercadolibre.com`, `amazon.com.br`, `amazon.com`, `aliexpress.com`, `shein.com`, `magazineluiza.com.br`, `temu.com`, `ebay.com`, `walmart.com`

`qualified = (destination == 'site') and (display_format != 'DPA')`.

### 7.4 Gravação
1. `pages`: inserir ou atualizar nome, curtidas, categorias.
2. `creatives`: inserir ou atualizar. Na atualização: `last_seen_at`, `is_active = true`, `inactive_since = null`, `active_ads`, `peak_active_ads = max`, `start_date = min`, unir `countries` e `platforms`.
3. `ads`: inserir ou atualizar `last_seen_at` e `raw`.
4. `creative_snapshots`: inserir ou atualizar a linha do dia (`is_active = true`, `active_ads`).
5. `media_assets`: registrar ou **atualizar `source_url`** da miniatura e das mídias (os links mudam a cada coleta).
6. Para criativo novo e qualificado: enfileirar `fetch_thumb` (fila `media`, prioridade 20) e `enrich_landing` (fila `enrich`), com `dedupe_key`.
7. Atualizar `collect_runs` (`ads_seen`, `ads_new`, `ads_qualified`) e os acumulados da palavra-chave.

### 7.5 Prova de pausa (só em coleta de página completa)
Se `run.kind == 'page'` e `result.complete` e não houve bloqueio: todo criativo **ativo** daquela página que **não apareceu** na execução vira `is_active = false`, `inactive_since = hoje`, com snapshot do dia (`is_active = false`, `active_ads = 0`). Se o selo era `campeao`, vira `ex_campeao`.

Trava de segurança: se a execução viu menos de 50% dos criativos ativos conhecidos da página e a execução anterior tinha visto mais, **não pausar nada**; marcar a execução como `partial` e repetir no dia seguinte. Evita apagão falso por falha de carregamento.

Nunca marcar pausa a partir de coleta por palavra-chave nem de execução incompleta (RF-205).

### 7.6 Idempotência
Rodar duas vezes a mesma execução não cria duplicatas (aceite M1 do PRD). Garantido pelas chaves únicas e por `ON CONFLICT`.

---

## 8. Funil e produtos

### 8.1 Normalização de URL (`urlnorm.py`)
- Tirar fragmento e **todos** os parâmetros de consulta (UTM, `fbclid` etc.).
- Host em minúsculas, sem `www.`.
- Caminho sem barra final; vazio vira `/`.
- `url_key = <host>/<caminho>`.
- `product_key`: igual ao `url_key`, com estas reduções: em lojas, cortar no padrão `/products/<slug>` ou `/produto/<slug>` ou `/p/<slug>`; em checkouts hospedados (ex.: `pay.kiwify.com.br/<código>`), manter só o primeiro segmento.

A chave é calculada duas vezes: primeiro com o link do anúncio (provisória), depois com a URL final após redirecionamentos (definitiva). Se mudar, reapontar o criativo.

### 8.2 Tarefa `enrich_landing`
1. `httpx.get` com agente de usuário de celular, seguindo redirecionamentos, tempo limite de 15 s, no máximo 2 MB.
2. Detectar por assinatura (`tech_signatures`) no HTML e na URL final: checkout, plataforma de infoproduto, plataforma de loja, player de VSL, pixels.
3. Extrair: título (`og:title` ou `<title>`), preço (JSON-LD `Product.offers.price`, depois `og:price:amount`/`product:price:amount`, depois primeira ocorrência de `R$`, `$`, `US$`, `MXN` com número), moeda, imagem (`og:image`), texto visível (até 6.000 caracteres).
4. Loja Shopify com `/products/<handle>`: buscar `/products/<handle>.json` para título, preço e imagens.
5. Criar ou atualizar `landing_pages` e `products`; ligar o criativo aos dois.
6. **Bola de neve**: se detectou checkout, plataforma de infoproduto ou plataforma de loja, e a página anunciante está em `tracking = 'none'`, promover para `auto` (respeitando `AUTO_PAGES_LIMIT`) com `next_collect_at = agora`.
7. Falha de rede: até 3 tentativas com espera crescente; depois `status = 'failed'`.

Revalidação: a cada 7 dias enquanto houver criativo ativo (RF-407).

### 8.3 Tarefa `render_landing` (navegador)
Para produto que tenha criativo com selo `validado` ou superior, ou sob pedido: abrir a página no Chromium com viewport de celular (390×844), esperar a rede acalmar (máx. 20 s), salvar captura de página inteira em WebP (`lp_screenshot`), repetir a detecção de assinaturas no HTML renderizado e completar preço e título se estavam vazios.

Suspeita de cloaker (`cloaker_suspect = true`): texto visível com menos de 200 caracteres, ou título da página sem nenhuma palavra em comum com o texto do anúncio e sem assinatura de venda detectada.

### 8.4 Carga inicial de assinaturas
Usar as tabelas de [[enriquecimento-funil-e-checkout]] §2 (Shopify, CartPanda, Yampi, WooCommerce, Appmax, Vega, Kiwify, Hotmart, PerfectPay, Monetizze, Eduzz, Braip, Cakto, PandaVideo, VTurb, Wistia, Vimeo, YouTube) e acrescentar: Nuvemshop/Tiendanube, Tray, Loja Integrada, ClickFunnels, ClickBank, Digistore24, BuyGoods, Mercado Pago, Stripe Checkout, Samcart, ThriveCart; pixels Meta (`fbq(`), TikTok (`ttq.`), Google (`gtag(`).

---

## 9. Mídia

Caminhos: `MEDIA_DIR/<creative_id % 1000>/<creative_id>/<kind>-<position>.<ext>`.

| Tarefa | Quando | O que faz |
| :--- | :--- | :--- |
| `fetch_thumb` | Todo criativo qualificado novo | Baixa a miniatura de origem, converte para WebP com 480 px de largura, calcula o hash perceptual (`imagehash.phash`, 64 bits), atribui `media_cluster_id`, `media_status = 'thumb'` |
| `fetch_media` | Selo `validado` ou superior, página `watch`, favorito, ou pedido manual | Baixa vídeo (HD; se falhar, SD) ou imagens e cards; grava duração e dimensões com `ffprobe`; `media_status = 'full'` |
| `make_storyboard` | Depois de `fetch_media` de vídeo | Extrai o quadro em 0,5 s, 1,5 s e 3 s, mais um quadro por troca de cena (`ffmpeg` com `select='gt(scene,0.35)'`), no máximo 12 quadros, WebP 480 px |

Regras:
- Link expirado (HTTP 403 ou 404): `status = 'expired'`. Se a página for acompanhada, a próxima coleta traz link novo e a tarefa é reenfileirada; senão, enfileirar uma coleta avulsa da página.
- **Cluster de mídia**: ao calcular o hash, procurar criativo existente com distância de Hamming ≤ 6 (`bit_count(a.media_phash # b.media_phash)`). Achou: herda o `media_cluster_id`. Não achou: cria um novo (usar o próprio `id`). `replicas` = número de `page_id` distintos no cluster; recalcular para todos os membros.
- Cota de disco (`media_policy.max_gb`, padrão 50): `cleanup_media` apaga vídeos de criativos pausados há mais de 60 dias, sem favorito, sem coleção e que nunca foram campeões. Miniaturas nunca são apagadas.

---

## 10. Notas, selos e estatísticas

Fórmulas em [[criativos-campeoes-e-modelagem]] §4 a §6. Implementar como **funções puras** (entrada: números; saída: nota, decomposição, selo), testadas com casos de tabela.

| Tarefa | Quando | O que faz |
| :--- | :--- | :--- |
| `score_creatives` | Ao fim de cada execução de coleta, para os criativos tocados | Recalcula nota, decomposição, confiança, selo, `peak_badge`; atualiza `pages.priority` |
| `rollup_day` | Ao fim de cada execução e uma vez por dia às 23:30 | Recalcula `active_creatives`, `active_ads`, `pages_count` dos produtos; grava `product_daily_stats` e `page_daily_stats` do dia; recalcula temperatura |
| `promote_media` | Depois de `score_creatives` | Enfileira `fetch_media`, `render_landing` e (se a IA estiver ligada) `transcribe` para quem subiu a `validado` ou mais |

`days_active` não é coluna: é `hoje − start_date` para ativos, ou `inactive_since − start_date` para pausados. Expor na API já calculado.

Crescimento com lacunas (RF-205): procurar o snapshot com `day` mais próximo de `hoje − 7`, dentro de `hoje − 9` a `hoje − 5`. Não achou: sinal ausente.

---

## 11. Modelagem (transcrição e IA)

### 11.1 Transcrição (`transcribe`)
- Extrair o áudio com `ffmpeg` (mono, 16 kHz).
- `faster-whisper`, modelo `small`, CPU, `compute_type="int8"`, idioma detectado automaticamente.
- Gravar `transcript`, `segments`, `language`.
- Vídeo sem fala (menos de 10 palavras): gravar `transcript = ''` e seguir.
- Não depende de chave de IA.

### 11.2 Anatomia (`analyze_creative`)
Entrada enviada à IA: transcrição com tempos, texto do anúncio, título, chamada, formato, duração, título e trecho de texto da página de venda, preço. Saída exigida em JSON (usar o modo de resposta JSON da API):

```json
{
  "idioma_original": "pt",
  "resumo": "uma frase",
  "formato": "depoimento | demonstracao | antes_depois | unboxing | problema_solucao | lista | historia | vsl_curta | imagem_oferta | outro",
  "gancho": {"texto": "", "tipo": "pergunta | choque | promessa | curiosidade | prova | dor | oferta", "por_que_funciona": ""},
  "angulo": "",
  "publico": "",
  "nivel_consciencia": "inconsciente | problema | solucao | produto | muito_consciente",
  "dor_principal": "",
  "promessa": "",
  "prova": [""],
  "oferta": {"preco": "", "bonus": [""], "garantia": "", "urgencia": ""},
  "objecoes_tratadas": [""],
  "chamada": "",
  "estrutura": [{"inicio_s": 0, "fim_s": 3, "bloco": "gancho", "o_que_acontece": ""}],
  "o_que_modelar": [""],
  "alertas": ["promessas que podem violar política de anúncios"]
}
```

Instruções fixas do prompt: responder em português do Brasil; usar só o que está no material; campo sem informação fica vazio, nunca inventado; lembrar que não viu o vídeo.

Se o idioma não for português, gerar também `transcript_pt` (RF-906).

### 11.3 Roteiro modelado (`modeling_brief`)
Entrada: anatomia do campeão + dados do produto do usuário (`my_products`). Saída em Markdown com: roteiro novo bloco a bloco **com a mesma estrutura e tempos**, 5 ganchos alternativos, 3 variações de texto do anúncio, 3 títulos, lista de cenas a gravar. Regra do prompt: copiar a estrutura, não o conteúdo; não reutilizar frases, marca nem prova do original.

### 11.4 Camada de IA (`llm.py`)
- Uma função `complete(messages, json: bool) -> (texto, custo_usd)`; fornecedor definido por `LLM_BASE_URL` e `LLM_MODEL` (RF-904).
- Custo calculado pelos tokens devolvidos e gravado junto do resultado.
- Sem chave: as rotas de IA respondem `409` com a mensagem "IA desligada. Configure a chave em Configurações." e nenhuma tarefa de IA é enfileirada (RF-905).
- Teto de gasto mensal em `settings` (padrão US$ 5); ao atingir, parar e avisar na tela de saúde.

### 11.5 Exportar ficha (`export_md.py`)
Gera `EXPORT_DIR/<slug-do-produto>/<creative_id>-<slug>.md` e copia vídeo, miniatura, quadros e captura da página para `.../arquivos/`. Conteúdo: frontmatter (tipo, selo, nota, página, produto, país, dias ativo, variações, datas, links), mídia embutida com sintaxe do Obsidian (`![[arquivo]]`), texto e título do anúncio, transcrição, anatomia, funil, evidências, link para o anúncio na biblioteca oficial (`https://www.facebook.com/ads/library/?id=<ad_archive_id>`). `EXPORT_DIR` é um volume que o usuário pode apontar para uma pasta do cofre do Obsidian.

---

## 12. Fila, worker e agendador

### 12.1 Fila
- Pegar tarefa: `SELECT ... WHERE queue = ANY(:queues) AND status = 'pending' AND run_after <= now() ORDER BY priority, id FOR UPDATE SKIP LOCKED LIMIT 1`, marcar `running`.
- Sucesso: `done`. Falha: `attempts += 1`; se ainda há tentativas, volta a `pending` com `run_after = agora + 2^attempts minutos`; senão `failed` com `last_error`.
- Tarefa `running` há mais de 30 minutos volta a `pending` (worker caiu).
- `dedupe_key` impede enfileirar a mesma coisa duas vezes.
- Limpeza: apagar tarefas `done` com mais de 7 dias.

### 12.2 Worker
`python -m adspy.jobs.worker --queues collect` e `--queues enrich,media,compute,analyze,ops`. Laço: pega tarefa, executa o handler, dorme 2 s quando a fila está vazia. Falha em uma tarefa nunca derruba o processo (RNF-05).

### 12.3 Agendador
Roda dentro do `worker-geral`, a cada 60 s:
1. Palavras-chave ativas com `next_run_at <= agora` → enfileira `collect_keyword`; avança `next_run_at`.
2. Páginas com `tracking <> 'none'` e `next_collect_at <= agora` → enfileira `collect_page`; avança `next_collect_at`.
3. Tarefas diárias (`rollup_day`, `send_digest`, `backup_db`, `cleanup_media`, revalidação de páginas de venda): cada uma tem `next_run_at` em `settings`.

**Recuperação de atraso (RF-109)**: como tudo é "vencido até agora", ao ligar o PC cada alvo atrasado roda **uma vez**, não uma por dia perdido. `next_run_at` avança a partir de agora, não da data perdida.

### 12.4 Tabela de tarefas

| Tipo | Fila | Disparo |
| :--- | :--- | :--- |
| `collect_keyword`, `collect_page` | collect | Agendador ou botão |
| `enrich_landing`, `render_landing` | enrich | Ingestão, promoção, revalidação, botão |
| `fetch_thumb`, `fetch_media`, `make_storyboard`, `cleanup_media` | media | Ingestão, promoção, botão |
| `score_creatives`, `rollup_day`, `promote_media` | compute | Fim de coleta, diário |
| `transcribe`, `analyze_creative`, `modeling_brief` | analyze | Promoção, botão |
| `send_digest`, `backup_db` | ops | Diário |

---

## 13. API

Base `/api`. JSON. Datas em ISO 8601. Listas devolvem `{items, total, page, page_size}`. Erros devolvem `{detail: "<mensagem em português>"}`. Sem autenticação (só escuta em `127.0.0.1`).

### 13.1 Criativos
| Rota | Função |
| :--- | :--- |
| `GET /creatives` | Lista com filtros (abaixo) |
| `GET /creatives/{id}` | Dossiê completo: criativo, página, produto, funil, mídias, snapshots, análise, irmãos (mesmo produto), réplicas (mesmo cluster), coleções, anúncios |
| `PATCH /creatives/{id}` | `favorite`, `not_champion` |
| `POST /creatives/{id}/archive` | Enfileira `fetch_media` + `make_storyboard` |
| `POST /creatives/{id}/transcribe` | Enfileira `transcribe` |
| `POST /creatives/{id}/analyze` | Enfileira `analyze_creative` (409 sem IA) |
| `POST /creatives/{id}/brief` | Corpo `{my_product_id}` ou `{my_product: {...}}`; enfileira `modeling_brief` |
| `GET /creatives/{id}/briefs` | Roteiros já gerados |
| `POST /creatives/{id}/export` | Gera a ficha `.md`; devolve o caminho |

Filtros de `GET /creatives` (todos opcionais): `q` (texto), `country`, `status` (`active`/`inactive`/`all`), `badge` (lista), `format` (lista), `min_days`, `max_days`, `min_ads`, `min_replicas`, `started_after`, `checkout`, `info_platform`, `vsl_player`, `store_platform`, `cta`, `page_id`, `product_id`, `competitor_id`, `collection_id`, `favorite`, `has_video_archived`, `has_analysis`, `destination` (padrão `site`), `include_unqualified` (padrão `false`), `sort` (`score`, `active_ads`, `days`, `newest`, `growth`), `page`, `page_size` (padrão 48, máx. 200).

Cada item da lista traz: `id`, `badge`, `score`, `confidence`, `active_ads`, `days_active`, `replicas`, `display_format`, `thumb_url`, `title`, `body_text` (até 200 caracteres), `cta_text`, `countries`, `is_active`, `media_status`, `favorite`, `page {id, name}`, `product {id, title, domain, price, currency, checkout}`.

### 13.2 Produtos
| Rota | Função |
| :--- | :--- |
| `GET /products` | Aba Quentes. Filtros: `q`, `country`, `min_temp`, `checkout`, `info_platform`, `store_platform`, `niche`, `min_price`, `max_price`, `favorite`, `sort` (`temperature`, `active_ads`, `active_creatives`, `growth`, `newest`) |
| `GET /products/{id}` | Produto, funil, séries diárias, criativos, páginas que anunciam |
| `PATCH /products/{id}` | `favorite`, `hidden`, `niche`, `title` |
| `POST /products/{id}/render` | Enfileira `render_landing` |

### 13.3 Páginas e concorrentes
| Rota | Função |
| :--- | :--- |
| `GET /pages` | Filtros: `tracking`, `q`, `competitor_id` |
| `GET /pages/{id}` | Página, série diária, criativos mais longevos, funis usados |
| `PATCH /pages/{id}` | `tracking`, `competitor_id`, `collect_interval_h` |
| `POST /pages/{id}/collect` | Coleta agora |
| `GET /competitors` · `POST` · `PATCH /{id}` · `DELETE /{id}` | Cadastro |
| `POST /competitors/{id}/pages` | Corpo `{url_or_id}`. Aceita `page_id`, link da página ou link da biblioteca com `view_all_page_id`. Se vier só o link do perfil, resolver o `page_id` abrindo a busca da biblioteca pelo nome e escolhendo a página com o mesmo `page_profile_uri`; se não achar, responder 422 pedindo o link da biblioteca de anúncios da página |
| `GET /competitors/{id}/diff?days=1\|7` | Novos, pausados e escalados (variações ↑) no período |

### 13.4 Coleta
| Rota | Função |
| :--- | :--- |
| `GET /keywords` · `POST` · `PATCH /{id}` · `DELETE /{id}` | Cadastro. A lista traz o rendimento (`ads_qualified_total / ads_seen_total`) |
| `POST /keywords/{id}/run` | Coleta agora |
| `GET /runs` | Execuções, mais recentes primeiro |
| `GET /jobs?status=` | Fila, para depuração |

### 13.5 Organização
| Rota | Função |
| :--- | :--- |
| `GET/POST /collections`, `PATCH/DELETE /collections/{id}` | Coleções |
| `PUT/DELETE /collections/{id}/items/{creative_id}` | Entra e sai da coleção |
| `GET/POST /pipeline`, `PATCH/DELETE /pipeline/{id}` | Esteira (`stage`, `position`, `priority`, `notes`) |
| `GET/POST /saved-filters`, `DELETE /saved-filters/{id}` | Receitas |
| `GET/POST /my-products`, `PATCH/DELETE /my-products/{id}` | Meus produtos |

### 13.6 Sistema
| Rota | Função |
| :--- | :--- |
| `GET /today` | Painel do dia: campeões novos, em ascensão, novidades dos concorrentes, produtos que mais esquentaram |
| `GET /health` | Última coleta, taxa de erro em 7 dias, tarefas pendentes e falhas por fila, pausa de coleta, orçamento usado, uso de disco, gasto de IA no mês |
| `GET /settings` · `PATCH /settings` | Regras de selo, pesos, política de mídia, teto de IA |
| `GET /signatures` · `POST` · `PATCH` · `DELETE` | Assinaturas (RF-404) |
| `GET /meta/options` | Valores para os filtros: países, checkouts, plataformas, players, nichos, chamadas |

### 13.7 Arquivos
- `GET /media/<caminho>`: arquivos de `MEDIA_DIR`, com suporte a requisição parcial (necessário para avançar o vídeo no player). Verificar se a versão do Starlette usada atende; se não, implementar a rota com leitura por faixa.
- Qualquer outro caminho: `index.html` da interface compilada.

---

## 14. Operação

- **Resumo diário** (`send_digest`, 08:00, só se houver SMTP): campeões novos nas últimas 24 h, criativos em ascensão, novidades por concorrente, 10 produtos mais quentes, avisos de saúde (coleta bloqueada, falhas).
- **Backup** (`backup_db`, diário): `pg_dump` compactado em `data/backups/`, mantendo os 14 últimos. Documentar e testar a restauração (RNF-04).
- **Aviso de coleta quebrada**: 3 execuções seguidas com `error` ou `blocked` → e-mail imediato (se houver SMTP) e alerta em `/health`.
- **Registro**: saída padrão em texto simples, uma linha por evento, em português.

---

## 15. Testes obrigatórios

| Área | O que provar |
| :--- | :--- |
| `parse` | Os 501 anúncios do arquivo de teste viram registros sem erro; link e texto de carrossel caem no card |
| `destination` | WhatsApp, Instagram, Google Play, marketplace e site próprio classificados certo |
| `urlnorm` | UTM e `fbclid` removidos; `/products/<slug>` reconhecido; checkout hospedado reduzido |
| `ingest` | Rodar duas vezes não duplica; `active_ads` = maior `collation_count` do grupo; coleta por palavra-chave nunca pausa criativo; coleta completa de página pausa o que sumiu; trava dos 50% funciona |
| `scoring` | Tabela de casos para nota, renormalização, selo e temperatura |
| `queue` | Duas sessões não pegam a mesma tarefa; repetição com espera; `dedupe_key` |
| `signatures` | HTML de exemplo de cada plataforma principal é reconhecido |
| API | Filtros principais de `/creatives` e `/products`; dossiê devolve todos os blocos |

Nenhum teste acessa a internet.

---

## 16. Conexões na Wiki

- Conceitos: [[criativos-campeoes-e-modelagem]]
- Decisões: [[analise-critica-e-decisoes-v2]]
- Interface que consome esta API: [[plano-frontend]]
- Ordem de construção: [[plano-de-implementacao]]
- Requisitos: [[prd-adspy-proprio]]
- Coleta provada: [[resultado-fase-0-coleta]]
- Assinaturas: [[enriquecimento-funil-e-checkout]]
