---
tipo: guia
status: v1
atualizado: 2026-10-11
tags: [app, guia, arquitetura, docker, como-usar, fases-1-a-5]
fontes: [plano-de-implementacao, plano-backend, plano-frontend, app/README.md]
---

# O App Construído: Guia e Arquitetura Real

Esta página descreve **o que existe de fato** em `app/` depois da execução das Fases 1 a 5 em 04/10/2026. Onde o app diferir do [[plano-backend]] ou do [[plano-frontend]], **vale esta página** (os desvios estão em [[resultado-fases-1-a-5-execucao]] §5). O guia de uso do dia a dia, em português simples, também está em `app/README.md`.

---

## 1. Como usar

Tudo no PowerShell, dentro da pasta `app/`.

| Para quê | Comando |
| :--- | :--- |
| Primeira instalação | Copiar `.env.example` para `.env`, preencher `POSTGRES_PASSWORD`, depois `.\tasks.ps1 build-front`, `.\tasks.ps1 up`, `.\tasks.ps1 migrate`, `.\tasks.ps1 seed` |
| Ligar | `docker compose up -d` (ou `.\tasks.ps1 up`) |
| Desligar | `docker compose down` (os dados ficam) |
| Ver registros | `.\tasks.ps1 logs` |
| Rodar testes | `.\tasks.ps1 test` (usa o coletor falso; não acessa a internet) |
| Qualidade do código | `.\tasks.ps1 lint` |
| Reconstruir a interface | `.\tasks.ps1 build-front` |

- Interface: **http://127.0.0.1:8000** · API: `/api` · Documentação da API: `/docs`.
- Banco acessível só na máquina, em `127.0.0.1:5455` (porta diferente da padrão para não colidir com outro PostgreSQL).
- Segredos só em `app/.env` (fora do versionamento). Modelo em `app/.env.example`.
- Para o app começar junto com o Windows: ligar "Start Docker Desktop when you sign in" no Docker Desktop. Os contêineres já têm `restart: unless-stopped`.

---

## 2. Arquitetura (4 contêineres)

| Contêiner | Função |
| :--- | :--- |
| `db` | PostgreSQL 16; também guarda a fila de tarefas |
| `api` | FastAPI; serve `/api`, `/media` (com avanço de vídeo) e a interface compilada |
| `worker-coleta` | Só a fila `collect`; navegador Playwright, uma coleta por vez |
| `worker-geral` | Filas `enrich`, `media`, `compute`, `analyze`, `ops`; também roda o agendador |

Decisões que valem: fila em tabela do PostgreSQL (sem Redis), interface em Vite + React (sem Next.js), mídia em disco (`app/data/media`), transcrição local, IA só como apoio opcional. Motivos em [[analise-critica-e-decisoes-v2]] §2.6.

---

## 3. Mapa do código

```text
app/
├── docker-compose.yml · tasks.ps1 · .env.example · README.md
├── backend/
│   ├── adspy/
│   │   ├── collector/    coletor real (Playwright) e coletor falso (fixtures)
│   │   ├── ingest/       leitura do anúncio, destino, URL normalizada, gravação
│   │   ├── enrich/       página de venda, assinaturas, atalho Shopify
│   │   ├── media/        miniatura, download, storyboard, hash perceptual
│   │   ├── scoring/      nota e selo do criativo, temperatura do produto
│   │   ├── stats/        estatísticas diárias
│   │   ├── competitors/  concorrentes e "o que mudou"
│   │   ├── modeling/     transcrição, camada de IA, anatomia, roteiro, ficha .md
│   │   ├── jobs/         fila, worker, agendador, tarefas
│   │   ├── ops/          e-mail diário, backup, limpeza
│   │   ├── api/routes/   uma rota por assunto (creatives, products, pages, ...)
│   │   └── seeds/        regras de domínio, assinaturas, receitas, palavras-chave
│   ├── alembic/          migrações
│   └── tests/            52 arquivos de teste, fixtures em tests/fixtures
├── frontend/src/
│   ├── pages/            Hoje, Criativos, CreativeDetail, Produtos, ProductDetail,
│   │                     Concorrentes, CompetitorDetail, PageDetail, Coleções,
│   │                     Esteira, Coleta, Configurações
│   ├── components/ · hooks/ · lib/
└── data/                 media · export · backups · models · debug (fora do versionamento)
```

---

## 4. O que o app faz hoje, por tela

| Tela | O que entrega |
| :--- | :--- |
| **Hoje** | Carrossel aleatório "Seu radar de oportunidades" com quatro banners ilustrados, quatro cenas por banner, links contextuais, pausa e navegação manual. Troca a cada 7,2 s sem repetir o slide anterior; respeita `prefers-reduced-motion`. Ícones principais do shell e da tela Hoje em Phosphor duotone; marca do radar desenhada em SVG próprio. Filtros no topo (mercado, tipo de oferta, nicho adulto, nicho black de saúde, formato, idioma); em alta, campeões novos, em ascensão, novidades de concorrentes, produtos esquentando. Blocos vazios, resumo da coleta e avisos de erro ficam no fim da página |
| **Criativos** | Grade com selo, nota (com decomposição ao passar o mouse), dias ativo, variações, réplicas, etiquetas de funil; abas rápidas, ordenação, filtros avançados na URL (inclui **Nicho adulto**: impotência, libido, próstata, calvície, cabelo e barba, sex shop; e **Nicho black: saúde e bem-estar**, ver seção de 11/10/2026), receitas salvas, seleção em lote, chave "mostrar não qualificados" |
| **Dossiê do criativo** | Desde 09/10/2026, uma tela só (não rola em telas largas; cada coluna rola por dentro): esquerda, vídeo/imagens, storyboard recolhido e texto do anúncio; centro, faixa de números (dias, variações e pico, réplicas, início, países, domínio, produto, página), resumo da página de venda (`LandingSummary`) e as abas Evidência, Funil, Irmãos e réplicas, Anatomia, Transcrição, Roteiros; direita, todos os criativos do mesmo concorrente (`CompetitorCreatives`, com Anterior/Próximo e setas ← →). "Modelar para o meu produto" e "Exportar ficha" no cabeçalho |
| **Quentes / Produto** | Temperatura em °C com decomposição, gráfico diário, funil, criativos e páginas do produto. Filtro **Nicho** com 41 nichos em 9 grupos (saúde e bem-estar, beleza, família e pets, casa, tecnologia, moda, outros, nicho adulto, saúde e bem-estar (black)), por palavras no nome do produto, na página de venda e nos anúncios. Seção **Semelhante no Brasil (para modelar)**: termos de busca prontos com links para a Shopee e o Mercado Livre, campo para outro termo, e o produto escolhido guardado à mão (link, nome, preço em R$, observação) com comparação de preço |
| **Concorrentes / Página** | Novos, pausados e escalados em 24 h ou 7 dias; gráfico diário; cadastro por link da biblioteca |
| **Coleções** | Swipe file com nota por item e exportação das fichas |
| **Esteira** | Quadro de 6 etapas com arrastar e soltar |
| **Coleta** | Palavras-chave com rendimento %, páginas acompanhadas, execuções, saúde (tarefas, orçamento, disco, backup) |
| **Configurações** | Lista de tópicos (selos, pesos da nota, coleta, mídia, IA, operação, e-mail, meus produtos, assinaturas, exportação); clicar em um tópico abre as configurações dele (`/config?secao=...`) |

Conceitos de selo, nota e temperatura: [[criativos-campeoes-e-modelagem]].

Vale para todas as telas (desde 09/10/2026, polimento com o plugin impeccable): em telas com menos de 1024px de largura a barra lateral some e vira um botão de menu no topo (`Topbar` abre a `Sidebar` dentro de um `Sheet`); os filtros de Criativos, Quentes, Para modelar e Lojas ficam na URL (`hooks/useUrlFilters.ts` nas duas últimas), então recarregar ou voltar não perde o filtro; ações em lote que custam ou apagam (arquivar vídeo, transcrever) pedem confirmação com a quantidade; "Não é campeão" tem "Desfazer" no aviso; o tamanho de texto miúdo é o token `text-2xs` (11px) do `tailwind.config.ts`, não pixels soltos.

---

## 5. Como o fluxo funciona de ponta a ponta

1. O agendador enfileira coletas de palavras-chave e de páginas acompanhadas.
2. O `worker-coleta` abre a Biblioteca de Anúncios sem login, lê os anúncios e grava; só anúncio que leva a **site próprio** é qualificado.
3. Criativo novo e qualificado ganha miniatura e leitura da página de venda (checkout, plataforma, preço, player de VSL, pixels).
4. Página com funil de venda detectado vira **acompanhada automaticamente** (bola de neve, teto de 150), com coleta completa.
5. A coleta completa de página é a única que prova pausa de criativo.
6. Notas, selos e temperatura são recalculados. Criativo com selo Validado ou superior (ou favorito) ganha vídeo baixado, storyboard, captura da página e transcrição. Os demais ficam só com a miniatura: o vídeo é baixado **sob demanda** pelo botão de play na grade ou no dossiê (desde 11/10/2026; antes, páginas acompanhadas baixavam todos os vídeos, o que encheu o disco; isso agora é o interruptor "Baixar todos os vídeos das páginas acompanhadas" em Configurações → Mídia, desligado por padrão). A limpeza de cota apaga vídeos de criativos sem favorito, fora de coleção e abaixo de Validado, respeitando 24 h após o download; `python -m adspy.media.cleanup_cmd` simula e `--apply` apaga.
7. Com chave de IA, o usuário pede a anatomia e o roteiro modelado; sem chave, o resto funciona e os botões de IA explicam como ligar.
8. A ficha em `.md` sai em `fichas/`, na raiz do projeto, que é o cofre do Obsidian (desde 11/10/2026; antes saía em `app/data/export/`). O `docker-compose.yml` monta `../fichas` como `/fichas` na API e nos workers e fixa `EXPORT_DIR=/fichas`. A pasta fica fora de `wiki/` (que tem lint e índice próprios) e só o `README.md` dela é versionado.

---

## 6. Operação

- **Backup**: `pg_dump` diário às 03:30 em `app/data/backups/`, 14 cópias. Restauração testada em banco vazio com contagens idênticas.
- **Resumo diário**: 08:00. Sem SMTP configurado, grava `fichas/resumo-AAAA-MM-DD.html` (mesma pasta das fichas).
- **Coleta bloqueada**: o app pausa a coleta por 6 h (24 h no segundo bloqueio do dia) e avisa na aba Saúde; "Liberar agora" retira a pausa.
- **IA**: custo por chamada e teto mensal (padrão US$ 5). Sem chave, as rotas de IA respondem 409 em português.
- **Fornecedor da IA (09/10/2026)**: `modeling/llm.py` aceita dois fornecedores, escolhidos em Configurações → Inteligência artificial e gravados na tabela `settings` (`ai_provider`, `ai_model`): **DeepSeek (direto)**, pela API compatível com a da OpenAI (`openai.OpenAI`, modelo `deepseek-chat`), e **muapi.ai**, que revende os modelos **DeepSeek V4** (`deepseek-v4-flash`, padrão, e `deepseek-v4-pro`). O muapi tem formato próprio ("envia a tarefa, consulta o resultado"), por isso existe o `MuapiClient`: `POST /api/v1/<modelo>` com `prompt` e `system_prompt`, depois `GET /predictions/<id>/result` até `completed`; o custo real vem em `cost.amount_usd` (≈ US$ 0,001–0,003 por anatomia) e é o que entra no teto mensal. Cada fornecedor tem a sua chave (`ai_api_key` para a DeepSeek, `ai_api_key_muapi` para o muapi; no `.env`, `DEEPSEEK_API_KEY` e `MUAPI_API_KEY` como reserva, mais `LLM_PROVIDER` e `MUAPI_MODEL`). Rotas: `GET/PUT/DELETE /api/settings/ai-key` (com `provider`), `PUT /api/settings/ai-provider`, `POST /api/settings/ai-key/test` (no muapi mostra o saldo). O caminho compatível com a OpenAI do muapi (`/v1/chat/completions`) não tem os DeepSeek V4, então não é usado.
- **Plano B da coleta** (se o contêiner for bloqueado ou travar): rodar o worker de coleta direto no Windows, apontando para `127.0.0.1:5455`.

---

## 7. Onde fica cada coisa (mapa de pastas)

Tudo dentro de `C:\Users\binho\Documents\Projetos de IA\Obsidian\Projetos\26 - Adminer Abner\`.

| O que | Onde |
| :--- | :--- |
| O app (código) | `app\` |
| Guia de uso do dia a dia | `app\README.md` |
| Interface (com o app ligado) | http://127.0.0.1:8000 |
| Vídeos, miniaturas e quadros | `app\data\media\` |
| Fichas `.md` para o Obsidian e resumos diários | `app\data\export\` |
| Backups do banco (14 cópias) | `app\data\backups\` |
| Chaves e senhas de reserva (DeepSeek, muapi, e-mail) | `app\.env` (nunca versionar); as chaves da IA gravadas pela tela ficam no banco |
| Planos (back-end, front-end, implementação) | `wiki\plano\` |
| Guia do app e resultado da execução | `wiki\guias-de-implementacao\` |
| Índice, histórico e ponto de retomada | `wiki\index.md`, `wiki\log.md`, `wiki\estado-atual.md` |
| Teste de coleta antigo (Fase 0) | `spike\` — ver [[resultado-fase-0-coleta]] |
| Registro bruto das sessões (só acréscimo) | `registro\sessoes\` |

---

## 8. Conexões na Wiki

- Resultado da execução e medições: [[resultado-fases-1-a-5-execucao]]
- Roteiro seguido: [[plano-de-implementacao]]
- Especificações: [[plano-backend]] · [[plano-frontend]]
- Retomada: [[estado-atual]] · [[log]]

---

## F6 (07/10/2026): o que entrou no app

Executado a partir de [[plano-v3-paises-em-alta-engajamento-ux]]; resultado completo em [[resultado-fase-6-execucao]]; pendências em [[estado-atual]].

Como usar o que é novo:
1. Escolha o **Mercado** no topo. A escolha vale para Criativos, Quentes, Hoje e Lojas.
2. Em **Criativos**, use as abas. "Em alta" mostra o que mais cresceu entre coletas. "Ofertas agressivas" já liga os filtros de dropshipping em vídeo com várias variações.
3. Abra **Mais filtros** para gatilhos de urgência, categoria da página, página de venda e alcance.
4. No cartão, o botão com o domínio abre a página de venda em outra aba.
5. Em **Lojas vencedoras**, veja quais lojas têm mais criativos ativos e clique em "Acompanhar".
6. Em **Coleta → Execuções**, "Uso por mercado" mostra quanto cada mercado leu no dia. Para ligar Europa, Canadá, Reino Unido ou Austrália, ative palavras-chave desses países em Coleta.

| O que | Onde está no código | Onde aparece na tela |
| :--- | :--- | :--- |
| 15 mercados em 5 grupos (Brasil, EUA, LATAM, Europa, outros) | `backend/adspy/markets.py` | Seletor "Mercado" no topo (`frontend/src/components/layout/MarketSelect.tsx`, `lib/market.ts`) |
| Orçamento diário dividido por mercado | `backend/adspy/jobs/scheduler.py`, configuração `collect_market_weights` | Coleta → Execuções → "Uso por mercado" (`components/collect/RunsTab.tsx`) |
| Crescimento real entre coletas | colunas `growth_7d_pct` e `growth_72h_delta` em `creatives` | Aba "Em alta", ordenação "Maior crescimento", bloco "Em alta agora" no Hoje |
| Alcance publicado pela Meta | `impressions_text`, `impressions_index`, `eu_reach`, `target_countries` | Cartão e bloco "Alcance (dado da Meta)" no dossiê (`components/creative/ReachCard.tsx`) |
| Filtros novos | `backend/adspy/api/routes/_creative_filters.py` | Barra em três níveis com chips (`components/filters/FilterBar.tsx`) |
| Contagem por aba | `GET /api/creatives/counts` | Número ao lado de cada aba em Criativos |
| Lojas vencedoras | `GET /api/stores` | Menu "Lojas vencedoras" (`pages/Stores.tsx`, rota `/lojas`) |
| Para modelar (09/10/2026, ver [[aba-para-modelar]]) | `GET /api/modelable` (`routes/modelable.py`) | Menu "Para modelar" (`pages/Modelable.tsx`, rota `/modelar`): nota de modelagem, um criativo por produto, Prontos agora |
| Reler páginas de venda com erro | `POST /api/ops/retry-landings` | Coleta → Saúde → "Páginas de venda" |

## Nicho black de saúde e bem-estar (11/10/2026)

Pedido: filtro para o "nicho black" (ofertas agressivas de saúde e bem-estar, que vendem muito), funcionando em todos os países. Feito no mesmo molde do nicho adulto, de ponta a ponta.

Como usar:
1. Em **Criativos** (barra de filtros, ao lado de "Nicho adulto") ou no topo do **Hoje**, escolha **Nicho black (saúde)**. "Todo o nicho black de saúde" liga todos os assuntos; um assunto liga só ele. Vai para a URL como `health_niche=todos` (ou o assunto).
2. Assuntos (chave → rótulo): `emagrecer` Emagrecimento e gordura abdominal, `diabetes` Diabetes e glicose, `articulacoes` Dores e articulações, `visao` Visão, `audicao` Audição e zumbido, `pressao` Pressão alta e colesterol, `memoria` Memória e cérebro, `sono_ansiedade` Sono e ansiedade, `intestino` Intestino e detox, `unhas_fungos` Fungos nas unhas e nos pés, `pele_antiidade` Pele, rugas e colágeno, `dentes_halito` Dentes, gengiva e hálito, `varizes` Varizes e circulação, `hemorroidas` Hemorroidas, `menopausa` Menopausa.
3. Cada assunto casa termos em português, espanhol e inglês no texto do anúncio (`creatives.search_text`), por isso o filtro vale em qualquer mercado. Termos curtos que caem dentro de outras palavras ficaram de fora ("rugas" casaria "verrugas"; "memória" sozinha casaria "cartão de memória").
4. Em **Quentes**, o campo **Nicho** ganhou o grupo "Saúde e bem-estar (black)" com os mesmos 15 assuntos (chaves com prefixo `black_`, ex.: `/produtos?niche=black_diabetes`, para não colidir com "Emagrecimento" do grupo comum).
5. Coleta: 12 palavras-chave por país, gravadas com `niche="saude"`, ligadas e com próxima coleta imediata, em BR (pt), US (en) e MX, CO, CL, PE, AR (es), 84 no total. Entram no rodízio diário por grupo de mercado como as demais; nenhum orçamento foi alterado. Dá para desligar ou editar cada uma em **Coleta**.

| O que | Onde está no código | Onde aparece na tela |
| :--- | :--- | :--- |
| Assuntos e termos (`HEALTH_NICHES`, `HEALTH_NICHE_ALL`) | `backend/adspy/seeds/data.py` | Seletor "Nicho black (saúde)" |
| Grupo em Quentes (`NICHES["black_*"]`, `HEALTH_NICHE_GROUP`) | `backend/adspy/seeds/data.py` | Quentes → Nicho |
| Palavras-chave de coleta (`SEED_HEALTH_KEYWORDS`, `HEALTH_KEYWORD_NICHE`) | `backend/adspy/seeds/data.py`, `seeds/run.py` | Coleta → Palavras-chave (nicho "saude") |
| Filtro `health_niche` | `backend/adspy/api/routes/_creative_filters.py` (`health_niche_condition`), `routes/today.py` | `GET /api/creatives`, `/api/creatives/counts`, `/api/today` |
| Opções (`health_niches`) | `backend/adspy/api/routes/meta.py`, `schemas/meta.py` | `GET /api/meta/options` |
| Tela | `components/filters/FilterBar.tsx`, `lib/filters.ts`, `lib/types.ts`, `hooks/useToday.ts`, `pages/Today.tsx` | Criativos e Hoje |
| Testes | `tests/test_plano_v3.py`, `tests/test_api_today.py`, `tests/test_api_products.py` | |

## Ajustes de 08/10/2026: nichos na Quentes e "Semelhante no Brasil"

Como usar:
1. Em **Quentes**, o campo **Nicho** lista os nichos agrupados (ex.: Saúde e bem-estar → Emagrecimento). Nichos gravados à mão nas palavras-chave que não estão na lista aparecem no grupo "Gravados à mão". O nicho vai para a URL (`/produtos?niche=emagrecimento`).
2. Abra um produto e desça até **Semelhante no Brasil (para modelar)**. Na esquerda há termos de busca montados pelo nome do produto e pela página de venda, já traduzidos para o português quando dá; cada termo tem botão **Shopee** e **Mercado Livre** que abrem a busca em outra aba. Se nenhum termo servir, digite outro no campo "Buscar com outro termo".
3. Achou um produto parecido? Cole o link na direita, com nome, preço em reais e observação se quiser, e clique **Salvar produto semelhante**. O app mostra o preço do anúncio ao lado do preço no Brasil; a diferença só é calculada quando o anúncio também está em reais. **Editar** e **Esquecer** mudam ou apagam o que foi salvo.
4. A Shopee às vezes abre uma página de verificação ("verify/traffic") quando você não está logado; entrar na conta resolve. O app não lê nada da Shopee: só monta o link.

| O que | Onde está no código | Onde aparece na tela |
| :--- | :--- | :--- |
| Taxonomia de nichos (24 nichos, 8 grupos, termos em pt/es/en) | `NICHES` em `backend/adspy/seeds/data.py`; condição `_niche_condition` em `api/routes/products.py`; `niche_topics` em `GET /api/meta/options` | Campo "Nicho" da Quentes (`components/product/ProductFilterBar.tsx`, `SelecaoDeNicho`) |
| Termos de busca em português e links | `backend/adspy/enrich/brazil_terms.py` (`limpar_titulo`, `traduzir`, `brazil_terms`); `brazil_terms` em `GET /api/products/{id}` | Lado esquerdo da seção (`components/product/BrazilMatchPanel.tsx`) |
| Produto semelhante salvo | coluna `products.brazil_match` (JSONB, migração `0003`); `PUT`/`DELETE /api/products/{id}/brazil-match` | Lado direito da seção; mutation `semelhante` em `hooks/useProductActions.ts` |

Regra que continua valendo: gasto, cliques, vendas, curtidas e comentários de anúncio não existem na biblioteca da Meta. O app não estima; mostra "sem dado". Critério de campeão em [[criativos-campeoes-e-modelagem]].

