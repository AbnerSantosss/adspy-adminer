# Pacote A — nicho 18+ (dicionário ampliado)

Leia antes: `registro/pacotes-v8/00-regras-comuns.md` (banco de testes: `adspy_test_a`).

## Objetivo
O nicho sensível `produtos_eroticos` passa a ser o nicho "18+" (a CHAVE continua `produtos_eroticos`; só o rótulo de tela muda). Hoje ele só tem `brinquedos` e `geis_lubrificantes`, quase sem palavra de coleta nos EUA. Ampliar para cinco grupos, em pt, es, en e fr, com palavras de coleta para EUA e França, e limpar falsos positivos.

Limite: só o "18+ permitido" pela Meta (bem-estar sexual, lingerie, cosmético sensual, infoproduto, relacionamento). Nada de pornografia, nudez, acompanhantes ou conteúdo com menores: esses termos NÃO entram como termo forte de coleta.

## Grupos (subchaves `@key`)
1. `brinquedos` (já existe) — reforçar en/es.
2. `geis_lubrificantes` (já existe) — reforçar.
3. `lingerie` — lingerie sensual, fantasia erótica, body rendado, cinta-liga, camisola sexy, cueca sensual; en: sexy lingerie, bodysuit lingerie, babydoll, role play costume; fr: lingerie sexy, nuisette, porte-jarretelles, body dentelle; es: lencería sexy, lencería erótica, disfraz erótico. Cuidado: "lingerie" sozinha e "body" são ambíguos → médio (`M:`) ou com `(M)`.
4. `cosmetico_sensual` — perfume de feromônio, feromônios, gel de sensação, retardante (spray/gel retardante, delay spray), vela de massagem, gel beijável, excitante feminino em gotas; en: pheromone perfume, pheromone cologne, delay spray, arousal oil, massage candle; fr: parfum aux phéromones, spray retardant, bougie de massage, gel stimulant; es: perfume con feromonas, retardante, gel estimulante.
5. `infoproduto_adulto` — curso de sedução, guia de sexo para casal, pompoarismo, massagem tântrica, curso de massagem tântrica, como enlouquecer um homem na cama, jogos para casal, kama sutra; en: tantric massage course, couples intimacy guide, kegel/yoni course(M), how to last longer in bed guide, sex positions guide, couples game; fr: massage tantrique, guide pour pimenter son couple, jeux coquins pour couple; es: masaje tántrico, guía de sexo para parejas, juegos para parejas.
6. `relacionamento` — app/site de encontro para adultos, encontros casuais, sugar daddy/sugar baby, namoro maduro, chat adulto; en: dating app, hookup, casual dating, sugar dating, mature dating, singles near you; fr: site de rencontre, rencontre coquine, rencontres sans lendemain; es: citas casuales, app de citas, encuentros casuales. Termos genéricos ("dating", "rencontre", "namoro") → médio.

Use o seu conhecimento do mercado para completar cada lista (15 a 30 termos fortes por grupo/língua onde fizer sentido), sempre termos que aparecem de verdade em anúncio. Palavras de coleta (`C:`): 3 a 6 por grupo/língua em en e fr (foco do usuário: EUA e França), 2 a 4 em pt e es; entre aspas quando for expressão.

## Arquivos de saída (só estes)
- `app/backend/adspy/seeds/lexicon_sensitive.py` — SÓ o bloco `@niche produtos_eroticos` (perto da linha 795; pt, es, en). Arquivo pode ser CRLF: edite com script Python (`open(..., newline="")`), sem trocar as quebras de linha do resto.
- `app/backend/adspy/seeds/lexicon_sensitive_fr.py` — SÓ o bloco `@niche produtos_eroticos` (perto da linha 235).
- `app/backend/adspy/api/routes/_sensitive_query.py` — linha 76: acrescentar as subchaves novas à tupla de `produtos_eroticos`.
- `app/frontend/src/lib/sensitive.ts` — perto da linha 136: rótulo do nicho vira "18+" (veja o formato dos vizinhos; mantenha `key`), e `subs` ganha as subchaves novas com rótulo simples ("Lingerie e moda sensual", "Cosmético sensual", "Infoproduto adulto", "Relacionamento e encontros").
- `app/backend/tests/test_lexicon.py` — acrescentar testes no fim (não mexa nos existentes): um positivo por grupo novo em en e fr, e os negativos dos falsos positivos abaixo.
Se houver outro lugar com rótulo fixo de `produtos_eroticos` (grep em `app/backend/adspy` e `app/frontend/src`, fora dos seeds), liste na entrega em vez de editar, salvo se for rótulo de tela óbvio.

## Formato do dicionário (leia o bloco atual e 2 blocos vizinhos para confirmar)
Blocos `@niche <chave>` / `@key <subchave>` / `@lang pt|es|en|fr|*`; linhas `F:` forte, `M:` médio, `C:` coleta, `-:` negativos (sob `@key -`), `E:` emojis; sufixo `(M)` rebaixa um termo a médio. No francês a ordem é `@niche`, `@lang fr`, `@key`. Leia o cabeçalho/docstring do arquivo e o analisador (grep por `@key` em `app/backend/adspy/lexicon/` e `seeds/`) para confirmar os tipos de linha aceitos antes de escrever.

## Falsos positivos a limpar
No Brasil, o nicho hoje pega loja odontológica e loja de produtos médicos. Descubra o termo que casou e corrija (rebaixar a médio, tirar, ou negativo em `@key -`):
`select c.id, left(coalesce(c.body,''),200), cs.matched from creative_sensitive cs join creatives c on c.id=cs.creative_id where 'produtos_eroticos'=any(cs.niches) and c.body ~* '(odonto|dentista|dental|hospitalar|cirúrgic|médic)' limit 20;`
(Confira os nomes das colunas de `creatives` com `\d creatives` se a consulta falhar; `matched` é jsonb com os termos que casaram.) Veja também uma amostra geral de 30 criativos do nicho para achar outros termos ruins. Suspeitos: "vibrador" (odontológico, de gesso), "sugador" (sugador odontológico/cirúrgico), "lubrificante" (de peça de mão), "massageador".
Negativos novos também para as chaves novas (ex.: "body bebê", "body infantil", "lingerie pós-cirúrgica", "retardante de chamas", "flame retardant", "dating" de carbono etc.).

## Conferir
- `pytest -q tests/test_lexicon.py tests/test_lexicon_seed.py` (se existir) no banco `adspy_test_a`; ruff nos arquivos Python alterados; `npx tsc --noEmit -p tsconfig.app.json` e `npx eslint src/lib/sensitive.ts`.
- NÃO rode `seed_lexicon`, `sync_keywords` nem reclassificação: a sessão principal faz.

## Entrega
Arquivos gravados, contagem de termos e de palavras de coleta por grupo e língua, que termo causava o falso positivo e como ficou, números dos testes, e o que a sessão precisa integrar.
