import { useId, useRef, useEffect, useState } from 'react'
import { Activity, Layers, Workflow } from 'lucide-react'
import {
  dimensionLabels,
  duration,
  localName,
  money,
  navigate,
  pct,
  runLabel,
  sum,
  tracePath,
  useStudio,
} from './lib'
import { Button, Empty, Panel, Segment } from './ui'
import type { Complete, Metric, Report, Stats, Trial } from './types'

type Point = [number, number]
function curve(points: Point[]) {
  return points
    .map(([x, y], i) => {
      if (!i) return 'M' + x + ' ' + y
      const [px, py] = points[i - 1]
      const d = (x - px) * 0.38
      return ' C ' + (px + d) + ' ' + py + ' ' + (x - d) + ' ' + y + ' ' + x + ' ' + y
    })
    .join('')
}
function useWidth() {
  const ref = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(580)
  useEffect(() => {
    const el = ref.current!
    const observer = new ResizeObserver((entries) => {
      const n = entries[0].contentRect.width
      if (n) setWidth(Math.round(n))
    })
    observer.observe(el)
    return () => observer.disconnect()
  }, [])
  return { width, ref }
}
export function Sparkline({ values }: { values: Metric[] }) {
  const id = useId()
  if (values.length < 2 || values.some((v) => v == null)) return null
  const series = values as number[],
    max = Math.max(...series),
    min = Math.min(...series)
  const points: Point[] = series.map((v, i) => [
    2 + (i * 90) / (values.length - 1),
    max === min ? 23 : 29 - 24 * ((v - min) / (max - min)),
  ])
  const d = curve(points)
  return (
    <svg className="spark" aria-hidden viewBox="0 0 94 37" fill="none">
      <defs>
        <linearGradient id={id} x1="0" x2="0" y1="0" y2="1">
          <stop offset="0%" stopColor="currentColor" stopOpacity=".2" />
          <stop offset="100%" stopColor="currentColor" stopOpacity=".015" />
        </linearGradient>
      </defs>
      <path d={d + ' L92 37 L2 37Z'} fill={'url(#' + id + ')'} />
      <path d={d} stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

export function Trend({ runs }: { runs: Complete[] }) {
  const { t, prefs } = useStudio()
  const id = useId(),
    { width: w, ref } = useWidth()
  const [metric, setMetric] = useState('success'),
    [focus, setFocus] = useState<number | null>(null)
  const pass = metric === 'success'
  const data = runs
    .slice()
    .reverse()
    .map((r) => ({
      name: r.label,
      id: r.id,
      v: pass ? r.summary.success : metric === 'cost' ? r.summary.cost_usd : r.summary.mean_ms,
    }))
  const valid = data.flatMap((d) => (d.v === null ? [] : [d.v]))
  const h = 208,
    x0 = pass ? 42 : 58,
    x1 = w - 16,
    y0 = 14,
    y1 = h - 28
  const ceiling = pass ? 1 : Math.max(...valid, metric === 'cost' ? 0.01 : 1) * 1.14
  const x = (i: number) => (data.length === 1 ? (x0 + x1) / 2 : x0 + ((x1 - x0) * i) / (data.length - 1))
  const y = (n: number) => y1 - (n / ceiling) * (y1 - y0)
  const points: Point[] = data.map(({ v }, i) => [x(i), y(v ?? 0)])
  const groups: Point[][] = []
  let previous = false
  data.forEach((d, i) => {
    if (d.v === null) {
      previous = false
      return
    }
    if (!previous) groups.push([])
    groups[groups.length - 1].push(points[i])
    previous = true
  })
  const fmt = pass ? pct : metric === 'cost' ? money : duration
  const ix = focus !== null && focus < data.length ? focus : null
  const step = Math.max(1, Math.ceil(data.length / Math.max(2, Math.floor((w - 50) / 49))))
  const axis = pass ? [0, 0.25, 0.5, 0.75, 1] : [0, 0.25, 0.5, 0.75, 1].map((v) => ceiling * v)
  const title = pass
    ? t('Pass rate', '通过率')
    : metric === 'cost'
      ? t('API cost', 'API 费用')
      : t('Avg. duration', '平均耗时')
  return (
    <Panel
      className="trend"
      title={t('Performance trend', '表现趋势')}
      actions={
        <Segment
          label={t('Metric', '指标')}
          items={[
            ['success', t('Pass rate', '通过率')],
            ['time', t('Time', '耗时')],
            ['cost', t('Cost', '费用')],
          ]}
          value={metric}
          set={(v) => {
            setMetric(v)
            setFocus(null)
          }}
        />
      }
    >
      <div className="chart-legend">
        <span>
          <i className="line-sample" />
          {title}
        </span>
        {pass && (
          <span>
            <i className="line-sample dashed" />
            {t('Target', '目标')} {prefs.threshold}%
          </span>
        )}
        {valid.length !== data.length && <span>{t('Missing values omitted', '跳过缺失记录')}</span>}
      </div>
      <div className="chart-area" ref={ref}>
        {valid.length ? (
          <svg
            className="plot"
            viewBox={'0 0 ' + w + ' ' + h}
            role="group"
            aria-label={title}
            onMouseLeave={() => setFocus(null)}
          >
            <defs>
              <linearGradient id={id} x1="0" x2="0" y1="0" y2="1">
                <stop offset="0%" stopColor="var(--accent)" stopOpacity=".17" />
                <stop offset="100%" stopColor="var(--accent)" stopOpacity=".012" />
              </linearGradient>
            </defs>
            {axis.map((v) => (
              <g key={v}>
                <line x1={x0} y1={y(v)} x2={x1} y2={y(v)} className="grid-line" />
                <text x={x0 - 10} y={y(v) + 4} textAnchor="end">
                  {pass
                    ? pct(v)
                    : metric === 'cost'
                      ? '$' + Number(v.toPrecision(2))
                      : Number(v.toPrecision(3))}
                </text>
              </g>
            ))}
            {pass && (
              <line
                x1={x0}
                y1={y(prefs.threshold / 100)}
                x2={x1}
                y2={y(prefs.threshold / 100)}
                stroke="var(--target)"
                strokeWidth="1.4"
                strokeDasharray="5 5"
              />
            )}
            {groups.map((pts, i) => (
              <g key={i}>
                <path
                  d={curve(pts) + ' L' + pts.at(-1)![0] + ' ' + y1 + ' L' + pts[0][0] + ' ' + y1 + ' Z'}
                  fill={'url(#' + id + ')'}
                />
                <path
                  d={curve(pts)}
                  fill="none"
                  stroke="var(--accent)"
                  strokeWidth={2.5}
                  strokeLinecap="round"
                />
              </g>
            ))}
            {ix != null && <line className="guide" x1={x(ix)} x2={x(ix)} y1={y0} y2={y1} />}
            {data.map(({ id: uid, v, name }, i) => (
              <g key={uid}>
                {(i % step === 0 || (i === data.length - 1 && step === 1)) && (
                  <text x={x(i)} y={h - 6} textAnchor="middle">
                    {'#' + String(i + 1).padStart(2, '0')}
                  </text>
                )}
                {v != null && (
                  <>
                    <circle
                      cx={x(i)}
                      cy={y(v)}
                      r={ix === i ? 5 : 3.6}
                      stroke="var(--accent)"
                      fill="var(--surface)"
                      strokeWidth={2.2}
                    />
                    <rect
                      aria-label={runLabel(name, t) + ' ' + fmt(v)}
                      role="img"
                      tabIndex={0}
                      x={Math.max(0, x(i) - Math.min(38, (x1 - x0) / Math.max(1, data.length - 1) / 2))}
                      y={2}
                      width={Math.min(
                        76,
                        (x1 - x0) / Math.max(1, data.length - 1),
                        w - x(i) + Math.min(38, (x1 - x0) / Math.max(1, data.length - 1) / 2),
                      )}
                      height={y1}
                      fill="transparent"
                      onFocus={() => setFocus(i)}
                      onBlur={() => setFocus(null)}
                      onMouseEnter={() => setFocus(i)}
                      onClick={() => setFocus(i)}
                    />
                  </>
                )}
              </g>
            ))}
          </svg>
        ) : (
          <Empty title={t('No measurements available', '暂无可用测量值')} icon={Activity} />
        )}
        {ix != null && (
          <div
            className="chart-tip"
            style={{
              left: Math.max(6, Math.min(x(ix) - 65, w - 180)),
              top: Math.max(0, points[ix][1] - 61),
            }}
          >
            <span>{runLabel(data[ix].name, t)}</span>
            <b>{fmt(data[ix].v)}</b>
          </div>
        )}
      </div>
    </Panel>
  )
}

export function Outcomes({ runs }: { runs: Complete[] }) {
  const { t } = useStudio()
  const [focus, set] = useState<number | null>(null)
  const total = sum(runs.map((r) => r.summary.count)),
    passed = sum(runs.map((r) => r.summary.passed)),
    failed = sum(runs.map((r) => r.summary.statuses.failed || 0))
  const data = [
    { label: t('Passed', '通过'), value: passed, ink: 'var(--green)' },
    { label: t('Failed', '失败'), value: failed, ink: 'var(--red)' },
    { label: t('Other', '其他'), value: total - passed - failed, ink: 'var(--orange)' },
  ]
  const c = 2 * Math.PI * 67
  return (
    <Panel title={t('Trial outcomes', '执行结果')} className="outcomes">
      <div className="outcome-body">
        <div className="ring">
          <svg
            viewBox="0 0 164 164"
            aria-label={data.map((d) => d.label + ' ' + d.value).join(', ')}
            role="img"
          >
            <circle r={67} cx={82} cy={82} fill="none" stroke="var(--line)" strokeWidth={17} />
            {data.map((d, i) => {
              const length = (d.value / total) * c,
                gap = length === c ? 0 : Math.min(length * 0.18, 4)
              const offset = (sum(data.slice(0, i).map((x) => x.value)) / total) * c
              return d.value > 0 ? (
                <circle
                  key={i}
                  cx={82}
                  cy={82}
                  r={67}
                  transform="rotate(-90 82 82)"
                  stroke={d.ink}
                  strokeWidth={focus === i ? 20 : 17}
                  fill="none"
                  strokeDasharray={length - gap + ' ' + (c - length + gap)}
                  strokeDashoffset={-offset - gap / 2}
                  onMouseEnter={() => set(i)}
                  onMouseLeave={() => set(null)}
                />
              ) : null
            })}
          </svg>
          <div>
            <b>{focus === null ? total : pct(data[focus].value / total)}</b>
            <span>{focus === null ? t('Total trials', '总执行数') : data[focus].label}</span>
          </div>
        </div>
        <div className="outcome-keys">
          {data.map((d, i) => (
            <div key={d.label} onMouseEnter={() => set(i)} onMouseLeave={() => set(null)}>
              <span>
                <i className="dot" style={{ background: d.ink }} />
                {d.label}
              </span>
              <b>{d.value}</b>
              <span className="subtle">{pct(d.value / total)}</span>
            </div>
          ))}
        </div>
      </div>
    </Panel>
  )
}

export function Histogram({ report }: { report: Report }) {
  const { t } = useStudio()
  const group = useId()
  const [index, select] = useState<number>()
  const trials = report.results
  if (!trials.length) return null
  const max = trials.reduce((n, x) => Math.max(n, x.elapsed_ms), 0)
  const span = max / 8
  const bins = Array.from({ length: max === 0 ? 1 : 8 }, (): Trial[] => [])
  for (const trial of trials)
    bins[span ? Math.min(7, Math.floor(trial.elapsed_ms / span)) : 0].push(trial)
  const peak = Math.max(...bins.map((bucket) => bucket.length))
  const chosen = index ?? bins.length - 1
  const bucket = bins[chosen]
  const longest = bucket.reduce<Trial | undefined>(
    (a, b) => (!a || a.elapsed_ms < b.elapsed_ms ? b : a),
    undefined,
  )
  const unit = max >= 1000 ? 's' : max > 0 && max < 1 ? 'µs' : 'ms'
  const scale = unit === 's' ? 0.001 : unit === 'µs' ? 1000 : 1
  const edge = (i: number) => Number((span * i * scale).toPrecision(3))
  const label = (i: number) =>
    t(
      `${edge(i)} – ${edge(i + 1)} ${unit} · ${bins[i].length} ${bins[i].length === 1 ? 'trial' : 'trials'}`,
      `${edge(i)} – ${edge(i + 1)} ${unit} · ${bins[i].length} 次执行`,
    )
  return (
    <Panel
      title={t('Duration distribution', '耗时分布')}
      note={t('Select a range to inspect its slowest trial.', '选择耗时区间，查看其中最慢的试次。')}
      className="histogram"
    >
      <dl className="latencies">
        <div>
          <dt>{t('Mean', '平均耗时')}</dt>
          <dd>{duration(report.summary.mean_ms)}</dd>
        </div>
        <div>
          <dt>P95</dt>
          <dd>{duration(report.summary.p95_ms)}</dd>
        </div>
        <div>
          <dt>{t('Maximum', '最大耗时')}</dt>
          <dd>{duration(max)}</dd>
        </div>
      </dl>
      <div className="histogram-body" role="radiogroup" aria-label={t('Duration ranges', '耗时区间')}>
        {bins.map((grouped, i) => (
          <label key={i} title={label(i)}>
            <input
              type="radio"
              name={group}
              checked={i === chosen}
              aria-label={label(i)}
              onChange={() => select(i)}
            />
            <span>{grouped.length}</span>
            <i style={{ height: (grouped.length / peak) * 70 + '%' }} />
            <small>{edge(i + 1)}</small>
          </label>
        ))}
      </div>
      <p className="axis-title">
        {t('Approximate upper bound', '区间上界（近似值）')} ({unit})
      </p>
      <div className="duration-detail">
        <div aria-live="polite" aria-atomic="true">
          <p>{label(chosen)}</p>
          {longest ? (
            <>
              <h3>{longest.task_name}</h3>
              <p>
                {localName(longest.agent)} · #{longest.trial} · <b>{duration(longest.elapsed_ms)}</b>
              </p>
            </>
          ) : (
            <h3>{t('No trials in this range', '该区间暂无试次')}</h3>
          )}
        </div>
        {longest && (
          <Button
            icon={Workflow}
            onClick={() =>
              navigate('traces', report.id, ...tracePath(longest.agent, longest.task_id, longest.trial))
            }
          >
            {t('Slowest trace', '最慢试次轨迹')}
          </Button>
        )}
      </div>
    </Panel>
  )
}

export function Radar({ a, b }: { a: Stats; b: Stats }) {
  const { t } = useStudio()
  const dimensions = dimensionLabels(t)
  const all = Object.keys(dimensions)
  const keys = all.filter((k) => a.dimensions[k] != null && b.dimensions[k] != null)
  const [view, setView] = useState(keys.length < 3 ? 'values' : 'chart')
  const angle = (i: number) => (i * Math.PI * 2) / keys.length - Math.PI / 2
  const position = (i: number, d: number) => [206 + Math.cos(angle(i)) * d, 134 + Math.sin(angle(i)) * d]
  const shape = (data?: Stats, ratio = 1) =>
    keys.map((key, i) => position(i, 92 * (data ? data.dimensions[key]! : ratio)).join(',')).join(' ')
  return (
    <Panel
      className="quality-profile"
      title={t('Quality profile', '能力雷达图')}
      note={t('Full runs · higher is better', '完整运行 · 越高越好')}
      actions={
        <Segment
          label={t('Quality profile view', '能力视图')}
          set={setView}
          value={view}
          items={[
            ['chart', t('Chart', '图表')],
            ['values', t('Values', '数值')],
          ]}
        />
      }
    >
      {view === 'values' ? (
        <table
          className="profile-values"
          aria-label={t('Quality scores for full runs', '完整运行各维度得分')}
        >
          <thead>
            <tr>
              <th scope="col">{t('Dimension', '维度')}</th>
              <th scope="col">
                <i className="dot main" /> A
              </th>
              <th scope="col">
                <i className="dot good" /> B
              </th>
            </tr>
          </thead>
          <tbody>
            {all.map((k) => (
              <tr key={k}>
                <th scope="row">{dimensions[k]}</th>
                {[a, b].map((stats, index) => (
                  <td key={index}>
                    {stats.dimensions[k] == null ? (
                      <span className="muted">{t('Unavailable', '不可用')}</span>
                    ) : (
                      pct(stats.dimensions[k], 2)
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      ) : keys.length < 3 ? (
        <Empty title={t('Too few shared metrics', '可比较维度不足')} />
      ) : (
        <svg
          className="plot radar"
          role="img"
          aria-label={t('Evaluation radar', '评分雷达图')}
          viewBox="0 0 412 265"
        >
          {[0.25, 0.5, 0.75, 1].map((v) => (
            <polygon key={v} points={shape(undefined, v)} stroke="var(--line-strong)" fill="none" />
          ))}
          {keys.map((key, i) => {
            const [x, y] = position(i, 110),
              [endX, endY] = position(i, 92)
            return (
              <g key={key}>
                <line x1={206} x2={endX} y1={134} y2={endY} stroke="var(--line)" />
                <text x={x} y={y + 4} textAnchor={x < 201 ? 'end' : x > 211 ? 'start' : 'middle'}>
                  {dimensions[key]}
                  <title>{pct(a.dimensions[key]) + ' / ' + pct(b.dimensions[key])}</title>
                </text>
              </g>
            )
          })}
          {[a, b].map((stats, i) => (
            <polygon
              key={i}
              points={shape(stats)}
              stroke={i ? 'var(--green)' : 'var(--accent)'}
              strokeDasharray={i ? '5 3' : undefined}
              strokeWidth="2.3"
              fill={i ? 'var(--green)' : 'var(--accent)'}
              fillOpacity=".13"
            />
          ))}
        </svg>
      )}
      {view === 'chart' && keys.length >= 3 && (
        <p className="axis-title">
          {t(
            `${keys.length} of ${all.length} dimensions measured on both sides`,
            `双方均有记录的维度为 ${keys.length}/${all.length} 项`,
          )}
        </p>
      )}
    </Panel>
  )
}

type CostPoint = { name: string; cost: Metric; quality: Metric }

const inks = ['var(--accent)', 'var(--green)', 'var(--blue)', 'var(--orange)', 'var(--red)']
function CostChart({ points }: { points: CostPoint[] }) {
  const { t } = useStudio()
  const [selected, select] = useState<number | null>(null)
  const [hover, set] = useState<number | null>(null)
  const active = hover ?? selected
  // Keep each point's original color when another agent has missing usage.
  const valid = points.flatMap(({ cost, quality, name }, i) =>
    cost == null || quality == null ? [] : [{ cost, quality, name, i }],
  )
  const max = Math.max(...valid.map((v) => v.cost), 0)
  const color = (i: number) => inks[i % inks.length]
  // Paint the highlighted point last, including when two points coincide.
  const dots = valid
    .map(({ cost, quality, name, i }) => ({
      x: max ? 67 + (302 * cost) / max : 218,
      y: 185 - quality * 153,
      name,
      i,
    }))
    .sort((a, b) => Number(a.i === active) - Number(b.i === active))
  return (
    <>
      {!valid.length ? (
        <Empty icon={Layers} title={t('No measured pairs', '没有可用数据对')} />
      ) : (
        <>
          <svg className="plot" aria-hidden="true" viewBox="0 0 430 227">
            {[0, 0.25, 0.5, 0.75, 1].map((frac) => (
              <g key={frac}>
                <line
                  x1={49}
                  x2={400}
                  y1={185 - frac * 153}
                  y2={185 - frac * 153}
                  className="grid-line"
                />
                <text x={40} y={189 - frac * 153} textAnchor="end">
                  {pct(frac)}
                </text>
              </g>
            ))}
            {(max ? [0, 0.5, 1] : [0.5]).map((frac) => (
              <text key={frac} x={67 + 302 * frac} y={210} textAnchor="middle">
                {money(Number((max * frac).toPrecision(3)))}
              </text>
            ))}
            {dots.map(({ x, y, name, i }) => {
              const side = x > 275 || (x >= 160 && i % 2 !== 0) ? -1 : 1
              const crowded =
                dots.length > 2 &&
                dots.some((d) => d.i !== i && Math.abs(d.x - x) < 122 && Math.abs(d.y - y) < 18)
              const highlighted = active === i
              return (
                <g
                  key={i}
                  opacity={active != null && !highlighted ? 0.38 : 1}
                  onMouseEnter={() => set(i)}
                  onMouseLeave={() => set(null)}
                  onClick={() => select(selected === i ? null : i)}
                >
                  <circle r={17} cx={x} cy={y} fill="transparent" />
                  <circle
                    r={highlighted ? 10 : 7}
                    cx={x}
                    cy={y}
                    fill={color(i)}
                    stroke="var(--surface)"
                    strokeWidth={2}
                  />
                  {((!crowded && dots.length <= 4) || highlighted) && (
                    <text textAnchor={side < 0 ? 'end' : 'start'} x={x + side * 14} y={y + 4}>
                      {name.length <= 17 ? name : name.slice(0, 16) + '…'}
                    </text>
                  )}
                </g>
              )
            })}
          </svg>
          <p className="axis-title">
            {max
              ? t('USD per trial · pass rate', '平均每次费用（美元）与通过率')
              : t('Measured API spend is zero.', '已测量的 API 费用均为零。')}
          </p>
        </>
      )}
      <div className="cost-values">
        <div className="cost-columns">
          <span>{t('Agent', '智能体')}</span>
          <span>{t('Mean cost', '平均费用')}</span>
          <span>{t('Pass rate', '通过率')}</span>
        </div>
        {points.map(({ name, cost, quality }, i) => {
          const known = cost != null && quality != null
          const unavailable = t('Unavailable', '不可用')
          const spend = cost == null ? unavailable : money(cost)
          const rate = quality == null ? unavailable : pct(quality, 2)
          const values = (
            <>
              <span>
                <i className="dot" style={{ background: known ? color(i) : 'var(--line-strong)' }} />
                {name}
              </span>
              <span>{spend}</span>
              <span>{rate}</span>
            </>
          )
          return known ? (
            <button
              key={i}
              type="button"
              className={'cost-columns' + (active === i ? ' highlighted' : '')}
              aria-description={t(
                'Highlight mean cost and pass rate on the chart',
                '在图中突出显示平均费用与通过率',
              )}
              aria-pressed={selected === i}
              onMouseEnter={() => set(i)}
              onMouseLeave={() => set(null)}
              onFocus={() => set(i)}
              onBlur={() => set(null)}
              onClick={() => select(selected === i ? null : i)}
            >
              {values}
            </button>
          ) : (
            <div key={i} className="cost-columns unmeasured">
              {values}
            </div>
          )
        })}
      </div>
      {valid.length < points.length && (
        <p className="small-note">
          {t('Only measured pairs are plotted.', '图中仅显示两项均有记录的智能体。')}
        </p>
      )}
    </>
  )
}

export function Scatter({
  points,
  matched,
}: {
  points: CostPoint[]
  matched?: { count: number; points: CostPoint[] }
}) {
  const { t } = useStudio()
  const [scope, setScope] = useState('matched')
  const paired = scope === 'matched' ? matched : undefined
  const note = paired
    ? t(
        `${paired.count} matched ${paired.count === 1 ? 'task' : 'tasks'} · equal weight`,
        `${paired.count} 项匹配任务 · 等权统计`,
      )
    : matched
      ? t('Full runs · all trials', '完整运行 · 所有试次')
      : t('Mean API spend per trial / pass rate', '每次平均 API 费用与通过率')
  return (
    <Panel
      className="scatter"
      title={t('Cost vs. quality', '成本与质量')}
      note={note}
      actions={
        matched && (
          <Segment
            label={t('Cost comparison scope', '费用比较范围')}
            items={[
              ['matched', t('Matched', '匹配任务')],
              ['all', t('Full runs', '完整运行')],
            ]}
            value={scope}
            set={setScope}
          />
        )
      }
    >
      {paired?.count === 0 ? (
        <Empty title={t('No matching task versions', '没有匹配的任务版本')} />
      ) : (
        <CostChart key={scope} points={paired?.points ?? points} />
      )}
    </Panel>
  )
}
