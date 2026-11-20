import { lazy, Suspense } from 'react'
import { Route, Routes } from 'react-router-dom'
import { Skeleton } from '@/components/common/Skeleton'
import { AppLayout } from '@/components/layout/AppLayout'
import Creatives from '@/pages/Creatives'
import Today from '@/pages/Today'

// As telas menos usadas só são baixadas quando abertas (plano v3, E-05).
const Collect = lazy(() => import('@/pages/Collect'))
const CollectionDetail = lazy(() => import('@/pages/CollectionDetail'))
const Collections = lazy(() => import('@/pages/Collections'))
const CompetitorDetail = lazy(() => import('@/pages/CompetitorDetail'))
const Competitors = lazy(() => import('@/pages/Competitors'))
const CreativeDetail = lazy(() => import('@/pages/CreativeDetail'))
const Modelable = lazy(() => import('@/pages/Modelable'))
const NotFound = lazy(() => import('@/pages/NotFound'))
const PageDetail = lazy(() => import('@/pages/PageDetail'))
const Pipeline = lazy(() => import('@/pages/Pipeline'))
const ProductDetail = lazy(() => import('@/pages/ProductDetail'))
const Products = lazy(() => import('@/pages/Products'))
const Recommended = lazy(() => import('@/pages/Recommended'))
const Sensitive = lazy(() => import('@/pages/Sensitive'))
const Settings = lazy(() => import('@/pages/Settings'))
const Stores = lazy(() => import('@/pages/Stores'))

function Carregando() {
  return (
    <div className="grid gap-4" role="status" aria-label="Carregando a tela">
      <Skeleton className="h-10 w-64" />
      <Skeleton className="h-64 w-full" />
    </div>
  )
}

export default function App() {
  return (
    <Suspense fallback={<Carregando />}>
      <Routes>
        <Route element={<AppLayout />}>
          <Route index element={<Today />} />
          <Route path="criativos" element={<Creatives />} />
          <Route path="criativos/:id" element={<CreativeDetail />} />
          <Route path="modelar" element={<Modelable />} />
          <Route path="produtos" element={<Products />} />
          <Route path="produtos/:id" element={<ProductDetail />} />
          <Route path="recomendados" element={<Recommended />} />
          <Route path="sensiveis" element={<Sensitive />} />
          <Route path="lojas" element={<Stores />} />
          <Route path="concorrentes" element={<Competitors />} />
          <Route path="concorrentes/:id" element={<CompetitorDetail />} />
          <Route path="paginas/:id" element={<PageDetail />} />
          <Route path="colecoes" element={<Collections />} />
          <Route path="colecoes/:id" element={<CollectionDetail />} />
          <Route path="esteira" element={<Pipeline />} />
          <Route path="coleta" element={<Collect />} />
          <Route path="config" element={<Settings />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </Suspense>
  )
}
