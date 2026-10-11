import { useEffect, useRef, useState } from 'react'
import { Check, Copy } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { Button, type ButtonProps } from '@/components/ui/button'

interface CopyButtonProps extends Omit<ButtonProps, 'onClick'> {
  text: string
  label?: string
}

export function CopyButton({ text, label = 'Copiar', variant = 'outline', size = 'sm', ...props }: CopyButtonProps) {
  const [copied, setCopied] = useState(false)
  const timer = useRef<number | undefined>(undefined)

  useEffect(() => () => window.clearTimeout(timer.current), [])

  async function copy() {
    try {
      await navigator.clipboard.writeText(text)
      setCopied(true)
      window.clearTimeout(timer.current)
      timer.current = window.setTimeout(() => setCopied(false), 1800)
    } catch {
      toast.error('Não consegui copiar. Selecione o texto e copie à mão.')
    }
  }

  return (
    <Button variant={variant} size={size} onClick={copy} {...props}>
      {copied ? <Check weight="bold" /> : <Copy weight="duotone" />}
      {copied ? 'Copiado' : label}
    </Button>
  )
}
