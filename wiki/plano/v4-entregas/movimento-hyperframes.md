---
tipo: especificacao
data: 2026-10-18
tags: [plano-v4, ux, frontend, movimento, hyperframes, especificacao]
---

# Movimento na interface: princípios do Hyperframes aplicados ao Adminer

Etapa 1 do pedido "usar o hyperframes para animar e deixar o projeto mais moderno". Esta página é só estudo e especificação: nada em `app/` foi alterado. Ela continua [[t3-ux-base]], que criou `lib/motion.tsx` e os tokens. Também segue a seção 4-5 de [[auditoria-ux]] e faz parte de [[plano-v4-inteligencia-de-oportunidades]].

Fontes:
- a wiki especialista `Especialistas/18 - Hyperframes/wiki/`, que fica fora deste cofre. As páginas dela aparecem pelo nome, em `código`; todas estão em `04-animacao/`, menos `regras-e-anti-padroes`, que está em `06-workflows-e-prompting/`;
- o app Dubra Frame (`Dubra Frame - Gerador de video/app/web/front/src`).

O Hyperframes é um framework de **vídeo**: uma timeline GSAP pausada e seek-safe. Para a interface web aproveitamos o gosto e os números, não o contrato do renderizador. GSAP não entra no Adminer; a decisão de [[auditoria-ux]] continua valendo: `motion/react` com LazyMotion, mais CSS com tokens.

## 1. Princípios (curtos, com a fonte)

| # | Regra | Fonte |
|---|---|---|
| P1 | Todo movimento tem uma função: dirigir a atenção, mostrar uma mudança de estado ou mostrar progresso. Sem função, é decoração e fica barato. | `animacao-visao-geral` |
| P2 | Só `transform` e `opacity`. Nada de `width`, `height`, `top`, `left` nem `box-shadow` animado. As exceções estão documentadas na seção 5. | `animacao-visao-geral`, `regras-atomicas-de-movimento` (`anchored-layout-expand`) |
| P3 | A entrada usa curva *out* (desacelera). A saída usa curva *in* (acelera). O que se move dentro da tela usa *inOut*. | `animacao-visao-geral`, `gsap-no-hyperframes` |
| P4 | A saída dura cerca de 75% da entrada. O que sai termina antes de o que entra ocupar o espaço. | `direcao-criativa-frame-md`, `colecao-awesome-opus-videos-padroes` |
| P5 | Stagger total ≤ 0,5 s: `min(0.06, 0.5/N)`, no máximo 12 itens. Usar um único stagger, não N delays escritos à mão. | `regras-atomicas-de-movimento` (`spring-pop-entrance`), `gsap-no-hyperframes` |
| P6 | Ação sobreposta: dois elementos não começam nem terminam juntos. Atrasa-se o secundário, nunca o elemento em foco. | `animacao-visao-geral` |
| P7 | Juntar propriedades só quando contam a mesma história. Subir + aparecer é uma chegada. Subir + girar + escalar + desfocar é ruído. | `animacao-visao-geral` |
| P8 | "Smooth beats bouncy". `bounce` e `elastic` são proibidos. A mola pode ter no máximo ~1-2% de overshoot (ζ ≥ 0,8). | `gsap-no-hyperframes`, `direcao-criativa-frame-md`, `colecao-awesome-opus-videos-padroes` |
| P9 | Cerca de 3 curvas por tela: uma de entrada, uma de saída e uma de troca. | `gsap-no-hyperframes` |
| P10 | Número e barra contam a verdade. O contador não passa do valor final. Barras crescem em `scaleX` em 0,4-0,6 s (no vídeo, 0,8-1,2 s). Números usam `tabular-nums`. | `regras-atomicas-de-movimento` (`counting-dynamic-scale`, `stat-bars-and-fills`), `animacao-visao-geral` |
| P11 | Expandir em 0,35-0,6 s e fechar em 0,2-0,35 s. | `regras-atomicas-de-movimento` (`anchored-layout-expand`) |
| P12 | Controle e alvo mudam no mesmo beat: a aba ativa e o conteúdo, o filtro e a lista. | `regras-atomicas-de-movimento` (`control-target-sync`), `blueprints-de-cena` (`panel-edit-live-sync`) |
| P13 | Trabalho da máquina em "teatro": um gatilho, uma frase de status que troca, etapas que viram check e um "recibo" no fim. O pulso para quando o resultado chega. | `blueprints-de-cena` (`agent-progress-theater`) |
| P14 | Nada de idle wobble. Loop infinito só enquanto existe trabalho real. Parado, o elemento fica quieto (≥ 400 ms de quietude). | `direcao-criativa-frame-md`, `colecao-awesome-opus-videos-padroes` |
| P15 | Um tipo de transição primária em 60-70% dos casos e no máximo 2-3 tipos no app. Energia calma: crossfade só com opacidade, ~0,3 s. | `transicoes-entre-cenas`, `regras-atomicas-de-movimento` (`theme-crossfade-morph`) |
| P16 | Indicador "líquido" em abas: as duas bordas andam em molas diferentes, a borda da frente chega primeiro. | `colecao-awesome-opus-videos-padroes` |
| P17 | Brilho/halo com opacidade de pico ≤ 0,45. | `regras-atomicas-de-movimento` (`ambient-glow-bloom`) |
| P18 | Pressionar: escala curta e volta em mola. No vídeo usa-se 0,9-0,95; na web, 0,97-0,98. | `regras-atomicas-de-movimento` (`press-release-spring`) |
| P19 | Nunca medir o DOM dentro de `onUpdate`/`onFrame`: mede-se uma vez antes. | `regras-atomicas-de-movimento` |
| P20 | Padrões de "cara de IA" proibidos: texto em gradiente, faixa de acento na borda esquerda, roxo-azul, neon, grade de cards idênticos sem hierarquia. | `direcao-criativa-frame-md` |
| P21 | Tudo o que aparece tem entrada; algo que surge sem animação parece quebrado. Mas a entrada é uma só e contida. | `regras-e-anti-padroes`, `blueprints-de-cena` (`titlecard-reveal`) |

**Lacuna:** a wiki do Hyperframes **não fala de `prefers-reduced-motion`**, porque é vídeo renderizado. A regra de acessibilidade vem de [[auditoria-ux]] e [[t3-ux-base]]: reduced-motion **reduz, não zera**. As durações caem para 80/120/160 ms, o deslocamento vai a 0 e os loops decorativos param. Indicadores de progresso real continuam visíveis e andando.

### Ajuste de escala: vídeo para interface

- No vídeo, a entrada única vai até ~800 ms e o contador leva 1,2-2,5 s. Na interface do dia a dia, isso é lento. Os tetos aqui são: estado 220 ms, layout 420 ms, número 0,8-1,2 s (mola) e stagger 0,5 s.
- O Hyperframes prevê pausa de 0,3-0,75 s antes do clímax. Na interface isso não existe: nenhuma animação pode atrasar o acesso ao dado.
- Saídas: no vídeo são proibidas, exceto na última cena. Na interface, a troca de rota **não tem saída** (a rota nova entra sem esperar a velha sair). Overlays (dialog, sheet, menu) **têm** saída curta.

## 2. O que trazer do Dubra Frame e o que não trazer

O Dubra Frame usa React 19, Tailwind 4 e `motion@13.4.4` com `motion.div` (sem LazyMotion). Arquivos lidos: `components/gerando.tsx`, `components/selo-situacao.tsx`, `paginas/trabalho.tsx`, `components/abrasileirar.tsx`, `editor.css` e `index.css`.

**Trazer:**
- `Porcentagem`: número em mola amortecida (`useSpring` + `useTransform`). O Adminer já tem `AnimatedNumber` (mola 90/22, ζ ≈ 1,16, sem overshoot). Falta usá-lo além do `OpportunityScore`.
- Stepper com fundo deslizante para a etapa atual (`layoutId`, mola 300/30, ζ ≈ 0,87). Aqui vira `TabIndicator` por transform medido, porque o `layoutId` não existe no bundle do Adminer (seção 4).
- `FrasesRevezando`: AnimatePresence `mode="wait"` trocando a frase. O `AnaliseEmAndamento` já faz isso; vai ser extraído como `SwapText`.
- Check que entra com scale, **sem** o `rotate -45` e **sem** a mola 400/15.
- Varredura de brilho (`x` de -100% a 300%) **só enquanto o job roda**: vira `Shimmer`.
- Ping de "ao vivo" na etapa atual: vira `LivePing`, também só com trabalho real.
- `useReducedMotion` em cada peça: com ele ligado, o decorativo para e o número e a barra continuam.
- Mapa de situações (`selo-situacao.tsx`): o Adminer já tem `jobLabels.ts`. O que falta é a troca animada do texto do selo.

**Não trazer:**
- Animar `width` (`BarraGerando`), `top` (linha de leitura) ou `boxShadow` pulsando: fere P2.
- Loops decorativos infinitos: faíscas, película, marquee de texto (`FundoFrases`), halo com blur pulsando, Ken Burns 1→1,06 de 8 s, losango girando. Ferem P14.
- Mola 400/15 (ζ ≈ 0,375, com bounce) e a curva `cubic-bezier(0.34,1.36,0.64,1)` do modal (overshoot de 36%). Ferem P8.
- `filter: blur()` na troca de frase e de palavra: é caro numa grade de 24 cards e soma uma terceira propriedade (P7).
- Fala palavra por palavra com delay de até 2,4 s: fere P5.
- `motion.div`: o Adminer usa LazyMotion `strict`, então é sempre `m.div`.
- `animation: none` em reduced-motion: o Adminer reduz em vez de zerar.

## 3. Tokens de movimento

### Já existem (não mudar)

| Token | CSS (`index.css`) | Tailwind | JS (`lib/motion.tsx`) |
|---|---|---|---|
| Rápida 160 ms (hover, cor, saída de estado) | `--dur-rapida` | `duration-rapida` | `DURACAO.rapida` |
| Estado 220 ms (troca de estado, entrada de item) | `--dur-estado` | `duration-estado` | `DURACAO.estado` |
| Layout 420 ms (painel, expandir, barra) | `--dur-layout` | `duration-layout` | `DURACAO.layout` |
| Curva de entrada `cubic-bezier(0.16,1,0.3,1)` (expo-out) | `--ease-saida` | `ease-saida` | `EASE_SAIDA` |
| Deslocamento de entrada 10 px | `--desloc-entrada` | — | `FadeIn y=10` |
| Reduced-motion 80/120/160 ms | sobrescreve `--dur-*` | — | `DURACAO_REDUZIDA`, `useDuracoes()` |

Atenção ao nome: "saída" em `--ease-saida` quer dizer *ease-out* (a curva que desacelera), usada nas **entradas**. Para não confundir, as curvas novas usam outro radical.

### Faltam (lote 1)

| Token novo | Valor | Uso | Fonte |
|---|---|---|---|
| `--ease-recolhe` / `ease-recolhe` / `EASE_RECOLHE` | `cubic-bezier(0.55,0,1,0.45)` (≈ power2.in) | saída de overlay, de item e de toast | P3 |
| `--ease-troca` / `ease-troca` / `EASE_TROCA` | `cubic-bezier(0.37,0,0.63,1)` (≈ sine.inOut) | crossfade, indicador de aba, movimento dentro da tela | P3, P15 |
| `--dur-recolhe` / `duration-recolhe` / `DURACAO.recolhe` | 300 ms (≈ 75% de 420) | fechar painel e sheet; o `Collapse` já fecha em 260 ms e fica | P4, P11 |
| `--dur-numero` / `DURACAO.numero` | 900 ms (referência da mola) | contagem de número herói | P10 |
| `--dur-varredura` | 1600 ms, linear | `Shimmer` e `.esqueleto` (já usa 1,6 s) | Dubra Frame |
| `--escala-press` | 0.97 | `:active` de botão e de card clicável | P18 |
| `--brilho-max` | 0.45 | pico de halo e ping | P17 |
| Molas JS `MOLA` | `numero {stiffness:90, damping:22}` (ζ 1,16, já em uso); `indicador {stiffness:420, damping:40}` (ζ ≈ 0,98); `indicadorAtraso {stiffness:260, damping:32}` (ζ ≈ 0,99, a borda de trás); `pop {stiffness:500, damping:38}` (ζ ≈ 0,85, ~1% de overshoot) | `AnimatedNumber`, `TabIndicator`, `CheckPop` | P8, P16 |
| Reduced-motion dos novos | `--dur-recolhe: 120ms`, `--escala-press: 1`, `--brilho-max: 0` | — | Lacuna |

As keyframes Tailwind novas: `fade-out` (0,12 s `ease-recolhe`), `zoom-in-98` e `zoom-out-98` (opacidade + scale 0,98↔1), `slide-out-right` e `slide-out-left` (0,22 s `ease-recolhe`). As atuais (`fade-in` 0,15 s, `slide-in-*` 0,2 s ease-out) passam a usar `ease-saida`.

## 4. Primitivas que faltam em `lib/motion.tsx`

Uma decisão técnica foi verificada no `node_modules`: o `motion` é 13.5.1 e o pacote `domAnimation` traz `animations`, `exit`, `inView`, `tap`, `focus` e `hover`, mas **não traz `layout` nem `drag`**, que ficam no `domMax`. Com o LazyMotion atual, **`layout` e `layoutId` não animam**. A decisão é **ficar no `domAnimation`**, porque trocar para `domMax` soma uns ~15 KB gzip ao bundle principal. O indicador de aba é feito por transform medido, e listas que reordenam usam crossfade em vez de FLIP. `whileInView` funciona, porque `inView` está no pacote.

```ts
// Transição de rota: só entrada, sem exit (P15, saídas proibidas). A key é o pathname, NUNCA o search:
// trocar filtro (?q=) não pode reanimar a página.
export function RouteTransition(props: { children: ReactNode; className?: string }): JSX.Element
// opacity 0→1 + y 6→0, DURACAO.estado, EASE_SAIDA. Reduced: só opacidade, 120 ms.

// Revela ao entrar na tela (Today, dossiê, gráficos). Usa whileInView + viewport {once:true, amount}.
export function Reveal(props: { as?: Tag; y?: number; amount?: number; delay?: number; className?: string; children: ReactNode }): JSX.Element
// padrão y=10, amount=0.2, DURACAO.estado. Uma vez só; nunca reanima ao rolar de volta.

// Troca de texto/selo: AnimatePresence mode="wait", key=value. Extraído do AnaliseEmAndamento.
export function SwapText(props: { value: string | number; as?: Tag; className?: string; children?: ReactNode }): JSX.Element
// sai y -4 com opacity em DURACAO.rapida e EASE_RECOLHE; entra y 4→0 em DURACAO.estado e EASE_SAIDA. Sem blur.

// Esqueleto → conteúdo, crossfade de opacidade (P15, theme-crossfade-morph).
export function SkeletonSwap(props: { loading: boolean; skeleton: ReactNode; children: ReactNode; className?: string }): JSX.Element
// AnimatePresence mode="wait": o esqueleto sai em 100 ms (só opacidade) e o conteúdo entra em DURACAO.estado (opacity + y 4).
// Não usar em refetch com placeholderData: aí vale o FilterPending.

// Check de sucesso (recibo do agent-progress-theater): scale 0.6→1 + opacity, MOLA.pop. Sem rotate.
export function CheckPop(props: { show: boolean; size?: number; className?: string; label?: string }): JSX.Element

// Varredura de brilho SÓ com trabalho real (P14). Uma faixa com translateX de -100% a 200%, --dur-varredura, linear.
export function Shimmer(props: { active: boolean; className?: string }): JSX.Element | null
// Reduced: sem varredura. O pai mostra .pulso-suave ou o texto de status.

// Ponto "ao vivo": anel com scale 1→1.8 e opacity --brilho-max→0, 1.6 s, só se active.
export function LivePing(props: { active: boolean; tone?: 'primary' | 'success' | 'warning'; className?: string }): JSX.Element

// Indicador de aba líquido (P16), sem layoutId: mede o retângulo do trigger ativo (ResizeObserver,
// fora de onUpdate, P19) e anima dois MotionValues (borda esquerda e direita) com molas diferentes:
// MOLA.indicador na borda da frente e MOLA.indicadorAtraso na de trás.
// Desenho: uma camada absoluta com clip-path: inset(0 R 0 L round 6px) (exceção documentada na seção 5).
export function useTabIndicator(listRef: RefObject<HTMLElement>, activeValue: string): { left: MotionValue<number>; right: MotionValue<number> }
// Reduced: pula direto, sem mola.

// Item removível de lista (coleção, palavra-chave, lote): exit opacity + scale 0.98, DURACAO.rapida, EASE_RECOLHE.
export function PresenceItem(props: { as?: Tag; itemKey: string; className?: string; children: ReactNode }): JSX.Element
// Usar dentro de <AnimatePresence initial={false}>. Os vizinhos pulam (sem FLIP): é aceito.

export const MOLA: { numero: SpringOptions; indicador: SpringOptions; indicadorAtraso: SpringOptions; pop: SpringOptions }
export const EASE_RECOLHE: [number, number, number, number]
export const EASE_TROCA: [number, number, number, number]
// DURACAO ganha: recolhe 0.30, numero 0.90. DURACAO_REDUZIDA ganha: recolhe 0.12, numero 0.16.
```

Primitivas que **não** vão para `lib/motion.tsx`, porque são CSS e mais baratas:
- **Hover de card:** `.cartao-elevavel` já sobe 1 px com sombra. Falta acrescentar `.cartao-elevavel:active { transform: scale(var(--escala-press)) }`, e só em cards que são links.
- **Pressionar botão:** no `ui/button`, trocar `transition-colors` por `transition-[color,background-color,border-color,transform] duration-rapida ease-saida active:scale-[var(--escala-press)]`.
- **Overlays Radix:** Radix espera o `animationend` antes de desmontar, então basta CSS com `data-[state=closed]:animate-*`, sem motion.
- **Toast (sonner):** o sonner tem animação própria e coerente. Não mexer.

## 5. Limites (o que não fazer)

1. **Propriedades:** só `transform` e `opacity`. Exceções aceitas e documentadas:
   - `Collapse`, que já existe e anima `height` (o equivalente web do `anchored-layout-expand`, que no vídeo seria FLIP);
   - o `clip-path` do `useTabIndicator`, um elemento pequeno só durante a troca.
   - Fica proibido animar `width`, `top`, `box-shadow` e `filter: blur`.
2. **Duração:** entrada ≤ 420 ms (exceto o número, ~0,9 s) e saída ≈ 75% da entrada. Nenhuma animação bloqueia clique nem leitura: o conteúdo fica interativo desde o primeiro frame.
3. **Stagger:** só nos primeiros 12 itens e com total ≤ 0,5 s (`staggerDelay`). Não usar stagger em tabela (`ui/table`), em listas de filtros, em menus nem ao paginar mais de uma vez seguida. A paginação reanima, mas os mesmos ids não.
4. **Quando NÃO animar:**
   - mudança do `?search` (filtros);
   - refetch em segundo plano (`isPlaceholderData`: aí vale o `FilterPending`);
   - reordenação;
   - polling de jobs (só o texto troca, com `SwapText`);
   - valores que mudam a cada segundo;
   - abertura de página por "voltar" do navegador, se o scroll for restaurado.
5. **Loops:** só enquanto há trabalho real (job, IA, filtro aplicando, download de vídeo) e parados assim que o resultado chega. Nada de idle wobble, Ken Burns, marquee, partículas ou halo pulsando sem motivo.
6. **Curvas:** `ease-saida` (entrada), `ease-recolhe` (saída), `ease-troca` (dentro da tela), mais as molas de `MOLA`. Proibidos `bounce`, `elastic`, overshoot de curva bezier e mola com ζ < 0,8.
7. **Hierarquia:** no máximo um elemento "herói" animando por tela (P6). Na Hoje, por exemplo, os números contam e os blocos só aparecem.
8. **Brilho:** pico ≤ 0,45. Sem neon, sem gradiente roxo-azul, sem texto em gradiente (P20).
9. **Reduced-motion:**
   - reduzir, não zerar: 80/120/160 ms, y = 0, escala de press 1;
   - sem `Shimmer`, sem `LivePing` animado (o ponto fica fixo) e sem contagem (o número aparece direto, já com `sr-only`);
   - barras e progresso real continuam.
10. **Performance:**
    - nada de `will-change` permanente;
    - no máximo ~24 elementos animando juntos;
    - medir o DOM uma vez, fora de `onUpdate`;
    - imagens com `loading="lazy"` não entram em stagger (aparecem por opacidade quando carregam, o que já é natural).
11. **Bundle:** continuar no `domAnimation`. Não usar `layout` nem `layoutId` sem antes decidir trocar para `domMax` (seção 4). GSAP não.
12. **Acessibilidade:** o `aria-live` dos estados não pode anunciar duas vezes por causa do `SwapText`. O `aria-live` fica no contêiner, não no item que entra e sai.

## 6. Plano por tela e componente

Prioridade: **A** = maior ganho visível com pouco risco; **B** = bom; **C** = acabamento.

| Arquivo (`app/frontend/src/…`) | O que animar | Primitiva | Duração / curva | Prio |
|---|---|---|---|---|
| `index.css`, `tailwind.config.ts` | tokens novos, keyframes de saída, `:active` do card | tokens | seção 3 | A |
| `lib/motion.tsx` | primitivas da seção 4 | — | — | A |
| `components/layout/AppLayout.tsx` | entrada de rota em volta do `<Outlet/>` | `RouteTransition` (key = pathname) | 220 ms `ease-saida`, y 6 | A |
| `components/ui/dialog.tsx` | overlay fade in/out; caixa opacity + scale 0,98↔1 | CSS Radix `data-[state]` | entra 220 `ease-saida`, sai 160 `ease-recolhe` | A |
| `components/ui/sheet.tsx` (e `pipeline/PipelineSheet`) | slide de entrada **e de saída** (hoje não há saída) | CSS `slide-out-*` | entra 300 `ease-saida`, sai 220 `ease-recolhe` | A |
| `components/ui/dropdown-menu.tsx`, `tooltip.tsx` | scale 0,97 a partir de `--radix-*-transform-origin` + opacidade; saída | CSS | entra 160, sai 100 | B |
| `components/ui/button.tsx` | press | CSS `active:scale` | 160 `ease-saida` | A |
| `components/ui/tabs.tsx` (usado em Collect, CreativeDetail, Creatives, Modelable) | indicador líquido deslizando; conteúdo entra junto (P12) | `useTabIndicator` + `FadeIn y=4` no `TabsContent` | molas `indicador`/`indicadorAtraso`; conteúdo 220 | A |
| `pages/Creatives.tsx`, `Products.tsx`, `Recommended.tsx`, `Stores.tsx`, `Competitors.tsx`, `Collections.tsx`, `CollectionDetail.tsx`, `Modelable.tsx`, `PageDetail.tsx`, `CompetitorDetail.tsx` | grade montando em cascata (`grid-card-assemble`) na 1ª carga e por página; esqueleto → cards em crossfade | `Stagger` (já existe e não é usado), `SkeletonSwap` | 220 por item, total ≤ 0,5 s | A |
| `components/creative/CreativeCard.tsx`, `CompactCreativeCard.tsx`, `product/ProductCardView.tsx`, `opportunity/RecommendedCard.tsx` | press no card; thumb chega por opacidade ao carregar; selo e status de download trocam | `.cartao-elevavel:active`, `SwapText`, `Shimmer` (vídeo baixando) | 160 / 220 | B (depois do subagente de miniaturas) |
| `components/creative/BatchBar.tsx` | barra de lote entra de baixo ao selecionar e sai ao limpar; o contador troca | `AnimatePresence` + `m.div` y 16, `SwapText` | entra 300, sai 220 | A |
| `components/creative/CollectionPicker.tsx`, `settings/AiKeyForm.tsx`, `settings/*Section.tsx` | "salvo" / "adicionado" como recibo | `CheckPop` | mola `pop` | B |
| `components/common/JobButton.tsx` | rodando: varredura + rótulo de estado; terminou: check | `Shimmer`, `SwapText`, `CheckPop` | 1,6 s linear só com job | A |
| `components/feedback/AnaliseEmAndamento.tsx` | já está no padrão; trocar o trecho local por `SwapText`/`CheckPop` e acrescentar `Shimmer` na barra | refatorar | igual ao atual | C |
| `components/feedback/FilterPending.tsx` | já está bom; só usar `ease-troca` no esmaecer | CSS | 220 | C |
| `pages/Today.tsx` (+ `layout/OverviewIntro.tsx`) | números do dia contam (herói); blocos revelam ao rolar; alertas em stagger | `AnimatedNumber`, `Reveal`, `Stagger` | número ~0,9 s mola; blocos 220 | A |
| `components/creative/ReachCard.tsx`, `opportunity/CampaignResults.tsx`, `opportunity/ResumoExecutivo.tsx`, `opportunity/Veredito.tsx` | número herói conta; o resto entra em sequência (camadas: número → gráfico → métricas) | `AnimatedNumber`, `Reveal`, `staggerDelay` | 0,9 s / 220 | B |
| `components/charts/ProductDailyChart.tsx`, `SeriesChart.tsx` | gráfico só anima quando entra na tela; desliga a animação própria do recharts quando houver reduced-motion | `Reveal` + `isAnimationActive={!reduced}` | 420–600 ms | B |
| `components/product/Thermometer.tsx`, `FunnelPanel.tsx`, `collect/YieldBar.tsx`, `creative/ScoreBreakdown.tsx`, `creative/ScoreBar.tsx` | barras crescem em `scaleX`, com stagger de 0,06 s entre barras | `ScoreBar` do motion ou `m.div scaleX` | 420–500 `ease-saida` | B |
| `pages/ProductDetail.tsx`, `pages/CreativeDetail.tsx` | seções do dossiê revelam; o painel de IA usa o teatro; expandir com `Collapse` | `Reveal`, `AnaliseEmAndamento`, `Collapse` | 220 / 420↔260 | B |
| `components/layout/HealthIndicator.tsx`, `Topbar.tsx` | ponto "ao vivo" só se houver coleta ou job rodando; o texto de saúde troca | `LivePing`, `SwapText` | 1,6 s | B |
| `pages/Pipeline.tsx`, `pipeline/PipelineSheet.tsx`, `collect/RunsTab.tsx`, `collect/HealthTab.tsx` | linha "rodando" com varredura; o status troca; item concluído com check | `Shimmer`, `SwapText`, `CheckPop` | — | B |
| `collect/KeywordsTab.tsx`, `pages/CollectionDetail.tsx` | remover item: some com scale 0,98 | `PresenceItem` | 160 `ease-recolhe` | C |
| `components/layout/Sidebar.tsx` (+ `.mobile-navigation`) | fundo do item ativo deslizando entre itens | variante vertical do `useTabIndicator` | molas `indicador` | C (opcional) |
| `components/common/EmptyState.tsx`, `ErrorState.tsx`, `ResultState.tsx` | entrada única e contida (P21): ícone e texto com 60 ms de defasagem | `FadeIn` | 220 | C |
| `pages/NotFound.tsx` | o mesmo do `EmptyState` | `FadeIn` | 220 | C |

## 7. Ordem de implementação

**Lote 1: base (pouco risco, não toca nos cartões).**
- Arquivos: `index.css`, `tailwind.config.ts`, `lib/motion.tsx` (`MOLA`, `EASE_RECOLHE`, `EASE_TROCA`, `DURACAO.recolhe/numero`, `RouteTransition`, `Reveal`, `SwapText`, `SkeletonSwap`, `CheckPop`, `Shimmer`, `LivePing`, `useTabIndicator`, `PresenceItem`), `components/ui/{dialog,sheet,dropdown-menu,tooltip,button,tabs}.tsx` e `components/layout/AppLayout.tsx`.
- Aceite:
  - `npx tsc -p tsconfig.app.json --noEmit` termina com exit 0;
  - no DevTools (painel Animations a 10%), o dialog e o sheet saem com curva *in*;
  - trocar filtro não reanima a página;
  - com reduced-motion emulado, tudo fica só em opacidade e curto.

**Lote 2: listas e cartões (só depois que o subagente de miniaturas terminar `CreativeCard`, `ProductCardView` e as páginas).**
- Arquivos:
  - `pages/{Creatives,Products,Recommended,Stores,Competitors,Collections,CollectionDetail,Modelable,PageDetail,CompetitorDetail}.tsx`;
  - `creative/{CreativeCard,CompactCreativeCard,BatchBar,CollectionPicker}.tsx`;
  - `product/ProductCardView.tsx`, `opportunity/RecommendedCard.tsx`;
  - `common/{JobButton,EmptyState,ErrorState}.tsx`, `collect/KeywordsTab.tsx`.
- Aceite:
  - a grade monta em ≤ 0,5 s e só os 12 primeiros itens animam;
  - nenhuma reanimação com `isPlaceholderData`;
  - o `JobButton` mostra varredura só rodando e o check no fim.

**Lote 3: dados vivos e acabamento.**
- Arquivos:
  - `pages/{Today,ProductDetail,CreativeDetail,Pipeline}.tsx`, `layout/{OverviewIntro,HealthIndicator,Topbar,Sidebar}.tsx`;
  - `creative/{ReachCard,ScoreBreakdown,ScoreBar}.tsx`;
  - `opportunity/{CampaignResults,ResumoExecutivo,Veredito}.tsx`;
  - `charts/{ProductDailyChart,SeriesChart}.tsx`;
  - `product/{Thermometer,FunnelPanel}.tsx`;
  - `collect/{YieldBar,RunsTab,HealthTab}.tsx`, `pipeline/PipelineSheet.tsx`;
  - `settings/*`, `feedback/AnaliseEmAndamento.tsx` (refatorar para as primitivas).
- Aceite:
  - um herói por tela;
  - os números não passam do valor final;
  - os gráficos só animam ao entrar na tela;
  - os loops param quando o job termina;
  - conferência visual em "contact sheet": capturas a 0, 100, 250 e 500 ms de cada tela, como em `colecao-awesome-opus-videos-padroes`.

Ao implementar cada lote, registrar em `wiki/log.md` e atualizar [[t3-ux-base]] com a nova API de `@/lib/motion`.
