---
tipo: auditoria
data: 2026-10-18
tags: [auditoria, ux, frontend, plano-v4]
---

# Auditoria v4 — Frontend, UX e referências (Impeccable, Hyperframes, Dubra Frame)

> Retrato de 18/10/2026. A paleta grafite + cobre citada aqui foi trocada em 19/11/2026 pela identidade Minerus Ads: ver [[identidade-visual-minerus]].

Relatório do subagente de UX (somente leitura), 18/10/2026. Parte de [[plano-v4-inteligencia-de-oportunidades]]. Caminhos relativos a `app/frontend/`.

## 1. Frontend atual
- Vite 8, React 18.3, TS 6, Tailwind 3.4, Radix, cva, react-query 5, react-router 7, recharts 3, sonner, Phosphor, Inter variável. **Sem lib de animação** (só keyframes do Tailwind, pulse, spin).
- `src/App.tsx`: Today e Creatives diretos; 14 páginas com `lazy()`.
- `src/main.tsx`: staleTime 60 s; listas com `keepPreviousData` e `opacity-60` na grade durante a troca de filtro (Products.tsx:159, Modelable.tsx:529).
- Tokens em `src/index.css` (claro 6-64, escuro 66-113, primary laranja), fundo "grafite + cobre" (287-337, `graphite-copper-radar.webp` 59 KB). `prefers-reduced-motion` (l.284) desliga tudo.
- Estados: `Skeleton.tsx` genérico, `EmptyState`, `ErrorState` (não distingue tipo de falha), `JobButton` ("Na fila…"), `CreativeCardSkeletonGrid`, `ProductCardSkeletonGrid`.
- Bundle: index 368 KB (~102 KB gzip), recharts ~106 KB gzip, CSS 64 KB; Inter com todos os subsets; `chunkSizeWarningLimit: 1200`.

## 2. Onde encaixar
- Products.tsx (Quentes), ProductCardView.tsx (cartão), Modelable.tsx (`NotaDeModelagem` 222-264 é o embrião de score + veredito), ProductDetail.tsx (coluna de 20rem "Temperatura" 175-187; Semelhante no Brasil 231-251 → **PrecificacaoPanel depois dele**), CreativeDetail.tsx (header 283-315; aside de ações 659-730).

## 3. Problemas
Feedback de filtro fraco; rótulos genéricos ("Na fila…", "Processando…"); skeletons que não lembram o layout; erro único; reduced-motion desliga tudo; vícios proibidos pelo Impeccable (kicker em maiúsculas index.css:193-195, títulos uppercase no dossiê, emoji como ícone ProductCardView.tsx:106, cards aninhados); texto de 11-12 px; hover pobre; botões repetidos; bundle pesado; faltam PRODUCT.md e DESIGN.md.

## 4. Impeccable (modo Operate)
Uma família de fonte, escala 1.125-1.2, corpo ≥16 px; accent só para ação/estado; contraste ≥4.5:1; `tabular-nums`; skeleton no lugar de spinner; vazio que ensina e erro com saída; todos os estados interativos; movimento 150-250 ms (estado) e 300-500 ms (layout), `cubic-bezier(0.16,1,0.3,1)`, sem bounce; só transform/opacity; stagger ≤0,5 s total; reduced-motion reduz, não zera; proibidos kicker, gradiente em texto, glass, borda esquerda grossa, emoji-ícone, cards aninhados, métrica-herói; painel inline em vez de modal; `text-wrap: balance/pretty`; refinar preserva.

## 5. Hyperframes → UI
Entrada de cards: opacidade + translateY 8-12 px, stagger `min(0.06, 0.5/N)` só nos ~12 primeiros; barras de score com `scaleX` 400-600 ms; números com contagem (tabular-nums); expandir 0,35-0,6 s / fechar 0,2-0,35 s; **progresso de IA no padrão "agent-progress-theater"** (frase de status que troca, etapas que viram check, pulsos param quando o resultado chega). Lib: CSS com tokens para 80%; `motion` (`motion/react` com `LazyMotion` + `domAnimation`, ~15-20 KB gzip) para AnimatePresence, `layout` e `useSpring`. GSAP não.

## 6. Dubra Frame — o que trazer
Pares de estado com fundo (`success/success-bg`...), token `--elevado`, mapa de situações (`selo-situacao.tsx`: texto específico por fase), `BarraGerando` e `Porcentagem` com `useSpring` (`gerando.tsx`), reduced-motion que desacelera, fundo com dois `radial-gradient` (recusaram foto de fundo). Não trazer: anel pulsando sem fim, fonte Caveat.

## 7. Plano priorizado
Barato: tokens de movimento e pares `*-bg` em index.css, reduced-motion que reduz, remover kicker, texto de 13-14 px; `ErrorState` com `kind` (api, ia, rede, parcial, insuficiente) e `ResultState`; variantes de `Skeleton` (card, video, produto, grafico, relatorio, analise) com shimmer; feedback de filtro ("Aplicando filtro…" + barra fina); mapa de rótulos de tarefa; ícone no lugar de emoji e hover com elevação; variante de botão do aside; só subset latin da Inter.
Maior: `motion` com LazyMotion; componente `AnaliseEmAndamento`; blocos `OpportunityScore`, `Veredito`, `PrecificacaoPanel`; gráfico só ao entrar na tela; `loading=lazy` nas imagens; responsividade de tablet/celular (filtros em gaveta); fluxo Impeccable (PRODUCT.md, DESIGN.md).
Imagem gerada: só na área de IA (textura grafite + cobre, WebP <80 KB) e talvez no topo de produtos recomendados; dashboard e vazios só em CSS.
