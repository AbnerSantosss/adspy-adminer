import { FolderOpen } from '@phosphor-icons/react'
import { CopyButton } from '@/components/common/CopyButton'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { useHealth } from '@/hooks/useHealth'

/** "Exportação": onde as fichas em Markdown são gravadas e como levá-las para o cofre do Obsidian. */
export function ExportSection() {
  const { data } = useHealth()
  const pasta = data?.paths?.export_dir ?? null

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Exportação</CardTitle>
        <CardDescription>Onde ficam as fichas de criativos e de coleções que você exporta.</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3 text-sm">
        <div className="grid gap-1.5">
          <span className="text-xs font-medium text-muted-foreground">Pasta de exportação</span>
          {pasta ? (
            <div className="flex flex-wrap items-center gap-2 rounded-md border bg-muted/40 p-2">
              <FolderOpen weight="duotone" className="size-4 shrink-0 text-muted-foreground" />
              <code className="min-w-0 flex-1 break-all text-xs">{pasta}</code>
              <CopyButton text={pasta} label="Copiar caminho" />
            </div>
          ) : (
            <p className="text-muted-foreground">
              A API ainda não informou a pasta. O padrão é a pasta <code className="rounded bg-muted px-1">fichas</code> na raiz do projeto.
            </p>
          )}
        </div>
        <p className="text-muted-foreground">
          Cada ficha é um arquivo Markdown. Elas caem na pasta{' '}
          <code className="rounded bg-muted px-1">fichas</code>, na raiz do projeto, que já é o seu cofre do Obsidian: abra o
          cofre e elas aparecem lá. O caminho acima é o de dentro do contêiner (<code className="rounded bg-muted px-1">/fichas</code>{' '}
          é a mesma pasta). Para mudar, troque o volume e o <code className="rounded bg-muted px-1">EXPORT_DIR</code> no{' '}
          <code className="rounded bg-muted px-1">docker-compose.yml</code> e reinicie.
        </p>
      </CardContent>
    </Card>
  )
}
