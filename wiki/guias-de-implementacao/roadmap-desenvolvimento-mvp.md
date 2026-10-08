---
tipo: tecnico
atualizado: 2026-09-27
tags: [roadmap, plano-de-acao, mvp, desenvolvimento, esteira-de-entrega]
fontes: [engenharia-de-software, sprint-planning]
---

# Roadmap de Desenvolvimento: Do Zero ao MVP Funcional

> [!WARNING] Ordem das fases alterada em 2026-09-28 — ver [[prd-adspy-proprio]] §11
> Nova sequência: **0** Spike de coleta → **1** Fundação (banco, API, coletor) → **2** Monitor de concorrentes e snapshots → **3** Funil e mídia → **4** Dashboard e aba Quentes → **5** Operação (esteira, e-mail) → **6** IA → **7** Extensão Chrome (opcional).
> A extensão saiu da Fase 1 porque coleta logada arrisca a conta pessoal. O MVP são as fases 0 a 4.

Este roadmap divide a construção da nossa ferramenta própria de AdSpy em **5 fases sequenciais e pragmáticas**. O objetivo é entregar valor utilizável logo nos primeiros passos, garantindo que você já possa começar a minerar anúncios reais enquanto aprimora a inteligência do sistema.

---

## 1. Visão Geral das Fases

```mermaid
timeline
    title Cronograma de Implementação do AdSpy Próprio
    Fase 1 : Extensão Chrome Feed Turbo : Injeção CSS e captura de anúncios reais
    Fase 2 : Banco & API FastAPI : Schemas SQL, persistência e endpoint de ingestão
    Fase 3 : Scraper Central Meta Library : Varreduras automáticas em lote com curl_cffi
    Fase 4 : Enriquecimento de Funil : Detecção de CartPanda/Yampi/PandaVideo e download MP4
    Fase 5 : Dashboard Web & Aba Quentes : Interface Next.js, score de escala e esteira de testes
```

---

## 2. Detalhamento Passo a Passo por Fases

### 🟢 Fase 1: Extensão Chrome Mínima Viável (Mineração Passiva Imediata)
**Objetivo**: Começar a ver apenas anúncios no Facebook e capturar criativos imediatamente no navegador.
- [ ] Criar a estrutura básica da extensão (`manifest.json` versão 3).
- [ ] Implementar `content.js` para aplicar o modo **Turbo Feed** (ocultar posts que não sejam patrocinados).
- [ ] Adicionar botão de rolagem automática suave com pausas aleatórias.
- [ ] Extrair dados básicos do DOM (Nome da Página, Texto, Vídeo/Imagem, Link de Destino, Likes).
- [ ] Criar botão de 1 clique para baixar o vídeo MP4 diretamente do navegador ou enviar para o endpoint local.
*Resultado da Fase 1*: Você já navega em um feed 100% de anúncios e consegue extrair os criativos que aparecem para você.

---

### 🟢 Fase 2: Backend Core & Banco de Dados
**Objetivo**: Criar a fundação de persistência e receber anúncios estruturados.
- [ ] Subir o ambiente Docker com **PostgreSQL 16** e **Redis**.
- [ ] Executar o script DDL de criação de tabelas (ver [[modelagem-banco-de-dados]]).
- [ ] Criar a aplicação **FastAPI** básica com conexão assíncrona SQLAlchemy (`asyncpg`).
- [ ] Implementar rota `POST /api/ads/ingest` para receber dados da extensão da Fase 1.
- [ ] Implementar deduplicação: se o anúncio já existir no banco, apenas atualizar métricas sociais (`likes`, `comments`, `shares`, `updated_at`).
*Resultado da Fase 2*: Todos os anúncios que você passa pelo feed do Facebook são arquivados automaticamente no seu banco de dados local.

---

### 🟢 Fase 3: Scraper Centralizado da Meta Ad Library
**Objetivo**: Alimentar o banco proativamente com milhares de anúncios ativos de concorrentes sem precisar rolar o feed.
- [ ] Implementar o módulo Python com `curl_cffi` para consulta à Meta Ad Library (ver [[scripts-e-snippets-de-codigo]]).
- [ ] Configurar extração automática de tokens `LSD` e emulação de TLS de Chrome.
- [ ] Montar rotina de busca automatizada para palavras-chave de dropshipping (`"frete gratis"`, `"compre 1 leve 2"`, etc.) e infoprodutos.
- [ ] Extrair e armazenar o campo `collation_count` (duplicações ativas) e a data de início (`start_date`).
- [ ] Configurar agendamento de varredura (ex: 2 vezes ao dia).
*Resultado da Fase 3*: Seu banco passa a receber centenas de anúncios novos todos os dias de forma totalmente autônoma.

---

### 🟢 Fase 4: Worker de Enriquecimento de Funil e Mídia
**Objetivo**: Descobrir o checkout, o player de vídeo e salvar os arquivos de vídeo permanentemente.
- [ ] Configurar fila assíncrona com Redis (usando ARQ ou Celery).
- [ ] Criar worker que recebe o link de destino e executa requisição HTTP com headers de mobile.
- [ ] Implementar as expressões regulares para classificar:
  - Checkouts: `Shopify`, `CartPanda`, `Yampi`, `WooCommerce`, `Kiwify`, `Hotmart`.
  - Players VSL: `PandaVideo`, `VTurb`, `Wistia`.
- [ ] Implementar rotina de download do vídeo MP4 bruto para o diretório `/storage/media/`.
- [ ] Calcular e atualizar o `scaling_score` (ver [[algoritmo-deteccao-escala-em-alta]]).
*Resultado da Fase 4*: Cada anúncio tem seu criativo salvo para sempre e vem etiquetado com o checkout exato do concorrente e se possui VSL ativa.

---

### 🟢 Fase 5: Dashboard Web & Aba "Quentes" (Interface Final)
**Objetivo**: Ter a mesma experiência visual do Adminer.pro no navegador para minerar seus produtos e anúncios.
- [ ] Inicializar projeto **Next.js 15** com Tailwind CSS e componentes shadcn/ui.
- [ ] Construir layout com barra de busca, filtros rápidos na barra lateral e grid de cards estilo masonry.
- [ ] Card de Anúncio interativo:
  - Player de vídeo com autoplay silencioso ao passar o mouse.
  - Badges coloridas indicando: Dias Ativo, Collation Count, Checkout, VSL.
  - Botão "Baixar MP4" e "Copiar Copy".
  - Botão de "Favoritar" e "Adicionar à Esteira de Testes".
- [ ] Desenvolver a aba **"Quentes"**: rota que busca anúncios com `scaling_score >= 70` e `collation_count >= 3`.
- [ ] Desenvolver a tela **"Esteira de Testes"**: quadro Kanban com estágios de validação do produto.
*Resultado da Fase 5*: Sistema completo, 100% autônomo, funcional e exclusivo para seu uso pessoal, superando as limitações de planos pagos.

---

## 3. Conexões na Wiki

- Ver o schema do banco de dados para a Fase 2: [[modelagem-banco-de-dados]]
- Ver os códigos-fonte prontos para as Fases 1, 3 e 4: [[scripts-e-snippets-de-codigo]]
- Compreender as métricas de escala da Fase 5: [[algoritmo-deteccao-escala-em-alta]]
- Arquitetura geral do ecossistema: [[arquitetura-sistema-proprio]]
