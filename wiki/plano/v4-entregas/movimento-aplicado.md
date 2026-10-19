---
tipo: entrega
data: 2026-10-18
tags: [plano-v4, ux, frontend, movimento, hyperframes, entrega]
---

# Movimento aplicado na interface (lotes 1 a 3)

Esta página registra a entrega da especificação [[movimento-hyperframes]], que faz parte de [[plano-v4-inteligencia-de-oportunidades]]. A API base vem de [[t3-ux-base]].

O trabalho ficou todo em `app/frontend`. O backend não foi tocado e não houve commit.

Stack usada:
- `motion` 13.5.1 com `LazyMotion` strict e `domAnimation`;
- só `m.*`, sem `layout` nem `layoutId`;
- o resto em CSS, com os tokens do `index.css` e do `tailwind.config.ts`.

## 1. Primitivas (`src/lib/motion.tsx`)

| Primitiva | O que faz | Nota |
|---|---|---|
| `MOLA` | molas `numero`, `indicador`, `indicadorAtraso` e `pop`, todas com ζ ≥ 0,8 | sem bounce |
| `EASE_RECOLHE`, `EASE_TROCA`, `DURACAO.recolhe/numero` | curvas e durações novas da §3 | espelhadas em CSS (`--ease-recolhe`, `--ease-troca`) e no Tailwind (`ease-recolhe`, `ease-troca`) |
| `RouteTransition` | entrada curta da rota em opacidade e y | usada no `AppLayout` |
| `Reveal({as, y, amount, delay})` | entra uma vez ao aparecer na tela | `useInView` com once, amount `'some'` e margin -8% |
| `SwapText({value})` | troca de rótulo ou número com crossfade curto | o leitor de tela lê só o valor atual |
| `SkeletonSwap({loading, skeleton, children})` | crossfade do esqueleto para o conteúdo | `children` é uma função; o esqueleto só aparece no primeiro carregamento |
| `CheckPop({show, size, label})` | check de "feito" com a mola `pop` | — |
| `useRecibo(ms=1600)` | devolve `{ativo, disparar, limpar}` para o check de "salvo" | **novo, fora da spec** |
| `Shimmer({active})` | varredura de brilho só enquanto há trabalho real | brilho ≤ 0,45; o pai precisa de `relative overflow-hidden` |
| `LivePing({active, tone, colorClassName})` | ponto "ao vivo" que pulsa só quando está ativo | `colorClassName` substitui o `tone` |
| `useTabIndicator` / `TabIndicator` | indicador de aba deslizante, com duas molas e clip-path | mede com ResizeObserver e MutationObserver |
| `PresenceItem({as})` | saída com scale 0,98 dentro de um `AnimatePresence` | aceita `tr` |
| `Stagger` (ampliado) | cascata de `min(0.06, 0.5/N)`; só os 12 primeiros animam e só na primeira leva | novos `itemClassName` e `removivel`; ignora filhos nulos |
| `GrowBar({value, delay})` | barra que cresce com `scaleX` ao entrar na tela | **novo, fora da spec** |
| `useChartReveal()` + `ANIMACAO_DO_GRAFICO` | o gráfico monta e anima só quando fica visível (600 ms, ease-out) | **novo, fora da spec** |

O `prefers-reduced-motion` é respeitado de duas formas:
- no JS, o `useReducedMotion` deixa só opacidade e durações curtas;
- no CSS, `--escala-press: 1`, `--zoom-de: 1` e `--desloc-entrada` reduzido.

Os indicadores de progresso real continuam visíveis nos dois casos.

## 2. Telas por lote

### Lote 1: base

Arquivos:
- `index.css` e `tailwind.config.ts`, com os tokens, a classe `entrada-aba`, `--escala-press` e `--zoom-de`;
- `lib/motion.tsx`;
- `ui/{dialog,sheet,dropdown-menu,tooltip,button,tabs}.tsx`;
- `layout/AppLayout.tsx`.

O que mudou:
- **Overlays.** Dialog, sheet, menu e tooltip entram com `ease-saida` e saem com `ease-recolhe` em cerca de 75% do tempo. O zoom é feito por `scale` com `--zoom-de`, para não brigar com o translate do Radix.
- **Botão.** Tem press curto via `--escala-press`.
- **Abas.** O indicador desliza entre as abas, e o conteúdo entra com a classe `entrada-aba`.
- **Rotas.** A troca de rota usa `RouteTransition`.

### Lote 2: listas e cartões

Páginas:
- Creatives, Products, Recommended e Modelable usam `SkeletonSwap` e uma grade `Stagger` com `key` de página.
- Competitors e Collections usam `SkeletonSwap` e `Stagger`.
- Stores usa só `SkeletonSwap`, porque é tabela.
- CollectionDetail, CompetitorDetail e PageDetail usam `Stagger`, e a PageDetail também usa `Reveal`.
- Trocar filtro não reanima a grade, porque o `isPlaceholderData` continua no `FilterPending`.

Cartões:
- `CreativeCard`, `ProductCardView` e `RecommendedCard` usam `cartao-elevavel`, com press quando o cartão é link.
- `CreativeCard` também tem `Shimmer` e `SwapText` enquanto há tarefa rodando.
- `CompactCreativeCard` ganhou press.

Componentes:
- `BatchBar`: entrada e saída com `m.div`, mais `Shimmer` e `SwapText`.
- `CollectionPicker`: `CheckPop`.
- `JobButton`: `Shimmer` só quando está ocupado, `SwapText` no rótulo e `CheckPop` ao terminar sem erro.
- `EmptyState` e `ErrorState`: `FadeIn` contido, com o texto 60 ms depois do ícone.
- `KeywordsTab`: as linhas usam `PresenceItem` em `tr`.

### Lote 3: dados vivos e acabamento

- **Gráficos.** `SeriesChart` e `ProductDailyChart` usam `useChartReveal`: o recharts só monta quando o gráfico fica visível e anima uma vez.
- **Barras com `GrowBar`.** `ReachCard`, `ScoreBreakdown`, `creative/ScoreBar`, `Thermometer`, `YieldBar`, a barra da `HealthTab` e a barra de gasto do `AiStatusCard`.
- **Hoje e topo.**
  - `Today`: `AnimatedNumber` na faixa do dia, `Stagger` nos avisos e `Reveal` nas seções.
  - `OverviewIntro`: `SwapText` no contador.
  - `HealthIndicator`, que fica no Topbar: `LivePing`, ativo enquanto `pending_jobs > 0`, e `SwapText` no texto.
- **Coleta.**
  - `RunsTab`: `Shimmer` e `SwapText` no selo da coleta que está rodando.
  - `HealthTab`: `Shimmer` nas filas com pendentes e `SwapText` nas contagens.
- **Esteira.**
  - `Pipeline`: `SkeletonSwap` e `SwapText` na contagem das colunas.
  - `PipelineSheet`: `CheckPop` "Anotação salva", com `useRecibo`.
- **Configurações.**
  - `AiKeyForm`: `CheckPop` ao salvar o modelo e o endereço.
  - `AiStatusCard`: `CheckPop` ao salvar o teto, e `GrowBar` na barra de gasto.
- **Feedback.**
  - `AnaliseEmAndamento` foi refeito sobre as primitivas: `SwapText` na frase, `CheckPop` nas etapas e `Shimmer` na barra.
  - `FilterPending` passou a usar `ease-troca`.
- **Oportunidade.**
  - `Veredito`: `SwapText` no selo e `AnimatedNumber` na confiança.
  - `ResumoExecutivo`: `AnimatedNumber` em preço e CPA.
  - `BlocoIa`: o resultado entra com `FadeIn`, usando `key` = id.
  - `CampaignResults`: as métricas usam `Reveal` com `staggerDelay` e `AnimatedNumber`; a lista usa `Stagger` com `removivel`; o carregamento usa `SkeletonSwap`.
- **Dossiês.**
  - `ProductDetail`: as seções viram `Reveal as="section"`, os números usam `AnimatedNumber` e a grade de criativos usa `Stagger`.
  - `CreativeDetail`: `Reveal` no gráfico, no alcance e na lista de anúncios da aba Evidência.

## 3. Desvios da spec e o porquê

1. **Abas.** O `TabsContent` usa a classe CSS `entrada-aba` em vez de `FadeIn`. Assim o conteúdo inativo, que o Radix desmonta, não precisa de `AnimatePresence`.
2. **`PresenceItem` sem `itemKey`.** A key fica no próprio elemento. O `Reveal` usa amount `'some'` com margin -8%, para não falhar em seções altas.
3. **Press.** Só vale em cartão que é link. Cartão com vários botões dentro não encolhe inteiro.
4. **Tabelas sem cascata.** Stores e as outras tabelas ficaram sem `Stagger`, pela regra 3 da spec. Só as linhas da KeywordsTab ganharam saída, com `PresenceItem` em `tr`.
5. **Retorno antecipado.** Páginas que já saem cedo com o esqueleto ficaram como estavam, sem `SkeletonSwap`.
6. **Filtro em página > 1.** Trocar o filtro volta para a página 1, e isso troca a `key` do `Stagger`, então a grade reanima uma vez. Na página 1 não reanima.
7. **`CreativeThumb` sem fade.** Ficou como estava, para não mexer em `useEnsureThumbs` e `CreativeThumb`.
8. **`JobButton`.** Mostra o check quando o `busy` de fora termina, a menos que `failed` venha marcado. Quem não passa `failed` vê o check mesmo se a tarefa falhou lá fora.
9. **`GrowBar`.** É uma primitiva nova, que a spec não listava. O `scaleX` deforma um pouco o raio da ponta durante o crescimento, o que é aceitável em barras de 4 a 8 px.
10. **Gráficos.**
    - O recharts anima a linha com `stroke-dasharray`. É a única exceção à regra "só transform e opacity", porque fica dentro do SVG da biblioteca.
    - O gráfico só monta quando fica visível, o que também alivia o primeiro paint.
11. **Chunk `motion`.** O Rollup fundiu o chunk `motion` no chunk `EmptyState`. Os dois são carregados juntos de qualquer forma.
12. **`FunnelPanel`.** Não recebeu nada próprio, porque o movimento dele já vem do `JobButton`.
13. **Texto expandível do `CreativeDetail`.** Ficou sem `Collapse`, porque o `line-clamp` não anima de 0 até `auto`.
14. **Aba Evidência.** Os blocos de cima não ganharam `Reveal`, para não animar duas vezes junto com `entrada-aba`.
15. **Sidebar e NotFound.**
    - A Sidebar ficou sem indicador vertical; era opcional.
    - A NotFound já é coberta pelo `EmptyState`.
16. **Configurações.**
    - "Salvar chave" ficou sem `CheckPop`, porque o campo some depois de salvar e o toast basta.
    - MyProducts e Signatures ficaram só com o toast.
17. **Pipeline.** Não existe linha "rodando". A tela recebeu `SkeletonSwap` e `SwapText` na contagem.
18. **Ponto ao vivo do topo.** Usa `pending_jobs > 0` como sinal de "trabalhando".
19. **react-refresh.** Os 3 avisos novos vêm de `motion.tsx` exportar coisas que não são componentes (`ANIMACAO_DO_GRAFICO`, `useChartReveal`, `useRecibo`). Mantive tudo junto para a API ficar num lugar só.

Outras decisões:
- **Finais de linha.** Os arquivos tocados que são LF no índice foram salvos em LF, para o diff não pegar o arquivo inteiro. `CompetitorCreatives`, `CreativePlayer` e `LandingSummary` já estavam em CRLF e ficaram assim.
- **Regras de hooks.** O eslint (react-hooks v7) proíbe setState dentro de efeito e ler ref durante o render. O `JobButton` e o `useRecibo` ajustam o estado no próprio render, e os retornos dos hooks são desestruturados.

## 4. Checagens

Rodadas em `app/frontend` ao fim de cada lote. Resultado final, depois do lote 3:

| Checagem | Resultado |
|---|---|
| `npx tsc -p tsconfig.app.json --noEmit` | exit 0 |
| `npx eslint src` | 0 erros e 16 avisos: os de react-refresh e de dependências de hooks que já existiam, mais os 3 novos do item 19 |
| `npm run build` | ok em 2,23 s, saída em `dist` (servido em 127.0.0.1:8000) |

A conferência visual em contact sheet (0, 100, 250 e 500 ms) e no painel Animations do DevTools ainda não foi feita. Fica para o usuário com o app aberto.

## 5. Bundle (gzip, números do Vite)

| Chunk | Antes | Depois do lote 3 |
|---|---|---|
| `index` (JS) | 291,41 kB / **79,53** | 293,43 kB / **80,22** |
| `motion` + `EmptyState` | 85,10 / 29,89 + 84,63 / 28,96 = **58,85** | fundidos: 178,69 / **61,29** |
| `ErrorState` | 201,45 / 64,51 | 201,59 / 64,60 |
| `SeriesChart` | 369,78 / 107,07 | 369,85 / 107,11 |
| `CreativeDetail` | 97,92 / 27,94 | 98,09 / 27,97 |
| `ProductDetail` | 67,45 / 20,12 | 68,10 / 20,34 |
| `useEnsureThumbs` | 61,28 / 21,95 | 61,39 / 22,00 |
| CSS | 66,61 / **14,34** | 70,70 / **15,24** |
| **Soma do JS** | **501,66 kB** | **505,59 kB** (+3,93 kB, +0,8%) |

O peso extra vem quase todo das primitivas novas e do CSS das animações. Não entrou nenhuma dependência nova, e o `domAnimation` continua sendo o único pacote de recursos do `motion`.
