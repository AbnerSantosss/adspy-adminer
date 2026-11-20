---
tipo: guia
atualizado: 2026-11-20
tags: [identidade-visual, marca, layout, interface, frontend, rebranding]
---

# Identidade visual Minerus Ads (19/11/2026)

Em 19/11/2026 o app passou a se chamar **Minerus Ads**. Ganhou o visual da imagem de referência do usuário: fundo preto azulado, neon azul-turquesa (teal), títulos em Montserrat e uma onda neon como elemento de marca. Atualiza as cores, as letras e o banner descritos em [[layout-atual]] e a paleta citada em [[auditoria-ux]]. As animações seguem [[movimento-hyperframes]]; o que cada tela faz está em [[app-construido-guia-e-arquitetura]].

**Pedido (19/11/2026):** "vamos mudar o nome do produto vai ser exatamente como na imagem [...] reconstrua tudo como está na imagem, logo palheta de cores nome do produto [...] não altere as funcionalidades, apenas o layout e rebrandi".

**Referência:** `Downloads/Painel Minerus Ads em Neon Teal.png`.

**Escopo:** só `app/frontend/`. As rotas, a API, os filtros e os dados não mudaram. As chaves internas do navegador (`adspy-tema`, `adspy.mercado`) também ficaram com o nome antigo de propósito: trocar faria o app esquecer o tema e o país escolhidos.

## 1. Marca

| Item | Onde | Como ficou |
|---|---|---|
| Nome | menu lateral, título da aba (`index.html`) | **Minerus Ads**, com "Ads" em teal |
| Frase | embaixo do nome | "Descubra os anúncios que estão escalando." |
| Logo | `public/images/brand/minerus-logo.svg` | "M" em neon teal |
| Ícone da aba | `public/favicon.svg` | o mesmo "M" |
| Onda | `onda-canto.svg` (cartão "Sua próxima ideia"), `onda-cabecalho.svg` (cabeçalho das telas) | onda neon saindo pela direita |

## 2. Cores (tokens em `src/index.css`)

O tema escuro é o principal, como na referência. O banner da tela inicial fica escuro nos dois temas.

| Token | Escuro | Claro | Uso |
|---|---|---|---|
| `--background` | 195 45% 3% | 190 25% 97% | fundo da área de trabalho |
| `--card` | 200 30% 5.5% | branco | cartões |
| `--primary` | 183 100% 47% (neon) | 187 92% 26% (teal escuro, para dar contraste no claro) | botões, ícones, barras de nota, item ativo |
| `--neon` | 183 100% 47% | 183 100% 47% | brilho, CTA do banner, título em destaque |
| `--sidebar` | 195 60% 2% | branco | menu lateral |
| `--hero`, `--hero-2`, `--hero-border` | 206 66% 5% / 200 45% 9% / 192 30% 16% | iguais | banner |
| `--selo-ascensao` | neon | teal escuro | selo "Em ascensão" sólido |

## 3. Letras

- **Títulos:** Montserrat Variable (`@fontsource-variable/montserrat`). No Tailwind é a classe `font-display`; no CSS, a variável `--fonte-titulo`.
- **Texto:** Inter Variable, como antes.

## 4. Telas e componentes

- **Menu lateral:** marca no topo, grupos "Descobrir", "Analisar e criar" e "Gerenciar". O item ativo é preenchido em teal e tem o ícone em negrito. Embaixo ficam o cartão "Sua próxima ideia" com a onda e o perfil.
- **Barra do topo:** casinha + "Workspace > nome da tela", busca com o atalho `/`, mercado, situação da coleta, sino, tema e engrenagem redonda.
- **Banner da tela inicial** (`OverviewIntro.tsx`): rótulo em pílula com contorno neon, título em duas linhas (a segunda em neon), botão neon e controles `01 / 04`. **Cada um dos 4 destaques tem a sua arte**, que entra animada a cada troca. As outras artes são pré-carregadas 1,5 s depois de a tela abrir.
- **Faixa do dia:** ícones teal, número em cima e rótulo embaixo, com divisórias; a data só aparece em telas bem largas (2xl).
- **Trilho "Em alta agora":** título maior com ícone de fogo e setas quadradas.
- **Cartão de criativo:** cantos de 16 px, botão de play preto com aro branco, nota em número grande e barra teal com brilho, selos sólidos ("Em ascensão" com seta subindo).
- **Cabeçalho das telas internas:** cartão com a onda neon à direita (mais discreta quando há botões).
- **Celular:** menu de baixo (Início, Anúncios, Quentes, Modelar) com os mesmos ícones do menu lateral; no banner a arte fica em cima, e o rótulo e o botão ficam menores para caber em uma linha.

## 5. Artes geradas (muapi, modelo `nano-banana-2-1-edit`)

| Arquivo (`public/images/brand/`) | Destaque | Custo |
|---|---|---|
| `hero-minerus.webp` e `-960` | 1. Central de criativos (notebook com o painel) | US$ 0,06 |
| `hero-crescimento.webp` e `-960` | 2. Sinais de crescimento (celular com anúncio e linha subindo) | US$ 0,06 |
| `hero-concorrentes.webp` e `-960` | 3. Movimento dos concorrentes (radar com lojas e lupa) | US$ 0,06 |
| `hero-produtos.webp` e `-960` | 4. Produtos em alta (produtos em pedestais) | US$ 0,06 |

Total: **R$ 1,42 (US$ 0,24; dólar R$ 5,9351 em 19/11/2026 18:08)**. As artes 2 a 4 usaram a 1 como referência de estilo e deixam o lado esquerdo livre para o texto. Cada uma tem 1920 e 960 px de largura (de 15 a 70 KB).

## 6. Verificação

- `npm run build` ok; `npm run lint` com 0 erros e os 16 avisos que já existiam.
- No navegador:
  - tela inicial nos temas escuro e claro, com os 4 destaques do banner trocando de arte;
  - telas `/criativos`, `/produtos` e `/coleta`;
  - celular com 390 px de largura, em `/` e `/criativos`, sem rolagem lateral.
- Ajustes feitos durante a conferência:
  - os controles do banner encostavam no botão;
  - a faixa do dia quebrava em 2 linhas com 1482 px de largura;
  - a busca do topo ficava espremida pelo título longo da tela.

## 7. O que ficou aberto

- **Imagens antigas sem uso** (identidade grafite com cobre): `images/banners/radar-*.svg`, `images/design/graphite-copper-radar.webp`, `images/icons/radar-emblem.svg`. Nada as referencia; podem ser apagadas quando o usuário quiser.
- ~~O instalador ainda gera `AdminerAbner.exe`~~: resolvido em 20/11/2026 (seção 8).

## 8. O nome fora da interface (20/11/2026)

**Pedido (20/11/2026):** "troque tudo que tiver "Adminer Abner"".

| Onde | Como ficou |
|---|---|
| E-mails (`ops/digest.py`) | remetente "Minerus Ads" e assunto `[Minerus Ads] <notificação>`, como em `[Minerus Ads] Resumo de 20/11/2026` |
| Ícone (`app/icone/`) | `minerus-ads.svg`, `.png` e `.ico` com o mesmo "M" neon do `favicon.svg`; o `.ico` tem 9 tamanhos, de 16 a 256 px. Os arquivos `adminer-abner.*` foram apagados |
| Atalhos deste PC | **Minerus Ads** (`abrir.cmd`) e **Fechar Minerus Ads** (`fechar.cmd`), com o ícone novo |
| `abrir.cmd` e `fechar.cmd` | título da janela "Minerus Ads" e "Fechar Minerus Ads" |
| Instalador ([[instalador-executavel]]) | gera `MinerusAds.exe` e instala em `%USERPROFILE%\MinerusAds`; quem já tinha instalado continua em `AdminerAbner` |
| `app/README.md` | nome, atalhos, ícone e instalador |

**O que manteve o nome antigo, e por quê:**

- **Pasta do projeto** (`26 - Adminer Abner`): o cofre do Obsidian, a memória do Claude e os caminhos dos atalhos dependem dela.
- **Docker:** o projeto se chama `adspy`, assim como o banco e o volume `adspy_pgdata`; nada disso usava "Adminer Abner".
- **Chaves do navegador** (`adspy-tema`, `adspy.mercado`): a seção "Escopo" explica.
- **Repositório no GitHub** (`adspy-adminer`).
- **Instalações antigas:** a pasta `AdminerAbner`, a variável `ADMINER_ABNER_DIR` e a entrada `AdminerAbnerInstalador` do RunOnce continuam reconhecidas pelo instalador.
- **Histórico:** entradas com data no [[log]], no [[estado-atual]] e em `registro/` contam o que aconteceu na época e não foram reescritas.

**Verificação:**

- Testes: os 38 de e-mail e de operações ok; suíte completa com 1.676 ok e 11 pulados; lint ok.
- Instalador: compila, gera o `.exe` e passa no teste de cópia (detalhes na página dele).
- Busca no app: o nome antigo só aparece nas linhas de compatibilidade do instalador e numa nota do README sobre instalações antigas.

