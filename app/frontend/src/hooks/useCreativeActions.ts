import { toast } from 'sonner'
import { useUpdateCreative, type CreativePatch } from '@/hooks/useCreatives'
import { ApiError } from '@/lib/api'

/** Salva favorito / "não é campeão" e avisa com um toast. */
export function useCreativeActions(id: number) {
  const mutacao = useUpdateCreative()

  async function aplicar(patch: CreativePatch, sucesso: string, desfazer?: CreativePatch) {
    try {
      await mutacao.mutateAsync({ id, patch })
      toast.success(
        sucesso,
        desfazer ? { action: { label: 'Desfazer', onClick: () => void aplicar(desfazer, 'Desfeito.') } } : undefined,
      )
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : 'Não consegui salvar a mudança. Tente de novo.')
    }
  }

  return {
    pendente: mutacao.isPending,
    favoritar: (favorito: boolean) =>
      aplicar(
        { favorite: favorito },
        favorito ? 'Criativo adicionado aos favoritos.' : 'Criativo tirado dos favoritos.',
      ),
    naoEhCampeao: (valor: boolean) =>
      aplicar(
        { not_champion: valor },
        valor
          ? 'Marcado como “não é campeão”. Ele deixa de receber o selo de campeão.'
          : 'Voltou a poder receber o selo de campeão.',
        valor ? { not_champion: false } : undefined,
      ),
  }
}
