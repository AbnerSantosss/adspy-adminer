---
tipo: analise
status: v2
atualizado: 2026-10-04
tags: [plano, analise, decisoes, criativos-campeoes, arquitetura]
fontes: [wiki-completa, spike/saida, prd-adspy-proprio]
---

# Análise Crítica e Decisões v2

Revisão de tudo o que existe no projeto em 04/10/2026, feita antes de escrever os planos de execução. Esta página diz **o que está bom, o que estava errado ou faltando e o que muda**. Onde esta página e o [[prd-adspy-proprio]] divergirem, **vale esta página** e os planos derivados dela ([[plano-backend]], [[plano-frontend]], [[plano-de-implementacao]]).

---

## 1. O que temos hoje

| Item | Situação | Avaliação |
| :--- | :--- | :--- |
| [[prd-adspy-proprio]] v1.2 | Requisitos por módulo, score v2, fases | Bom como lista de requisitos. Fraco como guia de execução: não tem estrutura de código, contrato de API nem telas |
| [[como-a-adminer-funciona]] | Pesquisa nas fontes oficiais | Sólida. Confirma que o núcleo é anúncio público bem organizado |
| [[resultado-fase-0-coleta]] | 501 anúncios do Brasil sem login | Prova que a coleta funciona. Os dados brutos em `spike/saida/` servem de base de teste |
| `spike/coleta_teste.py` | Script de teste | Lógica de coleta correta e reaproveitável. Não grava em banco, não agenda, não detecta bloqueio |
| Páginas antigas de arquitetura, banco, interface e snippets | Escritas antes do teste real | Desatualizadas. Ficam como histórico; **não usar como base de código** |

---

## 2. Os sete problemas encontrados

### 2.1 O objetivo real não estava no centro
O pedido é **modelar criativos campeões de vendas**. O PRD trata o criativo como detalhe de um anúncio e deixa a parte de modelagem (análise do criativo, transcrição, roteiro) para a Fase 6, como opcional. Com isso, o MVP entregaria um catálogo de anúncios, não uma ferramenta de modelagem.

**Decisão**: o criativo passa a ser a entidade central e a **Bancada de Modelagem** entra no MVP. Ver [[criativos-campeoes-e-modelagem]].

### 2.2 Falta a entidade "Criativo"
A Adminer mede escala com três níveis: **produto → criativos → anúncios por criativo**. O PRD só tem anúncio e oferta. Na coleta, um criativo é o grupo que a Meta chama de `collation_id`, e o `collation_count` é a quantidade de anúncios daquele criativo.

**Decisão**: criar a tabela `creatives`. Snapshots, selo, nota, mídia e análise ficam no criativo. O anúncio individual vira registro de apoio.

### 2.3 A busca por palavra-chave traz muito lixo
Medido nos 501 anúncios do teste ("pagamento na entrega", Brasil):

| Destino do anúncio | Quantidade | Serve para mineração? |
| :--- | ---: | :--- |
| WhatsApp | 217 (43%) | Não. Negócio local, sem página |
| Instagram ou Facebook | ~130 (26%) | Não |
| Google Play | 37 (7%) | Não |
| Catálogo de grande varejista (DPA) | 24 (5%) | Não |
| **Site próprio** (loja ou página de venda) | **~90 (18%)** | **Sim** |

Sem um filtro de qualificação, a biblioteca fica 80% poluída e o disco enche de miniaturas inúteis.

**Decisão**: três mecanismos novos.
1. **Classificação de destino** na entrada: cada anúncio recebe um tipo (`site`, `whatsapp`, `social`, `app`, `marketplace`, `sem_link`). Só `site` segue para funil, produto, mídia e nota. O resto fica guardado, mas escondido por padrão.
2. **Rendimento por palavra-chave**: o sistema mede quantos anúncios qualificados cada termo trouxe, para o usuário cortar termos ruins.
3. **Bola de neve por página**: quando uma página aparece com criativo qualificado e funil de venda detectado, ela passa a ser **acompanhada automaticamente** (coleta completa da página). A palavra-chave serve para descobrir; a página serve para acompanhar.

### 2.4 Não dá para saber quando um anúncio foi pausado só pela busca
Um anúncio que não aparece na busca por palavra-chave pode ter sido pausado ou só ter saído da lista. A única prova de pausa é ele sumir de uma **coleta completa da página do anunciante**.

**Decisão**: o status "pausado" só é gravado depois de uma coleta de página marcada como completa. Criativos de páginas não acompanhadas ficam com status "visto pela última vez em tal dia".

### 2.5 As miniaturas também expiram
O PRD manda baixar só a mídia dos anúncios importantes e deixar "miniatura" para os demais. Mas a miniatura é um link da Meta que também expira. Em poucas semanas a grade ficaria cheia de imagens quebradas.

**Decisão**: baixar a miniatura de **todo criativo qualificado** logo após a coleta (arquivo pequeno). Vídeo completo continua seletivo.

### 2.6 Peças demais para um app de uso pessoal
O PRD pede Redis, ARQ, Next.js 15 e PostgreSQL. Para um usuário, em um PC, isso é mais do que o necessário e aumenta a chance de a IA executora errar na montagem.

**Decisão**:

| Peça | PRD | Agora | Motivo |
| :--- | :--- | :--- | :--- |
| Banco | PostgreSQL 16 | **Mantido** | Busca por texto, filtros combinados, volume |
| Fila | Redis + ARQ | **Tabela `jobs` no próprio PostgreSQL** | Uma peça a menos. O volume é de centenas de tarefas por dia, não milhões |
| Agendador | ARQ | **Coluna `next_run_at` + laço no worker** | A recuperação de atraso (RF-109) sai de graça: tudo que venceu roda ao ligar o PC |
| Frontend | Next.js 15 | **Vite + React + TypeScript** | Não precisa de renderização no servidor. Vira arquivos estáticos servidos pela própria API |
| Contêineres | 5 ou 6 | **4**: banco, API, worker de coleta, worker geral | Menos coisa para quebrar |
| Particionar snapshots | Sim | **Não** | 5 milhões de linhas não justificam. Rever se passar de 50 milhões |

### 2.7 A interface só chegava na Fase 4
Pelo PRD, o usuário passaria semanas sem ver nada na tela.

**Decisão**: fatias verticais. A Fase 1 já termina com uma tela simples listando criativos reais. Cada fase seguinte entrega algo visível.

---

## 3. O que continua valendo do PRD

- Só dados públicos, coleta deslogada, uso pessoal, sem serviço terceirizado.
- Países: BR, US, MX, AR, CO, CL, PE.
- Roda no PC com Docker; VPS como plano B.
- Foco em dropshipping físico e infoproduto.
- Resumo diário por e-mail.
- IA DeepSeek opcional: o app funciona sem chave.
- As nove correções da §5 do PRD (variações ativas, API oficial fora, sem multiplicador tecnológico etc.).
- Extensão do Chrome por último e opcional.
- O que não existe publicamente (gasto, impressões, vendas) não é mostrado nem estimado.

---

## 4. Requisitos do PRD que mudam de prioridade

| Requisito | Antes | Agora | Motivo |
| :--- | :--- | :--- | :--- |
| RF-901 Análise do criativo por IA | P2 | **P0 (Fase 4)** | É o objetivo do projeto |
| RF-902 Variações de copy e roteiro | P2 | **P1 (Fase 4)** | Idem |
| RF-505 Transcrição do vídeo | P2 | **P0 (Fase 4)** | Sem transcrição não há análise de vídeo |
| RF-503 Hash perceptual | P1 | **P0 (Fase 3)** | Mesmo criativo usado por várias páginas é o sinal mais forte de campeão em dropshipping |
| RF-906 Tradução para português | P2 | **P1 (Fase 4)** | Necessário para modelar criativos dos EUA e LATAM |
| RF-405 Navegador para ler a página de venda | P1 | **P0 (Fase 3)**, só para produtos qualificados | Gera a captura de tela da página, que entra no dossiê |
| RF-204 Compactação de snapshots | P1 | P2 | Volume não exige |
| Novo: exportar ficha do criativo em `.md` | — | **P0 (Fase 4)** | O usuário trabalha no Obsidian |
| Novo: coleções (swipe file) | P1 em M8 | **P0 (Fase 4)** | Parte do fluxo de modelagem |

---

## 5. Hipóteses técnicas ainda não provadas

Cada uma tem uma tarefa de verificação no [[plano-de-implementacao]]. Nenhuma deve ser tratada como fato antes do teste.

| # | Hipótese | Se for falsa |
| :--- | :--- | :--- |
| H1 | A coleta com Playwright funciona **dentro do contêiner Linux** igual funcionou no Windows | Rodar o worker de coleta direto no Windows, fora do Docker, apontando para o banco do contêiner |
| H2 | O `collation_id` é estável de um dia para o outro | Usar chave alternativa: página + texto normalizado + hash da mídia |
| H3 | A resposta traz um indicador de fim de lista (`page_info.has_next_page`) | Manter a regra do teste: 8 rolagens seguidas sem anúncio novo |
| H4 | Os links de vídeo e miniatura duram pelo menos algumas horas | Baixar miniatura dentro da própria tarefa de coleta |
| H5 | A busca aceita `country=ALL` na coleta por página | Coletar a página uma vez por país de interesse |
| H6 | Dá para coletar cerca de 15 mil anúncios por dia sem bloqueio | Reduzir teto, espaçar coletas, usar a VPS como saída |
| H7 | Buscar por pegadas de plataforma (ex.: nome de checkout no texto ou no domínio exibido) melhora o rendimento | Ficar só com termos de oferta e a bola de neve por página |

---

## 6. Riscos novos (somam-se aos do PRD §12)

| Risco | Mitigação |
| :--- | :--- |
| Biblioteca poluída por anúncio local | Classificação de destino + rendimento por termo + bola de neve (§2.3) |
| Páginas acompanhadas crescem sem limite e a coleta diária não cabe no dia | Teto de páginas automáticas (padrão 150), fila por prioridade, orçamento diário de anúncios |
| Transcrição lenta no PC | Só para criativos com selo "validado" ou superior, ou sob pedido; modelo pequeno em CPU |
| IA analisa mal sem ver o vídeo (DeepSeek só lê texto) | A análise usa transcrição + copy + texto da página; o storyboard de quadros é para o olho humano. Deixar isso claro na tela |
| Selo de campeão engana | Regras simples e visíveis, limites editáveis, botão "não era campeão" |

---

## 7. Conexões na Wiki

- Método e conceito: [[criativos-campeoes-e-modelagem]]
- Planos: [[plano-backend]] · [[plano-frontend]] · [[plano-de-implementacao]]
- Base: [[prd-adspy-proprio]] · [[como-a-adminer-funciona]] · [[resultado-fase-0-coleta]]
- Retomada: [[estado-atual]]
