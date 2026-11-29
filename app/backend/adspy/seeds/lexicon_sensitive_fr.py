"""Reforço do léxico de nichos sensíveis em francês (França em primeiro lugar).

Mesma mini-linguagem de `adspy/seeds/lexicon_sensitive.py` (ver o cabeçalho de lá). O texto de
`SEED_FR` é lido logo depois de `SEED`, então todo bloco começa com `@dim` e `@niche`.
Ver [[plano-v7-escalando-e-digitais]].

Escrito como o anunciante de resposta direta escreve na França (Meta Ads): dores e desejos na
voz do público, "astuce", "remède de grand-mère", "rituel", "recette", VSL. Os termos que já
existiam em `SEED` (desempenho_masculino, prostata, calvicie, emagrecimento) não se repetem
aqui; só se acrescenta o que faltava. Palavra curta ou ambígua ("ventre", "peau", "poids",
"nuit", "mémoire") entra como `(B)` ou só dentro de frase.
"""

# ruff: noqa: E501  (linhas do dicionário, uma por chave e tipo)

from __future__ import annotations

SEED_FR = r"""
# =====================================================================
# FR. Desempenho masculino
# =====================================================================
@dim nicho
@niche desempenho_masculino
@lang fr
@key disfuncao_eretil
F: troubles érectiles, trouble de l'érection, problèmes d'érection, problème d'érection, dysfonctionnement érectile, panne sexuelle, pannes sexuelles, panne au lit, impuissance masculine, impuissance sexuelle, érection molle, érections faibles, perdre son érection, perte d'érection, bander mou, ne plus bander, du mal à bander, retrouver une érection, érection dure, érections plus dures, érection en béton, érections fermes
M: performances au lit, performance au lit, puissance sexuelle, vigueur sexuelle, vigueur masculine, stimulant sexuel, stimulant masculin, aphrodisiaque, aphrodisiaque naturel, redevenir un homme, virilité, viril, tenir la distance, la satisfaire au lit, endurance sexuelle, booster sexuel
T: pilule bleue, petite pilule bleue, astuce du sel bleu, sel bleu, oxyde nitrique, flux sanguin, érection matinale, shilajit, astuce du jus d'ananas, rituel du matin pour hommes
R: vardénafil, levitra, spedra, avanafil, kamagra, viagra générique, cialis générique
@key ejaculacao_precoce
F: éjaculer trop vite, éjaculation rapide, jouir trop vite, finir trop vite, tenir plus longtemps au lit, durer plus longtemps au lit, contrôle de l'éjaculation, retarder l'éjaculation
M: tenir plus longtemps, spray retardant, retardant, gel retardant, crème retardante, endurance au lit
R: dapoxétine, priligy
@key libido_testosterona
F: testostérone basse, baisse de testostérone, manque de testostérone, booster de testostérone, augmenter la testostérone, booster sa testostérone, taux de testostérone, libido masculine, baisse de libido, manque de libido, perte de libido, chute de libido, manque de désir, panne de désir, andropause
M: désir sexuel, énergie masculine, hormones masculines, appétit sexuel, andrologue
I: tribulus, tribulus terrestris, maca, maca du pérou, ginseng, tongkat ali, fenugrec, ashwagandha, zinc, bore, L-arginine, arginine, L-citrulline, citrulline, betterave, extrait d'écorce de pin, pycnogénol, yohimbine, épimède
@key aumento_peniano
F: agrandir le pénis, agrandissement du pénis, allongement du pénis, pénis plus gros, pénis plus long, extenseur de pénis, extenseur pénien, pompe à pénis, pompe pénienne, centimètres en plus, taille du pénis
M: pénis, verge, épaisseur(B), centimètres(B), jelqing, sexe plus gros
T: technique du jelqing, exercices péniens
@key fertilidade_masculina
F: fertilité masculine, spermogramme, nombre de spermatozoïdes, spermatozoïdes(M), infertilité masculine, qualité du sperme
@key -
-: moteur, voiture, batterie, ordinateur, matelas, pompe à eau, pompe de piscine, pompe à vélo, panne de voiture, panne de courant, panne moteur, puissance du moteur, enceinte bluetooth, amplificateur, pneu, imprimante, climatiseur, ventilateur, perceuse
@key disfuncao_eretil
C: "troubles de l'érection", "problèmes d'érection", "panne sexuelle", impuissance, "éjaculation précoce", "durer plus longtemps au lit", "booster de testostérone", "stimulant sexuel", virilité, "pilule bleue", shilajit, "agrandir le pénis"

# =====================================================================
# FR. Próstata
# =====================================================================
@niche prostata
@lang fr
@key hpb_urinaria
F: prostate enflée, prostate gonflée, grosse prostate, adénome de la prostate, hyperplasie bénigne de la prostate, HBP, se lever la nuit pour uriner, se lever la nuit pour faire pipi, réveils nocturnes pour uriner, jet faible, jet d'urine faible, faible jet urinaire, nycturie, difficulté à uriner, difficultés à uriner, vider la vessie, vessie qui ne se vide pas, envie pressante d'uriner, envies d'uriner la nuit
M: envie d'uriner, pipi la nuit, uriner souvent, brûlure en urinant, brûlures urinaires, gouttes retardataires
@key prostata_geral
F: prostatite, santé de la prostate, PSA élevé, taux de PSA, cancer de la prostate, examen de la prostate, problèmes de prostate, problème de prostate
M: urologue, PSA, toucher rectal
@key -
I: saw palmetto, palmier nain, sabal, lycopène, graines de courge, pygeum, prunier d'Afrique, bêta-sitostérol, ortie, racine d'ortie, épilobe
-: laboratoire d'analyses médicales, médecine du travail, visite médicale d'embauche, pommeau de douche
@key hpb_urinaria
C: "hypertrophie de la prostate", "uriner la nuit", "jet faible", "prostate enflée", "adénome de la prostate", "santé de la prostate", "envies fréquentes d'uriner", prostatite

# =====================================================================
# FR. Calvície
# =====================================================================
@niche calvicie
@lang fr
@key calvicie_masculina
F: perte de cheveux, perdre ses cheveux, je perds mes cheveux, cheveux qui tombent, chute capillaire, alopécie androgénétique, alopécie androgénique, pelade, cheveux fins, cheveux qui s'affinent, affinement des cheveux, dégarni, se dégarnir, front dégarni, tête dégarnie, calvitie naissante, devenir chauve, chauve, tonsure, sommet du crâne dégarni, faire repousser les cheveux, faire pousser les cheveux, repousse capillaire, retrouver ses cheveux, nouveaux cheveux
M: lotion capillaire, soin capillaire, traitement capillaire, pousse des cheveux, fortifier les cheveux, cheveux fragiles, densité capillaire, cheveux plus épais, sérum capillaire, cuir chevelu(B)
T: bloquer la DHT, DHT, romarin pour les cheveux, microneedling, dermaroller, derma roller, casque laser, casquette laser, laser capillaire, lumière rouge, LED capillaire, exosomes, PRP capillaire, mésothérapie capillaire, shampoing à la caféine, eau de riz
R: minoxidil oral, dutastéride, propecia, avodart, spironolactone, regaine, alostil, alopexy, minoxidil bailleul
I: biotine, saw palmetto, caféine, kératine, panthénol, cystine, zinc, fer, vitamine D, collagène, oignon, jus d'oignon, aloe vera, huile de ricin, levure de bière, ortie, prêle
P*: Forcapil, Phytophanère, Cystiphane, Pilocaps, Hairlust
@key queda_feminina
F: chute de cheveux femme, chute de cheveux chez la femme, chute de cheveux post-partum, chute de cheveux après grossesse, chute de cheveux saisonnière, effluvium télogène, alopécie féminine, cheveux fins femme, raie qui s'élargit
@key barba
F: barbe clairsemée, barbe à trous, trous dans la barbe, faire pousser la barbe, pousse de la barbe, barbe plus fournie, minoxidil barbe
M: barbe, moustache
@key transplante_protese
F: greffe capillaire, implant capillaire, implants capillaires, greffe de cheveux en Turquie, greffe en Turquie, technique FUE, FUE, prothèse capillaire, complément capillaire, système capillaire, micropigmentation capillaire
M: Turquie(B), clinique capillaire
@key couro_cabeludo
F: pellicules, dermite séborrhéique, dermatite séborrhéique, cuir chevelu qui gratte, démangeaisons du cuir chevelu, cuir chevelu gras, cuir chevelu sec, desquamation du cuir chevelu
@key cabelos_brancos
F: cheveux blancs, cheveux gris, cheveux grisonnants, grisonnement, foncer les cheveux sans coloration
@key -
-: barbier, coiffeur, salon de coiffure, coupe dégradée, dégradé, lissage, lissage brésilien, fer à lisser, lisseur, sèche-cheveux, extensions de cheveux, épilation, épilation laser, épilation définitive, poils de chien, poils de chat, chiot, chaton, toilettage, perruque de déguisement, déguisement, chauve-souris, barbe à papa
@key calvicie_masculina
C: "chute de cheveux", "perte de cheveux", calvitie, alopécie, minoxidil, "repousse des cheveux", "faire pousser les cheveux", "huile de romarin", "greffe de cheveux", "greffe capillaire", "barbe clairsemée", "cheveux qui tombent"

# =====================================================================
# FR. Emagrecimento
# =====================================================================
@niche emagrecimento
@lang fr
@key glp1_canetas
F: stylo minceur, stylo amaigrissant, injection minceur, piqûre minceur, piqûre pour maigrir, injection pour maigrir, ozempic maison, ozempic du pauvre, mounjaro du pauvre, mounjaro brésilien, GLP-1 naturel, alternative à l'ozempic, alternative naturelle à l'ozempic, effet ozempic, effet mounjaro, remplace l'ozempic
T: GLP1, hormone de satiété, hormone GLP-1, ozempic de la nature, berbérine ozempic, patch GLP-1, gouttes GLP-1
R: zepbound, saxenda, victoza, rybelsus, tirzépatide, liraglutide, retatrutide, orlistat, alli, xenical, mysimba
@key truques_receitas
F: recette pour maigrir, recette minceur, astuce pour maigrir, astuce minceur, tisane pour maigrir, tisane minceur, thé minceur, boisson brûle-graisse, boisson pour maigrir, eau au sel rose, sel rose pour maigrir, recette de la gélatine, gélatine pour maigrir, astuce de la gélatine
T: astuce du café, café minceur, café au citron, eau citronnée à jeun, vinaigre de cidre à jeun, vinaigre de cidre, astuce du riz, méthode japonaise du riz, mélange avant de dormir, cuillère avant de dormir, rituel du matin, rituel matinal, recette japonaise, secret japonais, thé japonais, rituel de 7 secondes, astuce des glaçons, jeûne intermittent, défi 21 jours, défi 30 jours, tisane d'hibiscus
B: gélatine
@key queimador_termogenico
F: brûler les graisses, brûle-graisse, fondre la graisse, faire fondre les graisses, thermogénique, accélérer le métabolisme, booster le métabolisme, métabolisme lent, métabolisme au ralenti
M: combustion des graisses, déstocker les graisses, déstockage, fat burner
I: caféine, thé vert, extrait de thé vert, L-carnitine, piment de Cayenne, capsaïcine, gingembre, chrome, picolinate de chrome, guarana
@key apetite_compulsao
F: coupe-faim, coupe-faim naturel, couper la faim, réduire l'appétit, plus de fringales, fringales, envies de sucre, envie de sucré, grignotage, arrêter de grignoter, faim émotionnelle, compulsions alimentaires, hyperphagie
M: satiété, contrôler la faim, contrôler l'appétit, appétit(B)
I: psyllium, glucomannane, konjac, chitosane, fibres, gomme guar, berbérine, griffonia
@key inchaco_retencao
F: rétention d'eau, drainant, draineur minceur, diurétique naturel, éliminer l'eau, dégonfler le ventre
M: ventre gonflé, jambes gonflées, gonflée(B)
I: queue de cerise, prêle, hibiscus, pissenlit, reine-des-prés
@key gordura_localizada
F: perdre du ventre, perdre son ventre, graisse du ventre, gras du ventre, bourrelets, poignées d'amour, culotte de cheval, double menton, graisse localisée, graisse tenace, ventre qui déborde, lipo sans chirurgie, liposuccion naturelle, affiner la taille, taille fine
M: ventre(B), petit ventre, tour de taille, perdre des centimètres, gaine amincissante, gaine(B), minceur
@key lipedema
F: lipoedème, lipodème, graisse aux jambes qui ne part pas
@key metabolismo_hormonal
F: ventre de cortisol, ventre de ménopause, prise de poids à la ménopause, grossir à la ménopause, thyroïde lente
M: cortisol élevé, hypothyroïdie, résistance à l'insuline
T: cortisol, cocktail anti-cortisol, cocktail de cortisol, métabolisme bloqué
@key -
F: mincir, amincissement, perdre des kilos, kilos en moins, kilos perdus, perdre 10 kilos, obésité, surpoids, effet yo-yo, perte de poids rapide, régime minceur, programme minceur
M: régime, kilos, kg, balance(B), IMC, mince, silhouette, rentrer dans ses vêtements, corps de rêve
B: détox, low carb, keto, céto, shake, rééquilibrage alimentaire
-: croquettes, croquettes pour chien, croquettes pour chat, animaux, sèche-linge, sèche-cheveux, recette de gâteau, femme enceinte, grossesse, bébé, plateforme vibrante, tapis de course, balance de cuisine, balance commerciale
C: maigrir, "perdre du poids", "perte de poids", "graisse abdominale", "perdre du ventre", "ventre plat", "ozempic naturel", "mounjaro naturel", "brûleur de graisse", "coupe-faim", "sel rose", "stylo minceur"

# =====================================================================
# FR. Ginecomastia, glicemia, cardio, fígado
# =====================================================================
@niche ginecomastia
@lang fr
@key -
F: gynécomastie, seins d'homme, poitrine masculine, poitrine d'homme, graisse pectorale, pectoraux qui tombent, avoir des seins
M: gilet de compression, débardeur gainant
C: gynécomastie, "seins d'homme", "poitrine masculine", "graisse pectorale", "gilet de compression", "pectoraux qui tombent"

@niche diabetes_glicemia
@lang fr
@key glicemia
F: diabète, diabétique, diabète de type 2, diabète type 2, glycémie, glycémie élevée, hyperglycémie, taux de sucre dans le sang, sucre dans le sang, prédiabète, pré-diabète, hémoglobine glyquée, HbA1c, baisser la glycémie, faire baisser la glycémie, réguler la glycémie, contrôler la glycémie, pics de glycémie, pics d'insuline, pancréas(M)
T: astuce glycémie, cannelle pour la glycémie, vinaigre de cidre avant le repas, remède naturel contre le diabète
R: metformine, glucophage, stagid, insuline(M), jardiance, trulicity, januvia, gliclazide, diamicron
I: cannelle, cannelle de Ceylan, berbérine, chrome, gymnema, margose, melon amer, fenugrec
C: diabète, "glycémie élevée", "sucre dans le sang", "diabète de type 2", glycémie, prédiabète, "baisser la glycémie", "hémoglobine glyquée"
@key resistencia_insulina
F: résistance à l'insuline, insulinorésistance, insulino-résistance
@key -
-: laboratoire d'analyses médicales, prise de sang à domicile, chat diabétique, chien diabétique

@niche cardio
@lang fr
@key pressao
F: hypertension, hypertension artérielle, hypertendu, tension élevée, tension trop haute, tension artérielle élevée, pression artérielle élevée, baisser la tension, faire baisser la tension, tension artérielle(M)
C: hypertension, "tension élevée", "baisser la tension"
@key colesterol
F: cholestérol élevé, trop de cholestérol, mauvais cholestérol, taux de cholestérol, baisser le cholestérol, faire baisser le cholestérol, triglycérides, LDL élevé, hypercholestérolémie
M: cholestérol, statines
I: levure de riz rouge, monacoline K
C: "cholestérol élevé", "mauvais cholestérol"
@key circulacao_arterias
F: artères bouchées, artères encrassées, plaques dans les artères, mauvaise circulation sanguine, risque d'infarctus, risque d'AVC, crise cardiaque, déboucher les artères, nettoyer les artères, santé cardiovasculaire, santé du cœur(M)
I: oméga 3, ail, ail noir, coenzyme Q10, CoQ10, nattokinase, aubépine
C: "artères bouchées", "nettoyer les artères"

@niche figado
@lang fr
@key -
F: stéatose, stéatose hépatique, maladie du foie gras, foie gras non alcoolique, graisse sur le foie, foie encrassé, foie fatigué, foie paresseux, détox du foie, détoxifier le foie, nettoyer le foie, cure détox foie, drainage du foie, transaminases élevées, enzymes hépatiques élevées, NAFLD, NASH
T: cure de radis noir, remède de grand-mère pour le foie
I: chardon-marie, silymarine, radis noir, artichaut, desmodium, curcuma
-: foie gras de canard, foie gras d'oie, foie gras mi-cuit, bloc de foie gras, terrine, foie de veau, foie de volaille, recette de foie
C: "stéatose hépatique", "maladie du foie gras", "détox du foie", "nettoyer le foie", "graisse sur le foie", "foie encrassé"

# =====================================================================
# FR. Íntimo e feminino
# =====================================================================
@niche saude_intima_feminina
@lang fr
@key libido_feminina
F: libido féminine, baisse de libido chez la femme, manque de désir chez la femme, plus envie de faire l'amour, absence de désir, désir sexuel féminin, excitation féminine, atteindre l'orgasme, difficulté à jouir, anorgasmie
M: gel excitant, plaisir féminin, libido de la femme, désir féminin
C: "libido féminine", "baisse de libido chez la femme"
@key ressecamento
F: sécheresse vaginale, sécheresse intime, douleurs pendant les rapports, rapports douloureux, dyspareunie, lubrification(M)
@key candidiase_odor
F: mycose vaginale, mycoses vaginales, mycose intime, candidose, candidose vaginale, pertes blanches, odeur intime, mauvaises odeurs intimes, odeur vaginale, vaginose, vaginose bactérienne, pH vaginal, déséquilibre de la flore vaginale, démangeaisons intimes
M: flore intime, flore vaginale, hygiène intime(B), bien-être intime, santé intime
I: probiotiques intimes, lactobacilles, acide borique
C: "mycose vaginale", "odeur intime", vaginose, "sécheresse vaginale"
@key infeccao_urinaria
F: infection urinaire, infections urinaires, cystite, cystites à répétition, brûlures en urinant(M)
I: canneberge, cranberry, D-mannose, busserole
C: "infection urinaire", cystite
@key rejuvenescimento_intimo
F: relâchement vaginal, rajeunissement intime, rajeunissement vaginal, resserrer le vagin, nymphoplastie, labiaplastie, chirurgie intime, laser intime
T: boules de geisha, exercices de kegel

@niche menopausa
@lang fr
@key -
F: ménopause, ménopausée, préménopause, périménopause, bouffées de chaleur, sueurs nocturnes, suées nocturnes, symptômes de la ménopause, troubles de la ménopause, traitement hormonal de la ménopause, THM, ventre de la ménopause, kilos de la ménopause
M: sautes d'humeur, fatigue hormonale, déséquilibre hormonal, hormones féminines
I: isoflavones, isoflavones de soja, actée à grappes noires, cimicifuga, onagre, huile d'onagre, sauge, houblon
C: ménopause, "bouffées de chaleur", "sueurs nocturnes", préménopause, "symptômes de la ménopause", "ventre de la ménopause"

@niche fertilidade_sop
@lang fr
@key fertilidade
F: tomber enceinte, difficulté à tomber enceinte, désir de grossesse, essais bébé, en essai bébé, fertilité, fertilité féminine, booster sa fertilité, ovulation, infertilité, PMA, FIV
C: "tomber enceinte", fertilité, "désir de grossesse"
@key sop
F: SOPK, syndrome des ovaires polykystiques, ovaires polykystiques, ovaire polykystique
I: inositol, myo-inositol
C: SOPK, "ovaires polykystiques"
@key endometriose
F: endométriose, adénomyose, règles douloureuses(M)
C: endométriose

@niche incontinencia
@lang fr
@key -
F: incontinence urinaire, incontinence, fuites urinaires, fuites d'urine, petites fuites, vessie hyperactive, vessie faible, fuites en toussant, fuites en riant, fuites quand j'éternue, périnée(M), rééducation du périnée(M), plancher pelvien(M)
B: couches pour adultes, protections urinaires
C: "incontinence urinaire", "fuites urinaires", "petites fuites", "vessie hyperactive", "fuites d'urine", périnée

@niche produtos_eroticos
@lang fr
@key brinquedos
F: vibromasseur, vibromasseurs, sextoy, sextoys, sex toy, stimulateur clitoridien, aspirateur clitoridien, stimulateur à succion, womanizer, satisfyer, canard vibrant, œuf vibrant, vibromasseur rabbit, vibromasseur pour couple, vibromasseur point G, culotte vibrante, boules de geisha vibrantes, plug anal, anneau pénien, anneau vibrant, masturbateur, masturbateur masculin, gode, godemichet, sexshop, sex shop, jouet érotique, jouets érotiques, jouets pour adultes, jouet pour adulte, boutique érotique, point G(M)
C: vibromasseur, sextoy, "stimulateur clitoridien", "sex shop", "jouet érotique", "anneau pénien"
@key geis_lubrificantes
F: gel lubrifiant, lubrifiant intime, lubrifiant à base d'eau, lubrifiant comestible, lubrifiant aromatisé, lubrifiant(M), lubrifiant silicone(M), gel intime(M), gel chauffant, huile de massage érotique, huile de massage sensuelle
C: "gel lubrifiant", "lubrifiant intime", "huile de massage érotique"
@key lingerie
F: lingerie sexy, lingerie sensuelle, lingerie érotique, lingerie coquine, nuisette sexy, nuisette(M), porte-jarretelles, porte-jarretelle, body dentelle, body sexy, body ouvert, guêpière, bustier sexy, déguisement sexy, déguisement coquin, tenue sexy, tenue coquine, ensemble sexy, babydoll, baby doll, combinaison résille, bodystocking, string sexy, boxer sexy homme, lingerie(M), lingerie fine(M), ensemble de lingerie(M), lingerie en dentelle(M), bas résille(M), bas autofixants(M)
C: "lingerie sexy", "nuisette sexy", "porte jarretelles", "body dentelle", "tenue sexy"
@key cosmetico_sensual
F: parfum aux phéromones, parfum phéromones, parfum aux phéromones homme, parfum aphrodisiaque, bougie de massage, bougies de massage, huile de massage comestible, huile embrassable, gel embrassable, gel stimulant, gel stimulant clitoridien, gel orgasmique, gel effet chaud froid, crème stimulante, cosmétiques érotiques, cosmétique érotique, cosmétique sensuelle, coffret coquin, coffret érotique, coffret sensuel, poudre de massage comestible, phéromones(M), phéromone(M), aphrodisiaque(M), spray retardant(M), crème retardante(M), gel retardant(M)
C: "parfum aux phéromones", "bougie de massage", "spray retardant", "gel stimulant", "coffret coquin"
@key infoproduto_adulto
F: massage tantrique, cours de massage tantrique, formation massage tantrique, atelier tantra, massage yoni, guide pour pimenter son couple, pimenter son couple, pimenter votre couple, pimenter sa vie sexuelle, pimenter votre vie sexuelle, jeux coquins pour couple, jeux coquins, jeu coquin, jeu de couple coquin, jeu de cartes coquin, dés coquins, kama sutra, positions du kama sutra, positions sexuelles, coach en séduction, formation séduction, rendre un homme fou au lit, le rendre fou au lit, formation sexualité, coach sexuel, coach en sexualité, tantra(M), art de la séduction(M), sexologue(M), sexualité épanouie(M), orgasme féminin(M), vie intime du couple(M), jeu pour couple(M), jeux pour couple(M)
C: "massage tantrique", "pimenter son couple", "jeux coquins", "kama sutra", "positions sexuelles"
@key relacionamento
F: rencontre coquine, rencontres coquines, rencontre sans lendemain, rencontres sans lendemain, rencontre adulte, rencontres adultes, rencontre discrète, rencontres discrètes, rencontre extraconjugale, rencontres extraconjugales, rencontre libertine, rencontres libertines, libertins, club libertin, rencontre d'un soir, sugar daddy, sugar baby, célibataires près de chez vous, célibataires de votre région, femmes célibataires près de chez vous, chat coquin, tchat coquin, site de rencontre(M), site de rencontres(M), appli de rencontre(M), application de rencontre(M), rencontre(M), rencontre senior(M)
C: "rencontre coquine", "rencontres sans lendemain", "site de rencontre", "rencontre adulte", "sugar daddy", "célibataires près de chez vous"
@key -
-: lubrifiant moteur, huile moteur, dégrippant, WD-40, pistolet de massage, vibreur à béton, plaque vibrante, aiguille vibrante, cabinet dentaire, dentaire, dentiste, aspirateur nasal, mouche bébé, body bébé, body naissance, lingerie post-opératoire, soutien-gorge post-opératoire, retardateur de flamme, ignifuge, piège à phéromones, diffuseur de phéromones, phéromones pour chat, phéromones pour chien, datation au carbone, rencontre parents-profs, rencontres sportives

# =====================================================================
# FR. Dor e corpo
# =====================================================================
@niche dor_articulacoes
@lang fr
@key joelho_artrose
F: douleurs articulaires, douleur articulaire, douleurs aux articulations, mal aux articulations, mal aux genoux, douleur au genou, douleurs aux genoux, genou douloureux, arthrose, arthrose du genou, gonarthrose, arthrose de la hanche, coxarthrose, arthrose des mains, arthrite, polyarthrite, polyarthrite rhumatoïde, usure du cartilage, cartilage usé, articulations raides, raideurs articulaires, genoux qui craquent, articulations qui craquent, inflammation des articulations, douleurs aux mains
M: cartilage, articulations, souplesse articulaire, mobilité articulaire, genouillère(B), rhumatologue
T: remède de grand-mère contre l'arthrose, astuce contre les douleurs articulaires, cataplasme d'argile, argile verte
R: voltarène, flector, chondrosulf, structum, piasclédine
C: "douleurs articulaires", arthrose, "mal aux genoux", "douleur au genou"
@key coluna_ciatica
F: mal de dos, mal au dos, douleurs dorsales, douleur lombaire, lombalgie, lumbago, hernie discale, sciatique, nerf sciatique, cruralgie, mal aux lombaires, douleur au bas du dos, bas du dos douloureux, dos bloqué, mal au cou, douleur cervicale, cervicalgie, torticolis(M), douleur à l'épaule(M), tendinite de l'épaule(M)
M: correcteur de posture, ceinture lombaire, ostéopathe(B), kiné(B)
C: sciatique, "mal de dos", "hernie discale", lombalgie
@key pes_calcanhar
F: fasciite plantaire, aponévrosite plantaire, épine calcanéenne, épine de Lenoir, épine du talon, douleur au talon, mal au talon, hallux valgus, oignon au pied, oignons aux pieds
M: mal aux pieds, douleurs aux pieds, semelles orthopédiques, semelle orthopédique, correcteur d'hallux valgus
C: "fasciite plantaire", "hallux valgus", "douleur au talon"
@key fibromialgia
F: fibromyalgie, douleurs chroniques, douleur chronique, mal partout, douleurs dans tout le corps, douleurs musculaires(M)
C: fibromyalgie
@key -
I: collagène de type 2, collagène type II, UC-II, chondroïtine, glucosamine, curcuma, MSM, oméga 3, harpagophytum, boswellia, cassis, prêle, acide hyaluronique, collagène marin
-: arthrose du chien, arthrose chez le chat, croquettes articulations, cheval, plombier, joint de robinet, joint de salle de bain

@niche neuropatia
@lang fr
@key -
F: neuropathie, neuropathie périphérique, neuropathie diabétique, polyneuropathie, fourmillements, fourmillements dans les pieds, picotements dans les pieds, engourdissement des pieds, pieds engourdis, mains engourdies, sensation de brûlure aux pieds, pieds qui brûlent, brûlures aux pieds, douleurs nerveuses, douleur neuropathique, décharges électriques dans les jambes, nerfs endommagés
M: picotements, engourdissement, fourmis dans les jambes
I: acide alpha-lipoïque, benfotiamine, vitamine B12, complexe B
C: neuropathie, fourmillements, "neuropathie périphérique", "pieds engourdis", "fourmillements dans les pieds", "douleurs nerveuses"

@niche varizes_circulacao
@lang fr
@key -
F: varices, varices aux jambes, varicosités, petites veines, veines apparentes, veines violettes, télangiectasies, jambes lourdes, jambes fatiguées, mauvaise circulation dans les jambes, insuffisance veineuse, chevilles gonflées, jambes gonflées, jambes enflées
M: mauvaise circulation, circulation sanguine, veines(B)
B: bas de contention, chaussettes de compression
I: marron d'Inde, vigne rouge, diosmine, hespéridine, petit houx, hamamélis
C: varices, "jambes lourdes", "insuffisance veineuse", "jambes gonflées", varicosités, "mauvaise circulation"

@niche hemorroidas
@lang fr
@key -
F: hémorroïde*, crise hémorroïdaire, fissure anale, démangeaisons anales, brûlures anales, saignements anaux
R: titanoréine, sédorrhoïde
C: hémorroïdes, "crise hémorroïdaire", "fissure anale", "démangeaisons anales", "hémorroïdes externes", "traitement des hémorroïdes"

@niche unhas_fungos
@lang fr
@key -
F: mycose des ongles, mycose de l'ongle, mycose des pieds, mycose entre les orteils, champignon de l'ongle, champignons des ongles, onychomycose, ongles jaunes, ongle jaune, ongles épais, ongle épais, ongles abîmés, pied d'athlète, odeur des pieds, mauvaise odeur des pieds, pieds qui sentent mauvais
T: remède de grand-mère pour mycose, bain de pieds au vinaigre
R: mycoster, excilor, loceryl, amorolfine
I: tea tree, huile essentielle de tea tree, arbre à thé
-: vernis à ongles, faux ongles, pose d'ongles, onglerie, manucure, nail art, champignons de Paris, cueillette de champignons, recette aux champignons
C: "mycose des ongles", "champignon de l'ongle", onychomycose, "ongles jaunes", "pied d'athlète", "mycose des pieds", "odeur des pieds"

# =====================================================================
# FR. Pele
# =====================================================================
@niche pele
@lang fr
@key psoriase_dermatite
F: psoriasis, plaques de psoriasis, eczéma, dermatite atopique, dermatite, peau atopique, plaques rouges, peau qui gratte, démangeaisons de la peau, peau qui pèle, peau sèche qui démange
M: peau irritée, peau réactive, peau sensible(B)
C: psoriasis, eczéma, "dermatite atopique"
@key vitiligo
F: vitiligo, taches blanches sur la peau, dépigmentation
C: vitiligo
@key verrugas_acrocordons
F: verrue*, acrochordon, acrochordons, molluscum, boutons de chair, excroissances de peau, petites excroissances sur la peau, enlever les verrues, retirer les acrochordons, grains de beauté(M)
M: dissolvant de verrues, stylo anti-verrues, cryothérapie(B)
C: verrues, acrochordons
@key manchas_melasma
F: mélasma, masque de grossesse, taches pigmentaires, taches brunes, taches de vieillesse, taches solaires, taches sur le visage, taches sur la peau, hyperpigmentation, éclaircir les taches, effacer les taches, anti-taches, sérum anti-taches, acide kojique(M), teint uniforme(M), teint terne(M)
C: "taches pigmentaires", mélasma
@key acne
F: acné, acné adulte, acné hormonale, bouton d'acné, boutons sur le visage, points noirs, cicatrices d'acné, imperfections(M), pores dilatés(M)
C: acné, "acné hormonale"
@key rosacea
F: rosacée, couperose, rougeurs du visage, rougeurs sur les joues
C: rosacée, couperose
@key -
-: maquillage, fond de teint, rouge à lèvres, mascara, peau de mouton, peau de bête, peau de chamois, maroquinerie, bouton de chemise, bouton de porte

# =====================================================================
# FR. Intestino e digestão
# =====================================================================
@niche intestino_digestao
@lang fr
@key intestino_preso
F: constipation, constipation chronique, constipé, constipée, transit lent, transit paresseux, intestin paresseux, relancer le transit, débloquer le transit, côlon irritable, intestin irritable, syndrome de l'intestin irritable, SII
T: astuce pour aller à la selle, pruneaux à jeun, eau tiède à jeun, remède de grand-mère contre la constipation
I: son d'avoine, graines de lin, psyllium
C: constipation, "transit lent", "côlon irritable"
@key gastrite_refluxo
F: gastrite, reflux, reflux gastrique, reflux acide, RGO, brûlures d'estomac, remontées acides, aigreurs d'estomac, hernie hiatale, Helicobacter pylori, H. pylori, mal à l'estomac, estomac qui brûle
R: inexium, mopral, oméprazole, ésoméprazole, pantoprazole, gaviscon
C: gastrite, "brûlures d'estomac", "reflux gastrique"
@key parasitas_limpeza
F: parasites intestinaux, vers intestinaux, nettoyage du côlon, nettoyage intestinal, cure de nettoyage intestinal, détox intestinale, candida, candidose intestinale, parasites(M), déparasiter(M), déparasitage(M)
T: cure antiparasitaire, nettoyage des parasites, protocole antiparasitaire
C: "parasites intestinaux", "nettoyage du côlon", "détox intestinale"
@key inchaco_gases
F: ballonnements, ventre ballonné, gaz intestinaux, flatulences, ventre gonflé après les repas, inflammation intestinale, flore intestinale, microbiote, microbiote intestinal, intestin poreux, perméabilité intestinale, santé intestinale(M)
M: ventre gonflé, digestion difficile, digestion lente, lourdeurs digestives
I: probiotiques, kéfir, L-glutamine, charbon actif, charbon végétal, fenouil, menthe poivrée
C: ballonnements, "ventre ballonné", microbiote
@key -
-: puces, tiques, anti-puces, vermifuge pour chien, vermifuge pour chat, antiparasitaire chien, gaz de ville, facture de gaz

# =====================================================================
# FR. Cabeça e sentidos
# =====================================================================
@niche visao
@lang fr
@key -
F: vision floue, vue floue, vue qui baisse, baisse de la vue, fatigue oculaire, yeux fatigués, presbytie, cataracte, glaucome, DMLA, dégénérescence maculaire, perte de vision, voir sans lunettes, lire sans lunettes, sécheresse oculaire, yeux secs, mouches volantes
M: lunettes de lecture, vue(B), vision(B), ophtalmologue
I: lutéine, zéaxanthine, myrtille, astaxanthine
-: lunettes de soleil, monture, vision d'entreprise, vision stratégique, vision nocturne
C: "vision floue", "baisse de la vue", presbytie, cataracte, DMLA, "fatigue oculaire", "yeux secs"

@niche audicao_zumbido
@lang fr
@key -
F: acouphènes, acouphène, sifflements dans les oreilles, bourdonnements d'oreilles, bourdonnement dans les oreilles, oreilles qui sifflent, oreille qui siffle, perte auditive, perte d'audition, baisse de l'audition, surdité, malentendant, hyperacousie
M: vertiges, labyrinthite, otite(B)
B: appareil auditif, aides auditives, prothèse auditive
-: casque audio, écouteurs bluetooth, enceinte bluetooth
C: acouphènes, "sifflements dans les oreilles", "bourdonnements d'oreilles", "perte auditive", surdité, "oreilles qui sifflent"

@niche memoria_cognicao
@lang fr
@key -
F: perte de mémoire, troubles de la mémoire, trous de mémoire, problèmes de mémoire, brouillard mental, brouillard cérébral, oublis fréquents, maladie d'Alzheimer, Alzheimer, démence, déclin cognitif, manque de concentration, difficultés de concentration, booster la mémoire, améliorer la mémoire, nootropique
M: mémoire(B), concentration(B), clarté mentale, fatigue mentale
I: ginkgo biloba, bacopa, bacopa monnieri, crinière de lion, hericium, phosphatidylsérine, citicoline
-: carte mémoire, mémoire vive, clé USB, mémoire de fin d'études, devoir de mémoire
C: "perte de mémoire", "trous de mémoire", "brouillard mental", Alzheimer, "déclin cognitif", "troubles de la mémoire"

@niche sono_ansiedade
@lang fr
@key insonia
F: insomnie, insomnies, troubles du sommeil, problèmes de sommeil, je n'arrive pas à dormir, mal dormir, réveils nocturnes, se réveiller la nuit, réveillé à 3h du matin, sommeil profond, mieux dormir, s'endormir rapidement, s'endormir facilement, sommeil réparateur, nuits blanches, se réveiller fatigué
M: sommeil(B), dormir(B), fatigue chronique, endormissement
T: astuce pour dormir, rituel du soir, rituel du coucher, méthode militaire pour s'endormir, respiration 4-7-8, boisson avant de dormir
R: zolpidem, stilnox, donormyl, somnifère
I: mélatonine, magnésium, bisglycinate de magnésium, passiflore, valériane, camomille, mélisse, L-théanine, tryptophane, CBD, aubépine
C: insomnie, "troubles du sommeil", "mieux dormir", "réveils nocturnes", "sommeil profond", mélatonine
@key ansiedade_estresse
F: anxiété, angoisse, crise d'angoisse, crises d'angoisse, crise d'anxiété, attaques de panique, stress chronique, stress(M), burn-out, épuisement nerveux, nervosité, ruminations, cortisol élevé, charge mentale(M)
R: xanax, lexomil, anxiolytique
I: ashwagandha, rhodiola, safran, griffonia
C: anxiété, "crise d'angoisse", "attaques de panique", burn-out, ashwagandha
@key -
-: matelas, oreiller, sommier, literie, test de stress, stress hydrique

@niche ronco_apneia
@lang fr
@key -
F: ronflement, ronflements, ronfler, il ronfle, arrêter de ronfler, apnée du sommeil, apnées du sommeil, anti-ronflement, dilatateur nasal, orthèse anti-ronflement, gouttière anti-ronflement, mentonnière anti-ronflement, SAOS
T: bande buccale, mouth tape, scotch sur la bouche
C: ronflement, "apnée du sommeil", "anti-ronflement", "arrêter de ronfler", ronfler, "dilatateur nasal"

@niche dentes_halito
@lang fr
@key gengiva
F: gingivite, saignement des gencives, gencives qui saignent, gencives qui se rétractent, gencives enflammées, déchaussement des dents, déchaussement dentaire, parodontite, parodontose, dent qui bouge, dents qui bougent, récession gingivale, gencives(M), gencive(M)
C: gingivite, "gencives qui saignent", "déchaussement des dents", parodontite
@key halito
F: mauvaise haleine, haleine fétide, halitose, mauvaise odeur de la bouche
C: "mauvaise haleine", halitose
@key clareamento
F: blanchiment dentaire, blanchiment des dents, blanchir les dents, dents jaunes, dents blanches, dents plus blanches
M: kit de blanchiment, bandes blanchissantes, charbon pour les dents
C: "blanchiment dentaire", "dents jaunes"
@key -
-: dents de scie, roue dentée, dentifrice pour chien, os à mâcher

@niche vicios
@lang fr
@key cigarro
F: arrêter de fumer, arrêter la cigarette, sevrage tabagique, envie de fumer, addiction à la cigarette, dépendance au tabac, arrêter de vapoter, arrêter la vapoteuse, stop tabac
R: patch nicotinique, substituts nicotiniques, champix, varénicline
C: "arrêter de fumer", "sevrage tabagique", "arrêter la cigarette", "stop tabac"
@key alcool
F: arrêter de boire, arrêter l'alcool, addiction à l'alcool, dépendance à l'alcool, alcoolisme, sevrage alcoolique, envie d'alcool, boire moins
R: baclofène, selincro
C: "arrêter de boire", "arrêter l'alcool", alcoolisme

# =====================================================================
# FR. Formato
# =====================================================================
@dim formato
@lang fr
@key capsula
F: gélule, gélules, capsule, capsules, comprimé, comprimés, pilule, pilules, flacon, complément alimentaire, compléments alimentaires
@key gotas
F: gouttes, compte-gouttes, sublingual, teinture mère
@key gummy
F: gummies, gomme, gommes, bonbons gélifiés
@key cha
F: tisane, infusion, thé, sachet de thé
@key po_sache
F: poudre, sachet, sachets, shake, boisson en poudre, stick
@key spray
F: spray, vaporisateur, brumisateur
@key gel_creme
F: gel, crème, pommade, lotion, baume, onguent
@key oleo_serum
F: huile, sérum, lotion capillaire, tonique
@key adesivo
F: patch, patchs
@key shampoo
F: shampoing, shampooing
@key caneta_injecao
F: stylo injecteur, injection, piqûre, injection hebdomadaire
@key aparelho
F: appareil, pompe à vide, extenseur, casque laser, casquette laser, appareil à lumière rouge, masseur, dermaroller
@key protocolo_programa
F: protocole, méthode, programme, guide, ebook, e-book, défi, plan alimentaire, recette en vidéo, cours en ligne
@key telemedicina
F: téléconsultation, consultation en ligne, médecin en ligne, ordonnance en ligne, ordonnance sans rendez-vous
@key procedimento
F: greffe, implant, intervention, clinique, chirurgie, opération

# =====================================================================
# FR. Gancho
# =====================================================================
@dim gancho
@lang fr
@key segredo_revelado
F: secret, astuce, découverte, révélé, ce qu'on ne vous dit pas, ce que les médecins ne vous disent pas, les médecins détestent, ils ne veulent pas que vous sachiez, on vous cache, l'industrie pharmaceutique
@key mecanismo_unico
F: la vraie cause, la cause profonde, ce n'est pas votre faute, la véritable raison, débloque
@key receita_caseira
F: recette, mélange, cuillère, avant de dormir, avant de se coucher, à jeun, fait maison, ingrédient de cuisine, remède de grand-mère, remède naturel
@key autoridade_medica
F: découvert par un médecin, un médecin révèle, médecin révèle, urologue, dermatologue, endocrinologue, nutritionniste, spécialiste, docteur, professeur, chercheurs, scientifiques
@key noticia
F: urgent, flash info, exclusif, reportage, vient d'être, dernière minute, révélation choc
@key celebridade
F: Michel Cymes, Jean-Pierre Pernaut, Laurent Delahousse, Karine Le Marchand, Jean-Michel Cohen, Frédéric Saldmann, Patrick Sébastien, Jamel Debbouze
@key vergonha_relacionamento
F: honte, gênant, votre femme, votre compagne, votre mari, humiliation, elle va vous quitter
@key medo_risco
F: avant qu'il ne soit trop tard, danger, alerte, attention, ça peut être grave
@key idade
F: après 40 ans, après 50 ans, après 60 ans, plus de 50 ans, passé 50 ans
@key rapidez
F: en 7 jours, en 30 jours, en quelques minutes, résultats rapides, du jour au lendemain, en une nuit
@key natural
F: 100% naturel, naturel, sans effets secondaires, sans médicament, sans chirurgie, sans ordonnance
@key prova_social
F: des milliers d'hommes, des milliers de femmes, témoignage, témoignages, vrais résultats, avis clients
@key antes_depois
F: avant/après, avant et après, photos avant après
@key urgencia_saida
F: cette vidéo sera supprimée, regardez avant qu'elle soit supprimée, bientôt retirée, derniers exemplaires

# =====================================================================
# FR. Oferta
# =====================================================================
@dim oferta
@lang fr
@key kit
F: achetez 3 recevez 5, 2 achetés 1 offert, 1 acheté 1 offert, cure complète, cure de 3 mois, lot de 3, meilleure offre
@key pague_na_entrega
F: payez à la livraison, payer à la réception, paiement à la réception, paiement en espèces à la livraison
C: "payez à la livraison", "paiement à la réception"
@key garantia
F: satisfait ou remboursé, garantie satisfait ou remboursé, garantie 30 jours, garantie 90 jours, remboursement intégral, sans risque
@key frete_gratis
F: livraison gratuite, livraison offerte, frais de port offerts
@key desconto
F: réduction, remise, promo, promotion, prix spécial, code promo, soldes
@key brinde
F: cadeau offert, en cadeau, bonus offert
@key assinatura
F: abonnement, sans engagement, livraison chaque mois
@key estoque_limitado
F: stock limité, derniers stocks, aujourd'hui seulement, offre limitée, quantités limitées

# =====================================================================
# FR. Público
# =====================================================================
@dim publico
@lang fr
@key homem
F: homme, hommes, masculin
@key mulher
F: femme, femmes, féminin
@key 40_mais
F: après 40 ans, plus de 40 ans
@key 60_mais
F: seniors, personnes âgées, troisième âge, retraités
@key diabetico
F: diabétique, diabétiques
@key pos_parto
F: post-partum, après l'accouchement, après la grossesse
@key menopausa
F: ménopause, ménopausée
@key jovem
F: jeune, jeunes

# =====================================================================
# FR. Bandeiras de risco
# =====================================================================
@dim risco
@lang fr
@key remedio_modificador
F: naturel, fait maison, du pauvre, alternative, remplace, substitut, version naturelle, sans ordonnance
@key glp1
F: stylo minceur, injection minceur, piqûre minceur, stylo amaigrissant
@key promessa_cura
F: guérir, guérison, guérison définitive, élimine pour toujours, éliminer définitivement, inverser, jetez vos médicaments, remplace vos médicaments
@key selo_orgao
F: approuvé par l'ANSM, validé par l'ANSM, cliniquement prouvé, scientifiquement prouvé, approuvé par les médecins
@key autoridade_medica
F: Institut Pasteur, Pitié-Salpêtrière, Inserm, CNRS, Académie de médecine
@key noticia_falsa
F: TF1, France 2, BFMTV, ^M6, France Info, Le Parisien, Le Figaro, 20 Minutes, Sept à Huit, Envoyé spécial
@key celebridade
F: Michel Cymes, Jean-Pierre Pernaut, Laurent Delahousse, Karine Le Marchand, Jean-Michel Cohen, Frédéric Saldmann, Patrick Sébastien, Jamel Debbouze

# =====================================================================
# FR. Tipo de funil
# =====================================================================
@dim funil
@lang fr
@key whatsapp
F: écrivez-nous sur WhatsApp, commandez sur WhatsApp, contactez-nous sur WhatsApp
@key cod_form
F: formulaire de commande, remplissez le formulaire
@key vsl
F: regardez la vidéo, regardez cette vidéo, regardez jusqu'à la fin
@key quiz
F: quiz, faites le test, question 1 sur, répondez aux questions
M: découvrez
@key telemedicina
F: téléconsultation en ligne, ordonnance délivrée en ligne
"""
