import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { formatDate, formatDayMonth, formatNumber } from '@/lib/format'
import { ANIMACAO_DO_GRAFICO, useChartReveal } from '@/lib/motion'
import type { DailyStat } from '@/lib/types'

export interface SeriesDef {
  key: string
  label: string
  color: string
}

const EIXO = { fill: 'hsl(var(--muted-foreground))', fontSize: 11 }

interface SeriesChartProps {
  data: Record<string, unknown>[]
  series: SeriesDef[]
  /** Campos extras que aparecem só na janelinha do mouse. */
  extras?: { key: string; label: string }[]
  height?: number
}

/**
 * Gráfico de linhas por dia. Eixo X em dd/MM, textos em português, cores que valem para tema claro e escuro.
 * As linhas se desenham (600 ms) só quando o gráfico entra na tela; com movimento reduzido, aparecem prontas.
 */
export function SeriesChart({ data, series, extras = [], height = 260 }: SeriesChartProps) {
  const poucos = data.length <= 2
  const { ref: refDoGrafico, visto, animar } = useChartReveal()
  return (
    <div ref={refDoGrafico} style={{ height }} className="w-full">
      {visto ? (
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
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
                      {series.map((s) => (
                        <li key={s.key} className="flex items-center gap-2">
                          <span className="size-2 rounded-full" style={{ background: s.color }} />
                          {s.label}: <strong>{formatNumber(ponto[s.key] as number | null)}</strong>
                        </li>
                      ))}
                      {extras.map((e) => (
                        <li key={e.key} className="text-muted-foreground">
                          {e.label}: {formatNumber(ponto[e.key] as number | null)}
                        </li>
                      ))}
                    </ul>
                  </div>
                )
              }}
            />
            <Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />
            {series.map((s) => (
              <Line
                key={s.key}
                type="monotone"
                dataKey={s.key}
                name={s.label}
                stroke={s.color}
                strokeWidth={2}
                dot={poucos ? { r: 4, fill: s.color } : false}
                activeDot={{ r: 5 }}
                connectNulls
                isAnimationActive={animar}
                {...ANIMACAO_DO_GRAFICO}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      ) : null}
    </div>
  )
}

export const COR_ANUNCIOS = 'hsl(var(--primary))'
export const COR_CRIATIVOS = '#10b981'

/** Gráfico diário de uma página ou concorrente: anúncios ativos e criativos ativos (novos e pausados na janelinha). */
export function DailyChart({ data, height }: { data: DailyStat[]; height?: number }) {
  return (
    <SeriesChart
      data={data as unknown as Record<string, unknown>[]}
      height={height}
      series={[
        { key: 'active_ads', label: 'Anúncios ativos', color: COR_ANUNCIOS },
        { key: 'active_creatives', label: 'Criativos ativos', color: COR_CRIATIVOS },
      ]}
      extras={[
        { key: 'new_creatives', label: 'Criativos novos no dia' },
        { key: 'paused_creatives', label: 'Criativos pausados no dia' },
      ]}
    />
  )
}
