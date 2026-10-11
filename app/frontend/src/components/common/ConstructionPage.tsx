import type { Icon as PhosphorIcon } from '@phosphor-icons/react'
import { Hammer } from '@phosphor-icons/react'
import { PageHeader } from '@/components/layout/PageHeader'
import { EmptyState } from './EmptyState'

interface ConstructionPageProps {
  title: string
  /** Uma frase do que vai aparecer nesta tela. */
  willShow: string
  icon?: PhosphorIcon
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
