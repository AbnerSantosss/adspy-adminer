---
tipo: entrega
data: 2026-10-18
tags: [plano-v4, ux, frontend, entrega]
---

# T3 — UX base (entregue em 18/10/2026)

Parte de [[plano-v4-inteligencia-de-oportunidades]]. Baseado em [[auditoria-ux]]. Validação: `npx tsc -p tsconfig.app.json --noEmit` exit 0 (o projeto não tem testes de frontend).

## Arquivos
- Novos: `src/lib/motion.tsx`, `src/lib/jobLabels.ts`, `src/components/common/ResultState.tsx`, `src/components/feedback/FilterPending.tsx`, `src/components/feedback/AnaliseEmAndamento.tsx`.
- Alterados: `package.json`/lock (`motion@^13.5.1`), `main.tsx` (MotionProvider, fonte só latin via @font-face), `index.css`, `tailwind.config.ts`, `common/Skeleton|ErrorState|EmptyState|JobButton.tsx`, `ui/table.tsx`, `creative/BadgeSelo.tsx` (exporta `SELO_ICONES`), `creative/CreativeCard.tsx`, `product/ProductCardView.tsx` (emoji → ícone Phosphor), `kind` em JobButtons (AnatomyTab, TranscriptTab, LandingSummary, FunnelPanel, PageControls, KeywordsTab), `FilterPending` em Products, Creatives, Modelable, Stores.

## Tokens
- Pares de estado: `text-success bg-success-bg` (idem `warning`, `danger`, `info`, `estimado`); bordas `border-danger/30`. Contraste ≥ 5,5:1.
- `bg-elevado`, `shadow-elevado`; movimento `duration-rapida` 160, `duration-estado` 220, `duration-layout` 420, `ease-saida`; CSS `var(--dur-*)`, `var(--ease-saida)`.
- `text-corpo` (13 px); `tabular-nums` automático em table/dd/time/meter/progressbar.
- Classes: `cartao-elevavel`, `esqueleto`, `barra-indeterminada`, `pulso-suave`, `entrada`.
- Reduced-motion: durações 80/120/160, só opacidade, indicadores continuam visíveis.

## Componentes (API para as telas)
- `@/lib/motion` — usar `m.div` (LazyMotion strict, nunca `motion.div`). `FadeIn({as?, delay?, y?=10})`, `Stagger({as?, itemAs?, max?=12, y?})` (filhos com `key`), `AnimatedNumber({value, format?, from?=0})`, `ScoreBar({value, max?=100, label, faixa?: alta|media|baixa|estimada, limites?={alta:70,media:50}, size?: sm|md, delay?})` (≠ `components/creative/ScoreBar`), `faixaDaNota`, `Collapse({open})`, `AnimatePresence`, `useReducedMotion`, `useDuracoes`, `DURACAO`, `EASE_SAIDA`, `staggerDelay`.
- `ErrorState` — compatível com o antigo (`message`, `onRetry`); novos `kind?: api|ia|rede|parcial|insuficiente`, `error?`, `title?`, `detail?`, `iaReason?: chave|saldo|teto|desligada|outro`, `missing?: string[]`, `action?`, `compact?`. `kind="ia"` deduz o motivo (401 chave, 402 saldo, teto, desligada) e mostra "Abrir Configurações" → `/config?secao=ia`. Exporta `motivoDoErroIa(texto, status)`.
- `EmptyState` — `title, description, icon, action` + `steps?: ReactNode[]`, `hint?`, `compact?`.
- `ResultState` — `{tone?: parcial|estimado|insuficiente|info, title, description?, missing?, onRetry?, action?}` aviso em linha.
- `SkeletonBlock` — `{variant: card|video|produto|grafico|relatorio|analise|linha-tabela, count?, columns?, label?}` (irmãos; pôr dentro da grade).
- `AnaliseEmAndamento` — `{steps: {key,label,frases?}[], current?, state: fila|rodando|ok|erro, title?, doneText?, errorText?, queuedText?}`.
- `FilterPending({pending, label?, children})`, `FilterPendingBar({pending, label?})`.
- `jobLabels` — `ROTULOS_DE_TAREFA` (23 tipos, inclui `classify_categories`, `score_opportunities`, `ai_task`), `rotuloDaTarefa(kind, fila|rodando|ok|erro)`, `nomeDaTarefa(kind)`.
- `JobButton` — novos `kind?`, `phase?`.

## Pendente para T4
`kind="enrich_landing"`/`"render_landing"` nos botões do ProductDetail (l.166/169); usar `ErrorState kind="ia"`, `AnaliseEmAndamento` e `ResultState` nas telas de detalhe; emoji no `<option>` de `FilterBar.tsx:458` ficou (select nativo).

## Movimento (acréscimo de 18/10/2026)
API de `@/lib/motion` acrescentada pela entrega [[movimento-aplicado]] (spec em [[movimento-hyperframes]]):
- Tokens: `MOLA` (`numero`, `indicador`, `indicadorAtraso`, `pop`; ζ ≥ 0,8), `EASE_RECOLHE`, `EASE_TROCA`, `DURACAO.recolhe/numero`; CSS `--ease-recolhe`, `--ease-troca`, `--escala-press`, `--zoom-de`; Tailwind `ease-recolhe`, `ease-troca`; classe `entrada-aba`.
- Entrada: `RouteTransition`, `Reveal({as?, y?, amount?, delay?})` (uma vez ao entrar na tela), `Stagger` agora com `itemClassName?` e `removivel?` (só os 12 primeiros, só a 1ª leva; `key` troca por página).
- Estado: `SwapText({value})`, `SkeletonSwap({loading, skeleton, children: () => ReactNode})`, `CheckPop({show, size?, label?})` + `useRecibo(ms?)` → `{ativo, disparar, limpar}`, `Shimmer({active})` (pai `relative overflow-hidden`), `LivePing({active, tone?, colorClassName?})`.
- Dados: `GrowBar({value 0–1, delay?})` (pai `overflow-hidden`), `useChartReveal()` → `{ref, visto, animar}` + `ANIMACAO_DO_GRAFICO` para o recharts.
- Estrutura: `useTabIndicator`/`TabIndicator` (já no `ui/tabs`), `PresenceItem({as?})` dentro de `AnimatePresence`.
