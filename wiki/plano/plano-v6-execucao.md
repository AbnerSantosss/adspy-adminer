---
tipo: plano
data: 2026-11-22
status: aprovado pelo usuário em 23/11/2026 ("ok sem mercado livre"); em execução a partir da E0
tags: [plano-v6, execucao, brasil, shopee, video-ia, visao, trafego]
---

# Plano v6 — Execução (como e em que ordem)

**Pedido (22/11/2026):** "qual é o plano? o ideal é criar um plano primeiro com base nas análises feitas".

A proposta [[plano-v6-proposta-brasil-shopee-video-ia]] diz **o que** melhorar (P1 a P6). Esta página diz **como e em que ordem**, com base na leitura do código feita em 22/11. Estado em [[estado-atual]].

## 1. Meta

Sair de "anúncio em que o anunciante insiste" para "produto que dá para vender no Brasil", com quatro respostas na tela:

1. O anúncio é campeão? (já existe)
2. Dá para modelar para o Brasil? (parte existe; falta o filtro único)
3. Tem fornecedor na Shopee e sobra margem? (hoje é estimado em 35% do preço)
4. Como faço um vídeo novo, com IA, com o meu produto? (hoje o roteiro termina em "Cenas para gravar")

## 2. O que a leitura do código mostrou

| Achado | Onde | Efeito no plano |
|---|---|---|
| O roteiro modelado é um Markdown com 5 seções fixas, validado e refeito uma vez se faltar seção | `modeling/brief.py` | O kit de vídeo entra como um **modo novo** do mesmo roteiro, sem tela nova |
| A tela de roteiros mostra qualquer Markdown | `BriefsTab.tsx`, `MarkdownLite.tsx` | A seção nova aparece sem mexer na aba |
| O produto do usuário guarda os campos extras em JSON | `models/modeling.py` (`MyProduct.data`) | Foto e descrição visual do produto entram sem mudar tabela |
| A IA só recebe texto. `CAP_VISION` é declarado só por "compatível com OpenAI" e Ollama; DeepSeek e muapi não | `modeling/providers/` | "IA que vê o vídeo" precisa de um fornecedor com visão (decisão 2) |
| Os quadros do vídeo já existem (até 12 por criativo, 480 px) | `media/storyboard.py` | A visão não precisa de processamento novo de vídeo |
| "Comprovada" só acontece com `brazil_match.sold_count` ou `source`; hoje é digitado à mão | `scoring/opportunity.py`, `api/routes/products.py` | A Shopee preenche isso sozinha e a nota passa a ter prova |
| O custo do fornecedor informado já é usado na conta; sem ele, 35% do preço | `pricing/calc.py` (`supplier_cost_brl`) | Basta a Shopee preencher o campo; a conta não muda |
| Os termos de busca no Brasil já são montados por regra | `enrich/brazil_terms.py` | A busca na Shopee reaproveita esses termos |

## 3. Etapas

Uma etapa por vez. Cada uma termina com: testes (`pytest`), `ruff`, `tsc` e build do frontend, conferência na tela real, e registro em [[estado-atual]] e [[log]]. Commit só quando o usuário pedir.

### E0 — Chave de IA: OpenRouter e botão que carrega os modelos · FEITA em 23/11/2026
**Pedido do usuário (23/11/2026):** "quero usar chave de api do muapi ou open router com um botão para add a chave e carregar as opções".

**Como ficou (23/11/2026):**
- Em Configurações → Inteligência artificial, o botão do campo de chave é **"Adicionar chave e carregar modelos"**: confere a chave no fornecedor, grava, liga a IA e traz a lista. Com a chave já gravada, o botão vira **"Carregar modelos"** e depois **"Atualizar lista de modelos"**. Nenhum dos dois gasta saldo.
- A lista aparece no lugar do seletor de modelo, com busca, filtro "Só os que veem imagem", selo "grátis" e preço. Clicar num modelo passa a usá-lo.
- **A muapi tem endereço público que lista os modelos** (`https://api.muapi.ai/api/v1/models`). Carregado no app real com a chave do usuário: **53 modelos de conversa, 50 marcados como "vê imagem"** (GPT, Claude, Gemini, DeepSeek e outros). O preço que a muapi publica aparece só como "ref.", porque a lista não diz a unidade; o custo de verdade de cada uso continua vindo da resposta da chamada.
- **OpenRouter** virou fornecedor próprio (endereço fixo, chave `sk-or-...`), com preço por milhão de tokens e o limite restante da chave. **Não conferido com chave real**: o usuário usa a muapi; os testes usam respostas de exemplo.
- A chave continua só no servidor: mascarada na tela, fora de log e de resposta de rota.
- Arquivos: `providers/catalog.py` e `providers/openrouter.py` (novos), `providers/muapi.py`, `modeling/llm.py`, `schemas/settings.py`, `api/routes/settings.py` (`GET /settings/ai-models`, `POST /settings/ai-models/load`), `tests/test_ai_models.py` (20 testes), `AiModelPicker.tsx` (novo), `AiKeyForm.tsx`, `useSettings.ts`, `lib/types.ts`.
- Verificação: `ruff` limpo, 1691 testes passando (11 pulados, como antes), build do frontend sem erro, lista carregada na tela real.
- **Em aberto:** só 3 dos 53 modelos da muapi declaram aceitar `temperature` e `max_tokens`. Para os outros, o app repete o envio só com o texto quando a muapi recusa (coberto por teste com resposta falsa, **não conferido com chamada real**; um teste real custa menos de R$ 0,01).

**O que foi planejado (texto original):**
- **O que muda para você:** em Configurações → IA, um fluxo só: escolhe o fornecedor (muapi ou OpenRouter), cola a chave e clica em **"Adicionar chave e carregar modelos"**. O app testa a chave, guarda e mostra a lista de modelos do fornecedor para você escolher, com busca, preço e a marca "vê imagem".
- **Hoje:** a OpenRouter só entra pelo fornecedor genérico "Compatível com OpenAI", em que você digita o endereço e o nome do modelo à mão. A lista de modelos de cada fornecedor é fixa no código (`llm.available_models`); nenhum botão busca a lista de verdade.
- **OpenRouter:** vira fornecedor próprio, com endereço fixo. A lista vem de `https://openrouter.ai/api/v1/models`, conferida em 23/11/2026: 476 modelos, 336 aceitam imagem (6 deles gratuitos), cada um com preço e a informação de que aceita imagem. É o que destrava a E2.
- **muapi:** o botão testa a chave e mostra o saldo (isso já existe no teste de conexão). Para texto, o app conhece dois modelos (DeepSeek V4 flash e pro) e nenhum vê imagem. **A conferir no começo da etapa:** se a muapi tem um endereço que lista os modelos; se não tiver, a lista da muapi continua a do código.
- **Cada tarefa com o seu fornecedor:** o app já deixa escolher o fornecedor por tarefa (`ai_routing`). Dá para manter o texto na muapi e mandar só a visão para a OpenRouter.
- **Arquivos:** `providers/openrouter.py` (novo) e `providers/__init__.py`, `modeling/llm.py` (buscar a lista no fornecedor, com cache curto), `api/routes/settings.py` (rota nova que devolve os modelos), `schemas/settings.py`, `AiKeyForm.tsx`, `useAiConfig.ts`, `lib/types.ts`, testes.
- **Segurança:** a chave continua guardada só no servidor, mascarada na tela, fora de log e de resposta de rota.
- **Pronto quando:** com uma chave real da OpenRouter, a lista carrega, um modelo com visão é escolhido e o teste de conexão passa; o custo de cada chamada entra no teto mensal.

### E1 — Kit "Vídeo novo com IA" no roteiro (só prompts) — **feito em 23/11/2026**
- **Onde fica:** detalhe do anúncio → aba Roteiros → "Modelar para o meu produto". No topo do diálogo, a pergunta "Como o vídeo vai ser feito?" com **Vou gravar** (padrão) e **Vou gerar com IA**.
- **O que sai no modo IA:** as mesmas 4 primeiras seções e, no lugar de "Cenas para gravar", o **"Kit de vídeo com IA"**: um item por bloco do campeão, com função do bloco, "Imagem de partida", "Imagem para vídeo", modelo indicado (Kling, Veo ou Seedance), fala e texto na tela. Bloco com mais de 8 segundos vira dois clipes.
- **Nenhum vídeo nem imagem é gerado.** É a mesma chamada de texto do roteiro, com resposta mais longa (custa um pouco mais que o roteiro para gravar).
- **Campos novos em "Meus produtos"** (e no formulário do diálogo): "Como é o produto" e "Link da foto do produto".
  - A descrição vai para a IA; o link **não vai** (a IA de texto não abre foto). Ele fica guardado para a E2 e para você usar no gerador.
  - Sem a descrição, o kit sai com `[preencher: como é o produto]` no lugar da aparência; a IA não inventa. O diálogo avisa antes de gerar.
  - Link que não começa com `http://` ou `https://` bloqueia o Salvar e o Gerar roteiro, com a explicação no campo.
- **Decisões tomadas na implementação** (dá para mudar):
  - os prompts do kit saem em **português**;
  - o mesmo produto pode ter os dois roteiros (gravar e IA) para o mesmo anúncio;
  - se a resposta vier sem "Imagem de partida" ou "Imagem para vídeo" em algum item, ou com menos itens que blocos, a IA é chamada mais uma vez (custo de uma repetição);
  - o roteiro no modo IA ganha o selo "Vídeo com IA" na aba Roteiros e " · vídeo com IA" no título do arquivo exportado.
- **Roteiros antigos continuam iguais:** o prompt do modo gravar é idêntico, byte a byte, ao de antes (três impressões digitais travadas em teste) e a coluna nova nasce com "gravar".
- **Conferido:**
  - `ruff` limpo; 11 testes novos; suíte completa **1712 passando, 11 pulados**; `eslint`, `npm run build` e o detector do Impeccable sem achados;
  - migração `0007` aplicada no banco real (coluna `mode`, padrão "gravar");
  - no Chrome: a escolha do modo, a linha que explica cada modo, os avisos do que falta no produto (os três casos), o erro do link e o bloqueio do botão, no diálogo e em Configurações → Meus produtos.
- **Não conferido:** um roteiro real no modo IA (é chamada paga; nos testes a IA é simulada); o diálogo com um produto já salvo (não há nenhum cadastrado); o selo "Vídeo com IA" na aba Roteiros com roteiro real; tema claro.
- **Arquivos:** `modeling/brief.py`, `modeling/brief_tasks.py`, `modeling/export_md.py`, `models/modeling.py`, `schemas/modeling.py`, `api/routes/modeling.py`, `alembic/versions/0007_modo_do_roteiro.py`, `tests/test_brief.py`, `tests/test_api_my_products.py`, `frontend/src/lib/types.ts`, `lib/myProducts.ts`, `hooks/useCreativeAi.ts`, `components/myproducts/MyProductFields.tsx`, `components/settings/MyProductsSection.tsx`, `components/creative/BriefDialog.tsx`, `components/creative/BriefsTab.tsx`.
- **Plano original desta etapa (para referência):**
- **O que muda para você:** no diálogo "Modelar para o meu produto" aparece a escolha **Vou gravar / Vou gerar com IA**. No modo IA, a última seção do roteiro deixa de ser "Cenas para gravar" e vira **"Kit de vídeo com IA"**.
- **O kit traz, para cada bloco do campeão** (mesmos tempos):
  - função do bloco (gancho, problema, demonstração, prova, oferta, chamada);
  - prompt da imagem de partida, sempre com a **foto real do produto** como referência;
  - prompt de imagem para vídeo (ação, movimento de câmera, duração);
  - modelo indicado para o tipo de cena (Kling para giro e detalhe; Veo para uso e cena com som; Seedance para estilo UGC);
  - fala em pt-BR e texto na tela.
- **Regras gravadas no prompt:** nunca gerar o produto só por texto; nada de rosto, marca, frase ou número do original; promessa dentro da política da Meta; o produto do vídeo é o que será entregue.
- **Campos novos no produto:** "Como é o produto" (cor, formato, embalagem) e "Link da foto". A IA de texto não vê a foto, então a descrição é o que alimenta os prompts; o link fica guardado para a E2 e para você usar no gerador.
- **Arquivos:** `modeling/brief.py` (modo, prompt, validação por modo), `brief_tasks.py`, `schemas/modeling.py`, `api/routes/modeling.py`, migração `0007` (coluna `mode` em `modeling_briefs`, padrão "gravar"), `BriefDialog.tsx`, `MyProductFields.tsx`, `BriefsTab.tsx` (etiqueta do modo), `lib/types.ts`, `tests/test_brief.py`.
- **Pronto quando:** um roteiro no modo IA sai com as 5 seções, um item de kit por bloco da estrutura, e os roteiros antigos continuam iguais.
- **Custo:** o mesmo tipo de chamada de texto de hoje (a resposta fica um pouco maior). Nenhum clipe é gerado.

### E2 — IA que vê o vídeo · depende da E0 (feita) — **feita e testada em 23/11/2026**
- **Atualização de 23/11/2026:** a visão pode ir pela **própria muapi**, que o usuário já usa: 50 dos 53 modelos da lista dela aceitam imagem. Falta conferir, no começo da etapa, como mandar a imagem (a muapi pede um link; ver se aceita a imagem embutida ou se precisa subir o arquivo antes). A OpenRouter fica como alternativa.
- **O que muda para você:** a anatomia ganha "O que aparece no vídeo", cena a cena (enquadramento, como o produto é mostrado, texto na tela, gancho visual). O kit da E1 passa a copiar o **jeito de filmar** do campeão, não só a fala. Com o link da foto, a IA também descreve o seu produto sozinha.
- **Arquivos:** `providers/base.py` (mensagem com imagem), `providers/openai_compat.py` e `ollama.py`, `modeling/llm.py` (tarefa "visão" no roteamento por tarefa), módulo novo `modeling/vision.py`, `analyze.py` (campo `visual` na anatomia), aba Anatomia no frontend.
- **Limite honesto:** são no máximo 12 quadros parados, sem movimento nem som. Serve para enquadramento e cenário, não para ritmo de corte.
- **Pronto quando:** um criativo com storyboard recebe a descrição por cena e o custo entra no teto mensal.
- **Feito em 23/11/2026:**
  - módulo `modeling/vision.py`: junta até 12 quadros do storyboard numa folha (4 colunas, rótulo "Quadro N - m:ss"), monta o pedido e confere a resposta (quadro que não existe ou repetido é descartado; o tempo vem do storyboard, não da IA);
  - tarefa de IA `vision` ("O que aparece no vídeo") no mesmo mecanismo das outras: fila, resultado guardado, cache e custo no teto mensal. Pode ir para outro fornecedor pelo roteamento por tarefa;
  - muapi: a imagem sobe por `POST /upload_file` e o pedido leva `image_url`. Base64 não cabe;
  - rota `POST /api/creatives/{id}/ai/vision` (409 sem storyboard);
  - o roteiro e o kit de IA recebem a descrição visual quando ela existe;
  - tela: bloco "O que aparece no vídeo" no topo da aba Anatomia, com a miniatura do quadro e o botão de tempo que pula o vídeo.
- **Mudou em relação ao plano:** a descrição não entrou como campo `visual` dentro da anatomia; ficou como resultado próprio (`ai_results`), para poder ser pedida sem anatomia e sem migração de banco.
- **Não feito:** descrever o produto do usuário pelo link da foto.
- **Teste real (anúncio 7):** o `deepseek-v4-flash` da muapi enxerga a imagem e lê o texto na tela. Uma leitura custou US$ 0,00207 (R$ 0,0124 no dia), não os US$ 0,0001 estimados. Segue sem resposta se o envio do arquivo é cobrado à parte.
- **Arquivos:** `backend/adspy/modeling/vision.py`, `modeling/providers/base.py`, `modeling/providers/muapi.py`, `modeling/llm.py`, `modeling/opportunity_ai.py`, `modeling/brief.py`, `api/routes/ai.py`, `tests/test_vision.py`, `frontend/src/components/creative/VisaoDoVideo.tsx`, `components/creative/AnatomyTab.tsx`, `pages/CreativeDetail.tsx`, `hooks/useAiTasks.ts`, `lib/api.ts`, `lib/types.ts`.

### E3 — Fornecedor da Shopee, sem credencial · não depende de nada — **feita em 23/11/2026; falta o primeiro salvamento real, pelo usuário**
**Decisão do usuário (23/11/2026): "não quero credenciais da shopee".** A API de afiliados saiu do plano. Raspagem continua descartada (bloqueada em 08/10/2026). O caminho é você abrir a Shopee, escolher o fornecedor e colar os dados uma vez só.
- **O que muda para você:** a seção "Semelhante no Brasil" do produto vira uma **ficha do fornecedor**. O app continua abrindo a busca da Shopee com os termos prontos; você cola o link e preenche preço de custo, vendidos, nota e link da foto. Um único "Salvar" faz três coisas:
  - grava o semelhante no Brasil com os vendidos (a evidência passa a "comprovada", marcada como "informado por você");
  - grava o custo do fornecedor (a conta de preço, CPA máximo e lucro deixa de usar os 35% estimados);
  - se você marcar, cria o "Meu produto" já com nome, preço e foto, pronto para o kit da E1.
- **Hoje:** o formulário só aceita link, título, preço e observação, e o custo do fornecedor é digitado em outro lugar (painel de precificação). Vendidos não tem campo, por isso nenhum produto chega a "comprovada".
- **Arquivos:** `schemas/products.py` (`BrazilMatchIn` com `sold_count`, `rating`, `image_url`, `supplier_cost_brl`), `api/routes/products.py` (salvar tudo de uma vez e recalcular a nota), `ProductDetail.tsx`, `PrecificacaoPanel.tsx`, testes.
- **Limite honesto:** os números são os que você viu e digitou; o app não confere na Shopee nem atualiza sozinho se o preço mudar.
- **Pronto quando:** um produto real fica com fornecedor salvo, margem calculada com custo real e nota recalculada.

### E4 — Filtro "Pronto para o Brasil" · rende mais depois da E3 — **feita em 23/11/2026** (724 produtos no filtro; risco alto e barreira não travam, são só aviso; nenhuma nota mudou)
- **O que muda para você:** um filtro único que junta nota de modelagem alta, campeão lá fora, pouco anunciado aqui, fornecedor com margem e sem barreira.
- Leva a visão "Lá fora × Brasil" (hoje só em `/sensiveis`) para todos os produtos.
- Barreiras novas no risco: Bluetooth/Wi-Fi (ANATEL), brinquedo e eletrodoméstico (Inmetro). A lista é conferida em fonte oficial antes de entrar.
- **Arquivos:** `scoring/opportunity.py` (`br_fit`, risco), `api/routes/opportunity.py`, tela de recomendados.

### E5 — Prova de loja · não depende de nada — **feita em 23/11/2026**
- **Catálogo Shopify:** foto diária do `/products.json` das lojas que o app já reconhece; marca produto novo, preço que mudou e variação que esgotou e voltou. É sinal, não número de vendas.
- **Tráfego:** posição diária do domínio na lista Tranco (grátis) e tendência no cartão da loja. Loja pequena costuma ficar fora da lista; aparecer já é sinal.
- **Arquivos:** `enrich/shopify.py`, tarefa diária nova, tabela nova de histórico (migração), cartão da loja.

### E6 — Demanda no Brasil · RETIRADA em 23/11/2026
- O usuário respondeu "ok sem mercado livre". A etapa pedia credencial do Mercado Livre (`/trends/MLB`) e saiu do plano.

### E7 — Recalibrar a nota · depois de E3 e E5 — **em parte, 24/11/2026**
- **Feito em 24/11/2026** (pedido: "esqueça O risco regulatório ignore quero ver todo tipo de anuncio"): risco regulatório fora da nota, do veredito, dos filtros e das etiquetas; recorrência fora da conta; tempo no ar até 180 dias; dado que falta puxa menos para o meio. 23.193 notas recalculadas. Recomendados 1.890 → 2.804; Pronto para o Brasil 795 → 1.304. Detalhes em [[estado-atual]] e [[log]].
- **Falta:** bônus por vendidos na Shopee e comparação previsto × real (sem dados hoje: 0 fichas e 0 campanhas).
- Rever a distribuição com mais de um mês de histórico e dar peso às provas novas (vendidos, margem real, prova de loja).
- Comparar previsto × real com os resultados de campanha já cadastráveis.

### E8 (opcional) — Gerar os clipes pelo app · depende da decisão 4
- Botão que gera os clipes pela muapi a partir do kit, com estimativa em reais antes e custo real depois, dentro do teto mensal. Montagem final no HyperFrames, com preview aprovado antes de renderizar.
- Custo de referência (a confirmar na tabela da muapi): Seedance 2.5 a R$ 1,01 por segundo em 480p (US$ 0,17) ou R$ 2,02 em 720p (US$ 0,34); vídeo de 15 s em 720p ≈ R$ 30,34 (US$ 5,10); Veo 3.1 Fast ≈ R$ 3,57 por clipe de 8 s (US$ 0,60). Dólar R$ 5,9493 em 20/11/2026 15:18 (última cotação; 22/11 é domingo).

## 3b. Pedidos novos do usuário (23/11/2026)

**Pedido:** "precisamos que o app tenha a opção de atualizar, deixar a area de anuncios de nicho adulto como calvice, importencia e etc melhorada e mais precisa quando clicar no anuncio ter a possibilidade de mostrar mais anuncios dos anunciantes (isso se aplica em tudo)".

Entram logo depois da E0, antes da E1, por serem o pedido mais recente.

### N1 — Opção de atualizar — **feito em 23/11/2026**
- **Entregue:** botão "Atualizar" no topo de todas as telas. Ele pede a varredura geral (`POST /ops/collect-now`), recarrega a tela na hora e recarrega de novo sozinho quando a fila esvazia. Avisa quando a coleta não começa (pausa por bloqueio ou orçamento do dia esgotado). A dica do botão e do indicador de coleta mostra a data da última coleta. O rodapé do menu mostra a versão do programa e a data em que a interface foi compilada. Em tela com menos de 1280 px o botão fica só com o ícone.
- **Conferido na tela real:** clique pediu 48 palavras-chave e 162 páginas; rótulo "Atualizando", ícone girando e aviso; topo sem aperto em 1280, 1100, 1024, 700 e 390 px; sem erro no console.
- **Não conferido:** a volta sozinha ao estado normal no fim de uma coleta longa (a tela foi recarregada antes de a coleta terminar); o aviso de coleta em pausa.
- **A confirmar com o usuário:** se "opção de atualizar" era isso.
- **Leitura adotada (a confirmar com o usuário):** um botão "Atualizar" sempre visível no topo, que busca anúncios novos (a varredura geral `POST /ops/collect-now`, que hoje não tem botão) e recarrega os dados da tela, com a data da última coleta ao lado. A versão do app passa a aparecer na tela.
- **Não entra:** o app baixar uma versão nova de si mesmo pela interface (isso não existe; a atualização do programa é feita pelo código).
- **Arquivos:** `components/layout/RefreshButton.tsx` (novo), `Topbar.tsx`, `HealthIndicator.tsx`, `Sidebar.tsx`, `hooks/useOps.ts`, `lib/types.ts`, `vite.config.ts`, `api/routes/health.py` e `schemas/health.py` (`version`, `running_jobs`), `tests/test_api_runs_meta_health.py`.

### N2 — Nichos sensíveis mais precisos (calvície, impotência etc.) — **feito em 23/11/2026**
- **Medido na amostra real de 323 anúncios rotulados** (`tests/fixtures/sensitive_real_sample.jsonl`, 197 deles sensíveis):

| | Antes | Depois |
|---|---|---|
| Acerto do que o app marca como sensível | 123 de 130 (95%) | 158 de 160 (99%) |
| Sensíveis de verdade que o app encontra | 123 de 197 (62%) | 158 de 197 (80%) |
| Idem, contando os "duvidosos" | 83% | 95% |

  - Por nicho, depois: calvície 39 de 39, desempenho masculino 23 de 23, emagrecimento 20 de 21.
- **Quatro regras novas** (`lexicon/classify.py`):
  1. Palavra negativa que só aparece na página de venda não desconta de nicho bem sustentado (loja grande sempre cita "secador" ou "maquiagem" em algum canto).
  2. Entre dois nichos empatados, ganha o que tem conceito forte.
  3. A regra 1 só vale quando o próprio anúncio também cita o problema, quando o anúncio não tem texto ou quando a página tem 3 conceitos fortes ou mais.
  4. Anúncio longo que abre com o problema (30 primeiras palavras ou o texto do link) é sensível; o mesmo termo no meio de um texto longo continua sendo menção de passagem.
- **Dicionário:** 143 termos novos, versão 3 (2.824 termos ativos). Negativos veterinários em desempenho e próstata ("galos reprodutores"), negativos de laboratório em diabetes, termos novos em desempenho, próstata, saúde íntima, eróticos, dor, varizes, pele e dentes. Saíram "carro", "auto" e "car" dos negativos de emagrecimento (apareciam em qualquer história longa).
- **Subnicho novo "Pés e calcanhar"** em Dor e articulações (fascite plantar, esporão, joanete, palmilhas), em português, espanhol e inglês.
- **No acervo real** (reclassificação completa das 03:24 às 03:35, 87 lotes, nenhum com falha):

| | Antes | Depois |
|---|---|---|
| Sensível | 35.507 | 40.842 |
| Duvidoso | 31.668 | 27.399 |
| Fora | 7.956 | 7.929 |

  - O total subiu de 75.131 para 76.170 porque uma coleta rodava ao mesmo tempo.
  - Na tela `/sensiveis` (só anúncios no ar e acompanhados): de 31.585 para 35.136 sensíveis. "Pés e calcanhar" mostra 235.
- **Ficam duvidosos de propósito:** anúncio com um único sinal médio; sinal que só existe na página de venda ou no domínio. É o que a IA dos duvidosos resolveria, e ela segue desligada.
- **Rótulos discutíveis na amostra:** 7995 (rotulado varizes, sai dor e articulações por citar fascite, esporão e palmilhas no próprio anúncio) e 24189 (rotulado saúde íntima, sai emagrecimento pela página de venda). São os 2 "erros" que restam.
- **Termos que ainda faltam:** "small size" (11667), "dandelion" (12604) e anúncio só com ingredientes e emojis (2371).
- **Não entrou, apesar de estar na lista inicial:** a fala do vídeo (transcrição) na regra e os idiomas além de português, espanhol e inglês. A amostra não tem caso que meça nenhum dos dois; ficam para quando houver.
- **Testes:** 8 novos em `tests/test_sensitive_precision.py` (28 no arquivo); os pisos de cobertura subiram para 0,76 e 0,91. Suíte completa: 1701 passando, 11 pulados.
- **Arquivos:** `lexicon/classify.py`, `lexicon/match.py`, `seeds/lexicon_sensitive.py`, `api/routes/_sensitive_query.py`, `frontend/src/lib/sensitive.ts`, `tests/test_sensitive_precision.py`.
- **Plano original desta etapa (para referência):**
- **Achados da leitura do código:** a fala do vídeo (transcrição) não entra na regra de classificação, só na IA, que vem desligada; 23 dos 27 nichos só têm palavras em português, espanhol e inglês; há palavras soltas que geram falso positivo ("membro", "size", "maca", "zinco", "entradas", "coroa", "falhas", "dieta", "kg", "protocolo", "ansiedade", "acne", "lombar", "gases", emojis 🔥⚡); próstata não tem palavras de exclusão em espanhol e inglês; não dá para reclassificar um anúncio só pela tela.
- **O que fazer:** tirar ou condicionar as palavras soltas, incluir a transcrição na regra, completar os idiomas que faltam, e medir antes e depois na amostra real de 323 anúncios (`tests/fixtures/sensitive_real_sample.jsonl`; metas atuais: 90% em desempenho, calvície e emagrecimento, 85% no geral).
- **Arquivos:** `lexicon/classify.py`, `lexicon/tasks.py`, `seeds/lexicon_sensitive.py`, testes `test_sensitive_*`, tela `/sensiveis`.

### N3 — "Mais deste anunciante" ao clicar no anúncio, em todas as telas — **feito em 23/11/2026**
- **Entregue:** painel lateral "Mais deste anunciante", aberto pelo nome do anunciante em qualquer cartão, pelo menu "⋯" do cartão, pelo detalhe do anúncio e pela página do anunciante. Mostra todos os anúncios da página, de 24 em 24, com as ordens "Maior nota", "Crescendo mais", "Mais recentes" e "Mais tempo no ar" e os recortes Todos, Ativos, Crescendo e Pausados.
- **Conferido na tela real:** o gatilho aparece na Visão geral, na Biblioteca, em Nichos sensíveis, em Para modelar, no detalhe do anúncio e no detalhe de um produto (24 cartões).
- **Onde não se aplica:** as listas de Recomendados, Produtos quentes e Coleções mostram produtos e pastas, não anúncios; o painel abre a partir dos anúncios dentro de cada um.
- **Não conferido:** o detalhe de uma coleção e a tela de um concorrente (não há nenhum cadastrado), a volta do foco de teclado ao fechar, o recorte "Pausados" com lista vazia e a rolagem longa do painel.
- **Arquivos novos:** `components/creative/AdvertiserSheet.tsx`, `lib/advertiserSheet.ts`, `lib/crescimento.ts`.
- **Hoje:** só o detalhe do anúncio mostra os outros criativos da página (até 100), com o título "Criativos deste concorrente". Nos cartões das listas o nome do anunciante não é clicável.
- **O que fazer:** um painel "Mais deste anunciante" que abre a partir de qualquer cartão de anúncio (Biblioteca, Recomendados, Produtos, Nichos sensíveis, Para modelar, Coleções) e do detalhe, com todos os anúncios da página, paginado.
- **Arquivos:** `components/creative/CreativeCard.tsx`, `CompactCreativeCard.tsx`, `CompetitorCreatives.tsx`, `hooks/useCreatives.ts`, `components/sensitive/*`, painel novo.

### N4 — Separar os anúncios que podem vender muito e escalar (pedido de 23/11/2026)
**Pedido:** "use alguma skil de fron end para que fique no padrão, tenha a inteligencia suficiente pa5a deparar os anuncios realmenre que possam vender muito e escalar".

**Parte feita em 23/11/2026 (não muda a nota de ninguém):**
- Aba nova **"Escalando agora"** na Biblioteca: anúncio ativo, no ar há 7 dias ou mais, com 3 ou mais variações e que ganhou variações nos últimos 7 dias ou nas últimas 72 horas. Hoje são **251 anúncios** (188 campeões, 43 validados, 18 em ascensão, 2 em teste).
- A ordem "Maior crescimento" passou a subir só quem cresceu de verdade. Antes, anúncio em queda ou sem medição podia aparecer na frente.
- Corrigido um defeito antigo: a aba selecionada da Biblioteca não ficava destacada.
- A tela nova seguiu a skill de front-end Impeccable (detector sem achados nos arquivos alterados).

**Medido no banco em 23/11/2026 (anúncios ativos):**
- 127.627 ativos; só 10.076 (8%) têm duas medições com 7 dias de distância. Sem a segunda medição não dá para saber se o anúncio cresce.
- 501 crescendo agora; 443 deles têm mais de 14 dias e ficavam fora da aba "Em alta" (que mostra 29).
- Campeão medido duas vezes e estável tem nota média 47; campeão que nunca foi medido de novo tem 65. A nota pune quem foi medido.
- 196 anúncios "crescendo" têm base pequena (1 virou 2 variações = +100%).

**Depende do "ok" do usuário (muda a nota de milhares de anúncios e pede recálculo geral):**
1. Campeão estável não perder nota por ter sido medido.
2. Tempo mínimo no ar para o selo "Em ascensão".
3. Crescimento sobre base pequena valer menos.
4. Usar o crescimento de 72 horas na nota.
5. Revisitar mais de perto os candidatos, para ter a segunda medição de mais anúncios.

- **Arquivos:** `api/routes/_creative_filters.py`, `api/routes/creatives.py`, `tests/test_plano_v3.py`, `frontend/src/lib/selos.ts`, `lib/filters.ts`, `pages/Creatives.tsx`.

### N5 — Veredito de modelagem e páginas leves — **feito em 23/11/2026**

- **Pedido:** "o carregamento da página por anúncio não deve ser muito grande para não pesar a página, e o principal é a inteligência de saber o que dá modelar ou não, principalmente focado no mercado de nicho sensíveis, e depois produtos escalados em si".
- **O que era:** o app media o risco em três lugares (bandeira "não modelar", risco da Anvisa no anúncio e no produto, tipo de funil) e não juntava numa resposta. A aba Para modelar recomendava anúncio que o próprio app se recusa a copiar.
- **O que ficou:**
  - veredito em três níveis, com motivo em português: **Dá para modelar**, **Modelar com cuidado**, **Não modelar**;
  - regra: "não modelar" = bandeira grave (promessa de cura, remédio controlado, celebridade, notícia falsa, deepfake, página disfarçada); "com cuidado" = risco médio ou alto do anúncio, produto com princípio ativo de remédio, telemedicina ou formulário de clínica; o resto "dá para modelar";
  - não chama IA, não grava nada e não muda nota;
  - a aba Para modelar esconde os "não modelar" e tem o filtro "Veredito de modelagem" (guardado na URL) com o aviso de quantos ficaram de fora;
  - selo com balão de motivos na aba Para modelar e nos nichos sensíveis (três níveis); nas grades comuns só o alerta;
  - Biblioteca e nichos sensíveis com 24 anúncios por página (eram 48 e 40);
  - a aba Para modelar ficou de 3 a 4 vezes mais rápida (conta de tamanho de texto e corte da página antes dos detalhes).
- **Números em 23/11/2026:** Para modelar 21.823 produtos (16.864 "dá para modelar", 5.688 "com cuidado"), 5.137 anúncios "não modelar" escondidos, 9 prontos agora. Nichos sensíveis ativos: 10.919, 24.066 e 5.235.
- **Escolhas do executor, a confirmar com o usuário:** esconder os "não modelar" por padrão; telemedicina e formulário de clínica como "com cuidado"; risco do produto só pesa quando é alto; selo de alerta só nas grades comuns.
- **O que ainda não separa:** clínica que atende pelo WhatsApp (na amostra, mistura com produto pago na entrega); anúncio de catálogo com texto de molde (11.653 ativos); o veredito lê texto, não vê o vídeo (isso é a E2).
- **Arquivos:** `backend/adspy/modeling/verdict.py`, `api/routes/modelable.py`, `api/routes/creatives.py`, `schemas/creatives.py`, `schemas/modelable.py`, `tests/test_verdict.py`, `tests/test_api_modelable.py`, `frontend/src/components/creative/SeloVeredito.tsx`, `components/creative/CreativeCard.tsx`, `components/sensitive/RodapeSensivel.tsx`, `pages/Modelable.tsx`, `hooks/useModelable.ts`, `lib/types.ts`, `lib/filters.ts`, `lib/sensitive.ts`.

## 4. Ordem e o que trava cada etapa

| Ordem | Etapa | Trava |
|---|---|---|
| 0 | E0 chave de IA (OpenRouter, botão que carrega os modelos) | **feita em 23/11/2026** |
| 0b | N3 mais deste anunciante, N4 aba "Escalando agora", N1 opção de atualizar | **feitas em 23/11/2026** |
| 0c | N2 nichos sensíveis mais precisos | **feita em 23/11/2026** |
| 0d | N4, mudanças na nota e nos selos | "ok" do usuário |
| 1 | E1 kit de prompts | **feita em 23/11/2026** |
| 2 | E2 IA que vê | E0 |
| 3 | E3 ficha do fornecedor (Shopee à mão) | nada |
| 4 | E4 Pronto para o Brasil | nada (melhor depois da E3) |
| 5 | E5 prova de loja | nada |
| 6 | E7 nota | **em parte, 24/11/2026** (falta vendidos e previsto × real) |
| — | E8 clipes | decisão 4 e chave da muapi |

Nenhuma das quatro primeiras etapas (E0 a E3) depende de terceiros: dá para fazer em sequência direta.

## 5. Decisões do usuário

1. **Aprovar a ordem** (ou trocar).
2. **Fornecedor com visão para a E2:** ~~Ollama local ou chave compatível com OpenAI~~ **decidido em 23/11/2026: chave da muapi ou da OpenRouter.** ~~Como a muapi não tem modelo de texto que vê imagem, a visão vai pela OpenRouter (E0).~~ **Corrigido em 23/11/2026:** o usuário disse "eu uso o muapi" e a lista carregada mostrou 50 modelos da muapi que aceitam imagem; a visão pode ir pela própria muapi. O Ollama local continua disponível no app, sem mudança.
3. **Shopee:** ~~criar conta de afiliado~~ **decidido em 23/11/2026: sem credencial da Shopee.** A E3 virou a ficha preenchida à mão.
4. **Clipes pelo app (E8):** recomendação é deixar para depois; primeiro usar o kit de prompts à mão e ver se o resultado compensa.
5. **Mercado Livre (E6):** **decidido em 23/11/2026: sem Mercado Livre.** A E6 saiu do plano.

**Aprovação:** em 23/11/2026 o usuário respondeu "ok sem mercado livre" à ordem E0, E1, E2, E3, E4, E5, E7. A E8 (clipes pagos) fica para depois, como recomendado, até ele pedir.

## 6. Fora deste plano
- Coletor de TikTok, Pinterest e Snapchat (trabalho grande; reavaliar depois).
- "Faturamento estimado" de loja como número certo: nenhuma fonte confiável.
- Raspagem da Shopee (bloqueada em 08/10/2026).
- API de afiliados da Shopee (o usuário não quer credencial da Shopee, 23/11/2026).
