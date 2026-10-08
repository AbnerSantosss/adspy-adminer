---
tipo: tecnico
atualizado: 2026-09-27
tags: [stack, fastapi, python, postgresql, nextjs, tailwind, curl-cffi, docker]
fontes: [engenharia-de-software, stack-benchmark]
---

# Stack Tecnológica Recomendada para Uso Próprio

Para desenvolver uma ferramenta de inteligência de anúncios de uso pessoal eficiente, confiável e barata, a escolha das tecnologias deve priorizar:
1. **Velocidade assíncrona** (raspagem e download de dezenas de páginas sem travar o sistema).
2. **Capacidade nativa de evasão anti-bot** (emulação de TLS e navegadores reais).
3. **Busca e filtragem instantânea** em centenas de milhares de anúncios.
4. **Baixa pegada de memória e manutenção quase zero**.

Abaixo está a especificação da stack ideal testada e recomendada.

---

## 1. Visão Geral das Tecnologias

| Camada | Tecnologia Selecionada | Justificativa Técnica |
| :--- | :--- | :--- |
| **Linguagem Principal (Backend)** | **Python 3.11+** | Ecossistema imbatível para web scraping (`curl_cffi`), automação, processamento de dados e integração com IA. |
| **Framework de API** | **FastAPI** | Altíssimo desempenho assíncrono (`asyncio`), documentação Swagger automática, tipagem forte com Pydantic v2. |
| **Motor de Scraping HTTP** | **`curl_cffi`** | Suporte nativo a emulação de TLS/JA3/JA4 fingerprinting do Chrome, essencial para a Meta Ad Library sem bloqueios. |
| **Motor de Automação Headless** | **Playwright Python** | Utilizado como contingência quando páginas de concorrentes exigem execução pesada de JavaScript ou evasão de Cloudflare. |
| **Banco de Dados Principal** | **PostgreSQL 16** | Confiável, com suporte nativo a campos JSONB (para snapshots brutos da Meta) e índices `pg_trgm` para busca textual ultra-rápida. |
| **Fila & Cache de Tarefas** | **Redis + ARQ ou Celery** | Fila leve para gerenciar tarefas assíncronas de enriquecimento de landing pages e downloads de vídeos. |
| **Armazenamento de Mídia** | **Cloudflare R2** ou **Storage Local** | O Cloudflare R2 oferece 10 GB gratuitos mensais e **zero taxa de saída (egress fees)**, ou MinIO/pasta local com Docker. |
| **Frontend / Dashboard** | **Next.js 15 (App Router) + Tailwind CSS** | Renderização rápida, componentes modernos (shadcn/ui), filtros dinâmicos reativos com Zustand ou React Query. |
| **Extensão de Navegador** | **Chrome Extension Manifest V3** | JavaScript moderno modular com Vite para comunicação direta com a API do backend. |
| **Camada de IA (Copy & Roteiros)** | **Google Gemini API (`google-genai`)** | Análise multimodal de imagens e transcrição/geração de novas copies e ganchos em segundos a custo baixíssimo ou gratuito. |

---

## 2. Por que Python + FastAPI para o Backend de Scraping?

Embora o ecossistema Node.js seja excelente para web apps, o **Python** possui uma vantagem definitiva em projetos de raspagem avançada de redes sociais:
- **`curl_cffi`**: Nenhuma biblioteca Node.js oferece emulação de impressões digitais de TLS/HTTP2 de forma tão estável e livre de dependências externas quanto o wrapper C do curl_cffi em Python.
- **Manipulação de Mídia com `ffmpeg-python`**: Extração de frames, compressão de vídeo e geração de thumbnails de anúncios em 2 linhas de código.
- **Processamento de Dados**: Criação do ranking de escala usando operações vetorizadas de pontuação.

---

## 3. Estrutura de Pastas do Repositório do Projeto

A organização de código recomendada para o projeto é uma estrutura Monorepo modular e limpa:

```text
meu-adspy/
├── docker-compose.yml           # Orquestração: Postgres, Redis, Backend, Frontend
├── .env.example                 # Configurações de banco, chaves e caminhos
│
├── backend/                     # API e Workers (Python FastAPI)
│   ├── app/
│   │   ├── main.py              # Ponto de entrada FastAPI
│   │   ├── config.py            # Variáveis de ambiente e settings
│   │   ├── database.py          # Conexão SQLAlchemy / AsyncSession
│   │   ├── models/              # Modelos SQLAlchemy (Ad, Page, Media, etc.)
│   │   ├── schemas/             # Schemas Pydantic para validação
│   │   ├── routers/             # Rotas: /ads, /quentes, /scraper, /extension
│   │   ├── scrapers/            # Motores: meta_library.py, landing_page.py
│   │   ├── workers/             # Processamento de filas (tasks assíncronas)
│   │   └── services/            # Lógica de escala, IA e hashing de criativos
│   ├── requirements.txt
│   └── Dockerfile
│
├── frontend/                    # Dashboard Web (Next.js + Tailwind)
│   ├── src/
│   │   ├── app/                 # Páginas: / (Feed), /quentes, /esteira, /anuncio/[id]
│   │   ├── components/          # Cards de anúncio, filtros, player de vídeo
│   │   ├── lib/                 # Chamadas de API e utilitários
│   │   └── hooks/               # Custom hooks de filtro e favoritos
│   ├── package.json
│   └── Dockerfile
│
└── extension/                   # Extensão Chrome (Manifest V3)
    ├── manifest.json            # Configuração Manifest V3
    ├── popup.html / popup.js    # Controle da extensão (ligar/desligar auto-scroll)
    ├── content.js               # Injeção de CSS Turbo e interceptação de anúncios
    └── background.js            # Envio de dados para http://localhost:8000
```

---

## 4. Orquestração com Docker Compose

Para rodar todo o ecossistema com um único comando (`docker compose up -d`):

```yaml
version: '3.8'

services:
  postgres:
    image: postgres:16-alpine
    container_name: adspy_postgres
    restart: unless-stopped
    environment:
      POSTGRES_USER: adspy_user
      POSTGRES_PASSWORD: adspy_secure_password
      POSTGRES_DB: adspy_db
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data

  redis:
    image: redis:7-alpine
    container_name: adspy_redis
    restart: unless-stopped
    ports:
      - "6379:6379"

  backend:
    build: ./backend
    container_name: adspy_backend
    restart: unless-stopped
    command: uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
    ports:
      - "8000:8000"
    environment:
      DATABASE_URL: postgresql+asyncpg://adspy_user:adspy_secure_password@postgres:5432/adspy_db
      REDIS_URL: redis://redis:6379/0
    volumes:
      - ./backend:/app
      - media_storage:/app/storage/media
    depends_on:
      - postgres
      - redis

  frontend:
    build: ./frontend
    container_name: adspy_frontend
    restart: unless-stopped
    ports:
      - "3000:3000"
    environment:
      NEXT_PUBLIC_API_URL: http://localhost:8000
    depends_on:
      - backend

volumes:
  postgres_data:
  media_storage:
```

---

## 5. Conexões na Wiki

- Ver a modelagem detalhada das tabelas SQL: [[modelagem-banco-de-dados]]
- Snippets de código prontos para copiar e rodar: [[scripts-e-snippets-de-codigo]]
- Guia de execução em fases (MVP): [[roadmap-desenvolvimento-mvp]]
- Arquitetura geral do sistema: [[arquitetura-sistema-proprio]]
