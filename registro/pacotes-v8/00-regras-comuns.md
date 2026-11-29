# Regras comuns a todos os pacotes do plano v8 (29/11/2026)

Projeto: Minerus Ads (ad spy de uso próprio). Raiz do app:
`C:\Users\binho\Documents\Projetos de IA\Obsidian\Projetos\26 - Polen traker - Anuncios inteligentes\app`
Backend: FastAPI + SQLAlchemy 2 + Postgres (`app/backend/adspy`). Frontend: React + Vite + TS + Tailwind (`app/frontend/src`).

Regras obrigatórias:
1. Escreva SÓ nos arquivos de saída listados no seu pacote. Nenhum outro arquivo é seu (outros agentes estão trabalhando em paralelo). Precisa de algo fora? Anote na entrega; a sessão principal integra.
2. Leia só os arquivos de referência listados no pacote, e só os trechos necessários (use grep e leitura por faixa de linhas). Não leia wiki, skills, node_modules nem saia explorando o projeto.
3. Grave cedo e em blocos: primeira gravação do arquivo logo depois de ler o pacote; depois um bloco por vez (60 a 150 linhas). Nunca o trabalho inteiro numa gravação só.
4. Não instale pacote nenhum (npm, pip). Use só o que já está no projeto.
5. Não faça commit, não rode migração, não reinicie contêiner, não rode seed, não mexa no banco `adspy` (o de verdade): só leitura com SELECT, se precisar.
6. Código, comentários, nomes de teste e textos de tela em português do Brasil, no estilo dos arquivos vizinhos. Texto de tela: simples, direto, sem jargão.
7. Regra do usuário: PAÍS É FILTRO. Cada lista mostra um país só, escolhido num seletor. Nunca misture países na mesma lista.
8. Comandos (rodar a partir de `app/`, no Git Bash):
   - SELECT no banco: `MSYS_NO_PATHCONV=1 docker compose exec -T db psql -U adspy -d adspy -At -c "select ..."`
   - Testes do backend (troque X pela letra do seu pacote, minúscula; cada agente tem o seu banco de testes). Copie exatamente, com a barra invertida antes do cifrão:
     `MSYS_NO_PATHCONV=1 docker compose exec -T api sh -c 'TEST_DATABASE_URL="postgresql+psycopg://adspy:\${POSTGRES_PASSWORD}@db:5432/adspy_test_X" COLLECTOR=fixture pytest -q tests/<arquivo>'`
   - Lint do backend: `MSYS_NO_PATHCONV=1 docker compose exec -T api ruff check <caminhos>`
   - Frontend (a partir de `app/frontend`): `npx tsc --noEmit -p tsconfig.app.json` e `npx eslint <seus arquivos>`. NÃO rode `npm run build` nem `tsc -b`.
9. Entrega (sua resposta final, curta): arquivos gravados, resultado dos testes/lint (com números), o que ficou por fazer e o que a sessão principal precisa integrar.
