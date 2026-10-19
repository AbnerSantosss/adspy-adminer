---
tipo: auditoria
data: 2026-10-18
tags: [auditoria, ia, plano-v4]
---

# Auditoria v4 — IA e análise de criativos

Relatório do subagente de IA (somente leitura), 18/10/2026. Parte de [[plano-v4-inteligencia-de-oportunidades]]. Caminhos relativos a `app/backend/adspy/`.

## 1. Arquitetura atual
- Módulo único `modeling/llm.py`. Fornecedores em `PROVIDERS` (l.91-100): `deepseek` (cliente `openai.OpenAI` com `base_url`) e `muapi` (`MuapiClient`, l.337-427, envia e consulta a cada 1,5 s, limite 240 s). Contrato de fato: `.chat.completions.create()`; sem Protocol formal. Troca em `build_client()` (l.433-440).
- Fornecedor/modelo em `settings` (`ai_provider`, `ai_model`); senão `.env` (`config.py` l.38-44).
- **Estado real em 18/10:** IA desligada (`enabled:false`, sem chave; a chave do muapi se perdeu ao zerar o banco). `ai_enabled=false` no seed é resto que nenhum código lê. `ai_monthly_cap_usd=5`.
- API: `complete(messages, json=False)` → `(texto, custo)`; `complete_json()` com uma repetição se o parse falhar.
- Anatomia: `modeling/analyze.py` (`SYSTEM_PROMPT` l.53-64, `SCHEMA_EXAMPLE` l.34-51, `normalize_anatomy()` l.220-264). Roteiro: `modeling/brief.py` (Markdown, 5 seções, validado).
- Fila `analyze` (worker-geral): `transcribe`, `analyze_creative` (dedupe `analyze:<id>`), `modeling_brief`.
- Persistência: `creative_analyses` (transcript, segments, language, transcript_pt, anatomy JSONB, model, cost_usd) e `modeling_briefs`. Cache = "já tem anatomia → pula", sem versão de prompt nem hash.
- Erros: `LLMDisabledError`/`LLMBudgetError` → 409. **Lacuna:** 401 do muapi chega como `httpx.HTTPStatusError` e não vira "chave inválida".
- Custo: muapi informa custo real; DeepSeek estimado com preço fixo (l.76-77). Teto conferido antes da chamada (pode estourar em paralelo).
- Chave em `settings` **em texto puro** (vai para backups); API mostra mascarada.

## 2. Transcrição
- faster-whisper `small`, CPU int8, `beam_size=5`, VAD. Idioma detectado e gravado. Tradução só como subproduto da anatomia (`transcricao_pt`). Depende de vídeo baixado (409 sem vídeo); com `auto_download=false`, só após clique.
- Banco hoje: 1 transcrição, 0 anatomias, 0 roteiros, 9 storyboards.

## 3. Cobertura da anatomia
Já existe: público, dor, oferta, gancho, estrutura/formato/consciência, CTA, idioma, alertas, o que modelar. Parcial: produto, solução, copy, estrutura do vídeo, tradução. Falta: elementos visuais, áudio, texto na tela, país, avaliação cultural BR, potencial para o Brasil, veredito, resumo executivo, preço/CPA (não há lógica de margem no backend).

## 4. Proposta
- Camada de provedor plugável (`modeling/providers/`): `deepseek`, `muapi`, `openai_compat`, `ollama`; capacidades (`text`, `json`, `vision`); `complete()`/`complete_json()` mantêm assinatura.
- Roteamento por tarefa em `settings.ai_routing`.
- Tarefas novas: `translate_adapt`, `opportunity_verdict`, `executive_summary` com JSON definido.
- **Regra-chave:** preço, margem e CPA máximo calculados em código; a IA só redige a partir dos números.
- Tabela `ai_results(creative_id, task, prompt_version, input_hash, provider, model, output, cost_usd, ...)`; gasto do mês soma também essa tabela.

## 5. Modelos locais
- RTX 4060 Laptop 8 GB (≈2,2 GB já em uso), i9-14900HX, 31,7 GB RAM; WSL com 8 GB. Docker sem runtime NVIDIA. **Ollama não instalado.**
- Viável: Ollama no Windows com modelo 7-8B Q4 (~5 GB VRAM) para tradução/classificação; VL 3-4B para quadros; whisper na GPU exigiria NVIDIA Container Toolkit.
- Recomendação: transcrição local; anatomia, veredito, adaptação cultural e resumo por API (DeepSeek V4 via muapi, ~US$ 0,002 por análise); local opcional por tarefa.

## 6. Imagem/vídeo
Storyboard já gera até 12 quadros; análise visual exige provedor com `vision` (~US$ 0,002–0,01 por análise em modelos baratos). Áudio não verbal fora do escopo inicial.

## 7. Riscos
Custo descontrolado (não rodar veredito em massa), números inventados pela IA, linguagem de garantia (filtrar), saúde/nicho black (Anvisa/Meta → "não recomendado" se risco alto), chaves em texto puro.
