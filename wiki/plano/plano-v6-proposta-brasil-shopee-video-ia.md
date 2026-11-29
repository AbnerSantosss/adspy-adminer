---
tipo: plano
data: 2026-11-22
status: proposta (aguardando aprovação do usuário; nada foi implementado)
tags: [plano-v6, proposta, brasil, shopee, trafego, video-ia, visao]
---

# Plano v6 (proposta) — Campeão de verdade, modelável para o Brasil, com fornecedor na Shopee e vídeo novo por IA

**Pedido (22/11/2026):** "quero melhorar ainda esse app para eu poder minerar anúncios verdadeiramente campeões. estude a wiki e veja o que podemos melhorar, estude na web o que pode ter a mais (por exemplo acompanhar tráfego de sites e etc), mas o objetivo é pegar um produto que seja de fácil modelagem como já tem, porém que dê para modelar para o Brasil. Onde você pode até dar as instruções para gerar um vídeo completamente novo com IA, porém com o produto, pois geralmente pego na Shopee como fornecedor."

Continua de [[plano-v4-inteligencia-de-oportunidades]] e [[criativos-campeoes-e-modelagem]]. Estado em [[estado-atual]].

## 1. Diagnóstico

O app já responde bem "qual anúncio o anunciante insiste em pagar" (dias ativo, variações, crescimento, replicação, selos, nota de modelagem, nota de oportunidade). Faltam três provas e uma entrega:

| O que falta | Como está hoje | Onde no código |
|---|---|---|
| Prova de que a **loja vende** (fora do anúncio) | Não existe. Só preço e título da página de venda | `enrich/shopify.py`, `enrich/landing.py` |
| Prova de que o **Brasil compra** | `brazil_match` é preenchido à mão (link, nome, preço). Por isso todo produto fica com evidência "sinal", nunca "comprovada" | `api/routes/products.py`, `scoring/opportunity.py` |
| **Custo real do fornecedor** | Estimado em 35% do preço (`supplier_cost_ratio`) quando o usuário não digita | `pricing/calc.py` |
| **IA que vê o vídeo** | A anatomia lê só a transcrição. `CAP_VISION` existe em `modeling/providers/base.py`, mas nada usa | `modeling/analyze.py` |
| **Instruções para gerar vídeo novo com IA** | O roteiro termina em "Cenas para gravar" (para filmar, não para gerar) | `modeling/brief.py` |

## 2. Propostas, em ordem de prioridade

### P1 — Fornecedor na Shopee automático (custo real + vendidos no Brasil)
- Usar a **API de afiliados da Shopee** (oficial, `open-api.affiliate.shopee.com.br/graphql`, assinatura HMAC-SHA256, consulta `productOfferV2` por palavra-chave). Raspagem continua descartada (bloqueada em 08/10/2026).
- Para cada produto: buscar com os termos de `enrich/brazil_terms.py`, mostrar até 5 candidatos (foto, preço, vendidos, nota, loja) e o usuário confirma um.
- O candidato confirmado preenche sozinho: `brazil_match` (com `sold_count`, o que muda a evidência para "comprovada") e `supplier_cost_brl` (a conta de preço, CPA máximo e lucro deixa de ser estimada).
- **Depende do usuário:** criar a conta em `affiliate.shopee.com.br`, esperar a aprovação e pegar App ID e App Secret (já era a pendência 13).
- **A conferir com a credencial:** nomes exatos dos campos de vendidos, preço e nota (a busca na web só confirmou os campos de comissão e o link). Limite de chamadas: erro 10030.

### P2 — Kit "Vídeo novo com IA" na Bancada (pedido direto do usuário)
- **Etapa A, IA que vê:** mandar os quadros do storyboard (já gerados pelo ffmpeg) para um modelo com visão. Saída por cena: o que aparece, enquadramento, como o produto é demonstrado, texto na tela, tipo de gancho visual. Entra na anatomia junto com a transcrição.
- **Etapa B, kit de geração:** seção nova no roteiro modelado, no lugar de "Cenas para gravar" quando o usuário escolher "gerar com IA". Para cada bloco da estrutura do campeão:
  - tempo e função do bloco (gancho, problema, demonstração, prova, oferta, CTA);
  - prompt da imagem de partida (o produto do usuário na cena), sempre a partir da **foto real do produto** (da Shopee ou enviada);
  - prompt de imagem para vídeo (ação, movimento de câmera, duração);
  - modelo indicado por tipo de cena;
  - fala em pt-BR, texto na tela e legenda.
- **Regras do kit:** nunca gerar o produto só por texto (a embalagem e o logo saem errados); não reaproveitar rosto, marca, frase nem número do original; promessa dentro da política da Meta; o produto mostrado tem de ser o que será entregue.
- **Etapa C, opcional:** botão que gera os clipes pela muapi (o fornecedor de IA do app), com estimativa em reais antes e custo real depois, respeitando o teto mensal. A montagem final (cortes, legenda, cartela de preço) segue pelo HyperFrames, com preview aprovado antes de renderizar.
- **Custo de referência (páginas da muapi, a confirmar na tabela de preços):** Seedance 2.5 a R$ 1,01 por segundo em 480p (US$ 0,17) ou R$ 2,02 em 720p (US$ 0,34); um vídeo de 15 s em 720p ≈ R$ 30,34 (US$ 5,10). Veo 3.1 Fast ≈ R$ 3,57 por clipe de 8 s (US$ 0,60). Dólar R$ 5,9493 em 20/11/2026 15:18 (última cotação antes do fim de semana).
- **Depende do usuário:** recadastrar a chave da muapi (pendência já existente).

### P3 — Filtro "Pronto para o Brasil"
- Levar a visão "Lá fora × Brasil" (hoje só em `/sensiveis`) para todos os produtos: campeão em outro país e pouco ou nada anunciado no Brasil.
- Novas barreiras no risco: produto com Bluetooth/Wi-Fi (homologação ANATEL), brinquedo e eletrodoméstico (Inmetro), cosmético e saúde (ANVISA, já coberto em parte por `reg_risk`). Lista a confirmar em fonte oficial antes de implementar.
- Novos pontos a favor em `br_fit`: tem fornecedor confirmado na Shopee, margem real acima do lucro mínimo, vendidos no Brasil.
- Aba ou filtro único que junta: nota de modelagem alta + campeão lá fora + pouco saturado aqui + fornecedor com margem + sem barreira.

### P4 — Prova de loja: catálogo Shopify e tráfego do site
- **Catálogo Shopify (grátis, público):** para as lojas Shopify que o app já reconhece, ler `/products.json` todo dia e comparar as fotos do catálogo: produto novo, preço que mudou, variação esgotada e reposta. Testar também a ordem de `/collections/all?sort_by=best-selling` (posição do produto entre os mais vendidos da loja). É sinal, não número de vendas: o campo `updated_at` não é confiável e o JSON público não traz quantidade em estoque.
- **Tráfego do domínio (grátis):** lista **Tranco** (1 milhão de domínios, atualizada todo dia) e **Cloudflare Radar** (API gratuita). Guardar a posição por dia e mostrar a tendência no cartão da loja. Limite honesto: loja pequena de dropshipping costuma ficar fora do 1 milhão; aparecer na lista já é sinal forte.
- **Tráfego detalhado (visitas, países, origem):** Similarweb. A API gratuita só dá o ranking; visitas e origem são pagas, ou por raspadores de terceiros (centavos por domínio, podem quebrar e ferir os termos). Recomendação: consulta sob clique, só para o produto finalista.

### P5 — Demanda no Brasil
- **Mercado Livre tendências (oficial):** `GET /trends/MLB` e `/trends/MLB/{categoria}` com token; 50 termos em alta, atualização semanal. Cruzar os termos com os de `brazil_terms.py` e marcar o produto como "busca em alta no Brasil". Exige criar o app no portal de desenvolvedores.
- **TikTok Shop Brasil:** cresceu 102 vezes no primeiro ano. Kalodata (em português) e FastMoss têm vendas por produto, pagos, com 7 dias de teste. Sem integração por enquanto: usar como conferência manual do finalista.

### P6 — Recalibrar a nota com as provas novas
- A nota de oportunidade nasceu com 1 dia de histórico (nenhum produto passava de 70). Agora há mais de um mês: rever a distribuição.
- Incluir prova de loja (P4), vendidos no Brasil e margem real (P1) e busca em alta (P5).
- Usar os resultados de campanha já cadastráveis (`/api/campaign-results`) para comparar previsto × real e ajustar os pesos.

## 3. O que os concorrentes têm e nós não (resumo da pesquisa)
- **Winning Hunter:** estimativa de vendas de loja concorrente e busca por IA. Coberto por P4 (sinal, sem prometer faturamento).
- **Minea:** TikTok, Pinterest e Snapchat além do Facebook, e análise de loja. Fora desta proposta (coletor novo é trabalho grande); reavaliar depois.
- **PiPiADS:** especialista em TikTok. Mesma observação.
- Todos vendem "faturamento estimado" como número certo. As fontes são blogs dos próprios vendedores; não achei teste independente de precisão.

## 4. Decisões que dependem do usuário
1. Aprovar a ordem (recomendada: P1 e P2 primeiro).
2. Criar a conta de afiliado da Shopee (P1).
3. Recadastrar a chave da muapi (P2).
4. Dizer se quer a etapa C do P2 (gerar os clipes pelo app) ou só o kit de prompts.

## 5. Fontes
- Tráfego: [alternativas ao Alexa Rank (Tranco, Cloudflare Radar)](https://dev.to/nexgendata/alexa-rank-is-dead-heres-what-replaces-it-in-2026-free-api-1086), [Similarweb DigitalRank API](https://developers.similarweb.com/docs/digital-rank-api), [Similarweb na AWS Marketplace](https://aws.amazon.com/marketplace/pp/prodview-kisniewxfa7mu).
- Shopify: [`updated_at` inconsistente no products.json](https://community.shopify.com/t/updated-timestamp-inconsistent-in-public-products-json-endpoint/251638), [monitor por comparação de catálogo](https://apify.com/insight.solutions/shopify-store-monitor), [como raspar lojas Shopify](https://dev.to/agenthustler/how-to-scrape-shopify-stores-in-2026-products-prices-and-inventory-2p2).
- Shopee: [ator de terceiros que documenta a API de afiliados do Brasil](https://apify.com/viralanalyzer/shopee-affiliate-products).
- Mercado Livre: [documentação de tendências](https://developers.mercadolivre.com.br/tendencias), [mais vendidos](https://developers.mercadolibre.com.uy/en_us/best-sellers-in-mercado-libre).
- TikTok Shop: [crescimento de 102 vezes](https://newsroom.tiktok.com/tiktok-shop-cresce-102-vezes-em-seu-primeiro-ano-no-brasil?lang=pt-BR), [ferramentas para TikTok Shop](https://viniensina.com.br/melhores-ferramentas-tiktok-shop/).
- Concorrentes: [comparação Minea, PiPiADS, Dropispy, Winning Hunter](https://winninghunter.com/insights/minea-vs-pipiads-vs-dropispy-vs-winninghunter/), [ferramentas de espionagem para dropshipping](https://trueprofit.io/blog/dropshipping-spy-tools).
- Vídeo com IA: [modelos para anúncios de e-commerce](https://www.krea.ai/blog/top-6-ai-video-models-for-ecommerce-ads-in-2026), [teste de imagem para vídeo em anúncio de produto](https://getimg.ai/blog/best-image-to-video-model-for-product-ads-test), [de foto de produto a vídeo](https://dreamina.capcut.com/ai-video/turn-product-photos-into-ai-videos), [muapi: imagem para vídeo](https://muapi.ai/playground/group/image-to-video), [muapi: preço do Seedance 2.5](https://muapi.ai/comparison/seedance-2.5-image-to-video).
- Meta: [referência da Ad Library API](https://developers.facebook.com/docs/graph-api/reference/ads_archive/) (alcance só para anúncios entregues na União Europeia; sem novidade para o Brasil).
