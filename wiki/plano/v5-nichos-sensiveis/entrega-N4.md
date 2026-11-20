---
tipo: entrega
data: 2026-10-23
tags: [plano-v5, nichos-sensiveis, backend, mineracao, entrega]
---

# N4 — Mineração do léxico e comparação entre países (entregue em 23/10/2026)

Parte de [[plano-v5-nichos-sensiveis]]; usa a classificação de [[entrega-N1]] e o léxico de
[[dicionario-nichos-sensiveis]].
Resultado: os testes do N4 passam (**47 ok** no banco `adspy_test_b`) e `ruff check adspy tests`
está limpo. A suíte completa deu **1595 ok, 6 falhas, 11 pulados**. As 6 falhas são de
`test_sensitive_classify.py` e `test_sensitive_tasks.py`, do N1b, que ainda está mexendo em
`classify.py` e `tasks.py`. Nenhuma delas importa código do N4.
Nada foi gravado no banco real (só leitura com `SET TRANSACTION READ ONLY` e rollback), nenhum
contêiner foi reiniciado e não houve commit.

## O que foi feito

### `app/backend/adspy/lexicon/mine.py` (novo, funções puras)

- **`suggest_terms(sens_docs, background_docs, lexicon, *, lang, min_support=5, min_pages=2,
  min_lift=3.0, min_word_lift=8.0, max_n=4, limit=300)`** → `list[Suggestion]`.
  - Procura n-gramas de 1 a 4 palavras que aparecem muito mais nos anúncios sensíveis do que no
    fundo, que são os anúncios `fora` do mesmo idioma.
  - Lift = (s/ns) / ((b+1)/(nb+1)). Expressão precisa de lift ≥ 3 e palavra solta de lift ≥ 8.
  - Nota = páginas × log2(1 + lift) × (0,5 + 0,5 × pureza). A pureza é a fração dos criativos que
    estão no nicho mais comum.
  - Tipo sugerido:
    - `forte`: lift ≥ 20, pureza ≥ 0,9 e 3 ou mais páginas;
    - `baixo`: palavra solta com pureza < 0,5;
    - `medio`: o resto.
  - O motivo mostrado na tela traz anúncios, páginas, lift e "N% em <nicho>".
  - Também acha **candidatos a produto**: palavra com maiúscula nos títulos (do anúncio e do
    `<title>` da página de venda) de 2 ou mais anunciantes, escrita com maiúscula no meio da frase.
    Depois de emoji, seta ou ponto, a frase começa de novo.
  - Fica de fora:
    - o que o léxico já pega;
    - palavras vazias e palavras comuns de narrativa e de chamada (pt/es/en: "disse", "tentei",
      "dijo", "había", "tried", "years ago", "agende"…);
    - pedaços de contração ("didn");
    - marcas e plataformas;
    - campo de catálogo (`{{product.brand}}`);
    - número solto e pedaços de URL;
    - a marca do anunciante, quando a palavra está no nome da página que a usa.
  - Disfarce ("j.a.m.b.o.l.a.o") é desfeito antes da contagem, para palavras do vocabulário do
    léxico.
- **`feedback_suggestions(rows, lexicon, *, lang, ...)`** gera sugestões a partir das correções
  do usuário (`creative_sensitive.user_verdict`):
  - o termo que errou vira **negativo** com o contexto ("vibrador de concreto");
  - o mesmo culpado em 2 ou mais criativos vira **rebaixamento** (`baixo`);
  - o anúncio marcado como sensível que a regra não pegou vira **termo novo**.
- `Suggestion` tem `term`, `display`, `lang`, `niche_guess`, `key_guess`, `kind_guess`,
  `support`, `pages`, `lift`, `countries`, `examples`, `origin` (`mineracao` | `produto` |
  `feedback`), `score` e `reason`. Os métodos `row()` e `as_dict()` devolvem esses campos.
  `MineDoc` é o documento de entrada.

### `app/backend/adspy/lexicon/concepts.py` (novo)

- **`cross_market(rows, today, *, home="BR", merge_translations=True, ...)`** → `list[Gap]`.
  Compara o Brasil com o resto do mundo e dá a cada conceito um destes status:
  - `saturado_br`: 50 ou mais anúncios ativos e 15 ou mais anunciantes no Brasil;
  - `chegando`: no Brasil há menos de 30 dias, e lá fora pelo menos 60 dias antes;
  - `so_fora`: 2 ou mais países de fora, 10 ou mais anúncios ativos lá e nenhum anúncio ativo
    no Brasil;
  - `presente`: está nos dois lados.
  - A nota de oportunidade sai do status, do volume lá fora e do `gap_days`. **`gap_days`
    negativo** quer dizer que o Brasil veio antes.
- **Famílias de tradução** (`concept_family`): os conceitos automáticos `nicho:subnicho:termo`
  que só diferem na grafia viram um só na leitura. Exemplos: finasteride/finasterida,
  metformin/metformina, glp_1/glp1, phentermine/fentermina.
  - Fica o nome do membro com mais criativos, e `Gap.members` lista todos.
  - A soma por país conta duas vezes o anúncio que tem as duas grafias.
- **`load_gaps(session, today=None, *, statuses=None, niche=None, limit=None, examples=3)`** lê
  `concept_markets`, aplica `cross_market` e junta criativos de exemplo:
  - de fora para `so_fora`/`chegando`, do Brasil para os outros;
  - quando há família, alterna os exemplos entre os membros.
- `Gap.as_dict()` já está no formato JSON da rota. Inclui `members`, as datas em ISO e
  `countries`.

### `app/backend/adspy/lexicon/mine_tasks.py` (novo)

- Tarefa **`mine_lexicon`** (fila compute, para rodar 1 vez por semana): pega os sensíveis dos
  últimos 30 dias e até 20.000 anúncios de fundo por idioma. Idioma com menos de 20 sensíveis
  não é minerado.
  - Grava até 300 sugestões novas por rodada em `lexicon_suggestions`, com teto de 1000
    pendentes.
  - Sugestão pendente tem os números atualizados. Aceita ou recusada não é reaberta.
  - Grava o dia em `lexicon_mine_last_run`.
- Tarefa **`rollup_concepts`** (fila compute, diária): refaz `concept_markets` a partir de
  `creative_sensitive.concepts`. Guarda anúncios ativos, criativos, anunciantes e primeira e
  última vez, por conceito e país.
- **`accept_suggestion(session, id, *, overrides=None)`**: grava o termo no léxico (`source`
  `minerado` ou `usuario`), marca a sugestão como `aceita` e sobe `lexicon_version`.
  - O rebaixamento que veio de correção desliga as linhas antigas e grava a versão `baixo`.
  - Não faz commit.
- **`reject_suggestion(session, id)`** marca a sugestão como `recusada`. Também não faz commit.
- `collect_suggestions` (só leitura) e `run_mine_lexicon` / `run_rollup_concepts` (sem
  commit), para usar em teste e na rota.

### Outros arquivos

- `adspy/jobs/handlers.py`: entrou `"adspy.lexicon.mine_tasks"` em `HANDLER_MODULES`.
- Testes novos: `tests/test_lexicon_mine.py` (22), `tests/test_concepts.py` (14) e
  `tests/test_mine_tasks.py` (11).

## Medição no banco real (só leitura, classificação feita em memória)

`creative_sensitive`, `concept_markets` e `lexicon_suggestions` ainda estão **vazias** no banco
real. Para medir, o script classificou os 24.176 criativos em memória, o que levou 56 s, com o
léxico do N1b do momento. Resultado: 3.561 sensíveis, 4.506 duvidosos e 16.109 fora.

| Idioma | Sensíveis (30 dias) | Fundo | Tempo antes → depois | Sugestões |
|---|---|---|---|---|
| pt | 1.147 | 4.206 | 7 s → **3,0 s** | 300 (149 médio, 118 baixo, 27 forte, 6 produto) |
| es | 1.175 | 6.536 | 12 s → **4,4 s** | 300 (171 médio, 75 baixo, 49 forte, 5 produto) |
| en | 1.231 | 2.651 | 28 s → **4,6 s** | 300 (115 médio, 173 baixo, 10 forte, 2 produto) |

- **Sugestões do topo:**
  - pt: queda, capilar, cabelo, reposição, gordura, metabolismo, urinário, urinar, couro
    cabeludo, irritabilidade;
  - es: bajar, caída, peso, cabello, raíz, densidad, folículos, cuero cabelludo, romero,
    bariátrica, arañitas;
  - en: loss, hair, thinning, follicles, growth, regrowth, shedding, sugar, side effects.
  - Palavras genéricas que sobram ("treatment", "doctors", "relief") saem como `baixo`.
- **Correções feitas com base nessa medição**:
  - o campo de catálogo `{{product.brand}}` virava sugestão;
  - palavras de narrativa ocupavam o topo ("estar", "dijo", "tried", "years ago");
  - "Agenda" e "Mejora" apareciam como produto (maiúscula depois de emoji);
  - o desfazer de acentos era refeito a cada palavra (cache), e era isso que deixava o inglês
    em 28 s.
- **Conceitos:** 88 conceitos, 183 linhas conceito×país e 32 comparações em 0,01 s. Por status:
  4 `so_fora`, 24 `presente`, 1 `chegando` e 3 `saturado_br`.
  - Topo `so_fora`:
    - fluxo sanguíneo (disfunção erétil): 61 anúncios em MX/AR/CL/CO, nenhum no Brasil;
    - shilajit: 34 em US/AR/MX/CL;
    - vinagre de maçã: 61 em US/PE/AR;
    - bloqueador de DHT: 17 em US/MX.
  - `presente`: berberina (fora 59, Brasil 5), metformina, finasterida (fora 92, Brasil 5, já
    juntando as grafias), minoxidil oral, pague na entrega (fora 400, Brasil 22).
  - `chegando`: óleo de alecrim.
  - Laser capilar tem `gap_days` −135: o Brasil veio antes.

## Agendamento: não foi feito (linhas pendentes)

`wiki/plano/v5-nichos-sensiveis/entrega-N2.md` existe, mas ainda tem os marcadores `@@` (o N2
ainda estava rodando a suíte). Por isso o `jobs/scheduler.py` **não foi editado**.

Quando o N2 terminar, entram em `run_daily_tasks`, antes de
`set_setting(session, DAILY_LAST_RUN_KEY, ...)`, as linhas abaixo:

```python
    # conceitos Lá fora × Brasil todo dia; mineração do léxico 1 vez por semana (plano v5, N4)
    job = queue.enqueue(
        session, QUEUE_COMPUTE, "rollup_concepts", {},
        dedupe_key=f"rollup_concepts:{hoje.isoformat()}", priority=PRIORITY_DAILY,
    )
    if job is not None:
        n += 1
    ultima = get_setting(session, "lexicon_mine_last_run")
    if not ultima or (hoje - date.fromisoformat(str(ultima))).days >= 7:
        job = queue.enqueue(
            session, QUEUE_COMPUTE, "mine_lexicon", {},
            dedupe_key=f"mine_lexicon:{hoje.isoformat()}", priority=PRIORITY_DAILY,
        )
        if job is not None:
            n += 1
```

Também é preciso atualizar:

- a docstring de `run_daily_tasks`;
- as contagens de `tests/test_scheduler_daily.py` (`r.daily == 5`, `== 4` etc., nas linhas 37,
  81, 90 e 98). São +1 todo dia e +1 no dia em que a mineração cai.

`test_sensitive_collect.py` filtra por tipo e não quebra.

## Desvios do plano

- As tarefas ficaram em `mine_tasks.py`, não em `lexicon/tasks.py`, porque esse arquivo é do
  N1b.
- N-gramas de 1 a 4 palavras (o plano dizia de 1 a 3), porque frases como "fios no
  travesseiro" e "has intentado" são as que mais dizem.
- Palavra solta precisa de lift ≥ 8 e pode sair como `baixo` quando o nicho é incerto.
  Expressão continua com lift ≥ 3.
- `so_fora` usa "nenhum anúncio **ativo** no Brasil": criativo antigo e parado no Brasil não
  derruba o achado.
- `presente` exige os dois lados.
- `gap_days` pode ser negativo.
- Aceitar uma sugestão não reclassifica nada. Só sobe `lexicon_version`, e a reclassificação
  fica com o N1b.
- A data do rollup usa o fuso do banco.
- A junção das traduções é só na leitura. A tabela continua guardando um conceito por grafia.

## Pendências

1. **Seed (N1b)**: dar o mesmo `concept` às traduções (finasteride/finasterida,
   liraglutide/liraglutida, orlistat/orlistate…). Hoje 212 dos 232 conceitos são automáticos, e a
   junção por grafia cobre só os casos parecidos. Com o seed corrigido, a junção fica como rede
   de segurança.
2. **Agendamento**: aplicar as linhas acima quando o N2 fechar a entrega.
3. **Rotas e tela (N5)**:
   - `GET /sensitive/gaps` → `[g.as_dict() for g in load_gaps(session, statuses=…,
     niche=…, limit=…)]`;
   - dicionário → `accept_suggestion` / `reject_suggestion` e depois `session.commit()`;
   - a tela deveria filtrar as sugestões por tipo, porque o `baixo` é o mais barulhento.
4. A mineração e o rollup só têm o que ler depois que `creative_sensitive` estiver preenchida
   no banco real (classificação do N1b/N6). Até lá, `mine_lexicon` não grava nada, porque cada
   idioma tem menos de 20 documentos.
5. Depois de aceitar "chá de jambolão", a mineração ainda pode sugerir só "jambolão", porque o
   léxico pega a expressão e não a palavra. Basta recusar uma vez.
