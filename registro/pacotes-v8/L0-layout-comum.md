# Layout v8 — regras comuns dos pacotes de tela (29/11/2026)

Pedido do usuário: "no layout precisamos dar uma diferença nas seções, por exemplo onde tem muitos cards, background de seções e etc. pq fica muita informação dividida apenas por linhas".

Hoje cada tela é uma pilha de cartões escuros sobre fundo escuro, separados só por borda fina. O trabalho é agrupar o conteúdo em SEÇÕES com fundo próprio, usando o componente pronto `Secao`. É trabalho de apresentação: NÃO mude dados, chamadas, hooks, estado, parâmetros de URL, textos de regra de negócio nem a ordem lógica do conteúdo.

Raiz do frontend: `C:\Users\binho\Documents\Projetos de IA\Obsidian\Projetos\26 - Polen traker - Anuncios inteligentes\app\frontend`

## Componente pronto (não edite): `src/components/layout/Secao.tsx`

```tsx
import { Secao } from '@/components/layout/Secao'

<Secao
  tom="faixa"                    // 'faixa' | 'destaque' | 'quente' | 'positivo' | 'aviso' | 'filtros' | 'plana'
  titulo="Ofertas para modelar"  // vira <h2>; opcional
  descricao="Uma frase simples." // opcional
  icone={<Fire size={18} />}     // opcional; ícone já montado (use a biblioteca de ícones que o arquivo já importa)
  contagem="24 ofertas"          // opcional; pílula ao lado do título
  acao={<Button />}              // opcional; à direita do cabeçalho (ordenar, "ver todos", setas)
  compacta                       // opcional; menos respiro
  className="..."                // opcional
>
  ...conteúdo (grade, lista, trilho)...
</Secao>
```

Tons:
- `faixa` (padrão): superfície neutra com malha de pontos. Para grade ou lista principal de cartões.
- `destaque`: teal da marca. O bloco mais importante da tela. No máximo UM por tela.
- `quente`: laranja. O que está esquentando, crescendo, em alta.
- `positivo`: verde. Pronto para usar, aprovado, campeão, validado.
- `aviso`: âmbar. Pede atenção.
- `filtros`: superfície discreta (borda tracejada) para busca, filtros e seletores.
- `plana`: sem fundo, só cabeçalho. Para sub-bloco DENTRO de outra seção.

Para empilhar seções com o mesmo respiro: `<div className="pilha-de-secoes">...</div>` (grid com gap de 18px).

## Regras de desenho
1. Toda grade, lista ou trilho com 3 ou mais cartões fica dentro de uma `Secao` com título, e de preferência ícone e contagem.
2. Duas seções vizinhas não usam o mesmo tom colorido. Alterne: filtros, faixa, quente, faixa, positivo... O tom tem de combinar com o sentido do conteúdo, não ser enfeite.
3. Não aninhe seção com fundo dentro de seção com fundo (dentro, só `plana`). Cartão dentro de seção continua com o fundo de cartão que já tem (`bg-card`). Se um wrapper antigo era um cartão só para agrupar (borda + fundo em volta de uma grade ou de filtros), troque-o pela `Secao` em vez de deixar caixa dentro de caixa.
4. Título e descrição que já existem (um `<h2>` solto com ícone e parágrafo) viram `titulo`, `descricao` e `icone` da `Secao`; contagem e controles (ordenar, setas, "ver todos") vão em `contagem` e `acao`. Não deixe título duplicado.
5. Nada de cor fixa nova (hex, rgb): só tokens e classes que já existem. Nada de `border-b` ou `<hr>` como único separador entre blocos grandes.
6. Funciona em tema claro e escuro e no celular (sem largura fixa; o cabeçalho da seção quebra linha sozinho).
7. Não mexa no `<PageHeader>` (o banner é da sessão principal). Estados de carregando, erro e vazio: só coloque-os dentro da seção certa. Esqueletos de carregamento ficam dentro da mesma `Secao` que o conteúdo final, para a tela não pular.
8. Texto novo de tela (títulos de seção): português do Brasil, simples, sem jargão.

## Regras de trabalho
- Escreva SÓ nos arquivos de saída do seu pacote. Leia só esses arquivos (e os de referência citados). Não leia wiki, skills, node_modules; não explore o projeto.
- Grave cedo e em blocos (uma seção ou função por vez). Os arquivos podem ser CRLF: preserve as quebras de linha.
- Não instale nada, não faça commit, não rode `npm run build` nem `tsc -b`, não reinicie contêiner.
- Conferir (a partir de `app/frontend`): `npx tsc --noEmit -p tsconfig.app.json` sem erro nos seus arquivos e `npx eslint <seus arquivos>` sem erro. Erro em arquivo de outro agente: ignore e diga na entrega.
- Entrega (resposta final curta, em português): por arquivo, quais seções criou e com que tom; resultado de tsc e eslint; o que ficou por fazer.
