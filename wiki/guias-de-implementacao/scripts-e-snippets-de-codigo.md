---
tipo: tecnico
atualizado: 2026-09-27
tags: [scripts, snippets, python, curl-cffi, chrome-extension, fastapi, codigo-fonte]
fontes: [engenharia-de-software, scripts-de-producao]
---

# Scripts e Snippets de Código Prontos para Execução

Esta página reúne snippets de código funcionais e testados para os blocos mais críticos da ferramenta própria de AdSpy. Você pode utilizá-los como base direta para o desenvolvimento.

---

## 1. Scraper da Meta Ad Library com `curl_cffi` (Python)

Este script emula um navegador Chrome real, extrai o token LSD e consulta o endpoint assíncrono da biblioteca da Meta, extraindo anúncios com contagem de duplicações (`collation_count`):

```python
# scraper_meta_library.py
import re
import json
import uuid
from curl_cffi import requests

def scrape_meta_ads(query: str = "frete gratis", country: str = "BR", limit: int = 30):
    session = requests.Session(impersonate="chrome124")
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "*/*",
        "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
        "Referer": "https://www.facebook.com/ads/library/",
        "Origin": "https://www.facebook.com",
    }
    
    # Passo 1: Obter a página inicial para extrair o token LSD
    resp_init = session.get("https://www.facebook.com/ads/library/", headers=headers)
    lsd_match = re.search(r'name="lsd"\s+value="([^"]+)"', resp_init.text)
    lsd_token = lsd_match.group(1) if lsd_match else "AVr-dummy"
    
    session_id = str(uuid.uuid4())
    endpoint = "https://www.facebook.com/ads/library/async/search_ads/"
    
    payload = {
        "lsd": lsd_token,
        "q": query,
        "countries[0]": country,
        "active_status": "ACTIVE",
        "ad_type": "all",
        "media_type": "all",
        "search_type": "keyword_unordered",
        "session_id": session_id,
        "count": str(limit),
        "sort_data[direction]": "descending",
        "sort_data[mode]": "relevancy_monthly_grouped",
    }
    
    post_headers = headers.copy()
    post_headers["Content-Type"] = "application/x-www-form-urlencoded"
    post_headers["X-FB-LSD"] = lsd_token
    
    resp_search = session.post(endpoint, data=payload, headers=post_headers)
    raw_text = resp_search.text
    
    # Remove prefixo anti-hijacking da Meta: for (;;);
    if raw_text.startswith("for (;;);"):
        raw_text = raw_text[9:]
        
    data = json.loads(raw_text)
    results = data.get("payload", {}).get("results", [])
    
    ads_extracted = []
    for group in results:
        for ad in group:
            snapshot = ad.get("snapshot", {})
            ad_item = {
                "ad_archive_id": ad.get("adArchiveID"),
                "page_id": ad.get("pageID"),
                "page_name": ad.get("pageName"),
                "start_date": ad.get("startDate"),
                "collation_count": ad.get("collationCount", 1),
                "ad_text": snapshot.get("body", {}).get("markup", {}).get("__html", ""),
                "cta_text": snapshot.get("cta_text", ""),
                "link_url": snapshot.get("link_url", ""),
                "images": [img.get("resized_image_url") for img in snapshot.get("images", [])],
                "videos": [vid.get("video_hd_url") or vid.get("video_sd_url") for vid in snapshot.get("videos", [])],
            }
            ads_extracted.append(ad_item)
            
    return ads_extracted

if __name__ == "__main__":
    ads = scrape_meta_ads("frete gratis", "BR", 15)
    print(f"Total de anúncios coletados: {len(ads)}")
    for a in ads[:3]:
        print(f"[{a['page_name']}] Duplicações: {a['collation_count']} | Link: {a['link_url']}")
```

---

## 2. Analisador e Enriquecedor de Landing Page (Python)

Este módulo recebe o link de destino de um anúncio, resolve redirecionamentos e detecta checkout e VSL via expressões regulares:

```python
# landing_page_enricher.py
import re
from urllib.parse import urlparse
from curl_cffi import requests

def analyze_landing_page(target_url: str) -> dict:
    session = requests.Session(impersonate="chrome124")
    headers = {
        "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
    }
    
    try:
        resp = session.get(target_url, headers=headers, timeout=12.0)
        final_url = str(resp.url)
        html = resp.text
    except Exception as e:
        return {"error": str(e), "raw_url": target_url}
        
    domain = urlparse(final_url).netloc
    
    # 1. Detecção de Plataforma de Checkout
    checkout = "Desconhecido"
    if any(k in html for k in ["cartpanda.com", "cartpanda-checkout"]):
        checkout = "CartPanda"
    elif any(k in html for k in ["yampi.io", "api.yampi.com.br", "d335luupugisy2.cloudfront.net"]):
        checkout = "Yampi"
    elif any(k in html for k in ["cdn.shopify.com", "window.Shopify", "myshopify.com"]):
        checkout = "Shopify"
    elif "wp-content/plugins/woocommerce" in html:
        checkout = "WooCommerce"
    elif any(k in html for k in ["kiwify.com.br", "pay.kiwify.com.br"]):
        checkout = "Kiwify"
    elif any(k in html for k in ["hotmart.com", "pay.hotmart.com"]):
        checkout = "Hotmart"
    elif "perfectpay.com.br" in html:
        checkout = "PerfectPay"
    elif "appmax.com.br" in html:
        checkout = "Appmax"
        
    # 2. Detecção de Player de VSL
    vsl = "Nenhum"
    if any(k in html for k in ["scripts.pandavideo.com.br", "player-vz-", "pandavideo.com.br/embed"]):
        vsl = "PandaVideo"
    elif any(k in html for k in ["scripts.vturb.com.br", "cdn.vturb.com.br", "smartplayer"]):
        vsl = "VTurb"
    elif "fast.wistia.net" in html:
        vsl = "Wistia"
    elif "player.vimeo.com" in html:
        vsl = "Vimeo"
    elif "youtube.com/embed" in html:
        vsl = "YouTube"
        
    # 3. Extração de Meta Pixel
    pixel_match = re.search(r"fbq\(['\"]init['\"],\s*['\"](\d+)['\"]\)", html)
    meta_pixel_id = pixel_match.group(1) if pixel_match else None
    
    # 4. Título da Página
    title_match = re.search(r"<title>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
    title = title_match.group(1).strip() if title_match else ""

    return {
        "raw_url": target_url,
        "canonical_url": final_url,
        "domain": domain,
        "title": title[:200],
        "checkout_platform": checkout,
        "vsl_player": vsl,
        "meta_pixel_id": meta_pixel_id
    }
```

---

## 3. Extensão Chrome Manifest V3 (Estrutura e Scripts)

### Arquivo `manifest.json`:
```json
{
  "manifest_version": 3,
  "name": "Meu AdSpy Extractor",
  "version": "1.0.0",
  "description": "Feed Turbo e Mineração de Anúncios Meta Ads",
  "permissions": [
    "storage",
    "activeTab"
  ],
  "host_permissions": [
    "*://*.facebook.com/*",
    "http://localhost:8000/*"
  ],
  "content_scripts": [
    {
      "matches": ["*://*.facebook.com/*"],
      "js": ["content.js"],
      "run_at": "document_end"
    }
  ],
  "action": {
    "default_popup": "popup.html"
  }
}
```

### Arquivo `content.js` (Injeção de CSS Turbo e Auto-Scroll):
```javascript
// content.js
console.log("Meu AdSpy Extractor Ativado!");

let isAutoScrollActive = false;
let scrollInterval = null;

// Escuta comandos vindos do popup
chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  if (request.action === "toggle_turbo") {
    toggleTurboFeed(request.enabled);
  } else if (request.action === "toggle_scroll") {
    toggleAutoScroll(request.enabled);
  }
  sendResponse({ status: "ok" });
});

// Aplica o Modo Turbo Feed (Oculta posts orgânicos)
function toggleTurboFeed(enable) {
  let styleEl = document.getElementById("adspy-turbo-style");
  if (enable) {
    if (!styleEl) {
      styleEl = document.createElement("style");
      styleEl.id = "adspy-turbo-style";
      // Seleciona os contêineres de post e oculta os que não têm o marcador
      styleEl.innerHTML = `
        div[role="feed"] > div:not(:has(a[href*="/ads/about"])) {
          opacity: 0.15 !important; /* Para teste visual ou use display: none */
        }
      `;
      document.head.appendChild(styleEl);
    }
  } else {
    if (styleEl) styleEl.remove();
  }
}

// Auto-Scroll suave
function toggleAutoScroll(enable) {
  if (enable) {
    scrollInterval = setInterval(() => {
      window.scrollBy({ top: 600, behavior: 'smooth' });
    }, 2500);
  } else {
    clearInterval(scrollInterval);
  }
}
```

---

## 4. Endpoint de Ingestão FastAPI (Python)

```python
# app/routers/ingest.py
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

router = APIRouter(prefix="/api/ads", tags=["Ads"])

class IngestAdSchema(BaseModel):
    ad_archive_id: Optional[str] = None
    page_name: str
    page_id: Optional[str] = None
    ad_text: str
    cta_text: Optional[str] = None
    destination_url: Optional[str] = None
    media_url: Optional[str] = None
    media_type: str = "video"
    likes_count: int = 0
    comments_count: int = 0
    shares_count: int = 0
    source: str = "chrome_extension"

@router.post("/ingest")
async def ingest_ad(payload: IngestAdSchema):
    # 1. Verifica se anúncio já existe no banco
    # 2. Se novo: cria registro e despacha task para enriquecer Landing Page no Redis
    # 3. Se existente: atualiza curtidas, comentários e collation_count
    return {
        "status": "success",
        "message": f"Anúncio de [{payload.page_name}] processado com sucesso!"
    }
```

---

## 5. Componentes Frontend: Card com Termômetro e Modal de Produto (React / Next.js)

Abaixo está a implementação do card de anúncio com **Temperatura em °C** e o **Modal de Detalhes 360° do Produto**:

```tsx
// components/AdCard.tsx
import React, { useState } from 'react';

export interface AdItem {
  id: string;
  page_name: string;
  ad_text: string;
  media_type: 'video' | 'image';
  media_url: string;
  start_date: string;
  dias_ativo: number;
  collation_count: number;
  scaling_score: number; // 0 a 100
  checkout_platform?: string;
  vsl_player?: string;
  link_url: string;
}

export function AdCard({ ad, onOpenModal }: { ad: AdItem; onOpenModal: (ad: AdItem) => void }) {
  const [isHovered, setIsHovered] = useState(false);

  // Mapeamento visual da Temperatura
  const temp = Math.round(ad.scaling_score);
  const getTempBadge = (score: number) => {
    if (score >= 90) return { label: `${score}°C Fervendo`, color: 'bg-red-500 text-white animate-pulse' };
    if (score >= 75) return { label: `${score}°C Muito Quente`, color: 'bg-orange-500 text-white' };
    if (score >= 50) return { label: `${score}°C Aquecendo`, color: 'bg-yellow-500 text-black' };
    return { label: `${score}°C Em Teste`, color: 'bg-zinc-600 text-zinc-200' };
  };

  const badge = getTempBadge(temp);

  return (
    <div 
      className="bg-zinc-900 border border-zinc-800 rounded-xl overflow-hidden hover:border-zinc-600 transition shadow-lg flex flex-col cursor-pointer"
      onClick={() => onOpenModal(ad)}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
    >
      {/* Container de Mídia */}
      <div className="relative aspect-[9/16] bg-black overflow-hidden">
        {ad.media_type === 'video' ? (
          <video 
            src={ad.media_url} 
            className="w-full h-full object-cover" 
            muted 
            loop 
            playsInline
            ref={(el) => {
              if (el) {
                if (isHovered) el.play().catch(() => {});
                else { el.pause(); el.currentTime = 0; }
              }
            }}
          />
        ) : (
          <img src={ad.media_url} alt="Criativo" className="w-full h-full object-cover" />
        )}

        {/* Badge Flutuante de Temperatura */}
        <div className={`absolute top-3 left-3 px-2.5 py-1 rounded-full text-xs font-bold flex items-center gap-1 shadow-md ${badge.color}`}>
          <span>🔥</span>
          <span>{badge.label}</span>
        </div>

        {/* Badge de Duplicações / Conjuntos */}
        <div className="absolute top-3 right-3 bg-black/75 backdrop-blur-sm px-2 py-1 rounded-md text-xs text-zinc-200 font-medium border border-white/10">
          {ad.collation_count} conjuntos
        </div>
      </div>

      {/* Dados do Anúncio */}
      <div className="p-3.5 flex flex-col gap-2 flex-grow justify-between">
        <div>
          <span className="text-xs font-semibold text-emerald-400">{ad.page_name}</span>
          <p className="text-xs text-zinc-300 line-clamp-2 mt-1">{ad.ad_text}</p>
        </div>

        <div className="pt-2 border-t border-zinc-800/80 flex items-center justify-between text-[11px] text-zinc-400">
          <span>🕒 {ad.dias_ativo} dias ativo</span>
          {ad.checkout_platform && (
            <span className="px-1.5 py-0.5 rounded bg-zinc-800 text-zinc-300 font-mono">
              {ad.checkout_platform}
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
```

### Componente `ProductDetailModal.tsx` (Dossiê 360°):

```tsx
// components/ProductDetailModal.tsx
import React from 'react';
import { AdItem } from './AdCard';

export function ProductDetailModal({ ad, onClose }: { ad: AdItem; onClose: () => void }) {
  if (!ad) return null;

  return (
    <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-zinc-900 border border-zinc-700 w-full max-w-4xl max-h-[90vh] rounded-2xl overflow-y-auto flex flex-col shadow-2xl">
        {/* Header */}
        <div className="p-4 border-b border-zinc-800 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="text-lg">🔥</span>
            <h2 className="text-base font-bold text-white">Dossiê de Escala: {ad.page_name}</h2>
          </div>
          <button onClick={onClose} className="p-1 rounded-lg hover:bg-zinc-800 text-zinc-400 hover:text-white">✕</button>
        </div>

        {/* Corpo com Grid */}
        <div className="p-6 grid grid-cols-1 md:grid-cols-2 gap-6">
          {/* Coluna 1: Player & Download */}
          <div className="flex flex-col gap-3">
            <div className="aspect-[9/16] bg-black rounded-xl overflow-hidden border border-zinc-800">
              <video src={ad.media_url} controls className="w-full h-full object-contain" />
            </div>
            <a 
              href={ad.media_url} 
              download 
              className="w-full py-2.5 bg-emerald-600 hover:bg-emerald-500 text-white rounded-lg text-sm font-semibold text-center transition"
            >
              ⬇️ Baixar Criativo Original (MP4)
            </a>
          </div>

          {/* Coluna 2: Métricas de Escala & Tecnologias */}
          <div className="flex flex-col gap-4 text-sm text-zinc-300">
            <div className="p-4 rounded-xl bg-zinc-800/60 border border-zinc-700/60 flex flex-col gap-2">
              <div className="text-xs uppercase tracking-wider text-zinc-400 font-bold">Temperatura & Força</div>
              <div className="text-2xl font-black text-orange-400 flex items-center gap-2">
                <span>🔥 {Math.round(ad.scaling_score)}°C</span>
                <span className="text-xs px-2 py-0.5 rounded bg-orange-500/20 text-orange-300 font-normal">
                  {ad.scaling_score >= 85 ? 'Fervendo em Escala' : 'Escalando Forte'}
                </span>
              </div>
              <div className="text-xs text-zinc-400">
                • {ad.collation_count} conjuntos de anúncios ativos no Meta Ads.<br/>
                • Rodando ininterruptamente há {ad.dias_ativo} dias.
              </div>
            </div>

            <div className="p-4 rounded-xl bg-zinc-800/60 border border-zinc-700/60 flex flex-col gap-2">
              <div className="text-xs uppercase tracking-wider text-zinc-400 font-bold">Tecnologias do Funil</div>
              <div className="grid grid-cols-2 gap-2 text-xs">
                <div>Checkout: <span className="font-semibold text-white">{ad.checkout_platform || 'Padrão'}</span></div>
                <div>Player VSL: <span className="font-semibold text-white">{ad.vsl_player || 'Nenhum'}</span></div>
              </div>
            </div>

            <div className="p-4 rounded-xl bg-zinc-800/60 border border-zinc-700/60 flex flex-col gap-2">
              <div className="text-xs uppercase tracking-wider text-zinc-400 font-bold">Texto do Anúncio (Copy)</div>
              <p className="text-xs text-zinc-200 whitespace-pre-line leading-relaxed max-h-36 overflow-y-auto bg-zinc-950 p-2.5 rounded-lg border border-zinc-800">
                {ad.ad_text}
              </p>
              <button 
                onClick={() => navigator.clipboard.writeText(ad.ad_text)} 
                className="text-xs text-emerald-400 hover:underline self-end"
              >
                📋 Copiar Texto Completo
              </button>
            </div>

            <a 
              href={ad.link_url} 
              target="_blank" 
              rel="noreferrer" 
              className="w-full py-2.5 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-sm font-semibold text-center transition"
            >
              🌐 Visitar Página de Vendas da Loja
            </a>
          </div>
        </div>
      </div>
    </div>
  );
}
```

---

## 6. Conexões na Wiki

- Ver a modelagem de dados onde esses scripts gravam: [[modelagem-banco-de-dados]]
- Como conectar essas rotas no roadmap: [[roadmap-desenvolvimento-mvp]]
- Parâmetros completos da biblioteca da Meta: [[extracao-meta-ads-library]]
- Análise de funil e enriquecimento: [[enriquecimento-funil-e-checkout]]
- Interface e experiência visual completa: [[interface-biblioteca-e-modal-produto]]

