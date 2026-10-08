---
tipo: conceito
status: v1
atualizado: 2026-10-04
tags: [criativos, campeoes, modelagem, score, selo, temperatura, swipe-file]
fontes: [como-a-adminer-funciona, resultado-fase-0-coleta, filtros-e-metricas-chave]
---

# Criativos Campeões e Modelagem

Esta página define **o que é um criativo campeão**, **como o sistema o encontra com dados públicos** e **como o usuário o modela**. É a base conceitual de [[plano-backend]] e [[plano-frontend]].

---

## 1. A ideia em uma frase

Ninguém paga anúncio no prejuízo por muito tempo. Então o criativo que **fica muito tempo no ar**, **é duplicado em muitos anúncios** e **é copiado por outras páginas** está vendendo. O sistema acha esses criativos, guarda tudo sobre eles e entrega uma bancada para o usuário desmontar e refazer com o próprio produto.

É o mesmo raciocínio da Adminer ([[como-a-adminer-funciona]]): "quanto mais criativos e anúncios um produto tiver em execução, mais escalado ele está".

---

## 2. Os três níveis

```text
PRODUTO (oferta)            ex.: escova alisadora em lojax.com.br/products/escova
 └── CRIATIVO               ex.: vídeo "depoimento no salão" + texto + título
      └── ANÚNCIO           ex.: 12 anúncios iguais desse criativo no ar
```

| Nível | Na coleta da Meta | Para que serve |
| :--- | :--- | :--- |
| Anúncio | `ad_archive_id` | Registro bruto. Contagem |
| **Criativo** | `collation_id`; a quantidade de anúncios é o `collation_count` | **Unidade de modelagem.** É aqui que ficam selo, nota, vídeo, transcrição e análise |
| Produto | Não existe na Meta. É montado pelo sistema a partir do domínio e do caminho da página de destino | Aba Quentes. Responde "o que vender" |

Regra da Adminer adotada: mudou texto, imagem ou título, é criativo novo. Pausar e reativar não zera os dias ativos (usa-se a data de início informada pela Meta).

---

## 3. Sinais de que um criativo vende

Todos saem de dado público. Nenhum é medida direta de venda; juntos formam evidência forte.

| Sinal | O que mede | De onde vem | Disponível |
| :--- | :--- | :--- | :--- |
| **Dias ativo** | Há quanto tempo o anunciante paga por ele | `start_date` | Desde o 1º dia |
| **Variações ativas** | Em quantos anúncios o criativo foi duplicado agora | `collation_count` | Desde o 1º dia |
| **Crescimento de variações** | Se o anunciante está colocando mais verba | Comparação de snapshots (7 dias) | Após 7 dias de coleta |
| **Replicação** | Quantas páginas diferentes usam a mesma mídia | Hash perceptual da miniatura | Fase 3 |
| **Sobrevivência** | Ficou no ar enquanto os irmãos lançados juntos foram pausados | Histórico de coletas completas da página | Após ~14 dias em página acompanhada |
| Tamanho da página | Curtidas da página (contexto, não entra na nota) | `page_like_count` | Desde o 1º dia |

O que **não** existe e não será inventado: gasto, impressões, cliques, vendas.

---

## 4. Selos (regra simples e visível)

O selo é o que o usuário vê primeiro. Regra fixa, com limites editáveis na tela de configuração.

| Selo | Regra padrão | Leitura |
| :--- | :--- | :--- |
| 🏆 **Campeão** | Ativo e (dias ≥ 14 e variações ≥ 5) ou (dias ≥ 30 e variações ≥ 3) ou (replicado em ≥ 3 páginas e dias ≥ 7) | Validado e escalado. Modelar |
| 🚀 **Em ascensão** | Ativo, dias ≤ 10 e (variações ≥ 4 ou crescimento ≥ 50%) | Acabou de decolar. Vigiar |
| ✅ **Validado** | Ativo, dias ≥ 7 e variações ≥ 2 | Passou do teste |
| 🧪 **Em teste** | Ativo, não se encaixa acima | Ainda sem prova |
| 🏛️ **Ex-campeão** | Pausado, mas já foi Campeão | Acervo. Continua valendo para estudo |

O sistema guarda o **melhor selo que o criativo já teve** (`peak_badge`), para o acervo não perder campeões pausados.

---

## 5. Nota do criativo (0 a 100), para ordenar

Serve para ordenar a grade. O selo decide a categoria; a nota desempata.

| Sinal | Cálculo (resultado de 0 a 100) | Peso |
| :--- | :--- | ---: |
| Longevidade | dias 0–2: 5 · 3–6: 20 · 7–13: 45 · 14–29: 70 · 30–59: 90 · 60+: 100 | 30 |
| Variações | `min(100, 100 × ln(1 + C) / ln(31))` → C=1: 20 · 3: 40 · 8: 64 · 15: 81 · 30: 100 | 35 |
| Crescimento 7 dias | `(C_hoje − C_7d) / max(C_7d, 1) × 100`, limitado a 0–100. Usa o snapshot mais próximo de 7 dias atrás, com tolerância de ±2 dias | 20 |
| Replicação | páginas distintas com a mesma mídia: 1 → 0 · 2 → 50 · 3 → 75 · 4+ → 100 | 15 |

Regras:
1. **Sinal ausente sai da conta** e os pesos restantes são redistribuídos na proporção.
2. A tela sempre mostra a **decomposição** (quanto veio de cada sinal).
3. **Confiança**: alta (4 sinais), média (3), baixa (2).
4. Criativo pausado mantém a última nota, congelada.
5. A **sobrevivência** entra como refinamento na Fase 6, depois de haver histórico.

Substitui a fórmula de [[algoritmo-deteccao-escala-em-alta]] e detalha o §8 do [[prd-adspy-proprio]].

---

## 6. Temperatura do produto (0 a 100 °C), para a aba Quentes

Segue a definição da Adminer (volume de criativos e de anúncios), somada ao crescimento medido.

| Sinal | Cálculo (0 a 100) | Peso |
| :--- | :--- | ---: |
| Anúncios ativos | `min(100, 100 × ln(1 + A) / ln(101))` | 35 |
| Criativos ativos | `min(100, 100 × ln(1 + K) / ln(21))` | 20 |
| Crescimento 7 dias | variação % de anúncios ativos, limitada a 0–100 | 25 |
| Velocidade 72 h | `min(100, criativos_novos_72h × 20)` | 20 |

Regras:
1. Mesma renormalização de sinais ausentes.
2. Produto com menos de 3 anúncios ativos não passa de 74 °C.
3. Nos primeiros 7 dias do sistema não há crescimento: a aba mostra um aviso e usa só volume.
4. Faixas: 0–49 em teste · 50–74 aquecendo · 75–89 muito quente · 90–100 fervendo.

---

## 7. Como o sistema descobre criativos (funil de descoberta)

```text
Palavras-chave  ──►  Coleta por termo  ──►  Classifica destino  ──►  Descarta lixo (WhatsApp, social, app, marketplace, catálogo)
                                                   │
                                                   ▼
                                        Criativo qualificado (leva a um site)
                                                   │
                                   ┌───────────────┴───────────────┐
                                   ▼                               ▼
                          Lê a página de venda              Baixa a miniatura
                          (checkout, preço, VSL)
                                   │
                                   ▼
                    Tem funil de venda? ──► sim ──► Página entra na lista de acompanhadas
                                                              │
                                                              ▼
                                               Coleta COMPLETA da página, todo dia
                                               (acha todos os criativos, prova pausas)
```

Três origens de páginas acompanhadas:
- **Concorrentes** (`watch`): cadastrados pelo usuário. Prioridade máxima, coleta diária.
- **Automáticas** (`auto`): promovidas pela bola de neve. Teto padrão de 150; quando o teto enche, sai a página com menor nota e sem criativo ativo qualificado.
- **Nenhuma** (`none`): só vista por palavra-chave.

---

## 8. A Bancada de Modelagem (o que o usuário faz com um campeão)

Para cada criativo, o dossiê junta seis blocos:

| Bloco | Conteúdo | Origem |
| :--- | :--- | :--- |
| 1. Mídia | Vídeo ou imagem arquivada, botão de baixar | Download na coleta |
| 2. Storyboard | Quadro dos 3 primeiros segundos (gancho visual) + um quadro a cada troca de cena | `ffmpeg` |
| 3. Transcrição | Fala do vídeo com marcação de tempo; tradução para português se for inglês ou espanhol | `faster-whisper` local + IA |
| 4. Anatomia | Gancho, ângulo, promessa, prova, oferta, chamada, estrutura por trecho, nível de consciência do público, formato (depoimento, demonstração, antes e depois etc.) | IA (DeepSeek) lendo transcrição + copy + página |
| 5. Funil | Captura de tela da página de venda, preço, checkout, player de VSL, pixels | Enriquecimento |
| 6. Evidência | Selo, nota decomposta, gráfico de variações no tempo, irmãos do mesmo produto, réplicas em outras páginas | Snapshots |

Saídas:
- **Ficha em `.md`** para o Obsidian, com a mídia ao lado, em uma pasta escolhida pelo usuário.
- **Roteiro modelado**: o usuário informa o próprio produto (nome, público, promessa, preço, prova) e a IA devolve um roteiro novo **seguindo a estrutura** do campeão, com ganchos alternativos e variações de copy. Modelar é copiar a estrutura que funciona, não o conteúdo: o arquivo é para estudo e o criativo de terceiro não é republicado.
- **Coleção** (swipe file) e **esteira de testes**.

Limite conhecido: a IA só lê texto. Ela não vê o vídeo. O que é visual (cenário, cortes, texto na tela) fica para o usuário avaliar no storyboard. A tela deve dizer isso.

Sem chave de IA, a bancada continua útil: os blocos 1, 2, 3, 5 e 6 não dependem dela.

---

## 9. Conexões na Wiki

- Por que essas decisões: [[analise-critica-e-decisoes-v2]]
- Implementação: [[plano-backend]] · [[plano-frontend]] · [[plano-de-implementacao]]
- Referência de mercado: [[como-a-adminer-funciona]] · [[filtros-e-metricas-chave]]
- Requisitos: [[prd-adspy-proprio]]
