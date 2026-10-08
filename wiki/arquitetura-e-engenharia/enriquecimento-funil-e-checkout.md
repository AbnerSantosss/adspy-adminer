---
tipo: tecnico
atualizado: 2026-09-27
tags: [enriquecimento, landing-page, checkout, pandavideo, vturb, shopify, yampi, cartpanda]
fontes: [engenharia-reversa-funil, web-scraping]
---

# Enriquecimento de Funil, Landing Page e Detecção de Checkout

O criativo do anúncio representa apenas 50% da equação de um produto escalando. Os outros 50% estão na **página de vendas (Landing Page)**: a promessa da oferta, a estrutura do funil, o player de vídeo e a tecnologia de checkout.

Esta página detalha a engenharia do **Worker de Enriquecimento de Landing Page**, responsável por inspecionar a URL de destino de cada anúncio capturado.

---

## 1. Fluxo de Vida do Worker de Enriquecimento

```mermaid
sequenceDiagram
    autonumber
    participant Queue as Fila Redis
    participant Worker as Worker de Enriquecimento
    participant Target as Landing Page Concorrente
    participant Storage as Object Storage (S3/MinIO)
    participant DB as Banco PostgreSQL

    Queue->>Worker: Mensagem { ad_id, link_url, raw_media_url }
    Worker->>Target: GET com Seguimento de Redirecionamentos (301/302)
    Target-->>Worker: Resposta HTML Canônica + Headers
    Worker->>Worker: 1. Analisa Assinaturas de Checkout (Shopify, Yampi, CartPanda)
    Worker->>Worker: 2. Analisa Assinaturas de Player VSL (PandaVideo, VTurb)
    Worker->>Worker: 3. Extrai Título, Preço e Pixels (Meta, TikTok)
    Worker->>Worker: 4. Baixa Mídia MP4 e envia para Storage Permanente
    Worker->>Storage: Upload do Criativo (.mp4 / .jpg)
    Storage-->>Worker: Retorna URL Interna Permanente
    Worker->>DB: UPDATE ads SET landing_page_id, checkout, vsl, media_url
```

---

## 2. Padrões de Assinatura Tecnológica (Fingerprints)

Para classificar automaticamente cada página de forma instantânea sem renderização pesada de navegador, o worker procura padrões específicos no código HTML:

### A. Plataformas de Checkout e E-commerce

| Plataforma | Padrões de Detecção no HTML / DOM | Categoria |
| :--- | :--- | :--- |
| **Shopify** | `cdn.shopify.com`<br/>`window.Shopify`<br/>`/cart.js`<br/>`myshopify.com` | Dropshipping / E-commerce Global |
| **CartPanda** | `cartpanda.com`<br/>`cdn.cartpanda.com`<br/>`api.cartpanda.com`<br/>`cartpanda-checkout` | Dropshipping Brasil Alta Conversão |
| **Yampi** | `yampi.io`<br/>`api.yampi.com.br`<br/>`yampi-checkout`<br/>`d335luupugisy2.cloudfront.net` | Dropshipping Brasil Líder |
| **WooCommerce** | `wp-content/plugins/woocommerce`<br/>`woocommerce-checkout`<br/>`wc-ajax` | WordPress E-commerce |
| **Appmax** | `appmax.com.br`<br/>`checkout.appmax.com.br`<br/>`appmax-payment` | Gateway & Checkout Otimizado |
| **Vega Checkout** | `vegacheckout.com.br`<br/>`api.vegacheckout` | Checkout de Alta Conversão |

### B. Plataformas de Infoprodutos e Afiliados

| Plataforma | Padrões de Detecção no HTML / Links | Categoria |
| :--- | :--- | :--- |
| **Kiwify** | `kiwify.com.br`<br/>`pay.kiwify.com.br`<br/>`kiwify-checkout` | Infoprodutos / Cursos / Mentorias |
| **Hotmart** | `hotmart.com`<br/>`pay.hotmart.com`<br/>`hotmart-widget` | Infoprodutos Líder Global |
| **PerfectPay** | `perfectpay.com.br`<br/>`go.perfectpay.com.br` | Ofertas Diretas / Afiliados |
| **Monetizze** | `monetizze.com.br`<br/>`app.monetizze.com.br` | Físicos e Digitais |
| **Eduzz** | `eduzz.com`<br/>`sun.eduzz.com` | Infoprodutos |
| **Braip** | `braip.com`<br/>`ev.braip.com` | Físicos e Nutracêuticos |
| **Cakto** | `cakto.com.br`<br/>`pay.cakto.com.br` | Checkout Rápido de Infoprodutos |

### C. Players de VSL (Video Sales Letters)

| Player | Padrões de Detecção no HTML | Importância |
| :--- | :--- | :--- |
| **PandaVideo** | `scripts.pandavideo.com.br`<br/>`player-vz-`<br/>`b-vz-`<br/>`pandavideo.com.br/embed` | O player número 1 de VSL no Brasil (anti-vazamento, alta retenção) |
| **VTurb** | `scripts.vturb.com.br`<br/>`cdn.vturb.com.br`<br/>`smartplayer` | Player voltado para métricas de conversão de vídeo |
| **Wistia** | `fast.wistia.net`<br/>`wistia_embed`<br/>`wistia.com` | Tradicional corporativo e VSLs internacionais |
| **Vimeo** | `player.vimeo.com`<br/>`vimeo.com/api` | Player genérico de streaming |
| **YouTube** | `youtube.com/embed`<br/>`youtu.be` | Comum em páginas de baixa sofisticação |

---

## 3. Resolução de Cloakers e Encurtadores de Links

Muitos anunciantes utilizam encurtadores (`bit.ly`, `tinyurl.com`, `linktr.ee`) ou cloakers de tráfego (para esconder ofertas agressivas dos revisores da Meta).

### Estratégia de Navegação do Worker:
1. **User-Agent Real de Smartphone**: O crawler deve enviar o header de um dispositivo móvel recente (ex: iPhone Safari ou Android Chrome), pois muitos anunciantes só mostram a oferta para tráfego mobile.
2. **Seguir Redirecionamentos HTTP**:
   ```python
   response = client.get(
       ad_link, 
       follow_redirects=True, 
       headers={"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X)..."},
       timeout=15.0
   )
   final_url = str(response.url)
   ```
3. **Isolamento de Domínio e Slug**: Extrai o domínio raiz para identificar a loja e agrupar múltiplos anúncios que levam ao mesmo produto.

---

## 4. Download e Arquivamento de Vídeos e Criativos

A Meta utiliza URLs dinâmicas e assinadas para servir mídias (`fbcdn.net`). Esses links possuem parâmetros de expiração (`oe=...&oh=...`) e costumam parar de funcionar após 7 a 30 dias.

Para garantir que a sua wiki e acervo pessoal de criativos nunca quebrem:
1. O worker faz o download do arquivo de vídeo (`.mp4`) assim que ele é indexado.
2. Salva o arquivo no storage permanente (diretório local `/data/media/` ou bucket compatível com S3/MinIO).
3. Gera uma thumbnail otimizada em WebP para carregamento instantâneo no seu dashboard.

---

## 5. Conexões na Wiki

- Ver o código Python completo do analisador de Landing Page: [[scripts-e-snippets-de-codigo]]
- Como essas tecnologias afetam o Score de Escala: [[algoritmo-deteccao-escala-em-alta]]
- Como as informações da Landing Page são salvas no banco: [[modelagem-banco-de-dados]]
- Visão geral da arquitetura dos workers: [[arquitetura-sistema-proprio]]
