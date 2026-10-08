---
tipo: tecnico
atualizado: 2026-09-27
tags: [ui-ux, biblioteca-anuncios, modal-produto, temperatura, busca, paises, frontend]
fontes: [adminer-pro-teardown, ui-ux-design]
---

# Interface da Biblioteca de Anúncios em Alta e Modal de Detalhes do Produto

> [!WARNING] Revisado pelo PRD em 2026-09-28 — ver [[prd-adspy-proprio]] §5 e §6 (M7)
> - Onde se lê "Conjuntos", o rótulo correto é **"Variações ativas"**.
> - **"Estimativa de pedidos"** sai da v1: não existe fonte pública confiável.
> - O modal ganha **decomposição da nota**, **nível de confiança** e **linha do tempo de snapshots**.
> - Seletor de país: Brasil, Estados Unidos e América Latina (MX, AR, CO, CL, PE).
> - Os critérios de temperatura da seção 2 foram substituídos pelo Score v2.

Esta especificação define a experiência visual e interativa da **Biblioteca de Anúncios em Alta**, focando exatamente no comportamento central da plataforma:
1. **Listagem dos Anúncios em Alta** (com termômetro/temperatura visual).
2. **Seleção de País** (Brasil, EUA, Europa, etc.).
3. **Busca por Palavra-Chave** no texto, título e domínio.
4. **Modal de Detalhes 360° do Produto** que se abre ao clicar no card.

---

## 1. Visão Geral da Tela Principal (Biblioteca de Anúncios)

A tela principal adota o layout em grade fluida (*Masonry Grid* estilo Pinterest/Adminer), priorizando a rápida visualização visual dos criativos em vídeo.

```text
+-------------------------------------------------------------------------------------------------------+
|  [LOGO ADSPY]   [ 🇧🇷 Brasil v ]   [ 🔍 Buscar por produto, palavra-chave ou nicho... ]   [ 🔥 Quentes ] |
+-------------------------------------------------------------------------------------------------------+
| FILTROS: [ Plataforma: Todos v ] [ Mídia: Vídeo v ] [ Dias Ativo: >7d v ] [ Temp: >75°C v ] [ Limpar ]|
+-------------------------------------------------------------------------------------------------------+
|                                                                                                       |
|  +-----------------------+   +-----------------------+   +-----------------------+                    |
|  | [VÍDEO PREVIEW]       |   | [VÍDEO PREVIEW]       |   | [VÍDEO PREVIEW]       |                    |
|  | 🔥 94°C | 18 Conjuntos|   | 🔥 88°C | 9 Conjuntos |   | ☀️ 68°C | 4 Conjuntos |                    |
|  |-----------------------|   |-----------------------|   |-----------------------|                    |
|  | Loja Inovadora BR     |   | Beleza Pura Shop      |   | Smart Gadgets         |                    |
|  | "Escova Alisadora..." |   | "Sérum Anti-idade..." |   | "Mini Projetor 4K..." |                    |
|  | 🏷️ CartPanda | 14 dias|   | 🏷️ Yampi | 22 dias    |   | 🏷️ Shopify | 8 dias   |                    |
|  | [ Ver Detalhes -> ]   |   | [ Ver Detalhes -> ]   |   | [ Ver Detalhes -> ]   |                    |
|  +-----------------------+   +-----------------------+   +-----------------------+                    |
+-------------------------------------------------------------------------------------------------------+
```

### Componentes da Barra Superior:
- **Seletor de País**:
  - `🇧🇷 Brasil (BR)` (Padrão para quem roda dropshipping e infoprodutos nacionais).
  - `🇺🇸 Estados Unidos (US)` (Para minerar produtos que estão estourando nos EUA antes de chegarem ao Brasil).
  - `🇵🇹 Portugal`, `🇪🇸 Espanha`, `🇲🇽 México`, etc.
- **Campo de Busca por Palavra-Chave**:
  - Busca instantânea (debounce de 300ms) que pesquisa simultaneamente em: texto principal do anúncio, headline, domínio da loja e nome da página.
- **Filtro de Temperatura Mínima**:
  - Sliders ou botões de atalho: `Todas`, `Aquecendo (>50°C)`, `🔥 Quentes (>75°C)`, `🌋 Fervendo (>90°C)`.

---

## 2. O Conceito de Temperatura (°C) da Oferta

O sistema converte o `scaling_score` (0 a 100) em uma metáfora intuitiva de **Temperatura**:

```mermaid
graph LR
    A[❄️ 0°C - 49°C<br/>Morno / Em Teste] --> B[☀️ 50°C - 74°C<br/>Aquecendo / Validado]
    B --> C[🔥 75°C - 89°C<br/>Muito Quente / Escalando]
    C --> D[🌋 90°C - 100°C<br/>Fervendo / Hiper Escala]
```

### Critérios de Cálculo da Temperatura:
- **🌋 90°C a 100°C (Fervendo / Hiper Escala)**:
  - Anúncio ativo há mais de 10 dias.
  - Mais de 12 duplicações ativas no Meta Ads (`collation_count >= 12`).
  - Lançamento contínuo de novos criativos nas últimas 72h.
  - Checkout validado (CartPanda, Yampi, Shopify) ou VSL com PandaVideo.
- **🔥 75°C a 89°C (Muito Quente / Escalando)**:
  - Ativo há mais de 7 dias com 5 a 11 conjuntos simultâneos.
- **☀️ 50°C a 74°C (Aquecendo / Validado)**:
  - Ativo há mais de 5 dias com 2 a 4 conjuntos.
- **❄️ Abaixo de 50°C (Morno / Em Teste)**:
  - Testes novos (menos de 3 dias no ar) ou anúncios isolados sem duplicação.

---

## 3. O Modal de Detalhes do Produto (Visão 360° da Oferta)

Ao clicar em qualquer card de anúncio, abre-se uma **janela modal sobreposta** contendo o dossiê completo daquela oferta e daquele produto:

```text
+---------------------------------------------------------------------------------------------------------+
| [X] Fechar                                  DETALHES DO PRODUTO & ESCALA                                |
+---------------------------------------------------------------------------------------------------------+
|                                    |                                                                    |
|  [ REPRODUTOR DE VÍDEO PRINCIPAL ] |  🏷️ PRODUTO: Escova Alisadora Cerâmica 3 em 1                      |
|  - Reprodução em Alta Definição   |  🏢 ANUNCIANTE: Loja Inovadora Brasil (Página criada em 2024)      |
|  - Botão [ ⬇️ Baixar MP4 HD ]      |  🌐 DOMÍNIO: lojadeteste.com.br                                     |
|                                    |                                                                    |
|  📊 TERMÔMETRO DE ESCALA:          |  📦 TECNOLOGIAS DETECTADAS:                                         |
|  [ 🔥🔥🔥 94°C - FERVENDO ]        |  - Checkout: 🟢 CartPanda (Checkout Transparente)                  |
|  - 18 Conjuntos Ativos             |  - Vídeo de Vendas: 🟢 PandaVideo Integrado                        |
|  - Ativo há 16 dias consecutivos   |  - Pixel Meta: ID 849204910284920                                  |
|  - 1ª aparição: 11/09/2026         |                                                                    |
|                                    |  💰 DADOS ESTIMADOS DA OFERTA:                                     |
|  📈 HISTÓRICO DE DIAS NO AR:       |  - Preço na Loja: R$ 147,90                                        |
|  [||||||||||||||||||] 16 dias      |  - Estimativa de Pedidos: 80 - 150 / dia                           |
+------------------------------------+--------------------------------------------------------------------+
|                                                                                                         |
|  🎬 TODOS OS CRIATIVOS DESTE PRODUTO (5 variações encontradas):                                         |
|  +-----------------+  +-----------------+  +-----------------+  +-----------------+                     |
|  | [Vídeo 1 - Unb] |  | [Vídeo 2 - Dep] |  | [Vídeo 3 - Uso] |  | [Imagem Estát.] |                     |
|  | 12 conjuntos    |  | 4 conjuntos     |  | 2 conjuntos     |  | 1 conjunto      |                     |
|  +-----------------+  +-----------------+  +-----------------+  +-----------------+                     |
|                                                                                                         |
|  📝 TEXTOS E COPIES UTILIZADAS NOS ANÚNCIOS:                                                           |
|  [Copy 1 - Dor]: "Cansada de gastar horas no salão toda semana? A nova escova..." [ Copiar ]           |
|  [Copy 2 - Oferta]: "Queima de estoque com Frete Grátis apenas hoje! Compre 1 leve 2..." [ Copiar ]   |
|                                                                                                         |
|  🚀 AÇÕES RÁPIDAS:                                                                                      |
|  [ 🌐 Acessar Página de Vendas ]  [ 📥 Baixar Todos os Criativos ]  [ 📌 Salvar na Minha Esteira ]      |
+---------------------------------------------------------------------------------------------------------+
```

### Seções Críticas do Modal:
1. **Player de Alta Resolução**: Permite assistir ao vídeo em tela cheia, pausar em pontos de retenção e baixar o arquivo `.mp4` original com um clique.
2. **Painel de Temperatura e Métricas**: Exibe o termômetro gráfico, a quantidade exata de conjuntos ativos e os dias corridos de veiculação ininterrupta.
3. **Carrossel de Criativos Cruzados**: Agrupa todos os anúncios do mesmo domínio ou slug de produto. Assim, você vê se o concorrente está testando ângulos diferentes (ex: unboxing, depoimento de influenciadora, demonstração de antes e depois).
4. **Copies e Headlines**: Exibição dos textos persuasivos com botão de cópia rápida para modelagem.
5. **Links Diretos do Funil**: Botão para abrir a Landing Page original e links sugeridos de busca de fornecedor (AliExpress / CJ Dropshipping por imagem do produto).

---

## 4. Conexões na Wiki

- Como o cálculo de temperatura é gerado matematicamente: [[algoritmo-deteccao-escala-em-alta]]
- Como o crawler descobre essas tecnologias e preços: [[enriquecimento-funil-e-checkout]]
- Filtros avançados e boas práticas de mineração: [[filtros-e-metricas-chave]]
- Implementação dos componentes no Next.js: [[stack-tecnologica-recomendada]]
- Retornar ao índice central: [[index]]
