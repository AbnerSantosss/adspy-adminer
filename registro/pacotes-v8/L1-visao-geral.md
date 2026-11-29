# Pacote L1 — Visão geral (tela "Hoje")

Leia antes: `registro/pacotes-v8/L0-layout-comum.md`.

## Arquivo de saída (só este)
- `app/frontend/src/pages/Today.tsx` (753 linhas)

## O que fazer
A tela tem: passo a passo, avisos, resumo da coleta, faixa do dia, trilhos de criativos (`Trilho`, com setas), blocos compactos lado a lado (`BlocoCompacto`: "Campeões novos", "Em ascensão", "Produtos esquentando" etc.), atalhos e "Sem novidades agora". Hoje tudo é título solto + cartões sobre o fundo.

- `Trilho` e `BlocoCompacto` passam a renderizar `Secao` (título, descrição, ícone, contagem e as setas ou ação em `acao`). O tom vem do sentido do bloco, escolhido por bloco: campeões → `positivo`; em ascensão e esquentando → `quente`; o primeiro trilho (o principal) → `destaque`; os demais → `faixa`. Se o tipo `BlocoDoPainel` não tiver campo para isso, acrescente um campo opcional `tom` no tipo local e preencha onde os blocos são definidos.
- Blocos compactos que dividem a linha: cada um é uma `Secao compacta`, de tom diferente do vizinho.
- Avisos → `tom="aviso"`; resumo da coleta e atalhos → `faixa` ou `filtros` conforme o caso; "Sem novidades agora" → `filtros` compacta.
- Envolva a pilha principal em `pilha-de-secoes` (ajuste os `space-y-*` e margens antigos para não dobrar o espaço).
- Esqueleto de carregamento da tela (perto do fim do arquivo): mesmas caixas de seção, para a tela não pular.
