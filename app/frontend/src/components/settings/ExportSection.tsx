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
              A API ainda não informou a pasta. O padrão é <code className="rounded bg-muted px-1">app/data/export</code>.
            </p>
          )}
        </div>
        <p className="text-muted-foreground">
          Cada ficha é um arquivo Markdown. Por padrão elas caem em{' '}
          <code className="rounded bg-muted px-1">app/data/export</code>, dentro do projeto. Para que apareçam direto no
          seu cofre do Obsidian, aponte o volume de exportação do <code className="rounded bg-muted px-1">docker-compose</code>{' '}
          para uma pasta do cofre e reinicie a API. O caminho mostrado acima é o que está valendo agora.
        </p>
      </CardContent>
    </Card>
  )
}
