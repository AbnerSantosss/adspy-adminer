import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { COR_ANUNCIOS, COR_CRIATIVOS } from '@/components/charts/SeriesChart'
import { formatDate, formatDayMonth, formatNumber } from '@/lib/format'
import { ANIMACAO_DO_GRAFICO, useChartReveal } from '@/lib/motion'
import type { ProductDaily } from '@/lib/types'

const EIXO = { fill: 'hsl(var(--muted-foreground))', fontSize: 11 }
const COR_NOVOS = '#f59e0b'

const SERIES = [
  { key: 'active_ads', label: 'Anúncios ativos', color: COR_ANUNCIOS },
  { key: 'active_creatives', label: 'Criativos ativos', color: COR_CRIATIVOS },
  { key: 'new_creatives', label: 'Criativos novos no dia', color: COR_NOVOS },
] as const

/**
 * Gráfico diário do produto: linhas de anúncios e criativos ativos, barras de criativos novos.
 * Anima (600 ms) só quando entra na tela, como o `SeriesChart`.
 */
export function ProductDailyChart({ data, height = 260 }: { data: ProductDaily[]; height?: number }) {
  const poucos = data.length <= 2
  const { ref: refDoGrafico, visto, animar } = useChartReveal()
  return (
    <div ref={refDoGrafico} style={{ height }} className="w-full">
      {visto ? (
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
            <XAxis
              dataKey="day"
              tick={EIXO}
              tickLine={false}
              axisLine={{ stroke: 'hsl(var(--border))' }}
              tickFormatter={(v: string) => formatDayMonth(v)}
              minTickGap={24}
            />
            <YAxis
              tick={EIXO}
              tickLine={false}
              axisLine={false}
              allowDecimals={false}
              width={36}
              tickFormatter={(v: number) => formatNumber(v)}
            />
            <Tooltip
              cursor={{ stroke: 'hsl(var(--border))' }}
              content={(props) => {
                const { active, payload, label } = props
                if (!active || !payload?.length) return null
                const ponto = (payload[0]?.payload ?? {}) as Record<string, unknown>
                return (
                  <div className="rounded-md border bg-popover px-3 py-2 text-xs text-popover-foreground shadow-md">
                    <p className="mb-1 font-medium">{formatDate(String(label))}</p>
                    <ul className="grid gap-0.5">
                      {SERIES.map((s) => (
                        <li key={s.key} className="flex items-center gap-2">
                          <span className="size-2 rounded-full" style={{ background: s.color }} />
                          {s.label}: <strong>{formatNumber(ponto[s.key] as number | null)}</strong>
                        </li>
                      ))}
                    </ul>
                  </div>
                )
              }}
            />
            <Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />
            <Bar
              dataKey="new_creatives"
              name="Criativos novos no dia"
              fill={COR_NOVOS}
              fillOpacity={0.55}
              maxBarSize={18}
              isAnimationActive={animar}
              {...ANIMACAO_DO_GRAFICO}
            />
            <Line
              type="monotone"
              dataKey="active_ads"
              name="Anúncios ativos"
              stroke={COR_ANUNCIOS}
              strokeWidth={2}
              dot={poucos ? { r: 4, fill: COR_ANUNCIOS } : false}
              activeDot={{ r: 5 }}
              connectNulls
              isAnimationActive={animar}
              {...ANIMACAO_DO_GRAFICO}
            />
            <Line
              type="monotone"
              dataKey="active_creatives"
              name="Criativos ativos"
              stroke={COR_CRIATIVOS}
              strokeWidth={2}
              dot={poucos ? { r: 4, fill: COR_CRIATIVOS } : false}
              activeDot={{ r: 5 }}
              connectNulls
              isAnimationActive={animar}
              {...ANIMACAO_DO_GRAFICO}
            />
          </ComposedChart>
        </ResponsiveContainer>
      ) : null}
    </div>
  )
}
