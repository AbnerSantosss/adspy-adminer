import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { CopyButton } from '@/components/common/CopyButton'

interface PathsDialogProps {
  open: boolean
  onOpenChange: (aberto: boolean) => void
  title: string
  description?: string
  /** Caminhos gerados. */
  paths: string[]
}

/** Mostra onde as fichas exportadas foram gravadas, com "Copiar caminho". */
export function PathsDialog({ open, onOpenChange, title, description, paths }: PathsDialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-xl">
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>
            {description ?? 'Abra a pasta no seu computador. As fichas são arquivos Markdown, prontos para o Obsidian.'}
          </DialogDescription>
        </DialogHeader>
        <ul className="grid max-h-72 gap-2 overflow-y-auto">
          {paths.map((p) => (
            <li key={p} className="flex items-center gap-2 rounded-md border bg-muted/40 p-2">
              <code className="min-w-0 flex-1 break-all text-xs">{p}</code>
              <CopyButton text={p} label="Copiar caminho" />
            </li>
          ))}
        </ul>
        <DialogFooter>
          <Button onClick={() => onOpenChange(false)}>Fechar</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
