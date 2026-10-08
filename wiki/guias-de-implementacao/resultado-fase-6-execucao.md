---
tipo: resultado
status: v1
atualizado: 2026-10-07
tags: [execucao, fase-6, plano-v3, mercados, em-alta, alcance, lojas, filtros, verificacao]
fontes: [plano-v3-paises-em-alta-engajamento-ux, sessao-2026-10-07]
---

# Resultado da Execução da Fase 6 (Plano v3)

Registro da execução do [[plano-v3-paises-em-alta-engajamento-ux]] em **07/10/2026**. O pedido do usuário foi coletar anúncios internacionais como a Adminer, com prioridade para **Estados Unidos e América Latina**, mostrar o que está em alta, mostrar engajamento quando existir, mostrar a página de destino e organizar os filtros. Foco: dropshipping de ofertas agressivas, sem deixar de ter o resto.

Como usar o app: [[app-construido-guia-e-arquitetura]]. Fases anteriores: [[resultado-fases-1-a-5-execucao]]. Ponto de retomada: [[estado-atual]].

---

## 1. Resumo

- **34 das 37 tarefas concluídas.** Blocos A, B, D e E completos; bloco C sem a extensão opcional; bloco F com testes e conferência feitos.
- **Abertas:** C-05 (extensão do Chrome, opcional), F-03 e F-04 (medidas que precisam de 7 dias de coleta).
- **A coleta internacional já está lendo anúncios.** No mesmo dia entraram 2.662 criativos dos Estados Unidos e 1.572 do México.

## 2. O que foi entregue, por bloco

### A. Mercados

- 15 mercados em 5 grupos, definidos em `app/backend/adspy/markets.py`:

| Grupo | Países | Fatia do limite diário | Palavras-chave ligadas |
| :--- | :--- | :--- | :--- |
| Brasil | BR | 40 % (6.000 anúncios) | 6 |
| Estados Unidos | US | 25 % (3.750) | 13 |
| América Latina | MX, CO, CL, PE, AR | 25 % (3.750) | 47 |
| Europa | PT, ES, IT, DE, FR | 7 % (1.050) | nenhuma (nascem desligadas) |
| Outros | CA, GB, AU | 3 % (450) | nenhuma (nascem desligadas) |

- O limite de 15.000 anúncios por dia é dividido por grupo (configuração `collect_market_weights`, em `jobs/scheduler.py`). Um mercado não zera o outro.
- Seletor **Mercado** no topo da tela. Vale para Criativos, Quentes, Hoje e Lojas. Fica guardado no navegador.
- A lista de mercados aparece na tela mesmo sem criativo coletado.
- Página coletada em "todos os países" (`country=ALL`) passa a gravar o país da página, quando conhecido. Sem país conhecido, vale para qualquer mercado.
- Idioma do criativo detectado sem IA paga e disponível como filtro.
- Dados da Europa guardados quando a Meta publica: países-alvo e alcance.
- Quatro receitas prontas: "Dropshipping EUA agressivo", "Drop Latam contra entrega", "Europa com alcance confirmado", "Infoproduto em inglês".

### B. Em alta

- Crescimento medido de verdade entre coletas: variações em 7 dias (`growth_7d_pct`) e em 72 horas (`growth_72h_delta`).
- Ordenação "Maior crescimento" implementada (antes caía na nota).
- Abas rápidas novas em Criativos: **Em alta**, **Ofertas agressivas** e **VSL agressiva**.
- Filtro de gatilhos de urgência no texto: pagamento na entrega, frete grátis, últimas unidades, compre 1 leve 2, 50 % de desconto, garantia, acesso imediato.
- Filtro por categoria da página, que funciona como nicho.
- Painel Hoje respeita o mercado escolhido e ganhou o bloco "Em alta agora".

### C. Engajamento honesto

- Guardado o que a Meta publica: faixa de impressões, tempo no ar, curtidas da página, alcance europeu.
- Mostrado no cartão e no bloco "Alcance (dado da Meta)" do dossiê (`components/creative/ReachCard.tsx`).
- Filtro e ordenação por impressões disponíveis.
- A faixa de impressões pode entrar na nota como quinto sinal. O peso padrão é zero, ou seja, desligado.
- **Curtidas, comentários e compartilhamentos de anúncio não existem na biblioteca da Meta.** O app não estima. Onde não há dado, aparece "sem dado".

### D. Página de venda e lojas

- Botão que abre a página de venda em outra aba, no cartão e no dossiê.
- Filtro "Página de venda": lida, com erro, não lida.
- Botão "Reler páginas com erro" em Coleta, aba Saúde (`POST /api/ops/retry-landings`). O motivo do erro aparece no funil.
- Assinaturas novas de plataforma: VTEX, Wix, CartPanda, Appmax, Vega Checkout, Dropi, ClickFunnels, Systeme.
- Página de catálogo com mais de um preço mostra "vários preços" em vez de um preço errado.
- Tela nova **Lojas vencedoras** (`/lojas`, `GET /api/stores`): ranking de lojas por criativos ativos, com busca, categoria, mínimo de criativos e botão "Acompanhar".

### E. Filtros e grade

- Barra em três níveis: linha principal, gaveta "Mais filtros" por assunto, e etiquetas para cada filtro ligado, com "Limpar filtros".
- Nomes dos formatos em português.
- Abas com contagem (`GET /api/creatives/counts`).
- Cartão novo: crescimento, impressões da Meta, curtidas da página, domínio da página de venda.
- Só aparecem ordenações que o back-end implementa.
- Mercado sem dado mostra aviso próprio, apontando para a Coleta.
- Pacote da interface dividido por tela. O maior arquivo caiu de 1.054 kB para 370 kB.

## 3. Verificação

- **Testes do back-end:** 941 passando, 11 pulados, rodados no contêiner com `COLLECTOR=fixture` e banco de teste próprio. Rodados de novo depois da última mudança.
- **Qualidade:** ruff limpo. Lint da interface com 0 erros e 2 avisos de recarga rápida em `MarketSelect.tsx`. Build ok.
- **No navegador:** abas com contagem, etiquetas de "Ofertas agressivas", troca de aba limpando filtros, gaveta de filtros, Lojas vencedoras, "Uso por mercado", "Páginas de venda", "Em alta agora", bloco de alcance no dossiê. Console sem erros.
- **Sem teste automático da interface.** A conferência das telas foi manual.
- Nenhum e-mail real enviado. Nenhuma chamada paga à IA. Só dados públicos.

## 4. Dados reais no fim do dia 07/10/2026

| Aba | Todos os mercados | Estados Unidos | México |
| :--- | ---: | ---: | ---: |
| Todos (ativos) | 7.062 | 2.662 | 1.572 |
| Campeões | 109 | 1 | 0 |
| Em alta | 11 | 0 | 0 |
| Em ascensão | 20 | 0 | 0 |
| Validados | 299 | 0 | 2 |
| Ofertas agressivas | 9 | 5 | 0 |
| VSL agressiva | 136 | 8 | 1 |
| Acervo | 374 | 1 | 0 |

Leitura dos números:

- Selos e "Em alta" dependem de dias no ar e de mais de uma coleta. Nos mercados novos eles sobem com os dias.
- Lojas vencedoras listava 271 lojas na conferência, antes da entrada dos mercados novos.
- 48 páginas de venda estavam com erro de leitura.

## 5. Pontos de atenção achados no fim

1. **Colômbia, Chile, Peru e Argentina seguem com zero criativos.** A fatia da América Latina foi gasta inteira no México no primeiro dia. Conferir nos próximos dias se os outros países entram. Se não entrarem, dividir a fatia por país dentro do grupo.
2. **A fatia diária foi um pouco ultrapassada.** Estados Unidos leu 4.000 de 3.750 e América Latina leu 4.030 de 3.750. Parece ser a última busca terminando depois do limite. Vale conferir.
3. **Europa e outros estão sem palavra-chave ligada**, por decisão do usuário (ficam para depois).
4. **Bandeiras no Windows.** O Windows mostra as letras do país no lugar da bandeira.
5. **Quebra por idade e gênero da Europa** não aparece na tela; só total e países.

## 6. O que ficou aberto

| Tarefa | O que é | Depende de |
| :--- | :--- | :--- |
| C-05 | Extensão do Chrome para ler curtidas e comentários reais | Decisão do usuário (ver [[extensao-chrome-captura-feed]]) |
| F-03 | Medidas por mercado: anúncios por dia, % de qualificados, quantos entram em "Em alta" | 7 dias de coleta (a partir de 14/10/2026) |
| F-04 | Hipótese H8: em quantos anúncios a Meta publica a faixa de impressões | 7 dias de coleta |

## 7. Conexões na Wiki

- Plano executado: [[plano-v3-paises-em-alta-engajamento-ux]] · plano-mãe: [[plano-de-implementacao]]
- Especificações: [[plano-backend]] · [[plano-frontend]] · [[criativos-campeoes-e-modelagem]]
- App: [[app-construido-guia-e-arquitetura]] · fases anteriores: [[resultado-fases-1-a-5-execucao]]
- Referência: [[como-a-adminer-funciona]] · [[filtros-e-metricas-chave]]
- Retomada: [[estado-atual]] · histórico: [[log]]
