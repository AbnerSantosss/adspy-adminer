import { useState } from 'react'
import { PaperPlaneTilt } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { ErrorState } from '@/components/common/ErrorState'
import { PathsDialog } from '@/components/common/PathsDialog'
import { Skeleton } from '@/components/common/Skeleton'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { useHealth } from '@/hooks/useHealth'
import { useDigestTest } from '@/hooks/useOps'
import { ApiError } from '@/lib/api'
import { formatDateTime } from '@/lib/format'

/** "E-mail": situação do resumo diário por e-mail e botão para enviar um teste. */
export function EmailSection() {
  const { data, isPending, isError, error, refetch } = useHealth()
  const teste = useDigestTest()
  const [caminho, setCaminho] = useState<string | null>(null)
  const ligado = data?.smtp_enabled === true
  const resumo = data?.digest

  async function enviarTeste() {
    try {
      const r = await teste.mutateAsync()
      const texto =
        r.message ||
        (r.sent ? 'E-mail de teste enviado.' : 'O e-mail não está ligado. Salvei o resumo em um arquivo.')
      if (r.sent) toast.success(texto)
      else toast.info(texto)
      if (r.path) setCaminho(r.path)
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : 'Não consegui gerar o e-mail de teste.')
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">E-mail</CardTitle>
        <CardDescription>
          Todo dia o sistema pode mandar um resumo do que aconteceu: campeões novos, produtos esquentando e avisos.
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3 text-sm">
        {isPending ? <Skeleton className="h-28" /> : null}
        {isError && !data ? (
          <ErrorState
            className="py-6"
            message={error instanceof Error ? error.message : undefined}
            onRetry={() => refetch()}
          />
        ) : null}
        {data ? (
        <>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-muted-foreground">Envio por e-mail</span>
          <Badge variant={ligado ? 'success' : 'secondary'}>{ligado ? 'ligado' : 'desligado'}</Badge>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-muted-foreground">Destinatário</span>
          <span className="font-medium">{resumo?.to_masked || '—'}</span>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-muted-foreground">Horário do resumo</span>
          <span className="font-medium">{resumo?.time || '—'}</span>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-muted-foreground">Último envio</span>
          <span className="font-medium">{resumo?.last_sent_at ? formatDateTime(resumo.last_sent_at) : '—'}</span>
        </div>
        </>
        ) : null}
        <p className="text-muted-foreground">
          Os dados do servidor de e-mail (endereço, usuário e senha) ficam no arquivo{' '}
          <code className="rounded bg-muted px-1">.env</code>, por segurança, e não são mostrados nem editados aqui.
          Depois de mudar o <code className="rounded bg-muted px-1">.env</code>, reinicie a API.
          {ligado ? '' : ' Enquanto o envio estiver desligado, o resumo é salvo em um arquivo no seu computador.'}
        </p>
        <div>
          <Button variant="outline" onClick={enviarTeste} loading={teste.isPending} disabled={teste.isPending}>
            <PaperPlaneTilt weight="duotone" />
            {teste.isPending ? 'Enviando…' : 'Enviar teste'}
          </Button>
        </div>
      </CardContent>

      <PathsDialog
        open={caminho !== null}
        onOpenChange={(v) => (v ? null : setCaminho(null))}
        title="Resumo salvo em arquivo"
        description="O e-mail de teste foi gravado neste arquivo. Abra no seu computador para ver como o resumo fica."
        paths={caminho ? [caminho] : []}
      />
    </Card>
  )
}
