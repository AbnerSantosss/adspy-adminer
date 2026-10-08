---
tipo: prd
status: v1.2-modelo-adminer-confirmado
atualizado: 2026-09-28
tags: [prd, produto, requisitos, adspy, meta-ads, mineracao, concorrentes, quentes]
fontes: [wiki-completa, pesquisa-web-2026-09-28]
---

# PRD — AdSpy Próprio (Inteligência de Anúncios Meta Ads para Uso Pessoal)

> **Nome de trabalho**: AdSpy Próprio · **Versão do documento**: 1.0 · **Dono**: Binho · **Uso**: estritamente pessoal, sem revenda nem acesso de terceiros.

Este documento consolida tudo o que está na wiki em um único conjunto de requisitos de produto, **revisa as premissas técnicas** que estavam desatualizadas ou imprecisas e define escopo, prioridades, critérios de aceite e fases de entrega.

---

## 1. Resumo Executivo

Construir uma ferramenta pessoal que responda, todos os dias, a quatro perguntas:

1. **O que meus concorrentes estão anunciando agora?** (e o que mudou desde ontem)
2. **Quais anúncios e ofertas estão escalando no Meta Ads?**
3. **Quais produtos estão quentes** no meu nicho e país?
4. **Como é o funil completo** dessa oferta (criativo → página → checkout → VSL)?

A ferramenta coleta anúncios públicos da Biblioteca de Anúncios da Meta, guarda **fotografias diárias** (snapshots) para medir crescimento, enriquece cada anúncio com dados da página de destino, arquiva os criativos e apresenta tudo em um dashboard com biblioteca filtrável, aba Quentes, monitor de concorrentes e esteira de testes.

**Referência de mercado**: [[o-que-e-o-adminer-pro]] (planos de R$ 55 a R$ 239 por trimestre, base declarada de 70 a 135 milhões de anúncios). Não vamos competir em volume de base; vamos ganhar em **foco**: só os nichos, países e concorrentes que interessam.

---

## 2. Problema e Oportunidade

| Problema hoje | Consequência | Como o produto resolve |
| :--- | :--- | :--- |
| A Biblioteca de Anúncios oficial não tem ordenação por escala, nem histórico, nem filtro por checkout | Mineração manual lenta e sem critério | Biblioteca própria com filtros e score |
| Anúncio pausado some da biblioteca (fora UE/Reino Unido não há arquivo de anúncios comerciais) | Perde-se o criativo e o histórico | Arquivamento permanente de mídia e snapshots |
| Não há como saber o que o concorrente lançou esta semana | Reação tardia | Watchlist com diff diário e alertas |
| Links de vídeo da CDN da Meta expiram | Criativos salvos quebram | Download imediato para storage próprio |
| Ferramentas pagas cobram por base gigante que não uso | Custo recorrente por recurso ocioso | Coleta dirigida, custo < R$ 100/mês |

---

## 3. Objetivos, Não-Objetivos e Métricas de Sucesso

### 3.1 Objetivos
- **O1** — Monitorar diariamente uma lista de concorrentes e avisar sobre anúncios novos, pausados e escalados.
- **O2** — Entregar uma aba Quentes confiável, baseada em **crescimento medido**, não só em nível absoluto.
- **O3** — Ter uma biblioteca pesquisável com filtros de longevidade, duplicação, mídia, checkout, VSL e país.
- **O4** — Nunca perder um criativo relevante (arquivo permanente em MP4/imagem).
- **O5** — Operar com custo mensal abaixo de R$ 100 e menos de 1 hora de manutenção por semana.

### 3.2 Não-Objetivos (fora de escopo)
- SaaS multiusuário, cobrança, planos, onboarding de terceiros.
- Cobrir milhões de anúncios ou "a base inteira" da Meta.
- TikTok Ads, Google Ads, Pinterest (avaliar só depois da v1 estável).
- Estimar gasto ou faturamento exato do concorrente (dado não existe publicamente; ver §9.4).
- Republicar criativos de terceiros. O arquivo serve para **estudo e modelagem**, não para cópia.

### 3.3 Métricas de Sucesso
| Métrica | Alvo v1 |
| :--- | :--- |
| Cobertura da watchlist | ≥ 95% dos concorrentes cadastrados com snapshot no dia |
| Atraso de detecção de anúncio novo de concorrente | ≤ 24 h |
| Taxa de sucesso das execuções de coleta | ≥ 90% por semana |
| Anúncios com landing page enriquecida | ≥ 85% |
| Criativos relevantes (score ≥ 50 ou favoritados) arquivados | ≥ 98% |
| Tempo de resposta da biblioteca com filtros | < 500 ms com 200 mil anúncios |
| Precisão percebida da aba Quentes (avaliação manual semanal, top 20) | ≥ 70% considerados "realmente escalando" |
| Custo mensal | < R$ 100 |

---

## 4. Usuário e Casos de Uso

**Persona única**: operador de tráfego/dropshipping/infoproduto que minera ofertas e acompanha concorrentes. Usa o sistema sozinho, no próprio computador ou em VPS pessoal.

| ID | História | Prioridade |
| :--- | :--- | :--- |
| US-01 | Como operador, cadastro a página de um concorrente e vejo todos os anúncios ativos dele | P0 |
| US-02 | Vejo o que cada concorrente **lançou, pausou e escalou** desde ontem / últimos 7 dias | P0 |
| US-03 | Busco por palavra-chave e país e filtro por dias ativo, duplicações, mídia, checkout e VSL | P0 |
| US-04 | Abro a aba Quentes e vejo as ofertas com maior crescimento recente | P0 |
| US-05 | Abro um anúncio e vejo o dossiê 360°: criativos irmãos, copies, funil, histórico | P0 |
| US-06 | Baixo o MP4 e copio a copy com um clique | P0 |
| US-07 | Salvo uma oferta na esteira de testes e movo entre estágios | P1 |
| US-08 | Recebo um resumo diário (Telegram ou e-mail) com novidades da watchlist e top quentes | P1 |
| US-09 | Cadastro palavras-chave de nicho que são varridas automaticamente | P0 |
| US-10 | Peço à IA a análise do criativo: gancho, ângulo, promessa, estrutura e variações de copy | P2 |
| US-11 | Capturo anúncios do meu feed com métricas sociais via extensão | P2 |

---

## 5. Revisão Crítica da Wiki (o que muda)

A pesquisa de 28/09/2026 validou a direção geral da wiki, mas exige **nove correções**. Estas decisões prevalecem sobre as páginas antigas até que elas sejam atualizadas.

| # | Premissa na wiki | O que a pesquisa mostrou | Decisão no PRD |
| :--- | :--- | :--- | :--- |
| 1 | Coleta via `POST /ads/library/async/search_ads/` ([[extracao-meta-ads-library]]) | Os scrapers atuais usam o **GraphQL interno** (`AdLibrarySearchPaginationQuery`), com sessão inicializada em navegador para colher `doc_id`, `lsd` e tokens, e paginação por cursor | Tratar o endpoint como **detalhe volátil**. Fazer um spike técnico antes de codar e isolar o coletor atrás de uma interface trocável |
| 2 | `collation_count` = "conjuntos de anúncios ativos" | É o número de **anúncios quase idênticos agrupados** pela Meta (mesmo criativo e texto). Não é contagem de ad sets nem de orçamento | Renomear na UI para **"Variações ativas"**. Continua sendo bom sinal de escala, mas indireto |
| 3 | API oficial como alternativa | A API oficial só entrega anúncios comerciais da **UE e Reino Unido**; no Brasil, apenas políticos. Limite de ~200 chamadas/hora, sem engajamento | API oficial **fora do caminho crítico**. Útil apenas para minerar mercado europeu (traz `eu_total_reach`) |
| 4 | Aba Quentes = score por anúncio | No Adminer, a aba Quentes é de **produtos**, com filtro de preço e "vendas nos últimos 7 dias", ordenável por vendas e faturamento | Introduzir a entidade **Oferta/Produto** e calcular calor no nível da oferta |
| 5 | Score calculado com uma foto do momento ([[algoritmo-deteccao-escala-em-alta]]) | Ferramentas de tracking detectam escala **comparando snapshots diários** | Snapshots diários viram requisito P0; o score passa a incluir **crescimento em 7 dias** |
| 6 | Engajamento vale 15% do score | Só existe para anúncios capturados pela extensão; a biblioteca não fornece | Pesos **renormalizados** quando o sinal está ausente, para não punir quem não tem o dado |
| 7 | Multiplicador tecnológico de até 1,25× | Checkout e VSL indicam profissionalismo, não escala. Infla o score de quem apenas usa CartPanda | **Remover do score**; manter como filtro e etiqueta |
| 8 | Extensão Chrome é a Fase 1 ([[roadmap-desenvolvimento-mvp]]) | Coleta logada está sujeita aos Termos da Meta e a bloqueio de conta; coleta deslogada de dado público tem risco bem menor | Extensão vai para **fase final e opcional**, com conta secundária |
| 9 | "Estimativa de pedidos 80–150/dia" no modal ([[interface-biblioteca-e-modal-produto]]) | Não há fonte pública confiável para pedidos; trackers de Shopify estimam a partir de dados públicos da loja, com margem de erro alta | Fora da v1. Na v2, apenas para lojas Shopify e rotulado como **estimativa de baixa confiança** |

Inconsistência interna também corrigida: a tabela de duplicação da wiki (C ≥ 3 → 40 pontos) não bate com a fórmula `C × 5 + 10` (que dá 25). Ver fórmula nova em §8.

---

## 6. Escopo Funcional por Módulo

Prioridades: **P0** = obrigatório no MVP · **P1** = v1 completa · **P2** = evolução.

### M1 — Coleta da Biblioteca de Anúncios
| ID | Requisito | Prio |
| :--- | :--- | :--- |
| RF-101 | Coletar anúncios por **palavra-chave + país + status ativo**, com paginação até um teto configurável | P0 |
| RF-102 | Coletar **todos os anúncios ativos de uma página** (por `page_id`) | P0 |
| RF-103 | Capturar por anúncio: id do arquivo, página, datas de início/fim, plataformas, texto, título, CTA, URL de destino, mídia (HD e SD), id e contagem de agrupamento | P0 |
| RF-104 | Agendar execuções (padrão: watchlist 1×/dia, palavras-chave 1–2×/dia) e permitir disparo manual | P0 |
| RF-105 | Operar **deslogado**, com ritmo humano (intervalos aleatórios), limite diário de requisições e parada automática ao detectar bloqueio | P0 |
| RF-106 | Registrar cada execução: início, fim, termos, quantidade coletada, erros | P0 |
| RF-107 | **Saída de rede configurável**: o coletor próprio roda no PC por padrão e pode ser apontado para a VPS pessoal (ou proxy) se o IP residencial for bloqueado. Sem provedor terceirizado de coleta | P1 |
| RF-108 | Salvar o JSON bruto de cada anúncio para reprocessamento futuro | P0 |
| RF-109 | **Recuperação de atraso**: ao ligar o PC, executar automaticamente as coletas agendadas que foram perdidas (uma por alvo, não uma por dia perdido) | P0 |
| RF-110 | Países suportados na v1: BR, US, MX, AR, CO, CL, PE; lista editável. Cada palavra-chave é vinculada a país e idioma | P0 |

**Aceite M1**: uma busca por "frete grátis" no Brasil retorna ≥ 200 anúncios com todos os campos de RF-103 preenchidos quando existirem na origem; a segunda execução não cria duplicatas.

### M2 — Snapshots e Histórico
| ID | Requisito | Prio |
| :--- | :--- | :--- |
| RF-201 | Gravar **snapshot diário por anúncio**: ativo/inativo, variações ativas, plataformas | P0 |
| RF-202 | Gravar **snapshot diário por anunciante e por oferta**: total de anúncios ativos, criativos distintos, anúncios novos no dia | P0 |
| RF-203 | Marcar como inativo o anúncio que deixa de aparecer em coletas completas da página, registrando a data | P0 |
| RF-204 | Reter snapshots por 180 dias; compactar para semanal depois disso | P1 |
| RF-205 | **Tolerância a lacunas**: como o PC não fica ligado 24 h, cálculos de crescimento usam o snapshot mais próximo dentro de uma janela (ex.: 7 dias ± 2) e nunca tratam dia sem coleta como "anúncio pausado" | P0 |

### M3 — Monitor de Concorrentes (Watchlist)
| ID | Requisito | Prio |
| :--- | :--- | :--- |
| RF-301 | Cadastrar concorrente por URL da página, `page_id` ou domínio da loja; agrupar várias páginas sob o mesmo concorrente | P0 |
| RF-302 | Painel do concorrente: anúncios ativos, gráfico de anúncios ativos ao longo do tempo, criativos mais longevos, funis usados | P0 |
| RF-303 | **Diff**: novos, pausados e escalados (variações ↑) em 24 h e 7 dias | P0 |
| RF-304 | Descoberta de páginas irmãs: outras páginas que anunciam para o mesmo domínio ou usam o mesmo pixel | P1 |
| RF-305 | Resumo diário por **e-mail** (SMTP configurável): novidades da watchlist e top quentes | P1 |

**Aceite M3**: ao cadastrar um concorrente com anúncios ativos, o painel mostra a lista completa em até 10 minutos e, no dia seguinte, o diff reflete corretamente um anúncio novo.

### M4 — Enriquecimento de Funil
Base: [[enriquecimento-funil-e-checkout]].
| ID | Requisito | Prio |
| :--- | :--- | :--- |
| RF-401 | Resolver redirecionamentos até a URL final, com user-agent de celular | P0 |
| RF-402 | Detectar checkout, plataforma de infoproduto e player de VSL por assinatura | P0 |
| RF-403 | Extrair título, preço (quando visível), pixels e domínio raiz | P0 |
| RF-404 | Tabela de assinaturas **editável sem alterar código** | P1 |
| RF-405 | Fallback com navegador headless quando a página exigir JavaScript | P1 |
| RF-406 | Sinalizar suspeita de cloaker (página final genérica ou divergente do anúncio) | P2 |
| RF-407 | Revalidar a página a cada 7 dias enquanto houver anúncio ativo | P1 |
| RF-408 | Assinaturas para o mercado dos EUA e América Latina (ex.: ClickFunnels, ClickBank, Digistore24, Hotmart em espanhol, Mercado Pago, Tiendanube), além das brasileiras | P1 |

### M5 — Arquivo de Criativos
| ID | Requisito | Prio |
| :--- | :--- | :--- |
| RF-501 | Baixar mídia **no momento da coleta** para anúncios de watchlist, favoritados ou com score ≥ 50; demais ficam só com miniatura | P0 |
| RF-502 | Gerar miniatura WebP e, para vídeo, pôster do primeiro quadro | P0 |
| RF-503 | Calcular hash perceptual para agrupar o mesmo criativo usado por anunciantes diferentes | P1 |
| RF-504 | Cota de disco configurável com limpeza dos itens frios mais antigos | P1 |
| RF-505 | Transcrever o áudio dos vídeos arquivados | P2 |

### M6 — Ofertas, Score e Aba Quentes
| ID | Requisito | Prio |
| :--- | :--- | :--- |
| RF-601 | Agrupar anúncios em **Ofertas** por domínio + caminho do produto normalizado | P0 |
| RF-602 | Calcular **Score de Escala** por anúncio e **Temperatura** por oferta (§8) | P0 |
| RF-603 | Aba Quentes ordenada por temperatura, com filtros de país, nicho, checkout, mídia e período | P0 |
| RF-604 | Exibir **o porquê** da nota (decomposição por sinal) e o **nível de confiança** | P0 |
| RF-605 | Pesos do score ajustáveis em tela de configuração | P1 |
| RF-606 | Marcar "quente / não era quente" para calibrar os pesos com o tempo | P2 |

### M7 — Biblioteca e Dossiê 360°
Base: [[interface-biblioteca-e-modal-produto]] e [[filtros-e-metricas-chave]].
| ID | Requisito | Prio |
| :--- | :--- | :--- |
| RF-701 | Grade de cards com pré-visualização, temperatura, variações, dias ativo, checkout | P0 |
| RF-702 | Busca textual em copy, título, página e domínio | P0 |
| RF-703 | Filtros: país, status, dias ativo, variações, mídia, CTA, checkout, VSL, temperatura, origem | P0 |
| RF-704 | **Receitas salvas** de filtros (as três receitas da wiki vêm pré-cadastradas) | P1 |
| RF-705 | Dossiê: player, download, copies com botão copiar, criativos irmãos, funil, linha do tempo de snapshots, link para a página e para o anúncio na biblioteca oficial | P0 |
| RF-706 | Atalhos de busca de fornecedor por imagem (AliExpress, CJ) | P2 |

### M8 — Esteira de Testes e Organização
| ID | Requisito | Prio |
| :--- | :--- | :--- |
| RF-801 | Kanban: Minerado → Em análise → Criativos prontos → Subido → Validado / Descartado | P1 |
| RF-802 | Cartão vinculado à **oferta** (não ao anúncio), com notas e prioridade | P1 |
| RF-803 | Pastas e etiquetas por nicho; favoritos | P1 |

### M9 — Inteligência Artificial
| ID | Requisito | Prio |
| :--- | :--- | :--- |
| RF-901 | Análise do criativo: gancho, ângulo, promessa, prova, oferta, CTA | P2 |
| RF-902 | Geração de variações de copy e ganchos a partir do anúncio modelo | P2 |
| RF-903 | Classificação automática de nicho | P2 |
| RF-904 | Camada de IA **independente de fornecedor**, com custo por chamada registrado. Fornecedor padrão: **DeepSeek** (API compatível com o formato da OpenAI), chave guardada em arquivo de configuração local | P2 |
| RF-905 | A IA é **apoio opcional**: o app funciona inteiro com a IA desligada ou sem chave configurada | P2 |
| RF-906 | Tradução e resumo de anúncios em inglês e espanhol para português | P2 |

### M10 — Extensão Chrome (opcional)
Base: [[extensao-chrome-captura-feed]].
| ID | Requisito | Prio |
| :--- | :--- | :--- |
| RF-1001 | Botão "Salvar no meu AdSpy" em anúncios da biblioteca oficial e do feed | P2 |
| RF-1002 | Captura de métricas sociais do feed | P2 |
| RF-1003 | Modo somente anúncios e rolagem automática, **desligados por padrão** | P2 |

---

## 7. Requisitos Não Funcionais

| ID | Requisito |
| :--- | :--- |
| RNF-01 | Sobe com um único comando (Docker Compose) em Windows 11 e em VPS Linux |
| RNF-02 | Dashboard acessível só em rede local ou atrás de login; nenhuma porta de banco exposta |
| RNF-03 | Segredos apenas em `.env`, nunca versionados (a wiki hoje traz senha de exemplo no compose; trocar) |
| RNF-04 | Backup diário automático do banco; restauração testada |
| RNF-05 | Falha em um worker não derruba coleta nem dashboard; tarefas com repetição e tempo limite |
| RNF-06 | Painel de saúde: última coleta, taxa de erro, fila pendente, uso de disco |
| RNF-07 | Interface em português do Brasil, responsiva, tema escuro |
| RNF-08 | Capacidade alvo: 200 mil anúncios, 5 milhões de linhas de snapshot, 50 GB de mídia |
| RNF-09 | Coletor desacoplado: trocar a estratégia de coleta não exige mudar banco nem interface |

---

## 8. Algoritmo de Score v2

Substitui a fórmula de [[algoritmo-deteccao-escala-em-alta]].

### 8.1 Dois níveis
- **Score do Anúncio (0–100)**: quão validado é aquele criativo.
- **Temperatura da Oferta (0–100 °C)**: quão forte é o empurrão recente naquela oferta. É o que alimenta a aba Quentes.

### 8.2 Sinais
| Sinal | Nível | Cálculo | Peso base |
| :--- | :--- | :--- | :--- |
| Longevidade | anúncio | curva por faixas da wiki (mantida), sobre dias ativo | 25 |
| Variações ativas | anúncio | `min(100, 100 × ln(1 + C) / ln(31))` → C=1: 20 · C=3: 40 · C=8: 64 · C=15: 81 · C=30: 100 | 25 |
| Crescimento 7 dias | oferta | variação percentual de anúncios ativos entre hoje e 7 dias atrás, limitada a 0–100 | 25 |
| Velocidade 72 h | oferta | `min(100, novos_anúncios_72h × 20)` | 15 |
| Engajamento diário | anúncio | fórmula da wiki, só quando houver dado | 10 |

### 8.3 Regras
1. **Renormalização**: sinal ausente sai da conta e os pesos restantes são redistribuídos proporcionalmente.
2. **Confiança**: alta (≥ 7 dias de snapshots e ≥ 3 anúncios), média, baixa. Exibida ao lado da nota.
3. **Partida a frio**: nos primeiros 7 dias do sistema não há crescimento medido; a aba Quentes mostra aviso e usa só os sinais disponíveis.
4. **Temperatura da oferta** = 60% do crescimento e velocidade da oferta + 40% do melhor score de anúncio da oferta.
5. **Trava de relevância**: oferta com menos de 3 anúncios ativos não passa de 74 °C.
6. **Sem multiplicador tecnológico** (ver correção 7 em §5).

### 8.4 Faixas (mantidas)
| Faixa | Rótulo |
| :--- | :--- |
| 90–100 | Fervendo |
| 75–89 | Muito quente |
| 50–74 | Aquecendo / validado |
| 0–49 | Em teste |

---

## 9. Dados

### 9.1 Mudanças sobre [[modelagem-banco-de-dados]]
| Mudança | Motivo |
| :--- | :--- |
| Nova tabela `offers` (domínio, caminho normalizado, título, preço, temperatura, confiança) | Calor é medido por oferta |
| Nova tabela `ad_snapshots` (anúncio, data, ativo, variações, plataformas) | Histórico e crescimento |
| Nova tabela `entity_daily_stats` (anunciante ou oferta, data, ativos, novos, criativos distintos) | Gráficos e diff |
| Nova tabela `competitors` + `competitor_pages` | Watchlist |
| Nova tabela `tracked_keywords` (termo, país, nicho, frequência, ativo) | Coleta dirigida |
| Nova tabela `scrape_runs` | Auditoria e saúde |
| Nova tabela `media_assets` (hash perceptual, caminho, tamanho, duração) | Um anúncio pode ter várias mídias; deduplicação |
| Nova tabela `tech_signatures` | Assinaturas editáveis |
| `ads`: adicionar `country`, `headline`, `publisher_platforms`, `offer_id`, `first_seen_at`, `last_seen_at`, `score_breakdown` | Filtros e explicabilidade |
| `ads.start_date` passa a aceitar nulo | Anúncio vindo da extensão não tem data de início |
| `landing_pages`: adicionar `price`, `currency`, `cloaker_suspect` | Dossiê |
| `test_pipeline` aponta para `offer_id` | Testa-se a oferta, não um anúncio isolado |
| Particionar `ad_snapshots` por mês | Volume |

### 9.2 Retenção
- Anúncios e ofertas: indefinida.
- Snapshots: 180 dias diários, depois semanais.
- Mídia fria (score < 50, sem favorito, inativa há 60 dias): removível pela cota.

### 9.3 Dados pessoais
Armazenar apenas dados de **anunciantes e páginas comerciais**. Não guardar nomes, perfis ou textos de comentários de usuários; do engajamento, só contagens.

### 9.4 O que não existe publicamente
Gasto, impressões, CTR, ROAS e pedidos de anúncios comerciais no Brasil **não são publicados**. Tudo que o sistema mostrar nessa linha é inferência e deve ser rotulado como tal.

---

## 10. Arquitetura e Stack

Mantém a base de [[arquitetura-sistema-proprio]] e [[stack-tecnologica-recomendada]], com simplificações para uso pessoal.

| Camada | Decisão | Observação |
| :--- | :--- | :--- |
| Backend | Python 3.11+ e FastAPI | Mantido |
| Coleta | Navegador automatizado para iniciar sessão + cliente HTTP com impressão digital de navegador para paginar | Ajustado conforme correção 1 |
| Banco | PostgreSQL 16 com busca textual e trigramas | Mantido; sem motor de busca separado |
| Fila | Redis + ARQ | Mais leve que Celery |
| Agendador | Tarefas agendadas do próprio ARQ | Sem serviço extra |
| Mídia | Disco local por padrão; bucket compatível com S3 opcional | ffmpeg para miniaturas |
| Frontend | Next.js 15, Tailwind, shadcn/ui, React Query | Mantido |
| IA | Camada abstrata, fornecedor configurável; **DeepSeek** como padrão | Opcional, fase 6; custo por uso, baixo |
| Alertas | E-mail via SMTP | Resumo diário |
| Implantação | Docker Compose **no PC** | VPS pessoal já existente fica como plano B |

**Custo estimado**: R$ 0 rodando no PC. A VPS já existe; proxy residencial por consumo só se houver bloqueio (R$ 25–50/mês).

---

## 11. Fases de Entrega

Reordenado em relação a [[roadmap-desenvolvimento-mvp]]: o valor principal (concorrentes e quentes) vem antes, e a extensão vai para o fim.

| Fase | Entrega | Módulos | Estimativa | Critério de saída |
| :--- | :--- | :--- | :--- | :--- |
| **0 — Spike** | Provar a coleta: consulta, campos, paginação, limites reais | M1 (protótipo) | 2–4 dias | 500 anúncios do Brasil coletados deslogado, com variações e URL de destino |
| **1 — Fundação** | Docker, banco, API, coletor por palavra-chave e por página, execuções agendadas | M1, M2 | 1–2 semanas | Coleta diária automática rodando 5 dias seguidos |
| **2 — Concorrentes** | Watchlist, snapshots, diff, painel do concorrente | M2, M3 | 1 semana | US-01 e US-02 aceitas |
| **3 — Funil e Mídia** | Enriquecimento, arquivo de criativos, ofertas | M4, M5, RF-601 | 1–2 semanas | 85% dos anúncios com funil identificado |
| **4 — Dashboard e Quentes** | Biblioteca, filtros, dossiê, score v2, aba Quentes | M6, M7 | 2 semanas | US-03 a US-06 aceitas |
| **5 — Operação** | Esteira, pastas, receitas, alertas por e-mail, painel de saúde | M8, RF-305 | 1 semana | Uso diário sem intervenção manual |
| **6 — Inteligência** | IA, hash perceptual, transcrição, estimativa Shopify | M9, RF-503/505 | contínuo | — |
| **7 — Extensão** | Botão salvar e captura social | M10 | opcional | — |

**MVP = fases 0 a 4** (cerca de 6 a 8 semanas em ritmo de projeto pessoal).

---

## 12. Riscos e Mitigações

| Risco | Prob. | Impacto | Mitigação |
| :--- | :--- | :--- | :--- |
| Meta muda a consulta interna e a coleta quebra | Alta | Alto | Coletor isolado atrás de interface, JSON bruto salvo, teste de fumaça a cada execução, aviso por e-mail quando a coleta falha. Sem contingência terceirizada: enquanto o coletor não for consertado, **não há dados novos** |
| Bloqueio de IP por volume | Média | Médio | Ritmo humano, teto diário, parada automática; trocar a saída para a VPS ou proxy (RF-107) |
| PC desligado gera buracos no histórico | Alta | Médio | Recuperação de atraso (RF-109) e tolerância a lacunas (RF-205); migrar coleta para a VPS se os buracos atrapalharem |
| Bloqueio da conta pessoal do Facebook | Média (se usar extensão) | Alto | Coleta principal deslogada; extensão opcional e com conta secundária |
| Termos de uso e base legal | — | Médio | Só dados públicos, acesso deslogado, uso pessoal, sem redistribuição. A decisão *Meta v. Bright Data* (EUA, 2024) foi favorável à coleta deslogada de dado público, mas **não é garantia no Brasil** nem impede bloqueios técnicos |
| Direitos autorais dos criativos | — | Médio | Arquivo para estudo; não republicar criativo de terceiro |
| Score aponta falsos quentes | Média | Médio | Decomposição visível, confiança, calibração manual (RF-606) |
| Disco enche com vídeos | Média | Baixo | Download seletivo e cota (RF-501, RF-504) |
| Escopo cresce e o MVP não sai | Alta | Alto | Fases com critério de saída; P2 só depois do MVP em uso |

---

## 13. Decisões Tomadas (28/09/2026)

| Tema | Decisão | Impacto |
| :--- | :--- | :--- |
| Países | **Brasil, Estados Unidos e América Latina** (MX, AR, CO, CL, PE na carga inicial; lista configurável) | Palavras-chave em pt, en e es; assinaturas de checkout da região (RF-110, RF-408) |
| Onde roda | **Somente no PC**, via Docker | Coleta só acontece com o PC ligado; exige recuperação de atraso e tolerância a dias sem snapshot (RF-109, RF-205) |
| Foco | **Dropshipping físico e infoproduto** | Receitas e assinaturas dos dois mundos já na v1 |
| Alertas | **E-mail** (resumo diário) | RF-305 |
| Coleta | **100% própria**, sem provedor terceirizado | RF-107 passa a ser troca de saída de rede, não de fornecedor |
| VPS | Disponível como **plano B** | Usada só se o IP residencial for bloqueado ou se for preciso coleta 24 h |
| IA | **DeepSeek integrado**, como apoio opcional | RF-904 a RF-906; o app funciona sem ela |
| Modelo de referência | Pesquisa em [[como-a-adminer-funciona]] confirmou: a Adminer trabalha com anúncios públicos bem organizados, sem dado secreto | A primeira versão da aba Quentes pode ordenar só por **quantidade de criativos e de anúncios ativos por produto**; o Score v2 entra depois como refinamento |

### Ainda em aberto
1. **Tamanho da watchlist**: quantos concorrentes na carga inicial? Padrão assumido: até 20 concorrentes, configurável.
2. **Palavras-chave iniciais por nicho**: a lista da wiki ([[extracao-meta-ads-library]]) cobre só português; falta a versão em inglês e espanhol.

---

## 14. Fontes da Pesquisa (28/09/2026)

**Adminer**
- [Como minerar produtos dentro da Adminer](https://adminer.crisp.help/pt/article/como-minerar-os-produtos-dentro-da-adminer-3yov1n/)
- [Adminer — Trends, planos e funcionalidades](https://adminer.pro/trends)
- [Como minerar com o Adminer Extractor](https://adminer.crisp.help/pt/article/como-minerar-com-o-adminer-extractor-1kaiz6f/)

**Biblioteca de Anúncios e API**
- [Meta Ad Library API Limitations: 7 Walls in 2026](https://adlibrary.com/posts/meta-ad-library-api-limitations)
- [Meta Ad Library tools — Transparency Center](https://transparency.meta.com/researchtools/ad-library-tools/)
- [Meta Ad Library API: what it returns, and the commercial gap](https://www.adlemur.com/research/meta-ad-library-api)

**Coleta e detecção de escala**
- [Meta Ad Library — Competitor Ad Scaling Tracker (Apify)](https://apify.com/xtracto/meta-ad-library-tracker)
- [Facebook Ads Library Scraper v2 (Apify)](https://apify.com/prodiger/facebook-ads-library-scraper-v2)
- [Facebook Ad Library Scraper — curious_coder (Apify)](https://apify.com/curious_coder/facebook-ads-library-scraper)
- [Facebook Ads Library Scraper oficial (Apify)](https://apify.com/apify/facebook-ads-scraper)

**Mercado**
- [Top 7 Best Meta/Facebook Adspy Tools Compared 2026](https://www.trendtrack.io/blog-post/best-meta-adspy-tool)
- [Top Shopify Sales Trackers 2026](https://www.wetracked.io/post/top-10-shopify-sales-trackers-shop-hunter-dropshipio-unispy-koala-inspector-commerce-inspector-ppspy-niche-scraper-uuspy-spysales-zik-analytics)

**Legal**
- [Court Rules Meta's Terms Do Not Prohibit Scraping of Public Data (Zyte)](https://www.zyte.com/blog/california-court-meta-ruling/)
- [Meta Ad Library Scraping & Terms of Service 2026](https://admakeai.com/blog/meta-ad-library-scraping-terms-of-service)

---

## 15. Conexões na Wiki

- Produto de referência: [[o-que-e-o-adminer-pro]] · [[funcionalidades-e-recursos]] · [[engenharia-reversa-adminer]]
- Regras de mineração: [[filtros-e-metricas-chave]]
- Arquitetura: [[arquitetura-sistema-proprio]] · [[stack-tecnologica-recomendada]]
- Coleta: [[extracao-meta-ads-library]] · [[extensao-chrome-captura-feed]]
- Score: [[algoritmo-deteccao-escala-em-alta]]
- Funil: [[enriquecimento-funil-e-checkout]]
- Interface: [[interface-biblioteca-e-modal-produto]]
- Dados: [[modelagem-banco-de-dados]]
- Execução: [[roadmap-desenvolvimento-mvp]] · [[scripts-e-snippets-de-codigo]]
- Fontes: [[links-e-fontes-pesquisadas]]
- Índice: [[index]]
