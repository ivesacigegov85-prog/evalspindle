import { useState, useEffect, useCallback, useRef } from 'react'
import { createRoot } from 'react-dom/client'
import {
  Activity,
  ArrowRight,
  BookOpen,
  Bot,
  Check,
  ChevronRight,
  CircleHelp,
  ClipboardList,
  FileBarChart2,
  FlaskConical,
  GitCompareArrows,
  Layers,
  LayoutDashboard,
  Library,
  Menu,
  Moon,
  PanelLeft,
  Play,
  Search,
  Settings2,
  Sun,
  Workflow,
  X,
  Globe2,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type {
  Agents,
  Brief,
  Complete,
  Health,
  Pack,
  Page,
  Prefs,
  Preset,
  Prompt,
  Translate,
} from './types'
import {
  defaults,
  navigate,
  request,
  pageLabels,
  Studio,
  useSetting,
  useStudio,
  runLabel,
  short,
  packName,
  statusName,
} from './lib'
import { Button, IconButton, Modal, Code, Notice } from './ui'
import { Dashboard } from './Dashboard'
import { Experiments, RunView, Traces, Compare, Reports } from './Results'
import { AgentsPage, Benchmarks, SettingsPage, SuitesPage } from './Library'
import { RunDialog } from './RunDialog'
import '@fontsource-variable/inter'
import '@fontsource/jetbrains-mono/latin-500.css'
import './styles.css'

const icons: Record<Page, LucideIcon> = {
  dashboard: LayoutDashboard,
  agents: Bot,
  suites: ClipboardList,
  experiments: FlaskConical,
  runs: Play,
  traces: Workflow,
  compare: GitCompareArrows,
  benchmarks: Library,
  reports: FileBarChart2,
  settings: Settings2,
}
const groups: { label: [string, string]; items: Page[] }[] = [
  { label: ['Workspace', '工作区'], items: ['dashboard', 'agents', 'suites'] },
  { label: ['Evaluation', '评估'], items: ['experiments', 'runs', 'traces', 'compare'] },
  { label: ['Resources', '资源'], items: ['benchmarks', 'reports'] },
]
function decodeRoute() {
  const [p, ...parts] = window.location.hash
    .replace(/^#\/?/, '')
    .split('/')
    .map((v) => {
      try {
        return decodeURIComponent(v)
      } catch {
        return ''
      }
    })
  return { page: (Object.hasOwn(icons, p) ? p : 'dashboard') as Page, parts }
}

function App() {
  const [theme, setTheme] = useSetting<'light' | 'dark'>('theme', 'light')
  const [lang, setLang] = useSetting<'en' | 'zh'>(
    'lang',
    navigator.language.startsWith('zh') ? 'zh' : 'en',
  )
  const [prefs, savePrefs] = useSetting<Prefs>('prefs', defaults)
  const t: Translate = (en, zh) => (lang === 'zh' ? zh : en)
  const [route, setRoute] = useState(decodeRoute)
  const [{ health, runs, agents, packs, prompts }, setData] = useState<{
    health?: Health
    runs: Brief[]
    agents?: Agents
    packs: Pack[]
    prompts: Prompt[]
  }>({ runs: [], packs: [], prompts: [] })
  const [error, setError] = useState(''),
    [drawer, setDrawer] = useState(false)
  const [compact, collapse] = useSetting<boolean>('sidebar', false)
  const [editor, setEditor] = useState<Preset | null>(null)
  const [modal, showModal] = useState<'docs' | 'search' | null>(null)
  const [toast, say] = useState('')
  const [active, setActive] = useState<{
    id: string
    completed: number
    total: number
    status: string
  } | null>(null)
  const order = useRef(0)
  const pages = useRef(1)
  const [hasOlder, setOlder] = useState(false)
  const refresh = useCallback(async () => {
    const id = ++order.current
    try {
      const [health, batches, agents, packs, prompts] = await Promise.all([
        request<Health>('health'),
        Promise.all(
          Array.from({ length: pages.current }, (_, i) =>
            request<Brief[]>('runs?limit=101&offset=' + i * 100),
          ),
        ),
        request<Agents>('agents'),
        request<Pack[]>('suites'),
        request<Prompt[]>('prompts'),
      ])
      if (id !== order.current) return
      setOlder(batches[batches.length - 1].length > 100)
      const runs = Array.from(
        new Map(batches.flatMap((batch) => batch.slice(0, 100)).map((item) => [item.id, item])).values(),
      )
      setData({ health, runs, agents, packs, prompts })
      const running = runs.find((r) => r.status === 'running')
      if (running)
        setActive({
          id: running.id,
          completed: running.completed,
          total: running.total,
          status: 'running',
        })
      setError('')
    } catch (e) {
      if (id === order.current) setError(String(e))
    }
  }, [])
  useEffect(() => {
    void refresh()
    const changed = () => {
      setRoute(decodeRoute())
      showModal(null)
      setDrawer(false)
      window.scrollTo(0, 0)
    }
    const pressed = (e: KeyboardEvent) => {
      if (
        (e.metaKey || e.ctrlKey) &&
        e.key.toLowerCase() === 'k' &&
        !document.querySelector('dialog[open]')
      ) {
        e.preventDefault()
        showModal('search')
      }
      if (e.key === 'Escape') setDrawer(false)
    }
    const visibility = () => {
      if (!document.hidden) void refresh()
    }
    window.addEventListener('hashchange', changed)
    window.addEventListener('keydown', pressed)
    document.addEventListener('visibilitychange', visibility)
    return () => {
      window.removeEventListener('hashchange', changed)
      window.removeEventListener('keydown', pressed)
      document.removeEventListener('visibilitychange', visibility)
    }
  }, [refresh])
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    document.documentElement.lang = lang === 'zh' ? 'zh-CN' : 'en'
    document.title = pageLabels[route.page][lang === 'en' ? 0 : 1] + ' · EvalSpindle'
  }, [theme, lang, route.page])
  useEffect(() => {
    if (!toast) return
    const id = setTimeout(() => say(''), 4200)
    return () => clearTimeout(id)
  }, [toast])
  useEffect(() => {
    if (!active) return
    let mounted = true
    let id = 0
    async function check() {
      try {
        const s = await request<{
          id: string
          completed: number
          total: number
          status: string
          error?: string
        }>('runs/' + active!.id + '/progress')
        if (!mounted) return
        if (['running', 'queued'].includes(s.status)) {
          setActive({ ...s, total: s.total || active!.total })
          id = window.setTimeout(check, 250)
        } else {
          setActive(null)
          await refresh()
          if (s.error) say(s.error)
          else
            say(lang === 'zh' ? '运行已更新 · ' + short(s.id) : 'Run ' + short(s.id) + ' · ' + s.status)
        }
      } catch (error) {
        if (mounted) {
          say(String(error))
          setActive(null)
        }
      }
    }
    id = window.setTimeout(check, 140)
    return () => {
      mounted = false
      clearTimeout(id)
    }
  }, [active?.id, refresh, lang])
  const finished = runs.filter((r): r is Complete => !!r.summary && r.status === 'completed')
  if (!health || !agents)
    return (
      <div className="boot">
        <img src="/mark.svg" width={42} alt="" />
        <b>EvalSpindle</b>
        {error ? (
          <>
            <Notice error>{error}</Notice>
            <Button onClick={refresh}>{t('Retry', '重试')}</Button>
          </>
        ) : (
          <div className="boot-bar" />
        )}
      </div>
    )
  const page = route.page
  const openDocs = () => showModal('docs')
  const newRun = (preset: Preset = {}) => {
    if (active) {
      say(t('Pause or finish the active run first.', '请先暂停或结束当前运行。'))
      return
    }
    setEditor(preset)
  }
  const navItem = (p: Page) => {
    const Icon = icons[p],
      label = t(...pageLabels[p])
    return (
      <a
        key={p}
        href={'#/' + p}
        aria-current={p === page ? 'page' : undefined}
        className={'nav-item ' + (p === page ? 'selected' : '')}
        onClick={() => setDrawer(false)}
        aria-label={label}
        title={label}
      >
        <Icon size={18} strokeWidth={1.8} />
        <span>{label}</span>
        {p === 'runs' && active && <i className="live-dot" />}
      </a>
    )
  }
  const view = () => {
    switch (page) {
      case 'dashboard':
        return <Dashboard />
      case 'agents':
        return <AgentsPage />
      case 'suites':
        return <SuitesPage parts={route.parts} />
      case 'experiments':
        return <Experiments />
      case 'runs':
        return <RunView id={route.parts[0]} />
      case 'traces':
        return <Traces parts={route.parts} />
      case 'compare':
        return <Compare parts={route.parts} />
      case 'benchmarks':
        return <Benchmarks />
      case 'reports':
        return <Reports />
      case 'settings':
        return <SettingsPage />
    }
  }
  return (
    <Studio.Provider
      value={{
        t,
        theme,
        setTheme,
        lang,
        setLang,
        health,
        runs,
        finished,
        agents,
        packs,
        prompts,
        prefs,
        savePrefs,
        refresh,
        older: hasOlder
          ? async () => {
              pages.current += 1
              await refresh()
            }
          : null,
        newRun,
        notify: say,
        openDocs,
      }}
    >
      <div className={'shell ' + (compact ? 'compact ' : '') + (drawer ? 'drawer-open' : '')}>
        <a
          className="skip"
          href="#main"
          onClick={(e) => {
            e.preventDefault()
            document.getElementById('main')?.focus()
          }}
        >
          {t('Skip to content', '跳到主内容')}
        </a>
        {drawer && (
          <button
            className="scrim"
            aria-label={t('Close navigation', '关闭导航')}
            onClick={() => setDrawer(false)}
          />
        )}
        <aside className="sidebar">
          <a href="#/dashboard" className="brand" aria-label="EvalSpindle">
            <img src="/mark.svg" width="32" height="32" alt="" />
            <span>EvalSpindle</span>
          </a>
          <div className="nav-container">
            <nav aria-label={t('Main navigation', '主导航')}>
              {groups.map(({ label, items }) => (
                <div className="nav-group" key={label[0]}>
                  <div className="nav-label">{t(...label)}</div>
                  {items.map(navItem)}
                </div>
              ))}
            </nav>
          </div>
          <div className="nav-bottom">
            <button
              className="nav-item"
              onClick={openDocs}
              aria-label={t('Quick guide', '快速指南')}
              title={t('Quick guide', '快速指南')}
            >
              <BookOpen size={18} />
              <span>{t('Quick guide', '快速指南')}</span>
            </button>
            {navItem('settings')}
            <div className="engine-card" title={health.database + ' · ' + health.version}>
              <div className="engine-glyph">
                <Activity size={19} />
              </div>
              <div>
                <b>{t('Local engine', '本地引擎')}</b>
                <small>
                  <i className="live-dot" />
                  {t('Online', '在线')} · v{health.version}
                </small>
              </div>
            </div>
          </div>
        </aside>
        <div className="workspace">
          <header className="topbar">
            <div className="top-left">
              <div className="desktop-toggle">
                <IconButton
                  icon={PanelLeft}
                  label={t('Toggle sidebar', '切换侧栏')}
                  onClick={() => collapse(!compact)}
                />
              </div>
              <div className="mobile-toggle">
                <IconButton
                  icon={Menu}
                  label={t('Open navigation', '展开导航')}
                  onClick={() => setDrawer(true)}
                />
              </div>
              <i className="divider" />
              <span className="workspace-name">
                <Layers size={15} />
                {t('Local workspace', '本地工作区')}
              </span>
              <ChevronRight className="crumb-arrow" size={14} />
              <b>{t(...pageLabels[page])}</b>
            </div>
            <div className="top-right">
              <button
                className="search-btn"
                aria-label={
                  t('Search…', '搜索…') + ' ' + (/Mac/.test(navigator.platform) ? '⌘' : 'Ctrl') + ' K'
                }
                onClick={() => showModal('search')}
              >
                <Search size={16} />
                <span>{t('Search…', '搜索…')}</span>
                <kbd>{/Mac/.test(navigator.platform) ? '⌘' : 'Ctrl'} K</kbd>
              </button>
              <button
                className="lang-btn"
                title={t('切换到中文', 'Switch to English')}
                aria-label={t('EN · 切换到中文', '中文 · Switch to English')}
                onClick={() => setLang(lang === 'en' ? 'zh' : 'en')}
              >
                <Globe2 size={16} />
                <span>{lang === 'en' ? 'EN' : '中文'}</span>
              </button>
              <IconButton
                icon={theme === 'light' ? Moon : Sun}
                label={t('Toggle theme', '切换主题')}
                onClick={() => setTheme(theme === 'light' ? 'dark' : 'light')}
              />
              <IconButton icon={CircleHelp} label={t('Help', '帮助')} onClick={openDocs} />
            </div>
          </header>
          <main tabIndex={-1} id="main">
            {error && (
              <Notice error>
                {error}
                <Button onClick={refresh}>{t('Retry', '重试')}</Button>
              </Notice>
            )}
            {active && (
              <div className="active-run" role="status">
                <Activity size={17} />
                <span>
                  {statusName(active.status, t)} · {short(active.id)}
                </span>
                <progress max={active.total || 1} value={active.completed} />
                <b>
                  {active.completed}/{active.total}
                </b>
                <button
                  className="link"
                  onClick={async () => {
                    try {
                      await request('runs/' + active.id + '/pause', {})
                      say(t('Pausing after current trials', '当前任务结束后暂停'))
                    } catch {
                      void refresh()
                    }
                  }}
                >
                  {t('Pause', '暂停')}
                </button>
              </div>
            )}
            <div key={page + '/' + route.parts.join('/')}>{view()}</div>
          </main>
        </div>
        {toast && (
          <div className="toast" role="status">
            <Check size={17} />
            {toast}
            <IconButton icon={X} label={t('Dismiss', '关闭')} onClick={() => say('')} />
          </div>
        )}
        {modal === 'docs' && <Docs close={() => showModal(null)} />}
        {modal === 'search' && <SearchModal close={() => showModal(null)} />}
        {editor && (
          <RunDialog
            preset={editor}
            close={() => setEditor(null)}
            launched={(id, total) => {
              setEditor(null)
              setActive({ id, total, status: 'queued', completed: 0 })
              navigate('runs', id)
            }}
          />
        )}
      </div>
    </Studio.Provider>
  )
}

function SearchModal({ close }: { close: () => void }) {
  const { t, runs, packs, agents } = useStudio()
  const [query, set] = useState('')
  const items = [
    ...Object.keys(icons).map((p) => ({
      label: t(...pageLabels[p as Page]),
      tag: t('Page', '页面'),
      go: () => navigate(p as Page),
    })),
    ...runs.map((r) => ({
      label: runLabel(r.label, t) + ' · ' + short(r.id),
      tag: t('Run', '运行'),
      go: () => navigate('runs', r.id),
    })),
    ...packs.map((p) => ({
      label: packName(p, t) + ' · ' + p.version,
      tag: t('Suite', '套件'),
      go: () => navigate('suites', p.id, p.version),
    })),
    ...[...agents.local, ...agents.saved].map((a) => ({
      label: a.name + ' · ' + a.model,
      tag: t('Agent', '智能体'),
      go: () => navigate('agents'),
    })),
  ]
  const found = items
    .filter((item) => (item.label + ' ' + item.tag).toLowerCase().includes(query.toLowerCase().trim()))
    .slice(0, 15)
  return (
    <Modal title={t('Search workspace', '搜索工作区')} onClose={close}>
      <div className="modal-body search-modal">
        <input
          autoFocus
          value={query}
          onChange={(e) => set(e.target.value)}
          placeholder={t('Search pages, runs, suites or agents', '搜索页面、运行、套件或智能体')}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && found.length) {
              close()
              found[0].go()
            }
          }}
        />
        {found.length ? (
          found.map((item, i) => (
            <button
              className="search-result"
              key={i}
              onClick={() => {
                close()
                item.go()
              }}
            >
              <span>{item.label}</span>
              <small>{item.tag}</small>
              <ArrowRight size={15} />
            </button>
          ))
        ) : (
          <p>{t('Nothing found', '未找到结果')}</p>
        )}
      </div>
    </Modal>
  )
}

function Docs({ close }: { close: () => void }) {
  const { t, newRun } = useStudio()
  return (
    <Modal title={t('Quick guide', '快速指南')} onClose={close}>
      <div className="modal-body prose">
        <h3>{t('1. Run a local test', '1. 运行本地测试')}</h3>
        <p>
          {t(
            'Choose Starter 10 and Reference. The agent only sees the task input and permitted tools. No model account is needed.',
            '选择入门 10 项和 Reference。智能体只能看到任务输入和允许的工具，无需模型账户。',
          )}
        </p>
        <Code value="evalspindle run starter -o artifacts" copy />
        <h3>{t('2. Catch a regression', '2. 定位退化')}</h3>
        <p>
          {t(
            'Compare Reference to Quick on the same suite. Select a failure to inspect the assertion and recorded events. Replay never calls a provider.',
            '在同一套件对比 Reference 和 Quick。点击失败项查看断言和事件。回放不会调用供应商。',
          )}
        </p>
        <Code value="evalspindle run core -a reference -a quick --repeats 2" copy />
        <h3>{t('3. Read the evidence', '3. 理解评估数据')}</h3>
        <p>
          {t(
            'The pass rate counts objective successes. A trial is one task × agent × repeat. Stability is the modal outcome share across repeats. A dash means missing data. API fees exclude hardware.',
            '通过率按客观测试计算。一次试次是一个任务、智能体和重复序号的组合。稳定性是重复试次中最常见结果的占比。横线表示缺少数据。API 费用不含硬件开销。',
          )}
        </p>
        <h3>{t('4. Test your own agent', '4. 测试自己的智能体')}</h3>
        <p>
          {t(
            'Create a private local project. Run it from the new folder. The first run intentionally misses a boundary case. Read the generated README for the fix.',
            '创建本地项目并在新目录中运行。首次测试有意漏掉一个边界情况，修复方式见生成的 README。',
          )}
        </p>
        <Code
          value={
            'evalspindle init agent-check\ncd agent-check\nevalspindle run -c plan.yaml -o artifacts/before'
          }
          copy
        />
        <a
          className="link"
          href="https://github.com/ivesacigegov85-prog/evalspindle/tree/main/docs"
          target="_blank"
          rel="noreferrer"
        >
          <BookOpen size={15} />
          {t('Open documentation', '打开文档')}
        </a>
      </div>
      <div className="modal-bottom">
        <Button onClick={close}>{t('Close', '关闭')}</Button>
        <Button
          kind="primary"
          icon={Play}
          onClick={() => {
            close()
            newRun({ suite: 'starter@1' })
          }}
        >
          {t('Start a run', '新建运行')}
        </Button>
      </div>
    </Modal>
  )
}
createRoot(document.getElementById('root')!).render(<App />)
