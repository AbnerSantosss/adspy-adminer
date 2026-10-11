import { CaretLeft, CaretRight } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { formatNumber } from '@/lib/format'

interface PaginationProps {
  page: number
  pageSize: number
  total: number
  onChange: (page: number) => void
}

export function Pagination({ page, pageSize, total, onChange }: PaginationProps) {
  const pages = Math.max(1, Math.ceil(total / pageSize))
  if (total <= pageSize) return null
  const from = (page - 1) * pageSize + 1
  const to = Math.min(total, page * pageSize)

  return (
    <nav aria-label="Paginação" className="pagination-bar flex items-center justify-between gap-3 pt-2">
      <p className="text-sm text-muted-foreground">
        Mostrando {formatNumber(from)} a {formatNumber(to)} de {formatNumber(total)}
      </p>
      <div className="pagination-controls">
        <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => onChange(page - 1)}>
          <CaretLeft weight="bold" />
          Anterior
        </Button>
        <span className="min-w-[5.5rem] text-center text-sm">
          Página {page} de {pages}
        </span>
        <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => onChange(page + 1)}>
          Próxima
          <CaretRight weight="bold" />
        </Button>
      </div>
    </nav>
  )
}
