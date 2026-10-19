import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Toaster } from 'sonner'
import App from './App'
import { TooltipProvider } from '@/components/ui/tooltip'
import { ApiError } from '@/lib/api'
import { MotionProvider } from '@/lib/motion'
// Inter variável servida pelo próprio app (funciona sem internet). Só o subconjunto latino, declarado
// no próprio index.css (o pacote inteiro trazia também cirílico, grego e vietnamita).
import './index.css'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 60_000,
      refetchOnWindowFocus: false,
      // Não insiste quando a API respondeu com erro conhecido (4xx).
      retry: (tentativas, erro) =>
        !(erro instanceof ApiError && erro.status >= 400 && erro.status < 500) && tentativas < 2,
    },
  },
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <MotionProvider>
        <TooltipProvider delayDuration={200}>
          <BrowserRouter>
            <App />
          </BrowserRouter>
          <Toaster position="bottom-right" richColors closeButton theme="system" />
        </TooltipProvider>
      </MotionProvider>
    </QueryClientProvider>
  </StrictMode>,
)
