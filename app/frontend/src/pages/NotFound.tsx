import { Link } from 'react-router-dom'
import { Compass } from '@phosphor-icons/react'
import { EmptyState } from '@/components/common/EmptyState'
import { Button } from '@/components/ui/button'

export default function NotFound() {
  return (
    <EmptyState
      icon={Compass}
      title="Página não encontrada"
      description="O endereço que você abriu não existe ou foi trocado de lugar."
      action={
        <>
          <Button asChild>
            <Link to="/">Ir para Hoje</Link>
          </Button>
          <Button asChild variant="outline">
            <Link to="/criativos">Ver criativos</Link>
          </Button>
        </>
      }
      className="mt-10"
    />
  )
}
