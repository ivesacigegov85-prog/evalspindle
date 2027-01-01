import { useState } from 'react'
import { ArrowUpRight, Download } from 'lucide-react'
import { localName, navigate, pct, statusName, tracePath, useRemote, useStudio } from './lib'
import { Button, Notice, Panel, Select } from './ui'
import type { Report } from './types'
import './stability.css'

type Group = {
  agent: string
  task_id: string
  trials: number
  passed: number
  statuses: Record<string, number>
  verdict: 'flaky' | 'never_passed' | 'always_passed' | 'insufficient'
  outcomes: number
  agreement: number | null
  first_pass: number | null
  first_non_pass: number | null
  first_different: number | null
}
type Diagnosis = {
  run_id: string
  flaky: number
  never_passed: number
  always_passed: number
  groups: Group[]
}

function save(data: Diagnosis) {
  const file = new Blob([JSON.stringify(data, null, 2) + '\n'], { type: 'application/json' })
  const url = URL.createObjectURL(file)
  const link = document.createElement('a')
  link.href = url
  link.download = 'stability-' + data.run_id + '.json'
  document.body.append(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(url), 30000)
}

export function Stability({ report }: { report: Report }) {
  const { t } = useStudio()
  const [filter, setFilter] = useState('all')
  const [agent, setAgent] = useState('')
  const [limit, setLimit] = useState(6)
  const { data, error } = useRemote<Diagnosis>('runs/' + encodeURIComponent(report.id) + '/stability')
  if (error)
    return (
      <Notice error>
        {t('Repeatability unavailable', '暂无法诊断重复运行')} · {error}
      </Notice>
    )
  if (!data)
    return (
      <p role="status" className="muted">
        {t('Checking repeats…', '正在检查重复运行…')}
      </p>
    )
  const labels = {
    flaky: t('Mixed verdicts', '时过时错'),
    never_passed: t('Never passed', '从未通过'),
    always_passed: t('Always passed', '全部通过'),
    insufficient: t('Single observation', '单次记录'),
  }
  const subset = data.groups.filter((g) => !agent || g.agent === agent)
  const counts = {
    flaky: 0,
    never_passed: 0,
    always_passed: 0,
    insufficient: 0,
  }
  for (const g of subset) counts[g.verdict]++
  const filtered = subset.filter(
    (g) => filter === 'all' || (filter === 'changed' ? g.outcomes > 1 : g.verdict === filter),
  )
  const options = ['flaky', 'never_passed', 'always_passed'] as const
  const names = new Map(report.manifest.plan.suite.tasks.map((task) => [task.id, task.name]))
  const open = (group: Group, trial: number) =>
    navigate('traces', report.id, ...tracePath(group.agent, group.task_id, trial))
  return (
    <Panel
      className="repeat-panel"
      title={t('Repeatability', '重复运行诊断')}
      note={t(
        'Agreement measures the most common outcome. A consistent error can reach 100%.',
        '一致率表示最常见结果的占比。每次都犯同样的错也可达到 100%。',
      )}
      actions={
        <Button icon={Download} onClick={() => save(data)}>
          {t('All repeats · JSON', '完整诊断 · JSON')}
        </Button>
      }
    >
      <div className="repeat-controls">
        <div className="repeat-filters" role="group" aria-label={t('Repeat verdict', '重复运行结论')}>
          {(['all', ...options, 'changed'] as const).map((key) => (
            <button
              key={key}
              type="button"
              aria-pressed={key === filter}
              onClick={() => {
                setFilter(key)
                setLimit(6)
              }}
            >
              {key === 'all'
                ? t('All pairs', '全部组合')
                : key === 'changed'
                  ? t('Outcome changed', '结果有变化')
                  : labels[key]}
              <strong>
                {key === 'all'
                  ? subset.length
                  : key === 'changed'
                    ? subset.filter((g) => g.outcomes > 1).length
                    : counts[key]}
              </strong>
            </button>
          ))}
        </div>
        {Object.keys(report.summary.agents).length > 1 && (
          <Select
            aria-label={t('Agent for repeatability', '诊断智能体')}
            value={agent}
            onChange={(e) => {
              setAgent(e.target.value)
              setLimit(6)
            }}
          >
            <option value="">{t('All agents', '所有智能体')}</option>
            {Object.keys(report.summary.agents).map((a) => (
              <option key={a} value={a}>
                {localName(a)}
              </option>
            ))}
          </Select>
        )}
      </div>
      {filtered.length === 0 && (
        <p className="repeat-empty muted" role="status">
          {t('No pairs match this filter.', '没有符合该筛选条件的组合。')}
        </p>
      )}
      <ul className="repeat-rows">
        {filtered.slice(0, limit).map((g) => {
          const label = names.get(g.task_id) || g.task_id
          const details = Object.entries(g.statuses)
            .map(([k, n]) => statusName(k, t) + ' ' + n)
            .join(' · ')
          const selected = new Map<number, string>()
          if (g.first_pass != null) selected.set(g.first_pass, t('Pass', '通过'))
          if (g.first_non_pass != null) selected.set(g.first_non_pass, t('Non-pass', '未通过'))
          if (g.first_different != null && !selected.has(g.first_different))
            selected.set(g.first_different, t('Changed', '变化'))
          return (
            <li key={g.agent + '/' + g.task_id}>
              <div className="repeat-task">
                <strong>{label}</strong>
                <small>
                  {localName(g.agent)} · {g.task_id}
                </small>
              </div>
              <div className="repeat-verdict">
                <strong className={'repeat-' + g.verdict}>{labels[g.verdict]}</strong>
                <small>{details}</small>
              </div>
              <div className="repeat-rate">
                <strong>{pct(g.agreement)}</strong>
                <small>{t('Agreement', '一致率')}</small>
              </div>
              <div className="repeat-links">
                {[...selected]
                  .sort(([a], [b]) => a - b)
                  .map(([trial, kind]) => (
                    <button
                      type="button"
                      key={trial}
                      aria-label={[
                        kind + ' #' + trial,
                        label,
                        g.task_id,
                        localName(g.agent),
                        t('Open repeat', '查看试次'),
                      ].join(' · ')}
                      onClick={() => open(g, trial)}
                    >
                      {kind} #{trial}
                      <ArrowUpRight size={14} aria-hidden />
                    </button>
                  ))}
              </div>
            </li>
          )
        })}
      </ul>
      {filtered.length > limit && (
        <div className="repeat-foot">
          <Button onClick={() => setLimit((n) => n + 12)}>
            {t('More pairs', '查看更多组合')} · {limit} / {filtered.length}
          </Button>
        </div>
      )}
    </Panel>
  )
}
