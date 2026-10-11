---
tipo: resultado
status: v1
atualizado: 2026-10-04
tags: [execucao, fases-1-a-5, verificacao, hipoteses, orquestracao, subagentes]
fontes: [relatorio-do-orquestrador-2026-10-04, plano-de-implementacao]
---

# Resultado da Execução das Fases 1 a 5

Registro da execução do [[plano-de-implementacao]] em **04/10/2026**. Foi feita por um agente orquestrador (modelo Fable) que coordenou subagentes Sonnet 5.5 e conferiu cada entrega rodando testes e comandos. Os números abaixo vêm do relatório do orquestrador; na conferência final foram vistos os quatro contêineres no ar e `GET /api/health` respondendo `ok`.

Como usar o app e como ele é por dentro: [[app-construido-guia-e-arquitetura]].

---

## 1. Resumo

| Fase | Situação |
| :--- | :--- |
| F1 Fundação e primeira tela | ✅ Feita (falta só a medição de H2 dia 1 → dia 2 e dos degraus de volume de H6) |
| F2 Histórico, selos e concorrentes | ✅ Feita |
| F3 Funil, produtos e mídia | ✅ Feita (hash por imagem ainda sem massa de dados para avaliar) |
| F4 Bancada de Modelagem (MVP) | ✅ Feita no código; faltam as etapas que dependem do usuário (F4-03 avaliação e F4-07) |
| F5 Operação | ✅ Feita |
| F6 Refinamentos | ⏳ Não iniciada (opcional) |

---

## 2. Verificação

| Item | Resultado |
| :--- | :--- |
| Testes automáticos | **922 passando, 11 pulados**, nenhum acessando Meta, internet ou SMTP; coletor falso com recortes de `spike/saida/` |
| Qualidade | `ruff` limpo; `npm run lint` e `npm run build` limpos; nenhum texto em inglês visível na interface |
| Docker | `docker compose config` ok; 4 serviços no ar |
| Backup e restauração | Backup de 2,0 MB restaurado em banco vazio, com contagens iguais às do banco real (815 criativos, 549 páginas, 277 produtos, 847 mídias, 9 execuções) |
| Navegador | Telas Hoje, Saúde, Esteira, Criativos, dossiê, Coleções e Configurações conferidas sem erro de console; esteira exercitada de ponta a ponta |
| Limitação | Salvar/apagar receita, editar assinatura, "Enviar teste" e as ações em lote foram verificados só por testes automáticos e API, não pela tela |

### Base real no fim da execução
815 criativos (375 qualificados), 277 produtos, 64 páginas acompanhadas automaticamente, 14 vídeos, 110 quadros de storyboard, 3 transcrições reais, 1 coleção de teste exportada, 2 backups. Gasto de IA no mês: US$ 0,00. Nenhum e-mail enviado.

---

## 3. Hipóteses e medidas

Tabela completa, com datas e números, em [[plano-de-implementacao]] §9. Resumo:

| # | Resultado | Consequência |
| :--- | :--- | :--- |
| H1 coleta dentro do Docker | ✅ Confirmada | Plano B (worker no Windows) não precisou ser usado |
| H2 `collation_id` estável | 🟡 Preliminar: 98 de 99 anúncios com o mesmo id entre 28/09 e 04/10 | Falta a comparação automática dia 1 → dia 2 |
| H3 indicador de fim de lista | ✅ Confirmada (`page_info.has_next_page`) | Coleta completa é detectada com segurança |
| H4 validade dos links de mídia | 🟡 Parcial: após 6 dias, 37 miniaturas expiradas; baixadas minutos depois, 0 expiradas | Baixar logo após a coleta (já é assim). Faltam as medidas de 1 h, 6 h e 24 h |
| H5 `country=ALL` por página | ✅ Confirmada (77 anúncios contra 36 só no Brasil) | Páginas acompanhadas por concorrente usam `ALL` |
| H6 volume diário sem bloqueio | 🟡 Início: 436 anúncios reais em 4 rodadas, sem bloqueio | Degraus de 2 mil até 15 mil por dia exigem dias de espera |
| H7 pegadas de plataforma | ✅ Confirmada: 82–96% de qualificados contra 16–19,5% dos termos de oferta | `kiwify`, `hotmart`, `yampi` e `myshopify` ativados com 100 anúncios por dia; `cartpanda` desligado (só 4 anúncios) |
| M1 acerto do funil | Plataforma 20/20; preço 11/20 | Preço erra em páginas de catálogo |
| M2 agrupamento por imagem | Não avaliável (apenas 1 grupo) | Reavaliar com mais dados |
| M3 transcrição | 0,18 a 0,33 vezes a duração do vídeo (modelo `small`) | Modelo `small` mantido |

**Lição de maior valor**: buscar por **nome de plataforma** (checkout ou loja) rende de 5 a 6 vezes mais anúncios úteis do que buscar por termo de oferta. Os termos de oferta continuam servindo para descobrir; as pegadas servem para encher o funil de qualidade.

---

## 4. Pendências

### Que dependem do usuário 👤
1. Colocar a chave real da DeepSeek em `app/.env` (hoje há um valor de exemplo e a IA aparece desligada); depois analisar 10 campeões e avaliar a anatomia (F4-03).
2. Cadastrar produtos próprios e fazer o teste de ponta a ponta campeão → roteiro → ficha (F4-07).
3. ~~Escolher a pasta do Obsidian para as fichas~~ Feito em 11/10/2026: saem em `fichas/`, na raiz do projeto (cofre do Obsidian).
4. Informar os dados de SMTP para o resumo sair por e-mail.
5. Ligar "Iniciar o Docker Desktop ao entrar" e copiar `app/data/backups/` para fora do disco de vez em quando.
6. Mandar os links de concorrentes e as palavras-chave dos nichos (há provisórias).

### Técnicas, que exigem tempo ou ajuste
- H2, H4, H6, M2 e o crescimento dos produtos (precisam de 7 dias de snapshots).
- 7 campeões ou validados com mídia falha por miniaturas expiradas antes da F3; resolve quando a coleta trouxer links novos.
- Assinaturas de VTEX e Wix; preço em página de catálogo.
- "Capturar página de venda" só por botão (`render_landing`).
- "Campeão novo" e "variação em 24 h" no painel Hoje são aproximações: não existe data de mudança de selo nem histórico de temperatura.
- Pacote de JavaScript da interface sem divisão (1.054 kB); lentidão em telas de grade com a máquina carregada.
- Bancos de teste `adspy_test_g…p` ficaram no PostgreSQL; inofensivos, podem ser apagados com `dropdb`.

---

## 5. Desvios do plano e incidente

### Desvios
- Pegadas de H7 coletadas com 100 anúncios por rodada (regra de baixo volume), em vez de 200.
- `faster-whisper` lê o áudio como WAV via `ffmpeg`, porque o leitor interno é incompatível com a versão do PyAV instalada.
- `POST /api/ops/backup` enfileira a tarefa e espera o worker, porque a imagem da API não tem `pg_dump` (só o estágio do worker).
- Receitas de filtro prontas usam só filtros que existem na API (os filtros `has_*` do plano não funcionavam); assinaturas são trecho literal, não expressão regular.
- A limpeza de tarefas antigas virou `cleanup_ops` (30 e 90 dias) em vez de 7 dias.
- Não há `landing_pages.last_error` (o erro fica em `jobs.last_error`); o hash perceptual é calculado dentro de `fetch_thumb`.
- Porta do banco publicada em 5455, e não 5432.

### Incidente (sem custo)
Durante a verificação da F4, o orquestrador disparou por engano uma análise de IA no criativo 7. A chave no `.env` era só um valor de exemplo; a DeepSeek respondeu 401 e o custo foi **zero**. A tarefa foi apagada e a detecção de chave foi corrigida (`looks_like_api_key`), com teste. Registrado no [[log]].

---

## 6. Conexões na Wiki

- Guia do app: [[app-construido-guia-e-arquitetura]]
- Roteiro executado: [[plano-de-implementacao]]
- Decisões e hipóteses: [[analise-critica-e-decisoes-v2]]
- Teste de coleta anterior: [[resultado-fase-0-coleta]]
- Retomada: [[estado-atual]]
