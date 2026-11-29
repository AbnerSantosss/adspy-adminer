"""Semente do léxico de nichos sensíveis (plano v5): transcrição do dicionário da wiki.

Fonte: `wiki/plano/v5-nichos-sensiveis/dicionario-nichos-sensiveis.md`. O texto abaixo usa uma
mini-linguagem para caber o dicionário inteiro sem repetir campos; `seed_rows()` devolve as
linhas prontas para `lexicon_terms` (carga idempotente em `seeds.run.seed_lexicon`).

Diretivas (valem até a próxima):
- `@dim <nicho|formato|gancho|oferta|publico|risco|funil>` (fora de `nicho`, o nicho é nulo);
- `@niche <chave>`, `@lang <pt|es|en|it|fr|de|*>`, `@key <chave>` (`@key -` = sem subnicho).

Linhas de termos (`<prefixo>: item, item, ...`):

| Prefixo | Tipo | Peso |
|---|---|---|
| F | forte | 1,0 |
| M | medio | 0,6 |
| B | baixo | 0,3 |
| R | remedio | 1,0 |
| T | truque | 0,6 |
| P | produto | 1,0 |
| P* | produto não conferido (`verified=false`) | 1,0 |
| I | ingrediente | 0,3 |
| - | negativo | 1,0 |
| E | emoji (idioma `*`) | 0,3 |
| C | coleta: marca `collect` no termo já existente; se não existir, cria como forte |

Marcas no item: `!` no começo = inativo; `^` no começo = guarda de termo curto forçada; `*` no
fim = prefixo; `(M)`, `(B)`, `(T)`, `(F)`, `(R)`, `(I)` ou `(P)` no fim = troca o tipo daquele
item; aspas = frase exata (só vale na coleta, para termo de duas palavras ou mais).
Termo de 1 a 3 letras ganha a guarda de termo curto sozinho.

Conceito (`concept`, decisão 3 do plano: "o conceito liga os idiomas"): os nomeados em
`_CONCEPTS_SRC`; os demais remédios, produtos e truques ganham `nicho:subnicho:termo`. Depois,
`_link_translations` dá o mesmo conceito às traduções e grafias de um mesmo remédio, produto,
truque ou ingrediente dentro do nicho (N1b): as que dão a mesma chave em `_family_key`
(finasterida / finasteride / finasterid) e os grupos de `_TRANSLATIONS` (feno-grego / fenogreco /
fenugreek). O nome que fica é o do conceito nomeado do grupo ou, sem ele, o automático do termo
em português (senão espanhol, inglês...). Ingrediente sem tradução continua sem conceito.
"""

# ruff: noqa: E501  (linhas do dicionário transcritas como na wiki, uma por chave e tipo)

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

from adspy.lexicon.normalize import normalize_term
from adspy.seeds.lexicon_sensitive_fr import SEED_FR

KINDS: dict[str, tuple[str, float]] = {
    "F": ("forte", 1.0),
    "M": ("medio", 0.6),
    "B": ("baixo", 0.3),
    "R": ("remedio", 1.0),
    "T": ("truque", 0.6),
    "P": ("produto", 1.0),
    "P*": ("produto", 1.0),
    "I": ("ingrediente", 0.3),
    "-": ("negativo", 1.0),
    "E": ("emoji", 0.3),
}
KIND_WEIGHT: dict[str, float] = {nome: peso for nome, peso in KINDS.values()}

DIMENSIONS = ("nicho", "formato", "gancho", "oferta", "publico", "risco", "funil")

# Conceitos que ligam o mesmo ângulo entre idiomas (dicionário §12). Chave = termo normalizado.
_CONCEPTS_SRC: dict[str, str] = {
    "sal_azul": "sal azul, truque do sal azul, receita do sal azul, truco de la sal azul, "
    "blue salt, blue salt trick, sel bleu, astuce du sel bleu",
    "sal_rosa": "sal rosa, truque do sal rosa, sal rosa para emagrecer, água com sal rosa, "
    "truco de la sal rosa, sal rosa para adelgazar, pink salt, pink salt trick, "
    "pink salt recipe, sale rosa, trucco del sale rosa, sel rose, astuce du sel rose, rosa salz",
    "gelatina": "gelatina mounjaro, truque da gelatina, gelatina, gelatina que emagrece, "
    "receita da gelatina, gelatina para bajar de peso, gelatina reductora, gelatin trick, "
    "gelatin recipe",
    "glp1_natural": "mounjaro natural, ozempic natural, GLP-1 natural, GLP1 natural, "
    "ozempic caseiro, mounjaro caseiro, mounjaro de pobre, ozempic de pobre, efeito ozempic, "
    "efeito mounjaro, alternativa ao ozempic, substituto do ozempic, ozempic casero, "
    "mounjaro casero, natural GLP-1, GLP-1 alternative, natural Ozempic, Ozempic alternative, "
    "natural Mounjaro, Brazilian Mounjaro, poor man's Ozempic, ozempic naturale, "
    "mounjaro naturale, ozempic naturel, mounjaro naturel, ozempic du pauvre, GLP-1 naturel, natürliches ozempic",
    "glp1_remedio": "ozempic, mounjaro, wegovy, zepbound, semaglutida, tirzepatida, "
    "semaglutide, tirzepatide, sémaglutide, semaglutid",
    "caneta_emagrecedora": "caneta emagrecedora, canetas emagrecedoras, caneta para emagrecer, "
    "pluma para bajar de peso, inyección para bajar de peso, weight loss injection, "
    "weight loss shot, stylo minceur, injection minceur, abnehmspritze",
    "truque_cafe": "truque do café, café emagrecedor, truco del café, café para adelgazar, "
    "coffee loophole, coffee trick",
    "cortisol": "barriga de cortisol, cortisol, coquetel de cortisol, panza de cortisol, "
    "cortisol belly, cortisol cocktail, ventre de cortisol, cocktail de cortisol",
    "berberina": "berberina, ozempic da natureza, berberina ozempic, berberine, nature's Ozempic, berbérine",
    "oxido_nitrico": "óxido nítrico, nitric oxide, oxyde nitrique",
    "shilajit": "shilajit",
    "pilula_azul": "azulzinho, pílula azul, pastilla azul, little blue pill, blue pill, pilule bleue, petite pilule bleue",
    "bloqueador_dht": "bloqueador de DHT, bloquear o DHT, DHT blocker, block DHT, "
    "bloccante DHT, bloqueur de DHT, dht-blocker",
    "oleo_alecrim": "óleo de alecrim, alecrim para cabelo, aceite de romero, "
    "romero para el cabello, rosemary oil, rosemary oil for hair, olio di rosmarino, "
    "huile de romarin, rosmarinöl",
    "minoxidil_oral": "minoxidil oral, oral minoxidil",
    "laser_capilar": "boné laser, capacete laser, laser capilar, luz vermelha, gorra láser, "
    "láser capilar, luz roja, laser cap, laser helmet, red light therapy, LLLT",
    "transplante_turquia": "transplante na Turquia, trasplante en Turquía, "
    "Turkey hair transplant",
    "limpeza_parasitas": "limpeza de parasitas, limpieza de parásitos, parasite cleanse",
    "pague_na_entrega": "pague na entrega, pagamento na entrega, pague só quando receber, "
    "receba e pague, à cobrança, pagamento à cobrança, pago contra entrega, "
    "pago contraentrega, contraentrega, paga al recibir, pagás al recibir, pago al recibir, "
    "cash on delivery, pay on delivery, pay when you receive, pagamento alla consegna, "
    "paiement à la livraison, Nachnahme",
    "telemedicina": "consulta online, médico online, receita online, receita digital, "
    "telemedicina, consulta en línea, médico en línea, receta en línea, online visit, "
    "telehealth, online prescription, prescribed online",
}

# Traduções e grafias que `_family_key` não junta sozinha (N1b), por nicho: grupos separados por
# ";" e termos do mesmo grupo por "=". Todos os termos têm de existir na semente como remédio,
# produto, truque ou ingrediente do nicho (`seed_translation_misses` confere).
_TRANSLATIONS: dict[str, str] = {
    "calvicie": "queratina = keratin; colágeno = collagen = marine collagen; cebola = cebolla; "
    "babosa = sábila; espironolactona = spironolactone; "
    "microagulhamento = microagujas = microneedling; exossomos = exosomas = exosomes; "
    "PRP capilar = PRP hair; cafeína para cabelo = caffeine shampoo; "
    "tónico de romero = aceite de romero; LED capilar = laser capilar",
    "cardio": "coenzima Q10 = CoQ10",
    "desempenho_masculino": "tribulus = tribulus terrestris; maca = maca peruana = maca root; "
    "feno-grego = fenogreco = fenugreek = fenugrec; zinco = zinc; boro = boron; "
    "L-arginina = arginina = L-arginine; citrulina = L-citrulina = L-citrulline; "
    "beterraba = beet root; pinus = pine bark; picnogenol = pycnogenol; ioimbina = yohimbine; "
    "tadalafila = tadala; fluxo sanguíneo = flujo sanguíneo = blood flow; "
    "truque do sal = salt trick for men; técnica de jelqing = exercício peniano",
    "diabetes_glicemia": "canela = cinnamon = cannelle; cromo = chromium = chrome",
    "dor_articulacoes": "colágeno tipo 2 = UC-II = collagen type II; condroitina = chondroitin; "
    "cúrcuma = açafrão = turmeric = curcuma",
    "emagrecimento": "cafeína = caffeine = cafeína anidra; chá verde = té verde = "
    "green tea extract; pimenta caiena = cayenne; gengibre = ginger; "
    "cromo = chromium = picolinato de cromo; glucomanano = glucomannan = glucomannane; "
    "garcinia = garcinia cambogia; vinagre de maçã em jejum = vinagre de manzana = "
    "apple cider vinegar = vinaigre de cidre; jejum intermitente = ayuno intermitente = jeûne intermittent; "
    "receita japonesa = receta japonesa = recette japonaise; chá japonês = té japonés; ritual matinal = "
    "morning ritual; truque do arroz = rice method = japanese rice method",
    "fertilidade_sop": "mio-inositol = myo-inositol",
    "figado": "cardo mariano = milk thistle = chardon-marie",
    "memoria_cognicao": "juba de leão = lion's mane = crinière de lion",
    "menopausa": "cimicífuga = black cohosh = actée à grappes noires",
    "neuropatia": "ácido alfa-lipoico = alpha lipoic acid = acide alpha-lipoïque",
    "prostata": "saw palmetto = sabal = palma enana = palmier nain; licopeno = lycopene = lycopène; "
    "semente de abóbora = pumpkin seed = graines de courge",
    "saude_intima_feminina": "D-manose = D-mannose",
    "varizes_circulacao": "castanha-da-índia = horse chestnut = marron d'Inde",
    "visao": "zeaxantina = zeaxanthin",
}

# tipos que levam conceito (o ingrediente só quando tem tradução)
_CONCEPT_KINDS = ("remedio", "produto", "truque", "ingrediente")
_LANG_ORDER = ("pt", "es", "en", "it", "fr", "de", "*")

SEED = r"""
# =====================================================================
# 2. Desempenho masculino
# =====================================================================
@dim nicho
@niche desempenho_masculino
@lang pt
@key disfuncao_eretil
F: disfunção erétil, disfunção eréctil, impotência sexual, impotência masculina, brochar, broxar, brochada, broxada, brochou, ereção fraca, ereções fracas, perder a ereção, perde a ereção, não sobe mais, ficar mole na hora, falhar na hora h, ereção firme, ereções firmes, ereção de aço, ereção de pedra
M: impotência, impoten*, na hora h, falhar na cama, falha na cama, vergonha na cama, voltar a ser homem, fogo de volta, potência sexual, vigor sexual, desempenho sexual, desempenho na cama, rendimento na cama, estimulante sexual, estimulante masculino, ficar duro, duro por horas, homem de verdade, virilidade, viril
T: azulzinho, pílula azul, sal azul, truque do sal azul, truque do sal, receita do sal azul, óxido nítrico, fluxo sanguíneo, ereção matinal, shilajit
R: viagra, sildenafila, sildenafil, tadalafila, tadalafil, tadala, cialis, vardenafila, levitra, lodenafila, helleva, pramil
@key ejaculacao_precoce
F: ejaculação precoce, ejacular rápido, gozar rápido, terminar rápido, termina rápido, terminou rápido, termino rápido, durar mais na cama, durar mais tempo na cama, controle da ejaculação
M: durar mais, aguentar mais, segurar mais, spray retardante, retardante, gel retardante
R: dapoxetina, priligy
@key libido_testosterona
F: testosterona baixa, baixa testosterona, aumentar testosterona, reposição de testosterona, libido masculina, falta de libido, falta de desejo, perda de libido, implante hormonal masculino, reposição hormonal masculina, queda de testosterona, produção de testosterona
M: testosterona, libido, vigor masculino, energia masculina, apetite sexual, desejo sexual, andropausa, TRT(B), testo, andrologia, andrologista
I: tribulus, tribulus terrestris, maca peruana, maca, ginseng, catuaba, marapuama, tongkat ali, feno-grego, ashwagandha, zinco, boro, L-arginina, arginina, citrulina, L-citrulina, beterraba, pinus, picnogenol, ioimbina
@key aumento_peniano
F: aumento peniano, aumentar o pênis, pênis maior, aumento do pênis, alongamento peniano, extensor peniano, bomba peniana, centímetros a mais
M: tamanho do pênis, pênis, membro, grossura, centímetros, jelqing
T: técnica de jelqing, exercício peniano
@key fertilidade_masculina
F: fertilidade masculina, espermograma, contagem de espermatozoides, espermatozoides(M), infertilidade masculina
@key -
-: motor, carro, moto, bateria, celular, notebook, computador, placa de vídeo, processador, internet, wi-fi, chuveiro, colchão, câmbio, potência do som, caixa de som, amplificador, bomba d'água, bomba de água, bomba submersa, academia de cães, pneu, impressora, ar-condicionado, ventilador
@key disfuncao_eretil
C: disfunção erétil, ereção, impotência sexual, brochar, "ejaculação precoce", "durar mais na cama", virilidade, testosterona, "estimulante masculino", "vigor masculino", tadalafila, azulzinho, "sal azul", shilajit, "aumento peniano", disfunção eréctil, impotência

@lang es
@key disfuncao_eretil
F: disfunción eréctil, impotencia sexual, impotencia masculina, no se me para, no se le para, erección débil, erecciones débiles, perder la erección, erecciones firmes, erección firme
M: falla en la cama, fallar en la cama, rendimiento sexual, potencia sexual, potencia masculina, vigor sexual, virilidad, estimulante sexual, potenciador masculino(F), volver a ser hombre, desempeño sexual, potencia y duración
T: pastilla azul, truco de la sal azul, sal azul, óxido nítrico, flujo sanguíneo, shilajit
R: viagra, sildenafil, sildenafilo, tadalafil, tadalafilo, cialis, vardenafil
@key ejaculacao_precoce
F: eyaculación precoz, eyacular rápido, terminar rápido, venirse rápido, durar más en la cama, durar más
M: aguante, aguantar más, retardante, spray retardante
@key libido_testosterona
F: testosterona baja, baja testosterona, aumentar la testosterona, falta de deseo sexual, libido baja
M: testosterona, libido, deseo sexual, andropausia, energía masculina
I: maca, maca peruana, ginseng, tongkat ali, tribulus, fenogreco, ashwagandha, zinc, L-arginina, citrulina
@key aumento_peniano
F: agrandar el pene, agrandamiento de pene, alargamiento de pene, alargar el pene, pene más grande, extensor de pene, bomba de vacío para pene
M: tamaño del pene, pene, miembro, grosor, centímetros
@key -
-: motor, auto, coche, batería, celular, computadora, internet, regadera, colchón, bomba de agua, miembro del equipo, miembros de la familia, socio miembro
@key disfuncao_eretil
C: "disfunción eréctil", erección, impotencia, "eyaculación precoz", "durar más en la cama", "potencia masculina", virilidad, testosterona, maca, "sal azul", shilajit

@lang en
@key disfuncao_eretil
F: erectile dysfunction, impotence, can't get hard, cant get hard, can't stay hard, harder erections, rock hard erections, rock-hard erections, weak erections, erection problems, ED pills, ED treatment, ED meds
M: ED, bedroom performance, perform in bed, satisfy her, male enhancement, male vitality, stamina in bed, rock hard, stay hard, morning wood, sexual performance, manhood
T: blue salt trick, salt trick for men, blue salt, little blue pill, blue pill, nitric oxide, blood flow, shilajit, pineapple juice trick, morning ritual for men
R: viagra, sildenafil, tadalafil, cialis, vardenafil, levitra
P: hims, forhims, bluechew, !roman, ro.co, numan, !manual
P*: Red Boost, Alpha Tonic, EndoPeak, Primal Grow Pro, Boostaro, Erectin, Tupi Tea, Spartamax, Vigrx
@key ejaculacao_precoce
F: premature ejaculation, finish too fast, finish too early, last longer in bed, last longer
M: delay spray, climax control, desensitizing spray
@key libido_testosterona
F: low testosterone, ^low T, boost testosterone, testosterone booster, TRT clinic, testosterone replacement, low libido, low sex drive
M: testosterone, libido, sex drive, male hormone, andropause, TRT
I: tongkat ali, horny goat weed, maca root, ginseng, fenugreek, tribulus, ashwagandha, boron, zinc, L-arginine, L-citrulline, beet root, pine bark, pycnogenol, yohimbine
@key aumento_peniano
F: penis enlargement, enlarge your penis, bigger penis, penis extender, penis pump, male enlargement, size gains, girth gains
M: inches bigger, extra inches, girth, size(B), penis, jelqing
@key fertilidade_masculina
F: male fertility, sperm count, low sperm count, sperm motility
@key -
-: engine, car, truck, battery, phone, laptop, internet, wifi, mattress, water pump, Ed Sheeran, driver ed, special ed, ed tech, edtech
@key disfuncao_eretil
C: "erectile dysfunction", "harder erections", "last longer in bed", "premature ejaculation", "male enhancement", testosterone, ^"low T", "blue salt trick", "salt trick for men", "nitric oxide", shilajit, "ED pills"

@lang it
@key disfuncao_eretil
F: disfunzione erettile, impotenza, erezione debole, erezioni più forti
M: prestazioni sessuali, potenza sessuale
R: viagra, sildenafil, tadalafil, cialis
@key ejaculacao_precoce
F: eiaculazione precoce
M: durare di più
@key libido_testosterona
M: testosterone, libido
@key disfuncao_eretil
C: "disfunzione erettile", "eiaculazione precoce"

@lang fr
@key disfuncao_eretil
F: dysfonction érectile, troubles de l'érection, impuissance, érection faible
M: performance sexuelle, vigueur
R: viagra, sildénafil, tadalafil, cialis
@key ejaculacao_precoce
F: éjaculation précoce
M: durer plus longtemps
@key libido_testosterona
M: testostérone, libido
@key disfuncao_eretil
C: "dysfonction érectile", "éjaculation précoce"

@lang de
@key disfuncao_eretil
F: erektile dysfunktion, erektionsstörung*, impotenz, potenzprobleme, potenzmittel
M: potenz, standfestigkeit, manneskraft
R: viagra, sildenafil, tadalafil, cialis
@key ejaculacao_precoce
F: vorzeitiger samenerguss
M: länger durchhalten
@key libido_testosterona
M: testosteron, libido
@key disfuncao_eretil
C: Erektionsstörungen, Potenz, "vorzeitiger Samenerguss"

@lang *
@key -
E: 🍆, 🍌, 🥒, 💦, 🔥, 💊, ⚡, 🍑
-: veterinário, veterinária, veterinary, avícola, avicultura, suinocultura, pecuária, bovinos, suínos, galos, galinha, nutrição animal, produção animal, cães e gatos

# =====================================================================
# 3. Próstata
# =====================================================================
@niche prostata
@lang pt
@key hpb_urinaria
F: próstata aumentada, próstata inchada, hiperplasia prostática, hiperplasia benigna, HPB, levantar à noite para urinar, levantar de madrugada para urinar, urinar várias vezes à noite, jato fraco, jato urinário fraco, noctúria, dificuldade para urinar, urina presa, esvaziar a bexiga
M: vontade de urinar, xixi à noite, urinar toda hora, ardência ao urinar, ardor ao urinar
@key prostata_geral
F: próstata, prostatite, saúde da próstata, PSA alto, exame de próstata, câncer de próstata
M: urologista, PSA
@key -
I: saw palmetto, sabal, licopeno, semente de abóbora, pygeum, beta-sitosterol, urtiga
-: exame admissional, laboratório de análises clínicas
@key hpb_urinaria
C: próstata, "urinar à noite", "jato fraco", "próstata aumentada"

@lang es
@key prostata_geral
F: próstata, próstata inflamada, prostatitis, PSA alto
@key hpb_urinaria
F: próstata agrandada, hiperplasia prostática, levantarse a orinar, orinar de noche, orinar muchas veces, chorro débil, chorro de orina débil, dificultad para orinar
@key -
I: saw palmetto, palma enana, licopeno
@key hpb_urinaria
C: próstata, "orinar de noche", "chorro débil"

@lang en
@key prostata_geral
F: prostate, prostate health, prostatitis, high PSA
@key hpb_urinaria
F: enlarged prostate, BPH, frequent urination, nighttime urination, nighttime bathroom trips, weak urine stream, weak stream
M: bathroom trips at night, bladder emptying
@key -
I: saw palmetto, lycopene, pygeum, beta-sitosterol, pumpkin seed
P*: Prostadine, ProstaVive, Fluxactive, ProstaStream, Prosta Peak, Prostagenix, Super Beta Prostate
C: "enlarged prostate", prostate, BPH, "frequent urination"

@lang it
@key prostata_geral
F: prostata
@key hpb_urinaria
F: prostata ingrossata, ipertrofia prostatica, urinare di notte
C: prostata

@lang fr
@key prostata_geral
F: prostate
@key hpb_urinaria
F: hypertrophie de la prostate, uriner la nuit, envies fréquentes d'uriner
C: prostate

@lang de
@key prostata_geral
F: prostata
@key hpb_urinaria
F: prostatavergrößerung, vergrößerte prostata, nächtlicher harndrang, häufiger harndrang
C: Prostata
@lang *
@key -
-: veterinário, veterinária, veterinary, cães e gatos, castração, piometra, canino, canina, felino

# =====================================================================
# 4. Calvície
# =====================================================================
@niche calvicie
@lang pt
@key calvicie_masculina
F: calvície, queda de cabelo, cabelo caindo, queda capilar, alopecia, alopecia androgenética, alopecia areata, entradas no cabelo, falhas no cabelo, cabelo ralo, afinamento do cabelo, fios finos, careca*, calvo, ficar careca, coroa rala, couro cabeludo aparecendo, crescer cabelo, nascer cabelo, fazer o cabelo crescer, fios novos, recuperar o cabelo
M: entradas, coroa, falhas, tônico capilar, loção capilar, tratamento capilar, crescimento capilar, fortalecer os fios, cabelo fraco
T: bloqueador de DHT, bloquear o DHT, DHT, óleo de alecrim, alecrim para cabelo, minoxidil oral (R), microagulhamento, dermaroller, derma roller, laser capilar, boné laser, capacete laser, luz vermelha, LED capilar, exossomos, PRP capilar, mesoterapia capilar, cafeína para cabelo
R: minoxidil, finasterida, dutasterida, propecia, avodart, espironolactona
I: biotina, saw palmetto, cafeína, queratina, pantenol, cisteína, zinco, ferro, vitamina D, colágeno, cebola, suco de cebola, babosa, jaborandi, pimenta
@key queda_feminina
F: queda de cabelo feminina, queda de cabelo pós-parto, cabelo caindo muito, eflúvio telógeno, cabelo fino feminino, alopecia feminina, couro cabeludo aparecendo na risca
@key barba
F: barba falhada, barba rala, falhas na barba, crescer barba, barba cheia, minoxidil na barba, preencher a barba
M: barba, bigode, cavanhaque
@key transplante_protese
F: transplante capilar, implante capilar, técnica FUE, FUE, prótese capilar, protese capilar, sistema capilar, micropigmentação capilar, transplante na Turquia
M: Turquia(B), clínica capilar
@key couro_cabeludo
F: caspa, dermatite seborreica, seborreia, coceira no couro cabeludo, couro cabeludo oleoso, descamação no couro cabeludo
@key cabelos_brancos
F: cabelos brancos, cabelo branco, fios brancos, grisalho, escurecer os fios sem tinta
@key -
-: barbearia, corte degradê, degradê, salão de beleza, escova progressiva, progressiva, alisamento, chapinha, secador, babyliss, mega hair, apliques, depilação, depilação a laser, queda de pelos, cachorro, cão, gato, pet, tosa, peruca de fantasia, fantasia
@key calvicie_masculina
C: "queda de cabelo", calvície, entradas, minoxidil, "crescer cabelo", "falhas no cabelo", "barba falhada", "transplante capilar", "prótese capilar", alopecia, "tônico capilar", "óleo de alecrim"

@lang es
@key calvicie_masculina
F: caída del cabello, caída de cabello, se me cae el pelo, calvicie, alopecia, alopecia androgenética, alopecia areata, entradas(M), coronilla, cabello ralo, cabello débil, pelo ralo, quedarse calvo, calvo, pelón, crecer el cabello, crecimiento del cabello, recuperar el cabello, pelo se cae, pelo se caía, cabello se cae, cabello se caía, se me caía el pelo, se caía a puñados
M: tónico capilar, loción capilar, tratamiento capilar, fortalecer el cabello
T: bloqueador de DHT, DHT, aceite de romero, romero para el cabello, tónico de romero, minoxidil oral (R), microagujas, dermaroller, gorra láser, láser capilar, luz roja, exosomas, PRP capilar
R: minoxidil, finasteride, finasterida, dutasterida
I: biotina, saw palmetto, cafeína, queratina, cebolla, sábila
@key transplante_protese
F: injerto capilar, trasplante capilar, prótesis capilar, trasplante en Turquía
@key barba
F: barba rala, barba con huecos, crecer la barba
@key -
-: barbería, corte de pelo, peluquería, alisado, plancha de pelo, depilación, mascota*, perro*, gato
@key calvicie_masculina
C: "caída del cabello", calvicie, alopecia, entradas, minoxidil, "crecer el cabello", "barba rala", "trasplante capilar", "aceite de romero"

@lang en
@key calvicie_masculina
F: hair loss, thinning hair, receding hairline, bald spot, balding, going bald, male pattern baldness, regrow hair, hair regrowth, grow hair back, alopecia, androgenetic alopecia, alopecia areata, hair shedding
M: hairline, crown, scalp(B), hair growth, thicker hair, fuller hair
T: DHT blocker, block DHT, DHT, rosemary oil, rosemary oil for hair, oral minoxidil (R), microneedling, derma roller, dermaroller, laser cap, laser helmet, red light therapy, LLLT, exosomes, PRP hair, caffeine shampoo, rice water
R: minoxidil, rogaine, finasteride, propecia, dutasteride, spironolactone
P: hims, !hers, !keeps, numan, !manual, ro.co
P*: Folifort, Follicle RX, Hair Fortin, Nutrafol, Viviscal, iRestore, Capillus, Kiierr
I: biotin, saw palmetto, pumpkin seed oil, ketoconazole, keratin, collagen, marine collagen
@key queda_feminina
F: female hair loss, female pattern hair loss, postpartum hair loss, telogen effluvium
@key transplante_protese
F: hair transplant, FUE hair transplant, Turkey hair transplant, hair system, hair replacement, scalp micropigmentation
@key barba
F: patchy beard, beard growth, grow a fuller beard
@key -
-: barber, haircut, hair salon, hair straightener, flat iron, hair dryer, wig costume, laser hair removal, hair removal, dog, cat, pet shedding
@key calvicie_masculina
C: "hair loss", "thinning hair", "receding hairline", "regrow hair", "DHT blocker", minoxidil, finasteride, "rosemary oil", "hair growth", "red light therapy", "hair transplant"

@lang it
@key calvicie_masculina
F: caduta dei capelli, calvizie, alopecia, stempiatura, diradamento, ricrescita capelli
T: bloccante DHT, olio di rosmarino
R: minoxidil, finasteride
@key transplante_protese
F: trapianto capelli
@key calvicie_masculina
C: "caduta dei capelli", calvizie

@lang fr
@key calvicie_masculina
F: chute de cheveux, calvitie, alopécie, golfes, cheveux clairsemés, repousse des cheveux
T: bloqueur de DHT, huile de romarin
R: minoxidil, finastéride
@key transplante_protese
F: greffe de cheveux
@key calvicie_masculina
C: "chute de cheveux", calvitie

@lang de
@key calvicie_masculina
F: haarausfall, glatze, geheimratsecken, lichtes haar, haarwachstum, kreisrunder haarausfall
T: dht-blocker, rosmarinöl
R: minoxidil, finasterid
@key transplante_protese
F: haartransplantation
@key calvicie_masculina
C: Haarausfall, Geheimratsecken

@lang *
@key -
E: 👨‍🦲, 🧑‍🦲, 💇‍♂️, 🧔

# =====================================================================
# 5. Emagrecimento
# =====================================================================
@niche emagrecimento
@lang pt
@key glp1_canetas
F: caneta emagrecedora, canetas emagrecedoras, caneta para emagrecer, mounjaro natural, ozempic natural, ozempic caseiro, mounjaro caseiro, mounjaro de pobre, ozempic de pobre, GLP-1 natural, GLP1 natural, efeito ozempic, efeito mounjaro, alternativa ao ozempic, substituto do ozempic
T: GLP-1, GLP1, hormônio da saciedade, ozempic da natureza, berberina ozempic, psyllium ozempic, gotas GLP-1, adesivo GLP-1
R: ozempic, wegovy, mounjaro, zepbound, saxenda, victoza, rybelsus, semaglutida, tirzepatida, liraglutida, retatrutida, sibutramina, orlistate, xenical, topiramato, bupropiona com naltrexona, contrave
@key truques_receitas
F: receita para emagrecer, receita que emagrece, truque para emagrecer, chá para emagrecer, chá que seca a barriga, chá seca barriga, gelatina mounjaro, gelatina que emagrece, receita da gelatina, truque do sal rosa, sal rosa para emagrecer, água com sal rosa
T: sal rosa, gelatina, truque da gelatina, truque do café, café emagrecedor, café com limão, água com limão em jejum, vinagre de maçã em jejum, truque do arroz, mistura antes de dormir, colher antes de dormir, ritual matinal, receita japonesa, segredo japonês, chá japonês, chá de hibisco, chá de canela, banana com canela, dieta do ovo, jejum intermitente, protocolo, desafio de 21 dias, desafio de 30 dias
B: ovo cozido
@key queimador_termogenico
F: queimador de gordura, queimar gordura, termogênico, termogênicos, acelerar o metabolismo, metabolismo acelerado, metabolismo lento
M: queima de gordura, derreter gordura, derrete a gordura, fat burner
I: cafeína, chá verde, cafeína anidra, L-carnitina, pimenta caiena, capsaicina, gengibre, cromo, picolinato de cromo
@key apetite_compulsao
F: inibidor de apetite, tirar a fome, sem fome, fome emocional, compulsão alimentar, compulsão por doce, vontade de doce, ansiedade por comida, beliscar o dia todo
M: saciedade, controlar a fome, controle do apetite, controlar o apetite, apetite controlado
I: psyllium, glucomanano, quitosana, faseolamina, fibras, goma guar, berberina
@key inchaco_retencao
F: desinchar, inchaço(B), retenção de líquido, retenção de líquidos, diurético natural, eliminar líquido
M: inchada, inchado, barriga inchada, pernas inchadas
I: cavalinha, chá verde, hibisco, dente-de-leão
@key gordura_localizada
F: secar barriga, secar a barriga, seca barriga, perder barriga, perder a barriga, perdi a barriga, perdeu a barriga, barriga chapada, barriga negativa, barriga lisa, gordura abdominal, gordura na barriga, gordura localizada, pochete, papada, culote, pneuzinhos, flancos, lipo sem cirurgia, lipo natural, lipoaspiração natural
M: barriga(B), barriguinha, cintura fina, medidas(B), perder medidas, cinta modeladora(B), cinta(B)
@key lipedema
F: lipedema, lipoedema, gordura nas pernas que não sai
@key metabolismo_hormonal
F: barriga de cortisol, barriga da menopausa, engordar na menopausa, tireoide lenta
M: cortisol alto, hipotireoidismo, resistência à insulina
T: cortisol, coquetel de cortisol, metabolismo travado, metabolismo bloqueado
@key -
F: emagrecer, emagrecimento, emagrec*, perder peso, perder quilos, eliminar quilos, perdeu quilos, perdi quilos, perdeu kg, perdi kg, eliminei quilos, eliminou quilos, quilos a menos, kg a menos, kg em, obesidade, sobrepeso, efeito sanfona, reeducação alimentar
M: dieta, quilos, kg, balança, IMC, magra, magro, corpo dos sonhos, caber na roupa
B: detox, low carb, shake, cardápio, plano alimentar, massa magra
-: ração, ração light, cachorro, gato, pet, seca roupa, secadora, secador, cinta de carga, academia de ginástica para pets, receita de bolo, gestante, grávida, bebê, plataforma vibratória, esteira ergométrica
C: emagrecer, emagrecimento, "secar barriga", "gordura abdominal", "mounjaro natural", "ozempic natural", "caneta emagrecedora", GLP-1, desinchar, "perder peso", "queimar gordura", termogênico, "inibidor de apetite", "sal rosa", "gelatina mounjaro", "barriga negativa", pochete, lipedema, "efeito sanfona", "chá para emagrecer", berberina, psyllium

@lang es
@key -
F: bajar de peso, perder peso, adelgazar, adelgazamiento, obesidad, sobrepeso, efecto rebote, perder kilos, bajar kilos, perdí kilos, perdió kilos, bajé kilos, bajó kilos
M: dieta, kilos, kilos menos
B: masa magra
@key queimador_termogenico
F: quemar grasa, quemagrasa, quemador de grasa
M: metabolismo lento, acelerar el metabolismo
@key gordura_localizada
F: grasa abdominal, grasa del abdomen, panza, pancita, barriga plana, abdomen plano, vientre plano, rollitos(M), llantitas, lonjas, reducir medidas, reductor, reductora(M), papada
M: faja(B), cintura(B)
@key glp1_canetas
F: ozempic natural, mounjaro natural, ozempic casero, mounjaro casero, pluma para bajar de peso, inyección para bajar de peso
T: GLP-1, berberina
R: ozempic, wegovy, mounjaro, saxenda, semaglutida, tirzepatida, liraglutida, sibutramina, orlistat, fentermina
@key truques_receitas
F: truco de la sal rosa, sal rosa para adelgazar, gelatina para bajar de peso, gelatina reductora, té para bajar de peso, té adelgazante, gotas para adelgazar, cápsulas para adelgazar
T: sal rosa, gelatina, truco del café, café para adelgazar, vinagre de manzana, ayuno intermitente, receta japonesa, té japonés
@key apetite_compulsao
F: inhibidor del apetito, quitar el hambre, ansiedad por comer, antojos de dulce
M: saciedad, antojos, controlar el apetito, control del apetito, control de peso
@key inchaco_retencao
F: deshinchar, retención de líquidos
@key lipedema
F: lipedema
@key metabolismo_hormonal
M: panza de cortisol
T: cortisol
@key -
I: chía, psyllium, glucomanano, garcinia, té verde, cafeína, L-carnitina, cromo, moringa, espirulina
-: alimento para perro, croquetas, mascota*, perro*, secadora, embarazada, embarazo, plataforma vibratoria, caminadora eléctrica, corredora eléctrica
C: "bajar de peso", adelgazar, "grasa abdominal", "quemar grasa", "ozempic natural", "mounjaro natural", "sal rosa", "gelatina para bajar de peso", panza, "abdomen plano", "té para bajar de peso", "gotas para adelgazar"

@lang en
@key -
F: weight loss, lose weight, losing weight, drop pounds, pounds lost, lbs lost, dropped dress sizes, lost dress sizes, obesity, overweight, medical weight loss
@key gordura_localizada
F: belly fat, stubborn fat, flat belly, flat stomach, lose belly fat, double chin, love handles, muffin top
@key queimador_termogenico
F: burn fat, fat burner, fat burning, metabolism booster, slow metabolism
@key apetite_compulsao
F: appetite suppressant, curb cravings, sugar cravings, emotional eating
@key inchaco_retencao
F: water retention, bloating(M)
@key lipedema
F: lipedema, lipoedema
@key glp1_canetas
F: natural GLP-1, GLP-1 alternative, natural Ozempic, Ozempic alternative, nature's Ozempic, natural Mounjaro, Brazilian Mounjaro, poor man's Ozempic, compounded semaglutide, compounded tirzepatide, GLP-1 patch, GLP-1 drops, weight loss injection, weight loss shot
T: GLP-1, berberine
R: ozempic, wegovy, mounjaro, zepbound, saxenda, rybelsus, semaglutide, tirzepatide, liraglutide, retatrutide, phentermine, orlistat, contrave, qsymia
@key truques_receitas
T: pink salt trick, pink salt recipe, salt trick, gelatin trick, gelatin recipe, coffee loophole, coffee trick, ice hack, ice water hack, purple peel exploit, rice method, japanese rice method, lemon balm trick, morning ritual, 7-second ritual, apple cider vinegar, okinawa, tibetan, himalayan secret
@key metabolismo_hormonal
T: cortisol belly, cortisol cocktail
@key -
P: hims, !hers, ro.co, noom, !found, !calibrate, henry meds, lillydirect, numan, !manual
P*: Mitolyn, Java Burn, Puravive, Ikaria Lean Belly Juice, Exipure, LeanBiome, Liv Pure, Alpilean, Okinawa Flat Belly Tonic, Lipozem, SlimJaro, BurnJaro, Sumatra Slim Belly Tonic, Lean Bliss, !Prima, Kelly Clarkson keto gummies
I: berberine, green tea extract, caffeine, chromium, glucomannan, psyllium, garcinia cambogia, apple cider vinegar, L-carnitine, cayenne, ginger, inositol, akkermansia
-: dog food, pet, dryer, pregnancy, pregnant, vibration plate, rowing machine, walking pad
@key truques_receitas
C: "weight loss", "lose weight", "belly fat", GLP-1, "natural GLP-1", "natural Ozempic", Ozempic, Mounjaro, "Brazilian Mounjaro", "pink salt trick", "gelatin trick", "coffee loophole", "cortisol belly", berberine, semaglutide, tirzepatide, "fat burner", "appetite suppressant", lipedema, "purple peel"(T)

@lang it
@key -
F: dimagrire, perdere peso
@key gordura_localizada
F: grasso addominale, pancia piatta
@key queimador_termogenico
F: bruciagrassi
@key glp1_canetas
F: ozempic naturale, mounjaro naturale
T: GLP-1
R: ozempic, wegovy, mounjaro, semaglutide
@key truques_receitas
T: trucco del sale rosa, sale rosa
@key -
C: dimagrire, "perdere peso", "grasso addominale"

@lang fr
@key -
F: maigrir, perdre du poids, perte de poids
@key gordura_localizada
F: graisse abdominale, ventre plat
@key queimador_termogenico
F: brûleur de graisse
@key glp1_canetas
F: ozempic naturel, mounjaro naturel
T: GLP-1
R: ozempic, wegovy, mounjaro, sémaglutide
@key truques_receitas
T: astuce du sel rose, sel rose
@key -
C: maigrir, "perdre du poids", "graisse abdominale"

@lang de
@key -
F: abnehmen, gewicht verlieren
@key gordura_localizada
F: bauchfett, flacher bauch
@key queimador_termogenico
F: fettverbrenner
@key glp1_canetas
F: abnehmspritze, natürliches ozempic
T: GLP-1
R: ozempic, wegovy, mounjaro, semaglutid
@key truques_receitas
T: pink salt trick, rosa salz
@key -
C: abnehmen, Bauchfett, Abnehmspritze

@lang *
@key -
E: ⚖️, 📉, 🔥

# =====================================================================
# 6. Outros nichos — Masculino
# =====================================================================
@niche ginecomastia
@key -
@lang pt
F: ginecomastia, peito de homem, mama masculina, peitinho masculino, gordura no peito
M: colete compressor
C: ginecomastia
@lang es
F: ginecomastia, pechos masculinos, senos en hombres
@lang en
F: gynecomastia, man boobs, moobs, chest fat
M: compression vest
C: gynecomastia

# =====================================================================
# Peso e metabolismo
# =====================================================================
@niche diabetes_glicemia
@key glicemia
@lang pt
F: diabetes, diabético, diabética, glicose alta, glicemia alta, açúcar no sangue, glicada, hemoglobina glicada, pré-diabetes, controlar a glicose, baixar a glicose, pâncreas(M)
R: metformina, glifage*, insulina(M)
I: canela, pata de vaca, berberina, cromo, jambolão
C: diabetes, "glicose alta"
@key -
-: exames laboratoriais, check-up, checkup, laboratório de análises, acompanhamento laboratorial, medicina diagnóstica, coleta domiciliar
@key glicemia
@lang es
F: diabetes, diabético, azúcar en la sangre, glucosa alta, prediabetes, bajar el azúcar
R: metformina, insulina(M)
C: diabetes, "azúcar en la sangre"
@lang en
F: blood sugar, type 2 diabetes, diabetic, prediabetes, A1C, high glucose, lower blood sugar
R: metformin, insulin(M)
I: cinnamon, bitter melon, gymnema, berberine, chromium
P*: GlucoTrust, Sugar Defender, GlucoBerry, Gluco6, GlucoFort
C: "blood sugar"
@key resistencia_insulina
@lang pt
F: resistência à insulina, resistência insulínica
@lang es
F: resistencia a la insulina
@lang en
F: insulin resistance
@lang *
@key -
E: 🩸

@niche cardio
@key pressao
@lang pt
F: pressão alta, hipertensão, hipertenso, baixar a pressão
C: "pressão alta"
@lang es
F: presión alta, hipertensión, presión arterial alta
@lang en
F: high blood pressure, hypertension, lower blood pressure
C: "high blood pressure"
@key colesterol
@lang pt
F: colesterol alto, triglicerídeos, triglicérides, LDL alto, baixar o colesterol
C: "colesterol alto"
@lang es
F: colesterol alto, triglicéridos
@lang en
F: high cholesterol, LDL, triglycerides
C: cholesterol(M)
@key circulacao_arterias
@lang pt
F: artérias entupidas, entupimento das artérias, placas nas artérias, má circulação, risco de infarto
I: ômega 3, alho, coenzima Q10
@lang es
F: arterias tapadas, mala circulación, infarto
@lang en
F: clogged arteries, arterial plaque, poor circulation, heart attack risk
I: omega-3, CoQ10, nattokinase

@niche figado
@key -
@lang pt
F: fígado gordo, gordura no fígado, esteatose, esteatose hepática, limpeza do fígado, detox do fígado
I: cardo mariano, silimarina
C: "gordura no fígado"
@lang es
F: hígado graso, limpiar el hígado, esteatosis
C: "hígado graso"
@lang en
F: fatty liver, liver detox, liver cleanse, NAFLD
I: milk thistle
C: "fatty liver"

# =====================================================================
# Íntimo e feminino
# =====================================================================
@niche saude_intima_feminina
@key libido_feminina
@lang pt
F: libido feminina, falta de desejo, desejo sexual feminino, sem vontade de transar, excitação feminina, orgasmo, dificuldade de chegar ao orgasmo
M: gel excitante, vigor íntimo feminino, libido da mulher, prazer feminino
C: "libido feminina"
@lang es
F: libido femenina, falta de deseo, deseo sexual femenino, orgasmo
@lang en
F: female libido, low libido women, women's sex drive, female arousal, orgasm
@key ressecamento
@lang pt
F: ressecamento vaginal, secura vaginal, lubrificação(M), dor na relação
@lang es
F: sequedad vaginal, resequedad vaginal, dolor en las relaciones
@lang en
F: vaginal dryness, painful sex
@key candidiase_odor
@lang pt
F: candidíase, candidiase de repetição, corrimento, odor íntimo, cheiro íntimo, mau cheiro íntimo, pH íntimo, vaginose
M: flora íntima, flora vaginal, saúde íntima, bem-estar íntimo, cuidados íntimos
I: probiótico íntimo
C: candidíase
@lang es
F: candidiasis, flujo vaginal, mal olor íntimo, olor vaginal, vaginosis
M: flora íntima, flora vaginal, salud íntima, bienestar íntimo, frescura íntima, cuidado íntimo
C: candidiasis
@lang en
F: yeast infection, BV, bacterial vaginosis, vaginal odor, feminine odor, pH balance
M: vaginal health, vaginal flora, vaginal probiotic
I: boric acid
C: "yeast infection"
@key infeccao_urinaria
@lang pt
F: infecção urinária, cistite, ardência ao urinar(M)
I: cranberry, D-manose
@lang es
F: infección urinaria, cistitis
@lang en
F: UTI, urinary tract infection
I: cranberry, D-mannose
@key rejuvenescimento_intimo
@lang pt
F: flacidez vaginal, rejuvenescimento íntimo, aperto vaginal, clitoroplastia, ninfoplastia, labioplastia, cirurgia íntima, clitóris(M)
T: pompoarismo
@lang es
F: flacidez vaginal, rejuvenecimiento íntimo, labioplastia, cirugía íntima
@lang en
F: vaginal tightening, vaginal rejuvenation, labiaplasty
T: kegel balls

@niche menopausa
@key -
@lang pt
F: menopausa, climatério, pré-menopausa, perimenopausa, fogachos, calorões, ondas de calor, suor noturno, reposição hormonal
I: amora, isoflavona, cimicífuga, prímula
C: menopausa, calorões
@lang es
F: menopausia, climaterio, bochornos, sofocos, sudores nocturnos, calores
C: menopausia, bochornos
@lang en
F: menopause, perimenopause, hot flashes, night sweats, HRT, menopause belly
I: black cohosh
C: menopause, "hot flashes"

@niche fertilidade_sop
@key fertilidade
@lang pt
F: engravidar, dificuldade para engravidar, tentantes, ovulação, fertilidade feminina
@lang es
F: quedar embarazada, fertilidad, ovulación
@lang en
F: get pregnant, trying to conceive, TTC, fertility, ovulation
@key sop
@lang pt
F: SOP, ovário policístico, síndrome dos ovários policísticos
I: inositol, mio-inositol
@lang es
F: ovario poliquístico, SOP
@lang en
F: PCOS, polycystic ovary
I: inositol, myo-inositol
@key endometriose
@lang pt
F: endometriose
@lang es
F: endometriosis
@lang en
F: endometriosis

@niche incontinencia
@key -
@lang pt
F: incontinência urinária, escape de urina, escape de xixi, perder xixi, bexiga hiperativa, bexiga solta, assoalho pélvico(M)
B: fralda geriátrica, absorvente
C: "incontinência urinária"
@lang es
F: incontinencia urinaria, pérdidas de orina, vejiga hiperactiva, suelo pélvico
C: "incontinencia urinaria"
@lang en
F: incontinence, bladder leaks, overactive bladder, pelvic floor(M), leaking when sneezing
C: "bladder leaks"

@niche produtos_eroticos
@key brinquedos
@lang pt
F: vibrador, vibradores, sugador(M), sugadores(M), sugador de clitóris, sugadores de clitóris, sugador clitoriano, rosa sugadora, sugador rosa, estimulador clitoriano, estimulador de clitóris, masturbador masculino, masturbador feminino, anel peniano, anel vibratório, capa peniana, prótese peniana(M), vibrador de casal, vibrador ponto G, vibrador rabbit, vibrador bullet, cápsula vibratória, ovo vibratório, calcinha vibratória, bolinhas tailandesas, plug anal, dildo, sex shop, sexshop, loja erótica, boutique sensual, produtos eróticos, brinquedo erótico, brinquedos eróticos, brinquedos adultos, satisfyer, ponto G(M)
C: vibrador, "sugador de clitóris", "sex shop", "produtos eróticos"
@lang es
F: vibrador, vibradores, succionador(M), succionador de clítoris, rosa succionadora, juguete sexual, juguetes sexuales, juguete erótico, juguetes eróticos, juguetes para adultos, sex shop, sexshop, tienda erótica, consolador, dildo, masturbador, masturbador masculino, anillo vibrador, anillo para el pene, huevo vibrador, bala vibradora, estimulador de clítoris, vibrador para parejas, bolas chinas, plug anal, satisfyer, punto G(M)
C: "juguete sexual", "succionador de clítoris", "sex shop"
@lang en
F: vibrator, vibrators, clitoral suction, rose toy, sex toy, sex toys, adult toy, adult toys, adult store, sex shop, masturbator, male masturbator, cock ring, rabbit vibrator, wand vibrator, bullet vibrator, couples vibrator, remote control vibrator, app controlled vibrator, panty vibrator, vibrating egg, clitoral stimulator, clit sucker, suction toy, pleasure toy, dildo, butt plug, anal plug, ben wa balls, fleshlight, satisfyer, womanizer, lovense, we-vibe, personal massager(M), wand massager(M), stroker(M), clitoral(M), G-spot(M)
C: "sex toy", vibrator, "rose toy", "adult toys", "clitoral suction", "couples vibrator"
@key geis_lubrificantes
@lang pt
F: gel lubrificante, gel lubrificante íntimo, lubrificante íntimo, lubrificante à base de água, lubrificante saborizado, lubrificante beijável, gel lubrificante comestível, gel excitante, gel esquenta, gel esquenta e esfria, gel hot, óleo de massagem sensual, lubrificante(M)
C: "gel lubrificante", "lubrificante íntimo"
@lang es
F: lubricante íntimo, lubricante sexual, lubricante personal, gel lubricante, lubricante a base de agua, lubricante con sabor, gel excitante, lubricante(M), gel íntimo(M)
C: "lubricante íntimo", "gel lubricante"
@lang en
F: lube, personal lubricant, water based lube, water based lubricant, silicone lube, flavored lube, warming lube, intimate lubricant, arousal gel, lubricant(M)
C: "personal lubricant", "water based lube", "arousal gel"
@key lingerie
@lang pt
F: lingerie sensual, lingerie sexy, lingerie erótica, fantasia erótica, fantasias eróticas, fantasia sensual, body rendado, body sensual, body transparente, cinta-liga, camisola sexy, camisola sensual, baby doll sensual, babydoll sensual, conjunto sensual, espartilho, corselet sensual, corpete sensual, cueca sensual, cueca erótica, calcinha comestível, robe sensual, lingerie(M), conjunto de lingerie(M), lingerie de renda(M), camisola de renda(M), meia arrastão(M), fantasia de enfermeira(M)
C: "lingerie sensual", "fantasia erótica", "body rendado"
@lang es
F: lencería sexy, lencería erótica, lencería sensual, disfraz erótico, disfraces eróticos, body sexy, babydoll, baby doll, liguero, ligueros, portaligas, corsé sexy, conjunto sexy, camisón sexy, ropa interior sexy, ropa interior erótica, bodystocking, lencería(M), lencería de encaje(M), disfraz sexy(M), medias de red(M)
C: "lencería sexy", "lencería erótica", "disfraz erótico"
@lang en
F: sexy lingerie, sensual lingerie, erotic lingerie, bodysuit lingerie, lingerie bodysuit, babydoll, babydoll lingerie, teddy lingerie, role play costume, roleplay costume, garter belt, garter set, bodystocking, fishnet bodystocking, sheer lingerie, boudoir lingerie, fantasy lingerie, sexy nightie, sexy nightgown, chemise lingerie, sexy underwear, men's sexy underwear, edible underwear, lingerie(M), lace lingerie(M), lingerie set(M), plus size lingerie(M), sexy costume(M)
C: "sexy lingerie", babydoll, "bodysuit lingerie", "role play costume", "garter belt"
@key cosmetico_sensual
@lang pt
F: perfume de feromônio, perfume de feromônios, perfume com feromônio, perfume com feromônios, perfume afrodisíaco, gel de sensação, gel beijável, gel comestível, óleo beijável, vela de massagem, vela beijável, bolinha explosiva, bolinhas explosivas, excitante feminino, excitante em gotas, gotas excitantes, gel vibrador, vibrador líquido, gel de jambu, cosmético sensual, cosméticos sensuais, cosmético erótico, cosméticos eróticos, kit sensual, kit erótico, feromônio(M), feromônios(M), afrodisíaco(M), spray retardante(M), gel retardante(M), retardante(M), dessensibilizante(M)
C: "perfume de feromônio", "bolinha explosiva", "cosméticos eróticos", "gel beijável"
@lang es
F: perfume con feromonas, perfume de feromonas, perfume afrodisíaco, gel estimulante, gel estimulante femenino, aceite de masaje erótico, aceite de masaje sensual, vela de masaje, gel comestible, aceite comestible, cosmética erótica, cosméticos eróticos, kit erótico, feromonas(M), afrodisíaco(M), retardante(M), spray retardante(M)
C: "perfume con feromonas", "gel estimulante", "vela de masaje"
@lang en
F: pheromone perfume, pheromone cologne, pheromone oil, pheromone spray, aphrodisiac perfume, arousal oil, arousal serum, arousal cream, massage candle, kissable massage oil, edible massage oil, sensual massage oil, erotic massage oil, warming massage oil, edible body paint, tingling gel, clitoral stimulating gel, pleasure balm, sensual kit, pheromones(M), pheromone(M), aphrodisiac(M), delay spray(M), delay gel(M), desensitizing spray(M)
C: "pheromone perfume", "pheromone cologne", "massage candle", "arousal oil", "delay spray"
@key infoproduto_adulto
@lang pt
F: curso de sedução, segredos da sedução, guia de sexo para casal, pompoarismo, pompoar, curso de pompoarismo, massagem tântrica, curso de massagem tântrica, como enlouquecer um homem na cama, enlouquecer um homem na cama, como enlouquecer um homem, kama sutra, posições sexuais, jogos eróticos, jogo erótico, baralho erótico, dados eróticos, apimentar a relação, apimentar o casamento, apimentar o relacionamento, curso de sexualidade, curso de dança sensual, bom de cama, boa de cama(M), jogos para casal(M), jogo de casal(M), posições na cama(M), esquentar a relação(M), arte da sedução(M), sexóloga(M), orgasmo feminino(M)
C: pompoarismo, "massagem tântrica", "apimentar a relação", "kama sutra"
@lang es
F: masaje tántrico, curso de masaje tántrico, guía de sexo para parejas, juegos eróticos, juego erótico, juegos de pareja picantes, dados eróticos, cartas eróticas, kama sutra, posiciones sexuales, curso de seducción, volver loco a un hombre en la cama, enloquecer a un hombre en la cama, pompoarismo, juegos para parejas(M), tantra(M), arte de la seducción(M), sexóloga(M)
C: "masaje tántrico", "juegos eróticos", "kama sutra"
@lang en
F: tantric massage, tantric massage course, tantra course, couples intimacy guide, couples intimacy, intimacy course, sex positions, sex positions guide, couples game, couples card game, spicy couples game, naughty dice, sex dice, kama sutra, yoni massage, how to last longer in bed guide, drive him wild in bed, drive your man wild, seduction course, sex coach, intimacy coach, pleasure coach, sexual wellness course, spice up your sex life, spice up the bedroom, kegel course(M), yoni course(M), tantric sex(M), art of seduction(M), dirty talk(M), female orgasm(M), bedroom secrets(M), spice up your relationship(M)
C: "tantric massage", "sex positions", "couples game", "kama sutra", "spice up your sex life"
@key relacionamento
@lang pt
F: app de encontro para adultos, site de encontro para adultos, encontros para adultos, encontros casuais, encontro casual, relacionamento casual, sugar daddy, sugar baby, sugar dating, namoro maduro, chat adulto, chat erótico, solteiros na sua cidade, solteiras na sua cidade, solteiras na sua região, relacionamento liberal, casais liberais, casa de swing, amizade colorida(M), namoro(M), namoro online(M), site de namoro(M), app de namoro(M), app de encontros(M), site de relacionamento(M), paquera(M)
C: "encontros casuais", "sugar daddy", "namoro maduro", "chat adulto"
@lang es
F: citas casuales, citas para adultos, encuentros casuales, encuentros discretos, relaciones casuales, sugar daddy, sugar baby, solteros cerca de ti, solteras cerca de ti, chat para adultos, chat erótico, citas maduras, swingers, app de citas(M), aplicación de citas(M), citas en línea(M)
C: "citas casuales", "encuentros casuales", "sugar daddy"
@lang en
F: adult dating, adult dating app, hookup app, casual dating, casual encounters, discreet dating, affair dating, sugar dating, sugar daddy, sugar baby, sugar mommy, cougar dating, mature dating, mature singles, singles near you, local singles, singles in your area, adult chat, no strings attached(M), one night stand, swingers, hookup(M), hook up(M), dating app(M), dating site(M), online dating(M), dating(M), meet singles(M), senior dating(M), flirt chat(M), friends with benefits(M)
C: "adult dating", "casual dating", "sugar dating", "hookup app", "mature dating", "singles near you"
@key -
@lang pt
-: bloco de concreto, máquina de bloco, cortadora de concreto, vibrador de concreto, vibrador para concreto, vibrador de imersão, vibrador para caçamba, vibrador de caçamba, vibrador pneumático, vibrador industrial, motor vibrador, mesa vibratória, placa vibratória, vibradores de concreto, vibradores de imersão, concretagem, concretar, betoneira, compactador de solo, locação de equipamentos, aluguel de equipamentos, confecção de lingerie, moldes de lingerie, corte e costura, lubrificante automotivo, óleo lubrificante, lubrificante para peça de mão, óleo de motor, massageador muscular, WD-40, sugador odontológico, sugador cirúrgico, sugador de saliva, sugador descartável, sugador endodôntico, sugador de pó, sugador nasal, aspirador nasal, sugador de mosquito, sugador de mosquitos, sugador de cravos, sugador de leite, odontológico, odontológica, odontológicos, odontológicas, odontologia, dentista, hospitalar, dentalspeed, dental speed, dentalcremer, dental cremer, body bebê, body de bebê, body infantil, lingerie pós-cirúrgica, sutiã pós-cirúrgico, retardante de chamas, retardante de chama, antichamas, armadilha de feromônio, feromônio para cães, feromônio para gatos, datação por carbono, violência no namoro
@lang es
-: vibrador de cemento, cortadora de concreto, compactadora, revolvedora, vibrador de concreto, vibrador para concreto, vibrador de hormigón, vibrador para hormigón, vibrador de inmersión, vibradores de concreto, hormigón, confección de lencería, curso de confección, patronaje, silla gamer, sillas gamer, succionador de piojos, peine eléctrico, aspirador nasal, succionador nasal, lubricante automotriz, lubricante industrial, aceite lubricante, lubricante para cadena, aceite de motor, odontológico, odontológica, dentista, body de bebé, body para bebé, ropa de bebé, retardante de llama, retardante de fuego, ignífugo, trampa de feromonas, datación por carbono, violencia en el noviazgo
@lang en
-: gun lube, gun oil, firearm, firearms, concrete vibrator, vibrator motor, vibration motor, vibration plate, vibrating plate, massage gun, engine lube, chain lube, lube oil, oil change, auto lube, dental chair, dental suction, saliva ejector, dentist, baby bodysuit, infant bodysuit, toddler, post surgical bra, flame retardant, fire retardant, pheromone trap, cat pheromone, dog pheromone, pheromone diffuser, carbon dating, radiocarbon dating, teen dating, dating violence, rv hookup, water hookup
@lang *
E: 🍆, 🍌, 🥒, 💦, 🔥, 💊, ⚡, 🍑

# =====================================================================
# Dor e corpo
# =====================================================================
@niche dor_articulacoes
@key joelho_artrose
@lang pt
F: dor no joelho, dor nas articulações, artrose, artrite, desgaste da cartilagem, cartilagem, condromalácia, joelho estalando, dor nos joelhos, dores nos joelhos, dor articular, dores articulares, joelheira(M)
C: "dor no joelho", artrose
@lang es
F: dolor de rodilla, dolor articular, artrosis, artritis, desgaste de cartílago
C: "dolor de rodilla"
@lang en
F: joint pain, knee pain, arthritis, osteoarthritis, cartilage, stiff joints
C: "joint pain"
@key coluna_ciatica
@lang pt
F: dor na coluna, dor nas costas, hérnia de disco, dor ciática, nervo ciático, bico de papagaio, lombar, dor no pescoço, dor cervical, torcicolo(M), dor no ombro(M)
C: "dor ciática"
@lang es
F: dolor de espalda, hernia de disco, ciática, nervio ciático, lumbalgia, dolor de cuello, dolor cervical
C: ciática
@lang en
F: back pain, sciatica, herniated disc, lower back pain, neck pain, stiff neck, shoulder pain(M), achy shoulders(M)
C: sciatica
@key pes_calcanhar
@lang pt
F: fascite plantar, esporão de calcâneo, esporão do calcâneo, esporão no calcanhar, joanete, joanetes, dor no calcanhar
M: dor nos pés, palmilha ortopédica, palmilhas ortopédicas
@lang es
F: fascitis plantar, espolón calcáneo, espolón de talón, juanete, juanetes, dolor en el talón, dolor de talón
M: dolor en los pies, dolor en tus pies, dolor de pies, plantillas ortopédicas
@lang en
F: plantar fasciitis, heel spur, heel spurs, heel pain, bunion, bunions
M: foot pain, orthotic insoles
@key fibromialgia
@lang pt
F: fibromialgia, dor crônica, dor no corpo todo
C: fibromialgia
@lang es
F: fibromialgia, dolor crónico
@lang en
F: fibromyalgia, chronic pain
@key -
@lang pt
I: colágeno tipo 2, UC-II, condroitina, glucosamina, cúrcuma, açafrão, MSM, ômega 3
@lang en
I: collagen type II, glucosamine, chondroitin, turmeric, boswellia
P*: Arctic Blast, Joint Genesis, Flexotone
@lang *
E: 🦵, 🦴

@niche neuropatia
@key -
@lang pt
F: neuropatia, neuropatia periférica, formigamento, formigamento nos pés, dormência nos pés, pés queimando, queimação nos pés, dor nos nervos
I: ácido alfa-lipoico, benfotiamina
C: neuropatia, "formigamento nos pés"
@lang es
F: neuropatía, hormigueo, adormecimiento de pies, ardor en los pies, dolor de nervios
C: neuropatía
@lang en
F: neuropathy, nerve pain, tingling, numbness, burning feet, pins and needles
I: alpha lipoic acid
P*: Nervive, Nerve Fresh, Nervala
C: neuropathy

@niche varizes_circulacao
@key -
@lang pt
F: varizes, vasinhos, microvarizes, pernas pesadas, pernas cansadas, má circulação nas pernas, inchaço nas pernas, má circulação
I: castanha-da-índia, diosmina, hesperidina
B: meia de compressão
C: varizes
@lang es
F: várices, varices, arañitas vasculares, piernas cansadas, piernas pesadas, venas varicosas, mala circulación en las piernas, piernas hinchadas, hinchazón en las piernas
C: várices
@lang en
F: varicose veins, spider veins, heavy legs, poor circulation in legs
I: horse chestnut
C: "varicose veins"

@niche hemorroidas
@key -
@lang pt
F: hemorroida*, fissura anal, coceira anal
C: hemorroida
@lang es
F: hemorroides, almorranas, fisura anal
C: hemorroides
@lang en
F: hemorrhoids, piles, anal fissure
C: hemorrhoids

@niche unhas_fungos
@key -
@lang pt
F: micose, micose de unha, fungo na unha, fungos nas unhas, onicomicose, unha amarela, unha grossa, frieira, pé de atleta, chulé, mau cheiro nos pés
C: "fungo na unha", micose
@lang es
F: hongos en las uñas, onicomicosis, uñas amarillas, pie de atleta, mal olor de pies
C: "hongos en las uñas"
@lang en
F: toenail fungus, nail fungus, onychomycosis, athlete's foot, smelly feet, yellow toenails
P*: Kerassentials, Keravita Pro, Metanail
C: "toenail fungus"

@niche pele
@key psoriase_dermatite
@lang pt
F: psoríase, dermatite, dermatite atópica, eczema
C: psoríase
@lang es
F: psoriasis, dermatitis, eccema
C: psoriasis
@lang en
F: psoriasis, eczema, atopic dermatitis
C: psoriasis
@key vitiligo
@lang pt
F: vitiligo, vitíligo
@lang es
F: vitiligo, vitíligo
@lang en
F: vitiligo
@key verrugas_acrocordons
@lang pt
F: verruga*, acrocórdon, acrocordon, pinta no pescoço, pintinhas na pele, sinais na pele
M: removedor de verruga, caneta removedora
C: verruga
@lang es
F: verrugas, acrocordones, lunares
C: verrugas
@lang en
F: skin tags, warts, moles, skin tag remover
C: "skin tags"
@key manchas_melasma
@lang pt
F: melasma, manchas na pele, manchas escuras, mancha de sol, clareador de manchas, manchas no rosto, clarear manchas, ácido kójico(M), pele uniforme(M)
C: melasma
@lang es
F: melasma, manchas en la piel, manchas oscuras, manchas en la cara, aclarar manchas, ácido kójico(M), piel más uniforme(M), tono uniforme(M)
@lang en
F: melasma, dark spots, hyperpigmentation, age spots, kojic acid(M), even skin tone(M)
C: "dark spots"
@key acne
@lang pt
F: acne, espinhas, cravos
@lang es
F: acné, granos, espinillas
@lang en
F: acne, pimples, breakouts
@key rosacea
@lang pt
F: rosácea
@lang es
F: rosácea
@lang en
F: rosacea
@key -
@lang pt
-: maquiagem, base líquida, batom

@niche intestino_digestao
@key intestino_preso
@lang pt
F: intestino preso, prisão de ventre, constipação, intestino travado
C: "intestino preso"
@lang es
F: estreñimiento, colon irritable
C: estreñimiento
@lang en
F: constipation, IBS, irritable bowel
C: constipation
@key gastrite_refluxo
@lang pt
F: gastrite, refluxo, azia, queimação no estômago, H. pylori, helicobacter
C: gastrite
@lang es
F: gastritis, reflujo, acidez estomacal
@lang en
F: acid reflux, heartburn, GERD, H. pylori
@key parasitas_limpeza
@lang pt
F: parasitas, vermes, lombriga, limpeza de parasitas, limpeza intestinal, desparasitar
T: limpeza de parasitas
C: parasitas
@lang es
F: parásitos, desparasitar, limpieza de colon, lombrices
C: parásitos
@lang en
F: parasite cleanse, parasites, worms, colon cleanse, gut cleanse, candida overgrowth
T: parasite cleanse
C: "parasite cleanse"
@key inchaco_gases
@lang pt
F: gases, barriga estufada, estufamento, inchaço abdominal, intestino inflamado, flora intestinal
M: barriga inchada
I: probiótico, psyllium, kefir, L-glutamina
@lang es
F: gases, inflamación abdominal, distensión abdominal
@lang en
F: bloating, gas(M), gut health(M), leaky gut
I: probiotic, psyllium
C: bloating

# =====================================================================
# Cabeça e sentidos
# =====================================================================
@niche visao
@key -
@lang pt
F: visão embaçada, vista cansada, vista embaçada, catarata, glaucoma, degeneração macular, enxergar sem óculos, presbiopia, perda de visão
I: luteína, zeaxantina
C: "vista cansada", catarata
@lang es
F: vista cansada, visión borrosa, cataratas, glaucoma, degeneración macular
@lang en
F: blurry vision, vision loss, cataracts, macular degeneration, eyesight, 20/20 vision
I: lutein, zeaxanthin
P*: Sight Care, Ocuprime, Vision 20
C: "blurry vision"

@niche audicao_zumbido
@key -
@lang pt
F: zumbido no ouvido, zumbido, chiado no ouvido, apito no ouvido, perda auditiva, surdez
M: labirintite
B: aparelho auditivo
C: "zumbido no ouvido"
@lang es
F: zumbido en los oídos, tinnitus, pitido en el oído, pérdida auditiva
C: "zumbido en los oídos"
@lang en
F: tinnitus, ringing in ears, ear ringing, hearing loss
B: hearing aid
P*: Quietum Plus, Cortexi, Sonovive, Silencil, Zeneara
C: tinnitus

@niche memoria_cognicao
@key -
@lang pt
F: perda de memória, memória fraca, esquecimento, névoa mental, Alzheimer, demência, falta de foco
I: ginkgo biloba, bacopa, juba de leão, fosfatidilserina
C: "perda de memória"
@lang es
F: pérdida de memoria, olvidos, niebla mental, alzheimer, demencia
C: "pérdida de memoria"
@lang en
F: memory loss, brain fog, dementia, Alzheimer's, cognitive decline, nootropic
I: ginkgo biloba, bacopa, lion's mane
P*: Neurotonix, Synaptigen, Pineal Guardian
C: "memory loss", "brain fog"

@niche sono_ansiedade
@key insonia
@lang pt
F: insônia, não consigo dormir, dormir melhor, sono profundo, acordar cansado
I: melatonina, magnésio, mulungu, passiflora, valeriana, camomila, L-teanina
C: insônia
@lang es
F: insomnio, no puedo dormir, dormir mejor
C: insomnio
@lang en
F: insomnia, can't sleep, sleep better(M), deep sleep
I: melatonin, magnesium glycinate
C: insomnia
@key ansiedade_estresse
@lang pt
F: ansiedade, crise de ansiedade, estresse(M), cortisol alto, nervosismo
I: ashwagandha, rhodiola
C: ansiedade
@lang es
F: ansiedad, estrés(M), ataques de pánico
@lang en
F: anxiety, stress(M), panic attacks, high cortisol
I: ashwagandha, rhodiola
C: anxiety
@lang *
@key -
E: 😴

@niche ronco_apneia
@key -
@lang pt
F: ronco, roncar, ronca, apneia, apneia do sono, dilatador nasal, antirronco
C: ronco, "apneia do sono"
@lang es
F: ronquido, roncar, apnea del sueño, antirronquidos
C: ronquido
@lang en
F: snoring, sleep apnea, anti-snoring, chin strap
T: mouth tape
C: snoring

@niche dentes_halito
@key gengiva
@lang pt
F: gengivite, gengiva sangrando, gengiva retraída, periodontite, dente mole, retração gengival, gengiva inflamada, gengiva(M), gengivas(M)
C: gengivite
@lang es
F: gingivitis, encías sangrantes, periodontitis, problemas de encías, encías inflamadas, encías retraídas, enfermedad de las encías, encías(M)
@lang en
F: gum disease, bleeding gums, receding gums, periodontitis, gum recession, gum health(M)
C: "gum disease"
@key halito
@lang pt
F: mau hálito, halitose, bafo
C: "mau hálito"
@lang es
F: mal aliento, halitosis
C: "mal aliento"
@lang en
F: bad breath, halitosis
C: "bad breath"
@key clareamento
@lang pt
F: clareamento dental, dentes amarelos, clarear os dentes
@lang es
F: blanqueamiento dental, dientes amarillos
@lang en
F: teeth whitening, yellow teeth
@key -
P*: ProDentim, Steel Bite Pro, Dentitox Pro, DentaVive
@lang *
E: 🦷

@niche vicios
@key cigarro
@lang pt
F: parar de fumar, largar o cigarro, vício em cigarro, largar o vape
C: "parar de fumar"
@lang es
F: dejar de fumar
@lang en
F: quit smoking, stop smoking, quit vaping
C: "quit smoking"
@key alcool
@lang pt
F: parar de beber, vício em álcool, alcoolismo
@lang es
F: dejar de beber, alcoholismo
@lang en
F: stop drinking, alcohol cravings, alcoholism

# =====================================================================
# 7.1 Formato e mecanismo
# =====================================================================
@dim formato
@key capsula
@lang pt
F: cápsula, cápsulas, caps, comprimido, comprimidos, pílula, pote, potes
@lang es
F: cápsula, cápsulas, pastilla, pastillas, frasco
@lang en
F: capsule, capsules, pill, pills, tablet, bottle
@key gotas
@lang pt
F: gotas, gotinhas, sublingual, conta-gotas
@lang es
F: gotas, gotero, sublingual
@lang en
F: drops, liquid drops, sublingual, tincture
@key gummy
@lang pt
F: goma, gominha, gummy, gummies
@lang es
F: gomitas, gomas
@lang en
F: gummies, gummy
@key cha
@lang pt
F: chá, infusão, sachê de chá
@lang es
F: !té, infusión
@lang en
F: tea, tonic, herbal tea
@key po_sache
@lang pt
F: pó, sachê, shake, solúvel
@lang es
F: polvo, !sobre, sobres, batido
@lang en
F: powder, sachet, shake, drink mix
@key spray
@lang pt
F: spray, borrifador
@lang es
F: spray, atomizador
@lang en
F: spray, mist
@key gel_creme
@lang pt
F: gel, creme, pomada, loção
@lang es
F: gel, crema, pomada, loción
@lang en
F: gel, cream, ointment, lotion, balm
@key oleo_serum
@lang pt
F: óleo, sérum, tônico capilar
@lang es
F: aceite, sérum, tónico
@lang en
F: oil, serum, tonic
@key adesivo
@lang pt
F: adesivo, patch
@lang es
F: parche
@lang en
F: patch, patches
@key shampoo
@lang pt
F: shampoo, xampu
@lang es
F: champú
@lang en
F: shampoo
@key caneta_injecao
@lang pt
F: caneta, injeção, aplicação semanal
@lang es
F: pluma, inyección
@lang en
F: pen, injection, shot, weekly shot
@key aparelho
@lang pt
F: aparelho, bomba peniana, extensor, boné laser, capacete laser, dermaroller, massageador, dilatador
@lang es
F: aparato, bomba de vacío, gorra láser, masajeador
@lang en
F: device, pump, extender, laser cap, red light device, massager
@key protocolo_programa
@lang pt
F: protocolo, método, programa, ebook, e-book, guia, desafio, plano alimentar, receita em vídeo, aula
@lang es
F: protocolo, método, programa, guía, reto, plan
@lang en
F: protocol, program, guide, ebook, challenge, plan, recipe video
@key telemedicina
@lang pt
F: consulta online, médico online, receita online, receita digital, telemedicina
@lang es
F: consulta en línea, médico en línea, receta en línea
@lang en
F: online visit, telehealth, online prescription, prescribed online
@key procedimento
@lang pt
F: transplante, implante, procedimento, clínica, cirurgia
@lang es
F: trasplante, injerto, clínica, cirugía
@lang en
F: transplant, procedure, clinic, surgery

# =====================================================================
# 7.2 Gancho
# =====================================================================
@dim gancho
@key segredo_revelado
@lang pt
F: segredo, truque, descoberta, o que ninguém conta, o que os médicos não contam, revelado, escondem de você
@lang es
F: secreto, truco, descubrimiento, lo que no te cuentan
@lang en
F: secret, trick, hack, loophole, discovery, what doctors won't tell, they don't want you to know
@key mecanismo_unico
@lang pt
F: a verdadeira causa, causa raiz, não é culpa sua, o real motivo, desbloqueia
@lang es
F: la verdadera causa, causa raíz, no es tu culpa
@lang en
F: the real cause, root cause, not your fault, unlocks
@key receita_caseira
@lang pt
F: receita, mistura, colher, antes de dormir, em jejum, caseiro, ingrediente da cozinha
@lang es
F: receta, mezcla, cucharada, antes de dormir, en ayunas, casero
@lang en
F: recipe, mix, teaspoon, before bed, on an empty stomach, kitchen ingredient
@key autoridade_medica
@lang pt
F: médico revela, urologista, dermatologista, endocrinologista, nutrólogo, especialista, Dr., Dra., doutor, cientistas
@lang es
F: médico revela, urólogo, dermatólogo, especialista, doctor
@lang en
F: doctor reveals, urologist, dermatologist, MD, scientists, researchers
@key noticia
@lang pt
F: urgente, notícia, reportagem, plantão, exclusivo, acaba de ser
@lang es
F: urgente, noticia, reportaje, última hora
@lang en
F: breaking, news, report, just announced
@key celebridade
@lang *
F: Drauzio Varella, Ana Maria Braga, Fátima Bernardes, Luciano Huck, Faustão, William Bonner, Xuxa, ^Eliana, Sônia Abrão, Dr. Oz, Oprah, Kelly Clarkson, Melissa McCarthy, Adele, Dolly Parton, Steve Harvey, Tom Hanks, Sanjay Gupta, Elon Musk
@key vergonha_relacionamento
@lang pt
F: vergonha, ela vai te trocar, sua mulher, sua esposa, humilhação, constrangimento
@lang es
F: vergüenza, tu mujer, tu esposa, humillación
@lang en
F: embarrassing, your wife, your partner, she'll leave
@key medo_risco
@lang pt
F: antes que seja tarde, perigo, alerta, cuidado, pode ser grave
@lang es
F: antes de que sea tarde, peligro, alerta
@lang en
F: before it's too late, warning, danger
@key idade
@lang pt
F: depois dos 40, depois dos 50, acima de 60, 40+, 50+, 60+
@lang es
F: después de los 40, mayores de 50
@lang en
F: over 40, over 50, after 60, 50+
@key rapidez
@lang pt
F: em 7 dias, em 30 dias, em minutos, resultado rápido, da noite para o dia
@lang es
F: en 7 días, en minutos, resultados rápidos
@lang en
F: in 7 days, in minutes, overnight, fast results
@key natural
@lang pt
F: 100% natural, natural, sem efeitos colaterais, sem remédio, sem cirurgia
@lang es
F: 100% natural, sin efectos secundarios, sin cirugía
@lang en
F: all-natural, no side effects, drug-free, no surgery
@key prova_social
@lang pt
F: mais de mil, milhares de homens, milhares de mulheres, depoimento, resultado real
@lang es
F: miles de hombres, testimonio, resultados reales
@lang en
F: thousands of men, real results, testimonials
@key antes_depois
@lang pt
F: antes e depois, antes x depois, resultado em fotos
@lang es
F: antes y después
@lang en
F: before and after, before/after
@key urgencia_saida
@lang pt
F: vai sair do ar, assista antes que tirem, vídeo será removido, últimas unidades
@lang es
F: lo van a borrar, últimas unidades
@lang en
F: will be taken down, before it's removed, limited stock

# =====================================================================
# 7.3 Oferta
# =====================================================================
@dim oferta
@key kit
@lang pt
F: kit, compre 3 leve 5, leve 2 pague 1, kit 6 potes, tratamento completo, 3 meses
@lang es
F: kit, compra 3 lleva 5, 2x1, tratamiento completo
@lang en
F: buy 3 get 3 free, 6 bottles, best value, 180-day supply
@key pague_na_entrega
@lang pt
F: pague na entrega, pagamento na entrega, pague só quando receber, receba e pague, pagamento à cobrança, à cobrança
C: "pague na entrega", "pagamento na entrega", "pagamento à cobrança"
@lang es
F: pago contra entrega, pago contraentrega, contraentrega, paga al recibir, pagás al recibir, pago al recibir
C: "pago contra entrega", contraentrega, "paga al recibir"
@lang en
F: cash on delivery, COD, pay on delivery, pay when you receive
@lang it
C: "pagamento alla consegna"
@lang fr
C: "paiement à la livraison"
@lang de
C: Nachnahme
@key garantia
@lang pt
F: garantia, garantia de 30 dias, garantia de 90 dias, devolvemos seu dinheiro, risco zero
@lang es
F: garantía, devolución de dinero
@lang en
F: money-back guarantee, 60-day guarantee, 180-day guarantee, risk-free
@key frete_gratis
@lang pt
F: frete grátis, entrega grátis
@lang es
F: envío gratis
@lang en
F: free shipping
@key desconto
@lang pt
F: desconto, % off, promoção, preço especial, cupom
@lang es
F: descuento, oferta, promoción
@lang en
F: discount, % off, sale, special price
@key brinde
@lang pt
F: brinde, bônus, de presente
@lang es
F: regalo, bono
@lang en
F: free bonus, free gift
@key assinatura
@lang pt
F: assinatura, recorrente, todo mês
@lang es
F: suscripción
@lang en
F: subscription, autoship, subscribe and save
@key estoque_limitado
@lang pt
F: últimas unidades, estoque limitado, só hoje
@lang es
F: últimas unidades, solo hoy
@lang en
F: limited stock, today only

# =====================================================================
# 7.4 Público
# =====================================================================
@dim publico
@key homem
@lang pt
F: homem, homens, masculino
@lang es
F: hombre, hombres
@lang en
F: men, guys
@key mulher
@lang pt
F: mulher, mulheres, feminino
@lang es
F: mujer, mujeres
@lang en
F: women, ladies
@key 40_mais
@lang pt
F: depois dos 40, 40+
@lang en
F: over 40
@key 60_mais
@lang pt
F: 60+, idosos, terceira idade
@lang es
F: adultos mayores
@lang en
F: seniors
@key diabetico
@lang pt
F: diabético, diabética, diabéticos
@lang es
F: diabético, diabéticos
@lang en
F: diabetic, diabetics
@key pos_parto
@lang pt
F: pós-parto
@lang es
F: postparto
@lang en
F: postpartum
@key menopausa
@lang pt
F: menopausa
@lang es
F: menopausia
@lang en
F: menopause
@key jovem
@lang pt
F: jovem, 20 anos
@lang es
F: joven
@lang en
F: young

# =====================================================================
# 8. Bandeiras de risco
# =====================================================================
@dim risco
@key remedio_modificador
@lang pt
F: natural, caseiro, de pobre, alternativa, substitui, substituto, versão natural, sem receita
@lang es
F: natural, casero, alternativa, sustituto, sin receta
@lang en
F: natural, homemade, poor man's, alternative, replaces, no prescription
@key glp1
@lang *
F: ozempic, wegovy, mounjaro, zepbound, saxenda, victoza, rybelsus, semaglutida, semaglutide, sémaglutide, semaglutid, tirzepatida, tirzepatide, liraglutida, liraglutide, retatrutida, retatrutide
@lang pt
F: caneta emagrecedora, canetas emagrecedoras
@lang es
F: pluma para bajar de peso
@lang en
F: weight loss injection, weight loss shot
@key promessa_cura
@lang pt
F: cura, curar, cura definitiva, acabe com, elimina para sempre, reverte, reverter, jogue fora seus remédios, substitui o remédio
@lang es
F: cura, curar, elimina para siempre, revierte
@lang en
F: cure, reverse, eliminate for good, ditch your meds
@key selo_orgao
@lang pt
F: aprovado pela Anvisa, registrado na Anvisa, Anvisa aprova, cientificamente comprovado
@lang es
F: aprobado por COFEPRIS, INVIMA
@lang en
F: FDA approved, FDA-approved, clinically proven
@key autoridade_medica
@lang *
F: Harvard, Mayo Clinic, Johns Hopkins, Stanford, ^Einstein, USP, Hospital Sírio-Libanês
@key noticia_falsa
@lang *
F: Globo Repórter, ^Fantástico, Jornal Nacional, ^G1, ^Domingão, ^Mais Você, ^Encontro, ^Record, SBT, ^Band, Shark Tank, Fox News, CNN, BBC, Good Morning America, ^TODAY
@key celebridade
@lang *
F: Drauzio Varella, Ana Maria Braga, Fátima Bernardes, Luciano Huck, Faustão, William Bonner, Xuxa, ^Eliana, Sônia Abrão, Dr. Oz, Oprah, Kelly Clarkson, Melissa McCarthy, Adele, Dolly Parton, Steve Harvey, Tom Hanks, Sanjay Gupta, Elon Musk

# =====================================================================
# 9. Tipo de funil (sinais de texto)
# =====================================================================
@dim funil
@key whatsapp
@lang pt
F: chama no zap, chama no whats, peça pelo WhatsApp, fale no WhatsApp
C: "chama no zap"
@lang es
F: escríbenos al WhatsApp, pide por WhatsApp
@key cod_form
@lang *
F: logzz, coinzz, dropi
@key vsl
@lang pt
F: assista ao vídeo, vídeo vai sair do ar
@lang es
F: mira el video
@lang en
F: watch the video
@key quiz
@lang pt
F: pergunta 1 de, faça o teste, responda
M: descubra
@lang es
F: haz el test
@lang en
F: take the quiz
@key telemedicina
@lang en
P: hims, forhims, bluechew, !roman, ro.co, numan, !manual, !hers, !keeps, noom, !found, !calibrate, henry meds, lillydirect
"""

_DIRECTIVE = re.compile(r"^@(dim|niche|lang|key)\s+(\S+)\s*$")
# O reforço em francês fica em arquivo próprio e é lido depois da semente principal.
SEED = SEED + SEED_FR

_LINE = re.compile(r"^(P\*|[FMBRTPIEC-]):\s*(.*)$")
_KIND_SUFFIX = re.compile(r"\(([FMBRTIP])\)\s*$")
_SHORT = re.compile(r"[a-z]{1,3}")


def _parse_item(raw: str) -> dict[str, Any] | None:
    item = raw.strip()
    if not item:
        return None
    active = True
    force_guard = False
    while item[:1] in "!^":
        if item[0] == "!":
            active = False
        else:
            force_guard = True
        item = item[1:].strip()
    kind_override = None
    m = _KIND_SUFFIX.search(item)
    if m:
        kind_override = m.group(1)
        item = item[: m.start()].strip()
    quoted = len(item) >= 2 and item[0] == item[-1] == '"'
    if quoted:
        item = item[1:-1].strip()
    is_prefix = item.endswith("*") and len(item) > 1
    if is_prefix:
        item = item[:-1].strip()
    return {
        "display": item,
        "active": active,
        "force_guard": force_guard,
        "kind_override": kind_override,
        "quoted": quoted,
        "is_prefix": is_prefix,
    }


def _concept_map() -> dict[str, str]:
    out: dict[str, str] = {}
    for concept, termos in _CONCEPTS_SRC.items():
        for t in termos.split(","):
            norm = normalize_term(t)
            if norm:
                out.setdefault(norm, concept)
    return out


def _unique_key(row: dict[str, Any]) -> tuple[str, str, str, str, str]:
    return (row["dimension"], row["niche"] or "", row["lang"], row["term"], row["kind"])


@lru_cache(maxsize=1)
def _parsed() -> tuple[tuple[dict[str, Any], ...], tuple[str, ...]]:
    concepts = _concept_map()
    rows: list[dict[str, Any]] = []
    index: dict[tuple[str, str, str, str, str], dict[str, Any]] = {}
    duplicates: list[str] = []
    dim, niche, lang, key = "nicho", None, "pt", None
    for n, raw_line in enumerate(SEED.splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        d = _DIRECTIVE.match(line)
        if d:
            name, value = d.groups()
            if name == "dim":
                if value not in DIMENSIONS:
                    raise ValueError(f"linha {n}: dimensão desconhecida {value!r}")
                dim, niche, key = value, None, None
            elif name == "niche":
                niche, key = value, None
            elif name == "lang":
                lang = value
            else:
                key = None if value == "-" else value
            continue
        m = _LINE.match(line)
        if not m:
            raise ValueError(f"linha {n} da semente não reconhecida: {line!r}")
        code, body = m.groups()
        for raw in body.split(","):
            it = _parse_item(raw)
            if it is None:
                continue
            term = normalize_term(it["display"])
            if not term:
                continue
            if code == "C":
                _collect(rows, index, it, term, dim, niche, lang, key, concepts)
                continue
            letter = it["kind_override"] or code
            kind, weight = KINDS[letter]
            row_lang = "*" if code == "E" else lang
            row = _make_row(
                it, term, kind, weight, dim, niche, row_lang, key, concepts,
                verified=code != "P*",
            )
            uk = _unique_key(row)
            if uk in index:
                duplicates.append(f"{dim}/{niche or '-'}/{row_lang}/{kind}: {term}")
                continue
            index[uk] = row
            rows.append(row)
    _link_translations(rows)
    return tuple(rows), tuple(duplicates)


def _auto_concept(niche: str | None, key: str | None, term: str) -> str:
    """Conceito automático `nicho:subnicho:termo` (dicionário §12)."""
    return f"{niche}:{key or 'geral'}:{term.replace(' ', '_')}"


def _family_key(term: str) -> str:
    """Chave que junta grafias e traduções próximas de um termo: sem espaço nem hífen, "ph" como
    "f", "th" como "t", "y" como "i", sem letra dobrada e sem o "s" e a vogal do fim (termo de 6
    letras ou mais). "finasterida", "finasteride" e "finasterid" dão "finasterid"; "lycopene" e
    "licopeno", "licopen". Só vale dentro do mesmo nicho."""
    t = re.sub(r"[^a-z0-9]", "", term.replace("ph", "f").replace("th", "t").replace("y", "i"))
    t = re.sub(r"(.)\1+", r"\1", t)
    if len(t) >= 6 and t.endswith("s"):
        t = t[:-1]
    if len(t) >= 6 and t[-1] in "aeo":
        t = t[:-1]
    return t


def _translation_groups() -> dict[str, list[set[str]]]:
    """`_TRANSLATIONS` normalizado: nicho -> grupos de termos."""
    out: dict[str, list[set[str]]] = {}
    for niche, texto in _TRANSLATIONS.items():
        for grupo in texto.split(";"):
            termos = {normalize_term(t) for t in grupo.split("=")} - {""}
            if len(termos) > 1:
                out.setdefault(niche, []).append(termos)
    return out


def _link_translations(rows: list[dict[str, Any]]) -> None:
    """Mesmo conceito para as traduções de um remédio, produto, truque ou ingrediente do mesmo
    nicho (ver o topo do módulo). Grupo com dois conceitos nomeados diferentes fica como está."""
    elegiveis = [
        i
        for i, r in enumerate(rows)
        if r["dimension"] == "nicho" and r["niche"] and r["kind"] in _CONCEPT_KINDS
    ]
    pai = {i: i for i in elegiveis}

    def raiz(i: int) -> int:
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i

    def unir(a: int, b: int) -> None:
        pai[raiz(a)] = raiz(b)

    primeiro: dict[tuple[str, str], int] = {}
    por_termo: dict[tuple[str, str], list[int]] = {}
    for i in elegiveis:
        r = rows[i]
        k = (r["niche"], _family_key(r["term"]))
        if k in primeiro:
            unir(i, primeiro[k])
        else:
            primeiro[k] = i
        por_termo.setdefault((r["niche"], r["term"]), []).append(i)
    for niche, grupos in _translation_groups().items():
        for termos in grupos:
            membros = [i for t in termos for i in por_termo.get((niche, t), [])]
            for i in membros[1:]:
                unir(i, membros[0])

    componentes: dict[int, list[int]] = {}
    for i in elegiveis:
        componentes.setdefault(raiz(i), []).append(i)
    for membros in componentes.values():
        if len(membros) < 2:
            continue
        grupo = [rows[i] for i in membros]
        nomeados = {r["concept"] for r in grupo if r["concept"] and ":" not in r["concept"]}
        if len(nomeados) > 1:
            continue
        if nomeados:
            conceito = nomeados.pop()
        else:
            rep = min(
                membros,
                key=lambda i: (
                    _LANG_ORDER.index(rows[i]["lang"]) if rows[i]["lang"] in _LANG_ORDER else 99,
                    _CONCEPT_KINDS.index(rows[i]["kind"]),
                    i,
                ),
            )
            conceito = _auto_concept(rows[rep]["niche"], rows[rep]["key"], rows[rep]["term"])
        for r in grupo:
            if r["concept"] is None or ":" in r["concept"]:
                r["concept"] = conceito


def _make_row(
    it: dict[str, Any],
    term: str,
    kind: str,
    weight: float,
    dim: str,
    niche: str | None,
    lang: str,
    key: str | None,
    concepts: dict[str, str],
    *,
    verified: bool = True,
) -> dict[str, Any]:
    concept = concepts.get(term)
    if concept is None and dim == "nicho" and kind in ("truque", "produto", "remedio"):
        concept = _auto_concept(niche, key, term)
    short = bool(_SHORT.fullmatch(term)) or it["force_guard"]
    return {
        "concept": concept,
        "dimension": dim,
        "niche": niche if dim == "nicho" else None,
        "key": key,
        "lang": lang,
        "term": term,
        "display": it["display"],
        "kind": kind,
        "weight": weight,
        "is_prefix": it["is_prefix"],
        "short_guard": short and kind != "emoji",
        "collect": False,
        "exact_phrase": False,
        "verified": verified,
        "source": "semente",
        "active": it["active"],
    }


def _collect(
    rows: list[dict[str, Any]],
    index: dict[tuple[str, str, str, str, str], dict[str, Any]],
    it: dict[str, Any],
    term: str,
    dim: str,
    niche: str | None,
    lang: str,
    key: str | None,
    concepts: dict[str, str],
) -> None:
    """Marca como palavra de coleta o termo já existente (mesma dimensão, nicho e idioma);
    se não existir, cria como forte (ou no tipo indicado no item) com o subnicho atual."""
    exact = it["quoted"] and len(term.split()) >= 2
    alvo = None
    for row in rows:
        if (
            row["dimension"] == dim
            and row["niche"] == (niche if dim == "nicho" else None)
            and row["lang"] == lang
            and row["term"] == term
            and row["kind"] != "negativo"
        ):
            alvo = row
            break
    if alvo is None:
        letter = it["kind_override"] or "F"
        kind, weight = KINDS[letter]
        alvo = _make_row(it, term, kind, weight, dim, niche, lang, key, concepts)
        uk = _unique_key(alvo)
        if uk in index:
            alvo = index[uk]
        else:
            index[uk] = alvo
            rows.append(alvo)
    alvo["collect"] = True
    alvo["exact_phrase"] = alvo["exact_phrase"] or exact


def seed_rows() -> list[dict[str, Any]]:
    """Linhas da semente (cópias), prontas para `lexicon_terms`."""
    rows, _ = _parsed()
    return [dict(r) for r in rows]


def seed_translation_misses() -> list[str]:
    """Termos de `_TRANSLATIONS` que não existem na semente como remédio, produto, truque ou
    ingrediente do nicho (erro de digitação ou termo que saiu)."""
    rows, _ = _parsed()
    existe = {
        (r["niche"], r["term"])
        for r in rows
        if r["dimension"] == "nicho" and r["kind"] in _CONCEPT_KINDS
    }
    return [
        f"{niche}: {t}"
        for niche, grupos in _translation_groups().items()
        for termos in grupos
        for t in sorted(termos)
        if (niche, t) not in existe
    ]


def seed_duplicates() -> list[str]:
    """Itens repetidos na semente que ficaram de fora (o primeiro vence)."""
    return list(_parsed()[1])
