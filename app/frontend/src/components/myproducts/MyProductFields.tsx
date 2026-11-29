import { Input, Textarea } from '@/components/ui/input'
import { erroDoLinkDaFoto } from '@/lib/myProducts'
import type { MyProductInput } from '@/lib/types'

interface MyProductFieldsProps {
  value: MyProductInput
  onChange: (valor: MyProductInput) => void
  /** Prefixo para os ids dos campos (vários formulários na mesma tela). */
  idPrefix: string
}

/**
 * Os campos que descrevem o produto do usuário. Usado no diálogo de roteiro e em Configurações.
 * Quem usa confere o link da foto com `erroDoLinkDaFoto` antes de enviar.
 */
export function MyProductFields({ value, onChange, idPrefix }: MyProductFieldsProps) {
  const set = (campo: keyof MyProductInput, v: string) => onChange({ ...value, [campo]: v })
  const campo = (id: string) => `${idPrefix}-${id}`
  const erroDoLink = erroDoLinkDaFoto(value.image_url)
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
      <div className="grid gap-1.5">
        <label htmlFor={campo('aparencia')} className="text-sm font-medium">
          Como é o produto
        </label>
        <Textarea
          id={campo('aparencia')}
          value={value.appearance ?? ''}
          onChange={(e) => set('appearance', e.target.value)}
          rows={2}
          placeholder="Ex.: escova azul com cabo branco, caixa kraft com o logo em preto"
          aria-describedby={campo('aparencia-ajuda')}
        />
        <p id={campo('aparencia-ajuda')} className="text-xs text-muted-foreground">
          Cor, formato, embalagem e rótulo. Entra nos prompts quando o vídeo for gerado com IA.
        </p>
      </div>
      <div className="grid gap-1.5">
        <label htmlFor={campo('foto')} className="text-sm font-medium">
          Link da foto do produto
        </label>
        <Input
          id={campo('foto')}
          type="url"
          inputMode="url"
          value={value.image_url ?? ''}
          onChange={(e) => set('image_url', e.target.value)}
          placeholder="https://…"
          aria-invalid={!!erroDoLink}
          aria-describedby={campo('foto-ajuda')}
        />
        {erroDoLink ? (
          <p id={campo('foto-ajuda')} role="alert" className="text-xs text-danger">
            {erroDoLink}
          </p>
        ) : (
          <p id={campo('foto-ajuda')} className="text-xs text-muted-foreground">
            Foto real, de frente e bem iluminada. É a referência que você envia ao gerador de vídeo.
          </p>
        )}
      </div>
    </div>
  )
}
