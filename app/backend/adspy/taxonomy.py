"""Taxonomia de produto e detecção de ruído (plano v4, T1): `classify(text, page_categories, url)`.

Devolve `{category, score, matched, is_noise, noise_reason, candidates}`:

- `category`: uma das categorias de produto de `CATEGORIES` (ou `outros`, quando nada casa com
  força suficiente). As categorias de ruído (`NOISE_CATEGORIES`) nunca viram `category`: elas
  só servem para decidir `is_noise`;
- `score` (0 a 1): força da categoria escolhida. Cresce com o número e o peso dos termos que
  casaram e com a categoria da página no Facebook, e cai quando outra categoria disputa;
- `matched`: os termos que casaram na categoria escolhida (sem acento, em minúsculas), mais
  `pagina:<categoria>` quando a categoria da página ajudou;
- `is_noise` / `noise_reason`: anúncio que não é produto para modelar (catálogo, serviço local,
  imóveis, finanças e apostas, infoproduto, link-lixo, página de serviço);
- `candidates`: até 3 `{category, score}` de produto, do mais forte para o mais fraco.

Como casa:
- texto normalizado: sem acento (NFKD), minúsculo, tudo que não é letra ou número vira espaço;
- termo casa por palavra inteira (`calvo` não casa dentro de `calvorio`); termo terminado em `*`
  é prefixo (`emagrec*` casa `emagrecer`, `emagrecimento`);
- pesos: forte 1,0, médio 0,6, fraco 0,3; cada termo conta uma vez. O texto extra (página de
  venda) vale `EXTRA_WEIGHT` do peso, porque costuma trazer o menu da loja inteira;
- termo negativo de uma categoria (ex.: `peso liquido` em emagrecimento) anula os termos dela
  que caem dentro do trecho negativo;
- a categoria precisa somar `MIN_RAW` (um termo médio, ou dois fracos) para ser escolhida.

Ruído:
- forte (sempre): catálogo dinâmico (`{{product.`), link-lixo (`clickbank.com/start`, login,
  cadastro, área do cliente) e aplicativo (link para loja de apps, link de instalação,
  plataforma de série ou livro por app, ou título de página da App Store/Google Play);
- por disputa: categoria de ruído (serviço local, imóveis, finanças/apostas, infoproduto) com
  score >= `NOISE_MIN` e mais forte que a melhor categoria de produto;
- fraco: página de serviço (Real Estate, Doctor, Medical Service, Education, Financial Service e
  parecidas) quando nenhuma categoria de produto chega a `STRONG_PRODUCT` ou quando o anúncio
  não leva a um site (só Instagram, WhatsApp ou sem link: é o consultório divulgando o
  atendimento). Assim, a página "Doctor" que leva à loja de um remédio para ereção continua
  sendo `desempenho_masculino`. Link para a raiz do domínio só é ruído sem categoria forte.
- link de plataforma de infoproduto (Hotmart, Kiwify, Eduzz...) soma `URL_BONUS` ao
  infoproduto.

Detalhes e decisões: [[plano-v4-inteligencia-de-oportunidades]] e [[auditoria-filtros-produtos]].
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from urllib.parse import urlsplit

from adspy.lexicon.static import with_lexicon

OUTROS = "outros"
STRONG, MEDIUM, WEAK = 1.0, 0.6, 0.3
EXTRA_WEIGHT = 0.5  # peso do texto da página de venda em relação ao texto do anúncio
PAGE_BONUS = 0.5  # categoria da página no Facebook que aponta para a categoria
MIN_RAW = 0.6  # soma mínima de pesos para escolher uma categoria de produto
NOISE_MIN = 0.45  # score mínimo de uma categoria de ruído para marcar ruído por disputa
NOISE_MIN_RAW = 1.0  # e soma mínima: um termo forte, ou dois médios
URL_BONUS = 1.0  # link de plataforma de infoproduto (Hotmart, Kiwify...) soma isso ao ruído
STRONG_PRODUCT = 0.5  # score de produto que segura o ruído fraco (página de serviço, raiz)
_K = 1.2  # curvatura do score: 1 - exp(-K * soma)

# Cada categoria: rótulo, termos por peso, negativos e, para as de ruído, `noise=True`.
# Termos escritos sem acento e em minúsculas (o texto é normalizado do mesmo jeito).
CATEGORIES: dict[str, dict] = {
    "desempenho_masculino": {
        "label": "Desempenho masculino",
        "strong": [
            "impotencia", "disfuncao eretil", "disfuncion erectil", "erectile dysfunction",
            "erecao", "erecoes", "ereccion", "erecciones", "erection*", "ejaculacao precoce",
            "eyaculacion precoz", "premature ejaculation", "male enhancement", "viagra",
            "tadalafil*", "sildenafil*", "desempenho masculino", "potencia masculina",
            "potencia sexual", "vigor masculino", "rendimiento masculino", "aumento peniano",
            "agrandamiento de pene", "penis enlargement", "libido", "testosterona",
            "testosterone", "prostata", "prostate", "na hora h", "azulzinho",
            "desempenho na cama", "sex drive",
        ],
        "medium": [
            "vida sexual", "apetite sexual", "desejo sexual", "deseo sexual", "saude masculina",
            "salud masculina", "mens health", "men s health", "estamina", "stamina",
            "energia masculina", "tribulus", "maca peruana", "vida intima",
        ],
        "weak": ["homens", "hombres", "na cama", "men over 40", "masculino"],
        "negative": [
            "sensacao de impotencia", "sentimento de impotencia", "impotencia diante",
            "sensacion de impotencia", "sentimiento de impotencia",
        ],
    },
    "calvicie": {
        "label": "Calvície e queda de cabelo",
        "strong": [
            "calvicie", "calvo", "calvos", "careca", "carecas", "queda de cabelo",
            "queda capilar", "queda dos fios", "cabelo ralo", "entradas no cabelo",
            "crescimento capilar", "crescimento do cabelo", "crescer cabelo", "tonico capilar",
            "minoxidil", "finasterid*", "alopecia", "caida del cabello", "caida de cabello",
            "crecimiento del cabello", "crecimiento capilar", "hair loss", "hair growth",
            "hair regrowth", "thinning hair", "balding", "baldness", "receding hairline",
            "barba falhada", "falhas na barba", "crescimento da barba", "crecimiento de barba",
            "beard growth", "antiqueda", "anticaida", "rogaine", "regaine",
        ],
        "medium": [
            "fortalecimento capilar", "couro cabeludo", "cuero cabelludo", "scalp", "foliculo*",
            "biotina", "biotin", "cabelo fraco", "fios mais fortes", "cabelo mais forte",
            "follicle*", "regrowth", "dht", "thicker hair", "cabelo mais grosso",
        ],
        "weak": ["barba", "beard", "capilar"],
        "negative": [],
    },
    "emagrecimento": {
        "label": "Emagrecimento",
        "strong": [
            "emagrec*", "perder peso", "perda de peso", "gordura abdominal", "gordura localizada",
            "seca barriga", "secar barriga", "barriga chapada", "perder barriga",
            "queimar gordura", "queima de gordura", "queima gordura", "inibidor de apetite",
            "termogenic*", "bajar de peso", "grasa abdominal", "quemar grasa",
            "quemador de grasa", "quema grasa", "adelgaz*", "lose weight", "weight loss",
            "belly fat", "fat burn*", "burn fat", "appetite suppressant", "ozempic",
            "mounjaro", "semaglutid*", "tirzepatid*", "sibutramina", "slimming", "cha secante",
            "reduzir medidas", "reducir medidas", "perder quilos", "perder kilos",
            "quilos a menos", "kilos menos",
        ],
        "medium": [
            "metabolismo", "metabolism", "saciedade", "saciedad", "keto", "cetogenic*",
            "dieta", "diet", "detox", "quilos", "kilos", "kg a menos", "lipo",
        ],
        "weak": ["barriga", "peso", "cintura", "abdomen", "panza", "magra", "magro"],
        "negative": [
            "peso liquido", "peso bruto", "peso neto", "peso do produto", "net weight",
            "weight capacity", "levantamento de peso", "suporta ate",
        ],
    },
    "beleza_skincare": {
        "label": "Beleza e skincare",
        "strong": [
            "skincare", "skin care", "serum facial", "acido hialuronico", "hyaluronic",
            "retinol", "antirrugas", "anti rugas", "antiarrugas", "anti idade", "antiidade",
            "anti aging", "antiaging", "rugas", "arrugas", "wrinkle*", "melasma",
            "manchas na pele", "manchas en la piel", "dark spots", "colageno", "collagen",
            "flacidez", "olheiras", "ojeras", "acne", "espinhas", "cravos", "clareador",
            "protetor solar", "protector solar", "sunscreen", "maquiagem", "maquillaje",
            "makeup", "batom", "labial", "lipstick", "rimel", "cilios", "pestanas",
            "eyelash*", "sobrancelha*", "cejas", "perfume*", "fragrancia", "fragrance",
            "celulite", "celulitis", "cellulite", "estrias", "stretch marks", "rejuvenesc*",
            "hidratante facial", "cuidados com a pele", "cuidado de la piel",
            "escova alisadora", "alisador*", "chapinha", "prancha de cabelo", "secador de cabelo",
            "frizz", "progressiva", "mascara capilar", "hidratacao capilar", "shampoo",
            "condicionador", "acondicionador", "conditioner", "hair care", "haircare",
        ],
        "medium": [
            "pele", "piel", "skin", "rosto", "facial", "beleza", "belleza", "beauty",
            "hidratante", "creme", "crema", "cream", "serum", "poros", "cosmetic*",
            "autocuidado", "esmalte", "unhas",
        ],
        "weak": ["linda", "bonita", "glow", "cabelo", "cabello", "hair", "fios"],
        "negative": ["piel sintetica", "pele sintetica"],
    },
    "saude_dor_articular": {
        "label": "Saúde, dor e articulações",
        "strong": [
            "dor no joelho", "dor nos joelhos", "dor nas articulacoes", "dores nas articulacoes",
            "dor articular", "dores articulares", "artrose", "artrite", "dor nas costas",
            "dor na coluna", "dor lombar", "nervo ciatico", "ciatico", "ciatica", "neuropatia",
            "neuropathy", "dolor de rodilla", "dolor articular", "dolor en las articulaciones",
            "dolor de espalda", "dolor lumbar", "artritis", "joint pain", "knee pain",
            "back pain", "neck pain", "sciatica", "arthritis", "hernia de disco",
            "fibromialgia", "fibromyalgia", "tendinite", "bursite", "fascite plantar",
            "esporao", "corretor postural", "corretor de postura", "corrector de postura",
            "posture corrector", "joelheira", "rodillera", "knee brace", "cinta lombar",
            "faja lumbar", "dor no ombro", "dor no pescoco", "dor cervical", "osteoporose",
            "reumatismo", "alivio da dor", "alivio del dolor", "pain relief",
        ],
        "medium": [
            "articulac*", "articulaciones", "joints", "coluna", "postura", "posture",
            "massageador*", "masajeador*", "massager", "inflamacao", "inflamacion",
            "cartilagem", "dores", "dolores", "pain",
        ],
        "weak": ["dor", "dolor", "joelho", "joelhos", "rodilla", "costas", "espalda", "knee"],
        "negative": ["pain point"],
    },
    "casa_utilidades": {
        "label": "Casa e utilidades",
        "strong": [
            "cozinha", "cocina", "kitchen", "panela*", "frigideira*", "sarten", "frying pan",
            "air fryer", "airfryer", "utensilio*", "organizador*", "organizer*", "decoracao",
            "decoracion", "home decor", "luminaria*", "cortina*", "tapete*", "lencol",
            "lencois", "colchao", "colchon", "mattress", "bedding", "limpeza", "limpieza",
            "cleaning", "aspirador*", "aspiradora*", "vacuum cleaner", "mop", "esfregao",
            "vassoura", "desengordurante", "tira manchas", "ferramenta*", "herramienta*",
            "furadeira", "parafusadeira", "taladro", "jardim", "jardinagem", "jardin",
            "garden", "mangueira", "lixeira", "escorredor", "potes hermeticos", "jogo de facas",
            "facas", "cuchillo*", "liquidificador", "licuadora", "blender", "cafeteira",
            "chaleira", "banheiro", "lavanderia", "varal", "cabide*", "prateleira*",
            "estante", "moveis", "muebles", "furniture", "umidificador", "humidificador",
            "humidifier", "ventilador", "aquecedor", "purificador", "utilidades domesticas",
            "lava loucas", "fogao", "geladeira", "microondas",
        ],
        "medium": [
            "casa", "hogar", "home", "lar", "cozinhar", "cocinar", "organizacao", "praticidade",
            "sofa", "cadeira", "silla", "mesa", "travesseiro*", "almohada*", "pillow*",
        ],
        "weak": ["dia a dia", "quarto", "sala"],
        "negative": [
            "casa de apostas", "casa propria", "casa a venda", "casas a venda", "home office",
            "home loan", "minha casa minha vida", "em casa", "en casa", "at home", "de casa",
            "trabalhar de casa", "trabalhe de casa", "trabalhar em casa", "work from home",
            "sala de aula",
        ],
    },
    "pet": {
        "label": "Pet",
        "strong": [
            "cachorro*", "caes", "cao", "cadela", "gato", "gatos", "gatinho*", "gatito*", "pet",
            "pets", "petisco*", "coleira*", "racao", "pulga*", "carrapato*", "arranhador",
            "caixa de areia", "perro*", "perrito*", "mascota*", "puppy", "puppies", "dog",
            "dogs", "cat", "cats", "kitten*", "flea*", "comedouro",
            "arenero", "rascador", "filhote*",
        ],
        "medium": [
            "tutor", "tutores", "focinho", "patinhas", "patitas", "paws", "latido", "bebedouro",
        ],
        "weak": ["animal", "animais", "animales", "animals"],
        "negative": [
            "gato hidraulico", "gatonet", "gato net", "garrafa pet", "botella pet", "pet bottle",
            "hot dog", "cachorro quente",
        ],
    },
    "fitness": {
        "label": "Fitness",
        "strong": [
            "treino*", "musculacao", "ganho de massa", "massa muscular", "whey", "creatina",
            "creatine", "pre treino", "pre workout", "elastico de treino", "faixa elastica",
            "entrenamiento", "gimnasio", "masa muscular", "workout*", "gym", "muscle*",
            "resistance band*", "fitness", "hipertrofia", "halter*", "mancuerna*",
            "dumbbell*", "kettlebell*", "gluteo*", "yoga", "pilates", "crossfit",
            "bicicleta ergometrica", "esteira ergometrica",
        ],
        "medium": [
            "academia", "exercicio*", "ejercicio*", "exercise*", "musculo*", "malhar",
            "proteina", "protein", "atleta", "athlete", "corrida", "running",
        ],
        "weak": ["abdominal", "corpo", "cuerpo", "body", "suplemento"],
        "negative": ["academia de idiomas", "academia de letras"],
    },
    "infantil": {
        "label": "Infantil e bebê",
        "strong": [
            "bebes", "crianca", "criancas", "infantil", "infantis", "brinquedo*", "fralda*",
            "mamadeira*", "chupeta*", "carrinho de bebe", "berco", "montessori", "nino", "ninos",
            "nina", "ninas", "juguete*", "baby", "babies", "toddler*", "kids", "toy", "toys",
            "stroller", "recem nascido*", "recien nacido*", "newborn", "enxoval", "gestante*",
            "gravida", "gravidez", "embarazo", "embarazada", "pregnancy", "pregnant",
            "amamentacao", "lactancia", "breastfeeding", "postpartum", "pos parto",
        ],
        "medium": [
            "bebe", "filho", "filhos", "filha", "filhas", "hijo", "hijos", "hija", "hijas",
            "mamae", "mamaes", "child", "children", "educativo",
        ],
        "weak": ["familia", "family", "escola", "escuela", "school", "mae", "maes"],
        "negative": ["baby face", "baby liss", "babyliss"],
    },
    "eletronicos_gadgets": {
        "label": "Eletrônicos e gadgets",
        "strong": [
            "fone de ouvido", "fones de ouvido", "fone bluetooth", "bluetooth",
            "carregador*", "cabo usb", "usb", "power bank", "powerbank", "smartwatch*",
            "relogio inteligente", "reloj inteligente", "smart watch", "caixa de som",
            "projetor", "proyector", "projector", "camera de seguranca", "camara de seguridad",
            "security camera", "drone*", "tablet*", "smartphone*", "gadget*", "auriculares",
            "inalambric*", "cargador*", "earbuds", "headphones", "wireless", "charger*",
            "speaker*", "lampada inteligente", "wifi", "wi fi", "controle remoto", "gamer",
            "videogame*", "iphone", "notebook", "laptop", "teclado", "microfone",
            "microfono", "microphone", "ring light", "tripe", "tripode", "tripod",
            "mini camera", "camera espia", "dashcam", "dash cam", "rastreador", "smart tv",
            "tv box", "eletronic*", "electronic*",
        ],
        "medium": [
            "celular*", "camera", "camara", "tecnologia", "tech", "bateria", "battery",
            "recarregavel", "recargable", "rechargeable", "sensor", "led", "gps", "android",
            "audifonos",
        ],
        "weak": ["digital", "inteligente", "smart"],
        "negative": ["pelo celular", "no celular", "do celular", "en tu celular"],
    },
    "moda_acessorios": {
        "label": "Moda e acessórios",
        "strong": [
            "tenis", "sapato*", "sandalia*", "camiseta*", "camisa*", "calca",
            "calcas", "saias", "vestido*", "jaqueta*", "legging*", "bolsa", "bolsas", "mochila*",
            "botas",
            "oculos de sol", "joia*", "colares", "pulseira*", "anel", "aneis",
            "brinco*", "zapatilla*", "zapato*", "bolso*", "sneaker*", "shoes", "dress",
            "dresses", "jacket*", "handbag*", "backpack*", "necklace*", "bracelet*",
            "earring*", "relogio", "relogios", "reloj", "relojes", "wristwatch", "moda",
            "fashion", "roupa*", "ropa", "lingerie", "sutia", "calcinha*", "cueca*",
            "cinta modeladora", "modelador*", "faja*", "shapewear", "waist trainer",
            "plus size", "chinelo*", "bermuda*", "blusa*", "falda*", "jeans",
            "chapeu", "cinto", "cintos", "cinturon", "pijama*", "meias", "calcetines", "socks",
            "vestuario", "bijuteria*", "acessorios", "accesorios", "accessories",
            "body shaper", "shaper", "boxer*", "calzon*", "panties", "underwear", "bras",
            "sunglasses", "gafas de sol", "lentes de sol", "billetera*", "carteira masculina",
        ],
        "medium": [
            "estilo", "elegante", "elegancia", "tamanho", "tamanhos", "talla", "tallas",
            "colecao", "coleccion", "collection", "outfit", "look", "conjunto*", "style",
            "colar", "bota", "saia", "oculos", "medias", "prendas",
        ],
        "weak": ["size", "veste", "usar"],
        "negative": [
            "bolsa de valores", "bolsa familia", "bolsa de estudo", "bolsas de estudo",
            "bota fora", "colar grau", "tenis de mesa", "oculos de grau", "oculos de leitura",
            "relogio inteligente", "reloj inteligente", "smart watch",
        ],
    },
    "sono_ansiedade": {
        "label": "Sono e ansiedade",
        "strong": [
            "insonia", "insomnio", "insomnia", "dormir melhor", "dormir bem", "dormir mejor",
            "sleep better", "fall asleep", "deep sleep", "sono profundo", "melatonina",
            "melatonin", "ansiedade", "ansiedad", "anxiety", "crise de panico",
            "ataque de panico", "panic attack", "ronco", "roncos", "ronquido*", "snoring",
            "antironco", "anti ronco", "antirronco", "noites mal dormidas", "calmante*",
            "estresse",
        ],
        "medium": [
            "dormir", "sleep", "relaxamento", "relajacion", "relax*", "tranquil*", "calma",
            "estres", "stress", "travesseiro*", "almohada*", "pillow*",
        ],
        "weak": ["sono", "sueno", "noite", "noche", "cansaco", "cansancio"],
        "negative": [],
    },
    "diabetes_glicemia": {
        "label": "Diabetes e glicemia",
        "strong": [
            "diabetes", "diabete", "diabetic*", "diabetico*", "diabetica*", "glicose",
            "glicemia", "acucar no sangue", "azucar en la sangre", "glucosa", "glucose",
            "blood sugar", "insulina", "insulin", "pre diabetes", "prediabetes",
            "hiperglicemia", "glicosimetro", "glucometro", "glucometer",
        ],
        "medium": [
            "pressao alta", "presion alta", "hipertensao", "hipertension", "hypertension",
            "colesterol", "cholesterol", "triglicer*", "metformin*", "pressao arterial",
            "presion arterial", "blood pressure",
        ],
        "weak": ["acucar", "azucar", "sugar"],
        "negative": ["sem acucar", "sin azucar", "sugar free", "zero acucar"],
    },
    "visao_audicao": {
        "label": "Visão e audição",
        "strong": [
            "visao embacada", "vista cansada", "enxergar melhor", "perda de visao", "catarata",
            "glaucoma", "degeneracao macular", "vision borrosa", "perdida de vision",
            "blurry vision", "eyesight", "vision loss", "macular degeneration",
            "zumbido no ouvido", "zumbido nos ouvidos", "zumbido en los oidos",
            "zumbido en el oido", "tinnitus", "perda auditiva", "perdida auditiva",
            "hearing loss", "ringing in your ears", "ringing in the ears", "aparelho auditivo",
            "aparelhos auditivos", "audifono", "hearing aid*", "surdez", "sordera", "deafness",
            "oculos de grau", "oculos de leitura", "reading glasses", "colirio", "miopia",
            "presbiopia", "astigmatismo", "gafas de aumento", "gafas de lectura",
            "lentes de leitura", "lentes de lectura",
        ],
        "medium": [
            "visao", "enxergar", "lentes", "audicao", "audicion", "hearing", "zumbido",
        ],
        "weak": ["olhos", "ojos", "eyes", "ears", "vision", "glasses", "ouvido*", "oido*"],
        "negative": [],
    },
    # ---------------------------------------------------------------- categorias de ruído
    "infoproduto": {
        "label": "Infoproduto",
        "noise": True,
        "strong": [
            "curso online", "cursos online", "curso gratuito", "ebook", "e book", "mentoria",
            "masterclass", "treinamento online", "aula gratuita", "aulas gratuitas",
            "aula ao vivo", "webinar", "workshop", "hotmart", "kiwify", "eduzz", "monetizze",
            "systeme io", "renda extra", "ganhar dinheiro", "ganar dinero", "make money",
            "work from home", "trabalhar em casa", "trabalhar de casa", "trabalhe de casa",
            "side hustle", "marketing digital", "infoproduto*", "inscricoes abertas",
            "inscreva se", "inscribete", "curso completo", "online course",
        ],
        "medium": [
            "curso", "cursos", "aula", "aulas", "clase", "clases", "course", "courses",
            "alunos", "alumnos", "students", "certificado", "afiliado*", "aprenda", "learn",
        ],
        "weak": ["metodo", "aprender", "vagas"],
        "negative": [],
    },
    "servico_local": {
        "label": "Serviço local",
        "noise": True,
        "strong": [
            "clinica", "clinicas", "clinic", "clinics", "dentista*", "dentist*", "odontolog*",
            "advogado*", "advocacia", "abogado*", "lawyer*", "attorney*", "agende sua consulta",
            "agende sua avaliacao", "agende seu horario", "agende ja", "agende agora",
            "marque sua consulta", "agenda tu cita", "agende una cita", "consultorio",
            "consulta medica", "atendimento presencial", "cirurgia*", "cirugia*", "surgery",
            "fisioterapia", "harmonizacao facial", "botox", "preenchimento labial",
            "depilacao a laser", "salao de beleza", "barbearia", "barberia", "restaurante",
            "restaurant", "pizzaria", "hamburgueria", "cardapio", "ifood", "rappi",
            "autoescola", "oficina mecanica", "nosso endereco", "visite nossa loja",
            "venha nos visitar", "imobiliaria", "imobiliarias",
        ],
        "medium": [
            "consulta", "avaliacao gratuita", "agende", "agendamento", "cita", "citas",
            "appointment", "atendimento", "especialista",
        ],
        "weak": ["dr", "dra", "medico", "medica", "doctor", "delivery"],
        "negative": [
            "sem cirurgia", "sem precisar de cirurgia", "sin cirugia", "without surgery",
            "no surgery", "avoid surgery", "avoiding surgery", "evite a cirurgia",
            "evitar a cirurgia", "sem consulta",
        ],
    },
    "imoveis": {
        "label": "Imóveis",
        "noise": True,
        "strong": [
            "imoveis", "imovel", "inmobiliaria", "minha casa minha vida", "real estate",
            "lancamento imobiliario", "corretor de imoveis", "apartamento a venda",
            "apartamentos a venda", "casa a venda", "casas a venda", "departamento en venta",
            "departamentos en venta", "casa en venta", "loteamento", "condominio fechado",
            "financiamento imobiliario", "aluguel", "alquiler", "for rent", "realtor",
            "metros quadrados",
        ],
        "medium": [
            "apartamento", "apartamentos", "departamento", "departamentos", "dormitorios",
            "quartos", "suites", "condominio", "m2",
        ],
        "weak": ["lote", "lotes", "planta", "terreno", "terrenos"],
        "negative": [],
    },
    "financas_apostas": {
        "label": "Finanças, crédito e apostas",
        "noise": True,
        "strong": [
            "emprestimo*", "prestamo*", "credito consignado", "consignado", "consorcio*",
            "limite de credito", "score de credito", "nome sujo", "limpar nome", "limpar seu nome",
            "negativado*", "renegociar dividas", "apostas", "aposta esportiva", "apuestas",
            "casa de apostas", "bet", "bets", "betano", "bet365", "cassino", "casino",
            "tigrinho", "fortune tiger", "aviator", "roleta", "sportsbook", "jackpot", "slots",
            "forex", "day trade", "criptomoeda*", "bitcoin", "seguro de vida", "seguro auto",
            "loan", "loans", "banco digital", "conta digital", "financiamento",
        ],
        "medium": ["juros", "trading", "investir"],
        "weak": ["credito", "dinheiro", "dinero", "money", "lucro", "renda", "investimento*"],
        "negative": ["cartao de credito", "tarjeta de credito", "credit card"],
    },
}

PRODUCT_CATEGORIES: tuple[str, ...] = tuple(
    k for k, v in CATEGORIES.items() if not v.get("noise")
) + (OUTROS,)
NOISE_CATEGORIES: tuple[str, ...] = tuple(k for k, v in CATEGORIES.items() if v.get("noise"))
LABELS: dict[str, str] = {k: v["label"] for k, v in CATEGORIES.items()} | {OUTROS: "Outros"}

# Categoria da página no Facebook (normalizada) -> categoria de produto que ela reforça.
# Casa por trecho: "health beauty" casa "Health/beauty" e "Health & Beauty".
PAGE_HINTS: dict[str, str] = {
    "urologist": "desempenho_masculino",
    "urologista": "desempenho_masculino",
    "health beauty": "beleza_skincare",
    "beauty": "beleza_skincare",
    "cosmetics": "beleza_skincare",
    "skin care": "beleza_skincare",
    "saude e beleza": "beleza_skincare",
    "electronics": "eletronicos_gadgets",
    "eletronicos": "eletronicos_gadgets",
    "computers": "eletronicos_gadgets",
    "mobile phone": "eletronicos_gadgets",
    "clothing": "moda_acessorios",
    "fashion": "moda_acessorios",
    "shoe": "moda_acessorios",
    "shoes": "moda_acessorios",
    "jewelry": "moda_acessorios",
    "jewellery": "moda_acessorios",
    "roupas": "moda_acessorios",
    "furniture": "casa_utilidades",
    "home decor": "casa_utilidades",
    "home garden": "casa_utilidades",
    "home improvement": "casa_utilidades",
    "kitchen": "casa_utilidades",
    "household": "casa_utilidades",
    "pet": "pet",
    "animal": "pet",
    "baby": "infantil",
    "kids": "infantil",
    "children": "infantil",
    "toy": "infantil",
    "toys": "infantil",
    "sports": "fitness",
    "sport": "fitness",
    "gym": "fitness",
    "fitness": "fitness",
    "optician": "visao_audicao",
    "hearing": "visao_audicao",
    "weight loss": "emagrecimento",
}

# Categorias de página que indicam serviço, não produto (ruído fraco).
NOISE_PAGE_HINTS: tuple[str, ...] = (
    "real estate", "imobiliaria", "inmobiliaria", "doctor", "medico", "medical service",
    "servicos medicos", "servicios medicos", "medical center", "centro medico", "hospital",
    "clinic", "clinica", "dentist", "dentista", "education", "educacao", "educacion",
    "school", "escola", "escuela", "college", "university", "universidade", "financial service",
    "servico financeiro", "servicios financieros", "bank", "banco", "insurance", "seguros",
    "lawyer", "advogado", "abogado", "law firm", "restaurant", "restaurante",
)

# Trecho de URL que nunca é página de produto (sempre ruído).
_JUNK_URL = re.compile(
    r"clickbank\.(?:com|net)/(?:start|signup|$)|"
    r"/(?:login|log-in|signin|sign-in|signup|sign-up|register|registro|cadastro|entrar|"
    r"account|minha-conta|my-account|mi-cuenta|wp-admin|wp-login\.php|auth)(?:[/?#.]|$)",
    re.IGNORECASE,
)
_CATALOG = re.compile(r"\{\{\s*product\.", re.IGNORECASE)
# Aplicativo: loja de apps, link de atribuição de instalação e plataformas de série ou livro
# por app. Não é produto físico para modelar (sempre ruído).
_APP_URL = re.compile(
    r"^https?://(?:[a-z0-9-]+\.)*(?:"
    r"itunes\.apple\.com|apps\.apple\.com|play\.google\.com|onelink\.me|adjust\.com|"
    r"adapty\.io|appsflyer\.com|app\.link|"
    r"blinkdrama\.life|hotsdrama\.com|reelshort\.com|mydramawave\.com|dramawavew2a\.com|"
    r"dramabox\.com|goodnovel\.com|goodshort\.com|buenovela\.com|pocketfm\.com|"
    r"netshort\.com|walk-fit\.io|betterme-[a-z0-9-]+\.com"
    r")(?:[/:?#]|$)|/market/(?:goodnovel|buenovela|goodshort|goodreels)/",
    re.IGNORECASE,
)
# Título que a própria loja de apps dá à página ("Nome - App Store", "Nome - Apps on Google Play").
_APP_TITLE = re.compile(
    r"[-–|]\s*app store\s*$|[-–|]\s*apps? (?:on|no|en) google play\s*$", re.IGNORECASE
)
# Plataformas de venda de infoproduto: link para elas soma `URL_BONUS` à categoria `infoproduto`.
_INFO_HOSTS = (
    "hotmart.com", "kiwify.com.br", "kiwify.app", "eduzz.com", "monetizze.com.br",
    "teachable.com", "kajabi.com", "udemy.com", "greenn.com.br",
)
_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def normalize(text: str | None) -> str:
    """Sem acento, minúsculo, só letras, números e um espaço entre palavras."""
    if not text:
        return ""
    sem_acento = unicodedata.normalize("NFKD", text)
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return _NON_ALNUM.sub(" ", sem_acento.lower()).strip()


@dataclass(frozen=True)
class _Matcher:
    regex: re.Pattern[str] | None
    exact: dict[str, float]  # termo normalizado -> peso
    prefixes: tuple[tuple[str, float], ...]  # (prefixo, peso), do mais longo ao mais curto
    negative: re.Pattern[str] | None

    def term_of(self, found: str) -> tuple[str, float] | None:
        if found in self.exact:
            return found, self.exact[found]
        for prefixo, peso in self.prefixes:
            if found.startswith(prefixo):
                return prefixo + "*", peso
        return None


def _alternation(termos: Iterable[tuple[str, bool]]) -> str:
    partes = []
    for termo, prefixo in sorted(termos, key=lambda t: -len(t[0])):
        corpo = r"\s".join(re.escape(p) for p in termo.split(" "))
        partes.append(corpo + (r"[a-z0-9]*" if prefixo else ""))
    return "|".join(partes)


def _bounded(alternation: str) -> re.Pattern[str] | None:
    if not alternation:
        return None
    return re.compile(rf"(?<![a-z0-9])(?:{alternation})(?![a-z0-9])")


def _build_matcher(spec: dict) -> _Matcher:
    exact: dict[str, float] = {}
    prefixes: dict[str, float] = {}
    termos: list[tuple[str, bool]] = []
    for tier, peso in (("strong", STRONG), ("medium", MEDIUM), ("weak", WEAK)):
        for bruto in spec.get(tier, []):
            prefixo = bruto.endswith("*")
            termo = normalize(bruto.rstrip("*"))
            if not termo:
                continue
            alvo = prefixes if prefixo else exact
            if termo in alvo:  # o mesmo termo em dois pesos fica com o maior
                alvo[termo] = max(alvo[termo], peso)
                continue
            alvo[termo] = peso
            termos.append((termo, prefixo))
    negativos = [(normalize(t), False) for t in spec.get("negative", []) if normalize(t)]
    return _Matcher(
        regex=_bounded(_alternation(termos)),
        exact=exact,
        prefixes=tuple(sorted(prefixes.items(), key=lambda kv: -len(kv[0]))),
        negative=_bounded(_alternation(negativos)),
    )


# Plano v5: as categorias ligadas ao léxico de nichos sensíveis somam os termos fortes e médios
# da semente (`adspy.lexicon.static.CATEGORY_LEXICON`); `CATEGORIES` fica como está.
_MATCHERS: dict[str, _Matcher] = {
    k: _build_matcher(with_lexicon(k, v)) for k, v in CATEGORIES.items()
}


def term_regex(terms: Iterable[str]) -> re.Pattern[str] | None:
    """Regex de palavra inteira para casar `terms` em texto já passado por `normalize`.

    Mesma regra da taxonomia: termo sem acento, `*` no fim é prefixo. None sem termos.
    """
    lista = []
    for bruto in terms:
        termo = normalize(bruto.rstrip("*"))
        if termo:
            lista.append((termo, bruto.endswith("*")))
    return _bounded(_alternation(lista))


def _hits(matcher: _Matcher, texto: str) -> dict[str, float]:
    """Termos (normalizados) que casaram no texto e o peso de cada um."""
    if not texto or matcher.regex is None:
        return {}
    bloqueado: list[tuple[int, int]] = []
    if matcher.negative is not None:
        bloqueado = [m.span() for m in matcher.negative.finditer(texto)]
    achados: dict[str, float] = {}
    for m in matcher.regex.finditer(texto):
        ini, fim = m.span()
        if any(a <= ini and fim <= b for a, b in bloqueado):
            continue
        termo = matcher.term_of(m.group(0))
        if termo is None:  # não acontece: o regex só casa termos conhecidos
            continue
        nome, peso = termo
        achados[nome] = max(achados.get(nome, 0.0), peso)
    return achados


def _as_texts(text: str | Iterable[str | None] | None) -> list[str]:
    if text is None:
        return []
    if isinstance(text, str):
        return [text]
    return [t for t in text if t]


def _score(raw: float, dominance: float) -> float:
    return round((1 - math.exp(-_K * raw)) * (0.5 + 0.5 * dominance), 3)


def _page_hints(page_categories: Iterable[str] | None) -> tuple[dict[str, str], str | None]:
    """(categoria de produto -> categoria de página que a reforça, página de serviço ou None)."""
    reforcos: dict[str, str] = {}
    servico: str | None = None
    for original in page_categories or []:
        if not original:
            continue
        norm = f" {normalize(original)} "
        for trecho, categoria in PAGE_HINTS.items():
            if f" {trecho} " in norm and categoria not in reforcos:
                reforcos[categoria] = original
        if servico is None and any(f" {t} " in norm for t in NOISE_PAGE_HINTS):
            servico = original
    return reforcos, servico


def is_root_url(url: str | None) -> bool:
    """Link para a raiz do domínio, sem caminho de produto (`https://loja.com/`)."""
    if not url:
        return False
    try:
        partes = urlsplit(url.strip())
    except ValueError:
        return False
    if not partes.netloc:
        return False
    return partes.path.strip("/") == "" and not partes.query


_SOCIAL_HOSTS = (
    "instagram.com", "facebook.com", "fb.com", "fb.me", "m.me", "wa.me", "whatsapp.com",
    "t.me", "linktr.ee", "tiktok.com", "youtube.com", "youtu.be",
)


def is_product_link(url: str | None) -> bool:
    """Link para um site (não rede social nem WhatsApp). Sem link: False."""
    if not url:
        return False
    try:
        host = (urlsplit(url.strip()).hostname or "").lower()
    except ValueError:
        return False
    if not host:
        return False
    return not any(host == h or host.endswith("." + h) for h in _SOCIAL_HOSTS)


def info_platform_of(url: str | None) -> str | None:
    """Domínio de plataforma de infoproduto do link (`hotmart.com`), ou None."""
    if not url:
        return None
    try:
        host = (urlsplit(url.strip()).hostname or "").lower()
    except ValueError:
        return None
    for dominio in _INFO_HOSTS:
        if host == dominio or host.endswith("." + dominio):
            return dominio
    return None


def is_junk_url(url: str | None) -> bool:
    """Link que nunca leva a um produto (ClickBank genérico, login, cadastro, área do cliente)."""
    return bool(url) and bool(_JUNK_URL.search(url.strip()))


def is_app_link(url: str | None) -> bool:
    """Link que leva a um aplicativo (loja de apps, instalação, série ou livro por app)."""
    return bool(url) and bool(_APP_URL.search(url.strip()))


def classify(
    text: str | Iterable[str | None] | None,
    page_categories: Iterable[str] | None = None,
    url: str | None = None,
    *,
    extra_text: str | Iterable[str | None] | None = None,
) -> dict:
    """Classifica um anúncio (ou produto) numa categoria e diz se é ruído. Ver o topo do módulo.

    `text`: texto do anúncio (corpo, título, descrição), um texto ou uma lista.
    `extra_text`: texto de apoio com peso menor (título e trecho da página de venda).
    """
    principais = _as_texts(text)
    extras = _as_texts(extra_text)
    catalogo = any(_CATALOG.search(t) for t in principais + extras)
    norm_principal = " | ".join(normalize(t) for t in principais)
    norm_extra = " | ".join(normalize(t) for t in extras)

    brutos: dict[str, float] = {}
    termos: dict[str, list[str]] = {}
    for chave, matcher in _MATCHERS.items():
        achados = dict(_hits(matcher, norm_principal))
        for t, p in _hits(matcher, norm_extra).items():
            achados[t] = max(achados.get(t, 0.0), p * EXTRA_WEIGHT)
        if achados:
            brutos[chave] = sum(achados.values())
            termos[chave] = sorted(achados, key=lambda t: (-achados[t], t))

    plataforma = info_platform_of(url)
    if plataforma:
        brutos["infoproduto"] = brutos.get("infoproduto", 0.0) + URL_BONUS
        termos.setdefault("infoproduto", []).insert(0, f"link:{plataforma}")

    reforcos, pagina_servico = _page_hints(page_categories)
    for chave, original in reforcos.items():
        brutos[chave] = brutos.get(chave, 0.0) + PAGE_BONUS
        termos.setdefault(chave, []).append(f"pagina:{original}")

    produto = sorted(
        ((k, v) for k, v in brutos.items() if k not in NOISE_CATEGORIES),
        key=lambda kv: (-kv[1], PRODUCT_CATEGORIES.index(kv[0])),
    )
    candidatos: list[dict] = []
    segundo = produto[1][1] if len(produto) > 1 else 0.0
    for i, (chave, raw) in enumerate(produto[:3]):
        rival = segundo if i == 0 else produto[0][1]
        dom = raw / (raw + rival) if raw + rival > 0 else 1.0
        candidatos.append({"category": chave, "score": _score(raw, dom)})

    categoria, score, casados = OUTROS, 0.0, []
    if produto and produto[0][1] >= MIN_RAW:
        categoria = produto[0][0]
        score = candidatos[0]["score"]
        casados = termos.get(categoria, [])
    melhor_produto = score

    motivo: str | None = None
    if catalogo:
        motivo = "Catálogo dinâmico ({{product.…}}), sem produto definido"
    elif is_junk_url(url):
        motivo = "Link não leva a um produto (login, cadastro ou página genérica)"
    elif is_app_link(url) or any(_APP_TITLE.search(t.strip()) for t in principais):
        motivo = "Aplicativo (link para loja de apps ou instalação)"
    else:
        ruido = sorted(
            ((k, v) for k, v in brutos.items() if k in NOISE_CATEGORIES),
            key=lambda kv: -kv[1],
        )
        if ruido:
            chave, raw = ruido[0]
            produto_raw = produto[0][1] if produto else 0.0
            s_ruido = _score(raw, raw / (raw + produto_raw) if raw + produto_raw else 1.0)
            if s_ruido >= NOISE_MIN and raw >= NOISE_MIN_RAW and raw > produto_raw:
                exemplos = ", ".join(termos[chave][:3])
                motivo = f"{LABELS[chave]} ({exemplos})"
        if motivo is None and pagina_servico and (
            melhor_produto < STRONG_PRODUCT or not is_product_link(url)
        ):
            motivo = f"Página de serviço ({pagina_servico})"
        if motivo is None and melhor_produto < STRONG_PRODUCT and is_root_url(url):
            motivo = "Link para a página inicial da loja, sem produto"

    return {
        "category": categoria,
        "score": score,
        "matched": casados,
        "is_noise": motivo is not None,
        "noise_reason": motivo,
        "candidates": candidatos,
    }
