---
tipo: plano
status: v1
atualizado: 2026-10-04
tags: [plano, frontend, interface, react, vite, telas, bancada-de-modelagem]
fontes: [analise-critica-e-decisoes-v2, criativos-campeoes-e-modelagem, plano-backend, funcionalidades-e-recursos]
---

# Plano do Front-end

Especificação da interface para a IA executora. Consome a API descrita em [[plano-backend]] §13. A ordem de construção está em [[plano-de-implementacao]]. Substitui [[interface-biblioteca-e-modal-produto]].

Princípio: **a tela existe para o usuário achar um criativo campeão e modelá-lo em poucos cliques.** Tudo o que não ajuda nisso fica em segundo plano.

---

## 1. Stack

| Uso | Escolha |
| :--- | :--- |
| Base | Vite + React 18 + TypeScript (modo estrito) |
| Rotas | React Router |
| Dados | TanStack Query (cache, recarga, estados de carregamento) |
| Estilo | Tailwind CSS |
| Componentes | shadcn/ui (Radix), copiados para `src/components/ui` |
| Ícones | `lucide-react` |
| Gráficos | Recharts |
| Arrastar e soltar (esteira) | `@dnd-kit/core` |
| Markdown (roteiro modelado) | `react-markdown` |
| Avisos | `sonner` (toasts) |

Não usar: Next.js, Redux, biblioteca de formulários pesada, CSS-in-JS.

Em desenvolvimento, o Vite roda em `5173` com proxy de `/api` e `/media` para `http://127.0.0.1:8000`. Em produção, `npm run build` gera `frontend/dist`, que a imagem da API copia e serve.

---

## 2. Estrutura de pastas

```text
frontend/
├── index.html
├── vite.config.ts
├── tailwind.config.ts
├── src/
│   ├── main.tsx
│   ├── App.tsx                   (rotas + layout)
│   ├── lib/
│   │   ├── api.ts                (fetch tipado, tratamento de erro)
│   │   ├── types.ts              (tipos espelhando os schemas da API)
│   │   ├── format.ts             (datas, moeda, números, "há 3 dias")
│   │   └── filters.ts            (filtros ⇄ parâmetros da URL)
│   ├── hooks/                    (useCreatives, useCreative, useProducts, ...)
│   ├── components/
│   │   ├── ui/                   (shadcn)
│   │   ├── layout/               (Sidebar, Topbar, PageHeader)
│   │   ├── creative/             (CreativeCard, BadgeSelo, ScoreBar, ScoreBreakdown,
│   │   │                          MediaPlayer, Storyboard, Transcript, Anatomy,
│   │   │                          FunnelPanel, EvidencePanel, BriefDialog)
│   │   ├── product/              (ProductCard, Thermometer, DailyChart)
│   │   ├── filters/              (FilterBar, FilterChips, SavedFilters)
│   │   └── common/               (EmptyState, ErrorState, Pagination, JobButton, CopyButton)
│   └── pages/
│       ├── Today.tsx
│       ├── Creatives.tsx
│       ├── CreativeDetail.tsx
│       ├── Products.tsx
│       ├── ProductDetail.tsx
│       ├── Competitors.tsx
│       ├── CompetitorDetail.tsx
│       ├── PageDetail.tsx
│       ├── Collections.tsx
│       ├── Pipeline.tsx
│       ├── Collect.tsx
│       └── Settings.tsx
```

---

## 3. Regras gerais de interface

1. **Idioma**: todo texto em português do Brasil. Nenhum termo técnico em inglês na tela (`score` → "nota", `badge` → "selo", `job` → "tarefa").
2. **Tema**: escuro por padrão, com alternância para claro. Cores dos selos fixas (§5).
3. **Filtros moram na URL** (`?badge=campeao&country=BR`). Recarregar a página ou colar o link devolve a mesma tela. O botão voltar do navegador funciona.
4. **Nunca mostrar número que não existe**: gasto, impressões, cliques e vendas não aparecem. Sinal ausente aparece como "sem dado ainda", não como zero.
5. **Toda nota mostra de onde veio**: passar o mouse (ou clicar) na nota abre a decomposição por sinal.
6. **Estados obrigatórios em toda lista**: carregando (esqueleto), vazio (com explicação e próximo passo), erro (mensagem da API + botão "tentar de novo").
7. **Ações demoradas** (arquivar vídeo, transcrever, analisar, coletar agora): o botão vira "na fila…" e a tela consulta de novo a cada 5 s até concluir. Componente único `JobButton`.
8. **Datas** no formato `04/10/2026`; relativas quando ajudam ("há 3 dias"). Moeda conforme o campo `currency`.
9. **Largura**: pensado para monitor de computador (≥ 1280 px). Deve continuar usável em 1024 px. Celular não é requisito.
10. **Teclado na grade**: `F` favorita, `Enter` abre, setas navegam, `/` foca a busca.
11. **Imagem quebrada**: se a miniatura falhar, mostrar um bloco neutro com o formato do criativo (ícone de vídeo ou imagem), nunca o ícone de imagem quebrada do navegador.

---

## 4. Layout

```text
┌──────────────┬───────────────────────────────────────────────────────────────┐
│  AdSpy       │  [ busca global ............ ]            🟢 coleta ok · 08:12 │
│              ├───────────────────────────────────────────────────────────────┤
│ ☀ Hoje       │                                                               │
│ 🎬 Criativos │                    conteúdo da página                         │
│ 🔥 Quentes   │                                                               │
│ 👁 Concorr.  │                                                               │
│ 📁 Coleções  │                                                               │
│ 🧪 Esteira   │                                                               │
│ ───────────  │                                                               │
│ 📡 Coleta    │                                                               │
│ ⚙ Config.    │                                                               │
└──────────────┴───────────────────────────────────────────────────────────────┘
```

- **Indicador de saúde** no topo (de `GET /api/health`): verde "coleta ok · última às HH:MM", amarelo "atrasada", vermelho "bloqueada até HH:MM" ou "com falhas". Clicar leva a `/coleta`.
- **Busca global**: procura em criativos (texto), produtos (título, domínio) e páginas (nome); leva a `/criativos?q=`.

---

## 5. Componentes centrais

### 5.1 Selo (`BadgeSelo`)

| Selo | Texto | Cor |
| :--- | :--- | :--- |
| `campeao` | 🏆 Campeão | dourado |
| `ascensao` | 🚀 Em ascensão | laranja |
| `validado` | ✅ Validado | verde |
| `teste` | 🧪 Em teste | cinza |
| `ex_campeao` | 🏛️ Ex-campeão | roxo apagado |

Passar o mouse mostra a regra que deu o selo ("14 dias ativo e 6 variações").

### 5.2 Cartão de criativo (`CreativeCard`)

```text
┌───────────────────────────────┐
│ 🏆 Campeão            ♡   ⋯  │
│ ┌───────────────────────────┐ │
│ │                           │ │
│ │        miniatura          │ │   ▶ sobre a miniatura se for vídeo
│ │        (4:5)              │ │   passar o mouse toca o vídeo sem som,
│ │                           │ │   se estiver arquivado
│ └───────────────────────────┘ │
│ Nota 87 ▓▓▓▓▓▓▓▓░░            │
│ 📅 32 dias  🔁 12 variações   │
│ 👥 3 páginas  🇧🇷              │
│ "Chega de frizz em 5 min..."  │   2 linhas do texto
│ Loja X · lojax.com.br         │
│ R$ 97 · Yampi · VSL           │   etiquetas do funil
└───────────────────────────────┘
```

- Clique abre `/criativos/:id`.
- Menu `⋯`: adicionar à coleção, mandar para a esteira, abrir na biblioteca oficial, abrir página de venda, "não era campeão".
- Criativo pausado: miniatura dessaturada e etiqueta "pausado em 28/09".

### 5.3 Decomposição da nota (`ScoreBreakdown`)

Barras horizontais, uma por sinal: Longevidade, Variações, Crescimento 7 dias, Replicação. Sinal ausente em cinza com "sem dado ainda". Embaixo: "Confiança: média (3 de 4 sinais)".

### 5.4 Termômetro (`Thermometer`)

Número em °C com cor por faixa (0–49 cinza · 50–74 amarelo · 75–89 laranja · 90–100 vermelho) e o mesmo padrão de decomposição ao passar o mouse.

### 5.5 Barra de filtros (`FilterBar`)

Linha fixa no topo da grade: busca, país, selo, formato, e um botão "Mais filtros" que abre um painel lateral com o restante. Filtros ativos aparecem como etiquetas removíveis. Botões "Limpar" e "Salvar como receita".

---

## 6. Telas

### 6.1 Hoje (`/`)
Painel de abertura. Dados de `GET /api/today`.

| Bloco | Conteúdo |
| :--- | :--- |
| Campeões novos | Criativos que ganharam o selo Campeão nas últimas 24 h (fila horizontal de cartões) |
| Em ascensão | Criativos com selo Em ascensão, ordenados por crescimento |
| Novidades dos concorrentes | Por concorrente: `+N novos · −N pausados · ↑N escalados`, com link |
| Produtos esquentando | 5 produtos com maior alta de temperatura |
| Avisos | Coleta bloqueada, tarefas com falha, disco cheio, teto de IA |

Estado vazio (sistema novo): passo a passo "1. Cadastre palavras-chave · 2. Cadastre concorrentes · 3. Aguarde a primeira coleta", com botões.

### 6.2 Criativos (`/criativos`) — tela principal
Grade de `CreativeCard` (4 a 6 colunas), paginação, contador de resultados.

- **Abas rápidas** acima da grade: `Campeões` · `Em ascensão` · `Validados` · `Todos` · `Acervo (pausados)`. São atalhos para filtros.
- **Ordenação**: Nota · Mais variações · Mais dias ativo · Mais recentes · Maior crescimento.
- **Filtros na barra**: busca por texto, país, selo, formato.
- **Mais filtros**: dias ativo (mín./máx.), variações mínimas, páginas replicando (mín.), iniciado depois de, checkout, plataforma de infoproduto, plataforma de loja, player de VSL, botão de ação, concorrente, coleção, só favoritos, só com vídeo arquivado, só com análise.
- **Mostrar não qualificados**: chave desligada por padrão. Ligada, revela anúncios de WhatsApp, redes sociais, aplicativos e marketplaces, com seletor do tipo de destino.
- **Receitas**: lista de filtros salvos. Vêm prontas: "Campeões de dropshipping BR" (selo campeão, país BR, plataforma de loja preenchida), "Infoproduto com VSL" (plataforma de infoproduto preenchida, player de VSL preenchido), "Decolando agora" (selo em ascensão), "Copiados por várias páginas" (réplicas ≥ 3), "Campeões dos EUA" (selo campeão, país US).
- **Seleção múltipla**: caixa em cada cartão; ações em lote: adicionar à coleção, arquivar mídia, exportar fichas.

### 6.3 Dossiê do criativo / Bancada de Modelagem (`/criativos/:id`)
A tela mais importante do sistema. Dados de `GET /api/creatives/{id}`.

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│ ← voltar   🏆 Campeão · Nota 87   Loja X → Escova Alisadora                 │
│ [♡ Favoritar] [📁 Coleção] [🧪 Esteira] [📄 Exportar ficha] [✍ Modelar]      │
├──────────────────────────┬──────────────────────────────────────────────────┤
│                          │ [Anatomia] [Transcrição] [Funil] [Evidência]     │
│      player de vídeo     │ [Irmãos e réplicas] [Roteiros]                   │
│      ou imagem           │ ─────────────────────────────────────────────── │
│      (coluna fixa)       │                                                  │
│                          │           conteúdo da aba                        │
│ [⬇ baixar]               │                                                  │
│ ── storyboard ────────── │                                                  │
│ [0,5s][1,5s][3s][c1][c2] │                                                  │
│ ── texto do anúncio ──── │                                                  │
│ Título · Texto · Botão   │                                                  │
│ [copiar]                 │                                                  │
└──────────────────────────┴──────────────────────────────────────────────────┘
```

**Coluna esquerda (fixa)**
- Player: vídeo arquivado (com avanço), ou imagem, ou carrossel. Se a mídia não está arquivada: miniatura + botão "Arquivar vídeo".
- Storyboard: quadros clicáveis; clicar pula o vídeo para o instante. Os três primeiros têm a etiqueta "gancho visual".
- Texto do anúncio: título, texto, descrição, botão, cada um com "copiar".
- Linha de dados: página, curtidas da página, países, plataformas, início, dias ativo, variações (atual e pico), link "ver na biblioteca oficial".

**Abas (direita)**

| Aba | Conteúdo | Sem dado |
| :--- | :--- | :--- |
| Anatomia | Resumo, formato, gancho (texto, tipo, por que funciona), ângulo, público, nível de consciência, dor, promessa, provas, oferta, objeções, chamada, linha do tempo da estrutura (blocos coloridos clicáveis que pulam o vídeo), "o que modelar", alertas de política | Botão "Analisar com IA". Sem chave: aviso "IA desligada" com link para Configurações |
| Transcrição | Fala com marcação de tempo; clicar em uma linha pula o vídeo; alternar original/português; copiar tudo | Botão "Transcrever" |
| Funil | Captura de tela da página de venda (rolável), título, preço, checkout, plataforma, player de VSL, pixels, link final, aviso de suspeita de cloaker | Botão "Ler página de venda" |
| Evidência | Regra que deu o selo, decomposição da nota, gráfico de variações por dia, datas (primeira vez visto, última vez visto, pausa) | Gráfico com aviso "histórico começa em DD/MM" |
| Irmãos e réplicas | Outros criativos do mesmo produto (ordenados por nota) e o mesmo criativo em outras páginas | "Nenhum encontrado" |
| Roteiros | Roteiros modelados já gerados, em Markdown, com "copiar" e "baixar .md" | Botão "Modelar para o meu produto" |

**Aviso fixo na aba Anatomia**: "A IA leu a transcrição, o texto do anúncio e a página de venda. Ela não viu o vídeo. Confira o visual no storyboard."

**Diálogo "Modelar para o meu produto"** (`BriefDialog`): escolher um dos "Meus produtos" ou preencher nome, público, promessa, preço, prova, observações; opção "salvar este produto". Ao confirmar, enfileira e abre a aba Roteiros.

**Exportar ficha**: mostra o caminho gerado e um botão "copiar caminho".

### 6.4 Quentes (`/produtos`)
Grade de `ProductCard`: imagem, título, domínio, preço, termômetro, `N criativos · N anúncios · N páginas`, etiquetas do funil, miniaturas dos 3 melhores criativos.

- Ordenação: Temperatura · Mais anúncios · Mais criativos · Maior crescimento · Mais recentes.
- Filtros: busca, país, temperatura mínima, faixa de preço, checkout, plataforma, nicho, favoritos.
- Aviso no topo enquanto o sistema tem menos de 7 dias de coleta: "A temperatura ainda usa só volume. O crescimento entra a partir de DD/MM."

### 6.5 Produto (`/produtos/:id`)
- Cabeçalho: imagem, título, preço, domínio, termômetro com decomposição, ações (favoritar, ocultar, mandar para a esteira, ler página de novo).
- Gráfico diário: anúncios ativos e criativos ativos (linhas), criativos novos (barras).
- Funil: mesmo painel da aba Funil do dossiê.
- Criativos do produto: grade ordenada por nota, com destaque para o melhor.
- Páginas que anunciam: tabela com nome, curtidas, criativos ativos, tipo de acompanhamento, botão "acompanhar".

### 6.6 Concorrentes (`/concorrentes`)
- Lista de concorrentes: nome, páginas, criativos ativos, novidades de 24 h (`+novos · −pausados · ↑escalados`), última coleta.
- Botão "Novo concorrente": nome + um ou mais links (página do Facebook, link da biblioteca de anúncios ou número da página). Erro 422 da API vira a mensagem: "Não achei essa página. Cole o link da biblioteca de anúncios dela."

### 6.7 Concorrente (`/concorrentes/:id`)
- Seletor de período: 24 h · 7 dias.
- Três colunas: **Novos**, **Pausados**, **Escalados** (variações subiram), com cartões compactos.
- Gráfico diário de criativos ativos, novos e pausados.
- Criativos mais longevos e todos os criativos (grade com os filtros padrão já presos ao concorrente).
- Funis usados: lista de produtos e plataformas.
- Páginas do concorrente: adicionar, remover, coletar agora.

### 6.8 Página anunciante (`/paginas/:id`)
Versão reduzida da tela do concorrente para uma página só: dados, tipo de acompanhamento (nenhum, automático, concorrente), gráfico diário, criativos.

### 6.9 Coleções (`/colecoes`)
Lista de coleções com capa (4 miniaturas) e contagem. Dentro: grade de criativos com nota pessoal por item, remover, "exportar coleção" (gera as fichas de todos).

### 6.10 Esteira (`/esteira`)
Quadro com colunas: Minerado → Em análise → Criativos prontos → Subido → Validado → Descartado. Cartão: imagem do produto, título, termômetro, prioridade, nota curta. Arrastar entre colunas grava `stage` e `position`. Clicar abre painel lateral com anotações e link para o produto e o criativo de referência.

### 6.11 Coleta (`/coleta`)
Quatro abas:

| Aba | Conteúdo |
| :--- | :--- |
| Palavras-chave | Tabela: termo, país, nicho, ativo, intervalo, última execução, anúncios vistos, qualificados, **rendimento %** (barra colorida: < 10% vermelho, 10–25% amarelo, > 25% verde). Ações: novo, editar, ligar/desligar, rodar agora. Cadastro em lote (um termo por linha) |
| Páginas | Tabela das páginas acompanhadas: nome, tipo, criativos ativos, melhor nota, última coleta completa, próxima coleta. Contador "automáticas: 87 de 150". Ações: mudar tipo, coletar agora |
| Execuções | Histórico: quando, alvo, país, situação (ok, parcial, bloqueada, erro), vistos, novos, qualificados, duração |
| Saúde | Última coleta, taxa de erro em 7 dias, pausa de coleta (com botão "liberar agora"), orçamento do dia usado, tarefas pendentes e com falha por fila (com "tentar de novo"), uso de disco, gasto de IA no mês |

### 6.12 Configurações (`/config`)
| Seção | Conteúdo |
| :--- | :--- |
| Selos | Limites de cada regra (dias, variações, réplicas) com botão "restaurar padrão" |
| Nota e temperatura | Pesos de cada sinal (a soma é normalizada) |
| Mídia | Quando arquivar vídeo, cota de disco |
| IA | Situação da chave (configurada ou não; a chave em si só é editada no `.env`), modelo, teto de gasto mensal |
| E-mail | Situação do SMTP, destinatário, botão "enviar teste" |
| Meus produtos | Cadastro dos produtos do usuário para o roteiro modelado |
| Assinaturas | Tabela editável de assinaturas de checkout, plataforma, player e pixel |
| Exportação | Pasta de exportação das fichas |

---

## 7. Camada de dados

- `lib/api.ts`: função `api<T>(caminho, opções)`; em erro, lança `ApiError` com o `detail` da API para o toast.
- Um hook por recurso, com chave do TanStack Query derivada dos filtros: `['creatives', filtros]`.
- `staleTime` de 60 s nas listas; dossiê recarrega a cada 5 s **só enquanto** há tarefa em andamento.
- Mudanças otimistas em favoritar, coleção e arrastar na esteira, com desfazer em caso de erro.
- Tipos em `lib/types.ts` escritos à mão a partir dos schemas da API; manter em sincronia a cada rota nova.

---

## 8. Critérios de aceite da interface

1. Abrir `/criativos?badge=campeao&country=BR` direto pela URL mostra a grade já filtrada.
2. Da grade ao dossiê em um clique; do dossiê ao roteiro modelado em no máximo três.
3. Com o banco vazio, nenhuma tela quebra: todas mostram estado vazio com orientação.
4. Com a IA desligada, nenhuma tela mostra erro: os botões de IA explicam como ligar.
5. Vídeo arquivado toca, avança e pula para o instante ao clicar em quadro do storyboard ou linha da transcrição.
6. Nenhum texto em inglês visível ao usuário.
7. `npm run build` sem erro de tipo; `npm run lint` limpo.

---

## 9. Conexões na Wiki

- API consumida: [[plano-backend]]
- Conceitos de selo, nota e temperatura: [[criativos-campeoes-e-modelagem]]
- Ordem de construção: [[plano-de-implementacao]]
- Decisões: [[analise-critica-e-decisoes-v2]]
- Referência de mercado: [[funcionalidades-e-recursos]] · [[filtros-e-metricas-chave]]
