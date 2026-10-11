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
}

export type ProductSortKey = 'temperature' | 'active_ads' | 'active_creatives' | 'growth' | 'newest'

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

/** Produto parecido no Brasil escolhido à mão (para modelar). */
export interface BrazilMatchIn {
  url: string
  title?: string | null
  price_brl?: number | null
  note?: string | null
}

export interface BrazilMatch extends BrazilMatchIn {
  saved_at: string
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
}

export type MyProductInput = Omit<MyProduct, 'id'>

/** Roteiro modelado pela IA a partir de um criativo. */
export interface Brief {
  id: number
  creative_id: number
  my_product: Partial<MyProductInput> | null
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

export type SettingGroup = 'selos' | 'nota' | 'coleta' | 'midia' | 'ia' | 'operacao'
export type SettingType = 'number' | 'text' | 'bool' | 'json'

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
  failed_jobs?: Record<string, number>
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

/** Fornecedor da IA de texto: a DeepSeek direta ou o muapi.ai (que revende os modelos DeepSeek V4). */
export type AiProviderId = 'deepseek' | 'muapi'

export interface AiProvider {
  id: AiProviderId
  label: string
  /** Onde pegar a chave (texto para a tela) */
  site: string
  /** Formato esperado da chave (texto para a tela) */
  key_hint: string
  models: string[]
  /** Modelo em uso neste fornecedor */
  model: string
  configured: boolean
  source: 'app' | 'env' | null
  masked: string | null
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
}
