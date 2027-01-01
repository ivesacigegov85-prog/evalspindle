import { useState, type FormEvent } from 'react'
import { ChevronDown, Download, FileText, SlidersHorizontal } from 'lucide-react'
import { count, delta, money, pct, useRemote, useStudio } from './lib'
import { Button, Field, Panel } from './ui'
import type { Metric, Translate } from './types'
import './analysis.css'

type Side = {
  repeats: number
  trials: number
  success: Metric
  agreement: Metric
  mean_usd: Metric
  unknown_costs: number
  held_usd: number
  monthly_usd: Metric
  within_cap: boolean | null
}
type Projection = { monthly_trials: number | null; monthly_cap_usd: Metric }
type Analysis = {
  baseline: Side
  candidate: Side
  matched: number
  coverage: number
  delta: Metric
  minimum_tasks: number
  interval: { lower: number; upper: number; resamples: number } | null
  tradeoff: 'baseline' | 'candidate' | 'tradeoff' | 'equal' | 'unknown'
  scenario: Projection
  decision: 'pass' | 'block' | 'review'
  reasons: string[]
}

type Selection = {
  before: string
  after: string
  base: string
  candidate: string
  gate: { min_success: number; max_cost_growth: number }
}

const empty: Projection = { monthly_trials: null, monthly_cap_usd: null }
const text = (s: number | null) => (s == null ? '' : String(s))

function outcome(data: Analysis, t: Translate) {
  const reasons: Record<string, string> = {
    incomplete_baseline: t('A baseline task changed or is missing.', '有基线任务已修改或缺失。'),
    quality_gate: t('The candidate failed the quality gate.', '候选版本未通过质量门禁。'),
    monthly_cap: t('Projected candidate spend exceeds the cap.', '候选版本的预计月费用超出上限。'),
    unknown_spend: t('Missing costs prevent a budget decision.', '费用数据缺失，无法确定是否符合预算。'),
    unsettled_spend: t('Unsettled charges remain.', '还有费用尚未结算。'),
    same_selection: t(
      'Choose another run or agent on one side.',
      '两侧选择相同，请更换一个运行或智能体。',
    ),
  }
  const tradeoff = {
    baseline: t(
      'A leads on pass rate or cost without losing on the other.',
      'A 在通过率或费用上占优，另一项也不差。',
    ),
    candidate: t(
      'B leads on pass rate or cost without losing on the other.',
      'B 在通过率或费用上占优，另一项也不差。',
    ),
    equal: t('Both sides have the same pass rate and cost.', '两侧通过率与平均费用相同。'),
    tradeoff: t('The higher pass rate also costs more.', '通过率较高的一侧费用也更高。'),
    unknown: t(
      'Both sides need known costs for this comparison.',
      '两侧费用均已知时才能比较成本与质量。',
    ),
  }
  return {
    detail: data.reasons.map((reason) => reasons[reason] || reason).join(' '),
    tradeoff: tradeoff[data.tradeoff],
  }
}

function Interval({ data }: { data: Analysis }) {
  const { t } = useStudio()
  const interval = data.interval
  if (!interval)
    return (
      <div>
        <h3>{t('Task mix sensitivity', '任务样本敏感度')}</h3>
        <strong>{t('Limited sample', '样本较少')}</strong>
        <p>
          {t('The interval needs at least', '区间估计至少需要')} {data.minimum_tasks}{' '}
          {t('matched tasks.', '个匹配任务。')}
        </p>
      </div>
    )
  const span = Math.max(
    0.01,
    Math.abs(interval.lower),
    Math.abs(interval.upper),
    Math.abs(data.delta ?? 0),
  )
  const pos = (n: number) => 50 + (48 * n) / span
  return (
    <div>
      <h3>{t('95% task mix interval', '95% 任务样本区间')}</h3>
      <strong>
        {delta(interval.lower)} {t('to', '至')} {delta(interval.upper)}
      </strong>
      <div className="sensitivity" aria-hidden>
        <div
          style={{
            left: pos(interval.lower) + '%',
            width: pos(interval.upper) - pos(interval.lower) + '%',
          }}
        />
        <i style={{ left: pos(data.delta ?? 0) + '%' }} />
      </div>
      <p>
        {t('Center line · no change. Dot · observed change.', '中线代表无变化，圆点代表实际观测差值。')}
      </p>
    </div>
  )
}

export function AnalysisPanel({ selection }: { selection: Selection }) {
  const { t, notify } = useStudio()
  const [volume, setVolume] = useState('')
  const [cap, setCap] = useState('')
  const [scenario, setScenario] = useState<Projection>(empty)
  const [working, setWorking] = useState(false)
  const payload = { ...selection, scenario }
  const { data, error } = useRemote<Analysis>('analysis', payload)
  const copy = data && outcome(data, t)
  const pending = volume !== text(scenario.monthly_trials) || cap !== text(scenario.monthly_cap_usd)
  function submit(e: FormEvent) {
    e.preventDefault()
    const updated = {
      monthly_trials: Number(volume),
      monthly_cap_usd: cap === '' ? null : Number(cap),
    }
    setVolume(text(updated.monthly_trials))
    setCap(text(updated.monthly_cap_usd))
    setScenario(updated)
  }

  function reset() {
    setVolume('')
    setCap('')
    setScenario(empty)
  }

  async function save(format: 'json' | 'markdown') {
    if (!data || working || pending) return
    setWorking(true)
    try {
      const response = await fetch('/api/analysis?fmt=' + format, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify(payload),
      })
      if (!response.ok) throw new Error()
      const href = URL.createObjectURL(await response.blob())
      const link = document.createElement('a')
      link.href = href
      link.download = 'evalspindle-decision.' + (format === 'json' ? 'json' : 'md')
      link.click()
      setTimeout(() => URL.revokeObjectURL(href), 30000)
    } catch {
      notify(t('Could not create the decision brief.', '生成决策摘要失败。'))
    } finally {
      setWorking(false)
    }
  }

  const names = { pass: t('Pass', '通过'), block: t('Block', '拦截'), review: t('Review', '需复核') }
  return (
    <Panel
      className="brief"
      title={t('Decision brief', '决策摘要')}
      actions={
        <div className="brief-actions">
          <Button
            kind="subtle"
            icon={FileText}
            disabled={!data || pending || working}
            onClick={() => save('markdown')}
          >
            {t('Download brief', '下载摘要')}
          </Button>
          <Button
            kind="subtle"
            icon={Download}
            aria-label={t('Download decision JSON', '下载决策 JSON')}
            disabled={!data || pending || working}
            onClick={() => save('json')}
          >
            JSON
          </Button>
        </div>
      }
    >
      {data && copy ? (
        <>
          <div className="brief-grid">
            <div>
              <h3>{t('Baseline coverage', '基线覆盖率')}</h3>
              <strong>
                {pct(data.coverage)}{' '}
                <span>
                  · {data.matched} {t('paired', '项匹配')}
                </span>
              </strong>
              <p>
                {t('Repeats per task', '每项重复次数')} · A {data.baseline.repeats} / B{' '}
                {data.candidate.repeats}
              </p>
              <p>
                {t('Agreement', '结果一致性')} · A {pct(data.baseline.agreement)} / B{' '}
                {pct(data.candidate.agreement)}
              </p>
            </div>
            <Interval data={data} />
            <div>
              <h3>{t('Cost and quality', '成本与质量')}</h3>
              <strong>
                A {money(data.baseline.mean_usd)} <span>→</span> B {money(data.candidate.mean_usd)}
              </strong>
              <p>{copy.tradeoff}</p>
            </div>
          </div>
          <div className="brief-result" role="status">
            <b className={'brief-tag ' + data.decision}>{names[data.decision]}</b>
            {copy.detail ||
              t(
                'The current checks passed. Review the limits of the sample before shipping.',
                '当前检查已通过，发布前请评估样本的局限性。',
              )}
          </div>
        </>
      ) : (
        <p className="brief-wait" role="status">
          {error || t('Analyzing matched tasks…', '正在分析匹配任务…')}
        </p>
      )}
      <div className="brief-tools">
        <details className="projection">
          <summary>
            <SlidersHorizontal size={15} /> {t('Monthly cost scenario', '月费用测算')}
            <ChevronDown size={15} />
          </summary>
          <form onSubmit={submit}>
            <Field label={t('Trials per month', '每月试次数')}>
              <input
                type="number"
                min="1"
                max="1000000000"
                required
                value={volume}
                onChange={(e) => setVolume(e.target.value)}
              />
            </Field>
            <Field label={t('Monthly cap in USD (optional)', '月上限（美元，可选）')}>
              <input
                type="number"
                min="0"
                max="1000000000"
                step="any"
                value={cap}
                onChange={(e) => setCap(e.target.value)}
              />
            </Field>
            <Button type="submit" kind="primary">
              {t('Calculate', '测算')}
            </Button>
            <Button onClick={reset}>{t('Clear', '清除')}</Button>
          </form>
          {pending ? (
            <p role="status">
              {t('Calculate or clear the edits before exporting.', '导出前请先测算或清除更改。')}
            </p>
          ) : (
            data &&
            data.scenario.monthly_trials !== null && (
              <div className="projected" role="status">
                <b>
                  {count(data.scenario.monthly_trials)} {t('trials per month', '次/月')}
                </b>
                {[data.baseline, data.candidate].map((side, idx) => (
                  <span key={idx}>
                    {idx === 0 ? 'A' : 'B'} ·{' '}
                    {side.monthly_usd == null ? t('Unavailable', '不可用') : money(side.monthly_usd)}
                    {side.within_cap !== null && (
                      <b className={side.within_cap ? 'positive' : 'negative'}>
                        {side.within_cap ? t('Within cap', '未超限') : t('Over cap', '超限')}
                      </b>
                    )}
                  </span>
                ))}
              </div>
            )
          )}
          <p>
            {t(
              'Assumes the same matched task mix, usage and prices. Excludes infrastructure and tax. No calls, payments or budget changes.',
              '假设匹配任务构成、用量和单价相同，不含基础设施及税费。无模型调用、付款或预算变更。',
            )}
          </p>
        </details>
        <details className="brief-method">
          <summary>
            {t('How to read this', '如何解读')}
            <ChevronDown size={15} />
          </summary>
          <p>
            {t(
              'Each identical task gets one vote. The gate considers the full candidate run. Changed or removed baseline tasks require review here. Agreement compares repeated observable outcomes.',
              '每项相同任务权重相等。质量门禁基于完整候选运行，基线任务被修改或删除时需复核。一致性指重复试验中可观测结果的吻合程度。',
            )}
          </p>
          {data?.interval && (
            <p>
              {t('We resample matched tasks with replacement', '按匹配任务有放回地抽样')}{' '}
              {count(data.interval.resamples)}{' '}
              {t(
                'times. The range reflects changes in the mix of tasks. It cannot predict future results or isolate a cause.',
                '次。区间反映任务构成变化的影响，无法预测未来表现或确定因果关系。',
              )}
            </p>
          )}
          <p>
            {t(
              'pp = percentage points. A dash means unavailable. Exports include identifiers and metrics. Raw conversations stay out of the brief.',
              'pp 表示百分点，横线表示数据不可用。摘要包括标识符和指标，不包含原始对话。',
            )}
          </p>
        </details>
      </div>
    </Panel>
  )
}
