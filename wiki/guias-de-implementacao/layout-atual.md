---
tipo: guia
atualizado: 2026-11-19
tags: [layout, interface, ux, analise, frontend]
---

# Layout atual do app (revisto em 11/10/2026)

Retrato do layout que está no ar depois da correção de 11/10/2026. A primeira versão desta página (10/10/2026, commit `150e16f`) listava 11 achados de layout e 13 pendências técnicas (T1 a T13). Quase todos foram resolvidos na madrugada de 11/10 e, numa segunda rodada no mesmo dia, também os itens que tinham ficado abertos; a seção 4 diz o que aconteceu com cada achado, a seção 6 o que foi feito na segunda rodada e a seção 7 o que continua aberto.

Como foi medido: Playwright em 13 telas, nas larguras 1536, 1366, 1180 e 390 px, tema escuro, e também tema claro em 1536 px (65 capturas). As medidas abaixo são dessa rodada, com dados reais do banco.

> **Atualização de 19/11/2026:** o app passou a se chamar **Minerus Ads**. Marca, cores (preto azulado + neon teal), letras (Montserrat nos títulos), menu lateral, topo, banner e cartões mudaram; o que esta página diz sobre "AdSpy.", grafite, cobre e laranja é o visual anterior. O visual atual está em [[identidade-visual-minerus]]. Medidas, telas e comportamento continuam valendo.

Páginas relacionadas: [[identidade-visual-minerus]] (visual atual), [[app-construido-guia-e-arquitetura]] (o que cada tela faz), [[plano-frontend]] (especificação original), [[aba-para-modelar]], [[estado-atual]].

---

## 1. Esqueleto (vale para todas as telas)

```
┌──────────┬──────────────────────────────────────────────┐
│          │ Barra superior (70 px)                       │
│ Menu     ├──────────────────────────────────────────────┤
│ lateral  │                                              │
│ 232 px   │ Conteúdo (rola por dentro)                   │
│          │ largura máxima 1800 px, centralizado         │
└──────────┴──────────────────────────────────────────────┘
```

- A janela inteira tem altura fixa; só a área de conteúdo rola.
- Em 1536×826: menu 232 px, barra superior 70 px, conteúdo útil de 1230 por 756 px.

### Menu lateral (232 px)
- Topo: marca "AdSpy." com o emblema do radar e a legenda "Inteligência de anúncios" (11 px).
- Três grupos: **Descobrir** (Visão geral, Biblioteca de anúncios, Produtos quentes, Lojas vencedoras), **Analisar e criar** (Concorrentes, Para modelar, Coleções, Esteira de testes), **Gerenciar** (Central de coleta, Configurações).
- Ícones Phosphor duotone. Item ativo: fundo e borda na cor de destaque e um ponto à direita.
- Rodapé: cartão "Sua próxima ideia" e o perfil.

### Barra superior (70 px)
Caminho "Workspace › tela", busca global (atalho `/`), seletor de **Mercado**, saúde da coleta e botão de tema. O seletor de Mercado aparece a partir de 640 px de largura; abaixo disso fica no topo da gaveta do menu.

### Cabeçalho de página
Caixa com borda e cantos de 12 px, margem interna de 16×22 px, título de 26 px e descrição de uma linha. Os títulos são iguais aos nomes do menu ("Produtos quentes", "Central de coleta", "Esteira de testes"). Nos dois temas leva o aro de cobre ao fundo.

---

## 2. Cores, letras e formas

| Item | Tema escuro (padrão) | Tema claro |
| :--- | :--- | :--- |
| Fundo | grafite quase preto | branco gelo |
| Cartão | grafite um tom acima | branco |
| Cor de destaque | laranja `hsl(24 95% 61%)` | cobre `hsl(20 85% 39%)` |

- **Tudo por variável de tema.** `index.css` não tem mais cor fixa em hexadecimal; o banner usa as variáveis `--hero*` e segue a mesma paleta grafite e cobre do resto.
- **Letra:** Inter, guardada dentro do próprio app (biblioteca `@fontsource-variable/inter`), então funciona sem internet. Antes o navegador caía na Segoe UI. O título do banner continua serifado.
- **Texto mínimo: 11 px.** Não há texto visível abaixo disso em nenhuma das 65 capturas.
- **Cantos:** escala única de 6, 8, 10 e 12 px.
- **Botões:** 40 px (padrão), 36 px (pequeno), 44 px (grande). No celular (abaixo de 640 px), botões e links em formato de botão têm no mínimo 44 px (classe `.tap-44`), e caixas de seleção e interruptores têm área de toque de 44 px sem mudar o desenho.
- **Selos:** cores por variável de tema (`--selo-*` em `index.css`), com tons mais escuros no tema claro para dar leitura.
- **País:** sigla em etiqueta ("CL", "BR"), com o nome do país na dica (`components/common/CountryTag.tsx`). Emoji de bandeira não é mais usado, porque o Windows não desenha.
- **Rolagem lateral:** faixas e tabelas que rolam de lado esmaecem a borda do lado onde há mais conteúdo (`hooks/useScrollFade.ts`).
- **Ícones:** só Phosphor (duotone; os pequenos em traço mais grosso). A biblioteca Lucide foi removida do projeto.
- **Direção de arte:** grafite e aro de cobre nos dois temas. A imagem de fundo é `graphite-copper-radar.webp` (59 KB; era um PNG de 2,1 MB).
- **Tema:** gravado no navegador na chave `adspy-tema` (`claro` ou `escuro`).

---

## 3. Tela por tela

### Visão geral (`/`)
De cima para baixo:
1. **Banner em rodízio**, com a arte visível à direita: 236 px de altura em 1536 px (212 px em 1366 px). Era 330 px.
2. **Faixa do dia**, em uma linha: anúncios vistos hoje, campeões novos, concorrentes com novidades, coletas hoje, a data e o botão "Personalizar resultados".
3. **Em alta agora**: trilho de criativos. O primeiro cartão começa a 489 px do topo, dentro da primeira tela.
4. Blocos secundários lado a lado (campeões novos, em ascensão, concorrentes, produtos esquentando), com 4 ou 5 itens e "Mostrar mais".
5. Resumo da coleta em uma linha e três atalhos no pé.

Altura total: **2.017 px** em 1536 px (era 3.900).

### Biblioteca de anúncios (`/criativos`)
Cabeçalho, atalhos (Campeões, Em alta, Em ascensão, Validados…), caixa de filtros com busca, "Mais filtros" e "Receitas" lado a lado, contagem e ordenação, e a grade: colunas automáticas de no mínimo 260 px com 18 px de espaço (4 colunas em 1536 px). O primeiro cartão começa a 497 px do topo.

**Cartão de criativo, em três níveis:**
1. O que decide: selo, miniatura e nota.
2. O que situa: página, produto e quatro números (dias, variações, páginas, países).
3. O resto, discreto, abaixo de uma linha: texto, funil, preço e página de venda.

A grade carrega em cerca de 1,1 s e marcar uma caixa não trava mais (antes cada clique redesenhava os 48 cartões).

### Dossiê do anúncio (`/criativos/:id`)
Três colunas a partir de 1280 px, cada uma rolando por dentro; cabe na altura da tela (756 px em 1536). De 1180 a 1279 px são duas colunas e a página rola. Abaixo de 1180 px, empilha.

| Largura da janela | Esquerda (anúncio) | Centro | Direita (ações + concorrente) |
| :--- | :--- | :--- | :--- |
| 1180 a 1279 px | 260 px, presa, rola por dentro | ações, números (4 por linha), página de venda, abas e concorrente, um abaixo do outro | (vai para a coluna do centro) |
| 1280 a 1535 px | 260 px | o que sobra | 280 px |
| 1536 px ou mais | 300 px | o que sobra | 320 px |

Entre 1280 e 1535 px os números do centro ficam em 2 colunas. As abas (Evidência, Funil, Irmãos e réplicas, Anatomia, Transcrição, Roteiros) cabem em uma linha em todas as larguras; de 1280 a 1339 px "Irmãos e réplicas" encurta para "Irmãos (N)".

### Demais telas
- **Produtos quentes**, **detalhe da coleção** e **Produto**: mesma grade da Biblioteca (mínimo 260 px, 18 px de espaço). A tela de Produto mostra 24 criativos por vez, com o botão "Mostrar mais" (um produto com 100 criativos caiu de 17.913 para 5.809 px).
- **Para modelar:** como a Biblioteca, com abas Todos / Prontos agora. Primeiro cartão a 370 px do topo.
- **Concorrentes**, **Coleções** e **Esteira:** grade própria de colunas fixas, com os mesmos 18 px de espaço.
- **Central de coleta:** abas alinhadas à esquerda; as tabelas rolam dentro da própria caixa, sem empurrar a página para o lado.

### Telas menores
- **Abaixo de 1024 px:** o menu vira gaveta e aparece a barra inferior com 4 atalhos (Início, Anúncios, Quentes, Modelar).
- **Abaixo de 640 px:** o seletor de Mercado vai para a gaveta; a faixa do dia fica em 2 colunas; o banner empilha arte e texto (388 px).
- Nenhuma tela tem rolagem horizontal de página em nenhuma das larguras testadas.

---

## 4. O que aconteceu com cada achado da análise de 10/10

| # | Achado | Situação |
| :-- | :--- | :--- |
| 1 | Tela inicial demorava a mostrar anúncio | Resolvido: primeiro criativo a 489 px do topo |
| 2 | Seletor de Mercado sumia abaixo de 1440 px | Resolvido: visível a partir de 640 px |
| 3 | Arte do banner quase invisível | Resolvido: um degradê quase opaco cobria a arte |
| 4 | Dois nomes para o app ("AdSpy." e "Adminer Abner") | Resolvido: **Minerus Ads** na interface em 19/11/2026 ([[identidade-visual-minerus]]) e nos e-mails, atalhos e instalador em 20/11/2026 ([[instalador-executavel]]) |
| 5 | Cartão de criativo carregado | Resolvido: três níveis de informação |
| 6 | Texto abaixo de 11 px | Resolvido |
| 7 | Duas paletas escuras juntas | Resolvido: banner na paleta grafite e cobre |
| 8 | Duas famílias de ícones | Resolvido: só Phosphor |
| 9 | Cantos e grades sem padrão | Resolvido: uma escala de cantos, grades com o mesmo espaço |
| 10 | Tema claro sem direção de arte | Resolvido: aro de cobre também no claro |
| 11 | Tela inicial longa (3.900 px) | Resolvido: 2.017 px |

---

## 5. O que aconteceu com as pendências técnicas T1 a T13

- **T1 (grade lenta).** O travamento de 30 s era a janela de automação minimizada, não a página. Havia peso real, corrigido: cartão com `memo`, seleção por id, `content-visibility` e menos tooltips (nós da Biblioteca de 4.812 para cerca de 3.600).
- **T2 (arte do banner).** Resolvido, ver achado 3.
- **T3 (imagem de 2,1 MB).** Convertida para WebP de 59 KB.
- **T4 (textos de 8 a 10 px).** Subiram para 11 px.
- **T5 (cores fixas).** Viraram variáveis de tema.
- **T6 (`.overview-intro`).** Era sobra; removido, junto com outras regras sem uso.
- **T7 (`.overview-date`).** Passou a usar cor de tema.
- **T8 (esqueleto pulando).** Esqueleto e miniatura usam a mesma proporção.
- **T9 (botão `lg`).** Agora tem 44 px.
- **T10 (fonte Inter).** Não estava carregando; agora carrega.
- **T11 (Lucide).** Migração completa, dependência removida.
- **T12 (receita repetida no dossiê).** Era o esqueleto de carregamento copiando a grade; unificado em constantes.
- **T13 (conferência no navegador).** Feita com Playwright nas 13 telas.

---

## 6. Segunda rodada (11/10/2026): itens que tinham ficado abertos

Feita por um orquestrador em Fable 5.1 com executores em Opus 5.5, a pedido do usuário. Conferida com build, lint (0 erros, 0 avisos) e Playwright (65 de 65 capturas sem problema).

- **Dossiê:** abas em uma linha em todas as larguras; duas colunas entre 1180 e 1279 px.
- **Rolagem lateral com sinal visual** nos atalhos da Biblioteca e em todas as tabelas.
- **Tela de Produto** com "Mostrar mais" (24 por vez).
- **Celular:** seletor de mercado da tela Lojas em largura total; área de toque de 44 px em caixas de seleção e interruptores.
- **País em etiqueta** no lugar do emoji de bandeira.
- **Miniaturas e arquivos do app com cache de 30 dias** (`Cache-Control: public, max-age=2592000, immutable` em `/media` e `/assets`; `app/backend/adspy/api/main.py`, com teste).
- **Cartão mais leve:** favoritar, menu e dica da nota só são montados no primeiro uso. O número de nós da grade não caiu (cerca de 3.700); o ganho é em componentes React por cartão.
- **Fonte Inter dentro do app**, sem Google Fonts.
- **Lint sem avisos** (hooks de `MarketSelect.tsx` foram para `hooks/useMercado.ts`).
- **Banner:** sem `border-left` e sem animar largura.
- **Conferência no navegador** das telas de erro, vazio e carregando, de 10 janelas de diálogo, da gaveta do menu no celular e do tema claro em 1366, 1180 e 390 px. Corrigido no caminho: seção E-mail de Configurações sem tela de carregando nem de erro; foco que não voltava ao botão ao fechar um diálogo; "Receitas de filtro" cortando o botão "Aplicar" no celular; textos vermelhos, âmbar e verdes com pouco contraste no tema claro.
- **Erro antigo corrigido:** favoritar e "não é campeão" não salvavam quando feitos na Biblioteca (`hooks/useCreatives.ts`).

---

## 7. O que continua aberto (atualizado em 11/10/2026, manhã)

Os quatro itens técnicos desta lista (foco do teclado, cores fixas, folga das abas, toque em tablet) foram resolvidos na terceira rodada; veja a seção 8. Fica:

- **Nome único do app** (decisão do usuário).
- **Tons dos selos no tema claro:** foram escolhidos tons escuros para dar leitura; é questão de gosto (5 linhas `--selo-*` em `index.css`).
- O projeto não tem `PRODUCT.md` nem `DESIGN.md` para o Impeccable (`/impeccable init` cria os dois, com perguntas ao usuário).
- Não conferido: Firefox e Safari reais; a animação dos pontos do banner em movimento.

## 8. Terceira rodada (11/10/2026, manhã): o que restava da seção 7

Feita por um orquestrador em Fable 5.1 com um executor em Opus 5.5. Conferida com build e lint (0 erros, 0 avisos).

- **Foco do teclado:** ao fechar qualquer diálogo ou a gaveta do menu, o foco volta ao botão que abriu (`components/ui/dialog.tsx` e `sheet.tsx`). Resolve o caso "Adicionar à coleção" pelo menu do cartão.
- **Cores fixas trocadas por variáveis:** novos tokens `success`, `aviso`, `perigo`, `quente` e `favorito` e as cores das etiquetas da anatomia em `src/index.css` e `tailwind.config.ts`; `lib/anatomy.ts`, `pipeline.ts`, `products.ts`, `selos.ts`, `yield.ts` e os componentes de criativo, produto, coleta e configurações passaram a usá-los. Tema claro e escuro.
- **Abas do dossiê:** não quebram linha em nenhuma largura; contagens acima de 99 mostram "99+"; entre 1280 e 1535 px as abas ficam compactas. Em 1280 px (Chromium) sobram cerca de 5 px de folga.
- **Toque em tablet:** variante `toque:` do Tailwind (`pointer: coarse`) no lugar de "abaixo de 640 px"; área de 44 px em qualquer tela com toque.
- **Vídeo sem áudio:** a aba Transcrição mostra "Vídeo sem áudio" quando o backend marca `no_audio` (veja [[log]], entrada de 11/10 sobre transcrição).
- **Erro corrigido no caminho:** resumo da página de venda (`LandingSummary.tsx`) quebrava em um caso de dado ausente.
- **Não conferido:** Firefox e Safari reais (só os motores do Playwright); a animação dos pontos do banner em movimento.

## 9. Carregamento: esqueletos e botões ocupados (22/11/2026)

Regra: **esqueleto** onde chegam dados com forma conhecida (lista, cartão, contador, seletor); **spinner no botão** onde o usuário disparou uma ação e espera a resposta. Nada de barra global de carregamento, porque as consultas que se repetem sozinhas (tarefas a cada 5 s, saúde da coleta) fariam a barra piscar o tempo todo.

- **Botão ocupado:** `components/ui/button.tsx` ganhou a prop `loading`. Com ela o botão fica desabilitado, marca `aria-busy`, mostra o cursor de espera e troca o primeiro ícone por um spinner (`CircleNotch`); sem ícone, o spinner entra antes do texto. Aplicado em cerca de 45 botões de ação (salvar, criar, testar chave, remover, mandar para a esteira, confirmar diálogos...).
  - Quando uma mutação é usada por mais de um botão, só gira o botão que a disparou (`mutation.variables`): Acompanhar/Parar (anunciantes sensíveis), Gravar custos/Voltar ao padrão (precificação), modelo/endereço da IA, remover item da coleção e anotação da esteira.
  - O botão que só abre um diálogo de confirmação não gira; quem gira é o botão do diálogo.
  - Seletores (`Select`) e interruptores continuam só desabilitados durante a ação.
- **Esqueletos novos** em `components/common/Skeleton.tsx`: `SkeletonInline` (dentro de um texto, como o contador "85.981 criativos encontrados") e `SkeletonList` (lista de escolha ou de cadastro).
- **Trocas de "Carregando…" por esqueleto:**
  - roteiros da aba Roteiros (`relatorio`);
  - escolha de coleção (`SkeletonList` com ícone);
  - decomposição da nota (barras);
  - tradução e roteiro em conformidade (`analise`);
  - Meus produtos (`SkeletonList` com botão);
  - contadores da Biblioteca, dos nichos sensíveis e da cobertura;
  - seletor de produto do diálogo de roteiro. Antes, enquanto carregava, ele dizia "Você ainda não cadastrou nenhum produto".
- **Troca de tela** (`App.tsx`, `Carregando`): a silhueta da página, com título, descrição, barra de filtros e grade de 8 cartões.
- **Conferido:**
  - Chromium headless (Playwright) com a API atrasada em 6 s, em `/criativos`, `/config` e `/produtos`, no desktop (1366 px) e no celular (390 px);
  - spinner de "Criar" coleção, com o POST segurado e cancelado, sem gravar nada;
  - 0 erros no console, `tsc` ok e lint com 0 erros (os 16 avisos `react-refresh` já existiam).
- **Não conferido:** o Chrome real, porque a extensão não conectou.

## 10. Banner por tela, vidro fosco e seções (29/11/2026)

O cabeçalho de página e o fundo das seções mudaram em 29/11/2026: foto realista de canto a canto em cada tela, título e botões num painel de vidro fosco, seções com fundo minimalista e slides novos na Visão geral. Detalhes, arquivos e custos em [[identidade-visual-minerus]], seção 9.
