"""Detecção leve do idioma do texto do criativo (plano v3, A-08). Sem IA e sem biblioteca.

Conta palavras muito comuns de cada idioma. Texto curto ou empatado devolve None ("sem dado"),
nunca um palpite.
"""

from __future__ import annotations

import re

LANGUAGES: dict[str, str] = {
    "pt": "Português",
    "es": "Espanhol",
    "en": "Inglês",
    "it": "Italiano",
    "de": "Alemão",
    "fr": "Francês",
}

_WORDS: dict[str, frozenset[str]] = {
    "pt": frozenset(
        "você voce não nao para com uma seu sua mais já agora só frete grátis "
        "entrega compre aproveite garanta está são também tambem até pelo pela "
        "isso muito quando hoje promoção promocao desconto melhor nosso nossa clique "
        "saiba receba pague apenas ainda mas dos das um em do da os as "
        "unidades últimas receber todo".split()
    ),
    "es": frozenset(
        "usted tú los las una para con más ahora solo sólo envío envio entrega "
        "compra aprovecha está son también tambien hasta por esto muy cuando hoy días "
        "oferta descuento mejor nuestro nuestra haz clic recibe paga el la y en del al "
        "unidades últimas piezas pago contra recibir tiempo limitado garantía garantia "
        "pero sin sus tu pedido".split()
    ),
    "en": frozenset(
        "the and you your for with this that from have has are is was get our now only free "
        "shipping today off buy shop order limited stock money back guarantee seen on "
        "delivery cash more best new save just all not what when how will can out up it of to "
        "in we they their while supplies last".split()
    ),
    "it": frozenset(
        "il lo gli una per con più piu ora solo spedizione gratuita consegna acquista approfitta "
        "è sono anche fino questo molto quando oggi giorni offerta sconto migliore nostro nostra "
        "clicca ricevi e di che della dello alla pagamento ultimi pezzi non sei tuo tua".split()
    ),
    "de": frozenset(
        "der die das und für mit ein eine nicht jetzt nur kostenloser kostenlos versand "
        "lieferung kaufen ist sind auch bis dies sehr wenn heute tage angebot rabatt beste "
        "unser unsere klicken sie du dein deine nachnahme auf von zu im den dem wir ihr per "
        "zahlung sparen".split()
    ),
    "fr": frozenset(
        "le les une pour avec plus maintenant seulement livraison gratuite achetez profitez est "
        "sont aussi ce très quand aujourd hui jours offre réduction reduction "
        "meilleur notre votre vous cliquez recevez payez et des du au paiement dernières "
        "dernieres pièces pieces à pas nous sur dans".split()
    ),
}

_TOKEN_RE = re.compile(r"[a-zA-ZÀ-ÿ]+")
MIN_HITS = 3
MIN_MARGIN = 1.25  # o melhor idioma precisa bater o segundo por 25 %


def detect_language(*texts: str | None) -> str | None:
    """Idioma (`pt`, `es`, `en`, `it`, `de`, `fr`) ou None quando não dá para afirmar."""
    palavras = _TOKEN_RE.findall(" ".join(t for t in texts if t).lower())
    if len(palavras) < 3:
        return None
    pontos = {lang: sum(1 for p in palavras if p in vocab) for lang, vocab in _WORDS.items()}
    ordem = sorted(pontos.items(), key=lambda kv: (-kv[1], kv[0]))
    (melhor, n1), (_, n2) = ordem[0], ordem[1]
    if n1 < MIN_HITS or n1 < n2 * MIN_MARGIN:
        return None
    return melhor
