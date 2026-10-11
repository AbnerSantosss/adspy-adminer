import type { ReactNode } from 'react'
import { ChevronDown, SlidersHorizontal } from 'lucide-react'

export function FilterDisclosure({ label, count = 0, children }: { label: string; count?: number; children: ReactNode }) {
  return <details className="filter-panel mb-4 rounded-lg border bg-card">
    <summary><SlidersHorizontal size={16} aria-hidden="true" />{label}{count > 0 ? <span className="rounded bg-primary/10 px-2 py-0.5 text-primary">{count}</span> : null}<ChevronDown size={16} aria-hidden="true" /></summary>
    <div className="px-4 pb-4">{children}</div>
  </details>
}
