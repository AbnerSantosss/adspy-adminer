---
tipo: tecnico
atualizado: 2026-09-27
tags: [meta-ads-library, scraping, curl-cffi, reverse-engineering, collation, anti-bot, python]
fontes: [analise-de-rede-facebook-ads, reverse-engineering-api]
---

# Extração e Scraping da Meta Ad Library

> [!WARNING] Revisado pelo PRD em 2026-09-28 — ver [[prd-adspy-proprio]] §5
> - **Endpoint**: os scrapers atuais usam o GraphQL interno (`AdLibrarySearchPaginationQuery`), iniciando a sessão em navegador para colher `doc_id`, `lsd` e demais tokens e paginando por cursor. O `async/search_ads` descrito abaixo deve ser tratado como **histórico** até ser validado na Fase 0 (spike).
> - **`collationCount`** é a quantidade de **anúncios quase idênticos agrupados** pela Meta, não a quantidade de conjuntos de anúncios. Na interface o nome é "Variações ativas".
> - **Países**: BR, US, MX, AR, CO, CL, PE. As listas de termos da seção 5 cobrem só português; faltam as versões em inglês e espanhol.
> - A coleta roda **deslogada** e sem provedor terceirizado.
> - **Testado em 2026-09-28**: a coleta pelo GraphQL interno funciona (501 anúncios do Brasil em 2,5 min, sem login). Estrutura real dos dados em [[resultado-fase-0-coleta]].

Esta página detalha a engenharia reversa do mecanismo de busca da **Biblioteca de Anúncios da Meta (Meta Ad Library)** para coleta massiva de anúncios, identificação de duplicações e extração de criativos.

---

## 1. O Endpoint Assíncrono da Meta Ad Library

Quando você acessa `facebook.com/ads/library` e pesquisa um termo, o navegador não faz uma requisição para a API Graph oficial. Em vez disso, o frontend em React envia uma requisição `POST` para o endpoint assíncrono interno da plataforma:

```http
POST https://www.facebook.com/ads/library/async/search_ads/
Host: www.facebook.com
User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 ...
Content-Type: application/x-www-form-urlencoded
X-FB-LSD: <LSD_TOKEN>
```

### Por que usar este endpoint em vez da API Graph oficial?
1. **Sem necessidade de aprovação formal de app da Meta**: Não requer token de desenvolvedor restrito nem submissão para análise burocrática.
2. **Acesso aos dados de "Collation" (Escala)**: Este endpoint informa diretamente o campo `collation_count`, que revela exatamente quantas cópias ativas daquele mesmo anúncio estão rodando no momento.
3. **Acesso a todos os anúncios comerciais**: Acesso irrestrito a ofertas de dropshipping, e-commerce e infoprodutos em qualquer país (Brasil, EUA, Europa).

---

## 2. Parâmetros da Requisição (Payload)

O corpo da requisição é transmitido como `application/x-www-form-urlencoded`. Os principais parâmetros manipulados pelo crawler são:

| Parâmetro | Tipo | Exemplo | Descrição |
| :--- | :--- | :--- | :--- |
| `q` | string | `"frete gratis"` | Termo de pesquisa / palavra-chave |
| `countries[0]` | string | `"BR"` | Código ISO do país alvo (BR para Brasil) |
| `active_status` | string | `"ACTIVE"` | Filtrar apenas anúncios que estão no ar agora |
| `ad_type` | string | `"all"` | `"all"` para anúncios comerciais em geral |
| `media_type` | string | `"all"` / `"video"` | Tipo de criativo (`video` para focar em dropshipping/VSL) |
| `search_type` | string | `"keyword_unordered"` | Modo de busca textual por relevância |
| `session_id` | string (UUID) | `"uuidv4..."` | Identificador de sessão gerado dinamicamente |
| `count` | integer | `30` | Quantidade de resultados por página (batch) |
| `forward_cursor` | string | `"AQ..."` | Token de paginação retornado na resposta anterior |
| `sort_data[direction]` | string | `"descending"` | Ordenação |
| `sort_data[mode]` | string | `"relevancy_monthly_grouped"` | Modo de agrupamento da Meta |

---

## 3. Estrutura da Resposta e Campos Críticos

A resposta da Meta começa com uma string anti-hijacking `for (;;);` seguida de um JSON payload:

```json
for (;;);
{
  "payload": {
    "results": [
      [
        {
          "adArchiveID": "123456789012345",
          "pageID": "9876543210",
          "pageName": "Loja Inovadora Brasil",
          "isActive": true,
          "startDate": 1758921600,
          "endDate": 0,
          "publisherPlatform": ["FACEBOOK", "INSTAGRAM"],
          "collationID": "555666777",
          "collationCount": 18,
          "snapshot": {
            "body": { "markup": { "__html": "Texto do anúncio com frete grátis..." } },
            "caption": "lojadeteste.com.br",
            "cta_text": "Comprar agora",
            "link_url": "https://lojadeteste.com.br/products/escova-alisadora?utm_source=meta...",
            "images": [ { "resized_image_url": "https://scontent..." } ],
            "videos": [ { "video_hd_url": "https://video...", "video_sd_url": "..." } ]
          }
        }
      ]
    ],
    "forwardCursor": "AQHR...",
    "isFinished": false
  }
}
```

### Campos Fundamentais para Mineração:
- **`adArchiveID`**: Identificador único global do anúncio na biblioteca.
- **`collationCount`**: **Métrica suprema de escala**. Se for `18`, significa que o anunciante está rodando 18 conjuntos de anúncios ativos com este mesmo criativo.
- **`startDate`**: Timestamp UNIX de quando o anúncio começou a rodar. Permite calcular os **Dias Ativo**:
  $$\text{Dias Ativo} = \frac{\text{Data Atual} - \text{startDate}}{86400}$$
- **`snapshot.link_url`**: A URL de destino para onde o tráfego é direcionado (enviada para o worker de enriquecimento de landing page).
- **`snapshot.videos[0].video_hd_url`**: Link direto do vídeo MP4 de alta qualidade para download e arquivamento permanente.

---

## 4. Como Contornar as Defesas Anti-Bot da Meta

A Meta aplica proteção avançada de firewall de aplicação web (WAF). Scripts padrão em `requests` ou `urllib` em Python serão bloqueados com status `400` ou `429` imediatamente.

### As 3 Camadas de Evasão Necessárias:
1. **Emulação de TLS/JA3/JA4 Fingerprint com `curl_cffi`**:
   - Usar a biblioteca Python `curl_cffi` com o parâmetro `impersonate="chrome124"` (ou versão mais recente). Isso faz o handshake SSL/TLS ter a ordem exata de ciphers e extensões de um navegador Chrome real.
2. **Extração do LSD Token (`X-FB-LSD`)**:
   - Antes de disparar a busca, fazer um `GET` simples na página inicial da biblioteca (`https://www.facebook.com/ads/library/`).
   - Extrair via regex o token LSD embutido no HTML:
     ```python
     re.search(r'name="lsd"\s+value="([^"]+)"', html).group(1)
     ```
3. **Rotação de IPs Residenciais ou Espera Inteligente**:
   - Para uso próprio (algumas centenas a milhares de anúncios por dia), não é necessário um exército de proxies.
   - Um pool pequeno de proxies residenciais rotativos ou até mesmo um intervalo aleatório de 2 a 5 segundos entre páginas de paginação evita bloqueios.

---

## 5. Termos de Busca Recomendados para Ingestão Inicial

Para abastecer seu banco de dados com ofertas quentes automaticamente, configure o agendador para pesquisar estas listas de termos (separadas por categoria):

### Dropshipping / E-commerce Físico:
- `"frete gratis hoje"`
- `"desconto exclusivo"`
- `"compre 1 leve 2"`
- `"satisfação garantida ou seu dinheiro de volta"`
- `"pagamento na entrega"`
- `"parcelamento sem juros"`
- `"garanta o seu com 50% de desconto"`

### Infoprodutos / VSLs / Afiliados:
- `"assista o vídeo antes que saia do ar"`
- `"revelado o método"`
- `"toque em saiba mais"`
- `"protocolo exclusivo"`
- `"descubra como pessoas comuns estão"`
- `"o segredo que ninguém te conta"`

---

## 6. Conexões na Wiki

- Como construir o código Python completo deste scraper: [[scripts-e-snippets-de-codigo]]
- Como o segundo motor (Extensão Chrome) complementa os dados sociais: [[extensao-chrome-captura-feed]]
- Como analisar a URL de destino encontrada: [[enriquecimento-funil-e-checkout]]
- Algoritmo de priorização de anúncios: [[algoritmo-deteccao-escala-em-alta]]
