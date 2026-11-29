import { ErrorState } from '@/components/common/ErrorState'
import { SkeletonBlock } from '@/components/common/Skeleton'
import { LaForaDoProduto } from '@/components/opportunity/LaForaDoProduto'
import { OpportunityScore } from '@/components/opportunity/OpportunityScore'
import { ResumoExecutivo } from '@/components/opportunity/ResumoExecutivo'
import { Veredito } from '@/components/opportunity/Veredito'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { useOpportunity } from '@/hooks/useOpportunity'

/**
 * Bloco "Oportunidade" da tela do produto: a nota com os fatores, o veredito (regra e IA) e o
 * resumo executivo (regra e IA). Tudo num só cartão, separado por linhas, sem cartão dentro de
 * cartão. Ver [[plano-v4-inteligencia-de-oportunidades]].
 */
export function OportunidadeDoProduto({ productId }: { productId: number }) {
  const { data, isPending, isError, error, refetch } = useOpportunity(productId)

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Oportunidade</CardTitle>
        <p className="text-sm text-muted-foreground">
          Nota de 0 a 100 que junta escala dos anúncios, prova de venda, preço, saturação e encaixe no Brasil. Abaixo, se vale
          modelar e o resumo para decidir.
        </p>
      </CardHeader>
      <CardContent>
        {isError ? (
          <ErrorState compact error={error} onRetry={() => void refetch()} />
        ) : isPending ? (
          <SkeletonBlock variant="analise" label="Carregando a nota de oportunidade…" />
        ) : (
          <div className="grid gap-6">
            <OpportunityScore data={data} />
            <section aria-labelledby="titulo-la-fora" className="border-t pt-5">
              <h3 id="titulo-la-fora" className="text-sm font-semibold">
                Lá fora × Brasil
              </h3>
              <p className="mb-3 text-xs text-muted-foreground">Contado pelos anúncios deste produto em cada país.</p>
              <LaForaDoProduto gap={data.market_gap ?? null} />
            </section>
            <section aria-labelledby="titulo-veredito" className="border-t pt-5">
              <h3 id="titulo-veredito" className="mb-3 text-sm font-semibold">
                Veredito: vale modelar?
              </h3>
              <Veredito productId={productId} rule={data.verdict} />
            </section>
            <section aria-labelledby="titulo-resumo" className="border-t pt-5">
              <h3 id="titulo-resumo" className="mb-3 text-sm font-semibold">
                Resumo executivo
              </h3>
              <ResumoExecutivo productId={productId} rule={data.rule_summary} />
            </section>
          </div>
        )}
      </CardContent>
    </Card>
  )
}
