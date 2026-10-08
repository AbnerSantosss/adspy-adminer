---
tipo: analise
atualizado: 2026-09-28
tags: [adminer, fontes-de-dados, biblioteca-de-anuncios, extensao, quentes, pesquisa]
fontes: [adminer.crisp.help, adminer.pro, chrome-web-store]
---

# Como a Adminer Funciona (apurado nas fontes oficiais)

Pesquisa feita em 28/09/2026 na central de ajuda, no site e na página da extensão da Adminer. Esta página substitui as suposições de [[engenharia-reversa-adminer]] naquilo que as fontes oficiais confirmam ou desmentem.

**Tese testada**: a Adminer não faz nada especial; varre anúncios públicos e entrega bem apresentado.

**Resultado**: a tese está **certa no essencial**. Não há dado secreto nem acesso privilegiado à Meta. O produto é coleta de anúncios públicos + organização + boa apresentação. O único ajuste: a fonte não é só a Biblioteca de Anúncios, porque curtidas e comentários não existem nela.

---

## 1. O que a própria Adminer diz

| Parte do produto | O que é, segundo a Adminer | Situação |
| :--- | :--- | :--- |
| **Extensão Adminer Extractor** | "Usa seu perfil do Facebook para minerar anúncios". Esconde posts orgânicos do feed, rola sozinha e salva os anúncios. 60 mil usuários, versão 10.5 | Confirmado |
| **Biblioteca Premium** | Anúncios "pré-minerados" pela empresa, cerca de 10 mil novos por dia, de Facebook, Instagram e TikTok. "Você não fica dependente da entrega do seu Facebook" | Confirmado |
| **Produtos Quentes** | Produto está escalado quando tem "um ou mais criativos com muitos anúncios associados". Mostra quantidade de criativos e de anúncios ativos, preço e gráfico | Confirmado |
| **Medida de escala** | "Quanto mais criativos e anúncios um produto tiver em execução, mais escalado ele está", usando a **Biblioteca de Anúncios do Facebook** como referência | Confirmado |
| **Temperatura** | Régua de 0 a 150 graus. Faixas: testando 0 a 10, escalando 11 a 100, escalado 101 ou mais | Confirmado; **fórmula não divulgada** |
| **Dias ativos** | Contados desde a primeira veiculação; pausa e reativação do mesmo criativo não zeram a conta; mudança de texto, imagem ou título vira criativo novo | Confirmado |
| **Filtros da Biblioteca Premium** | Curtidas, comentários, compartilhamentos, plataforma, tecnologia, player de vídeo, checkout, dias ativos, impressões (Diamond) | Confirmado |
| **Adminer Trends** | Visitas, dispositivos, canais, páginas mais vistas, gênero, idade, país, termos pagos | Confirmado; **fonte não divulgada** |
| **Vendas (DropLatam)** | Contador de vendas só para algumas lojas de contraentrega | Confirmado; **método não divulgado** |

## 2. De onde vem cada dado

| Dado | Origem | Certeza |
| :--- | :--- | :--- |
| Criativo, texto, página, data de início, quantidade de anúncios por criativo | Biblioteca de Anúncios da Meta (pública) | Alta |
| Curtidas, comentários, compartilhamentos | Post do anúncio no feed. A Biblioteca de Anúncios **não mostra** esses números, então eles só podem vir do feed (extensão dos usuários ou perfis da própria empresa) | Alta (por eliminação) |
| Anúncios do TikTok | Biblioteca pública de anúncios do TikTok | Provável |
| Checkout, player de vídeo, tecnologia, preço | Leitura da página de destino do anúncio | Alta |
| Visitas, idade, gênero, termos pagos (Trends) | Formato idêntico ao de provedores de estimativa de tráfego, como Similarweb. Provavelmente dado comprado de terceiro | Suposição |
| Contador de vendas | Provavelmente número exposto pela própria loja | Suposição |
| Impressões | Não explicado. A Meta só publica alcance de anúncios comerciais para União Europeia e Reino Unido | Desconhecido |

## 3. O que isso muda no nosso projeto

1. **O caminho simples está certo.** O núcleo do nosso app é o mesmo da Adminer: varrer a Biblioteca de Anúncios, agrupar por produto, contar criativos e anúncios, ler a página de destino e mostrar bem.
2. **A aba Quentes pode começar simples.** A Adminer mede escala por quantidade de criativos e de anúncios ativos por produto, acompanhada ao longo do tempo. Esses dois números já saem da nossa coleta. O Score v2 do PRD continua valendo, mas a primeira versão pode ordenar só por esses dois números.
3. **Curtidas e comentários ficam de fora do início.** Só vêm do feed com conta logada (extensão). Continuam como item opcional da última fase.
4. **Tráfego, vendas e impressões ficam de fora.** Dependem de dado comprado ou de fonte não pública. Já estavam fora do escopo no PRD.
5. **Nosso ganho não é volume.** A Adminer guarda mais de 135 milhões de anúncios para atender milhares de clientes. Nós só precisamos dos nichos, países e concorrentes do usuário.

## 4. Fontes

- [Funcionalidades da plataforma](https://adminer.crisp.help/pt/category/funcionalidades-da-plataforma-1bncg6z/)
- [Quais são as funcionalidades de mineração](https://adminer.crisp.help/pt/article/quais-sao-as-funcionalidades-de-mineracao-quais-sao-suas-diferencas-lbarzr/)
- [Biblioteca Premium](https://adminer.crisp.help/pt/article/biblioteca-premium-7lhin6/)
- [Produtos Quentes](https://adminer.crisp.help/pt/article/produtos-quentes-1k258cg/)
- [Como saber se um produto está escalando](https://adminer.crisp.help/pt/article/como-saber-se-um-produto-esta-escalando-pela-quantidade-de-anuncios-e-criativos-kqnsa6/)
- [O que é a temperatura de um produto](https://adminer.crisp.help/pt/article/o-que-e-a-temperatura-de-um-produto-enqoph/)
- [Dias ativos de um anúncio](https://adminer.crisp.help/pt/article/como-funciona-a-quantidade-de-dias-ativos-de-um-anuncio-osdfgj/)
- [O Adminer minera qual tipo de anúncio](https://adminer.crisp.help/pt/article/o-adminer-minera-qual-tipo-de-anuncio-1jeflz4/)
- [Adminer Trends](https://adminer.crisp.help/pt/article/adminer-trends-wrgcjo/)
- [Extensão na Chrome Web Store](https://chromewebstore.google.com/detail/adminer-capturar-an%C3%BAncios/amolhiihcpdbkjimhlffamgieibhfapi?hl=pt-BR)
- [Site da Adminer](https://adminer.pro/)

## 5. Conexões na Wiki

- Documento de produto: [[prd-adspy-proprio]]
- Hipótese anterior: [[engenharia-reversa-adminer]]
- Coleta: [[extracao-meta-ads-library]]
- Score: [[algoritmo-deteccao-escala-em-alta]]
- Ponto de retomada: [[estado-atual]]
