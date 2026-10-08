---
tipo: conceito
atualizado: 2026-09-27
tags: [algoritmo, escala, score, quentes, machine-learning, metricas, roi]
fontes: [engenharia-de-dados, benchmark-adspy]
---

# Algoritmo de Detecção de Escala e Anúncios em Alta (Aba Quentes)

> [!WARNING] Substituído pelo Score v2 em 2026-09-28 — ver [[prd-adspy-proprio]] §8
> - O calor passa a ser medido em **dois níveis**: Score do Anúncio e Temperatura da **Oferta** (é a oferta que alimenta a aba Quentes).
> - Novo sinal: **crescimento em 7 dias**, calculado a partir de snapshots diários. Pesos: longevidade 25, variações 25, crescimento 25, velocidade 72 h 15, engajamento 10.
> - Duplicação agora usa curva logarítmica `min(100, 100 × ln(1 + C) / ln(31))`. A fórmula antiga `C × 5 + 10` não batia com a tabela desta página.
> - **Multiplicador tecnológico removido**; checkout e VSL ficam só como filtro.
> - Sinal ausente (ex.: engajamento) sai da conta e os pesos são redistribuídos.
> - A consulta SQL da seção 4 precisa ser refeita sobre a tabela `offers`.

O maior diferencial do Adminer.pro frente a buscadores convencionais é o seu **mecanismo de pontuação de calor (Heat/Scaling Score)**. Em vez de simplesmente listar anúncios em ordem cronológica de publicação, o sistema calcula uma métrica composta que responde à pergunta mais valiosa do mercado:

> *"Qual produto/anúncio está sendo empurrado com alto orçamento de tráfego pago neste exato momento?"*

---

## 1. As Quatro Forças do Algoritmo de Escala

O cálculo de escala se apoia em quatro pilares quantitativos:

```mermaid
graph TD
    A[Longevidade / Dias Ativo] --> |Peso: 35%| SCORE((Score de Escala Global 0 - 100))
    B[Duplicação / Collation Count] --> |Peso: 30%| SCORE
    C[Velocidade Recente - 72h] --> |Peso: 20%| SCORE
    D[Engajamento Social Diário] --> |Peso: 15%| SCORE
    TECH[Multiplicador Tecnológico:<br/>CartPanda, Yampi, PandaVideo, VTurb] --> |Bônus: 1.1x a 1.25x| SCORE
```

---

## 2. A Fórmula Matemática do Score

Para cada criativo/produto agrupado, calculamos o **Scaling Score ($S$)** normalizado em uma escala de 0 a 100 pontos:

$$S = \min\left(100, \; \left( w_1 \cdot S_{\text{longevidade}} + w_2 \cdot S_{\text{duplicacao}} + w_3 \cdot S_{\text{velocidade}} + w_4 \cdot S_{\text{engajamento}} \right) \times M_{\text{tech}} \right)$$

### 1. Score de Longevidade ($S_{\text{longevidade}}$)
Mede o tempo em dias ($D$) desde a primeira data de veiculação:
$$D = \frac{t_{\text{atual}} - t_{\text{inicio}}}{86400}$$

O comportamento de risco do tráfego pago não é linear:
- **0 a 3 dias**: Fase de teste embrionário (baixo score, muitos testes morrem aqui).
- **4 a 7 dias**: Oferta sobrevivente (já pagou os primeiros dias de teste).
- **8 a 25 dias**: **Janela de ouro de validação e escala máxima**.
- **Mais de 60 dias**: Produto hiper-validado, porém com potencial risco de saturação criativa.

Fórmula sigmoidal recomendada (0 a 100):
$$S_{\text{longevidade}} = \begin{cases} 
D \times 5 & \text{se } D < 4 \\ 
20 + (D - 4) \times 3.5 & \text{se } 4 \le D \le 25 \\ 
95 - (D - 25) \times 0.2 & \text{se } D > 25 \text{ (evita saturação infinita)} 
\end{cases}$$

### 2. Score de Duplicação e Collation ($S_{\text{duplicacao}}$)
Se um anunciante escala no Meta Ads, ele cria múltiplos conjuntos de anúncios com o mesmo criativo ou variações do mesmo anúncio para fatiar o público (`collation_count = C`):
- $C = 1$: Apenas 1 anúncio rodando (anunciante pequeno ou teste simples). Score: 10.
- $C \ge 3$: Teste estruturado. Score: 40.
- $C \ge 8$: Início de escala. Score: 70.
- $C \ge 15$: **Escala agressiva**. Score: 95.
- $C \ge 30$: Escala massiva. Score: 100.

Fórmula:
$$S_{\text{duplicacao}} = \min(100, \; C \times 5 + 10)$$

### 3. Score de Velocidade Recente ($S_{\text{velocidade}}$)
Calcula a taxa de novos anúncios criados para a mesma oferta/domínio nas últimas 72 horas ($N_{72h}$):
- Se o anunciante colocou 5 novos criativos no ar nos últimos 3 dias, a oferta está recebendo injeção recente de orçamento.
$$S_{\text{velocidade}} = \min(100, \; N_{72h} \times 20)$$

### 4. Score de Engajamento Social ($S_{\text{engajamento}}$)
Calcula o ritmo de reações diárias quando o anúncio foi capturado via extensão ou post permanente:
$$\text{Taxa Diária} = \frac{\text{Curtidas} + (3 \times \text{Comentários}) + (5 \times \text{Compartilhamentos})}{\max(1, D)}$$
- Anúncios com alta taxa de comentários ("onde compro?", "qual o preço?") recebem peso triplicado.

### 5. Multiplicador Tecnológico ($M_{\text{tech}}$)
A presença de tecnologias consolidadas de conversão atesta que a página foi construída por um operador profissional de tráfego direto:
- Presença de checkout otimizado (`CartPanda`, `Yampi`, `Shopify`): **+10%** ($1.10$).
- Presença de VSL de alta retenção (`PandaVideo`, `VTurb`): **+15%** ($1.15$).
- Presença de ambos (Página com VSL PandaVideo + Checkout Yampi/CartPanda): **+25%** ($1.25$).

---

## 3. Classificação em Badges e Abas no Dashboard

Com base no Score $S$, os anúncios são categorizados visualmente na interface:

| Faixa de Score | Badge Visual | Significado | Destino no Dashboard |
| :--- | :--- | :--- | :--- |
| **85 a 100** | 🔥 **Super Escala** | Produto/anúncio no topo absoluto de escala | Aba *Quentes* (Topo) |
| **70 a 84** | ⚡ **Escalando** | Oferta validada e ganhando tração rápida | Aba *Quentes* & *Destaques* |
| **50 a 69** | ✅ **Validado** | Rodando há mais de 10 dias com estabilidade | Biblioteca Geral |
| **0 a 49** | 🧪 **Em Teste** | Poucos dias ou poucas duplicações | Biblioteca Geral |

---

## 4. Consulta SQL para Listar a "Aba Quentes"

No banco de dados PostgreSQL, a consulta da aba **Quentes** pode ser executada em tempo real com excelente performance:

```sql
SELECT 
    a.id,
    a.ad_archive_id,
    a.page_name,
    a.ad_text,
    a.media_type,
    a.media_storage_url,
    a.start_date,
    EXTRACT(DAY FROM (NOW() - a.start_date)) AS dias_ativo,
    a.collation_count,
    lp.checkout_platform,
    lp.vsl_player,
    a.scaling_score
FROM ads a
LEFT JOIN landing_pages lp ON a.landing_page_id = lp.id
WHERE a.is_active = TRUE
  AND a.start_date >= NOW() - INTERVAL '30 days' -- ofertas recentes
  AND a.collation_count >= 3                      -- pelo menos 3 variações ativas
  AND a.scaling_score >= 70                       -- limiar de calor
ORDER BY a.scaling_score DESC, a.collation_count DESC
LIMIT 50;
```

---

## 5. Conexões na Wiki

- Como os dados brutos são extraídos para abastecer essa fórmula: [[extracao-meta-ads-library]]
- Extração dos dados de engajamento social: [[extensao-chrome-captura-feed]]
- Detecção das tecnologias que ativam o multiplicador: [[enriquecimento-funil-e-checkout]]
- Modelagem das colunas e índices no banco de dados: [[modelagem-banco-de-dados]]
