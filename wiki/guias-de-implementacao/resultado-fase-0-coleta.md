---
tipo: resultado
atualizado: 2026-09-28
tags: [fase-0, spike, coleta, meta-ad-library, graphql, playwright]
fontes: [teste-proprio-2026-09-28]
---

# Resultado da Fase 0: Teste de Coleta na Biblioteca de Anúncios

Teste feito em 28/09/2026 no PC do usuário, **sem login no Facebook** e sem proxy. Script: `spike/coleta_teste.py`. Saídas brutas e resumidas em `spike/saida/`.

**Conclusão: a coleta funciona.** O critério de saída do [[prd-adspy-proprio]] (500 anúncios do Brasil, sem login, com variações e link de destino) foi cumprido.

---

## 1. Números

| Teste | Termo | Anúncios | Tempo | Variações preenchidas | Link de destino | Erros de rede |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| BR | frete grátis | 80 | 18 s | 29% | 100% | 0 |
| **BR** | **pagamento na entrega** | **501** | **148 s** | **92%** | **98%** | **0** |
| US | free shipping | 100 | ~40 s | 57% | 100% | 0 |
| MX | pago contra entrega | 107 | ~40 s | 78% | 87% | 0 |
| BR, por concorrente | página "Varejo Original" | 42 (todos os ativos) | ~35 s | ver nota | 76% | 0 |

**Nota sobre a busca por concorrente** (`view_all_page_id=<id>&search_type=page`): funciona e para sozinha quando acabam os anúncios. A Meta devolve **todos os membros de cada grupo**, e só o primeiro traz o `collation_count`; os demais vêm com o mesmo `collation_id` e contagem vazia. A soma confere: grupos de 17 + 12 + 10 + 3 = 42 anúncios. Regra para o coletor: **o tamanho do grupo é o maior `collation_count` entre os anúncios com o mesmo `collation_id`**.

No teste principal: 328 anunciantes diferentes, 420 grupos de anúncios, 140 anúncios com mais de uma variação, maior grupo com 48 variações. Ritmo de cerca de 200 anúncios por minuto.

## 2. Como funciona (confirmado)

1. O navegador automatizado abre `facebook.com/ads/library/?...&country=BR&q=<termo>`.
2. A página responde com código 403, mas **carrega normalmente** e já traz os primeiros 30 anúncios embutidos no HTML.
3. Ao rolar a página, ela chama a consulta interna **`AdLibrarySearchPaginationQuery`** em `/api/graphql/`, que devolve de 20 a 30 anúncios por vez.
4. O script lê essas respostas e guarda os anúncios. Não é preciso montar tokens na mão: o navegador cuida disso.

O endpoint antigo `async/search_ads`, citado em [[extracao-meta-ads-library]], **não foi usado pela página**. Fica como histórico.

## 3. Estrutura dos dados

Caminho na resposta: `search_results_connection.edges[].node.collated_results[]`. Cada item é um anúncio.

| Campo | O que é | Preenchido |
| :--- | :--- | :--- |
| `ad_archive_id` | Identificador do anúncio | Sempre |
| `collation_id` / `collation_count` | Grupo de anúncios quase idênticos e tamanho do grupo ("variações ativas") | Quase sempre; **vazio em anúncios de catálogo** |
| `page_id`, `page_name` | Anunciante | Sempre |
| `start_date` | Início da veiculação (segundos desde 1970) | Sempre |
| `publisher_platform` | Facebook, Instagram, Messenger, Audience Network | Sempre |
| `snapshot.link_url` | Link de destino | ~98% (carrossel pode trazer o link em `cards[]`) |
| `snapshot.body.text` | Texto do anúncio | ~99% |
| `snapshot.title`, `cta_text`, `caption` | Título, botão, domínio exibido | Quase sempre |
| `snapshot.videos[]`, `images[]`, `cards[]` | Mídia | Conforme o formato |
| `snapshot.display_format` | VIDEO, IMAGE, DCO, CAROUSEL, DPA, MULTI_IMAGES | Sempre |
| `snapshot.page_like_count` | **Curtidas da página do anunciante** | Sempre |
| `snapshot.brazil_tax_id` | CNPJ do anunciante | Raro |
| `spend`, `reach_estimate`, `impressions_with_index` | Gasto, alcance, impressões | **Sempre vazio** fora da UE (esperado) |

## 4. O que aprendemos

- **Anúncios de catálogo (formato `DPA`) não têm contagem de variações.** São quase sempre de grandes varejistas (Shopee, Mercado Livre, AliExpress, SHEIN). O coletor deve **descartar ou separar** esses anúncios, porque não interessam para mineração.
- **O termo de busca muda muito a qualidade.** "frete grátis" trouxe principalmente marketplaces; "pagamento na entrega" trouxe lojas menores e dropshipping. A lista de termos precisa ser escolhida com cuidado e medida.
- **Muitos anúncios levam para o WhatsApp** (`api.whatsapp.com/send`), sobretudo em pagamento na entrega. Nesses casos não há página para analisar; o enriquecimento de funil deve marcar "funil WhatsApp" e seguir.
- **Curtidas da página** servem como sinal de tamanho do anunciante (não substitui curtidas do anúncio, que continuam fora).
- **Variações do mesmo grupo aparecem repetidas** na lista, cada uma com seu `ad_archive_id`. Para contar escala, agrupar por `collation_id` e usar o `collation_count`.
- A página devolve 403 no carregamento, mas os dados chegam. Se um dia os dados pararem de chegar, esse é o primeiro ponto a checar.

## 5. Ainda não testado

- Coletas longas (milhares de anúncios seguidos) e repetidas no mesmo dia, para achar o limite antes de bloqueio.
- Download dos vídeos e validade dos links de mídia.
- Outros países da LATAM (AR, CO, CL, PE).

## 6. Conexões na Wiki

- Requisitos: [[prd-adspy-proprio]] (M1 e §11)
- Detalhes antigos da coleta: [[extracao-meta-ads-library]]
- Como a Adminer trabalha: [[como-a-adminer-funciona]]
- Ponto de retomada: [[estado-atual]]
