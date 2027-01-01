import { useState } from 'react'
import type { LucideIcon } from 'lucide-react'
import {
  ArrowRight,
  ArrowUpRight,
  Braces,
  CalendarDays,
  Calculator,
  ChevronDown,
  ChevronRight,
  ClipboardList,
  Code2,
  Download,
  FileCode2,
  FileSearch,
  FileText,
  FolderKanban,
  GitBranch,
  Languages,
  Layers3,
  Moon,
  PencilLine,
  Play,
  Plus,
  Save,
  Server,
  ShoppingBag,
  Sun,
  Table2,
  Terminal,
  Wrench,
  Workflow,
  Zap,
} from 'lucide-react'
import {
  agentKey,
  category,
  defaults,
  localName,
  money,
  navigate,
  packKey,
  packName,
  request,
  suiteURL,
  useRemote,
  useStudio,
} from './lib'
import type { Agent, Suite, Prefs } from './types'
import {
  Avatar,
  Busy,
  Button,
  Code,
  Empty,
  Field,
  Header,
  Modal,
  Notice,
  Numeric,
  Panel,
  SearchBox,
  Segment,
  Select,
} from './ui'
import { SuiteEditor } from './SuiteEditor'
const icons: Record<string, LucideIcon> = {
  core: Layers3,
  starter: Zap,
  summarization: FileText,
  extraction: FileSearch,
  files: FolderKanban,
  tables: Table2,
  math: Calculator,
  planning: Workflow,
  tools: Wrench,
  json: Braces,
  calendar: CalendarDays,
  orders: ShoppingBag,
  code: Code2,
  repair: FileCode2,
}
function PackIcon({ id }: { id: string }) {
  const Icon = icons[id] || ClipboardList
  const colors = ['violet', 'blue', 'teal', 'amber', 'rose']
  return (
    <span className={'pack-icon ' + colors[Math.max(0, Object.keys(icons).indexOf(id)) % 5]}>
      <Icon size={20} />
    </span>
  )
}
function AgentEditor({ source, close }: { source?: Agent; close: () => void }) {
  const { agents, prompts, t, health, notify, refresh } = useStudio()
  const [name, rename] = useState(
    source && !['reference', 'quick', 'legacy'].includes(source.name) ? source.name : '',
  )
  const [revision, version] = useState(source ? '' : '1')
  const [choice, select] = useState(source ? source.adapter + '@' + source.model : 'demo@reference')
  const [adapter, model] = choice.split('@')
  const [custom, ollama] = useState(source?.adapter === 'ollama' ? source.model : '')
  const [prompt, edit] = useState(source?.prompt || ''),
    [promptVersion, tag] = useState(source?.prompt_version || '1')
  const [error, set] = useState(''),
    [saving, busy] = useState(false)
  const models = health.allow_models ? agents.models : []
  const card = models.find((a) => a.adapter === adapter && a.model === model)
  async function save() {
    try {
      busy(true)
      await request('agents', {
        name,
        adapter,
        model: adapter === 'ollama' ? custom : model,
        revision,
        prompt,
        prompt_version: promptVersion,
      })
      await refresh()
      close()
      notify(t('Agent saved', '已保存智能体'))
    } catch (e) {
      set((e as Error).message)
    } finally {
      busy(false)
    }
  }
  return (
    <Modal
      title={source ? t('Create a revision', '新增版本') : t('Add agent', '添加智能体')}
      onClose={close}
    >
      <form
        className="modal-form"
        onSubmit={(e) => {
          e.preventDefault()
          void save()
        }}
      >
        <div className="modal-body stack-form">
          <div className="form-grid">
            <Field label={t('Agent ID', '智能体 ID')}>
              <input
                required
                value={name}
                onChange={(e) => rename(e.target.value)}
                placeholder="support-bot"
              />
            </Field>
            <Field label={t('Revision', '版本号')}>
              <input
                required
                value={revision}
                onChange={(e) => version(e.target.value)}
                placeholder="v2"
              />
            </Field>
          </div>
          <Field label={t('Runtime', '执行方式')}>
            <Select value={choice} onChange={(e) => select(e.target.value)}>
              {agents.local.map((a) => (
                <option key={a.model} value={'demo@' + a.model}>
                  {t('Local', '本地')} · {localName(a.model)}
                </option>
              ))}
              {models.map((a) => (
                <option key={a.adapter} value={a.adapter + '@' + a.model}>
                  {a.adapter} · {a.model}
                </option>
              ))}
              {health.allow_models && <option value="ollama@local">Ollama · localhost</option>}
            </Select>
          </Field>
          {adapter === 'ollama' && (
            <Field label={t('Installed local model', '已安装的本地模型')}>
              <input required value={custom} onChange={(e) => ollama(e.target.value)} />
            </Field>
          )}
          {card && (
            <Notice>
              {t('USD per million tokens', '每百万 Token 美元价格')} · {money(card.price.input)} /{' '}
              {money(card.price.output)} · {card.price.as_of}
              <br />
              {card.price.source}
            </Notice>
          )}
          {!!prompts.length && (
            <Field label={t('Load saved prompt', '载入提示词')}>
              <Select
                defaultValue=""
                onChange={(e) => {
                  const p = prompts[Number(e.target.value)]
                  edit(p.data.text)
                  tag(p.version)
                }}
              >
                <option value="" disabled>
                  {t('Choose a revision', '选择版本')}
                </option>
                {prompts.map((p, i) => (
                  <option value={i} key={p.name + p.version}>
                    {p.name} · {p.version}
                  </option>
                ))}
              </Select>
            </Field>
          )}
          <Field label={t('Prompt version', '提示词版本')}>
            <input required value={promptVersion} onChange={(e) => tag(e.target.value)} />
          </Field>
          <Field
            label={t('Instructions', '提示词内容')}
            hint={t(
              'Never enter credentials. Keys stay in the server environment.',
              '请勿在这里填写密钥。密钥只保存在服务端环境变量中。',
            )}
          >
            <textarea
              value={prompt}
              onChange={(e) => edit(e.target.value)}
              rows={5}
              maxLength={16000}
              placeholder="Normalize case"
            />
          </Field>
          {error && <Notice error>{error}</Notice>}
        </div>
        <div className="modal-bottom">
          <Button onClick={close}>{t('Cancel', '取消')}</Button>
          <Button type="submit" icon={Save} kind="primary" disabled={saving}>
            {t('Save agent', '保存智能体')}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
const providerNames: Record<string, string> = {
  openai: 'OpenAI Responses',
  'openai-agents': 'OpenAI Agents SDK',
  anthropic: 'Anthropic Messages',
  gemini: 'Gemini',
  ollama: 'Ollama',
  compatible: 'OpenAI-compatible',
  python: 'Python',
  command: 'CLI',
}
const examples: Record<string, string> = {
  openai: 'openai:gpt-6-luna',
  'openai-agents': 'openai-agents:gpt-6-luna',
  anthropic: 'anthropic:claude-haiku-4-5',
  gemini: 'gemini:gemini-3.5-flash-lite',
  ollama: 'ollama:YOUR_LOCAL_MODEL',
}
export function AgentsPage() {
  const { t, agents, newRun, health } = useStudio()
  const [editor, setEditor] = useState<Agent | null | undefined>(undefined),
    [active, show] = useState('')
  const localDesc: Record<string, string> = {
    reference: t('Deterministic solver for the synthetic suite.', '适用于合成任务的确定性求解器。'),
    quick: t('Simplified sorting, rounding and case handling.', '简化排序、舍入和大小写处理。'),
    legacy: t(
      'Earlier heuristics for testing regression signals.',
      '早期启发式规则，用于检验退化信号。',
    ),
  }
  const items = [...agents.saved, ...agents.local]
  return (
    <div className="stack">
      <Header
        title={t('Agents', '智能体')}
        subtitle={t(
          'Version your configurations and connect a runtime.',
          '管理配置版本，接入智能体运行环境。',
        )}
      >
        <Button icon={Plus} kind="primary" onClick={() => setEditor(null)}>
          {t('Add agent', '添加智能体')}
        </Button>
      </Header>
      <div className="cards">
        {items.map((a) => (
          <article className="panel agent-card" key={agentKey(a)}>
            <div className="between">
              <Avatar large agent={a.model} />
              <span className="chip">{a.adapter === 'demo' ? t('Local', '本地') : a.adapter}</span>
            </div>
            <h2>
              {localName(a.name)} <small>v{a.revision}</small>
            </h2>
            <p>{a.prompt || localDesc[a.model] || a.model}</p>
            <div className="between">
              <Button kind="subtle" icon={PencilLine} onClick={() => setEditor(a)}>
                {t('New revision', '新增版本')}
              </Button>
              <Button icon={Play} onClick={() => newRun({ agent: agentKey(a) })}>
                {t('Run', '运行')}
              </Button>
            </div>
          </article>
        ))}
      </div>
      <Panel
        title={t('Adapter catalog', '适配器目录')}
        note={
          health.allow_models
            ? t(
                'Fixed model presets are enabled. Every network run requires a quote.',
                '固定模型预设已开启，网络运行前需确认预估费用。',
              )
            : t(
                'Network calls are off in Studio. Configure remote and custom agents from the CLI.',
                '工作台网络调用已关闭。通过命令行配置远程和自定义智能体。',
              )
        }
      >
        <div className="adapter-list">
          {agents.integrations.map((k) => (
            <button key={k} onClick={() => show(k)}>
              <span className="run-icon violet">
                {k === 'command' ? (
                  <Terminal size={17} />
                ) : k === 'python' ? (
                  <Code2 size={17} />
                ) : (
                  <Server size={16} />
                )}
              </span>
              <b>{providerNames[k]}</b>
              <ChevronRight size={16} />
            </button>
          ))}
        </div>
      </Panel>
      {editor !== undefined && (
        <AgentEditor source={editor || undefined} close={() => setEditor(undefined)} />
      )}
      {active && (
        <Modal title={providerNames[active]} onClose={() => show('')}>
          <div className="modal-body stack-form">
            <Notice>
              {examples[active]
                ? t(
                    'Preview only. A matching approval code is required to run.',
                    '仅预览。实际运行需要与计划匹配的授权码。',
                  )
                : t(
                    'Only run trusted code. Review the local plan and its arguments first.',
                    '仅运行可信代码，先审查本地计划及其参数。',
                  )}
            </Notice>
            <Code
              copy
              value={
                examples[active]
                  ? 'evalspindle run starter -a ' + examples[active] + ' --quote'
                  : 'evalspindle run -c examples/' + active + '.yaml --quote'
              }
            />
            <a
              className="link"
              target="_blank"
              rel="noreferrer"
              href="https://github.com/ivesacigegov85-prog/evalspindle/blob/main/docs/adapters.md"
            >
              {t('Adapter guide', '适配指南')}
              <ArrowUpRight size={15} />
            </a>
          </div>
        </Modal>
      )}
    </div>
  )
}

function SuiteView({ id, version }: { id: string; version: string }) {
  const { t, packs, newRun } = useStudio(),
    [editing, edit] = useState(false)
  const { data, error } = useRemote<Suite>(suiteURL(id + '@' + version))
  const pack = packs.find((p) => p.id === id && p.version === version)
  if (!data) return <Busy error={error} />
  return (
    <div className="stack">
      <Header
        title={pack ? packName(pack, t) : data.name}
        back="suites"
        subtitle={data.tasks.length + ' ' + t('tasks', '项任务') + ' · v' + version}
      >
        {['yaml', 'json'].map((fmt) => (
          <a
            className="button secondary"
            href={'/api/suites/' + id + '/download?version=' + version + '&fmt=' + fmt}
            download
            key={fmt}
          >
            <Download size={15} />
            {fmt.toUpperCase()}
          </a>
        ))}
        <Button icon={PencilLine} onClick={() => edit(true)}>
          {t('Edit as copy', '另存编辑')}
        </Button>
        <Button kind="primary" icon={Play} onClick={() => newRun({ suite: id + '@' + version })}>
          {t('Run suite', '运行套件')}
        </Button>
      </Header>
      <Panel
        title={t('Test definitions', '任务定义')}
        note={t(
          'Expand a task to see inputs, limits, reference output and checks.',
          '展开任务查看输入、执行上限、参考结果和评分规则。',
        )}
      >
        <div className="task-list">
          {data.tasks.map((task) => (
            <details key={task.id}>
              <summary>
                <PackIcon id={task.category} />
                <div>
                  <b>{task.name}</b>
                  <small>
                    {task.id} · v{task.version}
                  </small>
                </div>
                <span className="chip">{category(task.category, t)}</span>
                <ChevronDown size={16} />
              </summary>
              <div className="task-body">
                <p>{task.description}</p>
                <div className="form-grid">
                  <div>
                    <h3>{t('Input', '输入')}</h3>
                    <Code value={task.input} />
                  </div>
                  <div>
                    <h3>{t('Expected', '预期结果')}</h3>
                    <Code value={task.expected} />
                  </div>
                </div>
                <h3>{t('Checks and limits', '检查与限制')}</h3>
                <Code
                  value={{
                    rules: task.rules,
                    limits: task.limits,
                    allowed_tools: task.allowed_tools,
                    forbidden: task.forbidden,
                    environment: task.environment,
                    cleanup: task.cleanup,
                    min_score: task.min_score,
                  }}
                />
              </div>
            </details>
          ))}
        </div>
      </Panel>
      {editing && <SuiteEditor original={data} pack={pack} close={() => edit(false)} />}
    </div>
  )
}

export function SuitesPage({ parts }: { parts: string[] }) {
  const { t, packs, newRun } = useStudio()
  const [q, set] = useState(''),
    [mode, choose] = useState('all'),
    [create, edit] = useState(false)
  const rows = packs.filter(
    (p) =>
      (mode === 'all' || mode === p.source) &&
      (packName(p, t) + p.id + p.name).toLowerCase().includes(q.trim().toLowerCase()),
  )
  if (parts[0]) return <SuiteView id={parts[0]} version={parts[1] || '1'} />
  return (
    <div className="stack">
      <Header
        title={t('Test Suites', '测试套件')}
        subtitle={t(
          'Versioned tasks with explicit checks and disposable environments.',
          '任务定义可版本化，每次尝试都使用独立的临时环境。',
        )}
      >
        <Button icon={Plus} kind="primary" onClick={() => edit(true)}>
          {t('Create suite', '新建套件')}
        </Button>
      </Header>
      <Panel>
        <div className="toolbar between">
          <SearchBox value={q} set={set} placeholder={t('Search suites…', '搜索套件…')} />
          <Segment
            items={[
              ['all', t('All', '全部')],
              ['builtin', t('Built-in', '内置')],
              ['local', t('My suites', '我的套件')],
            ]}
            value={mode}
            set={choose}
            label={t('Source', '来源')}
          />
        </div>
        {rows.length ? (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  {[
                    t('Suite', '套件'),
                    t('Source', '来源'),
                    t('Tasks', '任务'),
                    t('Categories', '类别'),
                    t('Version', '版本'),
                    t('Actions', '操作'),
                  ].map((name) => (
                    <th key={name}>{name}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((p) => (
                  <tr
                    key={packKey(p)}
                    className="click-row"
                    onClick={() => navigate('suites', p.id, p.version)}
                  >
                    <td>
                      <button className="row-title">
                        <PackIcon id={p.id} />
                        {packName(p, t)}
                      </button>
                    </td>
                    <td>{p.source === 'local' ? t('Local', '本地') : t('Built-in', '内置')}</td>
                    <td>{p.count}</td>
                    <td>{p.categories.length}</td>
                    <td className="mono">v{p.version}</td>
                    <td>
                      <Button
                        icon={Play}
                        onClick={(e) => {
                          e.stopPropagation()
                          newRun({ suite: packKey(p) })
                        }}
                      >
                        {t('Run', '运行')}
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <Empty
            title={t('No matching suites', '没有匹配的套件')}
            action={
              <Button icon={Plus} onClick={() => edit(true)}>
                {t('Create suite', '新建套件')}
              </Button>
            }
          />
        )}
      </Panel>
      {create && <SuiteEditor close={() => edit(false)} />}
    </div>
  )
}

export function Benchmarks() {
  const { t, packs, newRun } = useStudio()
  const [q, search] = useState('')
  const catalog = packs.filter(
    (p) =>
      p.source === 'builtin' &&
      !['core', 'starter'].includes(p.id) &&
      (p.id + packName(p, t)).toLowerCase().includes(q.trim().toLowerCase()),
  )
  return (
    <div className="stack">
      <Header
        title={t('Benchmarks', '基准目录')}
        subtitle={t(
          'Original synthetic tasks maintained in Git. No external accounts required.',
          '通过 Git 维护的原创合成任务，无需外部账号。',
        )}
      >
        <a
          href="https://github.com/ivesacigegov85-prog/evalspindle/tree/main/marketplace"
          target="_blank"
          rel="noreferrer"
          className="button secondary"
        >
          <GitBranch size={16} />
          {t('Contribute', '参与贡献')}
          <ArrowUpRight size={14} />
        </a>
      </Header>
      <div className="feature-panel">
        <div>
          <span className="eyebrow">EVALSPINDLE CORE</span>
          <h2>{t('36 tasks across 12 categories', '12 类场景，36 项任务')}</h2>
          <p>
            {t(
              'From file verification and scheduling to numeric unit tests. Every case includes its reference and assertions.',
              '覆盖文件验证、日程安排和数值单元测试等任务。每项均包含参考结果和自动化断言。',
            )}
          </p>
          <div className="inline wrap">
            <Button kind="primary" icon={Play} onClick={() => newRun({ suite: 'core@1' })}>
              {t('Run full suite', '运行完整套件')}
            </Button>
            <Button onClick={() => navigate('suites', 'core', 1)}>
              {t('View definitions', '查看定义')}
              <ArrowRight size={15} />
            </Button>
          </div>
        </div>
        <div className="feature-art" aria-hidden>
          {Object.keys(icons)
            .slice(2)
            .map((k) => {
              const I = icons[k]
              return (
                <span key={k}>
                  <I size={22} />
                </span>
              )
            })}
        </div>
      </div>
      <div className="between wrap">
        <h2>{t('Browse categories', '浏览分类')}</h2>
        <SearchBox value={q} set={search} placeholder={t('Search benchmarks…', '搜索基准…')} />
      </div>
      <div className="cards library-grid">
        {catalog.map((p) => (
          <button
            key={p.id}
            className="panel category-card"
            onClick={() => navigate('suites', p.id, p.version)}
          >
            <PackIcon id={p.id} />
            <span>
              <b>{packName(p, t)}</b>
              <small>
                {p.count} {t('tasks', '个任务')} · v{p.version}
              </small>
            </span>
            <ChevronRight size={16} />
          </button>
        ))}
      </div>
      {!catalog.length && <Empty title={t('No matching categories', '没有匹配的分类')} />}
    </div>
  )
}
export function SettingsPage() {
  const { t, prefs, savePrefs, theme, setTheme, lang, setLang, health, notify } = useStudio()
  const [data, edit] = useState<Prefs>({ ...prefs })
  return (
    <div className="stack">
      <Header
        title={t('Settings', '设置')}
        subtitle={t(
          'Workspace preferences are saved in this browser.',
          '工作区偏好设置保存在此浏览器中。',
        )}
      />
      <div className="settings-grid">
        <div className="stack">
          <Panel title={t('Appearance', '外观')}>
            <div className="panel-body settings-panel">
              <div className="between">
                <span className="inline">
                  {theme === 'light' ? <Sun size={17} /> : <Moon size={17} />}
                  {t('Theme', '主题')}
                </span>
                <Segment
                  label={t('Theme', '主题')}
                  value={theme}
                  set={(v) => setTheme(v as 'light' | 'dark')}
                  items={[
                    ['light', t('Light', '浅色')],
                    ['dark', t('Dark', '深色')],
                  ]}
                />
              </div>
              <div className="between">
                <span className="inline">
                  <Languages size={17} />
                  {t('Language', '语言')}
                </span>
                <Segment
                  label={t('Language', '语言')}
                  value={lang}
                  set={(v) => setLang(v as 'zh' | 'en')}
                  items={[
                    ['en', 'English'],
                    ['zh', '中文'],
                  ]}
                />
              </div>
            </div>
          </Panel>
          <Panel
            title={t('Run defaults', '默认执行设置')}
            note={t(
              'Applied to new Studio runs. Stored results never change.',
              '应用于新建运行，历史记录保持不变。',
            )}
          >
            <form
              className="panel-body stack-form"
              onSubmit={(e) => {
                e.preventDefault()
                savePrefs(data)
                notify(t('Defaults saved', '已保存默认设置'))
              }}
            >
              <div className="form-grid">
                <Numeric
                  label={t('Repeats', '重复次数')}
                  value={data.repeats}
                  min={1}
                  max={1000}
                  onChange={(v) => edit({ ...data, repeats: v })}
                />
                <Numeric
                  label={t('Concurrency', '并发数')}
                  value={data.concurrency}
                  min={1}
                  max={16}
                  onChange={(v) => edit({ ...data, concurrency: v })}
                />
                <Numeric
                  label={t('Retries', '重试次数')}
                  value={data.retries}
                  max={5}
                  onChange={(v) => edit({ ...data, retries: v })}
                />
                <Numeric
                  label={t('Pass target (%)', '目标通过率（%）')}
                  value={data.threshold}
                  max={100}
                  step="any"
                  onChange={(v) => edit({ ...data, threshold: v })}
                />
                <Numeric
                  label={t('Run budget (USD)', '单次预算（美元）')}
                  value={data.run_usd}
                  max={1}
                  step="any"
                  onChange={(v) => edit({ ...data, run_usd: v })}
                />
                <Numeric
                  label={t('Daily budget (USD)', '每日预算（美元）')}
                  value={data.daily_usd}
                  max={2}
                  step="any"
                  onChange={(v) => edit({ ...data, daily_usd: v })}
                />
                <Numeric
                  label={t('Cost increase warning (%)', '成本增长警告（%）')}
                  value={data.costGrowth}
                  step="any"
                  onChange={(v) => edit({ ...data, costGrowth: v })}
                />
              </div>
              <div className="actions">
                <Button onClick={() => edit({ ...defaults })}>{t('Reset', '重置')}</Button>
                <Button kind="primary" type="submit" icon={Save}>
                  {t('Save defaults', '保存默认设置')}
                </Button>
              </div>
            </form>
          </Panel>
        </div>
        <div className="stack">
          <Panel title={t('Local engine', '本地引擎')} actions={<i className="live-dot" />}>
            <div className="panel-body settings-panel">
              <div className="between">
                <span>{t('Version', '版本')}</span>
                <b>v{health.version}</b>
              </div>
              <div className="between">
                <span>{t('Storage', '存储')}</span>
                <b>{health.database}</b>
              </div>
              <div className="between">
                <span>{t('Remote models', '远程模型')}</span>
                <b>
                  {health.allow_models ? t('Approval required', '需要授权') : t('Disabled', '已关闭')}
                </b>
              </div>
              <a className="link" href="/api/openapi.json" target="_blank" rel="noreferrer">
                {t('OpenAPI schema', 'OpenAPI 规范')}
                <ArrowUpRight size={15} />
              </a>
            </div>
          </Panel>
          <Panel title={t('Daily spend · UTC', '每日费用 · UTC')}>
            <div className="panel-body settings-panel">
              <div className="between">
                <span>{t('Settled estimate', '已结算估算值')}</span>
                <b>{money(health.exposure.settled)}</b>
              </div>
              <div className="between">
                <span>{t('Unresolved holds', '待确认预留')}</span>
                <b>{money(health.exposure.held)}</b>
              </div>
              <Notice>
                {t(
                  'Keys stay outside the browser. Only a server operator can enable network presets. Every new network plan requires explicit approval.',
                  '密钥保留在浏览器之外。只有服务端操作者可启用网络预设，每次发起网络计划都需要明确授权。',
                )}
              </Notice>
            </div>
          </Panel>
        </div>
      </div>
    </div>
  )
}
