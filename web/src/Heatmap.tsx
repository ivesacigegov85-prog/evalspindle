import { useId, useMemo, useRef, useState } from 'react'
import { SkipForward, Workflow } from 'lucide-react'
import { localName, navigate, pct, statusName, tracePath, useStudio } from './lib'
import { Button, Panel, Select, Status } from './ui'
import type { Report, Translate, Trial } from './types'

// Use the plan for row/column order. A paused run can have unrecorded cells,
// and results can arrive in a different order when workers run concurrently.
function matrix({ results, manifest: { plan } }: Report) {
  const byCell = new Map<string, Trial[]>()
  for (const trial of results) {
    const key = trial.agent + ':' + trial.task_id
    if (!byCell.has(key)) byCell.set(key, [])
    byCell.get(key)!.push(trial)
  }
  return plan.agents.map(({ name }) =>
    plan.suite.tasks.map(({ id, name: task }) => {
      const trials = byCell.get(name + ':' + id) ?? []
      trials.sort((a, b) => a.trial - b.trial)
      const passed = trials.filter((x) => x.status === 'passed').length
      return {
        agent: name,
        id,
        task,
        trials,
        passed,
        rate: trials.length ? passed / trials.length : null,
      }
    }),
  )
}

type Cell = ReturnType<typeof matrix>[number][number]

function trialCount({ passed, trials }: Cell, t: Translate) {
  if (!trials.length) return t('No recorded trials', '暂无试次记录')
  return t(`${passed}/${trials.length} passed`, `通过 ${passed}/${trials.length} 次`)
}

function cellPercent(rate: Cell['rate']) {
  if (rate === null) return '—'
  if (rate > 0 && rate < 0.01) return '<1'
  if (rate < 1 && rate > 0.99) return '>99'
  return Math.round(rate * 100)
}

function TrialPicker({ cell, run }: { cell: Cell; run: string }) {
  const { t } = useStudio()
  const { trials, agent, id } = cell
  const [pick, set] = useState<number>()
  const selected =
    trials.find((x) => x.trial === pick) ?? trials.find((x) => x.status !== 'passed') ?? trials[0]
  if (!selected) return null
  return (
    <div className="heat-actions">
      {trials.length === 1 ? (
        <Status value={selected.status} />
      ) : (
        <Select
          aria-label={t('Recorded trial', '已记录的试次')}
          value={selected.trial}
          onChange={(e) => set(Number(e.target.value))}
        >
          {trials.map((x) => (
            <option key={x.trial} value={x.trial}>
              #{x.trial} · {statusName(x.status, t)}
            </option>
          ))}
        </Select>
      )}
      <Button
        icon={Workflow}
        onClick={() => navigate('traces', run, ...tracePath(agent, id, selected.trial))}
      >
        {t('Open trace', '打开轨迹')}
      </Button>
    </div>
  )
}

export function Heatmap({ report }: { report: Report }) {
  const { t } = useStudio()
  const rows = useMemo(() => matrix(report), [report])
  const cells = useMemo(() => rows.flat(), [rows])
  const [index, set] = useState(0)
  const buttons = useRef<(HTMLButtonElement | null)[]>([])
  const help = useId(),
    details = useId()
  const current = cells[index]
  if (!current) return null
  const size = rows[0].length
  const missed = (c: Cell) => c.passed < c.trials.length
  const first = cells.findIndex(missed)
  function move(next: number) {
    const target = (next + cells.length) % cells.length
    buttons.current[target]?.focus()
  }
  return (
    <Panel
      className="task-map"
      title={t('Task pass rates', '任务通过率热力图')}
      note={
        rows.length > 1
          ? t(
              `${rows.length} agents · select a task to inspect trials.`,
              `${rows.length} 个智能体 · 选择任务查看执行结果。`,
            )
          : t('Select a task to inspect its trials.', '选择任务，查看各次执行结果。')
      }
      actions={
        first >= 0 && (
          <button
            type="button"
            className="link next-issue"
            onClick={() => {
              const next = cells.findIndex((c, i) => i > index && missed(c))
              move(next < 0 ? first : next)
            }}
          >
            {t('Next issue', '下一处异常')} <SkipForward size={14} aria-hidden />
          </button>
        )
      }
    >
      <div
        className="heat-wrap"
        role="toolbar"
        aria-label={t('Task pass rates', '任务通过率热力图')}
        aria-describedby={help}
        onKeyDown={(e) => {
          const target: Record<string, number> = {
            ArrowLeft: index - 1,
            ArrowRight: index + 1,
            ArrowUp: index - size,
            ArrowDown: index + size,
            Home: index - (index % size),
            End: index - (index % size) + size - 1,
          }
          if (!Object.hasOwn(target, e.key) || e.altKey || e.ctrlKey || e.metaKey) return
          e.preventDefault()
          move(target[e.key])
        }}
      >
        {rows.map((row, j) => (
          <div className="heat-row" key={row[0].agent}>
            <b>{localName(row[0].agent)}</b>
            <div className="heat-grid">
              {row.map((cell, i) => {
                const { agent, id, rate } = cell,
                  pos = j * size + i
                const label = [
                  localName(agent),
                  cell.task,
                  id,
                  rate === null ? '—' : cellPercent(rate) + '%',
                  trialCount(cell, t),
                ].join(' · ')
                return (
                  <button
                    type="button"
                    key={id}
                    ref={(button) => {
                      buttons.current[pos] = button
                    }}
                    className={rate === null ? 'na' : rate < 0.5 ? 'bad' : rate < 0.9 ? 'mid' : 'good'}
                    title={label}
                    aria-label={label}
                    aria-pressed={index === pos}
                    aria-controls={details}
                    tabIndex={index === pos ? 0 : -1}
                    onClick={() => set(pos)}
                    onFocus={() => set(pos)}
                  >
                    {cellPercent(rate)}
                  </button>
                )
              })}
            </div>
          </div>
        ))}
      </div>
      <p id={help} className="small-note heat-help">
        {t('← → Task · ↑ ↓ Agent', '← → 切换任务 · ↑ ↓ 切换智能体')}
      </p>
      <div id={details} className="heat-detail">
        <div aria-live="polite" aria-atomic="true">
          <h3>{current.task}</h3>
          <p>
            {localName(current.agent)} · <code>{current.id}</code>
          </p>
          <p>
            <b>{pct(current.rate)}</b> · {trialCount(current, t)}
          </p>
        </div>
        <TrialPicker key={index} cell={current} run={report.id} />
      </div>
    </Panel>
  )
}
