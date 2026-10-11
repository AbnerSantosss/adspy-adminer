---
tipo: guia
atualizado: 2026-10-11
tags: [layout, interface, ux, analise, frontend]
---

# Layout atual do app (revisto em 11/10/2026)

Retrato do layout que está no ar depois da correção de 11/10/2026. A primeira versão desta página (10/10/2026, commit `150e16f`) listava 11 achados de layout e 13 pendências técnicas (T1 a T13). Quase todos foram resolvidos na madrugada de 11/10; a seção 4 diz o que aconteceu com cada um e a seção 6 lista o que continua aberto.

Como foi medido: Playwright em 13 telas, nas larguras 1536, 1366, 1180 e 390 px, tema escuro, e também tema claro em 1536 px (65 capturas). As medidas abaixo são dessa rodada, com dados reais do banco.

Páginas relacionadas: [[app-construido-guia-e-arquitetura]] (o que cada tela faz), [[plano-frontend]] (especificação original), [[aba-para-modelar]], [[estado-atual]].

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
- **Letra:** Inter, carregada pelo Google Fonts (antes o navegador caía na Segoe UI). Sem internet, volta à fonte do sistema. O título do banner continua serifado.
- **Texto mínimo: 11 px.** Não há texto visível abaixo disso em nenhuma das 65 capturas.
- **Cantos:** escala única de 6, 8, 10 e 12 px.
- **Botões:** 40 px (padrão), 36 px (pequeno), 44 px (grande). No celular, links em formato de botão têm no mínimo 44 px.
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
Três colunas a partir de 1180 px, cada uma rolando por dentro; cabe na altura da tela (756 px em 1536). Abaixo de 1180 px, empilha.

| Largura da janela | Esquerda (anúncio) | Centro | Direita (ações + concorrente) |
| :--- | :--- | :--- | :--- |
| 1180 a 1279 px | 240 px | o que sobra | 280 px |
| 1280 a 1535 px | 260 px | o que sobra | 280 px |
| 1536 px ou mais | 300 px | o que sobra | 320 px |

Entre 1180 e 1535 px os números do centro ficam em 2 colunas. As abas (Evidência, Funil, Irmãos e réplicas, Anatomia, Transcrição, Roteiros) cabem em uma linha em 1536 px.

### Demais telas
- **Produtos quentes**, **detalhe da coleção** e **Produto**: mesma grade da Biblioteca (mínimo 260 px, 18 px de espaço).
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
| 4 | Dois nomes para o app ("AdSpy." e "Adminer Abner") | **Aberto: decisão do usuário** |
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

## 6. O que continua aberto

Nada disto quebra o uso; são melhorias para uma próxima rodada.

**Layout**
- **Nome único do app** (decisão do usuário).
- Dossiê em 1366 px: as abas quebram em duas linhas; entre 1180 e 1279 px as três colunas ficam apertadas (duas colunas ficariam melhor).
- Atalhos da Biblioteca e tabela de Lojas rolam de lado sem nenhum sinal visual de que há mais conteúdo.
- Tela de Produto com muitos criativos fica muito longa (17.900 px com 100 cartões): falta paginar.
- No celular: seletor de mercado da tela Lojas sem largura total; caixas de seleção (20 px) e interruptores (36×20 px) pequenos para o dedo.
- Bandeiras de país não aparecem no Windows (sai "AR AR", "CL CL"): o sistema não desenha emoji de bandeira. Trocar por imagem ou só pela sigla (`countryFlag` em `lib/format.ts`).

**Técnica**
- Miniaturas (`/media/thumbs`) sem cabeçalho de cache: o navegador baixa de novo a cada visita.
- Botão de favoritar, menu e dica da nota ainda são montados um por cartão; dá para aliviar mais a grade.
- A fonte Inter vem do Google Fonts; para funcionar sem internet, guardar a fonte junto do app.
- Regras de 44 px no celular usam seletores frágeis; trocar por uma classe própria.
- Dois avisos antigos do lint em `MarketSelect.tsx` (não são erro).
- O projeto não tem `PRODUCT.md` nem `DESIGN.md` para o Impeccable (`/impeccable init` cria os dois).

**Não conferido no navegador**
- Estados de vazio, erro e carregando; janelas de diálogo; a gaveta do menu aberta no celular; tema claro em 1366, 1180 e 390 px.
