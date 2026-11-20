---
tipo: referencia
data: 2026-10-23
status: semente (o subagente N0 transcreve para `adspy/seeds/lexicon_sensitive.py`)
tags: [plano, v5, nichos-sensiveis, dicionario, lexico, nutra, black]
---

# Dicionário semente dos nichos sensíveis

Parte do [[plano-v5-nichos-sensiveis]]. É a fonte do léxico único (tabela `lexicon_terms`). Junta e substitui os termos de saúde e de adulto que hoje estão espalhados em `taxonomy.CATEGORIES`, `ADULT_NICHES`, `HEALTH_NICHES` e `NICHES` (grupo black).

Este dicionário é o **mínimo**. Ele cresce sozinho por três caminhos: sugestões mineradas (N4), nomes de produto descobertos na coleta (N2) e termos que o usuário adiciona na tela Dicionário.

## 0. Legenda e regras de transcrição

| Marca | Peso | Significado |
|---|---|---|
| **F** | 1,0 | Forte: sozinho já marca o nicho. |
| **M** | 0,6 | Médio: precisa de outro sinal (outro termo, nome ou categoria da página, domínio, página de venda). |
| **B** | 0,3 | Baixo: só soma. |
| **R** | 1,0 + risco | Remédio de referência. Marca o nicho e liga a bandeira `remedio_controlado` quando o anúncio vende o remédio sem receita ou uma "versão natural" dele. |
| **T** | 0,6 + conceito | Truque, mecanismo ou ângulo. Vira conceito nas visões Ângulos e "Lá fora × Brasil". |
| **P** | 1,0 + conceito | Nome de produto. **P\*** = nome visto em marketplace de afiliados; conferir antes de ativar como palavra de coleta. |
| **I** | 0,3 | Ingrediente. Soma pouco no nicho e alimenta o filtro Ingrediente. |
| **−** | negativo | Subtrai. Anula um termo M ou B; para anular um termo F são precisos dois negativos. |

Regras para o subagente N0:
- `*` no fim do termo = prefixo, igual ao `taxonomy.py` (`emagrec*` casa emagrecer, emagrecimento, emagrecedor).
- A comparação é sempre feita no texto normalizado: sem acento, minúsculo, e depois do normalizador anti-disfarce (seção 10). Grave o termo original em `display` e o normalizado em `term`.
- Termo de até 3 letras (ex.: `ed`, `bph`, `glp1`) só casa se o idioma do criativo for o do termo, ou se o termo aparecer em maiúsculas no texto original.
- Os subnichos em `código` são as chaves da árvore (seção 1). O termo herda o subnicho da linha onde está.
- Quando o mesmo termo aparece em dois nichos (ex.: "testosterona" em desempenho e em emagrecimento hormonal), grave as duas linhas. O classificador é multi-rótulo.
- Idiomas: `pt` cobre Brasil e Portugal (as diferenças de Portugal estão marcadas como pt-PT), `es` cobre México, Colômbia, Chile, Peru, Argentina e Espanha, `en` cobre EUA, Canadá, Reino Unido e Austrália. `it`, `fr` e `de` só têm a base dos nichos prioritários.

## 1. Árvore de nichos

| Grupo | Nicho (chave) | Subnichos | Categoria v4 equivalente |
|---|---|---|---|
| Masculino | `desempenho_masculino` ★ | `disfuncao_eretil`, `ejaculacao_precoce`, `libido_testosterona`, `aumento_peniano`, `fertilidade_masculina` | `desempenho_masculino` |
| Masculino | `prostata` ★ | `hpb_urinaria`, `prostata_geral` | `desempenho_masculino` |
| Masculino | `calvicie` ★ | `calvicie_masculina`, `queda_feminina`, `barba`, `transplante_protese`, `couro_cabeludo`, `cabelos_brancos` | `calvicie` |
| Masculino | `ginecomastia` | — | — |
| Peso e metabolismo | `emagrecimento` ★ | `glp1_canetas`, `truques_receitas`, `queimador_termogenico`, `apetite_compulsao`, `inchaco_retencao`, `gordura_localizada`, `lipedema`, `metabolismo_hormonal` | `emagrecimento` |
| Peso e metabolismo | `diabetes_glicemia` | `glicemia`, `resistencia_insulina` | `diabetes_glicemia` |
| Peso e metabolismo | `cardio` | `pressao`, `colesterol`, `circulacao_arterias` | — |
| Peso e metabolismo | `figado` | — | — |
| Íntimo e feminino | `saude_intima_feminina` | `libido_feminina`, `ressecamento`, `candidiase_odor`, `infeccao_urinaria`, `rejuvenescimento_intimo` | — |
| Íntimo e feminino | `menopausa` | — | — |
| Íntimo e feminino | `fertilidade_sop` | `fertilidade`, `sop`, `endometriose` | — |
| Íntimo e feminino | `incontinencia` | — | — |
| Íntimo e feminino | `produtos_eroticos` | `brinquedos`, `geis_lubrificantes` | — |
| Dor e corpo | `dor_articulacoes` | `joelho_artrose`, `coluna_ciatica`, `fibromialgia` | `saude_dor_articular` |
| Dor e corpo | `neuropatia` | — | `saude_dor_articular` |
| Dor e corpo | `varizes_circulacao` | — | — |
| Dor e corpo | `hemorroidas` | — | — |
| Dor e corpo | `unhas_fungos` | — | — |
| Dor e corpo | `pele` | `psoriase_dermatite`, `vitiligo`, `verrugas_acrocordons`, `manchas_melasma`, `acne`, `rosacea` | `beleza_skincare` |
| Dor e corpo | `intestino_digestao` | `intestino_preso`, `gastrite_refluxo`, `parasitas_limpeza`, `inchaco_gases` | — |
| Cabeça e sentidos | `visao` | — | `visao_audicao` |
| Cabeça e sentidos | `audicao_zumbido` | — | `visao_audicao` |
| Cabeça e sentidos | `memoria_cognicao` | — | — |
| Cabeça e sentidos | `sono_ansiedade` | `insonia`, `ansiedade_estresse` | `sono_ansiedade` |
| Cabeça e sentidos | `ronco_apneia` | — | — |
| Cabeça e sentidos | `dentes_halito` | `gengiva`, `halito`, `clareamento` | — |
| Cabeça e sentidos | `vicios` | `cigarro`, `alcool` | — |

★ = nicho prioritário (aba própria na tela, piso de coleta diário em todos os países e dicionário também em it, fr e de).

---

## 2. Desempenho masculino (`desempenho_masculino`)

### pt
- `disfuncao_eretil`
  - F: disfunção erétil, disfunção eréctil (pt-PT), impotência sexual, impotência masculina, impoten*, brochar, broxar, brochada, broxada, brochou, ereção fraca, ereções fracas, perder a ereção, perde a ereção, não sobe mais, ficar mole na hora, falhar na hora h, ereção firme, ereções firmes, ereção de aço, ereção de pedra.
  - M: na hora h, falhar na cama, falha na cama, vergonha na cama, voltar a ser homem, fogo de volta, potência sexual, vigor sexual, desempenho sexual, desempenho na cama, rendimento na cama, estimulante sexual, estimulante masculino, ficar duro, duro por horas, homem de verdade, virilidade, viril.
  - T: azulzinho, pílula azul, sal azul, truque do sal azul, truque do sal, receita do sal azul, óxido nítrico, fluxo sanguíneo, ereção matinal, shilajit.
  - R: viagra, sildenafila, sildenafil, tadalafila, tadalafil, tadala, cialis, vardenafila, levitra, lodenafila, helleva, pramil.
- `ejaculacao_precoce`
  - F: ejaculação precoce, ejacular rápido, gozar rápido, terminar rápido, durar mais na cama, durar mais tempo na cama, controle da ejaculação.
  - M: durar mais, aguentar mais, segurar mais, spray retardante, retardante, gel retardante.
  - R: dapoxetina, priligy.
- `libido_testosterona`
  - F: testosterona baixa, baixa testosterona, aumentar testosterona, reposição de testosterona, libido masculina, falta de libido, falta de desejo, perda de libido.
  - M: testosterona, libido, vigor masculino, energia masculina, apetite sexual, desejo sexual, andropausa, TRT, testo.
  - I: tribulus, tribulus terrestris, maca peruana, maca, ginseng, catuaba, marapuama, tongkat ali, feno-grego, ashwagandha, zinco, boro, L-arginina, arginina, citrulina, L-citrulina, beterraba, pinus, picnogenol, ioimbina.
- `aumento_peniano`
  - F: aumento peniano, aumentar o pênis, pênis maior, aumento do pênis, alongamento peniano, extensor peniano, bomba peniana, centímetros a mais.
  - M: tamanho do pênis, pênis, membro, grossura, centímetros, jelqing.
  - T: técnica de jelqing, exercício peniano.
- `fertilidade_masculina`
  - F: fertilidade masculina, espermograma, contagem de espermatozoides, espermatozoides, infertilidade masculina.
- Negativos (todo o nicho): motor, carro, moto, bateria, celular, notebook, computador, placa de vídeo, processador, internet, wi-fi, chuveiro, colchão, câmbio, potência do som, caixa de som, amplificador, bomba d'água, bomba de água, bomba submersa, academia de cães, pneu, impressora, ar-condicionado, ventilador.

### es
- `disfuncao_eretil`
  - F: disfunción eréctil, impotencia sexual, impotencia masculina, no se me para, no se le para, erección débil, erecciones débiles, perder la erección, erecciones firmes, erección firme.
  - M: falla en la cama, fallar en la cama, rendimiento sexual, potencia sexual, potencia masculina, vigor sexual, virilidad, estimulante sexual, potenciador masculino, volver a ser hombre, desempeño sexual.
  - T: pastilla azul, truco de la sal azul, sal azul, óxido nítrico, flujo sanguíneo, shilajit.
  - R: viagra, sildenafil, sildenafilo, tadalafil, tadalafilo, cialis, vardenafil.
- `ejaculacao_precoce`
  - F: eyaculación precoz, eyacular rápido, terminar rápido, venirse rápido, durar más en la cama, durar más.
  - M: aguante, aguantar más, retardante, spray retardante.
- `libido_testosterona`
  - F: testosterona baja, baja testosterona, aumentar la testosterona, falta de deseo sexual, libido baja.
  - M: testosterona, libido, deseo sexual, andropausia, energía masculina.
  - I: maca, maca peruana, ginseng, tongkat ali, tribulus, fenogreco, ashwagandha, zinc, L-arginina, citrulina.
- `aumento_peniano`
  - F: agrandar el pene, agrandamiento de pene, alargamiento de pene, alargar el pene, pene más grande, extensor de pene, bomba de vacío para pene.
  - M: tamaño del pene, pene, miembro, grosor, centímetros.
- Negativos: motor, auto, coche, batería, celular, computadora, internet, regadera, colchón, bomba de agua, miembro del equipo, miembros de la familia, socio miembro.

### en
- `disfuncao_eretil`
  - F: erectile dysfunction, impotence, can't get hard, cant get hard, can't stay hard, harder erections, rock hard erections, rock-hard erections, weak erections, erection problems, ED pills, ED treatment, ED meds.
  - M: ED (só com idioma en), bedroom performance, perform in bed, satisfy her, male enhancement, male vitality, stamina in bed, rock hard, stay hard, morning wood, sexual performance, manhood.
  - T: blue salt trick, salt trick for men, blue salt, little blue pill, blue pill, nitric oxide, blood flow, shilajit, pineapple juice trick, morning ritual for men.
  - R: viagra, sildenafil, tadalafil, cialis, vardenafil, levitra.
  - P (telemedicina, também marcam funil `telemedicina`): hims, forhims, bluechew, roman, ro.co, numan, manual.
  - P\*: Red Boost, Alpha Tonic, EndoPeak, Primal Grow Pro, Boostaro, Erectin, Tupi Tea, Spartamax, Vigrx.
- `ejaculacao_precoce`
  - F: premature ejaculation, finish too fast, finish too early, last longer in bed, last longer.
  - M: delay spray, climax control, desensitizing spray.
- `libido_testosterona`
  - F: low testosterone, low T, boost testosterone, testosterone booster, TRT clinic, testosterone replacement, low libido, low sex drive.
  - M: testosterone, libido, sex drive, male hormone, andropause, TRT.
  - I: tongkat ali, horny goat weed, maca root, ginseng, fenugreek, tribulus, ashwagandha, boron, zinc, L-arginine, L-citrulline, beet root, pine bark, pycnogenol, yohimbine.
- `aumento_peniano`
  - F: penis enlargement, enlarge your penis, bigger penis, penis extender, penis pump, male enlargement, size gains, girth gains.
  - M: inches bigger, extra inches, girth, size, penis, jelqing.
- `fertilidade_masculina`
  - F: male fertility, sperm count, low sperm count, sperm motility.
- Negativos: engine, car, truck, battery, phone, laptop, internet, wifi, mattress, water pump, Ed Sheeran, driver ed, special ed, ed tech, edtech.

### it / fr / de (base)
- it — F: disfunzione erettile, impotenza, eiaculazione precoce, erezione debole, erezioni più forti; M: prestazioni sessuali, potenza sessuale, durare di più, testosterone, libido; R: viagra, sildenafil, tadalafil, cialis.
- fr — F: dysfonction érectile, troubles de l'érection, impuissance, éjaculation précoce, érection faible; M: performance sexuelle, durer plus longtemps, testostérone, libido, vigueur; R: viagra, sildénafil, tadalafil, cialis.
- de — F: erektile dysfunktion, erektionsstörung\*, impotenz, vorzeitiger samenerguss, potenzprobleme, potenzmittel; M: potenz, standfestigkeit, länger durchhalten, testosteron, libido, manneskraft; R: viagra, sildenafil, tadalafil, cialis.

---

## 3. Próstata (`prostata`)

- pt
  - `hpb_urinaria` — F: próstata aumentada, próstata inchada, hiperplasia prostática, hiperplasia benigna, HPB, levantar à noite para urinar, levantar de madrugada para urinar, urinar várias vezes à noite, jato fraco, jato urinário fraco, noctúria, dificuldade para urinar, urina presa, esvaziar a bexiga. M: vontade de urinar, xixi à noite, urinar toda hora.
  - `prostata_geral` — F: próstata, prostatite, saúde da próstata, PSA alto, exame de próstata, câncer de próstata. M: urologista, PSA.
  - I: saw palmetto, sabal, licopeno, semente de abóbora, pygeum, beta-sitosterol, urtiga.
- es — F: próstata, próstata inflamada, próstata agrandada, prostatitis, hiperplasia prostática, levantarse a orinar, orinar de noche, orinar muchas veces, chorro débil, chorro de orina débil, dificultad para orinar, PSA alto. I: saw palmetto, palma enana, licopeno.
- en — F: prostate, enlarged prostate, BPH, prostate health, frequent urination, nighttime urination, nighttime bathroom trips, weak urine stream, weak stream, prostatitis, high PSA. M: bathroom trips at night, bladder emptying. I: saw palmetto, lycopene, pygeum, beta-sitosterol, pumpkin seed. P\*: Prostadine, ProstaVive, Fluxactive, ProstaStream, Prosta Peak, Prostagenix, Super Beta Prostate.
- it — F: prostata, prostata ingrossata, ipertrofia prostatica, urinare di notte. fr — F: prostate, hypertrophie de la prostate, uriner la nuit, envies fréquentes d'uriner. de — F: prostata, prostatavergrößerung, vergrößerte prostata, nächtlicher harndrang, häufiger harndrang.
- Negativos: exame admissional (B), laboratório de análises clínicas (quando a página é de serviço local de exame, conta como `servico_local`, não como oferta).

---

## 4. Calvície (`calvicie`)

### pt
- `calvicie_masculina`
  - F: calvície, queda de cabelo, cabelo caindo, queda capilar, alopecia, alopecia androgenética, alopecia areata, entradas no cabelo, falhas no cabelo, cabelo ralo, afinamento do cabelo, fios finos, careca\*, calvo, ficar careca, coroa rala, couro cabeludo aparecendo, crescer cabelo, nascer cabelo, fazer o cabelo crescer, fios novos, recuperar o cabelo.
  - M: entradas, coroa, falhas, tônico capilar, loção capilar, tratamento capilar, crescimento capilar, fortalecer os fios, cabelo fraco.
  - T: bloqueador de DHT, bloquear o DHT, DHT, óleo de alecrim, alecrim para cabelo, minoxidil oral, microagulhamento, dermaroller, derma roller, laser capilar, boné laser, capacete laser, luz vermelha, LED capilar, exossomos, PRP capilar, mesoterapia capilar, cafeína para cabelo.
  - R: minoxidil, finasterida, dutasterida, propecia, avodart, espironolactona.
  - I: biotina, saw palmetto, cafeína, queratina, pantenol, cisteína, zinco, ferro, vitamina D, colágeno, cebola (suco), babosa, jaborandi, pimenta (tônico).
- `queda_feminina`
  - F: queda de cabelo feminina, queda de cabelo pós-parto, cabelo caindo muito, eflúvio telógeno, cabelo fino feminino, alopecia feminina, couro cabeludo aparecendo na risca.
- `barba`
  - F: barba falhada, barba rala, falhas na barba, crescer barba, barba cheia, minoxidil na barba, preencher a barba.
  - M: barba, bigode, cavanhaque.
- `transplante_protese`
  - F: transplante capilar, implante capilar, técnica FUE, FUE, prótese capilar, protese capilar, sistema capilar, micropigmentação capilar, transplante na Turquia.
  - M: Turquia (só junto de cabelo/capilar), clínica capilar.
- `couro_cabeludo`
  - F: caspa, dermatite seborreica, seborreia, coceira no couro cabeludo, couro cabeludo oleoso, descamação no couro cabeludo.
- `cabelos_brancos`
  - F: cabelos brancos, cabelo branco, fios brancos, grisalho, escurecer os fios sem tinta.
- Negativos: barbearia, corte degradê, degradê, salão de beleza, escova progressiva, progressiva, alisamento, chapinha, secador, babyliss, mega hair, apliques (só sem "calvície/prótese"), depilação, depilação a laser, queda de pelos (pet), cachorro, cão, gato, pet, tosa, peruca de fantasia, fantasia.

### es
- F: caída del cabello, caída de cabello, se me cae el pelo, calvicie, alopecia, alopecia androgenética, alopecia areata, entradas, coronilla, cabello ralo, cabello débil, pelo ralo, quedarse calvo, calvo, pelón, crecer el cabello, crecimiento del cabello, recuperar el cabello, injerto capilar, trasplante capilar, prótesis capilar, barba rala, barba con huecos, crecer la barba.
- M: tónico capilar, loción capilar, tratamiento capilar, fortalecer el cabello.
- T: bloqueador de DHT, DHT, aceite de romero, romero para el cabello, minoxidil oral, microagujas, dermaroller, gorra láser, láser capilar, luz roja, exosomas, PRP capilar.
- R: minoxidil, finasteride, finasterida, dutasterida.
- I: biotina, saw palmetto, cafeína, queratina, cebolla, sábila.
- Negativos: barbería, corte de pelo, peluquería, alisado, plancha de pelo, depilación, mascota, perro, gato.

### en
- F: hair loss, thinning hair, receding hairline, bald spot, balding, going bald, male pattern baldness, female hair loss, female pattern hair loss, regrow hair, hair regrowth, grow hair back, alopecia, androgenetic alopecia, alopecia areata, hair shedding, postpartum hair loss, telogen effluvium, hair transplant, FUE hair transplant, Turkey hair transplant, hair system, hair replacement, scalp micropigmentation, patchy beard, beard growth, grow a fuller beard.
- M: hairline, crown, scalp, hair growth, thicker hair, fuller hair.
- T: DHT blocker, block DHT, DHT, rosemary oil, rosemary oil for hair, oral minoxidil, microneedling, derma roller, dermaroller, laser cap, laser helmet, red light therapy, LLLT, exosomes, PRP hair, caffeine shampoo, rice water.
- R: minoxidil, rogaine, finasteride, propecia, dutasteride, spironolactone.
- P (telemedicina): hims, hers, keeps, numan, manual, ro.co.
- P\*: Folifort, Follicle RX, Hair Fortin, Nutrafol, Viviscal, iRestore, Capillus, Kiierr.
- I: biotin, saw palmetto, pumpkin seed oil, ketoconazole (R se oral), keratin, collagen, marine collagen.
- Negativos: barber, haircut, hair salon, hair straightener, flat iron, hair dryer, wig costume, laser hair removal, hair removal, dog, cat, pet shedding.

### it / fr / de (base)
- it — F: caduta dei capelli, calvizie, alopecia, stempiatura, diradamento, ricrescita capelli, trapianto capelli; T: bloccante DHT, olio di rosmarino; R: minoxidil, finasteride.
- fr — F: chute de cheveux, calvitie, alopécie, golfes, cheveux clairsemés, repousse des cheveux, greffe de cheveux; T: bloqueur de DHT, huile de romarin; R: minoxidil, finastéride.
- de — F: haarausfall, glatze, geheimratsecken, lichtes haar, haarwachstum, haartransplantation, kreisrunder haarausfall; T: dht-blocker, rosmarinöl; R: minoxidil, finasterid.

---

## 5. Emagrecimento (`emagrecimento`)

### pt
- `glp1_canetas`
  - F: caneta emagrecedora, canetas emagrecedoras, caneta para emagrecer, mounjaro natural, ozempic natural, ozempic caseiro, mounjaro caseiro, mounjaro de pobre, ozempic de pobre, GLP-1 natural, GLP1 natural, efeito ozempic, efeito mounjaro, alternativa ao ozempic, substituto do ozempic.
  - T: GLP-1, GLP1, hormônio da saciedade, ozempic da natureza, berberina ozempic, psyllium ozempic, gotas GLP-1, adesivo GLP-1.
  - R: ozempic, wegovy, mounjaro, zepbound, saxenda, victoza, rybelsus, semaglutida, tirzepatida, liraglutida, retatrutida, sibutramina, orlistate, xenical, topiramato, bupropiona com naltrexona, contrave.
- `truques_receitas`
  - F: receita para emagrecer, receita que emagrece, truque para emagrecer, chá para emagrecer, chá que seca a barriga, chá seca barriga, gelatina mounjaro, gelatina que emagrece, receita da gelatina, truque do sal rosa, sal rosa para emagrecer, água com sal rosa.
  - T: sal rosa, gelatina, truque da gelatina, truque do café, café emagrecedor, café com limão, água com limão em jejum, vinagre de maçã em jejum, truque do arroz, mistura antes de dormir, colher antes de dormir, ritual matinal, receita japonesa, segredo japonês, chá japonês, chá de hibisco, chá de canela, banana com canela, ovo cozido (dieta do ovo), dieta do ovo, jejum intermitente, protocolo, desafio de 21 dias, desafio de 30 dias.
- `queimador_termogenico`
  - F: queimador de gordura, queimar gordura, termogênico, termogênicos, acelerar o metabolismo, metabolismo acelerado, metabolismo lento.
  - M: queima de gordura, derreter gordura, derrete a gordura, fat burner.
  - I: cafeína, chá verde, cafeína anidra, L-carnitina, pimenta caiena, capsaicina, gengibre, cromo, picolinato de cromo.
- `apetite_compulsao`
  - F: inibidor de apetite, tirar a fome, sem fome, fome emocional, compulsão alimentar, compulsão por doce, vontade de doce, ansiedade por comida, beliscar o dia todo.
  - M: saciedade, controlar a fome, controle do apetite.
  - I: psyllium, glucomanano, quitosana, faseolamina, fibras, goma guar, berberina.
- `inchaco_retencao`
  - F: desinchar, inchaço, retenção de líquido, retenção de líquidos, diurético natural, eliminar líquido.
  - M: inchada, inchado, barriga inchada (também intestino), pernas inchadas.
  - I: cavalinha, chá verde, hibisco, dente-de-leão.
- `gordura_localizada`
  - F: secar barriga, secar a barriga, seca barriga, barriga chapada, barriga negativa, barriga lisa, gordura abdominal, gordura na barriga, gordura localizada, pochete, papada, culote, pneuzinhos, flancos, lipo sem cirurgia, lipo natural, lipoaspiração natural.
  - M: barriga, barriguinha, cintura fina, medidas, perder medidas, cinta modeladora (B), cinta.
- `lipedema`
  - F: lipedema, lipoedema, gordura nas pernas que não sai.
- `metabolismo_hormonal`
  - F: barriga de cortisol, cortisol alto (com barriga/peso), barriga da menopausa, engordar na menopausa, hipotireoidismo e peso, tireoide lenta, resistência à insulina e barriga.
  - T: cortisol, coquetel de cortisol, metabolismo travado, metabolismo bloqueado.
- Geral do nicho
  - F: emagrecer, emagrecimento, emagrec\*, perder peso, perder quilos, eliminar quilos, quilos a menos, kg a menos, kg em, perdi \_ kg, obesidade, sobrepeso, efeito sanfona, reeducação alimentar.
  - M: dieta, quilos, kg, balança, IMC, magra, magro, corpo dos sonhos, caber na roupa.
  - B: detox, low carb, shake, cardápio, plano alimentar.
- Negativos: ração, ração light, cachorro, gato, pet, carro, seca roupa, secadora, secador, cinta de carga, academia de ginástica para pets, receita de bolo (só anula receita/gelatina), gestante, grávida, bebê (anula "barriga").

### es
- F: bajar de peso, perder peso, adelgazar, adelgazamiento, quemar grasa, quemagrasa, quemador de grasa, grasa abdominal, grasa del abdomen, panza, pancita, barriga plana, abdomen plano, vientre plano, rollitos, llantitas, lonjas, reducir medidas, reductor, reductora, obesidad, sobrepeso, efecto rebote, ozempic natural, mounjaro natural, ozempic casero, mounjaro casero, pluma para bajar de peso, inyección para bajar de peso, truco de la sal rosa, sal rosa para adelgazar, gelatina para bajar de peso, gelatina reductora, té para bajar de peso, té adelgazante, gotas para adelgazar, cápsulas para adelgazar, inhibidor del apetito, quitar el hambre, ansiedad por comer, antojos de dulce, deshinchar, retención de líquidos, lipedema, papada.
- M: dieta, kilos, kilos menos, metabolismo lento, acelerar el metabolismo, saciedad, faja, cintura, panza de cortisol.
- T: GLP-1, sal rosa, gelatina, truco del café, café para adelgazar, vinagre de manzana, ayuno intermitente, receta japonesa, té japonés, berberina, cortisol.
- R: ozempic, wegovy, mounjaro, saxenda, semaglutida, tirzepatida, liraglutida, sibutramina, orlistat, fentermina.
- I: chía, psyllium, glucomanano, garcinia, té verde, cafeína, L-carnitina, cromo, moringa, espirulina.
- Negativos: alimento para perro, croquetas, mascota, auto, secadora, embarazada, embarazo (anula "panza").

### en
- F: weight loss, lose weight, losing weight, belly fat, stubborn fat, burn fat, fat burner, fat burning, flat belly, flat stomach, lose belly fat, drop pounds, pounds lost, lbs lost, obesity, overweight, metabolism booster, slow metabolism, appetite suppressant, curb cravings, sugar cravings, emotional eating, water retention, bloating (também intestino), lipedema, lipoedema, double chin, love handles, muffin top.
- F (GLP-1): natural GLP-1, GLP-1 alternative, natural Ozempic, Ozempic alternative, nature's Ozempic, natural Mounjaro, Brazilian Mounjaro, poor man's Ozempic, compounded semaglutide, compounded tirzepatide, GLP-1 patch, GLP-1 drops, weight loss injection, weight loss shot, medical weight loss.
- T: GLP-1, pink salt trick, pink salt recipe, salt trick, gelatin trick, gelatin recipe, coffee loophole, coffee trick, ice hack, ice water hack, purple peel exploit, rice method, japanese rice method, lemon balm trick, morning ritual, 7-second ritual, cortisol belly, cortisol cocktail, berberine, apple cider vinegar, okinawa, tibetan, himalayan secret.
- R: ozempic, wegovy, mounjaro, zepbound, saxenda, rybelsus, semaglutide, tirzepatide, liraglutide, retatrutide, phentermine, orlistat, contrave, qsymia.
- P (telemedicina, também funil `telemedicina`): hims, hers, ro.co, noom, found, calibrate, henry meds, lillydirect, numan, manual.
- P\*: Mitolyn, Java Burn, Puravive, Ikaria Lean Belly Juice, Exipure, LeanBiome, Liv Pure, Alpilean, Okinawa Flat Belly Tonic, Lipozem, SlimJaro, BurnJaro, Sumatra Slim Belly Tonic, Lean Bliss, Prima, Kelly Clarkson keto gummies (golpe de endosso: também `celebridade`).
- I: berberine, green tea extract, caffeine, chromium, glucomannan, psyllium, garcinia cambogia, apple cider vinegar, L-carnitine, cayenne, ginger, inositol, akkermansia.
- Negativos: dog food, pet, car, dryer, pregnancy, pregnant (anula "belly").

### it / fr / de (base)
- it — F: dimagrire, perdere peso, grasso addominale, pancia piatta, bruciagrassi, ozempic naturale, mounjaro naturale; T: trucco del sale rosa, sale rosa, GLP-1; R: ozempic, wegovy, mounjaro, semaglutide.
- fr — F: maigrir, perdre du poids, perte de poids, graisse abdominale, ventre plat, brûleur de graisse, ozempic naturel, mounjaro naturel; T: astuce du sel rose, sel rose, GLP-1; R: ozempic, wegovy, mounjaro, sémaglutide.
- de — F: abnehmen, gewicht verlieren, bauchfett, flacher bauch, fettverbrenner, abnehmspritze, natürliches ozempic; T: pink salt trick, rosa salz, GLP-1; R: ozempic, wegovy, mounjaro, semaglutid.

---

## 6. Outros nichos sensíveis

Cada linha: **pt** · **es** · **en**. Peso F salvo indicação. Ingredientes (I) e produtos (P\*) no fim da linha.

### Masculino
- `ginecomastia` — **pt:** ginecomastia, peito de homem, mama masculina, peitinho masculino, gordura no peito, colete compressor (M) · **es:** ginecomastia, pechos masculinos, senos en hombres · **en:** gynecomastia, man boobs, moobs, chest fat, compression vest (M).

### Peso e metabolismo
- `diabetes_glicemia`
  - `glicemia` — **pt:** diabetes, diabético, diabética, glicose alta, glicemia alta, açúcar no sangue, glicada, hemoglobina glicada, pré-diabetes, controlar a glicose, baixar a glicose · **es:** diabetes, diabético, azúcar en la sangre, glucosa alta, prediabetes, bajar el azúcar · **en:** blood sugar, type 2 diabetes, diabetic, prediabetes, A1C, high glucose, lower blood sugar. R: metformina, metformin, insulina, insulin (M). I: canela, pata de vaca, berberina, cromo, jambolão, cinnamon, bitter melon, gymnema. P\*: GlucoTrust, Sugar Defender, GlucoBerry, Gluco6, GlucoFort.
  - `resistencia_insulina` — **pt:** resistência à insulina, resistência insulínica · **es:** resistencia a la insulina · **en:** insulin resistance.
- `cardio`
  - `pressao` — **pt:** pressão alta, hipertensão, hipertenso, baixar a pressão · **es:** presión alta, hipertensión, presión arterial alta · **en:** high blood pressure, hypertension, lower blood pressure.
  - `colesterol` — **pt:** colesterol alto, triglicerídeos, triglicérides, LDL alto, baixar o colesterol · **es:** colesterol alto, triglicéridos · **en:** high cholesterol, LDL, triglycerides.
  - `circulacao_arterias` — **pt:** artérias entupidas, entupimento das artérias, placas nas artérias, má circulação (também varizes), risco de infarto · **es:** arterias tapadas, mala circulación, infarto · **en:** clogged arteries, arterial plaque, poor circulation, heart attack risk. I: ômega 3, alho, coenzima Q10, omega-3, CoQ10, nattokinase.
- `figado` — **pt:** fígado gordo, gordura no fígado, esteatose, esteatose hepática, limpeza do fígado, detox do fígado · **es:** hígado graso, limpiar el hígado, esteatosis · **en:** fatty liver, liver detox, liver cleanse, NAFLD. I: cardo mariano, silimarina, milk thistle.

### Íntimo e feminino
- `saude_intima_feminina`
  - `libido_feminina` — **pt:** libido feminina, falta de desejo, desejo sexual feminino, sem vontade de transar, excitação feminina, orgasmo, dificuldade de chegar ao orgasmo, gel excitante (M) · **es:** libido femenina, falta de deseo, deseo sexual femenino, orgasmo · **en:** female libido, low libido women, women's sex drive, female arousal, orgasm.
  - `ressecamento` — **pt:** ressecamento vaginal, secura vaginal, lubrificação, dor na relação · **es:** sequedad vaginal, resequedad vaginal, dolor en las relaciones · **en:** vaginal dryness, painful sex.
  - `candidiase_odor` — **pt:** candidíase, candidiase de repetição, corrimento, odor íntimo, cheiro íntimo, mau cheiro íntimo, pH íntimo, vaginose · **es:** candidiasis, flujo vaginal, mal olor íntimo, olor vaginal, vaginosis · **en:** yeast infection, BV, bacterial vaginosis, vaginal odor, feminine odor, pH balance. I: probiótico íntimo, boric acid (R se for supositório).
  - `infeccao_urinaria` — **pt:** infecção urinária, cistite, ardência ao urinar · **es:** infección urinaria, cistitis · **en:** UTI, urinary tract infection. I: cranberry, D-manose, D-mannose.
  - `rejuvenescimento_intimo` — **pt:** flacidez vaginal, rejuvenescimento íntimo, aperto vaginal, pompoarismo (T) · **es:** flacidez vaginal, rejuvenecimiento íntimo · **en:** vaginal tightening, vaginal rejuvenation, kegel balls (T).
- `menopausa` — **pt:** menopausa, climatério, pré-menopausa, perimenopausa, fogachos, calorões, ondas de calor, suor noturno, reposição hormonal · **es:** menopausia, climaterio, bochornos, sofocos, sudores nocturnos, calores · **en:** menopause, perimenopause, hot flashes, night sweats, HRT, menopause belly. I: amora, isoflavona, black cohosh, cimicífuga, prímula.
- `fertilidade_sop`
  - `fertilidade` — **pt:** engravidar, dificuldade para engravidar, tentantes, ovulação, fertilidade feminina · **es:** quedar embarazada, fertilidad, ovulación · **en:** get pregnant, trying to conceive, TTC, fertility, ovulation.
  - `sop` — **pt:** SOP, ovário policístico, síndrome dos ovários policísticos · **es:** ovario poliquístico, SOP · **en:** PCOS, polycystic ovary. I: inositol, mio-inositol, myo-inositol.
  - `endometriose` — **pt:** endometriose · **es:** endometriosis · **en:** endometriosis.
- `incontinencia` — **pt:** incontinência urinária, escape de urina, escape de xixi, perder xixi, bexiga hiperativa, bexiga solta, assoalho pélvico · **es:** incontinencia urinaria, pérdidas de orina, vejiga hiperactiva, suelo pélvico · **en:** incontinence, bladder leaks, overactive bladder, pelvic floor, leaking when sneezing. B: fralda geriátrica, absorvente.
- `produtos_eroticos`
  - `brinquedos` — **pt:** vibrador, sugador, sugador de clitóris, estimulador clitoriano, masturbador masculino, anel peniano, sex shop, produtos eróticos, brinquedo erótico · **es:** vibrador, succionador, juguete sexual, juguetes sexuales, sex shop · **en:** vibrator, clitoral suction, rose toy, sex toy, adult toy, masturbator, cock ring.
  - `geis_lubrificantes` — **pt:** gel lubrificante, lubrificante íntimo, gel excitante, gel esquenta, óleo de massagem sensual · **es:** lubricante íntimo, gel excitante · **en:** lube, personal lubricant, arousal gel.
  - Negativos: vibrador de concreto, vibrador para concreto, lubrificante automotivo, óleo de motor, massageador muscular (M), WD-40.

### Dor e corpo
- `dor_articulacoes`
  - `joelho_artrose` — **pt:** dor no joelho, dor nas articulações, artrose, artrite, desgaste da cartilagem, cartilagem, condromalácia, joelho estalando · **es:** dolor de rodilla, dolor articular, artrosis, artritis, desgaste de cartílago · **en:** joint pain, knee pain, arthritis, osteoarthritis, cartilage, stiff joints.
  - `coluna_ciatica` — **pt:** dor na coluna, dor nas costas, hérnia de disco, dor ciática, nervo ciático, bico de papagaio, lombar · **es:** dolor de espalda, hernia de disco, ciática, nervio ciático, lumbalgia · **en:** back pain, sciatica, herniated disc, lower back pain.
  - `fibromialgia` — **pt:** fibromialgia, dor crônica, dor no corpo todo · **es:** fibromialgia, dolor crónico · **en:** fibromyalgia, chronic pain.
  - I: colágeno tipo 2, UC-II, condroitina, glucosamina, cúrcuma, açafrão, MSM, ômega 3, collagen type II, glucosamine, chondroitin, turmeric, boswellia. P\*: Arctic Blast, Joint Genesis, Flexotone.
- `neuropatia` — **pt:** neuropatia, neuropatia periférica, formigamento, formigamento nos pés, dormência nos pés, pés queimando, queimação nos pés, dor nos nervos · **es:** neuropatía, hormigueo, adormecimiento de pies, ardor en los pies, dolor de nervios · **en:** neuropathy, nerve pain, tingling, numbness, burning feet, pins and needles. I: ácido alfa-lipoico, benfotiamina, alpha lipoic acid. P\*: Nervive, Nerve Fresh, Nervala.
- `varizes_circulacao` — **pt:** varizes, vasinhos, microvarizes, pernas pesadas, pernas cansadas, má circulação nas pernas, inchaço nas pernas · **es:** várices, varices, arañitas vasculares, piernas cansadas, piernas pesadas · **en:** varicose veins, spider veins, heavy legs, poor circulation in legs. I: castanha-da-índia, diosmina, hesperidina, horse chestnut. B: meia de compressão.
- `hemorroidas` — **pt:** hemorroida\*, fissura anal, coceira anal · **es:** hemorroides, almorranas, fisura anal · **en:** hemorrhoids, piles, anal fissure.
- `unhas_fungos` — **pt:** micose, micose de unha, fungo na unha, fungos nas unhas, onicomicose, unha amarela, unha grossa, frieira, pé de atleta, chulé, mau cheiro nos pés · **es:** hongos en las uñas, onicomicosis, uñas amarillas, pie de atleta, mal olor de pies · **en:** toenail fungus, nail fungus, onychomycosis, athlete's foot, smelly feet, yellow toenails. P\*: Kerassentials, Keravita Pro, Metanail.
- `pele`
  - `psoriase_dermatite` — **pt:** psoríase, dermatite, dermatite atópica, eczema · **es:** psoriasis, dermatitis, eccema · **en:** psoriasis, eczema, atopic dermatitis.
  - `vitiligo` — **pt/es:** vitiligo, vitíligo · **en:** vitiligo.
  - `verrugas_acrocordons` — **pt:** verruga\*, acrocórdon, acrocordon, pinta no pescoço, pintinhas na pele, sinais na pele · **es:** verrugas, acrocordones, lunares · **en:** skin tags, warts, moles, skin tag remover. M: removedor de verruga, caneta removedora.
  - `manchas_melasma` — **pt:** melasma, manchas na pele, manchas escuras, mancha de sol, clareador de manchas · **es:** melasma, manchas en la piel, manchas oscuras · **en:** melasma, dark spots, hyperpigmentation, age spots.
  - `acne` — **pt:** acne, espinhas, cravos · **es:** acné, granos, espinillas · **en:** acne, pimples, breakouts.
  - `rosacea` — **pt/es:** rosácea · **en:** rosacea.
  - Negativos (todo `pele`): maquiagem, base líquida, batom (anulam só termos M/B; `pele` sem doença fica na categoria v4 `beleza_skincare`, fora da área sensível).
- `intestino_digestao`
  - `intestino_preso` — **pt:** intestino preso, prisão de ventre, constipação, intestino travado · **es:** estreñimiento, colon irritable · **en:** constipation, IBS, irritable bowel.
  - `gastrite_refluxo` — **pt:** gastrite, refluxo, azia, queimação no estômago, H. pylori, helicobacter · **es:** gastritis, reflujo, acidez estomacal · **en:** acid reflux, heartburn, GERD, H. pylori.
  - `parasitas_limpeza` — **pt:** parasitas, vermes, lombriga, limpeza de parasitas, limpeza intestinal, desparasitar · **es:** parásitos, desparasitar, limpieza de colon, lombrices · **en:** parasite cleanse, parasites, worms, colon cleanse, gut cleanse, candida overgrowth. T: parasite cleanse, limpeza de parasitas.
  - `inchaco_gases` — **pt:** gases, barriga estufada, estufamento, inchaço abdominal, intestino inflamado, flora intestinal · **es:** gases, inflamación abdominal, distensión abdominal · **en:** bloating, gas, gut health, leaky gut. I: probiótico, probiotic, psyllium, kefir, L-glutamina.

### Cabeça e sentidos
- `visao` — **pt:** visão embaçada, vista cansada, vista embaçada, catarata, glaucoma, degeneração macular, enxergar sem óculos, presbiopia, perda de visão · **es:** vista cansada, visión borrosa, cataratas, glaucoma, degeneración macular · **en:** blurry vision, vision loss, cataracts, macular degeneration, eyesight, 20/20 vision. I: luteína, zeaxantina, lutein, zeaxanthin. P\*: Sight Care, Ocuprime, Vision 20.
- `audicao_zumbido` — **pt:** zumbido no ouvido, zumbido, chiado no ouvido, apito no ouvido, perda auditiva, surdez, labirintite (M) · **es:** zumbido en los oídos, tinnitus, pitido en el oído, pérdida auditiva · **en:** tinnitus, ringing in ears, ear ringing, hearing loss. B: aparelho auditivo, hearing aid. P\*: Quietum Plus, Cortexi, Sonovive, Silencil, Zeneara.
- `memoria_cognicao` — **pt:** perda de memória, memória fraca, esquecimento, névoa mental, Alzheimer, demência, falta de foco · **es:** pérdida de memoria, olvidos, niebla mental, alzheimer, demencia · **en:** memory loss, brain fog, dementia, Alzheimer's, cognitive decline, nootropic. I: ginkgo biloba, bacopa, juba de leão, lion's mane, fosfatidilserina. P\*: Neurotonix, Synaptigen, Pineal Guardian.
- `sono_ansiedade`
  - `insonia` — **pt:** insônia, não consigo dormir, dormir melhor, sono profundo, acordar cansado · **es:** insomnio, no puedo dormir, dormir mejor · **en:** insomnia, can't sleep, sleep better, deep sleep. I: melatonina, melatonin, magnésio, magnesium glycinate, mulungu, passiflora, valeriana, camomila, L-teanina.
  - `ansiedade_estresse` — **pt:** ansiedade, crise de ansiedade, estresse, cortisol alto, nervosismo · **es:** ansiedad, estrés, ataques de pánico · **en:** anxiety, stress, panic attacks, high cortisol. I: ashwagandha, rhodiola.
- `ronco_apneia` — **pt:** ronco, roncar, ronca, apneia, apneia do sono, dilatador nasal, antirronco · **es:** ronquido, roncar, apnea del sueño, antirronquidos · **en:** snoring, sleep apnea, anti-snoring, mouth tape (T), chin strap.
- `dentes_halito`
  - `gengiva` — **pt:** gengivite, gengiva sangrando, gengiva retraída, periodontite, dente mole · **es:** gingivitis, encías sangrantes, periodontitis · **en:** gum disease, bleeding gums, receding gums, periodontitis.
  - `halito` — **pt:** mau hálito, halitose, bafo · **es:** mal aliento, halitosis · **en:** bad breath, halitosis.
  - `clareamento` — **pt:** clareamento dental, dentes amarelos, clarear os dentes · **es:** blanqueamiento dental, dientes amarillos · **en:** teeth whitening, yellow teeth.
  - P\*: ProDentim, Steel Bite Pro, Dentitox Pro, DentaVive.
- `vicios`
  - `cigarro` — **pt:** parar de fumar, largar o cigarro, vício em cigarro, largar o vape · **es:** dejar de fumar · **en:** quit smoking, stop smoking, quit vaping.
  - `alcool` — **pt:** parar de beber, vício em álcool, alcoolismo · **es:** dejar de beber, alcoholismo · **en:** stop drinking, alcohol cravings, alcoholism.

---

## 7. Dimensões que valem para todos os nichos

Estes termos não marcam nicho. Eles preenchem os filtros da tela (formato, gancho, oferta, público) e as bandeiras de risco.

### 7.1 Formato e mecanismo (`formats`)
| Chave | pt | es | en |
|---|---|---|---|
| `capsula` | cápsula, cápsulas, caps, comprimido, comprimidos, pílula, pote, potes | cápsula, cápsulas, pastilla, pastillas, frasco | capsule, capsules, pill, pills, tablet, bottle |
| `gotas` | gotas, gotinhas, sublingual, conta-gotas | gotas, gotero, sublingual | drops, liquid drops, sublingual, tincture |
| `gummy` | goma, gominha, gummy, gummies | gomitas, gomas | gummies, gummy |
| `cha` | chá, infusão, sachê de chá | té, infusión | tea, tonic, herbal tea |
| `po_sache` | pó, sachê, shake, solúvel | polvo, sobre, sobres, batido | powder, sachet, shake, drink mix |
| `spray` | spray, borrifador | spray, atomizador | spray, mist |
| `gel_creme` | gel, creme, pomada, loção | gel, crema, pomada, loción | gel, cream, ointment, lotion, balm |
| `oleo_serum` | óleo, sérum, tônico capilar | aceite, sérum, tónico | oil, serum, tonic |
| `adesivo` | adesivo, patch | parche | patch, patches |
| `shampoo` | shampoo, xampu | champú | shampoo |
| `caneta_injecao` | caneta, injeção, aplicação semanal | pluma, inyección | pen, injection, shot, weekly shot |
| `aparelho` | aparelho, bomba peniana, extensor, boné laser, capacete laser, dermaroller, massageador, dilatador | aparato, bomba de vacío, gorra láser, masajeador | device, pump, extender, laser cap, red light device, massager |
| `protocolo_programa` | protocolo, método, programa, ebook, e-book, guia, desafio, plano alimentar, receita em vídeo, aula | protocolo, método, programa, guía, reto, plan | protocol, program, guide, ebook, challenge, plan, recipe video |
| `telemedicina` | consulta online, médico online, receita online, receita digital, telemedicina | consulta en línea, médico en línea, receta en línea | online visit, telehealth, online prescription, prescribed online |
| `procedimento` | transplante, implante, procedimento, clínica, cirurgia | trasplante, injerto, clínica, cirugía | transplant, procedure, clinic, surgery |

### 7.2 Gancho (`hooks`)
| Chave | pt | es | en |
|---|---|---|---|
| `segredo_revelado` | segredo, truque, descoberta, o que ninguém conta, o que os médicos não contam, revelado, escondem de você | secreto, truco, descubrimiento, lo que no te cuentan | secret, trick, hack, loophole, discovery, what doctors won't tell, they don't want you to know |
| `mecanismo_unico` | a verdadeira causa, causa raiz, não é culpa sua, o real motivo, desbloqueia | la verdadera causa, causa raíz, no es tu culpa | the real cause, root cause, not your fault, unlocks |
| `receita_caseira` | receita, mistura, colher, antes de dormir, em jejum, caseiro, ingrediente da cozinha | receta, mezcla, cucharada, antes de dormir, en ayunas, casero | recipe, mix, teaspoon, before bed, on an empty stomach, kitchen ingredient |
| `autoridade_medica` | médico revela, urologista, dermatologista, endocrinologista, nutrólogo, especialista, Dr., Dra., doutor, cientistas | médico revela, urólogo, dermatólogo, especialista, doctor | doctor reveals, urologist, dermatologist, MD, scientists, researchers |
| `noticia` | urgente, notícia, reportagem, plantão, exclusivo, acaba de ser | urgente, noticia, reportaje, última hora | breaking, news, report, just announced |
| `celebridade` | ver lista 8.2 | ver lista 8.2 | ver lista 8.2 |
| `vergonha_relacionamento` | vergonha, ela vai te trocar, sua mulher, sua esposa, humilhação, constrangimento | vergüenza, tu mujer, tu esposa, humillación | embarrassing, your wife, your partner, she'll leave |
| `medo_risco` | antes que seja tarde, perigo, alerta, cuidado, pode ser grave | antes de que sea tarde, peligro, alerta | before it's too late, warning, danger |
| `idade` | depois dos 40, depois dos 50, acima de 60, 40+, 50+, 60+ | después de los 40, mayores de 50 | over 40, over 50, after 60, 50+ |
| `rapidez` | em 7 dias, em 30 dias, em minutos, resultado rápido, da noite para o dia | en 7 días, en minutos, resultados rápidos | in 7 days, in minutes, overnight, fast results |
| `natural` | 100% natural, natural, sem efeitos colaterais, sem remédio, sem cirurgia | 100% natural, sin efectos secundarios, sin cirugía | all-natural, no side effects, drug-free, no surgery |
| `prova_social` | mais de mil, milhares de homens, milhares de mulheres, depoimento, resultado real | miles de hombres, testimonio, resultados reales | thousands of men, real results, testimonials |
| `antes_depois` | antes e depois, antes x depois, resultado em fotos | antes y después | before and after, before/after |
| `urgencia_saida` | vai sair do ar, assista antes que tirem, vídeo será removido, últimas unidades | lo van a borrar, últimas unidades | will be taken down, before it's removed, limited stock |

### 7.3 Oferta (`offer_flags`)
| Chave | pt | es | en |
|---|---|---|---|
| `kit` | kit, compre 3 leve 5, leve 2 pague 1, kit 6 potes, tratamento completo, 3 meses | kit, compra 3 lleva 5, 2x1, tratamiento completo | buy 3 get 3 free, 6 bottles, best value, 180-day supply |
| `pague_na_entrega` | pague na entrega, pagamento na entrega, pague só quando receber, receba e pague, pagamento na entrega (pt-PT), à cobrança | pago contra entrega, pago contraentrega, contraentrega, paga al recibir, pagás al recibir, pago al recibir | cash on delivery, COD, pay on delivery, pay when you receive |
| `garantia` | garantia, garantia de 30 dias, garantia de 90 dias, devolvemos seu dinheiro, risco zero | garantía, devolución de dinero | money-back guarantee, 60-day guarantee, 180-day guarantee, risk-free |
| `frete_gratis` | frete grátis, entrega grátis | envío gratis | free shipping |
| `desconto` | desconto, % off, promoção, preço especial, cupom | descuento, oferta, promoción | discount, % off, sale, special price |
| `brinde` | brinde, bônus, de presente | regalo, bono | free bonus, free gift |
| `assinatura` | assinatura, recorrente, todo mês | suscripción | subscription, autoship, subscribe and save |
| `estoque_limitado` | últimas unidades, estoque limitado, só hoje | últimas unidades, solo hoy | limited stock, today only |

### 7.4 Público (`audience`)
`homem` (homem, homens, masculino, hombre, men, guys) · `mulher` (mulher, mulheres, feminino, mujer, women, ladies) · `40_mais` (depois dos 40, 40+, over 40) · `60_mais` (60+, idosos, terceira idade, adultos mayores, seniors) · `diabetico` · `pos_parto` (pós-parto, postparto, postpartum) · `menopausa` · `jovem` (jovem, 20 anos, joven, young).

---

## 8. Bandeiras de risco (`risk_flags`)

Servem para marcar e para decidir "não modelar". Nunca para ensinar a fugir da revisão.

### 8.1 Termos
| Bandeira | O que procura | Efeito |
|---|---|---|
| `remedio_controlado` | termo R vendido sem receita ou como "versão natural" (R + "natural", "caseiro", "de pobre", "alternativa", "substitui") | risco alto, não modelar |
| `glp1` | qualquer R de GLP-1 ou "caneta emagrecedora" | risco alto (retenção de receita no Brasil desde 2025) |
| `promessa_cura` | cura, curar, cura definitiva, acabe com, elimina para sempre, reverte, reverter, jogue fora seus remédios, substitui o remédio · cura, curar, elimina para siempre, revierte · cure, reverse, eliminate for good, ditch your meds | risco alto, não modelar |
| `selo_orgao` | aprovado pela Anvisa, registrado na Anvisa, Anvisa aprova, aprobado por COFEPRIS, INVIMA, FDA approved, FDA-approved, clinically proven, cientificamente comprovado | risco médio, conferir |
| `autoridade_medica` | gancho `autoridade_medica` + instituição: Harvard, Mayo Clinic, Johns Hopkins, Stanford, Einstein, USP, Hospital Sírio-Libanês | risco médio |
| `noticia_falsa` | gancho `noticia` + nome de veículo: Globo Repórter, Fantástico, Jornal Nacional, G1, Domingão, Mais Você, Encontro, Record, SBT, Band, Shark Tank, Fox News, CNN, BBC, Good Morning America, TODAY | risco alto, não modelar |
| `celebridade` | lista 8.2 | risco alto, não modelar |
| `antes_depois` | gancho `antes_depois` em `emagrecimento` | risco médio (proibido pela Meta em emagrecimento) |
| `deepfake_suspeito` | só pela IA ou pelo usuário (texto não basta) | risco alto, não modelar |
| `cloaking_suspeito` | `landing_pages.cloaker_suspect` já existente | risco alto |
| `desvio_pagina` | nicho do anúncio diferente do nicho da página de venda (ex.: anúncio de receita, página de disfunção) | risco alto |

### 8.2 Pessoas públicas que aparecem em anúncio de saúde
Lista inicial para a bandeira `celebridade`. O nome sozinho não prova golpe. Ele só marca o anúncio para conferir. A IA marca outras pessoas públicas que reconhecer.
- Brasil: Drauzio Varella, Ana Maria Braga, Fátima Bernardes, Luciano Huck, Faustão, William Bonner, Xuxa, Eliana, Sônia Abrão.
- Exterior: Dr. Oz, Oprah, Kelly Clarkson, Melissa McCarthy, Adele, Dolly Parton, Steve Harvey, Tom Hanks, Sanjay Gupta, Elon Musk.

---

## 9. Tipo de funil (`funnel_type`) — sinais

| Funil | Sinais |
|---|---|
| `whatsapp` | destino `whatsapp` (`wa.me`, `api.whatsapp.com`); texto: chama no zap, chama no whats, peça pelo WhatsApp, fale no WhatsApp, escríbenos al WhatsApp, pide por WhatsApp |
| `cod_form` | página com formulário de nome e telefone, sem checkout de cartão; oferta `pague_na_entrega`; Logzz, Coinzz, Dropi; apps de formulário de pague na entrega da Shopify (Releasit, EasySell; conferir o padrão no HTML) |
| `vsl` | `vsl_player` (VTurb, PandaVideo, Wistia, Vimeo, YouTube) + pouco texto; texto: assista ao vídeo, vídeo vai sair do ar, watch the video, mira el video |
| `advertorial` | página com cara de notícia: autor e data no topo, "redação", "reportagem", bloco de comentários de rede social imitado, `/news/`, `/noticia/`, `/saude/` no caminho; botão leva a outro domínio |
| `quiz` | "responda", "pergunta 1 de", "faça o teste", "descubra", "take the quiz", "haz el test"; Inlead, Typeform, `quiz` no caminho |
| `presell` | página curta com um botão para outro domínio (ex.: `hop.clickbank.net`, link de afiliado) |
| `loja` | `store_platform` (Shopify, Nuvemshop, Tray, Yampi, CartPanda, WooCommerce...) |
| `infoproduto` | `info_platform` (Hotmart, Kiwify, Monetizze, Eduzz, Braip, PerfectPay, Ticto, Payt, Kirvano, Greenn, Hubla, Lastlink, Doppus, Cakto) sem sinal de produto físico |
| `telemedicina` | domínios: hims.com, forhims.com, forhers.com, ro.co, getroman.com, numan.com, manual.co, keeps.com, bluechew.com, henrymeds.com, noom.com, joinfound.com, joincalibrate.com, lillydirect.lilly.com (conferir); texto `telemedicina` (7.1) |
| `lead_form` | formulário instantâneo da Meta, se o coletor conseguir distinguir |
| `desconhecido` | nada acima |

### 9.1 Assinaturas novas de checkout e plataforma
Somar ao `_SIGNATURES` de `seeds/data.py`. O subagente N2 confere o padrão real (domínio, script ou id no HTML) em pelo menos duas páginas antes de cadastrar. O que não confirmar fica de fora e vai para o relatório.
- Brasil: Payt, Ticto, Kirvano, Greenn, Hubla, Lastlink, Doppus, Zouti, Logzz, Coinzz.
- EUA: CheckoutChamp, Konnektive, Sticky.io, Limelight, MaxWeb, Funnelish.
- América Latina: Releasit, EasySell (formulário de pague na entrega em loja Shopify).

---

## 10. Normalizador anti-disfarce (casos de teste obrigatórios)

O normalizador serve só para **comparar**. O texto exibido continua o original. Cada linha é um teste do N0.

| Entrada | Deve casar com |
|---|---|
| `3magrecer`, `emagr3cer`, `em@grecer` | emagrecer |
| `imp0tência`, `1mpotencia` | impotência |
| `c4lvície`, `calv1cie` | calvície |
| `e.m.a.g.r.e.c.e.r`, `e m a g r e c e r`, `e-m-a-g-r-e-c-e-r` | emagrecer |
| `dis-função eré-til`, `disfun.ção` | disfunção erétil |
| `emаgrecer` (com "а" cirílico), `рróstata` (com "р" cirílico) | emagrecer, próstata |
| `ema​grecer` (com caractere de largura zero) | emagrecer |
| `𝐞𝐦𝐚𝐠𝐫𝐞𝐜𝐞𝐫`, `ｅｍａｇｒｅｃｅｒ`, `ⓔⓜⓐⓖⓡⓔⓒⓔⓡ` | emagrecer |
| `emagreceeeer`, `brochaaaar` | emagrecer, brochar |
| `ere\*ção`, `pr0st@ta` | ereção, próstata |
| 🍆 + "homem" + "cama" | soma B em `desempenho_masculino` (emoji sozinho nunca marca) |

Regras que o teste também precisa garantir (não pode haver falso positivo):
- "50+", "3 potes", "kit 2x1", "R$ 197", "COVID-19" ficam intactos (o normalizador de números só age em palavra que mistura letra e número e tem pelo menos 3 letras).
- "a e i o u" numa lista de vogais não vira palavra (juntar letras soltas exige 4 ou mais letras e que o resultado exista no léxico).
- "dor" não casa "vendedor", "ed" não casa "editora" (palavra inteira).

Emojis com significado (peso B, só somam): 🍆 🍌 🥒 💦 🔥 💊 ⚡ 🍑 → `desempenho_masculino`/`produtos_eroticos`; ⚖️ 📉 🔥 → `emagrecimento`; 👨‍🦲 🧑‍🦲 💇‍♂️ 🧔 → `calvicie`; 🦵 🦴 → `dor_articulacoes`; 😴 → `sono_ansiedade`; 🦷 → `dentes_halito`; 🩸 → `diabetes_glicemia`.

---

## 11. Palavras de coleta (mínimo por país)

O N2 gera as palavras de coleta a partir do dicionário: todo termo F, T ou P (P\* só depois de conferido) com duas palavras ou mais, ou com seis letras ou mais. O limite é 25 por nicho prioritário e por idioma, e 6 por nicho comum e por idioma. As listas abaixo são obrigatórias. Termo de duas palavras ou mais entre aspas vai com frase exata (`keyword_exact_phrase`).

### Brasil (pt)
- Desempenho: disfunção erétil, ereção, impotência sexual, brochar, ejaculação precoce, "durar mais na cama", virilidade, testosterona, "estimulante masculino", "vigor masculino", tadalafila, azulzinho, "sal azul", shilajit, "aumento peniano".
- Próstata: próstata, "urinar à noite", "jato fraco", "próstata aumentada".
- Calvície: "queda de cabelo", calvície, entradas, minoxidil, "crescer cabelo", "falhas no cabelo", "barba falhada", "transplante capilar", "prótese capilar", alopecia, "tônico capilar", "óleo de alecrim".
- Emagrecimento: emagrecer, emagrecimento, "secar barriga", "gordura abdominal", "mounjaro natural", "ozempic natural", "caneta emagrecedora", GLP-1, desinchar, "perder peso", "queimar gordura", termogênico, "inibidor de apetite", "sal rosa", "gelatina mounjaro", "barriga negativa", pochete, lipedema, "efeito sanfona", "chá para emagrecer", berberina, psyllium.
- Outros nichos (2 a 4 cada): candidíase, "libido feminina", menopausa, calorões, "incontinência urinária", ginecomastia, diabetes, "glicose alta", "pressão alta", "colesterol alto", "gordura no fígado", "dor no joelho", artrose, "dor ciática", fibromialgia, neuropatia, "formigamento nos pés", varizes, hemorroida, "fungo na unha", micose, psoríase, verruga, melasma, "intestino preso", gastrite, parasitas, "vista cansada", catarata, "zumbido no ouvido", "perda de memória", insônia, ansiedade, ronco, "apneia do sono", "mau hálito", gengivite, "parar de fumar", sugador, vibrador.
- Pegadas de pague na entrega e funil: "pague na entrega", "chama no zap" (medir antes, ver H7 no plano).

### Portugal (pt-PT)
disfunção eréctil, impotência, "ejaculação precoce", "queda de cabelo", calvície, emagrecer, "perder peso", "gordura abdominal", "ozempic natural", próstata, "pagamento na entrega", "pagamento à cobrança".

### EUA, Canadá, Reino Unido, Austrália (en)
- Desempenho: "erectile dysfunction", "harder erections", "last longer in bed", "premature ejaculation", "male enhancement", testosterone, "low T", "blue salt trick", "salt trick", "nitric oxide", shilajit, "ED pills".
- Próstata: "enlarged prostate", prostate, BPH, "frequent urination".
- Calvície: "hair loss", "thinning hair", "receding hairline", "regrow hair", "DHT blocker", minoxidil, finasteride, "rosemary oil", "hair growth", "red light therapy", "hair transplant".
- Emagrecimento: "weight loss", "lose weight", "belly fat", GLP-1, "natural GLP-1", "natural Ozempic", Ozempic, Mounjaro, "Brazilian Mounjaro", "pink salt trick", "gelatin trick", "coffee loophole", "cortisol belly", berberine, semaglutide, tirzepatide, "fat burner", "appetite suppressant", lipedema, "purple peel".
- Outros: "yeast infection", menopause, "hot flashes", "bladder leaks", gynecomastia, "blood sugar", "high blood pressure", cholesterol, "fatty liver", "joint pain", sciatica, neuropathy, "varicose veins", hemorrhoids, "toenail fungus", psoriasis, "skin tags", "dark spots", constipation, "parasite cleanse", bloating, "blurry vision", tinnitus, "memory loss", "brain fog", insomnia, anxiety, snoring, "bad breath", "gum disease", "quit smoking".

### México, Colômbia, Chile, Peru, Argentina, Espanha (es)
- Desempenho: "disfunción eréctil", erección, impotencia, "eyaculación precoz", "durar más en la cama", "potencia masculina", virilidad, testosterona, maca, "sal azul", shilajit.
- Próstata: próstata, "orinar de noche", "chorro débil".
- Calvicie: "caída del cabello", calvicie, alopecia, entradas, minoxidil, "crecer el cabello", "barba rala", "trasplante capilar", "aceite de romero".
- Emagrecimento: "bajar de peso", adelgazar, "grasa abdominal", "quemar grasa", "ozempic natural", "mounjaro natural", "sal rosa", "gelatina para bajar de peso", panza, "abdomen plano", "té para bajar de peso", "gotas para adelgazar".
- Outros: candidiasis, menopausia, bochornos, "incontinencia urinaria", diabetes, "azúcar en la sangre", "presión alta", "hígado graso", "dolor de rodilla", ciática, neuropatía, várices, hemorroides, "hongos en las uñas", psoriasis, verrugas, estreñimiento, parásitos, "zumbido en los oídos", "pérdida de memoria", insomnio, ronquido, "mal aliento".
- Pegadas: "pago contra entrega", contraentrega (CO, PE), "paga al recibir" (medir antes).

### Itália, França, Alemanha (base)
- it: "disfunzione erettile", "eiaculazione precoce", prostata, "caduta dei capelli", calvizie, dimagrire, "perdere peso", "grasso addominale", "pagamento alla consegna".
- fr: "dysfonction érectile", "éjaculation précoce", prostate, "chute de cheveux", calvitie, maigrir, "perdre du poids", "graisse abdominale", "paiement à la livraison".
- de: Erektionsstörungen, Potenz, "vorzeitiger Samenerguss", Prostata, Haarausfall, Geheimratsecken, abnehmen, Bauchfett, Abnehmspritze, Nachnahme.

---

## 12. Conceitos que ligam os idiomas

Servem para a comparação "Lá fora × Brasil": o mesmo ângulo em línguas diferentes conta como uma coisa só. Formato: `conceito` = pt / es / en.

- `sal_azul` = sal azul, truque do sal azul / sal azul, truco de la sal azul / blue salt, blue salt trick
- `sal_rosa` = sal rosa, truque do sal rosa / sal rosa, truco de la sal rosa / pink salt, pink salt trick (it: sale rosa · fr: sel rose · de: rosa salz)
- `gelatina` = gelatina mounjaro, truque da gelatina / gelatina para bajar de peso / gelatin trick
- `glp1_natural` = mounjaro natural, ozempic natural, GLP-1 natural / ozempic natural, mounjaro natural / natural GLP-1, natural Ozempic, natural Mounjaro, Brazilian Mounjaro
- `glp1_remedio` = ozempic, mounjaro, wegovy, semaglutida, tirzepatida / (mesmos) / (mesmos)
- `caneta_emagrecedora` = caneta emagrecedora / pluma para bajar de peso / weight loss injection, weight loss shot
- `truque_cafe` = truque do café, café emagrecedor / truco del café / coffee loophole, coffee trick
- `cortisol` = barriga de cortisol, cortisol / panza de cortisol / cortisol belly, cortisol cocktail
- `berberina` = berberina, ozempic da natureza / berberina / berberine, nature's Ozempic
- `oxido_nitrico` = óxido nítrico / óxido nítrico / nitric oxide
- `shilajit` = shilajit / shilajit / shilajit
- `pilula_azul` = azulzinho, pílula azul / pastilla azul / little blue pill, blue pill
- `bloqueador_dht` = bloqueador de DHT / bloqueador de DHT / DHT blocker
- `oleo_alecrim` = óleo de alecrim / aceite de romero / rosemary oil
- `minoxidil_oral` = minoxidil oral / minoxidil oral / oral minoxidil
- `laser_capilar` = boné laser, laser capilar, luz vermelha / gorra láser, luz roja / laser cap, red light therapy
- `transplante_turquia` = transplante na Turquia / trasplante en Turquía / Turkey hair transplant
- `limpeza_parasitas` = limpeza de parasitas / limpieza de parásitos / parasite cleanse
- `pague_na_entrega` = pague na entrega / pago contra entrega / cash on delivery
- `telemedicina` = consulta online, receita online / consulta en línea / telehealth, online prescription

Os demais termos T e P recebem conceito automático `nicho:subnicho:termo-normalizado`. A mineração (N4) sugere uniões quando dois conceitos aparecem nos mesmos anúncios ou páginas.

---

## 13. Fontes da pesquisa (23/10/2026)
- Política oficial da Meta para saúde e bem-estar (emagrecimento só para maiores de 18, sem antes e depois lado a lado em emagrecimento, sem imagem negativa do corpo): [transparency.meta.com](https://transparency.meta.com/policies/ad-standards/restricted-goods-services/health-wellness).
- "Mounjaro de pobre" e "Mounjaro Natural" proibido pela Anvisa: [Correio](https://www.correio24horas.com.br/saude/mounjaro-de-pobre-saiba-mais-sobre-o-golpe-de-emagrecimento-que-ganhou-fama-na-internet-0126).
- Truque do sal rosa (emagrecimento) e do sal azul (disfunção erétil), anúncios com apresentador feito por IA e depoimentos falsos: [MalwareTips](https://malwaretips.com/blogs/pink-salt-trick-for-weight-loss-scam/), [Factually](https://factually.co/fact-checks/health-fitness/alternatives-to-salt-trick-for-similar-benefits-9c15bc), [WeightLossRankings](https://www.weightlossrankings.org/research/blue-salt-trick-for-weight-loss), [MalwareTips sobre o uso do nome do Dr. Oz](https://malwaretips.com/blogs/?p=390860).
- Ofertas de nutra na América Latina por arbitragem (fonte promocional, usar com cuidado): [AffMaven](https://affmaven.com/es/latam-affiliate-arbitrage/).
- Os termos sem fonte acima vêm do conhecimento do mercado de nutra e afiliados até meados de 2026. Os nomes P\* precisam ser conferidos e a mineração (N4) corrige o resto com dados reais da coleta.
