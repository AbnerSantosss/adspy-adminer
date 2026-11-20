/**
 * Nichos sensíveis (plano v5): rótulos em português, abas da tela `/sensiveis`, filtros na URL e
 * os parâmetros de `GET /sensitive/*`. As chaves seguem o dicionário ([[dicionario-nichos-sensiveis]]
 * §1 e §7–§9). Chave nova que a API mandar e não estiver aqui aparece "humanizada" (sem sublinhado).
 */

import { ApiError } from '@/lib/api'
import { isBadge, SELOS } from '@/lib/selos'
import type {
  AiCompliantScriptOutput,
  CreativeSensitiveBlock,
  LexiconTestOut,
  SensitiveFacetsOut,
  SensitiveGapStatus,
  SensitiveMarket,
  SensitiveMatch,
  SensitiveRegRisk,
  SensitiveTab,
  SensitiveVerdict,
} from '@/lib/types'

// ------------------------------------------------------------------ árvore de nichos

export interface Subnicho {
  key: string
  label: string
}

export interface Nicho {
  key: string
  label: string
  grupo: GrupoNicho
  /** Nicho prioritário (aba própria, piso de coleta diário). */
  prioritario?: boolean
  subs: Subnicho[]
}

export type GrupoNicho = 'Masculino' | 'Peso e metabolismo' | 'Íntimo e feminino' | 'Dor e corpo' | 'Cabeça e sentidos'

export const GRUPOS_NICHO: GrupoNicho[] = [
  'Masculino',
  'Peso e metabolismo',
  'Íntimo e feminino',
  'Dor e corpo',
  'Cabeça e sentidos',
]

const s = (key: string, label: string): Subnicho => ({ key, label })

export const NICHOS: Nicho[] = [
  {
    key: 'desempenho_masculino',
    label: 'Desempenho masculino',
    grupo: 'Masculino',
    prioritario: true,
    subs: [
      s('disfuncao_eretil', 'Disfunção erétil'),
      s('ejaculacao_precoce', 'Ejaculação precoce'),
      s('libido_testosterona', 'Libido e testosterona'),
      s('aumento_peniano', 'Aumento peniano'),
      s('fertilidade_masculina', 'Fertilidade masculina'),
    ],
  },
  {
    key: 'prostata',
    label: 'Próstata',
    grupo: 'Masculino',
    prioritario: true,
    subs: [s('hpb_urinaria', 'Próstata aumentada e urina'), s('prostata_geral', 'Próstata em geral')],
  },
  {
    key: 'calvicie',
    label: 'Calvície',
    grupo: 'Masculino',
    prioritario: true,
    subs: [
      s('calvicie_masculina', 'Calvície masculina'),
      s('queda_feminina', 'Queda de cabelo feminina'),
      s('barba', 'Barba'),
      s('transplante_protese', 'Transplante e prótese'),
      s('couro_cabeludo', 'Couro cabeludo'),
      s('cabelos_brancos', 'Cabelos brancos'),
    ],
  },
  { key: 'ginecomastia', label: 'Ginecomastia', grupo: 'Masculino', subs: [] },
  {
    key: 'emagrecimento',
    label: 'Emagrecimento',
    grupo: 'Peso e metabolismo',
    prioritario: true,
    subs: [
      s('glp1_canetas', 'GLP-1 e canetas'),
      s('truques_receitas', 'Truques e receitas'),
      s('queimador_termogenico', 'Queimador e termogênico'),
      s('apetite_compulsao', 'Apetite e compulsão'),
      s('inchaco_retencao', 'Inchaço e retenção'),
      s('gordura_localizada', 'Gordura localizada'),
      s('lipedema', 'Lipedema'),
      s('metabolismo_hormonal', 'Metabolismo e hormônios'),
    ],
  },
  {
    key: 'diabetes_glicemia',
    label: 'Diabetes e glicemia',
    grupo: 'Peso e metabolismo',
    subs: [s('glicemia', 'Glicemia'), s('resistencia_insulina', 'Resistência à insulina')],
  },
  {
    key: 'cardio',
    label: 'Coração e circulação',
    grupo: 'Peso e metabolismo',
    subs: [s('pressao', 'Pressão'), s('colesterol', 'Colesterol'), s('circulacao_arterias', 'Circulação e artérias')],
  },
  { key: 'figado', label: 'Fígado', grupo: 'Peso e metabolismo', subs: [] },
  {
    key: 'saude_intima_feminina',
    label: 'Saúde íntima feminina',
    grupo: 'Íntimo e feminino',
    subs: [
      s('libido_feminina', 'Libido feminina'),
      s('ressecamento', 'Ressecamento'),
      s('candidiase_odor', 'Candidíase e odor'),
      s('infeccao_urinaria', 'Infecção urinária'),
      s('rejuvenescimento_intimo', 'Rejuvenescimento íntimo'),
    ],
  },
  { key: 'menopausa', label: 'Menopausa', grupo: 'Íntimo e feminino', subs: [] },
  {
    key: 'fertilidade_sop',
    label: 'Fertilidade e SOP',
    grupo: 'Íntimo e feminino',
    subs: [s('fertilidade', 'Fertilidade'), s('sop', 'Ovário policístico (SOP)'), s('endometriose', 'Endometriose')],
  },
  { key: 'incontinencia', label: 'Incontinência', grupo: 'Íntimo e feminino', subs: [] },
  {
    key: 'produtos_eroticos',
    label: 'Produtos eróticos',
    grupo: 'Íntimo e feminino',
    subs: [s('brinquedos', 'Brinquedos'), s('geis_lubrificantes', 'Géis e lubrificantes')],
  },
  {
    key: 'dor_articulacoes',
    label: 'Dor e articulações',
    grupo: 'Dor e corpo',
    subs: [s('joelho_artrose', 'Joelho e artrose'), s('coluna_ciatica', 'Coluna e ciático'), s('fibromialgia', 'Fibromialgia')],
  },
  { key: 'neuropatia', label: 'Neuropatia', grupo: 'Dor e corpo', subs: [] },
  { key: 'varizes_circulacao', label: 'Varizes', grupo: 'Dor e corpo', subs: [] },
  { key: 'hemorroidas', label: 'Hemorroidas', grupo: 'Dor e corpo', subs: [] },
  { key: 'unhas_fungos', label: 'Unhas e fungos', grupo: 'Dor e corpo', subs: [] },
  {
    key: 'pele',
    label: 'Pele',
    grupo: 'Dor e corpo',
    subs: [
      s('psoriase_dermatite', 'Psoríase e dermatite'),
      s('vitiligo', 'Vitiligo'),
      s('verrugas_acrocordons', 'Verrugas e pintas'),
      s('manchas_melasma', 'Manchas e melasma'),
      s('acne', 'Acne'),
      s('rosacea', 'Rosácea'),
    ],
  },
  {
    key: 'intestino_digestao',
    label: 'Intestino e digestão',
    grupo: 'Dor e corpo',
    subs: [
      s('intestino_preso', 'Intestino preso'),
      s('gastrite_refluxo', 'Gastrite e refluxo'),
      s('parasitas_limpeza', 'Parasitas e limpeza'),
      s('inchaco_gases', 'Inchaço e gases'),
    ],
  },
  { key: 'visao', label: 'Visão', grupo: 'Cabeça e sentidos', subs: [] },
  { key: 'audicao_zumbido', label: 'Audição e zumbido', grupo: 'Cabeça e sentidos', subs: [] },
  { key: 'memoria_cognicao', label: 'Memória', grupo: 'Cabeça e sentidos', subs: [] },
  {
    key: 'sono_ansiedade',
    label: 'Sono e ansiedade',
    grupo: 'Cabeça e sentidos',
    subs: [s('insonia', 'Insônia'), s('ansiedade_estresse', 'Ansiedade e estresse')],
  },
  { key: 'ronco_apneia', label: 'Ronco e apneia', grupo: 'Cabeça e sentidos', subs: [] },
  {
    key: 'dentes_halito',
    label: 'Dentes e hálito',
    grupo: 'Cabeça e sentidos',
    subs: [s('gengiva', 'Gengiva'), s('halito', 'Hálito'), s('clareamento', 'Clareamento')],
  },
  {
    key: 'vicios',
    label: 'Vícios',
    grupo: 'Cabeça e sentidos',
    subs: [s('cigarro', 'Cigarro'), s('alcool', 'Álcool')],
  },
]

const NICHO_POR_CHAVE = new Map(NICHOS.map((n) => [n.key, n]))
const SUBNICHO_POR_CHAVE = new Map(NICHOS.flatMap((n) => n.subs.map((x) => [x.key, { ...x, nicho: n.key }] as const)))

/** "cabelos_brancos" → "Cabelos brancos" (para chave que a tela ainda não conhece). */
export function humanizar(chave: string | null | undefined): string {
  if (!chave) return ''
  const t = chave.replace(/[_:]+/g, ' ').replace(/\s+/g, ' ').trim()
  return t ? t.charAt(0).toUpperCase() + t.slice(1) : ''
}

export function nicho(chave: string | null | undefined): Nicho | undefined {
  return chave ? NICHO_POR_CHAVE.get(chave) : undefined
}

export function rotuloNicho(chave: string | null | undefined): string {
  return nicho(chave)?.label ?? humanizar(chave)
}

export function rotuloSubnicho(chave: string | null | undefined): string {
  return (chave && SUBNICHO_POR_CHAVE.get(chave)?.label) || humanizar(chave)
}

/** Nicho dono de um subnicho (ou undefined se a chave não é conhecida). */
export function nichoDoSubnicho(chave: string | null | undefined): string | undefined {
  return chave ? SUBNICHO_POR_CHAVE.get(chave)?.nicho : undefined
}

// ------------------------------------------------------------------ abas do topo

/** Abas do topo (`tab` da API). Pelo contrato, próstata cai em "Outros sensíveis". */
export type AbaNicho = SensitiveTab

export interface DefAba {
  id: AbaNicho
  label: string
  /** Nichos da aba (para os chips de subnicho quando as contagens ainda não chegaram). Vazio = todos. */
  nichos: string[]
}

const NICHOS_PRIORITARIOS = ['desempenho_masculino', 'calvicie', 'emagrecimento']

export const ABAS: DefAba[] = [
  { id: 'desempenho_masculino', label: 'Desempenho masculino', nichos: ['desempenho_masculino'] },
  { id: 'calvicie', label: 'Calvície', nichos: ['calvicie'] },
  { id: 'emagrecimento', label: 'Emagrecimento', nichos: ['emagrecimento'] },
  {
    id: 'outros',
    label: 'Outros sensíveis',
    nichos: NICHOS.filter((n) => !NICHOS_PRIORITARIOS.includes(n.key)).map((n) => n.key),
  },
  { id: 'todos', label: 'Todos', nichos: [] },
]

export const ABA_PADRAO: AbaNicho = 'todos'

export function defDaAba(id: AbaNicho): DefAba {
  return ABAS.find((a) => a.id === id) ?? ABAS[ABAS.length - 1]
}

/** Subnichos da aba (ou dos nichos escolhidos), na ordem do dicionário. */
export function subnichosDaAba(id: AbaNicho, nichosEscolhidos: string[]): Subnicho[] {
  const base = nichosEscolhidos.length ? nichosEscolhidos : defDaAba(id).nichos
  const lista = base.length ? base.map((k) => NICHO_POR_CHAVE.get(k)).filter((n): n is Nicho => !!n) : NICHOS
  return lista.flatMap((n) => n.subs)
}

// ------------------------------------------------------------------ dimensões

type Rotulos = Record<string, string>

export const FUNIS: Rotulos = {
  whatsapp: 'WhatsApp',
  cod_form: 'Pague na entrega (formulário)',
  vsl: 'Vídeo de vendas (VSL)',
  advertorial: 'Página com cara de notícia',
  quiz: 'Quiz',
  presell: 'Pré-venda (página ponte)',
  loja: 'Loja virtual',
  infoproduto: 'Infoproduto',
  telemedicina: 'Consulta online',
  lead_form: 'Formulário da Meta',
  desconhecido: 'Não identificado',
}

export const FUNIS_AJUDA: Rotulos = {
  whatsapp: 'O anúncio leva para uma conversa no WhatsApp.',
  cod_form: 'Página com nome e telefone, sem cartão: paga quando recebe.',
  vsl: 'Página com um vídeo longo de vendas e pouco texto.',
  advertorial: 'Página que imita uma notícia e manda para a loja.',
  quiz: 'Página com perguntas antes da oferta.',
  presell: 'Página curta com um botão para outro site.',
  loja: 'Loja virtual (Shopify, Nuvemshop, Yampi...).',
  infoproduto: 'Venda por plataforma de infoproduto (Hotmart, Kiwify...).',
  telemedicina: 'Site de consulta e receita pela internet.',
  lead_form: 'Formulário instantâneo dentro da Meta.',
  desconhecido: 'Ainda não deu para saber o caminho da venda.',
}

export const FORMATOS: Rotulos = {
  capsula: 'Cápsula',
  gotas: 'Gotas',
  gummy: 'Goma (gummy)',
  cha: 'Chá',
  po_sache: 'Pó ou sachê',
  spray: 'Spray',
  gel_creme: 'Gel ou creme',
  oleo_serum: 'Óleo ou sérum',
  adesivo: 'Adesivo',
  shampoo: 'Shampoo',
  caneta_injecao: 'Caneta ou injeção',
  aparelho: 'Aparelho',
  protocolo_programa: 'Protocolo ou programa',
  telemedicina: 'Consulta online',
  procedimento: 'Procedimento ou clínica',
}

export const GANCHOS: Rotulos = {
  segredo_revelado: 'Segredo revelado',
  mecanismo_unico: 'Causa escondida',
  receita_caseira: 'Receita caseira',
  autoridade_medica: 'Médico ou especialista',
  noticia: 'Cara de notícia',
  celebridade: 'Pessoa famosa',
  vergonha_relacionamento: 'Vergonha e relacionamento',
  medo_risco: 'Medo e alerta',
  idade: 'Idade (40+, 50+)',
  rapidez: 'Resultado rápido',
  natural: '100% natural',
  prova_social: 'Depoimentos',
  antes_depois: 'Antes e depois',
  urgencia_saida: '"Vai sair do ar"',
}

export const OFERTAS: Rotulos = {
  kit: 'Kit (leve mais)',
  pague_na_entrega: 'Pague na entrega',
  garantia: 'Garantia',
  frete_gratis: 'Frete grátis',
  desconto: 'Desconto',
  brinde: 'Brinde ou bônus',
  assinatura: 'Assinatura',
  estoque_limitado: 'Estoque limitado',
}

export const PUBLICOS: Rotulos = {
  homem: 'Homens',
  mulher: 'Mulheres',
  '40_mais': '40 anos ou mais',
  '60_mais': '60 anos ou mais',
  diabetico: 'Diabéticos',
  pos_parto: 'Pós-parto',
  menopausa: 'Menopausa',
  jovem: 'Jovens',
}

export const MIDIAS: Rotulos = { video: 'Vídeo', imagem: 'Imagem', carrossel: 'Carrossel' }

export const PLATAFORMAS: Rotulos = {
  facebook: 'Facebook',
  instagram: 'Instagram',
  audience_network: 'Audience Network',
  messenger: 'Messenger',
  threads: 'Threads',
  whatsapp: 'WhatsApp',
}

export const IDIOMAS: Rotulos = {
  pt: 'Português',
  es: 'Espanhol',
  en: 'Inglês',
  it: 'Italiano',
  fr: 'Francês',
  de: 'Alemão',
  '*': 'Qualquer idioma',
}

export type NivelRisco = SensitiveRegRisk

export interface DefRisco {
  label: string
  nivel: NivelRisco
  /** Grave: o criativo vira "não modelar". */
  naoModelar: boolean
}

/** Bandeiras de risco (dicionário §8). A API manda o rótulo junto; este é o reserva. */
export const RISCOS: Record<string, DefRisco> = {
  remedio_controlado: { label: 'Remédio controlado sem receita', nivel: 'alto', naoModelar: true },
  glp1: { label: 'GLP-1 ou caneta emagrecedora', nivel: 'alto', naoModelar: false },
  promessa_cura: { label: 'Promessa de cura', nivel: 'alto', naoModelar: true },
  noticia_falsa: { label: 'Notícia ou reportagem falsa', nivel: 'alto', naoModelar: true },
  celebridade: { label: 'Uso de pessoa pública', nivel: 'alto', naoModelar: true },
  deepfake_suspeito: { label: 'Suspeita de vídeo ou voz falsos', nivel: 'alto', naoModelar: true },
  cloaking_suspeito: { label: 'Suspeita de página disfarçada', nivel: 'alto', naoModelar: true },
  desvio_pagina: { label: 'Página de venda de outro assunto', nivel: 'alto', naoModelar: true },
  prescricao_online: { label: 'Receita pela internet', nivel: 'medio', naoModelar: false },
  selo_orgao: { label: 'Selo de órgão sem prova', nivel: 'medio', naoModelar: false },
  autoridade_medica: { label: 'Autoridade médica como prova', nivel: 'medio', naoModelar: false },
  antes_depois: { label: 'Antes e depois em emagrecimento', nivel: 'medio', naoModelar: false },
}

export function defDoRisco(flag: string): DefRisco {
  return RISCOS[flag] ?? { label: humanizar(flag), nivel: 'medio', naoModelar: false }
}

/** Primeira letra maiúscula (a API manda os rótulos de risco em minúsculo). */
export function capitalizar(texto: string | null | undefined): string {
  const t = (texto ?? '').trim()
  return t ? t.charAt(0).toUpperCase() + t.slice(1) : ''
}

export const NIVEIS_RISCO: { value: NivelRisco; label: string }[] = [
  { value: 'baixo', label: 'Baixo' },
  { value: 'medio', label: 'Médio' },
  { value: 'alto', label: 'Alto' },
]

export const ROTULO_NIVEL: Record<NivelRisco, string> = { baixo: 'risco baixo', medio: 'risco médio', alto: 'risco alto' }

/** Classes do selo de nível (tokens do tema; funcionam no claro e no escuro). */
export const TOM_NIVEL: Record<NivelRisco, string> = {
  baixo: 'border-border bg-muted/40 text-muted-foreground',
  medio: 'border-aviso/40 bg-aviso/10 text-aviso',
  alto: 'border-perigo/40 bg-perigo/10 text-perigo',
}

/** Campo onde o termo bateu (`matched[].field`). */
export const CAMPOS: Rotulos = {
  ad: 'texto do anúncio',
  link_description: 'descrição do link',
  page_name: 'nome da página',
  page_category: 'categoria da página',
  ocr: 'texto da imagem',
  landing: 'página de venda',
  domain: 'endereço do site',
  ia: 'leitura da IA',
}

export function rotuloCampo(campo: string | null | undefined): string {
  return (campo && CAMPOS[campo]) || humanizar(campo).toLowerCase()
}

export const STATUS_SENSIVEL: Rotulos = { sensivel: 'Sensível', duvidoso: 'Duvidoso', fora: 'Fora' }

export const VEREDITOS: Record<SensitiveVerdict, string> = {
  certo: 'Certo',
  nicho_errado: 'Nicho errado',
  nao_sensivel: 'Não é sensível',
}

export const TIPOS_TERMO: Rotulos = {
  forte: 'Forte',
  medio: 'Médio',
  baixo: 'Fraco',
  remedio: 'Remédio',
  truque: 'Truque',
  produto: 'Produto',
  ingrediente: 'Ingrediente',
  negativo: 'Negativo (tira do nicho)',
  emoji: 'Emoji',
}

export const DIMENSOES_LEXICO: Rotulos = {
  nicho: 'Nicho',
  formato: 'Formato',
  gancho: 'Gancho',
  oferta: 'Oferta',
  publico: 'Público',
  risco: 'Risco',
  funil: 'Funil',
}

export const ORIGENS_TERMO: Rotulos = {
  semente: 'Dicionário inicial',
  minerado: 'Achado nos anúncios',
  usuario: 'Você',
  coleta: 'Coleta',
  mineracao: 'Achado nos anúncios',
  feedback: 'Suas correções',
  produto: 'Nome de produto',
}

/** Rótulo de uma chave de qualquer dimensão do léxico (`dimension` + `key`). */
export function rotuloChaveDaDimensao(dimensao: string, chave: string | null | undefined): string {
  if (!chave) return ''
  switch (dimensao) {
    case 'nicho':
      return rotuloSubnicho(chave)
    case 'formato':
      return FORMATOS[chave] ?? humanizar(chave)
    case 'gancho':
      return GANCHOS[chave] ?? humanizar(chave)
    case 'oferta':
      return OFERTAS[chave] ?? humanizar(chave)
    case 'publico':
      return PUBLICOS[chave] ?? humanizar(chave)
    case 'risco':
      return defDoRisco(chave).label
    case 'funil':
      return FUNIS[chave] ?? humanizar(chave)
    default:
      return humanizar(chave)
  }
}

/** Chaves conhecidas de uma dimensão do léxico (para escolher num formulário). Nicho usa os subnichos. */
export function chavesDaDimensao(dimensao: string, nichoEscolhido?: string | null): { value: string; label: string }[] {
  const deMapa = (m: Rotulos) => Object.entries(m).map(([value, label]) => ({ value, label }))
  switch (dimensao) {
    case 'nicho':
      return (nicho(nichoEscolhido)?.subs ?? []).map((x) => ({ value: x.key, label: x.label }))
    case 'formato':
      return deMapa(FORMATOS)
    case 'gancho':
      return deMapa(GANCHOS)
    case 'oferta':
      return deMapa(OFERTAS)
    case 'publico':
      return deMapa(PUBLICOS)
    case 'risco':
      return Object.entries(RISCOS).map(([value, r]) => ({ value, label: r.label }))
    case 'funil':
      return deMapa(FUNIS).filter((x) => x.value !== 'desconhecido')
    default:
      return []
  }
}

/** Rótulo de um valor de faceta (chips do painel). */
export function rotuloDaFaceta(grupo: string, chave: string): string {
  switch (grupo) {
    case 'niche':
      return rotuloNicho(chave)
    case 'subniche':
      return rotuloSubnicho(chave)
    case 'funnel':
      return FUNIS[chave] ?? humanizar(chave)
    case 'format':
      return FORMATOS[chave] ?? humanizar(chave)
    case 'hook':
      return GANCHOS[chave] ?? humanizar(chave)
    case 'offer':
      return OFERTAS[chave] ?? humanizar(chave)
    case 'audience':
      return PUBLICOS[chave] ?? humanizar(chave)
    case 'risk':
      return defDoRisco(chave).label
    case 'media_type':
      return MIDIAS[chave] ?? humanizar(chave)
    case 'platform':
      return PLATAFORMAS[chave] ?? humanizar(chave)
    case 'lang':
      return IDIOMAS[chave] ?? chave.toUpperCase()
    case 'badge':
      return isBadge(chave) ? SELOS[chave].label : humanizar(chave)
    case 'concept':
      return rotuloConceito(chave)
    case 'checkout':
      return humanizar(chave)
    default:
      return humanizar(chave)
  }
}

/** Conceito: `sal_azul` → "Sal azul"; automático `nicho:subnicho:termo` → "Termo". */
export function rotuloConceito(chave: string | null | undefined, label?: string | null): string {
  if (label) return capitalizar(label)
  if (!chave) return ''
  const partes = chave.split(':')
  return humanizar(partes[partes.length - 1])
}

export const TIPOS_CONCEITO: Rotulos = {
  truque: 'Truque',
  produto: 'Produto',
  remedio: 'Remédio',
  ingrediente: 'Ingrediente',
}

// ------------------------------------------------------------------ mercado

export type MercadoSensivel = SensitiveMarket

export const MERCADOS: { value: MercadoSensivel; label: string }[] = [
  { value: 'br', label: 'Brasil' },
  { value: 'exterior', label: 'Exterior' },
  { value: 'tudo', label: 'Tudo' },
]

/** Os 15 países da coleta sensível (piso diário), na ordem da tela. */
export const PAISES_SENSIVEIS = ['BR', 'US', 'CA', 'GB', 'AU', 'MX', 'CO', 'CL', 'PE', 'AR', 'ES', 'PT', 'IT', 'FR', 'DE']

/** Países que aparecem como chips para o mercado escolhido. */
export function paisesDoMercado(m: MercadoSensivel): string[] {
  if (m === 'br') return ['BR']
  if (m === 'exterior') return PAISES_SENSIVEIS.filter((c) => c !== 'BR')
  return PAISES_SENSIVEIS
}

// ------------------------------------------------------------------ visões e ordens

export type VisaoSensivel = 'criativos' | 'ofertas' | 'anunciantes' | 'angulos' | 'lafora' | 'cobertura' | 'dicionario'

export const VISOES: { id: VisaoSensivel; label: string }[] = [
  { id: 'criativos', label: 'Criativos' },
  { id: 'ofertas', label: 'Ofertas' },
  { id: 'anunciantes', label: 'Anunciantes' },
  { id: 'angulos', label: 'Ângulos e mecanismos' },
  { id: 'lafora', label: 'Lá fora × Brasil' },
  { id: 'cobertura', label: 'Cobertura' },
  { id: 'dicionario', label: 'Dicionário' },
]

/** Visões que usam os filtros comuns (topo e painel). */
export const VISOES_COM_FILTROS: VisaoSensivel[] = ['criativos', 'ofertas', 'anunciantes', 'angulos']

type Ordem = { value: string; label: string }

/** Ordens de cada visão (a primeira é a padrão da API). */
export const ORDENS: Partial<Record<VisaoSensivel, Ordem[]>> = {
  criativos: [
    { value: 'score', label: 'Mais certeza primeiro' },
    { value: 'recentes', label: 'Mais recentes' },
    { value: 'dias_ativo', label: 'Mais dias no ar' },
    { value: 'variacoes', label: 'Mais variações' },
    { value: 'crescimento', label: 'Crescendo mais' },
    { value: 'anunciantes', label: 'Anunciante com mais sensíveis' },
  ],
  ofertas: [
    { value: 'criativos', label: 'Mais criativos' },
    { value: 'anunciantes', label: 'Mais anunciantes' },
    { value: 'ativos', label: 'Mais anúncios ativos' },
    { value: 'recentes', label: 'Vistas por último' },
  ],
  anunciantes: [
    { value: 'sens_ads', label: 'Mais anúncios sensíveis' },
    { value: 'criativos', label: 'Mais criativos' },
    { value: 'ativos', label: 'Mais anúncios ativos' },
    { value: 'recentes', label: 'Vistos por último' },
  ],
  angulos: [
    { value: 'criativos', label: 'Mais criativos' },
    { value: 'ativos', label: 'Mais anúncios ativos' },
    { value: 'crescimento', label: 'Crescendo mais' },
    { value: 'novos', label: 'Mais novos na semana' },
  ],
}

/** Ordem válida para a visão (ou a padrão). */
export function ordemDaVisao(visao: VisaoSensivel, sort: string): string {
  const lista = ORDENS[visao]
  if (!lista) return ''
  return lista.some((o) => o.value === sort) ? sort : lista[0].value
}

export type NovosDesde = '' | 'hoje' | '7d' | '30d'

export const NOVOS_DESDE: { value: NovosDesde; label: string }[] = [
  { value: '', label: 'Qualquer data' },
  { value: 'hoje', label: 'Novos hoje' },
  { value: '7d', label: 'Novos em 7 dias' },
  { value: '30d', label: 'Novos em 30 dias' },
]

export type Atividade = '' | 'inactive' | 'all'

export const ATIVIDADES: { value: Atividade; label: string }[] = [
  { value: '', label: 'Só no ar' },
  { value: 'inactive', label: 'Só fora do ar' },
  { value: 'all', label: 'No ar e fora do ar' },
]

export const TAMANHO_DA_PAGINA = 40

// ------------------------------------------------------------------ filtros na URL

/** Filtros de lista. Na URL vão com estes nomes; na API, `country` vira `countries`. */
export const DIMENSOES_LISTA = [
  'country',
  'lang',
  'niche',
  'subniche',
  'funnel',
  'format',
  'ingredient',
  'concept',
  'hook',
  'offer',
  'audience',
  'risk',
  'media_type',
  'platform',
  'checkout',
  'badge',
] as const

export type DimensaoLista = (typeof DIMENSOES_LISTA)[number]

/** Números (na URL e na API com o mesmo nome). */
export const CAMPOS_NUMERO = [
  'min_score',
  'min_price_brl',
  'max_price_brl',
  'min_days_active',
  'max_days_active',
  'min_replicas',
  'min_active_ads',
  'min_page_sens_ads',
  'growth_min',
] as const

export type CampoNumero = (typeof CAMPOS_NUMERO)[number]

/** Interruptores (na URL `1`; na API `true`). `duvidosos` vira `status[]` na API. */
export const CAMPOS_LIGA = ['hide_do_not_model', 'obfuscated', 'duvidosos', 'cloaker', 'has_vsl', 'growing'] as const

export type CampoLiga = (typeof CAMPOS_LIGA)[number]

/** "Aprofundar": criativos de um anunciante, produto ou página de venda. */
export interface FocoSensivel {
  tipo: 'page_id' | 'product_id' | 'landing_page_id'
  id: number
  nome: string
}

export interface FiltrosSensiveis {
  visao: VisaoSensivel
  aba: AbaNicho
  market: MercadoSensivel
  listas: Record<DimensaoLista, string[]>
  numeros: Partial<Record<CampoNumero, number>>
  liga: Record<CampoLiga, boolean>
  max_reg_risk: '' | NivelRisco
  new_since: NovosDesde
  activity: Atividade
  foco: FocoSensivel | null
  q: string
  /** Ordem da visão atual (vazio = padrão da visão). */
  sort: string
  page: number
}

function listasVazias(): Record<DimensaoLista, string[]> {
  return Object.fromEntries(DIMENSOES_LISTA.map((d) => [d, [] as string[]])) as Record<DimensaoLista, string[]>
}

function ligaVazio(): Record<CampoLiga, boolean> {
  return Object.fromEntries(CAMPOS_LIGA.map((c) => [c, false])) as Record<CampoLiga, boolean>
}

export function filtrosPadrao(): FiltrosSensiveis {
  return {
    visao: 'criativos',
    aba: ABA_PADRAO,
    market: 'tudo',
    listas: listasVazias(),
    numeros: {},
    liga: ligaVazio(),
    max_reg_risk: '',
    new_since: '',
    activity: '',
    foco: null,
    q: '',
    sort: '',
    page: 1,
  }
}

const VISOES_VALIDAS = new Set<string>(VISOES.map((v) => v.id))
const ABAS_VALIDAS = new Set<string>(ABAS.map((a) => a.id))
const TIPOS_FOCO = ['page_id', 'product_id', 'landing_page_id'] as const

export function lerFiltros(sp: URLSearchParams): FiltrosSensiveis {
  const f = filtrosPadrao()
  const visao = sp.get('visao') ?? ''
  if (VISOES_VALIDAS.has(visao)) f.visao = visao as VisaoSensivel
  const aba = sp.get('aba') ?? ''
  if (ABAS_VALIDAS.has(aba)) f.aba = aba as AbaNicho
  const market = sp.get('market')
  if (market === 'br' || market === 'exterior' || market === 'tudo') f.market = market
  for (const d of DIMENSOES_LISTA) {
    f.listas[d] = [...new Set(sp.getAll(d).map((v) => v.trim()).filter(Boolean))]
  }
  for (const c of CAMPOS_NUMERO) {
    const bruto = sp.get(c)
    if (bruto === null || bruto === '') continue
    const n = Number(bruto)
    if (Number.isFinite(n)) f.numeros[c] = n
  }
  for (const c of CAMPOS_LIGA) f.liga[c] = sp.get(c) === '1'
  const risco = sp.get('max_reg_risk')
  if (risco === 'baixo' || risco === 'medio' || risco === 'alto') f.max_reg_risk = risco
  const novos = sp.get('new_since')
  if (novos === 'hoje' || novos === '7d' || novos === '30d') f.new_since = novos
  const atividade = sp.get('activity')
  if (atividade === 'inactive' || atividade === 'all') f.activity = atividade
  for (const tipo of TIPOS_FOCO) {
    const id = Number(sp.get(tipo))
    if (Number.isInteger(id) && id > 0) {
      f.foco = { tipo, id, nome: (sp.get('foco') ?? '').trim() }
      break
    }
  }
  f.q = (sp.get('q') ?? '').trim()
  f.sort = ordemDaVisao(f.visao, sp.get('sort') ?? '')
  const page = Number(sp.get('page'))
  f.page = Number.isInteger(page) && page > 1 ? page : 1
  return f
}

export function gravarFiltros(f: FiltrosSensiveis): URLSearchParams {
  const p = filtrosPadrao()
  const sp = new URLSearchParams()
  if (f.visao !== p.visao) sp.set('visao', f.visao)
  if (f.aba !== p.aba) sp.set('aba', f.aba)
  if (f.market !== p.market) sp.set('market', f.market)
  for (const d of DIMENSOES_LISTA) for (const v of f.listas[d]) sp.append(d, v)
  for (const c of CAMPOS_NUMERO) {
    const v = f.numeros[c]
    if (typeof v === 'number' && Number.isFinite(v)) sp.set(c, String(v))
  }
  for (const c of CAMPOS_LIGA) if (f.liga[c]) sp.set(c, '1')
  if (f.max_reg_risk) sp.set('max_reg_risk', f.max_reg_risk)
  if (f.new_since) sp.set('new_since', f.new_since)
  if (f.activity) sp.set('activity', f.activity)
  if (f.foco) {
    sp.set(f.foco.tipo, String(f.foco.id))
    if (f.foco.nome) sp.set('foco', f.foco.nome)
  }
  if (f.q) sp.set('q', f.q)
  const ordem = ordemDaVisao(f.visao, f.sort)
  if (ordem && ordem !== ORDENS[f.visao]?.[0]?.value) sp.set('sort', ordem)
  if (f.page > 1) sp.set('page', String(f.page))
  return sp
}

type ValorApi = string | number | boolean | undefined | (string | number)[]

/**
 * Filtros comuns (`SensitiveFilters`) de `/sensitive/creatives`, `/facets`, `/offers`,
 * `/advertisers` e `/angles`. `comPagina` acrescenta `sort`, `page` e `page_size` da visão.
 */
export function filtrosParaApi(f: FiltrosSensiveis, comPagina = false): Record<string, ValorApi> {
  const out: Record<string, ValorApi> = {}
  if (f.aba !== ABA_PADRAO) out.tab = f.aba
  if (f.market !== 'tudo') out.market = f.market
  for (const d of DIMENSOES_LISTA) {
    if (!f.listas[d].length) continue
    out[d === 'country' ? 'countries' : d] = f.listas[d]
  }
  for (const c of CAMPOS_NUMERO) {
    const v = f.numeros[c]
    if (typeof v === 'number') out[c] = v
  }
  if (f.liga.hide_do_not_model) out.hide_do_not_model = true
  if (f.liga.obfuscated) out.obfuscated = true
  if (f.liga.cloaker) out.cloaker = true
  if (f.liga.has_vsl) out.has_vsl = true
  if (f.liga.growing) out.growing = true
  if (f.liga.duvidosos) out.status = ['sensivel', 'duvidoso']
  if (f.max_reg_risk) out.max_reg_risk = f.max_reg_risk
  if (f.new_since) out.new_since = f.new_since
  if (f.activity) out.activity = f.activity
  if (f.foco) out[f.foco.tipo] = f.foco.id
  if (f.q) out.q = f.q
  if (comPagina) {
    const ordem = ordemDaVisao(f.visao, f.sort)
    if (ordem) out.sort = ordem
    if (f.visao === 'angulos') {
      out.limit = 200
    } else {
      out.page = f.page
      out.page_size = TAMANHO_DA_PAGINA
    }
  }
  return out
}

/** Quantos filtros do painel estão ligados (não conta visão, aba, mercado, países, nichos, busca e ordem). */
export function contarFiltrosDoPainel(f: FiltrosSensiveis): number {
  let n = 0
  for (const d of DIMENSOES_LISTA) {
    if (d === 'country' || d === 'niche' || d === 'subniche') continue
    n += f.listas[d].length
  }
  n += Object.values(f.numeros).filter((v) => typeof v === 'number').length
  n += CAMPOS_LIGA.filter((c) => f.liga[c]).length
  if (f.max_reg_risk) n++
  if (f.new_since) n++
  if (f.activity) n++
  return n
}

/** Algum filtro além da aba "Todos" e do mercado "Tudo". */
export function temAlgumFiltro(f: FiltrosSensiveis): boolean {
  return (
    contarFiltrosDoPainel(f) > 0 ||
    f.listas.country.length > 0 ||
    f.listas.niche.length > 0 ||
    f.listas.subniche.length > 0 ||
    !!f.q ||
    !!f.foco ||
    f.aba !== ABA_PADRAO ||
    f.market !== 'tudo'
  )
}

/** Tira os filtros do painel, mantendo visão, aba, mercado, países, nichos, foco e ordem. */
export function limparPainel(f: FiltrosSensiveis): FiltrosSensiveis {
  const p = filtrosPadrao()
  return {
    ...p,
    visao: f.visao,
    aba: f.aba,
    market: f.market,
    sort: f.sort,
    foco: f.foco,
    q: f.q,
    listas: { ...p.listas, country: f.listas.country, niche: f.listas.niche, subniche: f.listas.subniche },
  }
}

/** Tudo de volta ao padrão, mantendo só a visão. */
export function limparTudo(f: FiltrosSensiveis): FiltrosSensiveis {
  return { ...filtrosPadrao(), visao: f.visao }
}

// ------------------------------------------------------------------ facetas

export interface OpcaoFaceta {
  value: string
  count: number
}

/** Valores de um grupo das facetas (lista vazia se o grupo não veio). */
export function opcoesDaFaceta(facets: SensitiveFacetsOut | undefined, grupo: string): OpcaoFaceta[] {
  const lista = facets?.groups?.[grupo]
  return Array.isArray(lista) ? lista.filter((o) => o && typeof o.value === 'string') : []
}

/** Contagem de um valor de um grupo (undefined = as contagens ainda não chegaram). */
export function contagemDe(facets: SensitiveFacetsOut | undefined, grupo: string, valor: string): number | undefined {
  if (!facets) return undefined
  return opcoesDaFaceta(facets, grupo).find((o) => o.value === valor)?.count ?? 0
}

/**
 * Opções de um grupo: as conhecidas (na ordem do dicionário) mais as que a API mandou e a tela não
 * conhece, e as que estão escolhidas (para dar para desmarcar mesmo com contagem zero).
 */
export function opcoesDoGrupo(
  facets: SensitiveFacetsOut | undefined,
  grupo: string,
  conhecidas: string[],
  escolhidas: string[],
): OpcaoFaceta[] {
  const vindas = opcoesDaFaceta(facets, grupo)
  const porValor = new Map(vindas.map((o) => [o.value, o.count]))
  const valores = conhecidas.length ? [...conhecidas] : vindas.map((o) => o.value)
  for (const o of vindas) if (!valores.includes(o.value)) valores.push(o.value)
  for (const v of escolhidas) if (!valores.includes(v)) valores.push(v)
  return valores.map((value) => ({ value, count: porValor.get(value) ?? 0 }))
}

// ------------------------------------------------------------------ bloco sensível

/** Motivos do "não modelar" (do bloco; se vier vazio, das bandeiras graves). */
export function motivosNaoModelar(b: Pick<CreativeSensitiveBlock, 'do_not_model_reasons' | 'risk_flags'>): string[] {
  if (b.do_not_model_reasons?.length) return b.do_not_model_reasons.map(capitalizar)
  return (b.risk_flags ?? []).filter((r) => r.blocks).map((r) => capitalizar(r.label || defDoRisco(r.flag).label))
}

/** Termos que bateram, sem repetir, os mais fortes primeiro. */
export function termosQueBateram(matched: SensitiveMatch[] | undefined, max = 6): SensitiveMatch[] {
  const vistos = new Set<string>()
  const lista: SensitiveMatch[] = []
  for (const m of [...(matched ?? [])].sort((a, b) => (b.weight ?? 0) - (a.weight ?? 0))) {
    const chave = `${m.term}|${m.field}`
    if (vistos.has(chave)) continue
    vistos.add(chave)
    lista.push(m)
    if (lista.length >= max) break
  }
  return lista
}

/** Texto curto de "por que caiu aqui": `"calvície" no texto do anúncio · "minoxidil" na página`. */
export function porQueCaiuAqui(matched: SensitiveMatch[] | undefined, max = 3): string {
  const termos = termosQueBateram(
    (matched ?? []).filter((m) => m.dimension === 'nicho' && m.kind !== 'negativo'),
    max,
  )
  if (!termos.length) return ''
  return termos.map((m) => `"${m.term}" (${rotuloCampo(m.field)})`).join(' · ')
}

/** "Calvície · Queda de cabelo feminina" (ou "Sem nicho"). */
export function nichoESubnicho(b: Pick<CreativeSensitiveBlock, 'primary_niche' | 'primary_subniche'>): string {
  const n = rotuloNicho(b.primary_niche)
  const sub = rotuloSubnicho(b.primary_subniche)
  if (!n) return sub || 'Sem nicho'
  return sub ? `${n} · ${sub}` : n
}

/** Quem classificou (`method`). */
export const METODOS: Rotulos = { regra: 'pelo dicionário', ia: 'pela IA', manual: 'corrigido por você' }

/** Tom do status da classificação (etiqueta). */
export const TOM_STATUS: Record<string, 'primario' | 'aviso' | 'neutro'> = {
  sensivel: 'primario',
  duvidoso: 'aviso',
  fora: 'neutro',
}

/**
 * O que a tela mostra de uma classificação, venha ela do criativo (bloco `sensitive`) ou do teste
 * de texto do dicionário (`POST /lexicon/test`). Os dois formatos diferem só em poucos campos.
 */
export interface ClassificacaoVista {
  status: CreativeSensitiveBlock['status']
  score: number
  primary_niche: string | null
  primary_subniche: string | null
  /** Outros nichos que também bateram (sem o principal), com a certeza quando houver. */
  outrosNichos: { niche: string; score?: number }[]
  matched: SensitiveMatch[]
  funnel_type: string | null
  funnel_signals: string[]
  risk_flags: CreativeSensitiveBlock['risk_flags']
  reg_risk: SensitiveRegRisk | null
  do_not_model: boolean
  motivos: string[]
  formats: string[]
  ingredients: string[]
  concepts: string[]
  hooks: string[]
  offer_flags: string[]
  audience: string[]
  obfuscated: boolean
}

export function vistaDoBloco(b: CreativeSensitiveBlock): ClassificacaoVista {
  return {
    status: b.status,
    score: b.score,
    primary_niche: b.primary_niche,
    primary_subniche: b.primary_subniche,
    outrosNichos: (b.niches ?? [])
      .filter((n) => n !== b.primary_niche)
      .map((n) => ({ niche: n, score: b.scores?.[n] })),
    matched: b.matched ?? [],
    funnel_type: b.funnel_type,
    funnel_signals: [],
    risk_flags: b.risk_flags ?? [],
    reg_risk: b.reg_risk,
    do_not_model: b.do_not_model,
    motivos: b.do_not_model ? motivosNaoModelar(b) : [],
    formats: b.formats ?? [],
    ingredients: b.ingredients ?? [],
    concepts: b.concepts ?? [],
    hooks: b.hooks ?? [],
    offer_flags: b.offer_flags ?? [],
    audience: b.audience ?? [],
    obfuscated: b.obfuscated,
  }
}

export function vistaDoTeste(t: LexiconTestOut): ClassificacaoVista {
  return {
    status: t.status,
    score: t.score,
    primary_niche: t.primary_niche,
    primary_subniche: t.primary_subniche,
    outrosNichos: (t.niches ?? [])
      .filter((n) => n.niche !== t.primary_niche)
      .map((n) => ({ niche: n.niche, score: n.score })),
    matched: t.matched ?? [],
    funnel_type: t.funnel_type,
    funnel_signals: t.funnel_signals ?? [],
    risk_flags: t.risk_flags ?? [],
    reg_risk: t.reg_risk,
    do_not_model: t.do_not_model,
    motivos: t.do_not_model
      ? motivosNaoModelar({ do_not_model_reasons: t.reasons ?? [], risk_flags: t.risk_flags ?? [] })
      : [],
    formats: t.formats ?? [],
    ingredients: t.ingredients ?? [],
    concepts: t.concepts ?? [],
    hooks: t.hooks ?? [],
    offer_flags: t.offer_flags ?? [],
    audience: t.audience ?? [],
    obfuscated: t.obfuscated,
  }
}

// ------------------------------------------------------------------ lá fora × Brasil

export const STATUS_GAP: Record<SensitiveGapStatus, { label: string; ajuda: string; tom: string }> = {
  so_fora: {
    label: 'Só lá fora',
    ajuda: 'Roda em outros países e ainda não apareceu no Brasil.',
    tom: 'border-success/30 bg-success-bg text-success',
  },
  chegando: {
    label: 'Chegando ao Brasil',
    ajuda: 'Começou a aparecer no Brasil há pouco tempo e ainda com poucos anúncios.',
    tom: 'border-info/30 bg-info-bg text-info',
  },
  presente: {
    label: 'Já roda no Brasil',
    ajuda: 'Já tem anúncios no Brasil, sem estar lotado.',
    tom: 'border-border bg-muted/40 text-muted-foreground',
  },
  saturado_br: {
    label: 'Saturado no Brasil',
    ajuda: 'Muita gente já anuncia no Brasil.',
    tom: 'border-warning/30 bg-warning-bg text-warning',
  },
}

export const STATUS_GAP_ORDEM: SensitiveGapStatus[] = ['so_fora', 'chegando', 'presente', 'saturado_br']

/** Na tela, "Lá fora × Brasil" começa mostrando só o que ainda é oportunidade. */
export const STATUS_GAP_PADRAO: SensitiveGapStatus[] = ['so_fora', 'chegando']

// ------------------------------------------------------------------ cobertura e ângulos

export const JANELAS_COBERTURA: { value: number; label: string }[] = [
  { value: 24, label: 'Últimas 24 horas' },
  { value: 72, label: 'Últimos 3 dias' },
  { value: 168, label: 'Últimos 7 dias' },
  { value: 720, label: 'Últimos 30 dias' },
]

export const TIPOS_ANGULO: { value: string; label: string }[] = [
  { value: 'truque', label: 'Truques' },
  { value: 'produto', label: 'Produtos' },
  { value: 'remedio', label: 'Remédios' },
  { value: 'ingrediente', label: 'Ingredientes' },
]

export const TIPOS_ANGULO_PADRAO = ['truque', 'produto']

// ------------------------------------------------------------------ roteiro em conformidade

/** O roteiro inteiro em texto simples (para copiar e colar). */
export function textoDoRoteiro(o: AiCompliantScriptOutput): string {
  const linhas: string[] = []
  const bloco = (titulo: string, texto: string | undefined) => {
    if (texto && texto.trim()) linhas.push(`${titulo}: ${texto.trim()}`)
  }
  if (o.titulo) linhas.push(o.titulo.trim(), '')
  bloco('Ângulo', o.angulo)
  bloco('Gancho', o.gancho)
  bloco('Público', o.publico)
  if (o.cenas?.length) {
    linhas.push('', 'Cenas:')
    o.cenas.forEach((c, i) => {
      linhas.push(`${i + 1}. ${c.tempo ? `[${c.tempo}] ` : ''}${c.visual ?? ''}`.trimEnd())
      if (c.fala) linhas.push(`   Fala: ${c.fala}`)
      if (c.texto_tela) linhas.push(`   Texto na tela: ${c.texto_tela}`)
    })
  }
  if (o.titulo_anuncio || o.texto_anuncio || o.cta) linhas.push('')
  bloco('Título do anúncio', o.titulo_anuncio)
  bloco('Texto do anúncio', o.texto_anuncio)
  bloco('Chamada (CTA)', o.cta)
  if (o.aviso_saude) linhas.push('', `Aviso de saúde: ${o.aviso_saude.trim()}`)
  if (o.cuidados?.length) linhas.push('', 'Cuidados:', ...o.cuidados.map((c) => `- ${c}`))
  return linhas.join('\n').replace(/\n{3,}/g, '\n\n').trim()
}

/** Porcentagem inteira de uma certeza de 0 a 1 ("82%"). */
export function porcentoDaCerteza(score: number | null | undefined): string {
  if (typeof score !== 'number' || !Number.isFinite(score)) return '—'
  return `${Math.round(Math.max(0, Math.min(1, score)) * 100)}%`
}

/** Mensagem do erro da API (ou a padrão, quando não veio texto). */
export function mensagemDaApi(err: unknown, padrao: string): string {
  return err instanceof ApiError && err.detail ? err.detail : padrao
}
