---
tipo: entrega
data: 2026-10-18
tags: [plano-v4, ia, backend, configuracoes, entrega]
---

# T2 — IA plugável (entregue em 18/10/2026)

Parte de [[plano-v4-inteligencia-de-oportunidades]]. Baseado em [[auditoria-ia]]. Suíte 1293 ok, 11 pulados; ruff limpo (fora o aviso antigo de `tests/test_scheduler.py:330`); `tsc` limpo. Sem migração nova (a 0005 bastou). Nenhuma chave real gravada.

## Arquivos
- Backend novo: `modeling/providers/` (`base`, `errors`, `deepseek`, `muapi`, `openai_compat`, `ollama`), `modeling/opportunity_ai.py` (handler `ai_task`, fila analyze), `schemas/ai.py`, `api/routes/ai.py`, `api/routes/_ai_http.py`; testes `test_opportunity_ai.py`, `test_ai_providers.py`.
- Backend alterado: `modeling/llm.py`, `analyze.py` (anatomia v2; corrigido país "Estados Unidos" → "ES"), `brief.py`, `transcribe.py`, `jobs/handlers.py`, `api/routes/settings.py`, `schemas/settings.py`, `settings_meta.py`, `seeds/data.py`.
- Frontend: `hooks/useAiTasks.ts`, `hooks/useAiConfig.ts`; `components/settings/AiKeyForm.tsx` e `AiStatusCard.tsx` reescritos; trecho de IA de `pages/Settings.tsx`; acréscimos em `lib/types.ts` e `lib/api.ts`; `ErrorState` lê `ApiError.aiError`.

## Rotas
- `POST /api/products/{id}/ai/{opportunity-verdict|executive-summary}` e `POST /api/creatives/{id}/ai/translate-adapt`, corpo `{"force": false}` → `{job_id, status: pronto|na_fila|ja_na_fila, result_id}`.
- 409 quando a IA não pode rodar: `{"ai_error":"desligada","detail":"IA desligada. Configure a chave em Configurações."}` (`ai_error` = chave, saldo, teto, desligada, rede, outro).
- `GET /api/ai/results?subject_type=&subject_id=&task=` → `{enabled, items[{task, task_label, prompt_version, provider, model, status, output, error, cost_usd, created_at, current}], jobs[...]}`. `current=false` = dados mudaram, vale refazer.
- `GET /api/ai/providers` (sem campo de chave); `GET/PUT/DELETE /api/settings/ai-key`, `POST /api/settings/ai-key/test`, `PUT /api/settings/ai-provider {provider, model?, base_url?}`, `PATCH /api/settings` com `ai_on`, `ai_monthly_cap_usd`, `ai_routing.<tarefa>`.

## Saídas
- Veredito: `verdict, label, reasons, risks, br_potential, br_adaptation, confidence`.
- Resumo executivo: `potencial, por_que_funciona, riscos, preco_recomendado_brl, cpa_maximo_brl` (da conta do app, nunca da IA), `veredito, veredito_label, texto`.
- Traduzir e adaptar: `idioma_original, ja_em_portugues, transcricao_pt, copy_pt, gancho_pt, cta_pt, adaptacao_cultural, pode_modelar_br, ajustes, riscos_culturais`.

## Como cadastrar a chave (tela pronta)
Configurações → Inteligência artificial (`/config?secao=ia`): escolher fornecedor (DeepSeek, muapi, compatível com OpenAI, Ollama local sem chave) → modelo e endereço (opcionais) → colar a chave em campo de senha → "Salvar chave" (depois só aparece mascarada) → "Testar conexão" → ligar "Usar a IA" e ajustar o teto mensal. "Fornecedor por tarefa (avançado)" fica recolhido.

## Segurança e desvios
- Teto em duas etapas: trava curta para conferir, gravação do custo sob `pg_advisory_xact_lock`.
- Vazamento corrigido: `jobs.last_error` mostrava a chave pelo traceback encadeado; agora `raise ... from None`.
- Testes conferem que nenhuma rota GET, resposta de escrita ou log contém a chave.
