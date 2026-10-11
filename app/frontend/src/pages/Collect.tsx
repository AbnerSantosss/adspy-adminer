import { useSearchParams } from 'react-router-dom'
import { HealthTab } from '@/components/collect/HealthTab'
import { KeywordsTab } from '@/components/collect/KeywordsTab'
import { PagesTab } from '@/components/collect/PagesTab'
import { RunsTab } from '@/components/collect/RunsTab'
import { PageHeader } from '@/components/layout/PageHeader'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'

const ABAS = ['palavras-chave', 'execucoes', 'paginas', 'saude'] as const
type Aba = (typeof ABAS)[number]

export default function Collect() {
  const [searchParams, setSearchParams] = useSearchParams()
  const pedida = searchParams.get('aba') as Aba | null
  const aba: Aba = pedida && ABAS.includes(pedida) ? pedida : 'palavras-chave'

  function mudarAba(valor: string) {
    setSearchParams(valor === 'palavras-chave' ? {} : { aba: valor })
  }

  return (
    <div>
      <PageHeader
        title="Central de coleta"
        description="Aqui você diz ao sistema o que procurar e acompanha o que ele já buscou."
      />
      <Tabs value={aba} onValueChange={mudarAba}>
        <TabsList>
          <TabsTrigger value="palavras-chave">Palavras-chave</TabsTrigger>
          <TabsTrigger value="execucoes">Execuções</TabsTrigger>
          <TabsTrigger value="paginas">Páginas</TabsTrigger>
          <TabsTrigger value="saude">Saúde</TabsTrigger>
        </TabsList>
        <TabsContent value="palavras-chave">
          <KeywordsTab />
        </TabsContent>
        <TabsContent value="execucoes">
          <RunsTab />
        </TabsContent>
        <TabsContent value="paginas">
          <PagesTab />
        </TabsContent>
        <TabsContent value="saude">
          <HealthTab />
        </TabsContent>
      </Tabs>
    </div>
  )
}
