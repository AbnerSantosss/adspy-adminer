# Pacote C — backend "Escalando agora" (nichos sensíveis por país)

Leia antes: `registro/pacotes-v7/00-regras-comuns.md`. Banco de testes: `adspy_test_c`.

## Objetivo
O usuário quer ver, nos nichos sensíveis, o que está escalando quente num país (EUA e França primeiro) e tem mais chance de ser modelado e vender rápido. Uma lista por país, escolhido no seletor.

## Já pronto (NÃO editar; ler)
Contrato `app/backend/adspy/schemas/sensitive_hot.py` (`HotOverview`, `HotNiche`, `HotCountry`, `HotOffer`, `HotOfferList`). A resposta tem de sair EXATAMENTE nesses schemas (o frontend está sendo escrito em paralelo contra eles). Rotas são descobertas sozinhas (basta o arquivo ter `router`).

## Arquivos de saída (só estes)
- `app/backend/adspy/scoring/hot.py` — nota pura, sem banco.
- `app/backend/adspy/api/routes/sensitive_hot.py` — `router = APIRouter(prefix="/sensitive/hot", tags=["sensitive"])`.
- `app/backend/tests/test_scoring_hot.py` e `app/backend/tests/test_api_sensitive_hot.py`.

## Referências (leia só o trecho necessário)
- `adspy/api/routes/sensitive.py`: a rota `/sensitive/offers` é o modelo (agrupar por produto → senão página de venda, `ProductRef`, `OfferLanding`, miniatura, `price_brl`, `do_not_model`). Auxiliares em `adspy/api/routes/_shared.py` e `_sensitive_query.py`.
- `adspy/models/creatives.py` (Creative: `countries`, `active_ads`, `growth_7d_pct`, `growth_72h_delta`, `first_seen_at`, `last_seen_at`, `replicas`, `is_active`, `page_id`, `product_id`, `landing_page_id`), `adspy/models/sensitive.py` (CreativeSensitive: `status`, `primary_niche`, `funnel_type`, `concepts`, `hooks`, `do_not_model`...).
- `tests/conftest.py` e as primeiras ~150 linhas de `tests/test_api_sensitive.py`.

## Rotas
- `GET /sensitive/hot/overview?country=US` → `HotOverview`: `countries` = todos os países com criativo sensível ativo (status `sensivel`, `is_active`), do maior para o menor; `niches` = nichos do país pedido, ordenados por `heat`. `heat` (0–100) mistura: fatia de criativos novos em 7 dias, crescimento médio, anúncios ativos (escala log) e número de anunciantes.
- `GET /sensitive/hot/offers` — parâmetros: `country` (padrão "US"; um país só, maiúsculo), `niche` (repetível), `funnel` (repetível), `speed` (rapido|medio|dificil), `min_active_ads`, `max_days` (dias no ar), `hide_do_not_model` (padrão true), `q`, `sort` (`nota` padrão | `crescimento` | `novos` | `ativos` | `recentes`), `page`, `page_size` (padrão 24, máx. 60). Só criativos `sensivel`, ativos, com o país em `creatives.countries`. Agrupa por oferta: produto → senão página de venda → senão anunciante (`g:<page id interno>`). Todos os números contam só os criativos daquele país; `countries` da oferta lista onde mais ela roda.
- País é filtro: nunca devolva lista misturada; `country` vazio ou inválido → 422.

## Nota (scoring/hot.py)
`hot_score(...) -> HotScore(score, speed, reasons, warnings)`; função pura com os agregados da oferta. Ideia: "modelar e vender rápido" =
- Tração agora (peso maior): anúncios ativos (log), criativos novos em 7 dias, `growth_7d_pct`, `growth_72h_delta`.
- Prova sem saturação: 7 a 60 dias no ar é o ideal (menos de 4 dias = ainda sem prova; mais de 120 = pode estar saturado); 1 a 5 anunciantes = bom, muitos = disputado.
- Facilidade de copiar: funil simples (página direta, advertorial, quiz) vale mais que funil com call/consulta; VSL é modelável mas mais trabalhoso; preço e checkout conhecidos ajudam; conceito/gancho identificado ajuda (dá para modelar o ângulo).
- `do_not_model` derruba a nota (teto baixo) e entra em `warnings`.
- `speed`: rapido ≥ 70, medio ≥ 45, senão dificil. `reasons` e `warnings`: frases curtas em português simples, com o número ("38 anúncios ativos", "12 criativos novos em 7 dias", "No ar há 21 dias", "Só 2 anunciantes").
- Ordenação `nota` é pela nota; como a nota é calculada no Python, agregue as ofertas do país no SQL (GROUP BY, com teto razoável, ex.: as 2.000 maiores por anúncios ativos), pontue, ordene e pagine. EUA tem ~60 mil criativos: a rota precisa responder em poucos segundos — meça com o banco de verdade (só SELECT) e diga o tempo na entrega. Cache curto em memória por país (ex.: 5 min) é bem-vindo, desde que os testes continuem isolados.

## Conferir
Testes dos dois arquivos no banco `adspy_test_c` + `ruff check` nos 4 arquivos. Os testes da rota precisam provar que um criativo só da França não aparece na lista dos EUA e que os números da oferta contam só o país pedido.
