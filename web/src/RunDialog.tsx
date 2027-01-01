import { useState } from 'react'
import type { FormEvent } from 'react'
import { Check, ChevronDown, Play, ShieldCheck, LockKeyhole, Layers3 } from 'lucide-react'
import { agentKey, localName, money, packKey, packName, request, suiteURL, useStudio } from './lib'
import { Avatar, Button, Field, Modal, Notice, Numeric, Select } from './ui'
import type { Agent, Plan, Preset, Quote, Suite } from './types'

function strip(agent: Agent) {
  const copy = { ...agent }
  delete copy.prompt_hash
  return copy
}
export function RunDialog({
  preset,
  close,
  launched,
}: {
  preset: Preset
  close: () => void
  launched: (id: string, total: number) => void
}) {
  const { t, prefs, packs, agents, health } = useStudio()
  const [suite, select] = useState(preset.suite || 'starter@1')
  const [label, name] = useState(preset.label || preset.plan?.label || '')
  const [p, set] = useState({ ...prefs })
  const configured = [...agents.local, ...agents.saved]
  const [selected, pick] = useState(preset.agents || [preset.agent || agentKey(agents.local[0])])
  const [judge, setJudge] = useState('')
  const [error, setError] = useState(''),
    [submitting, busy] = useState(false)
  const [preview, review] = useState<{ quote: Quote; plan: Plan } | null>(null)
  const pack = packs.find((k) => packKey(k) === suite)
  const chosen = selected
    .map((k) => configured.find((a) => agentKey(a) === k))
    .filter((a): a is Agent => !!a)
  const count = preset.plan
    ? preset.plan.suite.tasks.length * preset.plan.repeats * preset.plan.agents.length
    : (pack?.count || 0) * chosen.length * (p.repeats || 0)
  const paid =
    !!preset.plan?.agents.some((a) => a.adapter !== 'demo') ||
    chosen.some((a) => a.adapter !== 'demo') ||
    !!(judge || preset.plan?.judge)
  const judges = configured.filter((a) => a.adapter !== 'demo')
  async function submit(e: FormEvent) {
    e.preventDefault()
    setError('')
    busy(true)
    try {
      let plan = preview?.plan
      if (!plan) {
        if (preset.plan) {
          plan = {
            ...preset.plan,
            agents: preset.plan.agents.map(strip),
            judge: preset.plan.judge ? strip(preset.plan.judge) : null,
          }
        } else {
          if (!chosen.length) throw new Error(t('Choose an agent.', '请选择智能体。'))
          const definition = await request<Suite>(suiteURL(suite))
          const judgeAgent = judges.find((a) => agentKey(a) === judge)
          plan = {
            suite: definition,
            agents: chosen.map(strip),
            label: label.trim() || definition.name,
            repeats: p.repeats,
            concurrency: p.concurrency,
            retries: p.retries,
            run_usd: p.run_usd,
            daily_usd: p.daily_usd,
            judge: judgeAgent ? strip(judgeAgent) : null,
            gate: { min_success: p.threshold / 100, max_cost_growth: p.costGrowth / 100 },
          }
        }
        const quote = await request<Quote>('quote', plan)
        if (quote.requires_approval) {
          review({ quote, plan })
          return
        }
      }
      const run = await request<{ id: string; total: number }>('runs', {
        plan,
        approval: preview?.quote.approval ?? null,
        resume: preset.resume ?? null,
      })
      launched(run.id, run.total)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      busy(false)
    }
  }
  return (
    <Modal
      title={
        preview
          ? t('Review model spend', '确认模型费用')
          : preset.resume
            ? t('Resume run', '继续运行')
            : preset.plan
              ? t('Run again', '重新执行')
              : t('New run', '新建运行')
      }
      onClose={close}
    >
      <form onSubmit={submit} className="modal-form">
        <div className="modal-body stack-form">
          {preview ? (
            <>
              <Notice error>
                {t(
                  'This sends task inputs and observed tool results to the selected model services. The optional judge also receives references. Provider charges may apply.',
                  '这会向所选服务发送任务输入与工具结果。启用裁判时还会发送参考答案。供应商可能收费。',
                )}
              </Notice>
              <div className="quote-card">
                <span>{t('Estimated API ceiling', 'API 预估费用上界')}</span>
                <b>{money(preview.quote.estimated_ceiling_usd)}</b>
                <small>
                  {t(
                    'Standard text rates. Taxes and account-specific charges excluded.',
                    '按标准文本价格计算，不含税费和账户附加费。',
                  )}
                </small>
              </div>
              {preview.quote.price_cards.map((v, i) => (
                <div className="price-line" key={i}>
                  <b>{v.model}</b>
                  <span>
                    {money(v.price?.input)} / {money(v.price?.output)}{' '}
                    {t('per million input / output', '每百万输入 / 输出')}
                  </span>
                  <small>
                    {v.price?.source} · {v.price?.as_of}
                  </small>
                </div>
              ))}
              <label className="checkline">
                <input type="checkbox" required />
                {t(
                  'I authorize this network run under the displayed limits.',
                  '我授权在上述限制内发起本次网络运行。',
                )}
              </label>
            </>
          ) : preset.plan ? (
            <>
              <Notice>
                {preset.resume
                  ? t(
                      'Completed trials will be kept. Remaining trials use the original settings.',
                      '保留已完成试次，剩余任务使用原配置。',
                    )
                  : t(
                      'A new execution will use the recorded plan. The existing run stays unchanged.',
                      '根据已记录的计划重新执行，原有运行记录将保留。',
                    )}
              </Notice>
              <h3>{preset.plan.suite.name}</h3>
              <div className="inline wrap">
                {preset.plan.agents.map((a) => (
                  <span className="chip" key={a.name}>
                    {localName(a.name)} · {a.model}
                  </span>
                ))}
              </div>
            </>
          ) : (
            <>
              <Field label={t('Run name', '运行名称')}>
                <input
                  maxLength={120}
                  placeholder={pack?.name}
                  value={label}
                  onChange={(e) => name(e.target.value)}
                />
              </Field>
              <Field label={t('Test suite', '测试套件')}>
                <Select icon={Layers3} value={suite} onChange={(e) => select(e.target.value)}>
                  {packs.map((k) => (
                    <option key={packKey(k)} value={packKey(k)}>
                      {packName(k, t)} · {k.count} {t('tasks', '项')}{' '}
                      {k.source === 'local' ? '· v' + k.version : ''}
                    </option>
                  ))}
                </Select>
              </Field>
              <fieldset>
                <legend>
                  {t('Agents', '智能体')}
                  <small>{t('Select multiple to compare', '可多选进行对比')}</small>
                </legend>
                <div className="choice-grid">
                  {configured.map((a) => {
                    const k = agentKey(a),
                      active = selected.includes(k)
                    return (
                      <button
                        type="button"
                        key={k}
                        className={'choice ' + (active ? 'chosen' : '')}
                        aria-pressed={active}
                        onClick={() =>
                          pick(active ? selected.filter((v) => v !== k) : selected.concat(k))
                        }
                      >
                        <Avatar agent={a.model} />
                        <span>
                          {localName(a.name)}
                          <small>
                            {a.adapter === 'demo' ? t('Local', '本地') : a.adapter} · v{a.revision}
                          </small>
                        </span>
                        <i>{active && <Check size={12} />}</i>
                      </button>
                    )
                  })}
                </div>
              </fieldset>
              <div className="form-grid three">
                <Numeric
                  label={t('Repeats', '重复次数')}
                  value={p.repeats}
                  min={1}
                  max={1000}
                  onChange={(v) => set({ ...p, repeats: v })}
                />
                <Numeric
                  label={t('Concurrency', '并发数')}
                  value={p.concurrency}
                  min={1}
                  max={16}
                  onChange={(v) => set({ ...p, concurrency: v })}
                />
                <Numeric
                  label={t('Retries', '重试次数')}
                  value={p.retries}
                  min={0}
                  max={5}
                  onChange={(v) => set({ ...p, retries: v })}
                />
              </div>
              <details className="advanced">
                <summary>
                  {t('Limits and quality gate', '费用限制与质量门禁')}
                  <ChevronDown size={16} />
                </summary>
                <div className="form-grid">
                  <Numeric
                    label={t('Run budget (USD)', '单次预算（美元）')}
                    value={p.run_usd}
                    max={1}
                    step="any"
                    onChange={(v) => set({ ...p, run_usd: v })}
                  />
                  <Numeric
                    label={t('Daily budget (USD)', '每日预算（美元）')}
                    value={p.daily_usd}
                    max={2}
                    step="any"
                    onChange={(v) => set({ ...p, daily_usd: v })}
                  />
                  <Numeric
                    label={t('Minimum pass rate (%)', '最低通过率（%）')}
                    value={p.threshold}
                    max={100}
                    step="any"
                    onChange={(v) => set({ ...p, threshold: v })}
                  />
                  <Numeric
                    label={t('Cost warning (%)', '成本增幅警告（%）')}
                    value={p.costGrowth}
                    step="any"
                    onChange={(v) => set({ ...p, costGrowth: v })}
                  />
                </div>
                {health.allow_models && (
                  <Field label={t('Optional LLM judge', '可选模型裁判')}>
                    <Select value={judge} onChange={(e) => setJudge(e.target.value)}>
                      <option value="">{t('Disabled', '已关闭')}</option>
                      {judges.map((a) => (
                        <option key={agentKey(a)} value={agentKey(a)}>
                          {a.name} · {a.revision}
                        </option>
                      ))}
                    </Select>
                  </Field>
                )}
              </details>
            </>
          )}
          {error && <Notice error>{error}</Notice>}
          <div className="run-estimate">
            {paid ? <LockKeyhole size={16} /> : <ShieldCheck size={17} />}
            <span>
              {count} {t('trials', '次执行')} ·{' '}
              {paid
                ? t('Network approval required', '需要网络授权')
                : t('Local only · $0.00 API cost', '仅本地运行 · API 费用 $0.00')}
            </span>
          </div>
        </div>
        <div className="modal-bottom">
          <Button onClick={() => (preview ? review(null) : close())}>
            {preview ? t('Back', '返回') : t('Cancel', '取消')}
          </Button>
          <Button type="submit" kind="primary" icon={Play} disabled={submitting || !count}>
            {submitting
              ? t('Preparing…', '准备中…')
              : preview
                ? t('Authorize & run', '授权并运行')
                : paid
                  ? t('Review estimate', '查看预估')
                  : preset.resume
                    ? t('Resume', '继续运行')
                    : t('Start run', '开始运行')}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
