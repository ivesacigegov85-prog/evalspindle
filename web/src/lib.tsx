import { createContext, useContext, useEffect, useState } from 'react'
import type {
  Agent,
  Agents,
  Brief,
  Complete,
  Health,
  Metric,
  Pack,
  Page,
  Prefs,
  Preset,
  Prompt,
  Translate,
} from './types'

type Lang = 'en' | 'zh'
type Theme = 'light' | 'dark'
export type State = {
  t: Translate
  lang: Lang
  theme: Theme
  setTheme: (theme: Theme) => void
  setLang: (lang: Lang) => void
  health: Health
  agents: Agents
  runs: Brief[]
  finished: Complete[]
  packs: Pack[]
  prompts: Prompt[]
  prefs: Prefs
  savePrefs: (p: Prefs) => void
  refresh: () => Promise<void>
  older: (() => Promise<void>) | null
  newRun: (p?: Preset) => void
  notify: (msg: string) => void
  openDocs: () => void
}
export const Studio = createContext<State | null>(null)
export const useStudio = () => useContext(Studio)!
export const defaults: Prefs = {
  repeats: 1,
  concurrency: 4,
  retries: 0,
  run_usd: 1,
  daily_usd: 2,
  threshold: 90,
  costGrowth: 30,
}
export function useSetting<T>(key: string, initial: T): [T, (v: T) => void] {
  const [value, save] = useState<T>(() => {
    try {
      const old = localStorage.getItem('evalspindle.' + key)
      return old ? JSON.parse(old) : initial
    } catch {
      return initial
    }
  })
  return [
    value,
    (next: T) => {
      save(next)
      try {
        localStorage.setItem('evalspindle.' + key, JSON.stringify(next))
      } catch {
        /* preferences remain in memory */
      }
    },
  ]
}
export async function request<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const res = await fetch(
    '/api/' + path,
    body === undefined
      ? { signal }
      : {
          method: 'POST',
          headers: { 'content-type': 'application/json' },
          body: JSON.stringify(body),
          signal,
        },
  )
  if (!res.ok) {
    const failure = await res.json().catch(() => ({ detail: res.statusText }))
    const fields = failure.errors
      ?.map((e: { field: string; message: string }) => e.field + ' · ' + e.message)
      .join(' / ')
    throw new Error(fields || failure.detail || 'Request failed')
  }
  return res.json()
}
export function useRemote<T>(path: string | null, body?: unknown) {
  const [state, set] = useState<{ path?: string; key?: string; data?: T; error?: string }>({})
  const key = body === undefined ? '' : JSON.stringify(body)
  useEffect(() => {
    const controller = new AbortController()
    set({})
    if (path)
      request<T>(path, key ? JSON.parse(key) : undefined, controller.signal)
        .then((data) => {
          if (!controller.signal.aborted) set({ path, key, data })
        })
        .catch((e) => {
          if (!controller.signal.aborted) set({ path, key, error: e.message })
        })
    return () => controller.abort()
  }, [path, key])
  // Avoid displaying a previous selection's data before the effect resets it.
  return state.path === path && state.key === key ? state : {}
}
export function dimensionLabels(t: Translate): Record<string, string> {
  return {
    completion: t('Completion', '完成度'),
    correctness: t('Correctness', '正确性'),
    adherence: t('Adherence', '遵循度'),
    tools: t('Tool use', '工具调用'),
    efficiency: t('Time', '时间效率'),
    cost: t('Cost', '成本效率'),
    stability: t('Stability', '稳定性'),
  }
}

export function routeHash(page: Page, ...ids: (string | number)[]) {
  return '#/' + [page, ...ids].map(String).map(encodeURIComponent).join('/')
}
export function navigate(page: Page, ...ids: (string | number)[]) {
  window.location.hash = routeHash(page, ...ids)
}
export function money(value: Metric | undefined): string {
  if (value == null) return '—'
  if (value < 0) return '−' + money(-value)
  if (value > 0 && value < 0.000000001) return '<$0.000000001'
  if (value > 0 && value < 0.01) return '$' + value.toFixed(9).replace(/0+$/, '')
  return '$' + value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 4 })
}
export const pct = (n: Metric | undefined, digits = 1) =>
  n == null ? '—' : Number((n * 100).toFixed(digits)) + '%'
export const delta = (n: Metric | undefined) =>
  n == null ? '—' : (n > 0 ? '+' : '') + Number((n * 100).toFixed(1)) + ' pp'
export const duration = (n: Metric | undefined) =>
  n == null
    ? '—'
    : Math.abs(n) >= 1000
      ? (n / 1000).toFixed(2) + ' s'
      : Math.abs(n) > 0 && Math.abs(n) < 0.005
        ? (n < 0 ? '−' : '') + '<0.005 ms'
        : Number(n.toFixed(Math.abs(n) < 1 ? 2 : 1)) + ' ms'
export const count = (n: Metric | undefined) => (n == null ? '—' : n.toLocaleString('en-US'))
export const sum = (values: number[]) => values.reduce((s, n) => s + n, 0)
export const average = (values: number[]) => (values.length ? sum(values) / values.length : null)
export function stamp(s: string, lang: Lang, seconds = false) {
  return new Date(s).toLocaleString(lang === 'zh' ? 'zh-CN' : 'en-US', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: seconds ? '2-digit' : undefined,
    hourCycle: 'h23',
  })
}
export const pretty = (v: unknown) => (typeof v === 'string' ? v : JSON.stringify(v, null, 2))
export const short = (id: string) => id.slice(0, 8)
export const agentKey = (a: Agent) => a.name + '@' + a.revision
export const packKey = (a: Pack) => a.id + '@' + a.version
export function suiteURL(key: string) {
  const [name, version] = key.split('@')
  return 'suites/' + name + '?version=' + (version || '1')
}
export function download(id: string, fmt: string) {
  return '/api/runs/' + id + '/reports/' + fmt
}
export function statusName(s: string, t: Translate) {
  const labels: Record<string, [string, string]> = {
    completed: ['Completed', '已完成'],
    passed: ['Passed', '通过'],
    failed: ['Failed', '失败'],
    error: ['Error', '错误'],
    blocked: ['Blocked', '已阻止'],
    timeout: ['Timeout', '超时'],
    paused: ['Paused', '已暂停'],
    running: ['Running', '运行中'],
    pausing: ['Pausing', '暂停中'],
    queued: ['Queued', '排队中'],
  }
  return labels[s] ? t(...labels[s]) : s
}
export const pageLabels: Record<Page, [string, string]> = {
  dashboard: ['Dashboard', '概览'],
  agents: ['Agents', '智能体'],
  suites: ['Test Suites', '测试套件'],
  experiments: ['Experiments', '实验'],
  runs: ['Runs', '运行记录'],
  traces: ['Traces', '执行轨迹'],
  compare: ['Compare', '对比分析'],
  benchmarks: ['Benchmarks', '基准目录'],
  reports: ['Reports', '报告'],
  settings: ['Settings', '设置'],
}
export const categoryNames: Record<string, [string, string]> = {
  summarization: ['Summarization', '文本总结'],
  extraction: ['Extraction', '信息提取'],
  files: ['Files', '文件整理'],
  tables: ['Tables', '表格处理'],
  math: ['Math', '数学计算'],
  planning: ['Planning', '多步规划'],
  tools: ['Tools', '工具调用'],
  json: ['JSON', 'JSON 生成'],
  calendar: ['Calendar', '日程安排'],
  orders: ['Orders', '订单管理'],
  code: ['Code', '代码实现'],
  repair: ['Repair', '单测修复'],
  custom: ['Custom', '自定义'],
  core: ['Core 36', '核心 36 项'],
  starter: ['Starter 10', '入门 10 项'],
}
export function category(k: string, t: Translate) {
  return categoryNames[k] ? t(...categoryNames[k]) : k
}
export function packName(p: Pack, t: Translate) {
  return p.source === 'builtin' ? category(p.id, t) : p.name
}
export function runLabel(name: string, t: Translate) {
  const zh: Record<string, string> = {
    'Core regression': '核心回归测试',
    'Function repair': '函数修复',
    'Case normalization': '大小写规范化',
    'Order lifecycle': '订单生命周期',
    'Dependency planning': '依赖关系规划',
    'Table processing': '表格处理',
    'Tool selection': '工具选择',
    'File organization': '文件分类',
    'Extraction accuracy': '提取准确率',
    'Initial baseline': '初始基准',
  }
  return t(name, zh[name] || name)
}
export function localName(agent: string) {
  return ['reference', 'legacy', 'quick'].includes(agent)
    ? agent[0].toUpperCase() + agent.slice(1)
    : agent
}
export const colorFor = (name: string) => {
  if (name === 'reference') return 'violet'
  if (name === 'quick') return 'blue'
  if (name === 'legacy') return 'amber'
  return ['teal', 'rose', 'blue', 'violet'][
    Array.from(name).reduce((v, ch) => v + ch.charCodeAt(0), 0) % 4
  ]
}
export const tracePath = (a: string, task: string, trial: number) => [a, task, String(trial)]
