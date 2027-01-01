import { useState } from 'react'
import {
  ArrowDownUp,
  CalendarDays,
  ChevronRight,
  CircleCheck,
  Clock3,
  Coins,
  Filter,
  GitBranch,
  Layers3,
  Search,
  SlidersHorizontal,
  Workflow,
} from 'lucide-react'
import { count, duration, localName, money, navigate, pct, runLabel, stamp, sum, useStudio } from './lib'
import {
  AgentTag,
  AllLink,
  Button,
  Empty,
  Header,
  Kpi,
  NewButton,
  Panel,
  Pass,
  SearchBox,
  Select,
  Status,
} from './ui'
import { Outcomes, Sparkline, Trend } from './charts'
import { Welcome } from './Welcome'
import type { Brief } from './types'

export function RunTable({ rows, compact = false }: { rows: Brief[]; compact?: boolean }) {
  const { t, lang } = useStudio()
  const [q, setQ] = useState(''),
    [status, setStatus] = useState('all'),
    [sort, setSort] = useState('recent'),
    [agent, setAgent] = useState('all'),
    [limit, show] = useState(15)
  const agents = Array.from(new Set(rows.flatMap((r) => Object.keys(r.summary?.agents || {}))))
  const filtered = rows
    .filter(
      (r) =>
        (status === 'all' || r.status === status || (status === 'failures' && r.summary?.failed)) &&
        (agent === 'all' || r.summary?.agents[agent]) &&
        [r.id, r.label, runLabel(r.label, t), ...Object.keys(r.summary?.agents || {})]
          .join(' ')
          .toLowerCase()
          .includes(q.toLowerCase().trim()),
    )
    .sort((a, b) =>
      sort === 'success'
        ? (b.summary?.success ?? -1) - (a.summary?.success ?? -1)
        : sort === 'duration'
          ? (b.summary?.mean_ms ?? -1) - (a.summary?.mean_ms ?? -1)
          : sort === 'trials'
            ? b.total - a.total
            : sort === 'oldest'
              ? a.created.localeCompare(b.created)
              : b.created.localeCompare(a.created),
    )
  const columns = [
    t('Run name', '运行名称'),
    t('Agents', '智能体'),
    t('Status', '状态'),
    t('Pass rate', '通过率'),
    t('Trials', '试次'),
    t('Avg. time', '平均耗时'),
    t('Cost', '费用'),
    t('Started', '开始时间'),
  ]
  return (
    <Panel
      className="runs-panel"
      title={compact ? t('Recent runs', '最近运行') : t('Run history', '运行历史')}
      actions={
        compact ? (
          <AllLink page="runs" />
        ) : (
          <span className="muted">
            {filtered.length} {t('runs', '次运行')}
          </span>
        )
      }
    >
      {!compact && (
        <div className="toolbar">
          <SearchBox placeholder={t('Search runs…', '搜索运行…')} value={q} set={setQ} />
          <Select
            icon={Filter}
            aria-label={t('Filter by agent', '按智能体筛选')}
            value={agent}
            onChange={(e) => setAgent(e.target.value)}
          >
            <option value="all">{t('All agents', '全部智能体')}</option>
            {agents.map((a) => (
              <option key={a} value={a}>
                {localName(a)}
              </option>
            ))}
          </Select>
          <Select
            icon={SlidersHorizontal}
            aria-label={t('Filter by status', '按状态筛选')}
            value={status}
            onChange={(e) => setStatus(e.target.value)}
          >
            <option value="all">{t('All statuses', '全部状态')}</option>
            <option value="completed">{t('Completed', '已完成')}</option>
            <option value="paused">{t('Paused', '已暂停')}</option>
            <option value="failures">{t('With failures', '存在失败')}</option>
          </Select>
          <Select
            icon={ArrowDownUp}
            aria-label={t('Sort by', '排序方式')}
            value={sort}
            onChange={(e) => setSort(e.target.value)}
          >
            <option value="recent">{t('Newest first', '时间降序')}</option>
            <option value="oldest">{t('Oldest first', '时间升序')}</option>
            <option value="success">{t('Pass rate', '通过率')}</option>
            <option value="duration">{t('Duration', '耗时')}</option>
            <option value="trials">{t('Trial count', '试次数')}</option>
          </Select>
        </div>
      )}
      {filtered.length ? (
        <div className="table-scroll">
          <table className="run-table">
            <thead>
              <tr>
                {columns.map((name, i) => (
                  <th scope="col" className={'col' + i} key={name}>
                    {name}
                  </th>
                ))}
                <th aria-label={t('Open', '打开')} />
              </tr>
            </thead>
            <tbody>
              {filtered.slice(0, limit).map((row) => {
                const names = Object.keys(row.summary?.agents || {})
                const many = names.length > 1,
                  RunIcon = many ? GitBranch : row.total > 3 ? Layers3 : Workflow
                return (
                  <tr key={row.id} onClick={() => navigate('runs', row.id)} className="click-row">
                    <td className="col0">
                      <button className="row-title" title={row.id}>
                        <span className={'run-icon ' + (many ? 'violet' : 'blue')}>
                          <RunIcon size={16} />
                        </span>
                        <span className="row-name">{runLabel(row.label, t)}</span>
                      </button>
                    </td>
                    <td className="col1">
                      <div className="inline" title={names.join(' / ')}>
                        {names[0] ? <AgentTag name={names[0]} /> : '—'}
                        {many && <span className="more-count">+{names.length - 1}</span>}
                      </div>
                    </td>
                    <td className="col2">
                      <Status value={row.status} />
                    </td>
                    <td className="col3">
                      <Pass value={row.summary?.success ?? null} />
                    </td>
                    <td className="col4">
                      {row.completed === row.total ? count(row.total) : row.completed + '/' + row.total}
                    </td>
                    <td className="col5">{duration(row.summary?.mean_ms)}</td>
                    <td className="col6">{money(row.summary?.cost_usd)}</td>
                    <td className="col7 muted" title={row.created}>
                      {stamp(row.created, lang, true)}
                    </td>
                    <td>
                      <ChevronRight size={15} className="subtle" />
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      ) : (
        <Empty icon={Search} title={t('No matching runs', '没有匹配的记录')} />
      )}
      {filtered.length > limit && (
        <div className="more">
          <Button kind="subtle" onClick={() => show(limit + 20)}>
            {t('Load more', '加载更多')}
          </Button>
        </div>
      )}
    </Panel>
  )
}

export function Dashboard() {
  const { finished, runs, t } = useStudio()
  const [period, setPeriod] = useState('10')
  const data = finished.slice(0, Number(period))
  const series = [...data].reverse().map((d) => d.summary)
  const total = sum(series.map((m) => m.count)),
    passed = sum(series.map((m) => m.passed))
  const cost = series.some((m) => m.cost_usd === null) ? null : sum(series.map((m) => m.cost_usd!))
  const avgTime = total ? sum(series.map((m) => m.duration_ms)) / total : 0
  return (
    <div className="stack dashboard">
      <Header
        title={t('Dashboard', '概览')}
        subtitle={t('An overview of agent performance and test results.', '查看智能体表现和测试结果。')}
      >
        {!!data.length && (
          <Select
            aria-label={t('Run range', '运行范围')}
            icon={CalendarDays}
            value={period}
            onChange={(e) => setPeriod(e.target.value)}
          >
            {[5, 10, 25, 50, 100].map((n) => (
              <option key={n} value={n}>
                {t('Last ' + n + ' runs', '最近 ' + n + ' 次')}
              </option>
            ))}
          </Select>
        )}
        <NewButton />
      </Header>
      {data.length ? (
        <>
          <div className="kpis">
            <Kpi
              title={t('Total trials', '总执行次数')}
              value={count(total)}
              icon={Layers3}
              color="violet"
            >
              <Sparkline values={series.map((m) => m.count)} />
            </Kpi>
            <Kpi
              title={t('Pass rate', '通过率')}
              value={pct(passed / total)}
              icon={CircleCheck}
              color="teal"
            >
              <Sparkline values={series.map((m) => m.success)} />
            </Kpi>
            <Kpi
              title={t('Avg. duration', '平均耗时')}
              value={duration(avgTime)}
              icon={Clock3}
              color="blue"
            >
              <Sparkline values={series.map((m) => m.mean_ms)} />
            </Kpi>
            <Kpi
              title={t('Total API cost', 'API 总费用')}
              value={money(cost)}
              icon={Coins}
              color="amber"
            >
              <Sparkline values={series.map((m) => m.cost_usd)} />
            </Kpi>
          </div>
          <div className="dashboard-charts">
            <Trend runs={data} />
            <Outcomes runs={data} />
          </div>
        </>
      ) : null}
      {runs.length ? <RunTable rows={runs.slice(0, 5)} compact /> : <Welcome />}
    </div>
  )
}
