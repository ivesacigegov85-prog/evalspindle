export type Translate = (en: string, zh: string) => string
export type Page =
  | 'dashboard'
  | 'agents'
  | 'suites'
  | 'experiments'
  | 'runs'
  | 'traces'
  | 'compare'
  | 'benchmarks'
  | 'reports'
  | 'settings'
export type Agent = {
  name: string
  adapter: string
  model: string
  revision: string
  prompt: string
  prompt_version: string
  max_output_tokens?: number
  prompt_hash?: string
}
export type Price = {
  input: number
  output: number
  cached: number | null
  write: number | null
  source: string
  as_of: string
}
export type Agents = {
  local: Agent[]
  saved: Agent[]
  models: { adapter: string; model: string; price: Price }[]
  integrations: string[]
}
export type Prompt = {
  name: string
  version: string
  data: { text: string; hash: string }
  created: string
}
export type SchemaRule = {
  kind: string
  path?: string
  value?: unknown
  minimum?: number
  maximum?: number
  label?: string
  weight?: number
  dimension?: string
  required?: boolean
}
export type Task = {
  id: string
  version: string
  name: string
  category: string
  description: string
  input: Record<string, unknown>
  environment: { files?: Record<string, string>; state?: Record<string, unknown> }
  allowed_tools: string[]
  forbidden: string[]
  expected: unknown
  limits: {
    timeout_s: number
    max_calls: number
    max_tools: number
    max_tokens: number
    max_usd: number
  }
  rules: SchemaRule[]
  min_score: number
  cleanup: 'snapshot' | 'discard'
}
export type Suite = { name: string; tasks: Task[]; schema_version: 1 }
export type Pack = {
  name: string
  id: string
  version: string
  count: number
  categories: string[]
  source: 'builtin' | 'local'
}
export type Metric = number | null
export type Stats = {
  count: number
  passed: number
  failed: number
  success: Metric
  duration_ms: number
  mean_ms: Metric
  p95_ms: Metric
  cost_usd: Metric
  mean_usd: Metric
  held_usd: number
  known_cost_usd: number
  unknown_cost_count: number
  input_tokens: Metric
  output_tokens: Metric
  cached_tokens: Metric
  cache_write_tokens: Metric
  calls: number
  tool_calls: number
  errors: number
  retries: number
  mean_score: Metric
  stability: Metric
  dimensions: Record<string, Metric>
  score_bins: number[]
  statuses: Record<string, number>
}
export type Summary = Stats & {
  agents: Record<string, Stats>
  tasks: Record<string, { name: string; category: string; success: number; count: number }>
}
export type Brief = {
  id: string
  label: string
  created: string
  finished: string | null
  status: string
  total: number
  completed: number
  summary: Summary | null
  error?: string
}
export type Complete = Brief & { summary: Summary; status: 'completed' }
export type Check = {
  label: string
  kind: string
  passed: boolean
  dimension: string
  detail: string
  weight: number
  required: boolean
}
export type Recorded = {
  seq: number
  at: string
  ms: number
  attempt: number
  kind: string
  data: unknown
}
export type Trial = {
  task_id: string
  task_name: string
  agent: string
  category: string
  trial: number
  status: string
  score: number
  elapsed_ms: number
  cost_usd: Metric
  held_usd: number
  calls: number
  tool_calls: number
  errors: number
  retries: number
  output: unknown
  checks: Check[]
  events: Recorded[]
  reason: string | null
  usage: Record<string, Metric>
  judge: { source: string; score: Metric; verdict?: string; error?: string; model: string } | null
  task_hash: string
  version: string
  dimensions: Record<string, Metric>
}
export type Plan = {
  label: string
  suite: Suite
  agents: Agent[]
  weights?: Record<string, number>
  judge?: Agent | null
  concurrency: number
  repeats: number
  retries: number
  run_usd: number
  daily_usd: number
  gate?: { min_success: number; max_cost_growth?: Metric }
}
export type Quote = {
  approval: string | null
  requires_approval: boolean
  cells: number
  estimated_ceiling_usd: number
  price_cards: { agent: string; adapter: string; model: string; price: Price | null }[]
  unmetered: string[]
}
export type Report = Brief & {
  gates: Record<string, { passed: boolean; failures: string[]; warnings: string[] }>
  comparisons: Omit<Diff, 'gate'>[]
  summary: Summary
  manifest: { plan: Plan; environment: Record<string, unknown>; pricing: Quote; limitations: string[] }
  signature: string
  results: Trial[]
}
export type Health = {
  status: string
  version: string
  database: string
  allow_models: boolean
  formats: string[]
  exposure: { held: number; settled: number }
}
export type Pair = { before: Metric; after: Metric; growth: Metric; delta: Metric }
export type EventPointer = Pick<Recorded, 'seq' | 'kind'>
export type Loss = {
  task_id: string
  baseline_trial: number
  trial: number
  status: string
  failed_kinds: string[]
  difference: null | { position: number; baseline: EventPointer | null; candidate: EventPointer | null }
}
export type Diff = {
  losses?: Loss[]
  configuration: { field: string; before: string | null; after: string | null }[]
  matched: number
  regressions: string[]
  improvements: string[]
  changed: string[]
  added: string[]
  removed: string[]
  success: Pair
  time_ms: Pair
  cost_usd: Pair
  gate: { passed: boolean; failures: string[]; warnings: string[] }
  tasks: {
    task_id: string
    name: string
    delta: number
    old_usd: Metric
    new_usd: Metric
    old_ms: number
    new_ms: number
    before: number
    after: number
    reasons: string[]
    base_n: number
    candidate_n: number
    trace_trial: number
  }[]
}
export type Prefs = {
  repeats: number
  concurrency: number
  retries: number
  run_usd: number
  daily_usd: number
  threshold: number
  costGrowth: number
}
export type Preset = {
  suite?: string
  agent?: string
  agents?: string[]
  label?: string
  plan?: Plan
  resume?: string
}
