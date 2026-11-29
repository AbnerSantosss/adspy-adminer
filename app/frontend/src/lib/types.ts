/** Tipos escritos à mão a partir de plano-backend §13. Manter em sincronia a cada rota nova. */

export type Badge = 'campeao' | 'ascensao' | 'validado' | 'teste' | 'ex_campeao'
export type Confidence = 'alta' | 'media' | 'baixa'
export type DisplayFormat = 'video' | 'image' | 'carousel' | 'dco' | 'unknown' | (string & {})
export type StatusFilter = 'active' | 'inactive' | 'all'
export type SortKey = 'score' | 'active_ads' | 'days' | 'newest' | 'growth' | 'replicas' | 'impressions' | 'eu_reach'

export interface Paginated<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

export interface PageRef {
  id: number
  name: string
  page_id?: string
  /** Curtidas da página. null = a Meta não informou. */
  like_count?: number | null
  categories?: string[]
}

export interface ProductRef {
  id: number
  title: string | null
  domain: string | null
  price: number | null
  currency: string | null
  checkout: string | null
  /** Temperatura do produto (0 a 100). Pode faltar em respostas antigas. */
  temperature?: number | null
  image_url?: string | null
}

/** Etiquetas do funil de venda lidas da página de destino. */
export interface FunnelTagsData {
  checkout: string | null
  info_platform: string | null
  store_platform: string | null
  vsl_player: string | null
  cloaker_suspect: boolean
}

export interface CreativeListItem {
  id: number
  badge: Badge | null
  score: number | null
  confidence: Confidence | null
  active_ads: number | null
  days_active: number | null
  replicas: number | null
  display_format: DisplayFormat | null
  thumb_url: string | null
  title: string | null
  body_text: string | null
  cta_text: string | null
  countries: string[]
  is_active: boolean
  /** Quando foi pausado (para a etiqueta "pausado em dd/MM"). Opcional no contrato. */
  ended_at?: string | null
  last_seen_at?: string | null
  media_status: string | null
  /** Vídeo já baixado e guardado no disco. */
  has_video?: boolean
  /** A IA já analisou este criativo (existe anatomia). */
  has_analysis?: boolean
  funnel?: FunnelTagsData | null
  favorite: boolean
  not_champion?: boolean
  peak_badge?: Badge | null
  peak_active_ads?: number | null
  start_date?: string | null
  link_url?: string | null
  domain?: string | null
  /** Pode vir junto do cartão; se faltar, a tela busca no dossiê. */
  score_breakdown?: ScoreBreakdownData | null
  page: PageRef | null
  product: ProductRef | null
  /* Plano v3: tudo aqui é dado medido. null = sem dado, nunca zero. */
  /** Variação das variações ativas em 7 dias, em %. */
  growth_7d_pct?: number | null
  /** Variações a mais (ou a menos) em 72 horas. */
  growth_72h_delta?: number | null
  /** Faixa de impressões publicada pela Meta. */
  impressions_text?: string | null
  impressions_index?: number | null
  language?: string | null
  /** Página de venda (endereço final, quando já foi lida). */
  landing_url?: string | null
  landing_status?: LandingStatus | null
  /** "catálogo" = página com vários preços. */
  price_note?: string | null
  /* Plano v4: categoria e nota de oportunidade do produto do anúncio (quando houver). */
  category?: string | null
  is_noise?: boolean
  opportunity?: number | null
  price_brl?: number | null
  evidence_level?: EvidenceLevel | null
  /** Veredito de modelagem (regra do servidor): dá para modelar, com cuidado ou não modelar. */
  verdict?: ModelingVerdict | null
}

export type ModelingVerdictLevel = 'pode' | 'cuidado' | 'nao'

export interface ModelingVerdict {
  level: ModelingVerdictLevel
  /** "Dá para modelar", "Modelar com cuidado" ou "Não modelar". */
  label: string
  /** Por que não é "dá para modelar" (vazio quando é). */
  reasons: string[]
}

export type SignalKey = 'longevity' | 'variations' | 'growth' | 'replication' | (string & {})

export interface ScoreSignal {
  key: SignalKey
  label: string
  raw: number | null
  raw_label: string | null
  weight: number
  points: number
  available: boolean
}

/** Decomposição da nota. Vem como `{}` antes do primeiro cálculo. */
export interface ScoreBreakdownData {
  signals?: ScoreSignal[]
  badge_rule?: string | null
  confidence_reason?: string | null
  computed_at?: string | null
}

export interface CreativeFull extends CreativeListItem {
  link_description?: string | null
  caption?: string | null
  platforms?: string[] | null
}

export interface PageFull {
  id: number
  page_id: string
  name: string
  profile_uri: string | null
  like_count: number | null
  categories: string[] | null
  home_country: string | null
  tracking: Tracking
  first_seen_at: string | null
}

export type MediaKind = 'thumb' | 'video' | 'image' | 'card' | 'storyboard' | (string & {})
export type MediaState = 'pending' | 'ok' | 'expired' | 'failed' | 'deleted' | (string & {})

export interface MediaItem {
  id: number
  kind: MediaKind
  position: number
  url: string | null
  status: MediaState
  width: number | null
  height: number | null
  duration_s?: number | null
  /** Instante do vídeo (em segundos) que este quadro do storyboard mostra. */
  time_s?: number | null
}

export type LandingStatus = 'pending' | 'ok' | 'failed' | (string & {})

export interface LandingInfo {
  id: number
  first_url: string | null
  final_url: string | null
  domain: string | null
  title: string | null
  price: number | null
  currency: string | null
  checkout: string | null
  info_platform: string | null
  store_platform: string | null
  vsl_player: string | null
  pixels: { Meta?: boolean; TikTok?: boolean; Google?: boolean } | null
  text_excerpt: string | null
  screenshot_url: string | null
  cloaker_suspect: boolean
  status: LandingStatus
  http_status: number | null
  last_checked_at: string | null
  last_error?: string | null
  price_note?: string | null
}

export type TempBand = 'teste' | 'aquecendo' | 'muito_quente' | 'fervendo'

export interface TempSignal {
  key: 'active_ads' | 'active_creatives' | 'growth' | 'velocity' | (string & {})
  label: string
  raw: number | null
  raw_label: string | null
  weight: number
  points: number
  available: boolean
}

export interface TempBreakdownData {
  signals?: TempSignal[]
  band?: TempBand | null
  band_label?: string | null
  /** Menos de 3 anúncios ativos: a temperatura fica limitada a 74 °C. */
  cap_applied?: boolean | number | null
  growth_note?: string | null
  computed_at?: string | null
}

export interface ProductTopCreative {
  id: number
  thumb_url: string | null
  score: number | null
  badge: Badge | null
}

export interface ProductCard {
  id: number
  title: string | null
  domain: string | null
  price: number | null
  currency: string | null
  image_url: string | null
  temperature: number | null
  temp_breakdown: TempBreakdownData | null
  confidence: Confidence | null
  band: TempBand | null
  active_creatives: number | null
  active_ads: number | null
  pages_count: number | null
  countries: string[] | null
  niche: string | null
  favorite: boolean
  hidden: boolean
  funnel: FunnelTagsData | null
  landing_status: LandingStatus | null
  top_creatives: ProductTopCreative[] | null
  first_seen_at: string | null
  /* Plano v4 */
  category?: string | null
  is_noise?: boolean
  /** Nota de oportunidade 0-100 (null = ainda sem nota). */
  opportunity?: number | null
  price_brl?: number | null
  evidence_level?: EvidenceLevel | null
}

export type ProductSortKey =
  | 'temperature'
  | 'active_ads'
  | 'active_creatives'
  | 'growth'
  | 'newest'
  | 'opportunity'

export interface ProductPageRow {
  id: number
  page_id: string
  name: string
  like_count: number | null
  active_creatives: number | null
  tracking: Tracking
}

export interface ProductDaily {
  day: string
  active_creatives: number | null
  active_ads: number | null
  new_creatives: number | null
}

/** Termo de busca sugerido para achar produto parecido no Brasil, com os links prontos. */
export interface BrazilTerm {
  term: string
  shopee_url: string
  mercado_livre_url: string
}

/** Ficha do fornecedor no Brasil, preenchida à mão (os números são os que o usuário viu na loja). */
export interface BrazilMatchIn {
  url: string
  title?: string | null
  price_brl?: number | null
  note?: string | null
  sold_count?: number | null
  rating?: number | null
  image_url?: string | null
  supplier_cost_brl?: number | null
  /** Só na ida: cria (ou atualiza) o "Meu produto" ligado à ficha. */
  create_my_product?: boolean
}

export interface BrazilMatch extends BrazilMatchIn {
  saved_at: string
  my_product_id?: number | null
}

export interface ProductDetail {
  product: ProductCard
  landing_page: LandingInfo | null
  daily: ProductDaily[] | null
  creatives: CreativeListItem[] | null
  pages: ProductPageRow[] | null
  brazil_terms?: BrazilTerm[] | null
  brazil_match?: BrazilMatch | null
}

export interface ProductPatch {
  favorite?: boolean
  hidden?: boolean
  niche?: string | null
  title?: string | null
}

export interface Snapshot {
  day: string
  is_active: boolean
  active_ads: number | null
}

export interface AdItem {
  ad_archive_id: string
  start_date: string | null
  end_date: string | null
  is_active: boolean
  impressions_text?: string | null
  total_active_time_s?: number | null
  target_countries?: string[] | null
}

/** Alcance na Europa, publicado pela Meta por obrigação legal. */
export interface EuReach {
  total: number | null
  by_country: Record<string, number>
  by_age_gender: Record<string, Record<string, number>>
  ads: number
}

/** Sinais de alcance que a Meta publica. Nada aqui é estimado pelo sistema. */
export interface ReachInfo {
  impressions_text: string | null
  impressions_index: number | null
  ads_with_impressions: number
  total_active_time_s: number | null
  reach_estimate_text: string | null
  page_like_count: number | null
  confirmed_countries: string[]
  eu: EuReach | null
}

/** Anatomia do anúncio feita pela IA. Chaves em português; qualquer campo pode vir vazio. */
export interface Anatomy {
  idioma_original?: string | null
  resumo?: string | null
  formato?: string | null
  gancho?: { texto?: string | null; tipo?: string | null; por_que_funciona?: string | null } | null
  angulo?: string | null
  publico?: string | null
  nivel_consciencia?: string | null
  dor_principal?: string | null
  promessa?: string | null
  prova?: string[] | null
  oferta?: {
    preco?: string | null
    bonus?: string[] | null
    garantia?: string | null
    urgencia?: string | null
  } | null
  objecoes_tratadas?: string[] | null
  chamada?: string | null
  estrutura?: AnatomyBlock[] | null
  o_que_modelar?: string[] | null
  alertas?: string[] | null
  /** v2 (anatomias antigas não têm estes campos; a tela mostra só os preenchidos) */
  elementos_visuais?: string[] | null
  audio?: { trilha?: string | null; narracao?: string | null } | null
  texto_na_tela?: string[] | null
  /** Código do país (2 letras) a que o anúncio se dirige */
  pais_alvo?: string | null
  avaliacao_cultural_br?: string | null
  potencial_br?: 'alto' | 'medio' | 'baixo' | '' | null
  versao_prompt?: string | null
  /** A transcrição mudou depois desta anatomia: vale analisar de novo */
  desatualizada?: boolean | null
}

export interface AnatomyBlock {
  inicio_s: number
  fim_s: number
  bloco: string
  o_que_acontece?: string | null
}

export interface TranscriptSegment {
  start: number
  end: number
  text: string
}

export interface CreativeAnalysis {
  transcript: string | null
  segments: TranscriptSegment[] | null
  language: string | null
  transcript_pt: string | null
  /** O vídeo não tem faixa de áudio: a transcrição terminou vazia de propósito (conta como feita). */
  no_audio?: boolean
  anatomy: Anatomy | null
  model: string | null
  cost_usd: number
  transcribed_at: string | null
  analyzed_at: string | null
}

export interface CollectionRef {
  id: number
  name: string
}

export interface CreativeDetail {
  creative: CreativeFull
  page: PageFull | null
  product: Partial<ProductCard> | null
  landing_page: LandingInfo | null
  media: MediaItem[] | null
  snapshots: Snapshot[] | null
  analysis: CreativeAnalysis | null
  siblings: CreativeListItem[] | null
  replicas: CreativeListItem[] | null
  collections: CollectionRef[] | null
  ads: AdItem[] | null
  reach?: ReachInfo | null
  /** Plano v5: classificação de nicho sensível (null = ainda não classificado). */
  sensitive?: CreativeSensitiveBlock | null
}

/** Produto do próprio usuário, usado para modelar o roteiro. */
export interface MyProduct {
  id: number
  name: string
  audience: string | null
  promise: string | null
  price: string | null
  proof: string | null
  notes: string | null
  /** Como é o produto por fora (cor, formato, embalagem): entra nos prompts de vídeo com IA. */
  appearance: string | null
  /** Link da foto real do produto, a referência que vai para o gerador de vídeo. */
  image_url: string | null
}

export type MyProductInput = Omit<MyProduct, 'id'>

/** Como o vídeo do roteiro vai ser feito: gravado pelo usuário ou gerado com IA. */
export type BriefMode = 'gravar' | 'ia'

/** Roteiro modelado pela IA a partir de um criativo. */
export interface Brief {
  id: number
  creative_id: number
  my_product: Partial<MyProductInput> | null
  /** `ia`: a última seção é o kit de vídeo com IA no lugar das cenas para gravar. */
  mode: BriefMode
  output_md: string
  model: string | null
  cost_usd: number | null
  created_at: string
}

export interface Collection {
  id: number
  name: string
  notes: string | null
  created_at: string | null
  count: number
  covers: string[]
}

export interface CollectionItem {
  creative: CreativeListItem
  note: string | null
  added_at: string | null
}

export interface CollectionDetail {
  id: number
  name: string
  notes: string | null
  created_at: string | null
  count: number
  items: CollectionItem[]
}

export type Tracking = 'none' | 'watch' | 'auto'

export interface DailyStat {
  day: string
  active_creatives: number | null
  active_ads: number | null
  new_creatives: number | null
  paused_creatives: number | null
}

export interface PageListItem {
  id: number
  page_id: string
  name: string
  profile_uri: string | null
  like_count: number | null
  categories: string[] | null
  home_country: string | null
  tracking: Tracking
  competitor_id: number | null
  collect_interval_h: number | null
  next_collect_at: string | null
  last_complete_collect_at: string | null
  priority: number | null
  first_seen_at: string | null
  active_creatives: number | null
  total_creatives: number | null
  qualified_creatives: number | null
}

export interface PageDetail extends PageListItem {
  daily: DailyStat[]
  runs: CollectRun[]
}

export interface PagePatch {
  tracking?: Tracking
  collect_interval_h?: number | null
  priority?: number | null
}

export interface CompetitorPage {
  id: number
  page_id: string
  name: string
  tracking: Tracking
  active_creatives: number | null
  last_complete_collect_at: string | null
}

export interface Competitor {
  id: number
  name: string
  notes: string | null
  created_at: string | null
  pages: CompetitorPage[]
  active_creatives: number | null
  new_7d: number | null
  paused_7d: number | null
}

export interface ScaledCreative extends CreativeListItem {
  from_active_ads: number | null
  to_active_ads: number | null
  delta: number | null
}

export interface CompetitorDiff {
  days: number
  since: string | null
  new: CreativeListItem[]
  paused: CreativeListItem[]
  scaled: ScaledCreative[]
}

export type SettingGroup =
  | 'selos'
  | 'nota'
  | 'coleta'
  | 'midia'
  | 'precificacao'
  | 'oportunidade'
  | 'sensiveis'
  | 'ia'
  | 'operacao'
/** `list`: lista de textos, editada separada por vírgula. */
export type SettingType = 'number' | 'text' | 'bool' | 'list' | 'json'

export interface SettingItem {
  key: string
  value: unknown
  default: unknown
  label: string
  description: string | null
  group: SettingGroup
  type: SettingType
}

export interface Keyword {
  id: number
  term: string
  country: string
  language: string | null
  niche: string | null
  active: boolean
  interval_h: number | null
  last_run_at: string | null
  ads_seen_total: number | null
  ads_qualified_total: number | null
  /** Rendimento de 0 a 1 (qualificados / vistos). Se ausente, a tela calcula. */
  yield_rate?: number | null
}

export interface KeywordInput {
  term: string
  country: string
  language?: string | null
  niche?: string | null
  active?: boolean
  interval_h?: number | null
}

export type KeywordPatch = Partial<KeywordInput>

export type RunStatus = 'ok' | 'partial' | 'blocked' | 'error' | 'running' | 'queued' | (string & {})

export interface CollectRun {
  id: number
  kind: string
  keyword_term: string | null
  page_name: string | null
  country: string | null
  started_at: string | null
  finished_at: string | null
  status: RunStatus
  complete: boolean | null
  ads_seen: number | null
  ads_new: number | null
  ads_qualified: number | null
  error: string | null
}

/** Resposta de "buscar anúncios novos agora" (`POST /ops/collect-now`). */
export interface CollectNowResult {
  keywords: number
  pages: number
  /** Motivo de nada ter entrado na fila (ex.: coleta em pausa). */
  skipped?: string | null
}

export interface HealthAlert {
  level: 'erro' | 'aviso'
  code: string
  message: string
}

export interface HealthStatus {
  status?: 'ok' | 'degraded'
  db?: boolean
  last_collect_at?: string | null
  last_collect_status?: string | null
  collect_paused_until?: string | null
  failing_streak?: number
  pending_jobs?: Record<string, number>
  /** Tarefas em execução agora, por fila. */
  running_jobs?: Record<string, number>
  failed_jobs?: Record<string, number>
  /** Versão do programa (backend). */
  version?: string | null
  disk_usage_gb?: number | null
  ai?: AiStatus
  paths?: { media_dir?: string | null; export_dir?: string | null; models_dir?: string | null }
  /** Fase 5 */
  error_rate_7d?: number | null
  runs_7d?: number | null
  budget?: { used: number; limit: number; window?: string | null } | null
  disk?: {
    media_gb?: number | null
    export_gb?: number | null
    backups_gb?: number | null
    limit_gb?: number | null
  } | null
  backup?: { last_at?: string | null; count?: number | null; dir?: string | null } | null
  smtp_enabled?: boolean
  /** Páginas de venda com erro de leitura. */
  failed_landings?: number
  digest?: { to_masked?: string | null; time?: string | null; last_sent_at?: string | null } | null
  alerts?: HealthAlert[]
}

/**
 * Fornecedor da IA de texto: a DeepSeek direta, o muapi.ai (revende os modelos DeepSeek V4), qualquer
 * API compatível com a da OpenAI (OpenRouter, Groq...) ou o Ollama (IA local, no próprio computador).
 */
export type AiProviderId = 'deepseek' | 'muapi' | 'openrouter' | 'openai_compat' | 'ollama'

/** Tarefas de IA que podem ir para fornecedores diferentes (roteamento). */
export type AiTaskId =
  | 'anatomy'
  | 'translate_adapt'
  | 'opportunity_verdict'
  | 'executive_summary'
  /** Plano v6 (E2): a IA olha os quadros do vídeo. */
  | 'vision'
  /** Plano v5: roteiro em conformidade para criativo de nicho sensível. */
  | 'compliant_script'

/** Motivo de um erro de IA devolvido pela API (`ai_error` no corpo do erro). */
export type AiErrorKind = 'chave' | 'saldo' | 'teto' | 'desligada' | 'rede' | 'outro'

export interface AiProvider {
  id: AiProviderId
  label: string
  /** Onde pegar a chave (texto para a tela) */
  site: string
  /** Formato esperado da chave (texto para a tela) */
  key_hint: string
  /** Explicação simples para a tela */
  description?: string
  /** "text", "json", "vision" */
  capabilities?: string[]
  /** Modelos sugeridos */
  models: string[]
  /** Modelo em uso neste fornecedor */
  model: string
  /** Aceita modelo digitado além das sugestões */
  free_model?: boolean
  /** false = local, sem chave (Ollama) */
  needs_key?: boolean
  /** Roda no computador: custo 0 e fora do teto */
  local?: boolean
  /** Endereço da API em uso */
  base_url?: string
  base_url_editable?: boolean
  /** Pronto para uso: chave (se usa) e endereço */
  configured: boolean
  source: 'app' | 'env' | null
  /** Chave mascarada; a chave inteira nunca chega ao navegador */
  masked: string | null
}

/** Uma tarefa de IA e o fornecedor que a atende. */
export interface AiTask {
  id: AiTaskId
  label: string
  /** "padrao" (segue o fornecedor ativo) ou o id de um fornecedor */
  route: 'padrao' | AiProviderId
  /** Fornecedor que de fato atende a tarefa */
  provider: AiProviderId
}

export interface AiKeyStatus {
  configured: boolean
  /** "app" (gravada em Configurações), "env" (arquivo .env) ou null */
  source: 'app' | 'env' | null
  masked: string | null
  model: string
  /** Fornecedor ativo */
  provider: AiProviderId
  providers: AiProvider[]
  /** Interruptor "Usar a IA" (setting `ai_on`) */
  switch_on?: boolean
  /** Interruptor ligado e fornecedor pronto */
  enabled?: boolean
  cap_usd?: number
  spent_month_usd?: number
  cap_reached?: boolean
  tasks?: AiTask[]
}

/** Resposta de `POST /products/{id}/ai/{tarefa}` e `POST /creatives/{id}/ai/translate-adapt`. */
export interface AiRunOut {
  job_id: number | null
  /** `pronto`: já havia resultado para os dados de agora (nada foi para a fila) */
  status: 'pronto' | 'na_fila' | 'ja_na_fila'
  result_id: number | null
}

/** Tarefas de IA de produto (rotas `/products/{id}/ai/{tarefa}`). */
export type ProductAiTask = 'opportunity-verdict' | 'executive-summary'

export interface AiVerdictOutput {
  verdict: 'modelar' | 'validar' | 'descartar'
  label: string
  reasons: string[]
  risks: string[]
  br_potential: 'alto' | 'medio' | 'baixo'
  br_adaptation: string
  /** 0 a 1 */
  confidence: number
}

export interface AiSummaryOutput {
  potencial: 'alto' | 'medio' | 'baixo'
  por_que_funciona: string[]
  riscos: string[]
  /** Sempre da conta do app, nunca da IA */
  preco_recomendado_brl: number | null
  cpa_maximo_brl: number | null
  veredito: 'modelar' | 'validar' | 'descartar'
  veredito_label: string
  texto: string
}

export interface AiTranslateOutput {
  idioma_original: string
  /** O anúncio já é em português: transcrição e texto vêm como estão */
  ja_em_portugues: boolean
  transcricao_pt: string
  copy_pt: string
  gancho_pt: string
  cta_pt: string
  adaptacao_cultural: string
  pode_modelar_br: boolean
  ajustes: string[]
  riscos_culturais: string[]
}

export interface AiVisionScene {
  /** Número do quadro do storyboard (começa em 1) */
  quadro: number
  tempo_s: number | null
  enquadramento: string
  o_que_aparece: string
  produto: string
  texto_na_tela: string
}

/** O que a IA viu nos quadros do vídeo (tarefa `vision`). */
export interface AiVisionOutput {
  resumo_visual: string
  estilo: string
  estilo_label: string
  cenario: string
  pessoas: string
  produto_visivel: string
  gancho_visual: string
  cenas: AiVisionScene[]
  como_filmar: string[]
  quadros_vistos: number
  /** Limite fixo: a IA viu quadros parados, sem movimento nem som */
  aviso: string
}

export interface AiResult<T = Record<string, unknown>> {
  id: number
  subject_type: 'product' | 'creative'
  subject_id: number
  task: AiTaskId
  task_label: string
  prompt_version: string
  provider: string | null
  model: string | null
  status: 'ok' | 'erro'
  output: T | null
  /** Mensagem do erro, já sem chave */
  error: string | null
  cost_usd: number
  created_at: string
  /** Feito com os dados e a versão do pedido de agora (false = desatualizado, vale refazer) */
  current: boolean
  /** Plano v5: resultado escondido (tradução de criativo "não modelar" vem com `output: null`). */
  hidden?: boolean
}

export interface AiJob {
  id: number
  task: AiTaskId
  status: 'pending' | 'running' | 'failed'
  attempts: number
  max_attempts: number
  last_error: string | null
  created_at: string
}

export interface AiResultsOut {
  subject_type: 'product' | 'creative'
  subject_id: number
  /** IA ligada e com chave no fornecedor padrão */
  enabled: boolean
  /** O resultado mais recente de cada tarefa */
  items: AiResult[]
  /** Pedidos na fila, rodando ou que falharam por último */
  jobs: AiJob[]
  /** Plano v5: criativo "não modelar" (não pode copiar nem traduzir). */
  blocked?: AiBlocked | null
}

export interface AiProviderInfo {
  id: AiProviderId
  label: string
  description: string
  capabilities: string[]
  models: string[]
  model: string
  free_model: boolean
  needs_key: boolean
  local: boolean
  paid: boolean
  configured: boolean
  active: boolean
}

export interface AiProvidersOut {
  active: AiProviderId
  enabled: boolean
  items: AiProviderInfo[]
  tasks: AiTask[]
}

export interface AiKeyTestResult {
  ok: boolean
  message: string
  model: string
  model_available: boolean
  provider: AiProviderId
  /** Saldo no fornecedor, quando ele informa (muapi) */
  balance_usd: number | null
}

/** Um modelo da lista carregada do fornecedor (plano v6, E0). */
export interface AiModel {
  id: string
  name: string
  /** Aceita imagem; `null` = o fornecedor não informa */
  vision: boolean | null
  free: boolean
  /** US$ por milhão de tokens de entrada e de saída (OpenRouter) */
  price_in_per_m: number | null
  price_out_per_m: number | null
  /** Preço de referência publicado pelo muapi, em US$ (a lista não diz a unidade) */
  price_ref_usd: number | null
  /** Tamanho do contexto, em tokens */
  context: number | null
}

/** `GET /settings/ai-models?provider=`: a lista guardada (vazia até a primeira carga). */
export interface AiModels {
  provider: AiProviderId
  /** Modelo em uso neste fornecedor */
  model: string
  fetched_at: string | null
  items: AiModel[]
}

/** `POST /settings/ai-models/load`: confere a chave, grava (se veio uma) e carrega a lista. */
export interface AiModelsLoadResult extends AiModels {
  ok: boolean
  /** false = a chave foi aceita, mas a lista não veio */
  loaded: boolean
  key_saved: boolean
  message: string
  balance_usd: number | null
}

export interface AiStatus {
  enabled: boolean
  provider?: AiProviderId
  key_source?: 'app' | 'env' | null
  model: string
  spent_month_usd: number
  cap_usd: number
  cap_reached: boolean
}

export interface MarketOption {
  code: string
  name: string
  group: string
  group_label: string
  active_creatives: number
  active_keywords: number
}

export interface CountOption {
  value: string
  label: string
  count: number
}

export interface MetaOptions {
  countries: string[]
  markets?: MarketOption[]
  page_categories?: CountOption[]
  triggers?: { value: string; label: string }[]
  adult_niches?: { value: string; label: string }[]
  health_niches?: { value: string; label: string }[]
  languages?: CountOption[]
  offer_types?: { value: string; label: string }[]
  landing_statuses?: { value: string; label: string }[]
  format_labels?: Record<string, string>
  formats: string[]
  badges: string[]
  checkouts: string[]
  info_platforms: string[]
  store_platforms: string[]
  vsl_players: string[]
  niches: string[]
  niche_topics?: { value: string; label: string; group: string }[]
  ctas: string[]
  bands?: { value: string; label: string }[]
  product_sorts?: { value: string; label: string }[]
  signature_categories?: (string | { value: string; label?: string })[]
  signature_match_in?: (string | { value: string; label?: string })[]
}

export interface JobQueued {
  job_id: number
  run_id?: number | null
}

/** Resposta de `archive`, `enrich` e `render`. */
export interface JobQueuedResult {
  queued: boolean
  job_id: number | null
}

/* ---------- Fase 5: Hoje ---------- */

export interface TodayCompetitorNews {
  competitor_id: number
  name: string
  new_ads: number
  paused_ads: number
  scaled: number
}

export interface TodayHeatingProduct {
  id: number
  name: string | null
  image_url: string | null
  /** Melhor criativo (só vem quando o produto não tem imagem própria). */
  main_creative?: ProductTopCreative | null
  temperature: number | null
  band: TempBand | null
  delta_24h: number | null
  ads_active: number | null
}

export interface TodayData {
  date?: string | null
  empty: boolean
  collect?: {
    last_run_at?: string | null
    last_status?: string | null
    ads_seen_today?: number | null
    runs_today?: number | null
    paused_until?: string | null
    failing_streak?: number | null
  } | null
  new_champions?: CreativeListItem[]
  rising?: CreativeListItem[]
  /** "Em alta agora": os que mais cresceram de verdade. */
  trending?: CreativeListItem[]
  countries?: string[]
  competitor_news?: TodayCompetitorNews[]
  heating_products?: TodayHeatingProduct[]
  alerts?: HealthAlert[]
}

/* ---------- Fase 5: Esteira ---------- */

export type PipelineStageKey =
  | 'minerado'
  | 'em_analise'
  | 'criativos_prontos'
  | 'subido'
  | 'validado'
  | 'descartado'

export type PipelinePriority = 'baixa' | 'media' | 'alta'

export interface PipelineCard {
  id: number
  stage: PipelineStageKey
  position: number
  priority: PipelinePriority
  notes: string | null
  created_at?: string | null
  updated_at?: string | null
  product: {
    id: number
    name: string | null
    image_url: string | null
    temperature: number | null
    band: TempBand | null
  } | null
  creative: {
    id: number
    title: string | null
    thumb_url: string | null
    badge: Badge | null
    score: number | null
  } | null
}

export interface PipelineStage {
  key: PipelineStageKey
  label: string
  count: number
  cards: PipelineCard[]
}

export interface PipelineBoard {
  stages: PipelineStage[]
}

export interface PipelineCreateInput {
  product_id?: number
  creative_id?: number
  stage?: PipelineStageKey
  priority?: PipelinePriority
  notes?: string
}

export interface PipelinePatch {
  stage?: PipelineStageKey
  position?: number
  priority?: PipelinePriority
  notes?: string | null
}

/* ---------- Fase 5: Receitas de filtro ---------- */

export interface SavedFilter {
  id: number
  name: string
  scope: string
  params: Record<string, unknown>
  builtin: boolean
}

/* ---------- Fase 5: Assinaturas ---------- */

export interface Signature {
  id: number
  name: string
  category: string
  pattern: string
  match_in: string
  active: boolean
}

export type SignatureInput = Omit<Signature, 'id'>

export interface SignatureListData {
  items: Signature[]
  categories?: string[]
  category_labels?: Record<string, string>
  match_in_options?: string[]
}

/* ---------- Fase 5: Tarefas e operação ---------- */

export interface JobItem {
  id: number
  queue: string
  kind: string
  payload?: unknown
  status: string
  attempts: number
  max_attempts: number
  last_error: string | null
  run_after?: string | null
  created_at?: string | null
  started_at?: string | null
  finished_at?: string | null
}

export interface JobList {
  items: JobItem[]
  total: number
}

export interface DigestTestResult {
  sent: boolean
  path?: string | null
  message?: string | null
}

export interface BackupResult {
  path: string
  size_bytes: number
  created_at: string
}

export interface BackupList {
  items: { name: string; size_bytes: number; created_at: string }[]
  dir?: string | null
}

/* ---------- Plano v3: mercados, abas e lojas ---------- */

export type TabCounts = Record<string, number>

export interface MarketUsage {
  group: string
  label: string
  countries: string[]
  weight: number
  /** Anúncios que o grupo pode ler hoje. */
  budget: number
  used: number
  active_keywords: number
  ads_7d: number
  /** Tem palavra-chave ligada e não leu nada em 7 dias. */
  stale: boolean
}

export interface MarketUsageList {
  items: MarketUsage[]
  daily_budget: number
}

export type StoreSortKey = 'active_creatives' | 'active_ads' | 'champions' | 'growth' | 'likes'

/** Uma página anunciante no ranking de Lojas vencedoras. */
export interface StoreItem {
  id: number
  page_id: string
  name: string
  profile_uri: string | null
  like_count: number | null
  categories: string[]
  home_country: string | null
  tracking: Tracking
  competitor_id: number | null
  competitor_name: string | null
  domain: string | null
  domains_count: number
  store_platform: string | null
  checkout: string | null
  info_platform: string | null
  active_creatives: number
  active_ads: number
  champions: number
  best_score: number | null
  oldest_start: string | null
  countries: string[]
  /** Variação de anúncios ativos em 7 dias. null = ainda sem foto de 7 dias atrás. */
  growth_7d_delta: number | null
}

export interface StoreFollowResult {
  competitor_id: number
  competitor_name: string
  created: boolean
}

/* ------------------------------------------------------------------ Para modelar */

export type ModelableSortKey = 'modeling' | 'score' | 'newest' | 'days'

export interface ModelingBreakdown {
  /** Até 60: nota do criativo, selo, crescimento, réplicas. */
  sale: number
  /** Até 40: formato, vídeo arquivado, transcrição, anatomia, página de venda, preço, funil, texto. */
  modeling: number
  /** O que conta a favor, em português, na ordem de peso. */
  reasons: string[]
  /** O que ainda falta para modelar com tudo na mão. */
  missing: string[]
}

export interface ModelableItem extends CreativeListItem {
  /** Nota de modelagem, 0 a 100. */
  modeling_score: number
  modeling_breakdown: ModelingBreakdown
  has_transcript: boolean
  /** Vídeo arquivado e transcrito: dá para modelar agora. */
  ready: boolean
}

export interface ModelableList extends Paginated<ModelableItem> {
  /** Quantos dos `total` já estão prontos (vídeo + transcrição). */
  ready_total: number
  /** Sempre 0: a lista não esconde mais os "não modelar". Fica por compatibilidade. */
  blocked_hidden?: number
  /** Janela aplicada: só anúncios vistos pela coleta nos últimos N dias (0 = sem corte). */
  seen_days?: number
  /** Quantos ficaram de fora por não terem sido vistos nesse prazo ("ativo não confirmado"). */
  unconfirmed_total?: number
}

/** Filtro de veredito da aba: vazio mostra tudo; `todos` é o valor antigo, com o mesmo efeito. */
export type ModelableVerdictFilter = '' | ModelingVerdictLevel | 'todos'

// ------------------------------------------------------------------ oportunidade (plano v4 T1/T4)

/** `comprovada`: há sinal de venda real; `sinal`: só indícios (anúncios, tempo no ar...). */
export type EvidenceLevel = 'comprovada' | 'sinal' | (string & {})
export type RegRisk = 'baixo' | 'medio' | 'alto' | (string & {})
export type VerdictKey = 'modelar' | 'validar' | 'descartar' | (string & {})

/** Fator que mais puxou a nota para cima (`ups`) ou para baixo (`downs`). */
export interface FactorBrief {
  key: string
  label: string
  delta: number
  explain: string
}

/** Um fator do Opportunity Score. `estimated`: sem dado, entrou neutro. */
export interface OpportunityFactor {
  key: string
  label: string
  weight: number
  value: unknown
  factor: number
  points: number
  delta: number
  estimated: boolean
  explain: string
}

export interface PricingSummary {
  sale_price: number | null
  recommended_price: number | null
  min_price: number | null
  cpa_max: number | null
  profit: number | null
  margin_pct: number | null
  viable: boolean
  reason: string | null
  estimated_fields: string[]
}

export interface RuleVerdict {
  verdict: VerdictKey
  label: string
  reasons: string[]
}

export interface AiVerdictSummary {
  verdict: VerdictKey | null
  label: string | null
  reasons: string[]
  risks: string[]
  br_potential: string | null
  br_adaptation: string | null
  confidence: number | string | null
  result_id: number
  model: string | null
  created_at: string
}

export interface ExecutiveSummary {
  potencial: string | null
  por_que_funciona: string[]
  riscos: string[]
  preco_recomendado_brl: number | null
  cpa_maximo_brl: number | null
  veredito: VerdictKey | null
  texto: string | null
  fonte: 'regra' | 'ia' | (string & {})
  result_id: number | null
  created_at: string | null
}

/** Barreira para vender no Brasil (Anatel ou Inmetro), achada nos títulos. Não entra na nota. */
export interface BrBarrier {
  key: 'anatel' | 'inmetro_brinquedo' | 'inmetro_eletro' | (string & {})
  /** Órgão: Anatel ou Inmetro */
  body: string
  label: string
  reason: string
  /** Termos achados nos títulos */
  terms: string[]
}

/** Um país na comparação lá fora × Brasil do produto. */
export interface MarketCountry {
  country: string
  ads_active: number
  creatives: number
  pages: number
  first_seen: string | null
  last_seen: string | null
}

/** O produto lá fora × no Brasil, contado pelos criativos dele. */
export interface ProductMarketGap {
  /** null: os números não bastam para dar uma situação */
  status: SensitiveGapStatus | null
  /** Dias entre a primeira vez lá fora e no Brasil (negativo: o Brasil saiu na frente). */
  gap_days: number | null
  home: string
  home_ads_active: number
  home_creatives: number
  home_pages: number
  home_first_seen: string | null
  home_last_seen: string | null
  abroad_ads_active: number
  abroad_creatives: number
  abroad_pages: number
  abroad_first_seen: string | null
  abroad_last_seen: string | null
  /** Países com anúncio ativo, do maior para o menor */
  abroad_countries: string[]
  countries: MarketCountry[]
}

export interface RecommendedItem {
  id: number
  title: string | null
  domain: string
  image_url: string | null
  category: string | null
  category_label: string | null
  countries: string[]
  main_creative: ProductTopCreative | null
  opportunity: number
  /** 0 a 1 */
  confidence: number | null
  ups: FactorBrief[]
  downs: FactorBrief[]
  /** 0 a 1 */
  br_fit: number | null
  /** Páginas anunciando o produto */
  competition: number
  /** 0 a 1 */
  saturation: number | null
  price: number | null
  currency: string | null
  price_brl: number | null
  /** Câmbio ou moeda presumidos */
  price_estimated: boolean | null
  pricing: PricingSummary | null
  reg_risk: RegRisk | null
  br_barriers: BrBarrier[]
  evidence_level: EvidenceLevel | null
  is_noise: boolean
  verdict: RuleVerdict
  ai_verdict: AiVerdictSummary | null
  active_ads: number
  favorite: boolean
  scored_at: string | null
}

export interface RecommendedList {
  items: RecommendedItem[]
  total: number
  page: number
  page_size: number
}

export type RecommendedSortKey =
  | 'opportunity'
  | 'confidence'
  | 'br_fit'
  | 'saturation'
  | 'price_brl'
  | 'cpa_max'
  | 'active_ads'
  | 'newest'

export interface PricingCost {
  value: number
  estimated: boolean
  label: string
}

export interface PricingScenario {
  cpa: number | null
  profit: number | null
  margin_pct: number | null
  roas: number | null
  viable: boolean
}

export type ScenarioKey = 'conservador' | 'moderado' | 'otimista'

/** Conta completa de precificação (`adspy.pricing.calc.compute`). Sem preço: quase tudo null. */
export interface PricingResult {
  sale_price: number | null
  costs: Record<string, PricingCost> | null
  total_cost: number | null
  min_price: number | null
  recommended_price: number | null
  price_range: { low: number | null; high: number | null } | null
  profit: number | null
  margin_pct: number | null
  cpa_max: number | null
  cac_max: number | null
  break_even_cpa: number | null
  expected_cpa: number | null
  min_profit: number | null
  viable: boolean
  reason: string | null
  estimated_fields: string[]
  scenarios: Partial<Record<ScenarioKey, PricingScenario>> | null
}

/** Custos por venda informados. Campo ausente: vale o padrão das configurações. */
export interface PricingIn {
  sale_price_brl?: number | null
  supplier_cost_brl?: number | null
  supplier_cost_ratio?: number | null
  shipping_brl?: number | null
  gateway_pct?: number | null
  gateway_fixed_brl?: number | null
  tax_pct?: number | null
  platform_pct?: number | null
  refund_pct?: number | null
  chargeback_pct?: number | null
  operation_brl?: number | null
  min_profit_brl?: number | null
  expected_cpa_brl?: number | null
  target_margin_pct?: number | null
  max_price_brl?: number | null
}

export interface PricingOut {
  product_id: number
  price: number | null
  currency: string | null
  price_brl: number | null
  /** O que o usuário informou */
  inputs: PricingIn
  /** Padrões em vigor nas configurações */
  defaults: PricingIn
  pricing: PricingResult
  opportunity: number | null
}

export interface SimulateIn extends PricingIn {
  product_id?: number | null
}

export interface SimulateOut {
  sale_price_brl: number | null
  inputs: PricingIn
  pricing: PricingResult
}

export interface OpportunityDetail {
  product_id: number
  title: string | null
  category: string | null
  category_label: string | null
  niche_tags: string[]
  is_noise: boolean
  noise_reason: string | null
  /** null: ainda não calculada */
  opportunity: number | null
  confidence: number | null
  evidence_level: EvidenceLevel | null
  br_fit: number | null
  br_fit_reasons: string[]
  saturation: number | null
  reg_risk: RegRisk | null
  reg_risk_terms: string[]
  br_barriers: BrBarrier[]
  /** null: nenhum criativo do produto tem país */
  market_gap: ProductMarketGap | null
  price: number | null
  currency: string | null
  price_brl: number | null
  factors: OpportunityFactor[]
  ups: FactorBrief[]
  downs: FactorBrief[]
  inputs: Record<string, unknown>
  pricing: PricingResult | null
  verdict: RuleVerdict | null
  rule_summary: ExecutiveSummary | null
  ai_verdict: AiVerdictSummary | null
  ai_summary: ExecutiveSummary | null
  scored_at: string | null
}

// ------------------------------------------------------------------ resultados de campanha

export interface CampaignResultIn {
  name: string
  product_id?: number | null
  creative_id?: number | null
  started_on?: string | null
  ended_on?: string | null
  spend_brl?: number
  impressions?: number
  clicks?: number
  conversions?: number
  revenue_brl?: number
  refunds?: number
  notes?: string | null
}

export type CampaignResultPatch = Partial<CampaignResultIn>

export interface CampaignMetrics {
  ctr_pct: number | null
  cpc: number | null
  cpm: number | null
  cpa: number | null
  conversion_pct: number | null
  ticket: number | null
  roas: number | null
  refund_brl: number | null
  ad_profit: number
  product_costs: number | null
  profit: number | null
  margin_pct: number | null
}

export type CampaignOutcome = 'melhor' | 'dentro' | 'pior' | 'sem_dados' | (string & {})

export interface CampaignComparison {
  cpa_max: number | null
  cpa_within_max: boolean | null
  cpa_gap: number | null
  expected_cpa: number | null
  predicted_profit_per_sale: number | null
  real_profit_per_sale: number | null
  outcome: CampaignOutcome
  summary: string
}

export interface CampaignResult {
  id: number
  name: string
  product_id: number | null
  product_title: string | null
  creative_id: number | null
  started_on: string | null
  ended_on: string | null
  spend_brl: number
  impressions: number
  clicks: number
  conversions: number
  revenue_brl: number
  refunds: number
  notes: string | null
  predicted: Record<string, unknown> | null
  metrics: CampaignMetrics
  comparison: CampaignComparison
  created_at: string
}

export interface CampaignResultList {
  items: CampaignResult[]
  total: number
  page: number
  page_size: number
}

// ------------------------------------------------------------------ plano v5: nichos sensíveis
// Formatos de `wiki/plano/v5-nichos-sensiveis/contrato-api.md` (N5a). Campos que o contrato marca
// como sempre presentes ficam obrigatórios; o resto é opcional para a tela não quebrar se faltar.

export type SensitiveStatus = 'sensivel' | 'duvidoso' | 'fora'
export type SensitiveRegRisk = 'baixo' | 'medio' | 'alto'
export type SensitiveVerdict = 'certo' | 'nicho_errado' | 'nao_sensivel'
export type SensitiveTab = 'desempenho_masculino' | 'calvicie' | 'emagrecimento' | 'outros' | 'todos'
export type SensitiveMarket = 'br' | 'exterior' | 'tudo'

/** Bandeira de risco com o motivo (`RiskFlag`). */
export interface SensitiveRiskFlag {
  flag: string
  /** Texto em português. */
  label: string
  level: SensitiveRegRisk
  /** Bandeira grave: liga o "não modelar". */
  blocks: boolean
  /** Termos que acenderam a bandeira (pode vir vazio). */
  terms: string[]
}

/** Um termo do dicionário que bateu no anúncio ("por que caiu aqui", `MatchedTerm`). */
export interface SensitiveMatch {
  term: string
  /** Onde bateu: `ad`, `link_description`, `page_name`, `page_category`, `ocr`, `landing`, `domain` ou `ia`. */
  field: string
  weight: number
  kind: string | null
  dimension: string | null
  niche: string | null
  key: string | null
  concept: string | null
  /** Bateu depois de desfazer a escrita disfarçada (números no lugar de letras). */
  via_deobfuscation: boolean
  /** Bandeiras sugeridas pela IA (só quando `field = ia`). */
  flags?: string[]
}

/** Classificação sensível de um criativo (`SensitiveInfo`, igual na lista e no dossiê). */
export interface CreativeSensitiveBlock {
  status: SensitiveStatus
  /** Confiança de 0 a 1. */
  score: number
  niches: string[]
  subniches: string[]
  primary_niche: string | null
  primary_subniche: string | null
  scores?: Record<string, number>
  funnel_type: string | null
  formats: string[]
  ingredients: string[]
  concepts: string[]
  hooks: string[]
  offer_flags: string[]
  audience: string[]
  risk_flags: SensitiveRiskFlag[]
  reg_risk: SensitiveRegRisk | null
  do_not_model: boolean
  /** Motivos em português (vazio quando pode modelar). */
  do_not_model_reasons: string[]
  obfuscated: boolean
  matched: SensitiveMatch[]
  /** `regra`, `ia` ou `manual` (corrigido pelo usuário). */
  method: string
  user_verdict: SensitiveVerdict | null
  lexicon_version?: number
  classified_at: string | null
  /** Já tem texto lido da imagem. */
  has_ocr?: boolean
}

/** Item de `GET /sensitive/creatives` (`SensitiveCard`): o cartão de sempre mais o bloco sensível. */
export interface SensitiveCreativeItem extends CreativeListItem {
  sensitive: CreativeSensitiveBlock
  /** Anúncios sensíveis do anunciante. */
  page_sens_ads?: number
  page_tracking?: Tracking
}

export interface SensitiveFacetValue {
  value: string
  count: number
}

/** `GET /sensitive/facets`. Cada grupo vem em ordem de contagem; a contagem ignora o próprio grupo. */
export interface SensitiveFacetsOut {
  total: number
  market: Partial<Record<SensitiveMarket, number>>
  tabs: Partial<Record<SensitiveTab, number>>
  groups: Record<string, SensitiveFacetValue[]>
  toggles: Partial<Record<'do_not_model' | 'obfuscated' | 'cloaker' | 'has_vsl' | 'growing', number>>
  cached?: boolean
  generated_at?: string
}

export interface SensitiveOfferLanding {
  id: number
  domain: string | null
  final_url: string | null
  title: string | null
  checkout: string | null
  store_platform: string | null
  vsl_player: string | null
  funnel_type: string | null
  cloaker_suspect: boolean
}

/** `GET /sensitive/offers`: criativos agrupados por produto (ou pela página de venda). */
export interface SensitiveOffer {
  /** `p:<product_id>` ou `l:<landing_page_id>`. */
  key: string
  product: ProductRef | null
  landing: SensitiveOfferLanding | null
  creatives: number
  advertisers: number
  active_ads: number
  countries: string[]
  niches: string[]
  funnel_types: string[]
  first_seen: string | null
  last_seen: string | null
  price_brl: number | null
  checkout: string | null
  top_creative_id: number | null
  thumb_url: string | null
  do_not_model: boolean
}

export type SensitiveOfferSort = 'criativos' | 'anunciantes' | 'ativos' | 'recentes'

/** `GET /sensitive/advertisers`: anunciantes com criativo que passa nos filtros. */
export interface SensitiveAdvertiser {
  page: PageRef
  /** Anúncios sensíveis do anunciante (todos). */
  sens_ads: number
  sens_niches: string[]
  creatives: number
  active_ads: number
  countries: string[]
  last_seen: string | null
  tracking: Tracking
  /** Quando virou "acompanhado" sozinho por ser sensível. */
  sens_promoted_at: string | null
  competitor_id: number | null
  next_collect_at: string | null
  top_creative_id: number | null
  thumb_url: string | null
}

export type SensitiveAdvertiserSort = 'sens_ads' | 'criativos' | 'ativos' | 'recentes'

/** `GET /sensitive/angles`: ranking de conceitos (truque, produto...) por nicho. */
export interface SensitiveAngle {
  concept: string
  label: string | null
  /** `truque`, `produto`, `remedio` ou `ingrediente`. */
  kind: string | null
  niche: string | null
  creatives: number
  active_ads: number
  pages: number
  new_7d: number
  prev_7d: number
  /** null quando não havia nenhum na semana anterior. */
  growth_7d_pct: number | null
  countries: { country: string; creatives: number }[]
}

export interface SensitiveAnglesOut {
  items: SensitiveAngle[]
  total: number
}

export type SensitiveAngleSort = 'criativos' | 'ativos' | 'crescimento' | 'novos'

export type SensitiveGapStatus = 'so_fora' | 'chegando' | 'presente' | 'saturado_br'

export interface SensitiveGapCountry {
  country: string
  ads_active: number
  creatives: number
  pages: number
  first_seen: string | null
  last_seen: string | null
}

export interface SensitiveGapExample {
  id: number
  thumb_url: string | null
  title: string | null
  body_text: string | null
  page_name: string | null
  countries: string[]
}

/** Item de `GET /sensitive/gaps` ("Lá fora × Brasil"). */
export interface SensitiveGap {
  concept: string
  label?: string | null
  niche: string | null
  status: SensitiveGapStatus
  opportunity: number | null
  /** Dias entre a primeira vez lá fora e no Brasil (negativo: o Brasil saiu na frente). */
  gap_days: number | null
  home: string
  home_ads_active: number
  home_creatives: number
  home_pages: number
  home_first_seen: string | null
  home_last_seen: string | null
  abroad_ads_active: number
  abroad_creatives: number
  abroad_pages: number
  abroad_first_seen: string | null
  abroad_last_seen: string | null
  abroad_countries: string[]
  countries: SensitiveGapCountry[]
  examples: number[]
  example_cards?: SensitiveGapExample[]
  members?: string[]
}

export interface SensitiveGapsOut {
  items: SensitiveGap[]
  total: number
  /** null = `concept_markets` ainda vazia ("ainda sem dados"). */
  updated_at: string | null
}

/** Célula nicho × país de `GET /sensitive/coverage`. */
export interface SensitiveCoverageCell {
  niche: string
  country: string
  keywords_active: number
  keywords_paused: number
  /** Coletas na janela (padrão 24 horas). */
  runs: number
  ads_seen: number
  sensitive_new: number
  last_error: string | null
  last_error_at: string | null
}

export interface SensitiveCoverageOut {
  since: string
  niches: string[]
  countries: string[]
  cells: SensitiveCoverageCell[]
}

/** `POST /sensitive/creatives/{id}/feedback`. */
export interface SensitiveFeedbackIn {
  verdict: SensitiveVerdict
  niche?: string | null
  subniche?: string | null
}

export interface LexiconTreeSub {
  /** null = termos do nicho sem subnicho. */
  key: string | null
  terms: number
  ads: number
}

export interface LexiconTreeNiche {
  niche: string
  group: string
  priority: boolean
  terms: number
  inactive: number
  ads: number
  subniches: LexiconTreeSub[]
}

export interface LexiconTreeDimension {
  dimension: string
  terms: number
  keys: { key: string | null; terms: number; ads: number }[]
}

/** `GET /lexicon/tree`. */
export interface LexiconTreeOut {
  version: number
  groups: string[]
  niches: LexiconTreeNiche[]
  dimensions: LexiconTreeDimension[]
}

export interface LexiconTerm {
  id: number
  concept: string | null
  dimension: string
  niche: string | null
  key: string | null
  lang: string
  term: string
  display: string | null
  kind: string
  weight: number
  is_prefix: boolean
  short_guard: boolean
  /** Também vira palavra de coleta na Biblioteca de Anúncios. */
  collect: boolean
  exact_phrase: boolean
  verified: boolean
  source: string
  active: boolean
  hits_7d: number
  last_hit_at: string | null
  created_at: string
  updated_at: string
}

export interface LexiconTermIn {
  dimension?: string
  niche?: string | null
  key?: string | null
  lang: string
  term: string
  display?: string | null
  kind: string
  weight?: number | null
  is_prefix?: boolean
  collect?: boolean
  exact_phrase?: boolean
  verified?: boolean
  concept?: string | null
}

export interface LexiconTermPatch {
  term?: string
  display?: string | null
  kind?: string
  weight?: number | null
  key?: string | null
  niche?: string | null
  concept?: string | null
  is_prefix?: boolean
  short_guard?: boolean
  collect?: boolean
  exact_phrase?: boolean
  verified?: boolean
  active?: boolean
}

export interface LexiconTermSaved {
  term: LexiconTerm
  lexicon_version: number
}

export interface LexiconTermDeleted {
  id: number
  deleted: boolean
  /** Termo da semente: só foi desligado. */
  deactivated: boolean
  lexicon_version: number
}

export type LexiconSuggestionStatus = 'pendente' | 'aceita' | 'recusada'

export interface LexiconSuggestion {
  id: number
  term: string
  display: string | null
  lang: string | null
  niche_guess: string | null
  key_guess: string | null
  kind_guess: string | null
  support: number
  pages: number
  lift: number | null
  countries: string[]
  examples: number[]
  /** `mineracao`, `feedback` ou `produto`. */
  origin: string
  status: LexiconSuggestionStatus
  created_at: string
  decided_at: string | null
}

export interface LexiconAcceptIn {
  niche?: string | null
  key?: string | null
  kind?: string | null
  collect?: boolean
  display?: string | null
  dimension?: string | null
  lang?: string | null
}

export interface LexiconAcceptOut {
  suggestion: LexiconSuggestion
  term: LexiconTerm | null
  lexicon_version: number
}

export interface LexiconTestIn {
  text: string
  url?: string | null
  lang?: string | null
  page_name?: string | null
  link_description?: string | null
}

/** `POST /lexicon/test`: o que o classificador acharia do texto (nada é gravado). */
export interface LexiconTestOut {
  status: SensitiveStatus
  score: number
  primary_niche: string | null
  primary_subniche: string | null
  niches: { niche: string; score: number; subniches: string[] }[]
  matched: SensitiveMatch[]
  funnel_type: string | null
  funnel_signals?: string[]
  risk_flags: SensitiveRiskFlag[]
  reg_risk: SensitiveRegRisk | null
  do_not_model: boolean
  reasons: string[]
  formats: string[]
  ingredients: string[]
  concepts: string[]
  hooks: string[]
  offer_flags: string[]
  audience: string[]
  obfuscated: boolean
  lexicon_version?: number
}

export interface LexiconReclassifyOut {
  /** false = já havia uma reclassificação na fila (o `job_id` é o dela). */
  queued: boolean
  job_id: number | null
}

/** Bloqueio "não modelar" (corpo do 409 e `AiResultsOut.blocked`). */
export interface AiBlocked {
  detail: string
  blocked: 'do_not_model' | (string & {})
  reasons: string[]
}

/** Roteiro em conformidade (`task = compliant_script`). */
export interface AiCompliantScene {
  tempo?: string
  visual?: string
  fala?: string
  texto_tela?: string
}

export interface AiCompliantScriptOutput {
  titulo?: string
  angulo?: string
  gancho?: string
  cenas?: AiCompliantScene[]
  texto_anuncio?: string
  titulo_anuncio?: string
  cta?: string
  publico?: string
  cuidados?: string[]
  aviso_saude?: string
  alertas?: string[]
  conforme?: boolean
  nao_modelar?: string[]
}

/** Prova de loja (plano v6, E5): lista Tranco e catálogo Shopify. É sinal, não número de vendas. */
export interface StoreProof {
  domain: string
  platform: string | null
  tranco: {
    checked_day: string | null
    /** false: endereço de plataforma; a posição seria dela, não da loja. */
    applicable: boolean
    rank: number | null
    best_rank: number | null
    trend: 'subindo' | 'caindo' | 'estavel' | null
    series: { day: string; rank: number }[]
  }
  catalog: {
    tracked_since: string | null
    last_day: string | null
    ok: boolean | null
    error: string | null
    products_count: number | null
    truncated: boolean
    days_read: number
    new_count: number
    price_changes: number
    restocks: number
    events: {
      kind: 'novo' | 'preco' | 'voltou'
      day: string
      handle: string
      title: string | null
      price: string | number | null
      prev_price: string | number | null
    }[]
  }
}
