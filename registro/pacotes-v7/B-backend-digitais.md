# Pacote B — backend da seção "Produtos digitais"

Leia antes: `registro/pacotes-v7/00-regras-comuns.md`. Banco de testes: `adspy_test_b`.

## Objetivo
O usuário quer achar anúncios de produto que "dá para transformar em ebook e ganhar dinheiro só modelando o criativo". Dois tipos:
- `origin="digital"`: o anúncio já vende um produto digital (ebook, guia, PDF, receita, protocolo, desafio de N dias, plano, curso, planilha, app/quiz, áudio).
- `origin="angulo"`: o anúncio vende outra coisa (em geral suplemento de nicho sensível), mas o ângulo é um truque, receita ou ritual caseiro ("pink salt trick", "astuce du sel rose", "truque da gelatina") que cabe num ebook.

## Já pronto (NÃO editar; ler)
- Modelo `app/backend/adspy/models/digital.py` (`CreativeDigital`, tabela `creative_digital`, migração 0009 já aplicada).
- Contrato `app/backend/adspy/schemas/digital.py` — a resposta das rotas tem de sair EXATAMENTE nesses schemas (o frontend está sendo escrito em paralelo contra eles).
- `adspy.digital.tasks` já está em `HANDLER_MODULES`; as rotas são descobertas sozinhas (basta o arquivo ter `router`).

## Arquivos de saída (só estes)
- `app/backend/adspy/digital/__init__.py`
- `app/backend/adspy/digital/classify.py` — função pura, sem banco.
- `app/backend/adspy/digital/tasks.py` — tarefa `digital_classify` (`@register`).
- `app/backend/adspy/api/routes/digital.py` — `router = APIRouter(prefix="/digital", tags=["digital"])`.
- `app/backend/tests/test_digital_classify.py` e `app/backend/tests/test_api_digital.py`.

## Referências (leia só o trecho necessário)
- `adspy/models/creatives.py` (Creative, Product, LandingPage, Page), `adspy/models/sensitive.py` (CreativeSensitive).
- `adspy/api/routes/sensitive.py`, função da rota `/sensitive/offers`: é o modelo de como agrupar criativos por oferta (produto → senão página de venda), montar `ProductRef`, `OfferLanding`, miniatura, `price_brl`. Mesmos auxiliares em `adspy/api/routes/_shared.py`.
- `adspy/lexicon/backfill.py`: modelo de tarefa em lotes que se reenfileira, e de como enfileirar job. `adspy/jobs/handlers.py` linhas 1–50 para o `@register`.
- `adspy/lexicon/normalize.py`: `normalize_plain` (texto sem acento, minúsculo).
- `tests/conftest.py` e as primeiras ~150 linhas de `tests/test_api_sensitive.py`: como criar dados e usar `client`/`db_session`.

## classify.py
`classify_digital(*, title, body, link_url, landing: Mapping|None, sensitive: Mapping|None, language) -> DigitalResult | None` (dataclass com origin, format, score, ebook_score, lang, platform, price, currency, signals). `VERSION = 1`. Devolve None quando não é digital nem ângulo.
Sinais (pt, en, es, fr — escreva as quatro línguas):
- Palavra de formato no texto do anúncio ou no título/trecho da página: ebook/e-book/livre numérique, guia/guide/guía, PDF, receitas/recipes/recettes/recetas, protocolo/protocol/protocole, desafio de N dias / N-day challenge / défi de N jours / reto de N días, plano de N dias / meal plan / programme, método/méthode, curso/course/formation/masterclass, planilha/template/printable/workbook, app/quiz, audiobook/meditação guiada, "acesso imediato / instant access / accès immédiat / téléchargement / download".
- Plataforma de infoproduto no host do link ou na página (`landing.info_platform`): Hotmart, Kiwify, Eduzz, Monetizze, Braip, Cakto, PerfectPay, ClickBank, Digistore24, BuyGoods, Samcart, ThriveCart, Gumroad, Systeme.io, Kajabi, Teachable, Payhip, Stan Store, Podia. Atenção: ClickBank, Digistore24 e BuyGoods também vendem suplemento físico — plataforma sozinha não basta; sem palavra de formato e com sinal de frasco/cápsula/"bottles"/"gélules", não é digital.
- Falsos positivos medidos no banco, que precisam dar None: "Prescribing Information: https://...pdf" (farmacêutica), chuveiro/skincare com "FREE GIFTS", podcast ("podcasts.apple.com", "episode"), "masterclass" como nome de episódio, loja física com "free ebook" só de brinde (vira no máximo sinal fraco), vaga de emprego, webinar B2B/agência/"scale your agency". Curso de marketing/renda extra ("ganhar dinheiro online", "agência", "trader", "cripto") entra com `ebook_score` baixo e aviso nos sinais: o usuário quer saúde, bem-estar, casa, receita, relacionamento, finanças pessoais simples.
- `origin="angulo"`: precisa de `sensitive` com status `sensivel` e conceito/gancho de truque, receita ou ritual (campos `concepts`, `hooks`, `funnel_type` da classificação sensível; veja o que a tabela guarda com um SELECT) ou frase do tipo "N-second trick/ritual", "astuce de N secondes", "truque caseiro", "receita caseira", "remède de grand-mère", "truco casero".
- `ebook_score` (0–100): sobe com formato fácil de escrever (ebook, guia, receita, protocolo, plano, desafio, planilha = alto; curso, app, comunidade, áudio = baixo), preço baixo (até ~US$ 30 / R$ 100 / 30 €), conteúdo que não pede credencial médica; cai com vídeo-aula, mentoria, assinatura, software.
- `signals`: frases curtas em português, ex.: "Fala em 'guia em PDF'", "Checkout na Hotmart", "Preço baixo: US$ 17".
- Preço: use `landing.price`/moeda quando houver; senão regex simples no texto ($, R$, €, £).

## tasks.py
`@register("digital_classify")`, payload `{"after_id": 0, "batch": 2000, "full": false}`: percorre criativos por id (keyset), junta página de venda e classificação sensível, chama `classify_digital`, faz upsert em `creative_digital` e apaga a linha de quem deixou de pontuar; reenfileira o próximo lote até acabar. `full=false` olha só criativo ainda não visto pela versão atual; para saber "já olhei e não pontuou" sem tabela nova, guarde o progresso em `settings` (chave `digital_classify`, ex.: `{"version":1,"last_id":N,"last_run_at":...}`). Exponha `enqueue_digital_classify(session, full=False) -> Job|None` (não enfileira se já houver um na fila/rodando) e `digital_status(session) -> dict` para a rota. Tem de aguentar ~130 mil criativos sem estourar memória (lotes, sem carregar tudo).

## routes/digital.py
- `GET /digital/offers` — parâmetros: `country` (padrão "US"; um país só, maiúsculo; vazio ou inválido → 422), `origin` (digital|angulo, opcional), `format` (repetível), `niche` (repetível), `platform` (repetível), `lang`, `min_ebook_score` (padrão 40), `max_price_brl`, `q`, `sort` (`modelar` padrão | `crescimento` | `recentes` | `anunciantes` | `ativos`), `page`, `page_size` (padrão 24, máx. 60). Só criativos ativos (`is_active`) com o país em `creatives.countries`. Agrupa por oferta: produto → senão página de venda → senão anunciante (`g:<page id interno>`). Resposta: `DigitalOfferList`.
- `model_score` = mistura de `ebook_score` (peso maior) com tração no país: anúncios ativos, criativos novos em 7 dias, crescimento, dias no ar (entre ~7 e ~90 dias é o ideal: já provou e ainda não saturou), número de anunciantes (2 a 6 concorrentes = validado; muitos = saturado). `speed`: rapido ≥ 70, medio ≥ 45, senão dificil. `reasons`/`warnings`: frases curtas em português. `ebook_idea`: sugestão simples montada por regra, em português (ex.: "Ebook de receitas: receitas de gelatina para secar" — use formato + nicho/conceito + gancho; sem IA).
- `GET /digital/facets?country=US` → `DigitalFacets` (contagens dentro do país; `countries` com todos os países).
- `GET /digital/status` → `DigitalStatus`. `POST /digital/backfill?full=false` → `DigitalBackfillOut`.
- Desempenho: a consulta roda em tabela de ~130 mil criativos; agregue no SQL (GROUP BY) e não traga tudo para o Python.

## Conferir
Testes dos dois arquivos no banco `adspy_test_b` + `ruff check adspy/digital adspy/api/routes/digital.py tests/test_digital_classify.py tests/test_api_digital.py`. Os testes do classificador precisam cobrir as 4 línguas e os falsos positivos acima. Não rode o backfill no banco de verdade: a sessão principal roda depois.
