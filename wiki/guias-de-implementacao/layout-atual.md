---
tipo: guia
atualizado: 2026-10-10
tags: [layout, interface, ux, analise, frontend]
---

# Layout atual do app (análise de 10/10/2026)

Retrato do layout da versão que está no ar (commit `150e16f`), feito a pedido do usuário. Serve de referência para qualquer redesenho. **Nada foi alterado no código**: os problemas técnicos encontrados estão no fim, como pendência.

Como foi medido: código em `app/frontend/src` (`index.css`, `tailwind.config.ts`, `components/layout/`, `pages/`) e a tela inicial aberta no navegador em 1536×826, tema escuro. As outras telas foram lidas só pelo código, porque o navegador automático caiu no meio da análise.

Páginas relacionadas: [[app-construido-guia-e-arquitetura]] (o que cada tela faz), [[plano-frontend]] (especificação original), [[aba-para-modelar]].

---

## 1. Esqueleto (vale para todas as telas)

```
┌──────────┬──────────────────────────────────────────────┐
│          │ Barra superior (70 px)                       │
│ Menu     ├──────────────────────────────────────────────┤
│ lateral  │                                              │
│ 232 px   │ Conteúdo (rola por dentro)                   │
│          │ margem 28 px em cima, 32 px dos lados        │
│          │ largura máxima 1800 px, centralizado         │
└──────────┴──────────────────────────────────────────────┘
```

- A janela inteira tem altura fixa (100 % da tela); só a área de conteúdo rola.
- Em 1536×826: menu 232 px, barra superior 70 px, conteúdo útil 1230 px de largura por 756 px de altura.

### Menu lateral (232 px)
- Topo: marca "AdSpy." (27 px, negrito) com o emblema do radar e a legenda "INTELIGÊNCIA DE ANÚNCIOS" (8 px). Bloco de 86 px de altura.
- Três grupos com rótulo em maiúsculas (10 px):
  - **Descobrir:** Visão geral, Biblioteca de anúncios, Produtos quentes, Lojas vencedoras.
  - **Analisar e criar:** Concorrentes, Para modelar, Coleções, Esteira de testes.
  - **Gerenciar:** Central de coleta, Configurações.
- Item: 43 px de altura, texto 12 px, ícone Phosphor duotone de 20 px. Item ativo: fundo laranja a 10 %, borda laranja e um ponto à direita.
- Rodapé: cartão "Sua próxima ideia" (some quando a tela tem menos de 800 px de altura) e o perfil "AB · Abner · Workspace pessoal" com ponto verde.

### Barra superior (70 px)
Da esquerda para a direita: caminho "Workspace › nome da tela" (11 px), busca global (até 280 px, atalho `/`), seletor de **Mercado**, indicador de saúde da coleta e botão de tema claro/escuro.

### Cabeçalho de página
Caixa com borda, cantos de 12 px e margem interna de 24×26 px: título (24 px, 28 px em telas maiores), descrição (14 px, até 72 caracteres por linha) e botões à direita. No tema escuro leva a imagem de grafite ao fundo.

---

## 2. Cores, letras e formas

| Item | Tema escuro (padrão observado) | Tema claro |
| :--- | :--- | :--- |
| Fundo | grafite quase preto `hsl(220 10% 8%)` | branco gelo `hsl(0 0% 98%)` |
| Cartão | `hsl(220 8% 11%)` | branco |
| Cor de destaque | laranja `hsl(24 95% 61%)` | cobre `hsl(20 85% 39%)` |
| Texto secundário | `hsl(220 6% 66%)` | `hsl(240 4% 40%)` |
| Borda | `hsl(220 6% 21%)` | `hsl(240 6% 87%)` |

- **Selos:** Campeão `#d4a017` (dourado), Em ascensão `#f97316`, Validado `#22c55e`, Em teste `#71717a`, Ex-campeão `#8b7bb0`.
- **Letra:** Inter em tudo; o título do banner da tela inicial usa Georgia (serifada).
- **Tamanhos de texto em uso:** 8, 9, 10, 11, 12, 14, 17, 24, 27, 28 e até 38 px (banner).
- **Cantos:** 3 px (botão do banner), 8, 9,6 (padrão dos componentes), 10, 12 e 15 px.
- **Botões:** 40 px de altura (padrão), 36 px (pequeno), 28 px (mínimo).
- **Direção de arte:** "grafite, metal usinado e aro de cobre". A imagem `graphite-copper-radar.png` aparece no fundo do conteúdo e nos cabeçalhos, só no tema escuro.

---

## 3. Tela por tela

### Visão geral (`/`)
De cima para baixo, com as alturas medidas:
1. **Banner em rodízio** "Seu radar de oportunidades": 330 px. Texto à esquerda (até 52 % da largura), arte à direita, controles (contador, pontos, setas, pausa) no canto inferior direito. Troca a cada 7,2 s.
2. Linha "Panorama do seu radar" + data.
3. **Quatro números** em linha (138 px): Anúncios vistos hoje, Campeões em destaque, Concorrentes com novidades, Coletas realizadas.
4. **Três atalhos** em uma faixa (80 px): Explore a biblioteca, Modele uma ideia, Organize seus testes.
5. "Personalizar resultados" (filtros recolhidos).
6. Seções em sequência, com 32 px entre elas: Em alta agora (trilho horizontal de cartões de 248 a 290 px), campeões novos, em ascensão, concorrentes, produtos esquentando, resumo da coleta e avisos.

A página inteira tem **3 900 px de altura**, cerca de cinco telas de rolagem.

### Biblioteca de anúncios (`/criativos`)
Cabeçalho, atalhos de filtro em formato de botão, barra de filtros em três níveis, abas e a **grade de cartões**: colunas automáticas com no mínimo 260 px cada e 18 px de espaço (4 colunas em 1536 px). Paginação no fim.

**Cartão de criativo**, de cima para baixo: selo, miniatura quase quadrada (4 : 4,1), barra da nota, linha de números (dias, variações, páginas, países), linha de crescimento/impressões/curtidas, texto do anúncio em 2 linhas, etiquetas do funil, termômetro do produto, nome da página, preço e checkout, botão da página de venda. Favoritar e menu ficam por cima, no canto superior direito; a caixa de seleção, no esquerdo. São até **11 faixas de informação** por cartão.

### Dossiê do anúncio (`/criativos/:id`)
Três colunas a partir de 1180 px de largura, cada uma rolando por dentro; abaixo disso, empilha.

| Largura da janela | Esquerda (anúncio) | Centro (números, página de venda, abas) | Direita (ações + criativos do concorrente) |
| :--- | :--- | :--- | :--- |
| 1180 a 1279 px | 240 px | o que sobra (mínimo 320) | 280 px |
| 1280 a 1535 px | 260 px | o que sobra | 280 px |
| 1536 px ou mais | 300 px | o que sobra | 320 px |

Em 1536 px o centro fica com cerca de 580 px.

### Demais telas
- **Produtos quentes** e **Lojas vencedoras:** cabeçalho, filtros e grade de cartões.
- **Para modelar:** igual à Biblioteca, com abas Todos / Prontos agora e a nota de modelagem no rodapé do cartão.
- **Concorrentes:** grade de 1, 2 ou 3 colunas. **Coleções:** 1, 2 ou 3 colunas; detalhe em até 4.
- **Produto:** três blocos lado a lado (imagem, dados, painel de 320 px) e grade de criativos de até 4 colunas.
- **Esteira:** colunas de etapas lado a lado. **Coleta** e **Configurações:** abas e lista de tópicos.

### Telas menores
- **Abaixo de 1024 px:** o menu lateral some e vira gaveta (ícone no topo); aparece uma barra inferior com 4 atalhos (Início, Anúncios, Quentes, Modelar).
- **Abaixo de 1280 px:** some o caminho "Workspace ›"; margens caem para 24 px.
- **Abaixo de 640 px:** margens de 16 px, números em 2 colunas, atalhos empilhados, botões com 44 px de altura.

---

## 4. O que a análise encontrou no layout

Em ordem de impacto para quem usa:

1. **A tela inicial demora a mostrar anúncio.** Banner, números, atalhos e filtros ocupam os 756 px visíveis; o primeiro criativo ("Em alta agora") só aparece rolando. Para um app cujo objetivo é achar criativo, o conteúdo principal está abaixo da dobra.
2. **O seletor de Mercado só aparece em janelas de 1440 px ou mais.** Num notebook comum (1366 px) ele some da barra superior.
3. **A arte do banner quase não aparece** no tema escuro: na captura, o lado direito do banner ficou praticamente vazio.
4. **Dois nomes para o mesmo app:** o menu diz "AdSpy.", os e-mails e o atalho dizem "Adminer Abner".
5. **Cartão de criativo carregado:** até 11 faixas de informação, todas com peso parecido; selo e nota disputam atenção com dados secundários.
6. **Texto pequeno demais em vários pontos:** legenda da marca em 8 px, rótulos em 9 e 10 px. A regra do próprio projeto é 11 px no mínimo.
7. **Duas paletas escuras juntas:** o banner é marrom quente (`#171411`), o resto é grafite frio.
8. **Duas famílias de ícones:** Phosphor duotone no menu, barra superior e tela inicial; os cartões e telas internas seguem com Lucide (traço fino).
9. **Cantos e grades sem padrão único:** seis raios de canto diferentes; três receitas de grade (automática de 260 px, fixa 1/2/3 e fixa 1/2/3/4).
10. **Tema claro sem a direção de arte:** a imagem de grafite só existe no escuro; o claro fica genérico.
11. **Tela inicial longa:** 3 900 px, com seções de mesmo peso em sequência.

---

## 5. Parte técnica: pendências (não mexido)

Anotado para resolver depois; nenhuma destas foi corrigida.

- **T1.** A tela `/criativos` travou o navegador automático na hora da captura (30 s sem resposta). Já havia registro de lentidão em telas de grade; medir com a máquina livre.
- **T2.** Descobrir por que a arte do banner não aparece no tema escuro (arquivo é servido normalmente; suspeita de contraste da arte com o degradê por cima).
- **T3.** `graphite-copper-radar.png` tem 2,1 MB e é usado como fundo em três lugares; comprimir ou converter para WebP.
- **T4.** Tamanhos de texto de 8, 9 e 10 px fixos em `index.css`, fora do token `text-2xs` (11 px).
- **T5.** Cores fixas em hexadecimal no banner e na direção de arte, fora das variáveis de tema.
- **T6.** Bloco `.overview-intro` em `index.css` parece sobra do banner antigo; conferir se ainda é usado e remover.
- **T7.** `.overview-date` recebe cor clara fixa nos dois temas; conferir a leitura no tema claro.
- **T8.** O esqueleto de carregamento do cartão usa proporção 4 : 5 e a miniatura real 4 : 4,1; a grade "pula" ao carregar.
- **T9.** Botão tamanho `lg` tem a mesma altura do padrão (40 px).
- **T10.** Confirmar se a fonte Inter está de fato sendo carregada ou se o navegador cai na fonte do sistema.
- **T11.** Migrar os ícones restantes de Lucide para Phosphor e tirar a dependência antiga.
- **T12.** `CreativeDetail.tsx` repete a mesma receita de três colunas em dois pontos do arquivo (linhas 180 e 258); conferir o motivo e unificar.
- **T13.** Refazer a conferência visual das telas internas no navegador (Biblioteca, dossiê, Quentes, Para modelar, Lojas, Configurações, tema claro), que ficou incompleta.
