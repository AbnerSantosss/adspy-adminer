---
tipo: entrega
data: 2026-10-23
tags: [plano-v5, nichos-sensiveis, frontend, telas, entrega]
---

# N5b: telas dos nichos sensíveis (entregue em 23/10/2026)

Esta entrega faz parte do [[plano-v5-nichos-sensiveis]]. Ela usa as rotas do [[contrato-api]], o
léxico do [[dicionario-nichos-sensiveis]], a classificação do [[entrega-N3]] e a mineração do
[[entrega-N4]], e segue o padrão visual do [[t3-ux-base]].

**Resultado**

- `npx tsc --noEmit -p tsconfig.app.json` terminou sem erro.
- `npm run lint` deu **0 erros**. Os 16 avisos que aparecem são os mesmos que já existiam na base:
  `react-refresh/only-export-components` em `ErrorState.tsx`, `BadgeSelo.tsx` e `lib/motion.tsx`.
  Nenhum aviso vem do código novo.
- `npm run build` passou, e o `dist` novo já é o que o servidor entrega em http://127.0.0.1:8000.
- Nenhum contêiner foi reiniciado e não houve commit. Também não mexi em `app/backend/` nem no
  contrato.

**Situação ao vivo:** a página `/sensiveis` abre (200), mas as rotas `/api/sensitive/*` e
`/api/lexicon/*` ainda respondem 404, porque o backend em execução ainda não carregou o código do
N5a. Enquanto isso, cada visão mostra a mensagem "O servidor ainda não tem …". Quando o backend
for reiniciado com as rotas novas, as telas passam a mostrar os dados sem precisar mudar nada.

## Onde fica

- Item **Nichos sensíveis** no menu lateral, com o ícone de kit de primeiros socorros, logo
  depois de Recomendados.
- Rota `/sensiveis`. O título aparece no Topbar.
- A tela tem sete visões em abas: Criativos, Ofertas, Anunciantes, Ângulos, Lá fora × Brasil,
  Cobertura e Dicionário.
- A visão, os filtros comuns, a ordem e a página ficam no endereço. Assim dá para guardar o link
  e voltar ao mesmo ponto.

## Arquivos

### Novos (`app/frontend/src/`)

| Arquivo | O que faz |
|---|---|
| `pages/Sensitive.tsx` | Página com as abas. Os filtros ficam no endereço e a página volta para 1 quando um filtro muda. Ao trocar de visão, a ordem volta para a padrão. No `xl`, os filtros ficam num painel lateral fixo; abaixo disso, ficam numa gaveta (Sheet) aberta pelo botão "Filtros", que mostra quantos filtros estão ligados. |
| `lib/sensitive.ts` | Funções de apoio sem React. Lê e grava os filtros no endereço e monta os parâmetros da API. Guarda os rótulos em pt-BR de nichos, subnichos, formatos, ganchos, ofertas, público, funis e riscos, os motivos do "não modelar", os termos que bateram, `chavesDaDimensao`, `TOM_STATUS`, `vistaDoBloco` e `vistaDoTeste`. |
| `hooks/useSensitive.ts` | React Query para criativos, facetas, ofertas, anunciantes, ângulos, gaps, cobertura, correção (feedback) e roteiro em conformidade. |
| `hooks/useLexicon.ts` | React Query para a árvore, os termos (criar, editar e apagar), as sugestões (aceitar e recusar), o teste de texto e o "Reclassificar tudo". |
| `components/sensitive/SensitiveBits.tsx` | Peças pequenas: selo do nicho, certeza, bandeiras de risco, selo de disfarce e selo "não modelar". |
| `components/sensitive/Comuns.tsx` | Etiqueta, paginação, estado vazio e `ErroDaVisao`. Este último transforma o 404 em "O servidor ainda não tem X". |
| `components/sensitive/FiltrosSensiveis.tsx` | `FiltrosDoTopo` (abas de nicho, mercado, país, busca e ordem) e `PainelDeFiltros` (facetas com contagem e chaves liga/desliga). |
| `components/sensitive/RodapeSensivel.tsx` | Rodapé sensível do cartão do criativo e `CorrecaoSensivel`, com os botões Certo, Nicho errado e Não é sensível. |
| `components/sensitive/RoteiroConforme.tsx` | Janela do roteiro em conformidade, `BotaoRoteiroConforme` e `AvisoNaoModelar`. |
| `components/sensitive/CriativosSensiveis.tsx` | Grade de criativos com o rodapé sensível. |
| `components/sensitive/OfertasSensiveis.tsx` | Ofertas agrupadas por produto ou página de venda. |
| `components/sensitive/AnunciantesSensiveis.tsx` | Anunciantes, com o acompanhamento e a próxima coleta. |
| `components/sensitive/AngulosSensiveis.tsx` | Ranking de ângulos (truque, produto, remédio, ingrediente), com o crescimento em 7 dias. |
| `components/sensitive/LaForaBrasil.tsx` | Gaps entre o exterior e o Brasil: "só lá fora", "chegando", "presente" e "saturado no BR". |
| `components/sensitive/CoberturaSensivel.tsx` | Tabela nicho × país com coletas, anúncios vistos, sensíveis novos e erros. |
| `components/sensitive/BlocoSensivel.tsx` | `DetalhesDaClassificacao` (usado pelo dossiê e pelo teste de texto) e o cartão `BlocoSensivel` do dossiê. |
| `components/sensitive/Dicionario.tsx` | Dicionário com três abas. Termos: filtros, liga/desliga, editar e apagar. Sugestões: aceitar com ajuste ou recusar. Testar texto. No topo, a versão, as contagens e o botão "Reclassificar tudo". |

### Alterados

- `lib/types.ts`: tipos do v5 (bloco sensível, listas, facetas, gaps, cobertura, léxico, `AiBlocked`,
  `hidden` e `blocked` nos resultados de IA). `CreativeDetail` ganhou `sensitive`.
- `lib/api.ts`: `ApiError` passou a guardar `status`, `blocked` e `reasons`. Entraram
  `ehNaoModelar(err)` e as funções das rotas novas.
- `App.tsx`, `components/layout/Sidebar.tsx` e `components/layout/Topbar.tsx`: rota, item de menu
  e título.
- `pages/CreativeDetail.tsx`, que é o dossiê do criativo:
  - o cartão **Nicho sensível** (`BlocoSensivel`) entra como primeiro item da aba Evidência;
  - num criativo "não modelar", o botão **Modelar** vira **Roteiro em conformidade**;
  - "Traduzir e adaptar" e a janela de roteiro recebem os motivos do bloqueio.
- `components/creative/BriefDialog.tsx`: novo campo `naoModelar`. Quando ele vem preenchido, a
  janela mostra o aviso com os motivos e o botão do roteiro em conformidade no lugar do formulário.
- `components/opportunity/TraduzirAdaptar.tsx`: num criativo bloqueado, a janela mostra o
  `AvisoNaoModelar` e não exibe a tradução. O bloqueio pode vir de três lugares: do dossiê, de
  `blocked` em `/api/ai/results` ou do 409 `do_not_model` ao pedir a tradução.
- `hooks/useCreativeAi.ts`: no 409 "não modelar", o roteiro mostra a mensagem da API e recarrega
  o dossiê. Assim a tela troca o botão "Modelar" pelo roteiro em conformidade.
- `components/sensitive/RoteiroConforme.tsx`: no botão principal, o ícone fica na cor do texto e
  continua visível sobre o fundo da cor primária.

## Conferência com o backend do N5a (só leitura)

Comparei os tipos da tela com os schemas em `app/backend/adspy/schemas/` e ajustei três campos
que podem vir `null`:

- `SensitiveAngle.kind`;
- `MatchedTerm.kind` e `MatchedTerm.dimension`, porque os itens sugeridos pela IA vêm sem esses
  campos;
- `DimensionKey.key`.

As telas já tratam o `null` nesses três casos.

O 409 "não modelar" chega com `{detail, blocked: "do_not_model", reasons}`, e o `ApiError` já lê
esse formato. A seção "Mudanças" do contrato continua "(nenhuma ainda)".

## Diferenças em relação ao plano

1. **Próstata** fica na aba "Outros", porque as abas prioritárias são potência, calvície e
   emagrecimento.
2. **Tamanho da página:** 40 por página nas listas e 50 no dicionário.
3. **Roteiro em conformidade:** a saída não mostra o campo `nao_modelar`, só o roteiro e os
   ajustes.
4. **Painel lateral de filtros:** fica fixo só a partir de `xl`. Abaixo disso, os filtros abrem
   numa gaveta.
5. **Lá fora × Brasil** abre mostrando "só lá fora" e "chegando".
6. **Filtros fora do endereço:** os filtros de gaps, os tipos de ângulo e as abas e filtros do
   dicionário ficam guardados só na tela.
7. **Ângulos** aparecem em lista com barra, em vez de tabela, para caber no celular.
8. **Cobertura:** o erro só conta quando aconteceu dentro da janela consultada.
9. **"Ver criativos" de um gap** zera o país e o mercado, para mostrar o conceito em todos os
   lugares.
10. **Dimensão do termo:** depois de criado, o termo não muda de dimensão, porque o PATCH não
    aceita esse campo.
11. **Chave do termo:** fora da dimensão "nicho", a chave é obrigatória no formulário.
12. **Rota 404** vira a mensagem "O servidor ainda não tem X", com o botão "Tentar de novo".
13. **Cartão Nicho sensível no dossiê:** não aparece quando o status é "fora" e ninguém corrigiu
    à mão. Isso evita poluir todo criativo comum. Também evita que "Certo" num criativo "fora"
    pareça marcar o criativo como sensível.
14. **Título da página:** o Topbar mostra "Nichos sensíveis".

## Pendências

- **Conferência visual (N6):** falta ver as telas com dados reais, no tema claro e no escuro e no
  celular. Isso depende de o backend ser reiniciado com as rotas do N5a.
- **Falso negativo:** marcar pelo dossiê que um criativo "fora" é sensível ainda não tem botão,
  porque o cartão não aparece para "fora".
- **Os 16 avisos de lint da base:** não foram zerados. Para zerar, seria preciso tirar hooks e
  constantes de `lib/motion.tsx` (e de mais dois arquivos) e ajustar os imports em muitas telas.
  Não é barato, e o código novo não acrescentou nenhum aviso.
