import { Input, Textarea } from '@/components/ui/input'
import type { MyProductInput } from '@/lib/types'

interface MyProductFieldsProps {
  value: MyProductInput
  onChange: (valor: MyProductInput) => void
  /** Prefixo para os ids dos campos (vários formulários na mesma tela). */
  idPrefix: string
}

/** Os seis campos que descrevem o produto do usuário. Usado no diálogo de roteiro e em Configurações. */
export function MyProductFields({ value, onChange, idPrefix }: MyProductFieldsProps) {
  const set = (campo: keyof MyProductInput, v: string) => onChange({ ...value, [campo]: v })
  const campo = (id: string) => `${idPrefix}-${id}`
  return (
    <div className="grid gap-3">
      <div className="grid gap-1.5">
        <label htmlFor={campo('nome')} className="text-sm font-medium">
          Nome do produto
        </label>
        <Input
          id={campo('nome')}
          value={value.name ?? ''}
          onChange={(e) => set('name', e.target.value)}
          placeholder="Ex.: Escova alisadora Liss Pro"
        />
      </div>
      <div className="grid gap-1.5">
        <label htmlFor={campo('publico')} className="text-sm font-medium">
          Público
        </label>
        <Input
          id={campo('publico')}
          value={value.audience ?? ''}
          onChange={(e) => set('audience', e.target.value)}
          placeholder="Ex.: mulheres de 25 a 45 anos com cabelo crespo"
        />
      </div>
      <div className="grid gap-1.5">
        <label htmlFor={campo('promessa')} className="text-sm font-medium">
          Promessa
        </label>
        <Input
          id={campo('promessa')}
          value={value.promise ?? ''}
          onChange={(e) => set('promise', e.target.value)}
          placeholder="Ex.: cabelo liso em 10 minutos, sem chapinha"
        />
      </div>
      <div className="grid gap-1.5">
        <label htmlFor={campo('preco')} className="text-sm font-medium">
          Preço
        </label>
        <Input
          id={campo('preco')}
          value={value.price ?? ''}
          onChange={(e) => set('price', e.target.value)}
          placeholder="Ex.: R$ 149,90 em até 12x"
          className="max-w-xs"
        />
      </div>
      <div className="grid gap-1.5">
        <label htmlFor={campo('prova')} className="text-sm font-medium">
          Prova
        </label>
        <Textarea
          id={campo('prova')}
          value={value.proof ?? ''}
          onChange={(e) => set('proof', e.target.value)}
          rows={2}
          placeholder="Depoimentos, antes e depois, selos, números de vendas…"
        />
      </div>
      <div className="grid gap-1.5">
        <label htmlFor={campo('obs')} className="text-sm font-medium">
          Observações
        </label>
        <Textarea
          id={campo('obs')}
          value={value.notes ?? ''}
          onChange={(e) => set('notes', e.target.value)}
          rows={2}
          placeholder="Tom de voz, o que não pode ser dito, diferenciais…"
        />
      </div>
    </div>
  )
}
