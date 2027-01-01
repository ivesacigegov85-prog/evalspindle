import { useId, useRef, useEffect, useState } from 'react'
import { Activity, Layers } from 'lucide-react'
import { average, dimensionLabels, duration, money, pct, runLabel, sum, useStudio } from './lib'
import { Empty, Panel, Segment } from './ui'
import type { Complete, Metric, Stats, Trial } from './types'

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

export function Histogram({ trials }: { trials: Trial[] }) {
  const { t } = useStudio()
  const vals = trials.map((x) => x.elapsed_ms)
  if (!vals.length) return null
  const span = Math.max(...vals, 0.1) / 8
  const bins = Array.from({ length: 8 }, () => 0)
  vals.forEach((v) => bins[Math.min(7, Math.floor(v / span))]++)
  return (
    <Panel
      title={t('Duration distribution', '耗时分布')}
      note={t('Trials grouped by elapsed time', '按执行时间划分试次')}
      className="histogram"
    >
      <div className="histogram-body">
        {bins.map((n, i) => (
          <div key={i} title={duration(i * span) + ' – ' + duration((i + 1) * span) + ' · ' + n}>
            <span>{n}</span>
            <i style={{ height: (n / Math.max(...bins)) * 73 + '%' }} />
            <small>{Number((span * (i + 1)).toPrecision(2))}</small>
          </div>
        ))}
      </div>
      <p className="axis-title">{t('Upper bound in milliseconds', '时间上界（毫秒）')}</p>
    </Panel>
  )
}

export function Radar({ a, b }: { a: Stats; b: Stats }) {
  const { t } = useStudio()
  const dimensions = dimensionLabels(t)
  const keys = Object.keys(dimensions).filter((k) => a.dimensions[k] != null && b.dimensions[k] != null)
  const angle = (i: number) => (i * Math.PI * 2) / keys.length - Math.PI / 2
  const position = (i: number, d: number) => [206 + Math.cos(angle(i)) * d, 134 + Math.sin(angle(i)) * d]
  const shape = (data?: Stats, ratio = 1) =>
    keys.map((key, i) => position(i, 92 * (data ? data.dimensions[key]! : ratio)).join(',')).join(' ')
  return (
    <Panel
      title={t('Quality profile', '能力雷达图')}
      note={t('Shared dimensions · higher is better', '共同可用维度 · 越高越好')}
    >
      {keys.length < 3 ? (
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
              strokeWidth="2.3"
              fill={i ? 'var(--green)' : 'var(--accent)'}
              fillOpacity=".13"
            />
          ))}
        </svg>
      )}
    </Panel>
  )
}

export function Scatter({ points }: { points: { name: string; cost: Metric; quality: Metric }[] }) {
  const { t } = useStudio()
  const [hover, set] = useState<number | null>(null)
  const valid = points.filter((p) => p.cost != null && p.quality != null)
  const max = Math.max(...valid.map((v) => v.cost ?? 0), 0)
  return (
    <Panel
      className="scatter"
      title={t('Cost vs. quality', '成本与质量')}
      note={t('Mean API spend per trial / pass rate', '每次平均 API 费用与通过率')}
    >
      {!valid.length ? (
        <Empty icon={Layers} title={t('No measured pairs', '没有可用数据对')} />
      ) : (
        <>
          <svg
            className="plot"
            role="group"
            aria-label={t('Cost and quality scatter plot', '成本与质量散点图')}
            viewBox="0 0 430 227"
          >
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
                {(max > 0 || frac === 0) && (
                  <text x={max ? 63 + frac * 315 : 224} y={210} textAnchor="middle">
                    {max ? money(Number((max * frac).toPrecision(2))) : '$0.00'}
                  </text>
                )}
              </g>
            ))}
            {valid.map((v, i) => {
              const x = max ? 63 + (315 * v.cost!) / max : 224,
                y = 185 - v.quality! * 153
              return (
                <g
                  key={i}
                  role="img"
                  tabIndex={0}
                  aria-label={v.name + ' ' + money(v.cost) + ' ' + pct(v.quality)}
                  onFocus={() => set(i)}
                  onBlur={() => set(null)}
                  onMouseEnter={() => set(i)}
                  onMouseLeave={() => set(null)}
                >
                  <circle
                    r={hover === i ? 9 : 7}
                    cx={x}
                    cy={y}
                    fill={i % 2 ? 'var(--green)' : 'var(--accent)'}
                    stroke="var(--surface)"
                    strokeWidth={2}
                  />
                  <text
                    textAnchor={x > 290 || i % 2 ? 'end' : 'start'}
                    x={x + (x > 290 || i % 2 ? -14 : 14)}
                    y={y + 4}
                  >
                    {valid.length <= 4 ? v.name.slice(0, 17) : ''}
                  </text>
                </g>
              )
            })}
          </svg>
          <p className="axis-title">
            {hover != null && valid[hover]
              ? valid[hover].name + ' · ' + money(valid[hover].cost) + ' · ' + pct(valid[hover].quality)
              : max
                ? t('USD per trial · unknowns excluded', '美元 / 次 · 排除未知值')
                : t('All measured trials used zero API spend.', '已测量的 API 费用均为零。')}
          </p>
        </>
      )}
    </Panel>
  )
}

export function Heatmap({ trials }: { trials: Trial[] }) {
  const { t } = useStudio()
  const groups = Array.from(new Set(trials.map((x) => x.agent)))
  const ids = Array.from(new Set(trials.map((x) => x.task_id)))
  const cells = new Map<string, number[]>()
  for (const row of trials) {
    const key = row.agent + ':' + row.task_id
    const values = cells.get(key) || []
    values.push(Number(row.status === 'passed'))
    cells.set(key, values)
  }
  return (
    <Panel
      title={t('Task pass rates', '任务通过率热力图')}
      actions={
        <div className="heat-key">
          <span>0%</span>
          <i />
          <span>100%</span>
        </div>
      }
    >
      <div className="heat-wrap">
        {groups.map((agent) => (
          <div className="heat-row" key={agent}>
            <b>{agent}</b>
            <div className="heat-grid">
              {ids.map((id) => {
                const val = average(cells.get(agent + ':' + id) || [])
                return (
                  <span
                    key={id}
                    className={val === null ? 'na' : val < 0.5 ? 'bad' : val < 0.9 ? 'mid' : 'good'}
                    title={agent + ' · ' + id + ' · ' + pct(val)}
                    aria-label={agent + ' · ' + id + ' · ' + pct(val)}
                  >
                    {val == null ? '–' : Math.round(val * 100)}
                  </span>
                )
              })}
            </div>
          </div>
        ))}
      </div>
      <p className="small-note">
        {t(
          'Each cell is a task in suite order. Hover for its ID and measured pass rate.',
          '每个单元格对应套件中的一个任务，悬停查看任务 ID 和实测通过率。',
        )}
      </p>
    </Panel>
  )
}
