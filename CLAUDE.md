# Instruções do Projeto (Claude Code)

## Wiki Obrigatória — Leia Sempre ao Iniciar
Ao iniciar qualquer conversa ou sessão de trabalho neste projeto, **sempre leia**:
1. `wiki/index.md` — Catálogo, mapa de navegação e índice central da wiki.
2. `wiki/log.md` — Últimas 50 linhas para verificar o histórico e estado recente do projeto.
3. `wiki/estado-atual.md` — Ponto de retomada: onde o trabalho parou, objetivo final e pendências.

## Primeira Resposta de Toda Sessão
- A **primeira coisa** a fazer ao ser chamado é responder ao usuário com as **pendências** listadas em `wiki/estado-atual.md` (onde parou, o que falta, próximo passo), em português do Brasil e linguagem simples, antes de qualquer outro trabalho.
- Durante o trabalho, atualizar `wiki/estado-atual.md` e `wiki/log.md` a cada etapa concluída, para o caso de o PC desligar.

## Diretrizes de Trabalho
- Este projeto é uma especificação técnica e implementação de uma **plataforma própria de inteligência de anúncios (Ad Spy / Mineração Meta Ads & Dropshipping)** baseada no modelo do **Adminer.pro**, estritamente para **uso próprio**.
- Toda a documentação e decisões arquiteturais estão organizadas no diretório `wiki/`.
- Ao criar novos módulos de código, scripts de scraping, extensões ou modelos de dados, garanta que os conceitos estejam referenciados e sincronizados com a wiki via links Obsidian `[[nome-da-pagina]]`.
- Ao finalizar qualquer mudança estrutural ou código novo, adicione uma entrada em `wiki/log.md`.
