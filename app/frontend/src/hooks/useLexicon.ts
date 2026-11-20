import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  acceptLexiconSuggestion,
  createLexiconTerm,
  deleteLexiconTerm,
  getLexiconSuggestions,
  getLexiconTerms,
  getLexiconTree,
  reclassifyLexicon,
  rejectLexiconSuggestion,
  testLexicon,
  updateLexiconTerm,
  type LexiconSuggestionsParams,
  type LexiconTermsParams,
} from '@/lib/api'
import type { LexiconAcceptIn, LexiconTermIn, LexiconTermPatch, LexiconTestIn } from '@/lib/types'

/**
 * Dicionário dos nichos sensíveis (léxico): árvore, termos, sugestões, teste de texto e
 * reclassificação. Ver [[dicionario-nichos-sensiveis]] e [[contrato-api]].
 */

const BASE = ['lexicon'] as const

export function useLexiconTree(enabled = true) {
  return useQuery({
    queryKey: [...BASE, 'tree'],
    queryFn: getLexiconTree,
    enabled,
    staleTime: 60_000,
    retry: false,
  })
}

export function useLexiconTerms(params: LexiconTermsParams, enabled = true) {
  return useQuery({
    queryKey: [...BASE, 'terms', params],
    queryFn: () => getLexiconTerms(params),
    enabled,
    staleTime: 30_000,
    placeholderData: keepPreviousData,
    retry: false,
  })
}

export function useLexiconSuggestions(params: LexiconSuggestionsParams, enabled = true) {
  return useQuery({
    queryKey: [...BASE, 'suggestions', params],
    queryFn: () => getLexiconSuggestions(params),
    enabled,
    staleTime: 30_000,
    placeholderData: keepPreviousData,
    retry: false,
  })
}

/** Depois de mexer no dicionário: árvore, termos e sugestões recarregam. */
function invalidarDicionario(qc: ReturnType<typeof useQueryClient>) {
  qc.invalidateQueries({ queryKey: BASE })
}

export function useCreateLexiconTerm() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: LexiconTermIn) => createLexiconTerm(body),
    onSuccess: () => invalidarDicionario(qc),
  })
}

export function useUpdateLexiconTerm() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, patch }: { id: number; patch: LexiconTermPatch }) => updateLexiconTerm(id, patch),
    onSuccess: () => invalidarDicionario(qc),
  })
}

export function useDeleteLexiconTerm() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => deleteLexiconTerm(id),
    onSuccess: () => invalidarDicionario(qc),
  })
}

export function useAcceptSuggestion() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, body }: { id: number; body?: LexiconAcceptIn }) => acceptLexiconSuggestion(id, body),
    onSuccess: () => invalidarDicionario(qc),
  })
}

export function useRejectSuggestion() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => rejectLexiconSuggestion(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: [...BASE, 'suggestions'] }),
  })
}

/** Testa um texto no classificador (nada é gravado). */
export function useTestLexicon() {
  return useMutation({ mutationFn: (body: LexiconTestIn) => testLexicon(body) })
}

/** Põe na fila a reclassificação de todos os criativos com o dicionário de agora. */
export function useReclassifyLexicon() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: reclassifyLexicon,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['jobs'] })
    },
  })
}
