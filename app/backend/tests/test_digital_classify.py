"""Classificador de produto digital (função pura): 4 línguas, ângulo e falsos positivos."""

from adspy.digital.classify import VERSION, classify_digital

SENSIVEL = {"status": "sensivel", "primary_niche": "emagrecimento", "concepts": [], "hooks": []}


def classificar(body="", title=None, link_url=None, landing=None, sensitive=None, language=None):
    return classify_digital(
        title=title, body=body, link_url=link_url, landing=landing, sensitive=sensitive,
        language=language,
    )


def test_versao_definida():
    assert VERSION >= 1


# ------------------------------------------------------------------ produto digital, 4 línguas

def test_portugues_ebook_de_receitas_na_hotmart():
    r = classificar(
        "Ebook com 50 receitas de gelatina para secar a barriga. Acesso imediato no seu e-mail!",
        link_url="https://pay.hotmart.com/X123",
        landing={"price": 19.9, "currency": "BRL", "info_platform": "Hotmart"},
    )
    assert r is not None
    assert r.origin == "digital"
    assert r.format == "receita"
    assert r.platform == "Hotmart"
    assert r.lang == "pt"
    assert r.ebook_score >= 70
    assert "Checkout na Hotmart" in r.signals
    assert any(s.startswith("Preço baixo") for s in r.signals)


def test_ingles_desafio_de_21_dias_em_pdf():
    r = classificar(
        "Join the 21-day challenge and get the full guide in PDF. Instant access for only $17!",
        link_url="https://example.com/challenge",
    )
    assert r is not None
    assert r.origin == "digital"
    assert r.format == "desafio"
    assert r.lang == "en"
    assert r.price == 17
    assert r.currency == "USD"


def test_espanhol_recetario_descarga_inmediata():
    r = classificar(
        "¿Pan sin gluten que sí queda rico? En este recetario te comparto 40 recetas de panes "
        "y masas. Descarga inmediata.",
        link_url="https://pay.kiwify.com.br/abc",
    )
    assert r is not None
    assert r.origin == "digital"
    assert r.format == "receita"
    assert r.platform == "Kiwify"
    assert r.lang == "es"


def test_frances_defi_de_21_jours():
    r = classificar(
        "Rejoignez le défi de 21 jours pour retrouver votre énergie. Téléchargement immédiat "
        "du guide après le paiement.",
        link_url="https://monsite.fr/defi",
    )
    assert r is not None
    assert r.origin == "digital"
    assert r.format == "desafio"
    assert r.lang == "fr"


def test_idioma_do_criativo_tem_prioridade():
    r = classificar("Ebook com 30 receitas fáceis. Acesso imediato.", language="PT")
    assert r is not None
    assert r.lang == "pt"


def test_curso_de_renda_extra_entra_com_ebook_score_baixo_e_aviso():
    r = classificar(
        "Curso online completo: aprenda a ganhar dinheiro com trading e cripto. Acesso imediato.",
        link_url="https://pay.hotmart.com/K1",
    )
    assert r is not None
    assert r.origin == "digital"
    assert r.ebook_score <= 25
    assert any("renda extra" in s for s in r.signals)


def test_curso_com_video_aula_tem_ebook_score_menor_que_guia():
    guia = classificar("Guia prático em PDF para organizar a casa. Acesso imediato.")
    curso = classificar(
        "Curso online com videoaulas e mentoria para organizar a casa. Acesso imediato."
    )
    assert guia is not None and curso is not None
    assert guia.ebook_score > curso.ebook_score


# ------------------------------------------------------------------ ângulo (truque que vira ebook)

def test_angulo_pink_salt_trick_em_suplemento():
    r = classificar(
        "Doctors are stunned: this 10-second pink salt trick melts fat while you sleep. "
        "Watch the video before it's taken down.",
        link_url="https://getmitolyn.com/vsl",
        sensitive=SENSIVEL,
    )
    assert r is not None
    assert r.origin == "angulo"
    assert any("Ângulo" in s or "Fala em" in s for s in r.signals)


def test_angulo_astuce_du_sel_rose_em_frances():
    r = classificar(
        "L'astuce du sel rose de 10 secondes que les médecins ne veulent pas que vous sachiez.",
        link_url="https://exemple.fr/video",
        sensitive=SENSIVEL,
    )
    assert r is not None
    assert r.origin == "angulo"
    assert r.lang == "fr"


def test_angulo_truque_da_gelatina_com_conceito_sensivel():
    sens = {**SENSIVEL, "concepts": ["truques_receitas:receita_de_gelatina"]}
    r = classificar(
        "O truque da gelatina que está fazendo mulheres secarem a barriga em poucos dias.",
        link_url="https://loja.com/oferta",
        sensitive=sens,
    )
    assert r is not None
    assert r.origin == "angulo"


def test_truque_sem_classificacao_sensivel_nao_vira_angulo():
    r = classificar(
        "This 10-second pink salt trick melts fat while you sleep.",
        link_url="https://getmitolyn.com/vsl",
    )
    assert r is None or r.origin != "angulo"


# ------------------------------------------------------------------ falsos positivos (None)

def test_bula_farmaceutica_em_pdf_nao_e_digital():
    r = classificar(
        "Ask your doctor about Zepbound. Prescribing Information: https://pi.lilly.com/zepbound.pdf",
        link_url="https://zepbound.lilly.com",
    )
    assert r is None


def test_chuveiro_e_skincare_com_free_gifts_nao_e_digital():
    assert classificar(
        "Filtered shower head that removes chlorine. Order today and get 3 FREE GIFTS!",
        link_url="https://jolieshower.com",
    ) is None
    assert classificar(
        "Our best-selling serum is back. Free shipping + FREE GIFTS on orders over $50.",
        link_url="https://skincare-shop.com",
    ) is None


def test_podcast_e_episodio_nao_e_digital():
    r = classificar(
        "New episode out now: how we built a healthy morning routine. Listen on Apple Podcasts.",
        link_url="https://podcasts.apple.com/us/podcast/x/id123",
    )
    assert r is None


def test_masterclass_como_nome_de_episodio_nao_e_digital():
    r = classificar(
        "Episode 42 — Sleep Masterclass with Dr. Smith. Streaming now on all platforms.",
        link_url="https://open.spotify.com/episode/abc",
    )
    assert r is None


def test_loja_fisica_com_free_ebook_de_brinde_nao_e_digital():
    r = classificar(
        "Buy 2 bottles of our collagen capsules and get a FREE ebook with recipes. "
        "Free shipping today.",
        link_url="https://collagen-store.com/products/collagen",
    )
    assert r is None or (r.origin == "angulo" and r.score < 50)


def test_vaga_de_emprego_nao_e_digital():
    r = classificar(
        "Estamos contratando! Vaga para designer com experiência em ebooks e PDFs. "
        "Envie seu currículo.",
        link_url="https://empresa.com/vagas",
    )
    assert r is None


def test_webinar_b2b_de_agencia_nao_e_digital():
    r = classificar(
        "Free webinar: how to scale your agency to $100k/month with B2B lead generation.",
        link_url="https://agencyscale.com/webinar",
    )
    assert r is None


def test_clickbank_com_frascos_sem_formato_nao_e_digital():
    r = classificar(
        "Order 6 bottles today and save 50%. 60-day money back guarantee.",
        link_url="https://hop.clickbank.net/?affiliate=x&vendor=y",
    )
    assert r is None or r.origin == "angulo"
    assert r is None or r.platform is None


def test_clickbank_com_ebook_em_pdf_e_digital():
    r = classificar(
        "Get the complete guide in PDF with the 21-day meal plan. Instant access.",
        link_url="https://hop.clickbank.net/?affiliate=x&vendor=y",
    )
    assert r is not None
    assert r.origin == "digital"
    assert r.platform == "ClickBank"
