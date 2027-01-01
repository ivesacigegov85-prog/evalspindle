import { useState, useEffect, useRef } from 'react'
import {
  ArrowRight,
  ArrowUpRight,
  CircleCheck,
  Clock3,
  Coins,
  Copy,
  FileDown,
  FileText,
  FlaskConical,
  GitCompareArrows,
  Layers3,
  ListChecks,
  Link2,
  Play,
  Pause,
  RefreshCw,
  RotateCcw,
  Save,
  SkipBack,
  SkipForward,
  Workflow,
  ChevronRight,
  AlertTriangle,
  ChevronDown,
} from 'lucide-react'
import type { Plan, Trial, Diff, Prompt, Report, Stats, Translate, Loss, EventPointer } from './types'
import {
  agentKey,
  count,
  delta,
  dimensionLabels,
  duration,
  localName,
  money,
  navigate,
  pct,
  request,
  routeHash,
  runLabel,
  short,
  stamp,
  statusName,
  tracePath,
  useRemote,
  useStudio,
  download,
} from './lib'
import {
  AgentTag,
  Busy,
  Button,
  Code,
  Downloads,
  Empty,
  Field,
  formatLabels,
  Header,
  IconButton,
  Kpi,
  Modal,
  NewButton,
  NoRuns,
  Notice,
  Panel,
  Pass,
  RunSelect,
  SearchBox,
  Segment,
  Select,
  Status,
} from './ui'
import { RunTable } from './Dashboard'
import { AnalysisPanel } from './AnalysisPanel'
import { Histogram, Radar, Scatter } from './charts'
import { Heatmap } from './Heatmap'
import { Stability } from './Stability'

function RunSummary({ stats }: { stats: Stats }) {
  const { t } = useStudio()
  return (
    <div className="kpis">
      <Kpi title={t('Trials', '试次')} value={count(stats.count)} icon={Layers3} color="violet" />
      <Kpi title={t('Pass rate', '通过率')} value={pct(stats.success)} icon={CircleCheck} color="teal">
        <small>
          {stats.passed} / {stats.count}
        </small>
      </Kpi>
      <Kpi
        title={t('Avg. duration', '平均耗时')}
        value={duration(stats.mean_ms)}
        icon={Clock3}
        color="blue"
      />
      <Kpi
        title={t('Estimated API cost', 'API 预估费用')}
        value={money(stats.cost_usd)}
        icon={Coins}
        color="amber"
      />
    </div>
  )
}

function AgentMetrics({ items }: { items: Record<string, Stats> }) {
  const { t } = useStudio()
  return (
    <Panel
      title={t('Agent metrics', '智能体指标')}
      note={t(
        'Token counts are totals. A dash means the data was unavailable.',
        'Token 为累计用量，横线表示数据不可用。',
      )}
    >
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              {[
                t('Agent', '智能体'),
                t('Pass rate', '通过率'),
                t('Mean', '平均耗时'),
                'P95',
                t('Input', '输入'),
                t('Output', '输出'),
                t('Cache read', '缓存读取'),
                t('Cache write', '缓存写入'),
                t('Cost', '费用'),
                t('Tools', '工具'),
                t('Errors', '错误'),
                t('Retries', '重试'),
                t('Stability', '稳定性'),
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Object.entries(items).map(([key, s]) => (
              <tr key={key}>
                <td>
                  <AgentTag name={key} />
                </td>
                <td>{pct(s.success)}</td>
                <td>{duration(s.mean_ms)}</td>
                <td>{duration(s.p95_ms)}</td>
                <td>{count(s.input_tokens)}</td>
                <td>{count(s.output_tokens)}</td>
                <td>{count(s.cached_tokens)}</td>
                <td>{count(s.cache_write_tokens)}</td>
                <td>{money(s.cost_usd)}</td>
                <td>{s.tool_calls}</td>
                <td>{s.errors}</td>
                <td>{s.retries}</td>
                <td>{pct(s.stability)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Panel>
  )
}

function TrialTable({ report }: { report: Report }) {
  const { t } = useStudio()
  const [query, search] = useState(''),
    [filter, setFilter] = useState('all'),
    [agent, setAgent] = useState(''),
    [limit, show] = useState(20)
  const visible = report.results.filter(
    (r) =>
      (!agent || agent === r.agent) &&
      (filter === 'all' || (filter === 'passed') === (r.status === 'passed')) &&
      (r.task_name + ' ' + r.task_id + ' ' + r.reason)
        .toLowerCase()
        .includes(query.toLowerCase().trim()),
  )
  return (
    <Panel
      title={t('Trial results', '执行结果')}
      actions={
        <span className="muted">
          {visible.length} / {report.completed}
        </span>
      }
    >
      <div className="toolbar">
        <SearchBox value={query} set={search} placeholder={t('Find a task…', '查找任务…')} />
        <Select
          value={agent}
          onChange={(e) => setAgent(e.target.value)}
          aria-label={t('Agent', '智能体')}
        >
          <option value="">{t('All agents', '所有智能体')}</option>
          {Object.keys(report.summary.agents).map((name) => (
            <option key={name} value={name}>
              {localName(name)}
            </option>
          ))}
        </Select>
        <Segment
          value={filter}
          set={setFilter}
          items={[
            ['all', t('All', '全部')],
            ['passed', t('Passed', '通过')],
            ['failed', t('Unsuccessful', '未通过')],
          ]}
          label={t('Trial status', '执行状态')}
        />
      </div>
      {visible.length ? (
        <>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  {[
                    t('Task', '任务'),
                    t('Agent', '智能体'),
                    t('Trial', '序号'),
                    t('Status', '状态'),
                    t('Score', '得分'),
                    t('Tools', '工具'),
                    t('Duration', '耗时'),
                    t('Cost', '费用'),
                    t('Trace', '轨迹'),
                  ].map((c) => (
                    <th key={c}>{c}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {visible.slice(0, limit).map((row) => (
                  <tr
                    className="click-row"
                    key={row.agent + row.task_id + row.trial}
                    onClick={() =>
                      navigate('traces', report.id, ...tracePath(row.agent, row.task_id, row.trial))
                    }
                  >
                    <td>
                      <button className="row-title">{row.task_name}</button>
                      <small>{row.reason || row.task_id + ' · v' + row.version}</small>
                    </td>
                    <td>
                      <AgentTag name={row.agent} />
                    </td>
                    <td>#{row.trial}</td>
                    <td>
                      <Status value={row.status} />
                    </td>
                    <td>{pct(row.score)}</td>
                    <td>{row.tool_calls}</td>
                    <td>{duration(row.elapsed_ms)}</td>
                    <td>{money(row.cost_usd)}</td>
                    <td>
                      <Workflow size={16} className="accent" />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {visible.length > limit && (
            <div className="more">
              <Button onClick={() => show(limit + 25)}>{t('Load more', '加载更多')}</Button>
            </div>
          )}
        </>
      ) : (
        <Empty title={t('No matching trials', '没有匹配的试次')} />
      )}
    </Panel>
  )
}

function CostExplorer({ items, minimum }: { items: Record<string, Stats>; minimum: number }) {
  const { t } = useStudio()
  const [floor, setFloor] = useState(String(Number((minimum * 100).toFixed(2))))
  const [limit, setLimit] = useState('')
  const points = Object.entries(items).map(([name, item]) => ({
    name: localName(name),
    quality: item.success,
    cost: item.mean_usd,
  }))
  const measured = points.filter((p) => p.quality != null && p.cost != null)
  const qualified = measured
    .filter((p) => p.quality! >= Number(floor) / 100 && (limit === '' || p.cost! <= Number(limit)))
    .sort((a, b) => a.cost! - b.cost! || b.quality! - a.quality!)
  const winner = qualified[0]
  const best = qualified.filter((v) => v.cost === winner?.cost && v.quality === winner?.quality)
  return (
    <div className="two-panels">
      <Scatter points={points} />
      <Panel
        title={t('Find a cost-effective agent', '筛选合适的智能体')}
        note={t('Applies to these tasks only', '仅适用于当前测试任务')}
      >
        <div className="explorer-body stack-form">
          <div className="form-grid">
            <Field label={t('Minimum pass rate (%)', '最低通过率 (%)')}>
              <input
                type="number"
                min="0"
                max="100"
                step="any"
                value={floor}
                onChange={(e) => setFloor(e.target.value)}
              />
            </Field>
            <Field label={t('Mean USD limit per trial', '每次平均费用上限 (美元)')}>
              <input
                type="number"
                min="0"
                step="any"
                placeholder={t('No limit', '不限')}
                value={limit}
                onChange={(e) => setLimit(e.target.value)}
              />
            </Field>
          </div>
          <div className="explorer-match" aria-live="polite">
            {Number(floor) < 0 || Number(floor) > 100 || Number(limit) < 0 ? (
              t('Check the limits above.', '请检查以上范围。')
            ) : winner ? (
              <>
                <small>
                  {t('Lowest mean cost, then highest pass rate', '平均成本最低，同价选通过率最高')}
                </small>
                <b>{best.map((x) => x.name).join(' · ')}</b>
                <span>
                  {money(winner.cost)} · {pct(winner.quality)} · {qualified.length}{' '}
                  {t('eligible', '个符合条件')}
                </span>
              </>
            ) : (
              t('No measured result meets these limits.', '没有符合条件的可用结果。')
            )}
          </div>
          <small>
            {points.length - measured.length}{' '}
            {t(
              'excluded for missing data. Infrastructure costs are outside this estimate.',
              '个因数据缺失排除。未计入基础设施成本。',
            )}
          </small>
        </div>
      </Panel>
    </div>
  )
}

function CopyTarget({ value, kind }: { value: string; kind: 'run' | 'event' }) {
  const { t, notify } = useStudio()
  const [manual, setManual] = useState(false)
  const label = kind === 'run' ? t('Copy run ID', '复制运行 ID') : t('Copy event link', '复制事件链接')
  const input = useRef<HTMLInputElement>(null)
  useEffect(() => {
    if (manual) {
      input.current?.focus()
      input.current?.select()
    }
  }, [manual])
  async function copy() {
    try {
      await navigator.clipboard.writeText(value)
      notify(
        kind === 'run'
          ? t('Run ID copied', '已复制运行 ID')
          : t('Event link copied. It opens in this Studio.', '已复制事件链接，可在当前工作台打开。'),
      )
    } catch {
      setManual(true)
      notify(t('Copy the selected text manually.', '请手动复制所选文本。'))
    }
  }
  return manual ? (
    <input
      className="copy-target"
      aria-label={label}
      readOnly
      ref={input}
      value={value}
      onBlur={() => setManual(false)}
      onKeyDown={(e) => {
        if (e.key === 'Escape') setManual(false)
      }}
    />
  ) : (
    <button
      type="button"
      className="link copy-target"
      aria-label={kind === 'run' ? label + ' ' + short(value) : label}
      title={label}
      onClick={copy}
    >
      {kind === 'run' ? (
        <>
          <code className="mono">{short(value)}</code>
          <Copy size={14} aria-hidden />
        </>
      ) : (
        <>
          <Link2 size={14} aria-hidden />
          {label}
        </>
      )}
    </button>
  )
}

function RunDetail({ id }: { id: string }) {
  const { t, runs, lang, newRun, refresh } = useStudio()
  const status = runs.find((r) => r.id === id)?.status
  const [missing, set] = useState(false)
  const { data: r, error } = useRemote<Report>(
    status || missing
      ? 'runs/' + encodeURIComponent(id) + '?lite=true&state=' + (status || 'saved')
      : null,
  )
  useEffect(() => {
    if (status) return
    const timer = setTimeout(() => {
      void refresh()
      set(true)
    }, 2000)
    return () => clearTimeout(timer)
  }, [status])
  if (!r) return <Busy error={error} />
  const plan = r.manifest.plan
  const min = plan.gate?.min_success ?? 0.9
  const low = Object.entries(r.summary.agents)
    .filter(([, s]) => s.success != null && s.success < min)
    .map(([name]) => localName(name))
  const issues = Object.entries(r.gates).filter(
    ([name, g]) => !g.passed && !low.includes(localName(name)),
  )
  return (
    <div className="stack">
      <Header
        back="runs"
        title={runLabel(r.label, t)}
        subtitle={
          <div className="inline wrap">
            <Status value={r.status} />
            <CopyTarget kind="run" value={r.id} /> · {stamp(r.created, lang, true)} · {plan.suite.name}
          </div>
        }
      >
        <Downloads run={r} />
        {r.status === 'completed' && (
          <Button icon={GitCompareArrows} onClick={() => navigate('compare', id)}>
            {t('Compare', '对比')}
          </Button>
        )}
        {r.status !== 'running' && (
          <Button
            kind="primary"
            icon={r.status === 'paused' ? Play : RefreshCw}
            onClick={() => newRun({ plan, resume: r.status === 'paused' ? r.id : undefined })}
          >
            {r.status === 'paused' ? t('Resume', '继续运行') : t('Run again', '重新执行')}
          </Button>
        )}
      </Header>
      {r.status === 'completed' && low.length > 0 && (
        <Notice error>
          {low.join(', ')} {t('below the per-agent pass threshold of ', '低于智能体通过率门槛 ')}
          {pct(min)}
        </Notice>
      )}
      {r.error && <Notice error>{r.error}</Notice>}
      {r.status === 'completed' &&
        issues.map(([name, g]) => (
          <Notice key={name} error>
            {localName(name)} · {t('Quality gate failed', '未通过质量门禁')} ·{' '}
            {[...g.failures, ...g.warnings].join(' / ')}
          </Notice>
        ))}
      {r.summary.held_usd > 0 && (
        <Notice error>
          {t('Unsettled reservation', '未结算的预留费用')} · {money(r.summary.held_usd)}
        </Notice>
      )}
      <RunSummary stats={r.summary} />
      <AgentMetrics items={r.summary.agents} />
      {r.status === 'completed' && Object.keys(r.summary.agents).length > 1 && (
        <CostExplorer items={r.summary.agents} minimum={min} />
      )}
      {r.results.length > 0 && (
        <div className="two-panels">
          <Histogram report={r} />
          <Heatmap report={r} />
        </div>
      )}
      {r.status === 'completed' && plan.repeats > 1 && <Stability key={r.id} report={r} />}
      <TrialTable report={r} />
      <details className="panel disclosure">
        <summary>
          {t('Configuration & environment', '配置与环境')}
          <ChevronDown size={16} />
        </summary>
        <Code
          value={{
            signature: r.signature,
            environment: r.manifest.environment,
            agents: plan.agents,
            judge: plan.judge,
            prices: r.manifest.pricing.price_cards,
            gate: plan.gate,
            decisions: r.gates,
          }}
          copy
        />
      </details>
    </div>
  )
}
export function RunView({ id }: { id?: string }) {
  const { t, runs, older } = useStudio()
  const [loading, load] = useState(false)
  if (id) return <RunDetail id={id} />
  return (
    <div className="stack">
      <Header
        title={t('Runs', '运行记录')}
        subtitle={t(
          'Inspect individual trials, measured usage and recorded outcomes.',
          '查看每次任务的执行、用量与结果。',
        )}
      >
        <NewButton />
      </Header>
      {runs.length ? <RunTable rows={runs} /> : <NoRuns />}
      {older && (
        <Button
          disabled={loading}
          onClick={async () => {
            load(true)
            try {
              await older()
            } finally {
              load(false)
            }
          }}
        >
          {t('Load earlier runs', '加载更早的运行记录')}
        </Button>
      )}
    </div>
  )
}

function promptTitle(k: string, t: Translate) {
  const types: Record<string, [string, string]> = {
    init: ['Environment initialized', '环境已初始化'],
    input: ['User input', '用户输入'],
    request: ['Agent request', '智能体请求'],
    output: ['Visible output', '可见输出'],
    usage: ['Usage reported', '用量记录'],
    tool_call: ['Tool call', '调用工具'],
    tool_result: ['Tool result', '工具返回'],
    file_change: ['File changed', '文件变化'],
    state_change: ['State changed', '状态变化'],
    checks: ['Objective checks', '客观断言'],
    judge: ['Model verdict', '模型裁判'],
    cleanup: ['Environment discarded', '环境已清理'],
    finish: ['Trial finished', '执行完成'],
    error: ['Execution error', '执行错误'],
    blocked: ['Policy block', '限制拦截'],
    retry: ['Retry', '重试'],
  }
  return types[k] ? t(...types[k]) : k
}
function Replay({
  run,
  trial,
  weights,
  sequence,
  failed,
}: {
  run: string
  trial: Trial
  weights?: Plan['weights']
  sequence?: number
  failed: boolean
}) {
  const { t } = useStudio()
  const dimensions = dimensionLabels(t)
  const passed = trial.checks.filter((c) => c.passed).length
  const [step, seek] = useState(() => {
    const chosen = trial.events.findIndex((e) => e.seq === sequence)
    if (chosen >= 0) return chosen
    return Math.max(
      0,
      trial.events.findIndex((e) => e.kind === 'checks' || e.kind === 'error' || e.kind === 'blocked'),
    )
  })
  const [playing, play] = useState(false)
  const active = useRef<HTMLButtonElement>(null)
  const event = trial.events[step],
    last = trial.events.length - 1
  const missing = sequence !== undefined && !trial.events.some((e) => e.seq === sequence)
  const path = tracePath(trial.agent, trial.task_id, trial.trial)
  const hash = event ? routeHash('traces', run, ...path, event.seq) : null
  useEffect(() => {
    if (!hash || playing || missing || !window.location.hash.startsWith('#/traces')) return
    window.history.replaceState(window.history.state, '', hash + (failed ? '/failures' : ''))
  }, [hash, failed, playing, missing])
  useEffect(() => {
    if (!playing) return
    if (step >= last) {
      play(false)
      return
    }
    const timer = setTimeout(() => seek(step + 1), 700)
    return () => clearTimeout(timer)
  }, [playing, step, last])
  useEffect(() => {
    if (playing) active.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  }, [step, playing])
  function jump(index: number) {
    play(false)
    seek(index)
  }
  if (!event || !hash) return <Empty title={t('No recorded events', '暂无执行事件')} />
  if (missing)
    return (
      <Empty
        title={t('Event not found in this trial', '此试次中没有对应的事件')}
        action={
          <Button onClick={() => navigate('traces', run, ...path)}>
            {t('Open recorded trial', '打开已记录的试次')}
          </Button>
        }
      />
    )
  return (
    <div className="stack tight">
      <Panel
        className="replay"
        title={trial.task_name}
        note={
          <span className="inline wrap">
            <AgentTag name={trial.agent} /> · {t('Trial', '试次')} {trial.trial} ·{' '}
            {duration(trial.elapsed_ms)} · {money(trial.cost_usd)}
          </span>
        }
        actions={<Status value={trial.status} />}
      >
        <div className="play-controls">
          <IconButton label={t('Restart replay', '重新回放')} icon={RotateCcw} onClick={() => jump(0)} />
          <IconButton
            label={t('Previous event', '前一个事件')}
            icon={SkipBack}
            onClick={() => jump(step - 1)}
            disabled={step === 0}
          />
          <Button
            kind="primary"
            icon={playing ? Pause : Play}
            onClick={() => {
              if (!playing) seek(0)
              play(!playing)
            }}
          >
            {playing ? t('Pause', '暂停') : t('Replay', '回放')}
          </Button>
          <IconButton
            label={t('Next event', '下一个事件')}
            icon={SkipForward}
            onClick={() => jump(step + 1)}
            disabled={step === last}
          />
          <input
            aria-label={t('Event position', '事件位置')}
            type="range"
            min={0}
            max={last}
            value={step}
            onChange={(e) => jump(Number(e.target.value))}
          />
          <span className="mono">
            {step + 1} / {last + 1}
          </span>
        </div>
        <div className="trace-grid">
          <div className="timeline">
            {trial.events.map((e, i) => (
              <button
                key={e.seq}
                className={'event ' + (step === i ? 'current ' : '') + e.kind}
                ref={step === i ? active : undefined}
                aria-pressed={step === i}
                onClick={() => jump(i)}
              >
                <i />
                <span>{promptTitle(e.kind, t)}</span>
                <small>{duration(e.ms)}</small>
              </button>
            ))}
          </div>
          <div className="event-detail">
            <div className="between">
              <h3>{promptTitle(event.kind, t)}</h3>
              <span className="mono muted">#{event.seq}</span>
            </div>
            <div className="event-meta between wrap">
              <p className="mono muted">
                {event.at} · {t('Attempt', '尝试')} {event.attempt}
              </p>
              <CopyTarget
                kind="event"
                value={window.location.origin + window.location.pathname + hash}
              />
            </div>
            <Code value={event.data} copy />
          </div>
        </div>
      </Panel>
      <Panel
        title={t('Objective checks', '客观断言')}
        actions={
          trial.checks.length > 0 && (
            <b className="check-count">
              {passed} / {trial.checks.length} {t('passed', '通过')}
            </b>
          )
        }
      >
        <div className="checks">
          {trial.reason && <Notice error>{trial.reason}</Notice>}
          {trial.checks.map((c, i) => (
            <div className="check-row" key={i}>
              <Status value={c.passed ? 'passed' : 'failed'} />
              <div>
                <b>{c.label}</b>
                <p>{c.detail}</p>
              </div>
              <small>
                {dimensions[c.dimension] ?? c.dimension} ·{' '}
                {c.required ? t('Required', '必需') : t('Optional', '可选')} · ×{c.weight}
              </small>
            </div>
          ))}
          {!trial.checks.length && (
            <p className="muted">{t('No assertions completed.', '未完成任何断言。')}</p>
          )}
        </div>
      </Panel>
      <Panel
        className="weighted-score"
        title={t('Weighted score', '加权得分')}
        actions={<b>{pct(trial.score)}</b>}
        note={t(
          'Unavailable dimensions are excluded. An error or a failed required check still fails the trial.',
          '按可用维度及其权重计算平均分。遇到执行错误或必需断言未通过，试次仍判为未通过。',
        )}
      >
        <dl className="score-dimensions">
          {Object.entries(dimensions).map(([key, label]) => {
            const value = trial.dimensions[key]
            return (
              <div key={key} className={value == null ? 'unavailable' : ''}>
                <dt>{label}</dt>
                <dd>
                  <b>{pct(value)}</b>
                  <small title={t('Weight', '权重')}>×{weights?.[key] ?? 1}</small>
                </dd>
                <div className="dimension-meter" aria-hidden="true">
                  <i style={{ width: (value ?? 0) * 100 + '%' }} />
                </div>
              </div>
            )
          })}
        </dl>
      </Panel>
      {trial.judge && (
        <Panel
          title={t('Subjective model verdict', '模型裁判意见')}
          note={t('Separate from objective pass/fail.', '不影响客观测试结果。')}
        >
          <div className="panel-body">
            <Code value={trial.judge} />
          </div>
        </Panel>
      )}
    </div>
  )
}

export function Traces({ parts }: { parts: string[] }) {
  const { t, finished } = useStudio()
  const [run = finished[0]?.id, agent, task, trial, sequence] = parts
  const { data: r, error } = useRemote<Report>(
    run ? 'runs/' + encodeURIComponent(run) + '?lite=true' : null,
  )
  const chosen =
    agent !== undefined
      ? r?.results.find(
          (row) => row.task_id === task && row.agent === agent && String(row.trial) === trial,
        )
      : r?.results.find((row) => row.status !== 'passed') || r?.results[0]
  const key = chosen ? tracePath(chosen.agent, chosen.task_id, chosen.trial).join('/') : ''
  const detail = useRemote<Trial>(key ? 'runs/' + run + '/trials/' + key : null)
  const [filter, onlyFailed] = useState(parts.length >= 5 && parts.at(-1) === 'failures')
  const failed = filter && chosen?.status !== 'passed'
  return (
    <div className="stack">
      <Header
        title={t('Traces', '执行轨迹')}
        subtitle={t(
          'Replay observable events without executing tools or making new model calls.',
          '回放已记录的公开事件，不重新执行工具或调用模型。',
        )}
      >
        {run && (
          <Button icon={ArrowUpRight} onClick={() => navigate('runs', run)}>
            {t('Open run', '打开运行')}
          </Button>
        )}
      </Header>
      {!run ? (
        <NoRuns />
      ) : !r ? (
        <Busy error={error} />
      ) : !chosen ? (
        <Empty
          title={
            agent !== undefined
              ? t('Trial not found in this run', '此运行中没有对应的试次')
              : t('No recorded trials', '暂无试次记录')
          }
          action={
            r.results.length > 0 && (
              <Button onClick={() => navigate('traces', run)}>
                {t('Browse recorded trials', '查看已有试次')}
              </Button>
            )
          }
        />
      ) : (
        <>
          <div className="panel toolbar trace-picker">
            <RunSelect
              runs={finished.some((item) => item.id === r.id) ? finished : [r, ...finished]}
              value={run}
              onChange={(id) => navigate('traces', id)}
            />
            <Select
              value={key}
              aria-label={t('Select trial', '选择试次')}
              onChange={(e) =>
                navigate('traces', run, ...e.target.value.split('/'), ...(failed ? ['failures'] : []))
              }
            >
              {r.results
                .filter((row) => !failed || row.status !== 'passed')
                .map((row) => {
                  const k = tracePath(row.agent, row.task_id, row.trial).join('/')
                  return (
                    <option key={k} value={k}>
                      {statusName(row.status, t)} · {row.task_name} / {localName(row.agent)} #{row.trial}
                    </option>
                  )
                })}
            </Select>
            <label className="checkline">
              <input
                type="checkbox"
                checked={failed}
                disabled={!r.summary.failed}
                onChange={(e) => {
                  if (e.target.checked && chosen.status === 'passed') {
                    const x = r.results.find((row) => row.status !== 'passed')
                    if (x) navigate('traces', run, ...tracePath(x.agent, x.task_id, x.trial), 'failures')
                  } else onlyFailed(e.target.checked)
                }}
              />
              {t('Failures only', '仅失败')}
            </label>
          </div>
          {detail.data ? (
            <Replay
              key={run + '/' + key}
              run={run}
              failed={failed}
              trial={detail.data}
              weights={r.manifest.plan.weights}
              sequence={sequence && sequence !== 'failures' ? Number(sequence) : undefined}
            />
          ) : (
            <Busy error={detail.error} />
          )}
        </>
      )}
    </div>
  )
}

function PromptEditor({ close, base }: { close: () => void; base?: Prompt }) {
  const { t, refresh, notify } = useStudio()
  const [name, setName] = useState(base?.name || ''),
    [version, tag] = useState(base ? '' : '1'),
    [text, edit] = useState(base?.data.text || ''),
    [error, set] = useState('')
  return (
    <Modal
      title={base ? t('New prompt revision', '新增提示词版本') : t('Save a prompt', '保存提示词')}
      onClose={close}
    >
      <form
        className="modal-form"
        onSubmit={async (e) => {
          e.preventDefault()
          try {
            await request('prompts', { name, version, text })
            await refresh()
            close()
            notify(t('Prompt saved', '提示词已保存'))
          } catch (e) {
            set((e as Error).message)
          }
        }}
      >
        <div className="modal-body stack-form">
          <div className="form-grid">
            <Field label={t('Prompt ID', '提示词 ID')}>
              <input
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="response-style"
              />
            </Field>
            <Field label={t('Version', '版本')}>
              <input required value={version} onChange={(e) => tag(e.target.value)} placeholder="v2" />
            </Field>
          </div>
          <Field
            label={t('Instructions', '指令')}
            hint={t(
              'Create a new version for every revision. Do not include secrets.',
              '每次修改请更改版本号。请勿填写密钥。',
            )}
          >
            <textarea
              required
              rows={7}
              maxLength={16000}
              value={text}
              onChange={(e) => edit(e.target.value)}
              placeholder="Normalize case"
            />
          </Field>
          {error && <Notice error>{error}</Notice>}
        </div>
        <div className="modal-bottom">
          <Button onClick={close}>{t('Cancel', '取消')}</Button>
          <Button type="submit" icon={Save} kind="primary">
            {t('Save version', '保存版本')}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

export function Experiments() {
  const { t, finished, prompts, agents, newRun, lang } = useStudio()
  const [editor, edit] = useState<Prompt | null | undefined>(undefined)
  const [a, base] = useState('0'),
    [b, candidate] = useState('1')
  const [suite, select] = useState('core?version=1')
  const { data: pack } = useRemote<Plan['suite']>('suites/' + suite)
  const { prefs, packs } = useStudio()
  const [agent, pick] = useState('reference@1')
  const available = [...agents.local, ...agents.saved]
  const pair = [
    { name: 'case', version: '1', data: { text: 'Preserve case' } },
    { name: 'case', version: '2', data: { text: 'Normalize case' } },
    ...prompts,
  ]
  const [v1, v2] = [pair[Number(a)], pair[Number(b)]]
  function launch() {
    const selected = available.find((x) => agentKey(x) === agent)!
    if (!pack || !selected) return
    const variants = [v1, v2].map((p, i) => ({
      ...selected,
      name: i ? 'candidate' : 'baseline',
      prompt: p.data.text,
      prompt_version: p.version,
    }))
    newRun({
      plan: {
        label: v1.name + ' ' + v1.version + ' → ' + v2.name + ' ' + v2.version,
        suite: pack,
        agents: variants,
        repeats: prefs.repeats,
        concurrency: prefs.concurrency,
        retries: prefs.retries,
        run_usd: prefs.run_usd,
        daily_usd: prefs.daily_usd,
        gate: { min_success: prefs.threshold / 100, max_cost_growth: prefs.costGrowth / 100 },
      },
    })
  }
  const matrices = finished.filter((r) => Object.keys(r.summary.agents).length > 1)
  return (
    <div className="stack">
      <Header
        title={t('Experiments', '实验')}
        subtitle={t(
          'Test prompt revisions on the same agent and suite.',
          '在同一智能体和套件上测试不同提示词版本。',
        )}
      >
        <Button icon={Save} onClick={() => edit(null)}>
          {t('New prompt', '新增提示词')}
        </Button>
        <NewButton />
      </Header>
      <Panel
        title={t('Prompt regression', '提示词回归')}
        actions={<span className="chip">A / B</span>}
        note={t(
          'Compare two versions using identical settings.',
          '在其他设置一致的情况下对比两个版本。',
        )}
      >
        <div className="panel-body stack-form">
          <div className="form-grid">
            <Field label={t('Agent', '智能体')}>
              <Select value={agent} onChange={(e) => pick(e.target.value)}>
                {available.map((x) => (
                  <option key={agentKey(x)} value={agentKey(x)}>
                    {localName(x.name)} · {x.revision}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label={t('Test suite', '测试套件')}>
              <Select value={suite} onChange={(e) => select(e.target.value)}>
                {packs.map((p) => (
                  <option key={p.id + p.version} value={p.id + '?version=' + p.version}>
                    {p.name} · {p.version}
                  </option>
                ))}
              </Select>
            </Field>
          </div>
          <div className="form-grid">
            {[a, b].map((val, i) => (
              <div className="variant" key={i}>
                <Field
                  label={i ? t('B · Candidate', 'B · 候选版本') : t('A · Baseline', 'A · 基线版本')}
                >
                  <Select value={val} onChange={(e) => (i ? candidate : base)(e.target.value)}>
                    {pair.map((p, j) => (
                      <option value={j} key={j}>
                        {p.name} · v{p.version} {j < 2 ? t('(example)', '（示例）') : ''}
                      </option>
                    ))}
                  </Select>
                </Field>
                <Code value={pair[Number(val)]?.data.text} />
              </div>
            ))}
          </div>
          <div className="between wrap">
            <span className="muted">
              {t(
                'Local examples respond to “Preserve case” and “Normalize case”.',
                '本地示例会响应 Preserve case 和 Normalize case 指令。',
              )}
            </span>
            <Button kind="primary" icon={FlaskConical} disabled={a === b || !pack} onClick={launch}>
              {t('Test revisions', '测试版本')}
            </Button>
          </div>
        </div>
      </Panel>
      {prompts.length > 0 && (
        <Panel title={t('Saved prompts', '保存的提示词')}>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>{t('Version', '版本')}</th>
                  <th>{t('Content', '内容')}</th>
                  <th>{t('Saved', '保存时间')}</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {prompts.map((p) => (
                  <tr key={p.data.hash + p.name + p.version}>
                    <td>{p.name}</td>
                    <td>{p.version}</td>
                    <td className="clip">{p.data.text}</td>
                    <td>{stamp(p.created, lang)}</td>
                    <td>
                      <button className="link" onClick={() => edit(p)}>
                        {t('Revise', '修订')}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      )}
      <Panel title={t('Comparison runs', '对比实验')}>
        <div className="list-rows">
          {matrices.length ? (
            matrices.map((r) => (
              <button key={r.id} onClick={() => navigate('compare', r.id)}>
                <span className="run-icon violet">
                  <GitCompareArrows size={16} />
                </span>
                <span>
                  <b>{runLabel(r.label, t)}</b>
                  <small>
                    {Object.keys(r.summary.agents).join(' / ')} · {r.completed} {t('trials', '次执行')}
                  </small>
                </span>
                <span className="right muted">{stamp(r.created, lang)}</span>
                <ChevronRight size={16} />
              </button>
            ))
          ) : (
            <Empty title={t('No paired runs yet', '暂无对比实验')} />
          )}
        </div>
      </Panel>
      {editor !== undefined && <PromptEditor base={editor || undefined} close={() => edit(undefined)} />}
    </div>
  )
}

function EvidenceSide({
  label,
  run,
  agent,
  task,
  trial,
  pointer,
}: {
  label: string
  run: string
  agent: string
  task: string
  trial: number
  pointer: EventPointer | null
}) {
  const { t } = useStudio()
  const path = tracePath(agent, task, trial)
  const { data, error } = useRemote<Trial>('runs/' + run + '/trials/' + path.join('/'))
  const event = pointer && data?.events.find((e) => e.seq === pointer.seq && e.kind === pointer.kind)
  return (
    <section>
      <h3>
        {label} · {localName(agent)} #{trial}
      </h3>
      {!data ? (
        <Busy error={error} />
      ) : (
        <>
          <div className="between">
            <b>
              {event
                ? promptTitle(event.kind, t) + ' #' + event.seq
                : t('End of recorded actions', '记录的行为已结束')}
            </b>
            <Status value={data.status} />
          </div>
          {event && <Code value={event.data} copy />}
          <Button
            icon={Workflow}
            onClick={() => navigate('traces', run, ...path, ...(event ? [event.seq] : []))}
          >
            {label === 'A'
              ? t('Open baseline trace', '查看基线轨迹')
              : t('Open candidate trace', '查看候选轨迹')}
          </Button>
        </>
      )}
    </section>
  )
}

export function Compare({ parts }: { parts: string[] }) {
  const { t, finished, prefs } = useStudio()
  // A link from another database must never silently compare a different run.
  const initial =
    parts[0] ||
    finished.find((r) => Object.keys(r.summary.agents).length > 1)?.id ||
    finished[0]?.id ||
    ''
  const [left, setLeft] = useState(initial),
    [right, setRight] = useState(parts[2] || initial)
  const [base, pickBase] = useState(parts[1] || ''),
    [candidate, pickCandidate] = useState(parts[3] || ''),
    [filter, set] = useState(['down', 'up'].includes(parts[4]) ? parts[4] : 'all')
  const [inspect, open] = useState<Loss | null>(null)
  const a = finished.find((r) => r.id === left),
    b = finished.find((r) => r.id === right)
  const lhs = Object.keys(a?.summary.agents || {}),
    rhs = Object.keys(b?.summary.agents || {})
  const before = base || lhs[0],
    after = candidate || rhs[left === right && rhs.length > 1 ? 1 : 0]
  const selection = {
    before: left,
    after: right,
    base: before,
    candidate: after,
    gate: { min_success: prefs.threshold / 100, max_cost_growth: prefs.costGrowth / 100 },
  }
  const activePair = lhs.includes(before) && rhs.includes(after)
  const { data: diff, error } = useRemote<Diff>(activePair ? 'compare' : null, selection)
  const f =
    diff?.tasks
      .filter((x) => filter === 'all' || (filter === 'down' ? x.delta < 0 : x.delta > 0))
      .sort((x, y) => x.delta - y.delta) || []
  useEffect(() => {
    if (!activePair || !window.location.hash.startsWith('#/compare')) return
    window.history.replaceState(
      window.history.state,
      '',
      routeHash('compare', left, before, right, after, filter),
    )
  }, [activePair, left, before, right, after, filter])
  const sa = a?.summary.agents[before],
    sb = b?.summary.agents[after]
  function selector(i: number) {
    const opts = i ? rhs : lhs
    return (
      <div className="compare-pick">
        <h3>
          <i className={'dot ' + (i ? 'good' : 'main')} />
          {i ? t('Candidate', '候选版本') : t('Baseline', '基线版本')}
        </h3>
        <RunSelect
          label={i ? t('Candidate run', '候选运行') : t('Baseline run', '基线运行')}
          runs={finished}
          value={i ? right : left}
          onChange={(id) => {
            if (i) {
              setRight(id)
              pickCandidate('')
            } else {
              setLeft(id)
              pickBase('')
            }
          }}
        />
        <Select
          aria-label={i ? t('Candidate agent', '候选智能体') : t('Baseline agent', '基线智能体')}
          value={i ? after : before}
          onChange={(e) => (i ? pickCandidate : pickBase)(e.target.value)}
        >
          {opts.map((name) => (
            <option value={name} key={name}>
              {localName(name)}
            </option>
          ))}
        </Select>
      </div>
    )
  }
  return (
    <div className="stack">
      <Header
        title={t('Compare', '对比分析')}
        subtitle={t(
          'Measure changes on identical task versions. Each matched task has equal weight.',
          '仅对比内容一致的任务版本，匹配任务等权计入。',
        )}
      >
        <NewButton />
      </Header>
      {!activePair || !sa || !sb ? (
        parts.length ? (
          <Empty
            title={t('Comparison unavailable', '对比不可用')}
            body={t(
              'A linked run or agent is missing from the loaded results. Open Runs to load older results or choose a new comparison.',
              '当前加载的结果中没有链接指定的运行或智能体。请在运行记录中加载历史结果，或重新选择对比项。',
            )}
            action={<Button onClick={() => navigate('runs')}>{t('Open runs', '查看运行记录')}</Button>}
          />
        ) : (
          <NoRuns />
        )
      ) : (
        <>
          <div className="panel compare-picks">
            {selector(0)}
            <ArrowRight className="compare-arrow" size={20} />
            {selector(1)}
          </div>
          {!diff ? (
            <Busy error={error} />
          ) : (
            <>
              <div className="kpis">
                <Kpi
                  color="violet"
                  title={t('Matched tasks', '匹配任务')}
                  value={diff.matched}
                  icon={ListChecks}
                />
                <Kpi
                  color={(diff.success.delta ?? 0) < 0 ? 'rose' : 'teal'}
                  title={t('Pass rate change', '通过率变化')}
                  value={delta(diff.success.delta)}
                  icon={CircleCheck}
                />
                <Kpi
                  color="blue"
                  title={t('Mean time change', '平均耗时变化')}
                  value={
                    (diff.time_ms.delta != null && diff.time_ms.delta > 0 ? '+' : '') +
                    duration(diff.time_ms.delta)
                  }
                  icon={Clock3}
                />
                <Kpi
                  color="amber"
                  title={t('Mean cost change', '平均费用变化')}
                  value={
                    (diff.cost_usd.delta != null && diff.cost_usd.delta > 0 ? '+' : '') +
                    money(diff.cost_usd.delta)
                  }
                  icon={Coins}
                />
              </div>
              <div className={'gate-band ' + (diff.gate.passed ? 'pass' : 'fail')}>
                {diff.gate.passed ? <CircleCheck size={18} /> : <AlertTriangle size={18} />}
                <b>
                  {diff.gate.passed
                    ? t('Quality gate passed', '通过质量门禁')
                    : t('Quality gate failed', '未通过质量门禁')}
                </b>
                <span>
                  {diff.regressions.length} {t('regressed', '项退化')} · {diff.improvements.length}{' '}
                  {t('improved', '项提升')} ·{' '}
                  {diff.changed.length + diff.removed.length + diff.added.length}{' '}
                  {t('unmatched', '项未匹配')}
                </span>
                {!![...diff.gate.warnings, ...diff.gate.failures].length && (
                  <details>
                    <summary>{t('Details', '详情')}</summary>
                    <p>{[...diff.gate.failures, ...diff.gate.warnings].join(' / ')}</p>
                  </details>
                )}
              </div>
              <AnalysisPanel selection={selection} />
              {inspect && (
                <Modal
                  wide
                  title={t('First visible difference', '首个可见差异')}
                  onClose={() => open(null)}
                >
                  <div className="modal-body difference-body">
                    <h3>{diff.tasks.find((task) => task.task_id === inspect.task_id)?.name}</h3>
                    <p>
                      {inspect.difference
                        ? t(
                            'Action ' +
                              inspect.difference.position +
                              ' differs between the first baseline pass and first candidate failure. Clocks and token counts are excluded. This observation alone cannot establish a cause.',
                            '基线首次通过与候选首次失败的第 ' +
                              inspect.difference.position +
                              ' 个行为存在差异。已排除时间和用量信息，仅凭这一差异无法确定原因。',
                          )
                        : t(
                            'No difference in recorded actions. Inspect both full traces for context.',
                            '记录的行为相同。请查看完整轨迹了解上下文。',
                          )}
                    </p>
                    <div className="difference-grid">
                      <EvidenceSide
                        label="A"
                        run={left}
                        agent={before}
                        task={inspect.task_id}
                        trial={inspect.baseline_trial}
                        pointer={inspect.difference?.baseline ?? null}
                      />
                      <EvidenceSide
                        label="B"
                        run={right}
                        agent={after}
                        task={inspect.task_id}
                        trial={inspect.trial}
                        pointer={inspect.difference?.candidate ?? null}
                      />
                    </div>
                  </div>
                </Modal>
              )}
              {!!diff.configuration.length && (
                <details className="config-diff">
                  <summary>
                    {t('Configuration changes', '配置变化')} · {diff.configuration.length}
                  </summary>
                  <p>
                    {t(
                      'Observed differences between runs. A change alone cannot explain a regression.',
                      '以下为两次运行间的配置差异。仅凭变化无法判断退化原因。',
                    )}
                  </p>
                  {diff.configuration.map((change) => (
                    <div key={change.field}>
                      <b>{change.field}</b>
                      <code>{change.before ?? '—'}</code>
                      <span>→</span>
                      <code>{change.after ?? '—'}</code>
                    </div>
                  ))}
                </details>
              )}
              <div className="legend-bar">
                {[
                  { name: before, id: left },
                  { name: after, id: right },
                ].map(({ name, id }, i) => (
                  <a key={i} href={routeHash('runs', id)}>
                    <i className={'dot ' + (i ? 'good' : 'main')} />
                    {i ? 'B' : 'A'} · {localName(name)} · <code>{short(id)}</code>
                    <ArrowUpRight size={14} aria-hidden />
                  </a>
                ))}
                <small>{t('Full runs include unmatched tasks', '完整运行包含未匹配任务')}</small>
              </div>
              <div className="two-panels">
                <Radar a={sa} b={sb} />
                <Scatter
                  matched={{
                    count: diff.matched,
                    points: [
                      {
                        name: 'A · ' + localName(before),
                        quality: diff.success.before,
                        cost: diff.cost_usd.before,
                      },
                      {
                        name: 'B · ' + localName(after),
                        quality: diff.success.after,
                        cost: diff.cost_usd.after,
                      },
                    ],
                  }}
                  points={[
                    { name: 'A · ' + localName(before), quality: sa.success, cost: sa.mean_usd },
                    { name: 'B · ' + localName(after), quality: sb.success, cost: sb.mean_usd },
                  ]}
                />
              </div>
              <Panel
                title={t('Regression detector', '回归检测')}
                actions={
                  <Segment
                    items={[
                      ['all', t('All', '全部')],
                      ['down', t('Regressions', '退化')],
                      ['up', t('Improvements', '提升')],
                    ]}
                    label={t('Filter changes', '筛选变化')}
                    value={filter}
                    set={set}
                  />
                }
              >
                {f.length ? (
                  <div className="table-scroll">
                    <table>
                      <thead>
                        <tr>
                          {[
                            t('Task', '任务'),
                            'A',
                            'B',
                            t('Δ Pass', '通过率差'),
                            t('Time A → B', '耗时 A → B'),
                            t('Cost A → B', '费用 A → B'),
                            t('Trace', '轨迹'),
                          ].map((c) => (
                            <th key={c}>{c}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {f.map((row) => (
                          <tr key={row.task_id}>
                            <td>
                              <b>{row.name}</b>
                              <small>{row.reasons.join(' · ') || row.task_id}</small>
                            </td>
                            <td>{pct(row.before)}</td>
                            <td>{pct(row.after)}</td>
                            <td>
                              <b
                                className={
                                  row.delta < 0 ? 'negative' : row.delta > 0 ? 'positive' : 'muted'
                                }
                              >
                                {delta(row.delta)}
                              </b>
                            </td>
                            <td>
                              {duration(row.old_ms)} → {duration(row.new_ms)}
                            </td>
                            <td>
                              {money(row.old_usd)} → {money(row.new_usd)}
                            </td>
                            <td>
                              <div className="evidence-links">
                                {row.delta < 0 && (
                                  <IconButton
                                    label={t('First difference', '首个差异') + ' ' + row.name}
                                    icon={GitCompareArrows}
                                    onClick={() =>
                                      open(
                                        diff.losses?.find((loss) => loss.task_id === row.task_id) ??
                                          null,
                                      )
                                    }
                                  />
                                )}
                                <IconButton
                                  label={t('Trace', '轨迹') + ' ' + row.name}
                                  icon={Workflow}
                                  onClick={() =>
                                    navigate('traces', right, after, row.task_id, row.trace_trial)
                                  }
                                />
                              </div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <Empty title={t('No matching changes', '没有匹配的变更')} />
                )}
              </Panel>
              {!!(diff.removed.length || diff.added.length || diff.changed.length) && (
                <Panel title={t('Excluded from paired comparison', '未计入配对比较')}>
                  <div className="panel-body">
                    <Code value={{ added: diff.added, removed: diff.removed, changed: diff.changed }} />
                  </div>
                </Panel>
              )}
            </>
          )}
        </>
      )}
    </div>
  )
}
export function Reports() {
  const { t, lang, health, finished } = useStudio()
  const [query, set] = useState(''),
    [format, choose] = useState('html')
  const rows = finished.filter((r) =>
    (runLabel(r.label, t) + r.label + r.id).toLowerCase().includes(query.toLowerCase().trim()),
  )
  return (
    <div className="stack">
      <Header
        title={t('Reports', '报告')}
        subtitle={t(
          'Export saved evidence without running the agent again.',
          '导出已保存的评估数据，无需重新执行。',
        )}
      >
        <Select
          icon={FileDown}
          aria-label={t('Report format', '报告格式')}
          value={format}
          onChange={(e) => choose(e.target.value)}
        >
          {health.formats.map((k) => (
            <option value={k} key={k}>
              {formatLabels[k]}
            </option>
          ))}
        </Select>
      </Header>
      {finished.length ? (
        <Panel
          title={t('Completed runs', '已完成运行')}
          actions={<SearchBox value={query} set={set} placeholder={t('Find a report…', '搜索报告…')} />}
        >
          {rows.length ? (
            <div className="list-rows">
              {rows.map((r) => (
                <div className="report-row" key={r.id}>
                  <span className="run-icon violet">
                    <FileText size={18} />
                  </span>
                  <button className="row-title" onClick={() => navigate('runs', r.id)}>
                    <span>
                      {runLabel(r.label, t)}
                      <small>
                        {short(r.id)} · {stamp(r.created, lang, true)}
                      </small>
                    </span>
                  </button>
                  <div className="right">
                    <Pass value={r.summary.success} />
                  </div>
                  <span className="subtle">
                    {r.total} {t('trials', '次执行')}
                  </span>
                  <a className="button secondary" href={download(r.id, format)} download>
                    <FileDown size={15} />
                    {formatLabels[format]}
                  </a>
                </div>
              ))}
            </div>
          ) : (
            <Empty title={t('No reports found', '未找到报告')} />
          )}
        </Panel>
      ) : (
        <NoRuns />
      )}
      <Notice>
        {t(
          'JSON contains the complete event archive. GitHub Summary prioritizes failed trials. Review all exported inputs before sharing.',
          'JSON 包含完整事件。GitHub 摘要优先显示失败试次。共享前请检查导出内容。',
        )}
      </Notice>
    </div>
  )
}
