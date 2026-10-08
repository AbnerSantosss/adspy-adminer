---
tipo: conceito
atualizado: 2026-09-27
tags: [filtros, metricas, roi, validacao, dropshipping, infoprodutos, vsl]
fontes: [https://adminer.pro/, benchmark-adspy]
---

# Filtros e Métricas-Chave para Mineração de Anúncios

Para que uma ferramenta de inteligência de anúncios seja eficaz, a simples exibição aleatória de anúncios é inútil. O valor real reside na capacidade de **filtrar, ordenar e isolar padrões estatísticos** que comprovam que um anúncio está gerando lucro (ROI positivo) e sendo escalado pelo anunciante.

Abaixo estão todas as métricas, filtros e sinais analíticos aplicados no Adminer.pro que devem ser implementados na nossa ferramenta própria.

---

## 1. As Três Leis de Ouro da Mineração de Tráfego Pago

Qualquer algoritmo ou minerador humano experiente opera sob três axiomas incontornáveis:

1. **A Lei da Longevidade (Dias Ativo)**:
   > *"Ninguém gasta dinheiro com tráfego pago no prejuízo por mais de 5 a 7 dias consecutivamente."*
   Se um anúncio está ativo há mais de 15, 30 ou 60 dias, ele está quase certamente validado e lucrativo.
2. **A Lei da Duplicação (Collation / Conjuntos Ativos)**:
   > *"Para colocar mais orçamento no Meta Ads sem quebrar a otimização, o gestor de tráfego duplica o criativo em dezenas de conjuntos ou campanhas."*
   Se o mesmo criativo tem entre 5 e 50 variações ativas ao mesmo tempo, a operação está em **fase agressiva de escala horizontal/vertical**.
3. **A Lei da Velocidade Recente (Velocity)**:
   > *"Produtos quentes apresentam uma inclinação ascendente no volume de criativos lançados nos últimos 3 a 7 dias."*

---

## 2. Dicionário Completo de Filtros

### A. Filtros Temporais e de Status
| Filtro | Intervalo Ideal de Busca | Significado Estratégico |
| :--- | :--- | :--- |
| **Status do Anúncio** | Ativo (*Active*) | Ignorar anúncios inativos; focar apenas no que está rodando agora. |
| **Dias Ativo (Longevidade)** | > 7 dias, > 14 dias, > 30 dias | Separa testes que fracassaram de ofertas validadas. |
| **Data de Lançamento** | Últimos 7 a 14 dias | Usado na aba *Quentes* para pegar produtos novos no momento exato de decolagem. |
| **Última Atualização** | Hoje / Últimas 24h | Garante que o anúncio ainda está rodando neste exato instante. |

### B. Filtros de Escala e Multiplicidade
| Filtro | Métrica | Interpretação |
| :--- | :--- | :--- |
| **Número de Duplicações (Collation Count)** | Mínimo 3 a 5+ | Quantas cópias ativas do mesmo criativo/texto estão no ar pela mesma página. |
| **Total de Anúncios da Página** | > 10 a 50+ anúncios ativos | Indica que o anunciante é um player profissional estruturado, não um amador testando 1 anúncio isolado. |

### C. Filtros de Plataforma e Tecnologia (E-commerce / Dropshipping)
Identifica a infraestrutura de checkout da loja onde o produto é vendido:
- **Shopify**: Padrão internacional e lojas nacionais estruturadas.
- **CartPanda**: Extremamente popular no dropshipping brasileiro de alta conversão.
- **Yampi**: Checkout transparente líder no mercado nacional de dropshipping.
- **WooCommerce**: Lojas WordPress com checkouts customizados.
- **Appmax / Vega Checkout**: Checkouts focados em recuperação de vendas e cartão de crédito rápido.

### D. Filtros de Infoprodutos e Ofertas Diretas
Identifica a presença de players especializados de alta retenção para VSL (Video Sales Letters):
- **Player de VSL**:
  - `PandaVideo`: O player mais utilizado por grandes players de infoprodutos no Brasil (caracterizado pelo script `pandavideo.com.br`).
  - `VTurb`: Segundo player mais utilizado para vídeos de vendas com métricas de retenção.
  - `Wistia` / `Vimeo`: Players tradicionais de webinar e cursos.
- **Plataformas de Infoprodutos (Checkout)**:
  - `Kiwify`, `Hotmart`, `PerfectPay`, `Eduzz`, `Monetizze`, `Braip`, `Cakto`.

### E. Filtros de Engajamento Social
| Filtro | Limiar Típico | Importância |
| :--- | :--- | :--- |
| **Curtidas / Reações** | > 500, > 2.000, > 10.000 | Indica grande entrega de tráfego pago acumulado. |
| **Comentários** | > 50 a 500+ | Termômetro de intenção de compra ("qual o valor?", "onde compra?") ou feedbacks de clientes. |
| **Compartilhamentos** | > 100+ | Indica criativo com forte apelo viral e CTR naturalmente alto. |

### F. Filtros de Mídia e Formato
- **Tipo de Mídia**: Vídeo (9:16 Reels/TikTok, 1:1 Feed, 16:9), Imagem Estática, Carrossel.
- **Chamada para Ação (CTA)**: `Saiba Mais`, `Comprar Agora`, `Obter Oferta`, `Fale Conosco`.
- **País e Idioma**: Brasil (BR / pt-BR), Estados Unidos (US / en), América Latina (ES / es).

---

## 3. Matriz de Combinações Recomendadas para Mineração

Para encontrar ofertas específicas, o usuário aplica receitas combinadas de filtros:

### Receita 1: Dropshipping Físico em Escala Agressiva
- **Status**: Ativo
- **Dias Ativo**: Entre 10 e 45 dias
- **Collation Count (Duplicações)**: $\ge 5$ conjuntos
- **Plataforma de Checkout**: `CartPanda` OU `Yampi` OU `Shopify`
- **Tipo de Mídia**: Vídeo
- **País**: Brasil

### Receita 2: Infoproduto / VSL Quente de Alta Conversão
- **Status**: Ativo
- **Dias Ativo**: $\ge 14$ dias
- **Tecnologia VSL**: `PandaVideo` OU `VTurb`
- **Checkout**: `Kiwify` OU `Hotmart` OU `PerfectPay`
- **CTA**: `Saiba Mais`

### Receita 3: Novo Produto "Quente" Iniciando Escala (Fase Embrionária)
- **Status**: Ativo
- **Lançado**: Nos últimos 5 dias
- **Collation Count**: $\ge 4$ criativos lançados em menos de 48h
- **Checkout**: `CartPanda` / `Yampi`

---

## 4. Conexões na Wiki

- Como transformar essas regras em um algoritmo numérico: [[algoritmo-deteccao-escala-em-alta]]
- Como inspecionar páginas para detectar essas tecnologias: [[enriquecimento-funil-e-checkout]]
- Como estruturar as tabelas do banco para indexar esses filtros: [[modelagem-banco-de-dados]]
- Roadmap de construção da ferramenta: [[roadmap-desenvolvimento-mvp]]
