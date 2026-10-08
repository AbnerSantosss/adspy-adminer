---
tipo: entidade
atualizado: 2026-09-27
tags: [adminer, recursos, funcionalidades, vsl, dropshipping, copy-ai, esteira-de-testes]
fontes: [https://adminer.pro/, https://adminer.pro/dropshipping, https://adminer.pro/blog]
---

# Funcionalidades e Recursos do Adminer.pro

O Adminer.pro organiza sua proposta de valor em módulos integrados que cobrem desde a descoberta da oferta até a execução prática da operação. Abaixo está a dissecação detalhada de cada módulo.

---

## 1. Biblioteca de Anúncios e Produtos (Ad Library Aumentada)

A **Biblioteca de Anúncios** é o coração da ferramenta. Diferente da Biblioteca de Anúncios oficial da Meta (que é intencionalmente limitada para fins de transparência básica), a biblioteca do Adminer adiciona camadas essenciais:

- **Busca por Palavras-Chave**: Busca nos textos dos anúncios (primary text), títulos (headlines), descrições e nomes de páginas.
- **Filtro de Status e Longevidade**: Visualização de anúncios ativos há **X dias** (ex: ativos há mais de 7, 15, 30 ou 60 dias). Anúncios antigos e ainda ativos são o sinal número 1 de ROI positivo.
- **Download Direto de Mídia**: Botão de 1 clique para baixar vídeos MP4 em alta definição e imagens originais sem marcas d'água.
- **Visualização de Variações de Criativo**: Agrupamento de anúncios idênticos ou com o mesmo criativo rodando em múltiplos conjuntos.

---

## 2. Aba "Quentes" (Trending / Escalando nos Últimos 7 Dias)

A aba **Quentes** é um algoritmo proprietário que filtra a base inteira e entrega produtos que estão em momento de pico de tração:
- **Detecção de Volume de Escala Recente**: Produtos cujos anunciantes aumentaram abruptamente o número de conjuntos de anúncios ou criativos ativos na última semana.
- **Integração com Lojas (Shopify)**: Permite ao usuário clicar em um botão para exportar o produto minerado diretamente para o catálogo de sua própria loja Shopify (título, descrição, fotos e variantes).
- **Redução de Ruído**: Isola ofertas sazonais ou efêmeras de produtos que realmente sustentam alto volume de tráfego.

---

## 3. Inteligência Artificial e "Score de Produto"

O Adminer implementa um sistema de pontuação automatizada para cada anúncio/produto identificado:
- **Cálculo do Score**: Avalia parâmetros como tempo de veiculação do anúncio, quantidade de anúncios duplicados rodando para a mesma URL, preço médio de venda praticado pelos concorrentes e faturamento estimado baseado no tráfego da página.
- **CopyAI**: Assistente de inteligência artificial que lê o anúncio ou a página de destino minerada e gera automaticamente novas variações de copy, ganchos (hooks) para criativos, quebras de objeções e headlines persuasivas para modelagem rápida.

---

## 4. Extensão de Navegador (Adminer Extractor)

Para não depender exclusivamente de bots de backend, o Adminer distribui uma extensão para Google Chrome chamada **Adminer Extractor**:
- **Feed Turbo / Ad-Only Mode**: Injeta regras CSS e scripts no Facebook Web para ocultar todos os posts de amigos, grupos e páginas orgânicas, transformando o feed em um fluxo 100% patrocinado.
- **Auto-Scroll Inteligente**: Faz a rolagem automática da página simulando comportamento humano para capturar anúncios em lote sem esforço manual.
- **Captura de Métricas de Engajamento**: Extrai a quantidade exata de curtidas, comentários, compartilhamentos e o ID original da publicação que o usuário visualizou.
- **Sincronização em Nuvem**: Envia os anúncios capturados para a biblioteca do usuário na plataforma.

---

## 5. Análise de Funil e Tecnologias

Um dos pontos mais valiosos para quem vende no Brasil é a dissecação técnica da página de destino:
- **Filtro por Gateway e Checkout**:
  - Dropshipping: Shopify Checkout, CartPanda, Yampi, WooCommerce, Appmax, Vega Checkout.
  - Infoprodutos: Kiwify, Hotmart, PerfectPay, Eduzz, Monetizze, Cakto, Braip.
- **Filtro por Player de VSL (Vídeo de Vendas)**:
  - Detecta se a página utiliza **PandaVideo**, **VTurb**, **Wistia**, **Vimeo** ou **YouTube**.
  - Permite aos mineradores de infoprodutos isolar apenas ofertas que rodam VSL agressiva.

---

## 6. Gestão Operacional: Esteira de Testes e Favoritos

Para organizar a rotina do dropshipper/gestor de tráfego:
- **Esteira de Validação**: Sistema tipo Kanban ou lista onde o usuário move produtos pelos estágios: *Minerado* ➔ *Em Análise* ➔ *Criativos Prontos* ➔ *Subido em Campanha* ➔ *Validado / Descartado*.
- **Pastas e Favoritos**: Organização de criativos por nichos (ex: Saúde, Beleza, Casa & Decoração, Pet, Finanças).

---

## 7. Conexões na Wiki

- Como essas funcionalidades funcionam por dentro: [[engenharia-reversa-adminer]]
- Critérios exatos de filtros e métricas: [[filtros-e-metricas-chave]]
- Como construir cada um desses módulos em nossa ferramenta própria: [[arquitetura-sistema-proprio]]
- O algoritmo exato da aba Quentes: [[algoritmo-deteccao-escala-em-alta]]
