/**
 * Rótulos de cada tipo de tarefa (job) por fase, para botões, avisos e a tela de Operação.
 * As chaves são os `kind` registrados no backend (`adspy/jobs`, decorador `@register`).
 * Tipos desconhecidos caem no rótulo genérico, então um `kind` novo nunca quebra a tela.
 */

export type FaseDaTarefa = 'fila' | 'rodando' | 'ok' | 'erro'

export interface RotulosDaTarefa {
  /** Nome da tarefa, curto (ex.: "Transcrição"). */
  nome: string
  fila: string
  rodando: string
  ok: string
  erro: string
}

export type JobKind =
  | 'analyze_creative'
  | 'ai_task'
  | 'backup_db'
  | 'classify_categories'
  | 'cleanup_media'
  | 'cleanup_ops'
  | 'collect_keyword'
  | 'collect_page'
  | 'enrich_landing'
  | 'fetch_media'
  | 'fetch_thumb'
  | 'make_storyboard'
  | 'modeling_brief'
  | 'noop'
  | 'phash_backfill'
  | 'promote_media'
  | 'render_landing'
  | 'revalidate_landings'
  | 'rollup_day'
  | 'score_creatives'
  | 'score_opportunities'
  | 'send_digest'
  | 'transcribe'

const GENERICO: RotulosDaTarefa = {
  nome: 'Tarefa',
  fila: 'Na fila…',
  rodando: 'Processando…',
  ok: 'Pronto.',
  erro: 'A tarefa falhou.',
}

/** Monta os rótulos com a fila e o erro padrão, que quase nunca mudam. */
function r(nome: string, rodando: string, ok: string, erro?: string): RotulosDaTarefa {
  return { nome, fila: 'Na fila…', rodando, ok, erro: erro ?? `${nome}: falhou.` }
}

export const ROTULOS_DE_TAREFA: Record<JobKind, RotulosDaTarefa> = {
  analyze_creative: r('Anatomia com IA', 'Lendo o criativo com IA…', 'Anatomia pronta.', 'A IA não conseguiu ler o criativo.'),
  ai_task: r('Análise com IA', 'Pedindo análise à IA…', 'Análise pronta.', 'A IA não respondeu.'),
  backup_db: r('Backup', 'Fazendo o backup…', 'Backup feito.'),
  classify_categories: r('Categorias', 'Classificando categorias…', 'Categorias classificadas.'),
  cleanup_media: r('Limpeza de mídia', 'Limpando mídias antigas…', 'Mídias limpas.'),
  cleanup_ops: r('Limpeza do histórico', 'Limpando o histórico de tarefas…', 'Histórico limpo.'),
  collect_keyword: r('Coleta por palavra-chave', 'Coletando anúncios da palavra-chave…', 'Coleta concluída.'),
  collect_page: r('Coleta da página', 'Coletando anúncios da página…', 'Coleta concluída.'),
  enrich_landing: r('Página de venda', 'Lendo a página de venda…', 'Página de venda lida.', 'Não deu para ler a página de venda.'),
  fetch_media: r('Download do vídeo', 'Baixando o vídeo…', 'Vídeo baixado.', 'Não deu para baixar o vídeo.'),
  fetch_thumb: r('Miniatura', 'Baixando a miniatura…', 'Miniatura baixada.'),
  make_storyboard: r('Storyboard', 'Montando o storyboard…', 'Storyboard pronto.'),
  modeling_brief: r('Roteiro', 'Escrevendo o roteiro…', 'Roteiro pronto.', 'Não deu para escrever o roteiro.'),
  noop: r('Teste', 'Testando a fila…', 'Fila funcionando.'),
  phash_backfill: r('Impressão digital das imagens', 'Calculando as impressões digitais…', 'Impressões digitais calculadas.'),
  promote_media: r('Arquivo do vídeo', 'Guardando o vídeo no arquivo…', 'Vídeo guardado.'),
  render_landing: r('Captura da página', 'Capturando a página de venda…', 'Página capturada.', 'Não deu para capturar a página.'),
  revalidate_landings: r('Revalidação das páginas', 'Conferindo se as páginas continuam no ar…', 'Páginas conferidas.'),
  rollup_day: r('Resumo do dia', 'Fechando os números do dia…', 'Números do dia fechados.'),
  score_creatives: r('Notas dos criativos', 'Recalculando as notas…', 'Notas atualizadas.'),
  score_opportunities: r('Nota de oportunidade', 'Calculando a oportunidade…', 'Oportunidade calculada.'),
  send_digest: r('Resumo por e-mail', 'Enviando o resumo por e-mail…', 'Resumo enviado.', 'O e-mail não saiu.'),
  transcribe: r('Transcrição', 'Transcrevendo o áudio…', 'Transcrição pronta.', 'Não deu para transcrever o áudio.'),
}

/** Rótulos de um tipo de tarefa; tipo desconhecido (ou ausente) devolve os genéricos. */
export function rotulosDaTarefa(kind: string | null | undefined): RotulosDaTarefa {
  if (kind && kind in ROTULOS_DE_TAREFA) return ROTULOS_DE_TAREFA[kind as JobKind]
  return GENERICO
}

/** Rótulo de um tipo de tarefa numa fase. Ex.: `rotuloDaTarefa('transcribe', 'rodando')`. */
export function rotuloDaTarefa(kind: string | null | undefined, fase: FaseDaTarefa): string {
  return rotulosDaTarefa(kind)[fase]
}

/** Nome curto do tipo (para listas e histórico). Tipo desconhecido devolve o próprio `kind`. */
export function nomeDaTarefa(kind: string | null | undefined): string {
  if (kind && kind in ROTULOS_DE_TAREFA) return ROTULOS_DE_TAREFA[kind as JobKind].nome
  return kind || GENERICO.nome
}
