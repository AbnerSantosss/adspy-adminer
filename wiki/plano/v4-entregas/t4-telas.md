---
tipo: entrega
data: 2026-10-18
tags: [plano-v4, frontend, telas, entrega]
---

# T4 — Telas (entregue em 18/10/2026)

Parte de [[plano-v4-inteligencia-de-oportunidades]]. Usa [[t3-ux-base]], [[t1-oportunidade]] e [[t2-ia]]. `tsc` e `eslint` limpos; `npm run build` ok, bundle principal 290,5 kB (79,2 kB gzip). Backend intocado.

## Arquivos (em `app/frontend/src/`)
- Novos: `components/opportunity/` (`BlocoIa`, `OpportunityScore` + `EvidenciaTag`/`RiscoTag`, `Veredito` + `VereditoSelo`, `ResumoExecutivo`, `PrecificacaoPanel`, `CampaignResults`, `TraduzirAdaptar`, `RecommendedCard`, `OportunidadeDoProduto`, `CategorySelect`, `OpportunityChip`), `pages/Recommended.tsx`, `lib/recommended.ts`, `lib/categories.ts`, `lib/aiTaskState.ts`, `hooks/useOpportunity.ts`.
- Alterados: `App.tsx` (rota `recomendados`), `Sidebar.tsx` (item "Recomendados" abaixo de "Produtos quentes"), `ProductDetail.tsx`, `CreativeDetail.tsx`, `lib/types.ts`, `lib/api.ts`, `lib/products.ts`, `lib/filters.ts`, `ProductFilterBar.tsx`, `FilterBar.tsx`, `CreativeCard.tsx`, `ProductCardView.tsx`.

## Telas
- **Recomendados** (`/recomendados`): busca, país, categoria (prioritárias em grupo próprio), nota mínima, ordenação, atalhos dos 3 nichos prioritários; "Mais filtros" em painel lateral (evidência sinal × comprovada, risco, adequação BR, saturação, preço R$, CPA máximo, só com preço, favoritos, mostrar ruído). Topo com total e contagem por veredito. Cartão com nota, confiança, veredito, preço R$ (estimado marcado), CPA máximo, evidência, risco e até 2 motivos.
- **Produto**: card Oportunidade (nota animada, fatores com subiu/baixou e "estimado", veredito por regra + IA, resumo por regra + IA); Precificação depois de "Semelhante no Brasil" (custos editáveis, gravar, simular sem gravar, voltar ao padrão, 3 cenários); Resultados de campanha (criar/editar/excluir, métricas, previsto × real).
- **Criativo**: "Traduzir e adaptar para o Brasil" no painel de ações, abre janela com progresso e resultado.
- **Produtos e Criativos**: categoria e nota nos cartões, filtros novos, sem emoji.

## Estados
Esqueleto com forma do cartão, FilterPending, erro com saída, vazio que ensina (nota sobe com dias de coleta; atalho "ver a partir de 40"), aviso quando nada passa de 70; IA na fila/rodando/falhou (`ErrorState kind="ia"` + link `/config?secao=ia`)/desligada/dados mudaram.

## Desvios
1. Contagem por veredito vem de uma segunda consulta com os 100 de maior nota (não há rota de contagem).
2. Traduzir e adaptar em janela.
3. Categorias fixas em `lib/categories.ts`, espelhando `adspy.taxonomy`.
4. Corpo das partes novas em 14 px.
