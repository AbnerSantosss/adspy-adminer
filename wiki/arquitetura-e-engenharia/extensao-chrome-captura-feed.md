---
tipo: tecnico
atualizado: 2026-09-27
tags: [chrome-extension, manifest-v3, feed-interception, dom-manipulation, sponsored-ads, auto-scroll]
fontes: [adminer-extractor-teardown, chrome-extension-docs]
---

# Extensão Chrome para Captura e Filtragem de Feed (Estilo Adminer Extractor)

> [!WARNING] Reclassificada como opcional em 2026-09-28 — ver [[prd-adspy-proprio]] §6 (M10)
> A extensão é a única parte do sistema que opera com **conta logada**, portanto sujeita aos Termos da Meta e a bloqueio de conta. Foi movida para a última fase, com rolagem automática desligada por padrão e recomendação de usar conta secundária.

A extensão de navegador é o componente que transforma a sua navegação comum no Facebook em um **aspirador automatizado de anúncios de alta qualidade**. Ela resolve a maior lacuna da Meta Ad Library: **a captura de dados de engajamento social em tempo real (curtidas, comentários e compartilhamentos)**.

---

## 1. Arquitetura da Extensão (Manifest V3)

A extensão é construída seguindo o padrão moderno **Chrome Extensions Manifest V3**:

```mermaid
graph TD
    subgraph "Navegador do Usuário (Facebook Feed)"
        FB[Facebook Feed - web.facebook.com] --> CS[Content Script / Injetado na Página]
        CS --> |1. Oculta Posts Orgânicos| CSS[Injeção de CSS Turbo Feed]
        CS --> |2. Rolagem Automática| AS[Auto-Scroll Engine]
        CS --> |3. Intercepta Dados| INT[Network Interceptor / DOM Parser]
    end

    subgraph "Extensão (Background & UI)"
        INT --> BG[Background Service Worker]
        POP[Popup UI - Liga/Desliga & Status] --> BG
    end

    subgraph "Seu Backend Próprio"
        BG --> |POST /api/ingest/extension-ad| API[FastAPI / Node Server]
        API --> DB[(Banco de Dados PostgreSQL)]
    end
```

---

## 2. As Três Funções Centrais da Extensão

### Função 1: Feed "Turbo" (Modo Somente Anúncios)
No feed normal do Facebook, apenas cerca de 1 em cada 4 ou 5 publicações é um anúncio patrocinado. A extensão:
- Injeta uma folha de estilo ou mutação de DOM que identifica elementos que **NÃO** possuem o marcador de "Patrocinado".
- Define `display: none !important` para todos os posts orgânicos (fotos de parentes, grupos, memes).
- **Resultado visual**: O feed se torna uma vitrine ininterrupta de anúncios patrocinados, um após o outro.

### Função 2: Auto-Scroll Inteligente (Mineração no Piloto Automático)
- Um timer aciona a rolagem suave da página (`window.scrollBy({ top: 800, behavior: 'smooth' })`).
- Incorpora pausas aleatórias (1,5 a 3 segundos) quando um novo anúncio entra na tela, simulando o tempo de leitura de um usuário humano para evitar gatilhos anti-bot do Facebook.
- Conforme novos blocos de posts são renderizados no DOM, eles são lidos e processados instantaneamente.

### Função 3: Interceptação de Métricas Sociais Vivas
Para cada anúncio que entra na visualização:
- **Página Anunciante**: Nome, foto de perfil, link da fanpage e ID da página.
- **Texto do Anúncio (Copy)**: O texto primário da publicação.
- **Mídia**: URL do vídeo em resolução original ou imagem em alta definição.
- **Link de Destino**: A URL completa do botão de CTA (incluindo parâmetros de rastreamento).
- **Métricas Sociais**:
  - Quantidade de curtidas e reações emocionais (Amei, Uau, etc.).
  - Quantidade de comentários.
  - Quantidade de compartilhamentos.
  - Link permanente do post (`permalink`).

---

## 3. Estratégias de Detecção de "Patrocinado" no Facebook

O Facebook tenta ofuscar a palavra "Patrocinado" no DOM usando diversas técnicas para despistar ad blockers:
- Divisão da palavra em dezenas de `<span>` com letras misturadas em ordem aleatória via CSS `order`.
- Inserção de caracteres de largura zero (*zero-width spaces*).
- Uso de elementos SVG com texto em caminhos vetoriais.

### Métodos Confiáveis de Detecção em 2025/2026:

#### Método A: Interceptação de Rede (Network Hooking no `MAIN` World)
O método mais limpo e imune a mudanças de CSS é injetar um script no contexto principal da página (`world: "MAIN"`) que intercepta o `fetch` nativo:
- As publicações chegam via `POST https://www.facebook.com/api/graphql/`.
- No JSON retornado, os nós de anúncio possuem propriedades estruturadas explícitas como:
  - `sponsored_data`
  - `call_to_action`
  - `ad_id` / `client_token`
  - `feedback.comet_ufi_summary.reaction_count`
- A extensão lê esses nós diretamente da resposta JSON antes mesmo que o React desenhe os elementos na tela!

#### Método B: Inspecionar Atributos Acessíveis (Fallback DOM)
- Verificar links que apontam para `ads/about` ou seletores ARIA:
  ```javascript
  const isSponsored = Array.from(postElement.querySelectorAll('a')).some(a => 
      a.href.includes('/ads/about') || 
      a.getAttribute('aria-label') === 'Patrocinado' ||
      a.innerText.trim() === 'Patrocinado'
  );
  ```

---

## 4. Comunicação com a API Própria

Quando a extensão extrai um anúncio completo, ela despacha o payload via `fetch` para o seu backend local ou servidor pessoal:

```json
{
  "source": "chrome_extension_feed",
  "page_name": "Loja Alfa Ofertas",
  "page_url": "https://www.facebook.com/lojaalfaofertas",
  "post_url": "https://www.facebook.com/1092837465/posts/987123456",
  "ad_text": "Queima de estoque! Garanta o seu fone com cancelamento de ruído com 50% OFF.",
  "cta_text": "Comprar Agora",
  "destination_url": "https://lojaalfa.com/products/fone-pro?utm_source=meta...",
  "media_type": "video",
  "media_url": "https://video.xx.fbcdn.net/...mp4",
  "likes_count": 1420,
  "comments_count": 185,
  "shares_count": 94,
  "captured_at": "2026-09-27T23:25:00Z"
}
```

O endpoint no backend recebe esse payload, gera um hash de deduplicação (para não duplicar o mesmo anúncio capturado várias vezes) e dispara a fila de enriquecimento da Landing Page.

---

## 5. Conexões na Wiki

- Como construir o código da extensão passo a passo: [[scripts-e-snippets-de-codigo]]
- Como o backend processa e armazena os dados enviados: [[arquitetura-sistema-proprio]]
- Enriquecimento da URL de destino (`destination_url`): [[enriquecimento-funil-e-checkout]]
- Cálculo de score usando as métricas sociais capturadas: [[algoritmo-deteccao-escala-em-alta]]
