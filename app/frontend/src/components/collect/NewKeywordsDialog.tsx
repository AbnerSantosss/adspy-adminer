import { useState, type FormEvent } from 'react'
import { toast } from 'sonner'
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
import { Select } from '@/components/ui/select'
import { useCreateKeyword } from '@/hooks/useKeywords'
import { useMetaOptions } from '@/hooks/useMetaOptions'
import { ApiError } from '@/lib/api'
import { countryName } from '@/lib/format'

const PAISES_PADRAO = ['BR', 'US', 'PT', 'MX', 'AR', 'ES']
const IDIOMAS = [
  { value: 'pt', label: 'Português' },
  { value: 'en', label: 'Inglês' },
  { value: 'es', label: 'Espanhol' },
]

function idiomaDoPais(pais: string): string {
  if (pais === 'BR' || pais === 'PT') return 'pt'
  if (pais === 'US' || pais === 'GB' || pais === 'CA' || pais === 'AU') return 'en'
  return 'es'
}

interface Props {
  open: boolean
  onOpenChange: (open: boolean) => void
}

export function NewKeywordsDialog({ open, onOpenChange }: Props) {
  const { data: opcoes } = useMetaOptions()
  const criar = useCreateKeyword()
  const [termos, setTermos] = useState('')
  const [pais, setPais] = useState('BR')
  const [idioma, setIdioma] = useState('pt')
  const [nicho, setNicho] = useState('')
  const [enviando, setEnviando] = useState(false)

  const paises = opcoes?.countries?.length ? opcoes.countries : PAISES_PADRAO
  const lista = Array.from(new Set(termos.split('\n').map((t) => t.trim()).filter(Boolean)))

  function mudarPais(novo: string) {
    setPais(novo)
    setIdioma(idiomaDoPais(novo))
  }

  async function enviar(e: FormEvent) {
    e.preventDefault()
    if (!lista.length) return
    setEnviando(true)
    let criadas = 0
    const falhas: string[] = []
    for (const term of lista) {
      try {
        await criar.mutateAsync({
          term,
          country: pais,
          language: idioma,
          niche: nicho.trim() || null,
        })
        criadas++
      } catch (err) {
        falhas.push(`“${term}”: ${err instanceof ApiError ? err.detail : 'não foi possível cadastrar'}`)
      }
    }
    setEnviando(false)
    if (criadas) {
      toast.success(criadas === 1 ? 'Palavra-chave cadastrada.' : `${criadas} palavras-chave cadastradas.`)
    }
    if (falhas.length) {
      toast.error(`Não cadastrei ${falhas.length === 1 ? 'esta' : 'estas'}: ${falhas.join(' · ')}`)
      // mantém só as que falharam para o usuário corrigir
      setTermos(lista.filter((t) => falhas.some((f) => f.startsWith(`“${t}”`))).join('\n'))
    } else {
      setTermos('')
      setNicho('')
      onOpenChange(false)
    }
  }

  return (
    <Dialog open={open} onOpenChange={(v) => !enviando && onOpenChange(v)}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Novas palavras-chave</DialogTitle>
          <DialogDescription>
            Escreva um termo por linha. Todos serão cadastrados com o mesmo país, idioma e nicho.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={enviar} className="grid gap-4">
          <label className="grid gap-1.5 text-sm font-medium">
            Termos (um por linha)
            <Textarea
              value={termos}
              onChange={(e) => setTermos(e.target.value)}
              rows={6}
              placeholder={'escova alisadora\nmassageador cervical\nkit skincare'}
              autoFocus
            />
            <span className="text-xs font-normal text-muted-foreground">
              {lista.length === 0
                ? 'Nenhum termo ainda.'
                : lista.length === 1
                  ? '1 termo para cadastrar.'
                  : `${lista.length} termos para cadastrar.`}
            </span>
          </label>

          <div className="grid grid-cols-2 gap-3">
            <label className="grid gap-1.5 text-sm font-medium">
              País
              <Select value={pais} onChange={(e) => mudarPais(e.target.value)} className="w-full">
                {paises.map((c) => (
                  <option key={c} value={c}>
                    {countryName(c) === c ? c : `${countryName(c)} (${c})`}
                  </option>
                ))}
              </Select>
            </label>
            <label className="grid gap-1.5 text-sm font-medium">
              Idioma
              <Select value={idioma} onChange={(e) => setIdioma(e.target.value)} className="w-full">
                {IDIOMAS.map((i) => (
                  <option key={i.value} value={i.value}>
                    {i.label}
                  </option>
                ))}
              </Select>
            </label>
          </div>

          <label className="grid gap-1.5 text-sm font-medium">
            Nicho (opcional)
            <Input
              value={nicho}
              onChange={(e) => setNicho(e.target.value)}
              list="nichos-conhecidos"
              placeholder="Ex.: beleza, casa, emagrecimento"
            />
            <datalist id="nichos-conhecidos">
              {(opcoes?.niches ?? []).map((n) => (
                <option key={n} value={n} />
              ))}
            </datalist>
          </label>

          <DialogFooter>
            <Button type="button" variant="ghost" onClick={() => onOpenChange(false)} disabled={enviando}>
              Cancelar
            </Button>
            <Button type="submit" loading={enviando} disabled={!lista.length || enviando}>
              {enviando ? 'Cadastrando…' : lista.length > 1 ? `Cadastrar ${lista.length} termos` : 'Cadastrar'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
