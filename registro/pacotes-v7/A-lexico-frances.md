# Pacote A — léxico francês dos nichos sensíveis

Leia antes: `registro/pacotes-v7/00-regras-comuns.md` (na raiz do projeto, um nível acima de `app/`). Banco de testes: `adspy_test_a`.

## Objetivo
A França tem só 1.182 criativos coletados porque o léxico em francês cobre 4 nichos de 27, e bem pouco. Escreva o léxico francês completo (como um anunciante de resposta direta na França escreve de verdade no Meta Ads: suplementos, "astuce", "remède de grand-mère", "rituel", VSL), para classificar e para coletar.

## Arquivo de saída (único)
`app/backend/adspy/seeds/lexicon_sensitive_fr.py` — já existe com `SEED_FR = r"""` vazio. Preencha o texto dentro de `SEED_FR`. Ele é concatenado ao fim de `SEED` em `lexicon_sensitive.py`, então todo bloco precisa começar com `@dim`, depois `@niche` (se dim = nicho), `@lang fr` e `@key`.

## Referência (único arquivo que pode ler)
`app/backend/adspy/seeds/lexicon_sensitive.py`: o cabeçalho (linhas 1–45) explica a mini-linguagem; os nichos estão entre as linhas 163 e 1162; as dimensões formato/gancho/oferta/publico/risco/funil vão de 1163 a 1573. Use os blocos `@lang en` e `@lang pt` de cada nicho como modelo de cobertura e para copiar as MESMAS `@key` (subnichos) — não invente chave nova.

## Regras do conteúdo
- Os 27 nichos: desempenho_masculino, prostata, calvicie, emagrecimento, ginecomastia, diabetes_glicemia, cardio, figado, saude_intima_feminina, menopausa, fertilidade_sop, incontinencia, produtos_eroticos, dor_articulacoes, neuropatia, varizes_circulacao, hemorroidas, unhas_fungos, pele, intestino_digestao, visao, audicao_zumbido, memoria_cognicao, sono_ansiedade, ronco_apneia, dentes_halito, vicios.
- Já existe francês (pouco) em desempenho_masculino, prostata, calvicie e emagrecimento: NÃO repita esses termos (termo repetido com mesmo nicho, idioma e tipo é descartado e reprova o teste de duplicados). Acrescente o que falta neles.
- Por nicho, em francês: `F:` (10 a 25 termos fortes, dores e desejos como o público escreve), `M:` médios, `T:` truques e mecanismos (astuce, rituel, recette, remède, méthode), `R:` remédios conhecidos na França, `I:` ingredientes, `-:` negativos para falsos positivos (pet, salão, veterinário, culinária comum etc.) e, no fim, uma linha `C:` com 6 a 12 palavras de coleta (o que se digitaria na Biblioteca de Anúncios; frase de duas ou mais palavras entre aspas).
- Prioridade de capricho (o que mais vende na França e nos EUA): emagrecimento, dor_articulacoes, pele, calvicie, desempenho_masculino, prostata, diabetes_glicemia, sono_ansiedade, intestino_digestao, menopausa, audicao_zumbido, visao, memoria_cognicao, neuropatia, varizes_circulacao, unhas_fungos.
- Cuidado com palavras curtas ou ambíguas em francês que dariam falso positivo como forte (ex.: "ventre", "peau", "poids", "dos", "nuit", "mémoire" sozinhas): ponha como `(B)` ou só dentro de frases. Termo de 1 a 3 letras já ganha guarda sozinho.
- A vírgula separa itens: não use vírgula dentro de um termo. Apóstrofo e acento podem (são normalizados).
- Depois dos nichos, acrescente francês nas outras dimensões, copiando as `@key` que já existem nelas: `@dim formato`, `@dim gancho`, `@dim oferta`, `@dim publico`, `@dim risco`, `@dim funil` (ex.: "garantie satisfait ou remboursé", "livraison gratuite", "stock limité", "découvert par un médecin", "les médecins détestent", "regardez la vidéo", "avant/après", "quiz"). Só onde houver equivalente claro.
- Se quiser ligar tradução a conceito já nomeado (`_CONCEPTS_SRC`, `_TRANSLATIONS`), NÃO edite o outro arquivo: liste na entrega os pares sugeridos.

## Conferir
1. `MSYS_NO_PATHCONV=1 docker compose exec -T api python -c "from adspy.seeds.lexicon_sensitive import seed_rows, seed_duplicates as d; r=seed_rows(); print(len([x for x in r if x['lang']=='fr']), d())"` — a lista de duplicados tem de vir vazia.
2. Testes (banco `adspy_test_a`): `tests/test_lexicon_seed.py tests/test_lexicon.py tests/test_sensitive_precision.py tests/test_seeds.py`. Se algum teste contar número fixo de termos e quebrar só por isso, não edite o teste: diga na entrega qual e o número novo.
3. Na entrega: total de termos fr por nicho e total de palavras de coleta fr.
