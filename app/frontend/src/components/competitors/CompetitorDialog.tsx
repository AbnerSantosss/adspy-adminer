import { useState } from 'react'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input, Textarea } from '@/components/ui/input'

interface CompetitorDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  title: string
  confirmLabel: string
  initial?: { name: string; notes: string }
  pending?: boolean
  onSubmit: (values: { name: string; notes: string }) => void
}

/** Diálogo de nome + observações, usado para criar e para editar concorrente. */
export function CompetitorDialog(props: CompetitorDialogProps) {
  // Reinicia os campos toda vez que o diálogo abre.
  return (
    <Dialog open={props.open} onOpenChange={props.onOpenChange}>
      <DialogContent className="max-w-md">{props.open ? <Formulario {...props} /> : null}</DialogContent>
    </Dialog>
  )
}

function Formulario({ title, confirmLabel, initial, pending, onSubmit, onOpenChange }: CompetitorDialogProps) {
  const [name, setName] = useState(initial?.name ?? '')
  const [notes, setNotes] = useState(initial?.notes ?? '')
  const valido = name.trim().length > 0

  return (
    <form
      className="grid gap-4"
      onSubmit={(e) => {
        e.preventDefault()
        if (valido) onSubmit({ name: name.trim(), notes: notes.trim() })
      }}
    >
      <DialogHeader>
        <DialogTitle>{title}</DialogTitle>
        <DialogDescription>
          Dê um nome fácil de reconhecer. As páginas do Facebook dele você adiciona na próxima tela.
        </DialogDescription>
      </DialogHeader>

      <label className="grid gap-1.5 text-sm font-medium">
        Nome
        <Input
          autoFocus
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Ex.: Loja da Maria"
          maxLength={120}
        />
      </label>

      <label className="grid gap-1.5 text-sm font-medium">
        Observações (opcional)
        <Textarea
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          placeholder="Ex.: vende escovas alisadoras, anuncia muito em vídeo"
          rows={3}
        />
      </label>

      <DialogFooter>
        <Button type="button" variant="ghost" onClick={() => onOpenChange(false)}>
          Cancelar
        </Button>
        <Button type="submit" loading={pending} disabled={!valido || pending}>
          {pending ? 'Salvando…' : confirmLabel}
        </Button>
      </DialogFooter>
    </form>
  )
}
