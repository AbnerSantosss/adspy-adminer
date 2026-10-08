"""Termos de busca em português para achar um produto parecido no Brasil (Shopee, Mercado Livre).

Usado pela seção "Semelhante no Brasil" do produto. Tudo por regra, sem IA e sem chamar a
Shopee: o app só monta termos a partir do título do produto e da página de venda e devolve
os links de busca. Quem escolhe o produto parecido é o usuário, à mão.
"""

from __future__ import annotations

import re
import unicodedata
from urllib.parse import quote

SHOPEE_SEARCH = "https://shopee.com.br/search?keyword="
MERCADO_LIVRE_SEARCH = "https://lista.mercadolivre.com.br/"
MAX_TERMOS = 5
MAX_PALAVRAS = 6

# "Nome do produto | Loja", "Nome – Loja", "Nome - 50% OFF"
_SEPARADOR = re.compile(r"\s+[|\-–—•·:]+\s+|\s*\|\s*")
_PRECO = re.compile(r"(r\$|us\$|\$|€|£)\s*\d[\d.,]*|\d[\d.,]*\s*%\s*(off|de desconto|desconto)?")
_NAO_LETRA = re.compile(r"[^a-z0-9àáâãçéêíóôõúñü\s]")
_ESPACOS = re.compile(r"\s+")

# palavras de propaganda e de loja que não ajudam a achar o produto
RUIDO = {
    "frete", "grátis", "gratis", "oferta", "promoção", "promocao", "promo", "desconto", "off",
    "compre", "compra", "agora", "hoje", "só", "so", "apenas", "último", "ultimo", "últimas",
    "ultimas", "unidades", "original", "oficial", "loja", "store", "shop", "novo", "nova",
    "lançamento", "lancamento", "exclusivo", "exclusiva", "garantia", "pague", "entrega",
    "envio", "free", "shipping", "sale", "deal", "official", "new", "best", "seller",
    "bestseller", "premium", "limited", "offer", "today", "only", "buy", "get", "now", "hot",
    "viral", "tiktok", "instagram", "the", "and", "for", "with", "your", "you", "our", "of",
    "to", "in", "on", "is", "are", "a", "an", "de", "da", "do", "das", "dos", "para", "com",
    "e", "o", "os", "as", "um", "uma", "por", "em", "no", "na", "nos", "nas", "y", "la", "el",
    "los", "las", "del", "con", "envío", "pago", "contra", "descuento", "x", "pcs", "pc",
    "un", "unid", "unids",
}

# tradução simples inglês/espanhol → português (frases antes de palavras soltas)
TRADUCOES: dict[str, str] = {
    "posture corrector": "corretor postural",
    "corrector de postura": "corretor postural",
    "knee brace": "joelheira",
    "knee sleeve": "joelheira",
    "back brace": "cinta lombar",
    "waist trainer": "cinta modeladora",
    "shapewear": "cinta modeladora",
    "hair growth": "crescimento capilar",
    "hair loss": "queda de cabelo",
    "hair removal": "depilador",
    "hair straightener": "chapinha",
    "hair dryer": "secador de cabelo",
    "curling iron": "modelador de cachos",
    "wireless earbuds": "fone bluetooth",
    "earbuds": "fone bluetooth",
    "headphones": "fone de ouvido",
    "auriculares": "fone de ouvido",
    "audífonos": "fone de ouvido",
    "bluetooth speaker": "caixa de som bluetooth",
    "smart watch": "relógio inteligente",
    "smartwatch": "relógio inteligente",
    "reloj inteligente": "relógio inteligente",
    "phone holder": "suporte para celular",
    "car phone holder": "suporte veicular celular",
    "phone case": "capa de celular",
    "charger": "carregador",
    "cargador": "carregador",
    "power bank": "carregador portátil",
    "led light": "luz led",
    "led strip": "fita led",
    "night light": "luminária noturna",
    "massage gun": "massageador elétrico",
    "massager": "massageador",
    "masajeador": "massageador",
    "foot massager": "massageador de pés",
    "neck massager": "massageador cervical",
    "eye mask": "máscara de dormir",
    "sleep mask": "máscara de dormir",
    "pillow": "travesseiro",
    "almohada": "travesseiro",
    "blanket": "cobertor",
    "water bottle": "garrafa de água",
    "lunch box": "marmita",
    "air fryer": "air fryer",
    "frying pan": "frigideira",
    "sartén": "frigideira",
    "knife set": "jogo de facas",
    "vegetable chopper": "cortador de legumes",
    "cleaning brush": "escova de limpeza",
    "vacuum cleaner": "aspirador",
    "aspiradora": "aspirador",
    "mop": "mop",
    "trapeador": "mop",
    "organizer": "organizador",
    "storage box": "caixa organizadora",
    "shoe rack": "sapateira",
    "dog": "cachorro",
    "perro": "cachorro",
    "puppy": "filhote cachorro",
    "cat": "gato",
    "pet": "pet",
    "mascota": "pet",
    "dog bed": "cama para cachorro",
    "dog toy": "brinquedo para cachorro",
    "pet brush": "escova para pet",
    "pet hair remover": "removedor de pelos pet",
    "baby": "bebê",
    "bebé": "bebê",
    "toy": "brinquedo",
    "juguete": "brinquedo",
    "kids": "infantil",
    "niños": "infantil",
    "stroller": "carrinho de bebê",
    "sneakers": "tênis",
    "zapatillas": "tênis",
    "shoes": "sapato",
    "zapatos": "sapato",
    "sandals": "sandália",
    "boots": "bota",
    "dress": "vestido",
    "jacket": "jaqueta",
    "t-shirt": "camiseta",
    "shirt": "camisa",
    "pants": "calça",
    "leggings": "legging",
    "bra": "sutiã",
    "sostén": "sutiã",
    "socks": "meias",
    "backpack": "mochila",
    "handbag": "bolsa",
    "bolso": "bolsa",
    "wallet": "carteira",
    "watch": "relógio",
    "reloj": "relógio",
    "sunglasses": "óculos de sol",
    "gafas de sol": "óculos de sol",
    "glasses": "óculos",
    "necklace": "colar",
    "bracelet": "pulseira",
    "earrings": "brincos",
    "ring": "anel",
    "serum": "sérum",
    "face cream": "creme facial",
    "anti aging": "antirrugas",
    "anti-aging": "antirrugas",
    "antiarrugas": "antirrugas",
    "wrinkle": "rugas",
    "dark spots": "manchas",
    "eyelash": "cílios",
    "lash": "cílios",
    "nail": "unha",
    "lipstick": "batom",
    "makeup": "maquiagem",
    "maquillaje": "maquiagem",
    "perfume": "perfume",
    "teeth whitening": "clareador dental",
    "blanqueador dental": "clareador dental",
    "electric toothbrush": "escova de dente elétrica",
    "resistance band": "faixa elástica",
    "yoga mat": "tapete de yoga",
    "dumbbell": "halter",
    "jump rope": "corda de pular",
    "drill": "furadeira",
    "taladro": "furadeira",
    "screwdriver": "chave de fenda",
    "tool set": "jogo de ferramentas",
    "garden hose": "mangueira de jardim",
    "car": "carro",
    "coche": "carro",
    "windshield": "para-brisa",
    "dash cam": "câmera veicular",
    "insoles": "palmilha",
    "plantillas": "palmilha",
    "posture": "postura",
    "wireless": "sem fio",
    "inalámbrico": "sem fio",
    "portable": "portátil",
    "portátil": "portátil",
    "mini": "mini",
    "electric": "elétrico",
    "eléctrico": "elétrico",
    "rechargeable": "recarregável",
    "recargable": "recarregável",
    "foldable": "dobrável",
    "plegable": "dobrável",
    "magnetic": "magnético",
    "silicone": "silicone",
    "stainless steel": "inox",
    "waterproof": "à prova d'água",
    "men": "masculino",
    "women": "feminino",
    "hombre": "masculino",
    "mujer": "feminino",
    "set": "kit",
    "kit": "kit",
}
_TRADUCOES_ORDENADAS = sorted(TRADUCOES.items(), key=lambda kv: -len(kv[0]))
_TRADUCAO_RE = re.compile(
    r"(?<![a-z0-9àáâãçéêíóôõúñü])("
    + "|".join(re.escape(k) for k, _ in _TRADUCOES_ORDENADAS)
    + r")(?![a-z0-9àáâãçéêíóôõúñü])"
)


def _sem_acento(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )


def limpar_titulo(titulo: str | None) -> str:
    """Tira nome da loja, preço, emoji e palavras de propaganda. Devolve minúsculo."""
    if not titulo:
        return ""
    partes = [p.strip() for p in _SEPARADOR.split(titulo) if p and p.strip()]
    if not partes:
        return ""
    # a primeira parte costuma ser o produto; se for curta demais, fica a parte mais longa
    base = partes[0] if len(partes[0].split()) >= 2 else max(partes, key=len)
    texto = base.lower()
    texto = _PRECO.sub(" ", texto)
    texto = _NAO_LETRA.sub(" ", texto)
    palavras = [p for p in _ESPACOS.split(texto) if p and p not in RUIDO and len(p) > 1]
    return " ".join(palavras[:MAX_PALAVRAS])


def traduzir(texto: str) -> str:
    """Troca palavras e frases em inglês/espanhol pelas equivalentes em português."""
    if not texto:
        return ""
    return _ESPACOS.sub(" ", _TRADUCAO_RE.sub(lambda m: TRADUCOES[m.group(1)], texto)).strip()


def links(termo: str) -> dict[str, str]:
    termo = termo.strip()
    return {
        "term": termo,
        "shopee_url": SHOPEE_SEARCH + quote(termo),
        "mercado_livre_url": MERCADO_LIVRE_SEARCH + quote(_sem_acento(termo).replace(" ", "-")),
    }


def brazil_terms(
    title: str | None, landing_title: str | None = None, niche: str | None = None
) -> list[dict[str, str]]:
    """Até 5 termos de busca, do mais completo ao mais curto, cada um com os links."""
    candidatos: list[str] = []
    for fonte in (title, landing_title):
        base = limpar_titulo(fonte)
        if not base:
            continue
        traduzido = traduzir(base)
        candidatos.append(traduzido)
        palavras = traduzido.split()
        if len(palavras) > 3:
            candidatos.append(" ".join(palavras[:3]))
        if len(palavras) > 2:
            candidatos.append(" ".join(palavras[:2]))
    if niche and niche.strip():
        candidatos.append(niche.strip().lower())
    vistos: dict[str, None] = {}
    for c in candidatos:
        c = c.strip()
        if c and c not in vistos:
            vistos[c] = None
    return [links(t) for t in list(vistos)[:MAX_TERMOS]]
