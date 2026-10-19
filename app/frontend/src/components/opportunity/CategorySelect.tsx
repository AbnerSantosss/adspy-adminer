import { Select } from '@/components/ui/select'
import { CATEGORIAS } from '@/lib/categories'

interface CategorySelectProps {
  value: string
  onChange: (value: string) => void
  /** Texto da opção vazia (padrão "Todas as categorias"). */
  todas?: string
  className?: string
  id?: string
}

const PRIORITARIAS = CATEGORIAS.filter((c) => c.prioritaria)
const DEMAIS = CATEGORIAS.filter((c) => !c.prioritaria)

/**
 * Seletor de categoria do plano v4. Os nichos prioritários (desempenho masculino, calvície,
 * emagrecimento) vêm primeiro, num grupo próprio. Ver [[plano-v4-inteligencia-de-oportunidades]].
 */
export function CategorySelect({ value, onChange, todas = 'Todas as categorias', className, id }: CategorySelectProps) {
  const conhecida = !value || CATEGORIAS.some((c) => c.key === value)
  return (
    <Select
      id={id}
      aria-label="Categoria"
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className={className}
    >
      <option value="">{todas}</option>
      <optgroup label="Nichos prioritários">
        {PRIORITARIAS.map((c) => (
          <option key={c.key} value={c.key}>
            {c.label}
          </option>
        ))}
      </optgroup>
      <optgroup label="Outras categorias">
        {DEMAIS.map((c) => (
          <option key={c.key} value={c.key}>
            {c.label}
          </option>
        ))}
      </optgroup>
      {conhecida ? null : <option value={value}>{value}</option>}
    </Select>
  )
}
