---
tipo: entrega
data: 2026-10-23
tags: [plano-v5, nichos-sensiveis, backend, ocr, ia, conformidade, entrega]
---

# N3 — OCR e IA dos nichos sensíveis (entregue em 23/10/2026)

Parte de [[plano-v5-nichos-sensiveis]] (frente N3; testes H4 e H6). Depende de [[entrega-N0]].

Resultado:
- os testes novos (`test_ocr.py` e `test_sensitive_ai.py`) dão **40 ok**;
- a suíte completa no banco `adspy_test_d` dá **1359 ok e 11 pulados**. Três arquivos (`test_ingest.py`, `test_pause_proof.py` e `test_snowball.py`) não carregavam na hora porque `adspy/lexicon/keywords.py` (N2) ainda não existia. Quando o arquivo apareceu, rodei de novo os três junto com os meus: **87 ok**;
- `ruff check adspy tests` passa nos meus arquivos. Sobra **1 erro que não é meu**: E501 em `adspy/lexicon/funnel.py:179`, de outra frente que ainda está em andamento.

Nada foi ligado:
- `ocr_enabled` e `ai_enabled` continuam desligados por padrão;
- o usuário ainda não cadastrou a chave, e sem ela a IA termina sem erro;
- não criei migração, não fiz commit e não reiniciei contêineres;
- no banco real só fiz leitura, para o H6.

## O que foi feito

### OCR da miniatura
- **`adspy/media/ocr.py`** (178 linhas). O RapidOCR é importado só na hora do uso (nunca no topo), então o módulo carrega com ou sem a biblioteca.
  - **Motor:** carrega uma vez por processo, com 2 threads. A imagem é reduzida para até 1280 px e entregue em BGR. Só entram trechos com confiança de pelo menos 0,5, até 2.000 caracteres.
  - **Reconhecedor em inglês:** na primeira vez, baixa o `en_PP-OCRv3` (9 MB, conferido por sha256) para `MODELS_DIR/rapidocr/`. Sem rede, segue com o reconhecedor do pacote.
  - **Erros:** `OcrUnavailable` quando falta a biblioteca e `OcrImageError` quando a imagem é ilegível. `set_engine()` existe para os testes.
- **`adspy/media/tasks.py`**: nova tarefa `ocr_thumb` (payload `{"creative_id"}`, fila `media`). Quem enfileira é o N1. A tarefa:
  - confere `sensitive_classify.ocr_enabled` e o teto `ocr_daily_max` (padrão 3.000 por dia, contados por `ocr_at` no dia);
  - lê a miniatura do disco e grava `creative_sensitive.ocr_text` e `ocr_at`;
  - pede a reclassificação pela regra com `classify_sensitive {"creative_ids":[id]}` na fila `compute`, chave `classify_sensitive:<id>`.

  Códigos de saída, todos sem erro de fila: `desligado`, `sem_criativo`, `teto`, `sem_miniatura`, `sem_lib`, `erro_imagem` e `ok`.
  - Com imagem quebrada, grava texto vazio para não tentar de novo.
  - Se a linha de `creative_sensitive` não existe, cria uma com `fora`/`regra`, que a regra completa depois.
  - Em linha que já existe, só preenche `ocr_text` e `ocr_at`: não mexe em status, método nem veredito do usuário.
- **`pyproject.toml`**: novo extra `ocr = ["rapidocr-onnxruntime>=1.3,<2"]`.

### Classificação por IA dos duvidosos
- **`adspy/modeling/sensitive_ai.py`** (947 linhas), handler `ai_classify_sensitive`, fila `analyze`, chave `ai_classify_sensitive:<id>`. São a mesma fila e a mesma chave que o N1 usa ao enfileirar.
  - **O que vai no pedido:**
    - o texto, o título, a descrição do link, o CTA, o idioma e os países do anúncio;
    - o nome e as categorias da página do Facebook;
    - o texto da imagem (OCR);
    - a página de venda (domínio, título, trecho e funil);
    - a transcrição.

    A nota da regra **não** vai, para não enviesar a resposta. Também vai o catálogo de nichos e subnichos, tirado da semente e do banco.
  - **Validação:** o nicho e o subnicho precisam existir no catálogo. As bandeiras ficam só as da lista, sem repetição. A confiança é limitada a 0–1. A linguagem de garantia é suavizada.
  - **O que grava:**
    - status `sensivel`, `fora` ou `duvidoso` (este quando a IA diz sensível sem nicho válido);
    - método `ia`, nichos e `risk_flags`;
    - `do_not_model` e risco `alto` quando há bandeira grave. Também não desliga um `do_not_model` que veio da regra;
    - um item `field: "ia"` em `matched`, com motivo, confiança, bandeiras e o `ai_result_id`.
  - **O que nunca faz:** mexer em linha marcada pelo usuário (`manual`) ou reenfileirar `classify_sensitive`, para não entrar em laço.
  - **Gasto e limites:**
    - usa `ai_results`, com cache pelo hash do pedido: a mesma pergunta não paga duas vezes;
    - respeita o teto diário (`sensitive_classify.ai_daily_max`, padrão 200) e o teto mensal do v4 (`ai_monthly_cap_usd`, padrão US$ 5).
  - **Quando a IA não está disponível:**
    - IA desligada ou sem chave: termina `done` e o criativo continua `duvidoso`;
    - chave recusada (401): falha sem repetir, e o erro é gravado sem a chave.

### Bloqueio de cópia ("não modelar")
- **`adspy/modeling/compliance.py`** (93 linhas). Contém:
  - as `GRAVE_FLAGS`, as mesmas 7 de `lexicon.risk.DO_NOT_MODEL` (há um teste que confere);
  - os rótulos em pt-BR de cada bandeira;
  - a exceção `ModelingBlocked`;
  - as funções `block_reasons`, `block_info` e `ensure_can_model`.
- **`opportunity_ai.py`** (`translate_adapt`) e **`brief.py`** (`generate_brief`) recusam o criativo marcado antes de chamar a IA. Na fila, a tarefa de tradução que já estava enfileirada termina `done` sem chamar a IA.
- **Rotas:** `POST /api/ai/creative/{id}/translate-adapt` e `POST /api/creatives/{id}/brief` devolvem **409** com o corpo `{"detail": msg, "blocked": "do_not_model", "reasons": [...]}`.

### Roteiro em conformidade
- Tarefa `compliant_script` (fila `analyze`, `ai_results.task = "compliant_script"`). Funciona também para criativo "não modelar": usa o ângulo e a estrutura do original, nunca as frases.
  - **Prompt:** traz as regras de conformidade e não pede disfarce nem "versão que passa". Não existe função de cloaking.
  - **Conferência em código:** procura promessa de cura, eliminar ou reverter, garantia ou 100%, antes e depois, prazo, número de peso, milagre, remédio, autoridade médica, pergunta sobre condição pessoal, nome de remédio e celebridade (os dois últimos vêm da semente) e frase copiada (8 palavras seguidas iguais ao original). O que achar vai para `alertas`, e `conforme = false`.
  - **Campos que sempre saem:** o público sempre começa com "Adultos (18 anos ou mais)" e sempre há aviso de saúde.
- **Rotas** em `api/routes/modeling.py`:
  - `POST /api/creatives/{id}/compliant-script` (corpo `{"force": bool}`) devolve `AiRunOut {job_id, status: na_fila | ja_na_fila | pronto, result_id}`. Se a IA estiver desligada ou o teto foi atingido, devolve 409 com `ai_error`. Criativo que não existe dá 404.
  - `GET /api/creatives/{id}/compliant-script` devolve `AiResultsOut` com o roteiro mais recente (`current` diz se ainda vale para os dados de agora), o pedido em andamento ou com falha e `enabled`.
  - Campos da saída: `titulo, angulo, gancho, cenas[{tempo, visual, fala, texto_tela}], texto_anuncio, titulo_anuncio, cta, publico, cuidados, aviso_saude, alertas, conforme, nao_modelar`.
- **`jobs/handlers.py`**: `adspy.modeling.sensitive_ai` foi registrado.

### Testes
- `tests/test_ocr.py` (14 testes, com motor falso: não precisa do RapidOCR nem de rede).
- `tests/test_sensitive_ai.py` (26 testes, com cliente de IA falso).

## H4 — O OCR cabe no worker-geral? **Passa**

O teste rodou num contêiner descartável com rapidocr-onnxruntime 1.4.4, onnxruntime 1.31 e 8 CPUs. Foram 50 miniaturas reais sorteadas entre as 12.377 do disco, quase todas de 480×853, 480×600 ou 480×480.

| Reconhecedor | Pico extra de memória | Média | Mediana | p95 | Máximo | Qualidade |
|---|---|---|---|---|---|---|
| Do pacote (chinês) | 320 MB | 0,58 s | 0,39 s | 1,38 s | 2,03 s | Junta as palavras: "Comotertantos cabelinhosnovos" |
| **`en_PP-OCRv3`** (escolhido) | **318 MB** | **0,80 s** | 0,47 s | 2,04 s | 2,73 s | Separa as palavras: "Como ter tantos cabelinhos novos?", "ELE S0 TINHA 30 DIAS". Perde os acentos |

- O critério do plano era pico de até 400 MB e média de até 1,5 s: **os dois passam**. O worker-geral usa 141 MB de 1,5 GiB.
- O motor leva 0,5 s para carregar e ocupa cerca de 108 MB. Em 45 das 50 miniaturas achou texto, com cerca de 108 caracteres em média.
- **Para ligar, falta o seguinte** (decisão do orquestrador; eu não mexi):
  1. Em `app/backend/Dockerfile`, no alvo `worker` (linha 38), trocar `p["dependencies"] + p["optional-dependencies"]["dev"]` por `p["dependencies"] + p["optional-dependencies"]["dev"] + p["optional-dependencies"]["ocr"]`. O import é preguiçoso, então os outros workers não gastam memória.
  2. (Opcional) Baixar o modelo `en` para `/data/models/rapidocr/` já na imagem. Sem isso, ele é baixado na primeira leitura.
  3. Reconstruir a imagem dos workers e ligar `sensitive_classify.ocr_enabled = true`.

## H6 — Quanto custa a IA dos duvidosos? **Cabe, mas aperta o teto de US$ 5**

Medi no banco real, só leitura: sorteei 3.000 criativos e passei a regra com a semente em memória, sem gravar nada. Até hoje a tabela `creative_sensitive` está vazia no banco real.

- **Taxa da regra:** 24,4% `sensivel`, **8,5% `duvidoso`** e 67,0% `fora`.
- **Tamanho do pedido de um duvidoso:** média de 4.452 caracteres (máximo 5.583). A parte fixa (instruções, catálogo e formato) tem 3.014. Isso dá cerca de 1.350 a 1.700 tokens de entrada; a saída tem cerca de 120 tokens.
- **Custo por chamada** (DeepSeek, US$ 0,27 por milhão de tokens de entrada e US$ 1,10 por milhão de saída): **cerca de US$ 0,0005 a 0,0006**.
- **Volume:**
  - criativos novos por dia, depois da carga inicial: 1.838, 250 e 6.447, média de cerca de 2.800;
  - duvidosos por dia: cerca de 240, ou seja, **o teto de 200 por dia fica cheio**;
  - a base atual (20.783 criativos) tem cerca de 1.770 duvidosos acumulados. Classificar todos custa uma vez cerca de US$ 1, em uns 9 dias.
- **Por mês, com o teto de 200 por dia:** 6.000 chamadas, **cerca de US$ 3,2 a 3,6**, o que é 65% a 70% do teto mensal padrão de US$ 5. Esse teto é **dividido** com a análise, o roteiro modelado e as tarefas do v4.
- **Recomendação:**
  - se o usuário também usa a análise e o roteiro modelado, **subir `ai_monthly_cap_usd` para US$ 8 a 10** e manter 200 por dia;
  - para ficar nos US$ 5, **baixar `ai_daily_max` para 100** (cerca de US$ 1,6 por mês);
  - com Ollama o custo é zero;
  - a parte fixa do pedido é igual em todas as chamadas, então o cache de contexto da DeepSeek tende a baratear a conta. O app calcula pelo preço sem cache, que é o mais conservador.

## Contratos combinados

### Com o N1
- **Já resolvido:** o N1 preserva os itens `field: "ia"` e as bandeiras da IA na reclassificação, inclusive quando a regra volta a dar `sensivel`.
- **Formato dos pedidos de reclassificação:** o meu pedido avulso usa a chave `classify_sensitive:<id>`; os lotes do N1 usam `classify_sensitive:ids:<hash>` e `classify_sensitive:all:<versão>:<after_id>`. As chaves não colidem.
- **Divisão de responsabilidades:** o N1 enfileira `ocr_thumb` (fila `media`) e `ai_classify_sensitive` (fila `analyze`) com `{"creative_id"}`. As agregações de página e produto depois da IA são dele.
- **Pendente:** ninguém reenfileira os duvidosos antigos quando a chave for cadastrada ou a IA for ligada. Sugestão: a tela de configuração ou uma reclassificação completa enfileira os `duvidoso`/`regra`.
- **Atenção:** quando o teto do OCR enche, a tarefa termina `teto` e aquele criativo não é lido de novo, a menos que a regra o enfileire outra vez.

### Com o N5 (telas)
- O 409 de tradução e de roteiro modelado vem com `blocked` e `reasons`.
- O cartão "não modelar" pode usar `compliance.block_info`.
- O botão "Roteiro em conformidade" usa `POST/GET /api/creatives/{id}/compliant-script`.
- O 409 sem chave traz `ai_error`.
- O `GET /api/ai/results` de tradução ainda mostra uma tradução antiga de criativo que foi bloqueado depois. Cabe ao N5 decidir se esconde.

## Desvios do plano
- `creative_sensitive` não tem coluna `signals`. A IA grava o seu item em `matched` (`field: "ia"`). Não criei migração.
- Criei o módulo `adspy/modeling/compliance.py`, só de leitura, para não haver import em ciclo entre a modelagem, as rotas e a IA.
- As tarefas novas não têm entrada em `llm.TASKS`, então usam o fornecedor ativo. Se quiser escolher um fornecedor só para elas, isso é uma melhoria opcional.
- O roteiro em conformidade tem um `GET` próprio, em vez de passar pelo `/api/ai/results`.

## Arquivos
- Novos:
  - `app/backend/adspy/media/ocr.py`
  - `app/backend/adspy/modeling/sensitive_ai.py`
  - `app/backend/adspy/modeling/compliance.py`
  - `app/backend/tests/test_ocr.py`
  - `app/backend/tests/test_sensitive_ai.py`
- Alterados (só a minha parte):
  - `adspy/media/tasks.py`
  - `adspy/modeling/opportunity_ai.py`
  - `adspy/modeling/brief.py`
  - `adspy/api/routes/ai.py`
  - `adspy/api/routes/modeling.py`
  - `adspy/jobs/handlers.py`
  - `pyproject.toml`
