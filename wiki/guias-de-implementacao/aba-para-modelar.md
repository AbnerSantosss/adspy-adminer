---
tipo: guia
criado: 2026-10-09
atualizado: 2026-10-09
tags: [app, tela, modelagem, nota, criativos]
---

# Aba "Para modelar" (criativos com alta chance de modelar e vender)

Tela nova do app (menu **Para modelar**, rota `/modelar`, API `GET /api/modelable`), construída em 09/10/2026 a pedido do usuário: "uma aba de criativos com alta possibilidade de modelagem e venda".

A ideia: a aba Criativos mostra **tudo**; a aba Quentes mostra **produtos**; esta aba responde a uma pergunta só: **"qual criativo eu modelo hoje?"**. Junta o sinal de venda (de [[criativos-campeoes-e-modelagem]]) com o quanto o app já tem de material para a [[criativos-campeoes-e-modelagem#8. A Bancada de Modelagem (o que o usuário faz com um campeão)|Bancada de Modelagem]].

## Quem entra

- Criativo **ativo**, **qualificado** e **não marcado como "não é campeão"**.
- **Ativo confirmado (29/11/2026):** só entra o anúncio que a coleta viu no ar nos últimos 7 dias (`seen_days`, filtro "Visto nos últimos..." na tela; 0 inclui todos). Motivo: o anúncio só é marcado como pausado quando a página dele passa por coleta completa, e a maioria das páginas não passa; sem o corte, a lista ficava parada nos mesmos anúncios. A tela diz quantos ficaram de fora.
- **Reconferência do topo:** o agendador relê por dia até 25 páginas (`recheck_pages_per_day`) dos melhores anúncios não vistos há 3 dias, até 150 anúncios por página. O que é visto volta para a lista; o que sumiu numa coleta completa é pausado.
- **Um criativo por produto**: quando vários criativos apontam para o mesmo produto, fica só o de maior nota. Criativo sem produto conhecido conta sozinho. Sem isso a lista repetia a mesma oferta dez vezes.

## A nota de modelagem (0 a 100)

Duas partes, somadas. Os pesos estão em `app/backend/adspy/api/routes/modelable.py` (constantes `PESO_*`); mudou lá, mude aqui.

**Vende (até 60 pontos)**

| Sinal | Pontos |
|---|---|
| Nota do criativo (0–100) × 0,35 | até 35 |
| Selo: campeão / em ascensão / validado | 15 / 10 / 6 |
| Variações crescendo (7 dias ou 72 h, medido pelas fotos do dia) | 5 |
| 2 ou mais anunciantes copiando (réplicas) | 5 |

**Dá para modelar (até 40 pontos)**

| Sinal | Pontos |
|---|---|
| Formato: vídeo / imagem | 8 / 4 |
| Vídeo arquivado no disco (`media_status = full`) | 8 |
| Transcrição feita | 6 |
| Anatomia pela IA | 4 |
| Página de venda lida (`status = ok`) | 5 |
| Preço conhecido | 3 |
| Funil conhecido (plataforma de loja, checkout ou plataforma de infoproduto) | 4 |
| Texto do anúncio com 40 letras ou mais | 2 |

A conta é feita **em SQL** (para ordenar e filtrar no banco, com paginação) e **de novo em Python** (para montar os motivos de cada cartão); o teste `test_nota_em_sql_e_em_python_batem` garante que as duas dão o mesmo número. O formato é comparado em minúsculas porque a Meta grava `VIDEO`, `IMAGE`, `DCO`…

**Pronto agora** = vídeo arquivado **e** transcrito. É o que dá para modelar hoje, sem esperar fila.

## O que a tela mostra

- Abas **Todos** e **Prontos agora**, com contagem.
- Filtros: busca no texto do anúncio, mercado (o seletor global), tipo de oferta (dropshipping / infoproduto / outros), formato, nota mínima (40, 55, 65), dias mínimos no ar (7, 14, 30) e ordem (nota de modelagem, nota do criativo, mais tempo no ar, mais recentes).
- Cada cartão é o mesmo cartão da aba Criativos, mais uma barra **"Modelar N"** (verde ≥ 75, âmbar ≥ 50, cinza abaixo), a marca **"pronto"**, até 3 motivos a favor (chips verdes) e até 2 faltas ("falta: arquivar o vídeo", "falta: transcrever", "falta: analisar com a IA", "falta: ler a página de venda"). Passando o mouse na barra aparece o detalhe: "Vende X de 60 · Dá para modelar Y de 40".
- Marcando os cartões aparece a barra de lote da aba Criativos (arquivar vídeos, transcrever, exportar fichas): é o caminho para transformar um "quase pronto" em "pronto".

## Números no dia em que nasceu (09/10/2026)

| Recorte | Criativos (1 por produto) | Prontos |
|---|---|---|
| Todos os mercados | 2 938 | 534 |
| Brasil | 613 | 116 |
| Brasil, nota ≥ 55 | 98 | 86 |
| Brasil, nota ≥ 65 | 38 | 35 |

Maior nota no Brasil: 81 (campeão, 14 anunciantes copiando, vídeo arquivado e transcrito, página lida). Nenhum criativo passava de 85 porque a anatomia pela IA ainda não tinha rodado em nenhum. **Mais tarde no mesmo dia** a IA foi ligada pelo muapi.ai (ver [[estado-atual]]) e a anatomia rodou nesse criativo (id 1267): a nota foi para **85**, sem nenhuma "falta".

## Arquivos

- API: `app/backend/adspy/api/routes/modelable.py`, schema `app/backend/adspy/schemas/modelable.py`, testes `app/backend/tests/test_api_modelable.py` (12 testes).
- Tela: `app/frontend/src/pages/Modelable.tsx`, hook `hooks/useModelable.ts`, tipos `ModelableItem`/`ModelableList` em `lib/types.ts`, rota em `App.tsx`, item do menu em `Sidebar.tsx`.

## Veredito de modelagem (23/11/2026)

Cada cartão diz se o anúncio pode ser copiado, com o motivo no balão do selo. A regra fica em `adspy.modeling.verdict` e existe igual em Python e em SQL (o teste `tests/test_verdict.py` trava as duas).

| Veredito | Quando |
|---|---|
| Não modelar | bandeira grave: promessa de cura, remédio controlado, celebridade, notícia falsa, deepfake, página disfarçada |
| Modelar com cuidado | risco médio ou alto do anúncio, produto com princípio ativo de remédio, telemedicina ou formulário de clínica |
| Dá para modelar | o resto, inclusive o anúncio que não é de nicho sensível |

- A aba **esconde os "não modelar"** por padrão e mostra quantos ficaram de fora, com o botão "Mostrar também".
- Filtro "Veredito de modelagem": os dois que podem (padrão), só dá para modelar, só com cuidado, só não modelar, todos. Fica na URL (`?veredito=`).
- O veredito fala de regra (Anvisa e política da Meta). A nota de modelagem continua dizendo se o anúncio vende e se o material está na mão.
- Não usa IA e não muda nota. Lê o texto do anúncio e da página, não o vídeo.
- Números do dia: 21.823 produtos na aba, 16.864 "dá para modelar", 5.688 "com cuidado", 5.137 anúncios "não modelar" escondidos.

## Conexões

- [[criativos-campeoes-e-modelagem]] — de onde vêm nota, selos e a Bancada.
- [[app-construido-guia-e-arquitetura]] — mapa das telas do app.
- [[estado-atual]] — pendências que fazem a nota subir (chave da IA, coleta rodando).
