import type { LucideIcon } from 'lucide-react'
import { Hammer } from 'lucide-react'
import { PageHeader } from '@/components/layout/PageHeader'
import { EmptyState } from './EmptyState'

interface ConstructionPageProps {
  title: string
  /** Uma frase do que vai aparecer nesta tela. */
  willShow: string
  icon?: LucideIcon
}

/** Tela provisória: mostra o título e explica o que vem depois. */
export function ConstructionPage({ title, willShow, icon = Hammer }: ConstructionPageProps) {
  return (
    <div>
      <PageHeader title={title} />
      <EmptyState icon={icon} title="Em construção" description={willShow} />
    </div>
  )
}
