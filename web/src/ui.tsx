import { useEffect, useRef, useState, useId } from 'react'
import type { ReactNode, ButtonHTMLAttributes } from 'react'
import type { LucideIcon } from 'lucide-react'
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Check,
  ChevronDown,
  CircleCheck,
  CircleX,
  Copy,
  Download,
  Inbox,
  LoaderCircle,
  Pause,
  Plus,
  Search,
  Sparkles,
  X,
  Zap,
  Box,
  Layers3,
  Activity,
} from 'lucide-react'
import {
  colorFor,
  download,
  localName,
  navigate,
  pct,
  pretty,
  runLabel,
  short,
  stamp,
  statusName,
  useStudio,
} from './lib'
import type { Brief, Metric, Page } from './types'

export function Button({
  icon: Icon,
  kind = 'secondary',
  children,
  className = '',
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  icon?: LucideIcon
  kind?: 'secondary' | 'primary' | 'subtle' | 'danger'
}) {
  return (
    <button type="button" className={'button ' + kind + ' ' + className} {...props}>
      {Icon && <Icon size={16} strokeWidth={1.9} aria-hidden />}
      {children}
    </button>
  )
}
export function IconButton({
  icon: Icon,
  label,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { icon: LucideIcon; label: string }) {
  return (
    <button type="button" className="icon-btn" aria-label={label} title={label} {...props}>
      <Icon size={18} strokeWidth={1.8} aria-hidden />
    </button>
  )
}
export function Header({
  title,
  subtitle,
  children,
  back,
}: {
  title: string
  subtitle?: ReactNode
  children?: ReactNode
  back?: Page
}) {
  const { t } = useStudio()
  return (
    <div className="page-head">
      <div className="heading">
        {back && (
          <button className="link back" onClick={() => navigate(back)}>
            <ArrowLeft size={15} />
            {t('Back', '返回')}
          </button>
        )}
        <h1>{title}</h1>
        {subtitle && <div className="subtitle">{subtitle}</div>}
      </div>
      <div className="actions">{children}</div>
    </div>
  )
}
export function NewButton() {
  const { newRun, t } = useStudio()
  return (
    <Button kind="primary" icon={Plus} onClick={() => newRun()}>
      {t('New run', '新建运行')}
    </Button>
  )
}
export function Panel({
  title,
  actions,
  children,
  className = '',
  note,
}: {
  title?: ReactNode
  actions?: ReactNode
  children: ReactNode
  className?: string
  note?: ReactNode
}) {
  return (
    <section className={'panel ' + className}>
      {(title || actions) && (
        <div className="panel-top">
          <div>
            <h2>{title}</h2>
            {note && <div className="panel-note">{note}</div>}
          </div>
          {actions}
        </div>
      )}
      {children}
    </section>
  )
}
export function Empty({
  title,
  body,
  action,
  icon: Icon = Inbox,
}: {
  title: string
  body?: string
  action?: ReactNode
  icon?: LucideIcon
}) {
  return (
    <div className="empty">
      <span className="empty-icon">
        <Icon size={24} />
      </span>
      <h3>{title}</h3>
      {body && <p>{body}</p>}
      {action}
    </div>
  )
}
export function Busy({ error }: { error?: string }) {
  const { t } = useStudio()
  return error ? (
    <Notice error>{error}</Notice>
  ) : (
    <div role="status" className="busy">
      <LoaderCircle size={20} className="spin" />
      {t('Loading results…', '正在载入…')}
    </div>
  )
}
export function Notice({ children, error = false }: { children: ReactNode; error?: boolean }) {
  return (
    <div className={'notice' + (error ? ' warning' : '')} role={error ? 'alert' : 'status'}>
      <AlertCircle size={17} />
      <div>{children}</div>
    </div>
  )
}
export function Status({ value }: { value: string }) {
  const { t } = useStudio()
  const Icon =
    value === 'completed' || value === 'passed'
      ? CircleCheck
      : value === 'paused'
        ? Pause
        : value === 'running' || value === 'queued'
          ? LoaderCircle
          : CircleX
  return (
    <span className={'status ' + value}>
      <Icon size={13} aria-hidden />
      {statusName(value, t)}
    </span>
  )
}
export function Pass({ value }: { value: Metric }) {
  return (
    <span className="pass-meter">
      <span className="track">
        <i style={{ width: (value || 0) * 100 + '%' }} />
      </span>
      {pct(value)}
    </span>
  )
}
export function Avatar({ agent, large = false }: { agent: string; large?: boolean }) {
  const color = colorFor(agent)
  const Icon =
    agent === 'reference' ? Sparkles : agent === 'quick' ? Zap : agent === 'legacy' ? Box : Layers3
  return (
    <span aria-hidden className={'avatar ' + color + (large ? ' large' : '')}>
      <Icon size={large ? 21 : 13} strokeWidth={1.9} />
    </span>
  )
}
export function AgentTag({ name }: { name: string }) {
  return (
    <span className="agent-tag">
      <Avatar agent={name} />
      {localName(name)}
    </span>
  )
}
export function Select(props: React.SelectHTMLAttributes<HTMLSelectElement> & { icon?: LucideIcon }) {
  const { icon: Icon, children, className = '', ...rest } = props
  return (
    <span className={'select-wrap ' + (Icon ? 'has-icon ' : '') + className}>
      {Icon && <Icon size={16} className="select-icon" />}
      <select {...rest}>{children}</select>
      <ChevronDown className="caret" size={14} />
    </span>
  )
}
export function Field({
  label,
  children,
  hint,
  className = '',
}: {
  label: ReactNode
  children: ReactNode
  hint?: ReactNode
  className?: string
}) {
  return (
    <label className={'field ' + className}>
      <span>{label}</span>
      {children}
      {hint && <small>{hint}</small>}
    </label>
  )
}
export function Numeric({
  label,
  value,
  onChange,
  min = 0,
  max = 100000,
  step = 1,
}: {
  label: string
  value: number
  onChange: (v: number) => void
  min?: number
  max?: number
  step?: number | string
}) {
  return (
    <Field label={label}>
      <input
        required
        type="number"
        min={min}
        max={max}
        step={step}
        value={Number.isFinite(value) ? value : ''}
        onChange={(e) => onChange(e.currentTarget.valueAsNumber)}
      />
    </Field>
  )
}
export function SearchBox({
  value,
  set,
  placeholder,
}: {
  value: string
  set: (v: string) => void
  placeholder: string
}) {
  return (
    <div className="search-input">
      <Search size={16} />
      <input
        type="search"
        value={value}
        aria-label={placeholder}
        onChange={(e) => set(e.target.value)}
        placeholder={placeholder}
      />
    </div>
  )
}
export function Segment({
  items,
  value,
  set,
  label,
}: {
  items: [string, string][]
  value: string
  set: (v: string) => void
  label: string
}) {
  return (
    <div className="segment" role="group" aria-label={label}>
      {items.map(([key, title]) => (
        <button type="button" key={key} aria-pressed={value === key} onClick={() => set(key)}>
          {title}
        </button>
      ))}
    </div>
  )
}
export function Modal({
  title,
  onClose,
  children,
  wide = false,
}: {
  title: string
  onClose: () => void
  children: ReactNode
  wide?: boolean
}) {
  const ref = useRef<HTMLDialogElement>(null),
    id = useId()
  const { t } = useStudio()
  useEffect(() => {
    const el = ref.current!
    el.showModal()
    const old = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      el.close()
      document.body.style.overflow = old
    }
  }, [])
  return (
    <dialog
      aria-labelledby={id}
      className={wide ? 'wide' : ''}
      ref={ref}
      onCancel={(e) => {
        e.preventDefault()
        onClose()
      }}
      onClick={(e) => {
        if (e.target === ref.current) onClose()
      }}
    >
      <div className="modal-frame">
        <div className="modal-head">
          <h2 id={id}>{title}</h2>
          <IconButton icon={X} label={t('Close', '关闭')} onClick={onClose} />
        </div>
        {children}
      </div>
    </dialog>
  )
}
export function CopyValue({ value }: { value: string }) {
  const { t, notify } = useStudio(),
    [copied, set] = useState(false)
  return (
    <IconButton
      label={copied ? t('Copied', '已复制') : t('Copy', '复制')}
      icon={copied ? Check : Copy}
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(value)
          set(true)
          setTimeout(() => set(false), 1500)
        } catch {
          notify(t('Copy from the text panel', '请从文本框手动复制'))
        }
      }}
    />
  )
}
export function Code({ value, copy = false }: { value: unknown; copy?: boolean }) {
  const pre = useRef<HTMLPreElement>(null)
  const [scrollable, setScrollable] = useState(false)
  const content = pretty(value)
  useEffect(() => {
    const el = pre.current
    if (!el) return
    function check() {
      if (el) setScrollable(el.scrollHeight > el.clientHeight || el.scrollWidth > el.clientWidth)
    }
    check()
    const observer = new ResizeObserver(check)
    observer.observe(el)
    return () => observer.disconnect()
  }, [content])
  return (
    <div className="code">
      {copy && <CopyValue value={content} />}
      <pre ref={pre} tabIndex={scrollable ? 0 : undefined}>
        {content}
      </pre>
    </div>
  )
}
export function RunSelect({
  runs,
  value,
  onChange,
  label,
}: {
  runs: Brief[]
  value: string
  onChange: (id: string) => void
  label?: string
}) {
  const { t, lang } = useStudio()
  return (
    <Select
      icon={Activity}
      aria-label={label || t('Select run', '选择运行')}
      className="run-select"
      value={value}
      onChange={(e) => onChange(e.target.value)}
    >
      {runs.map((r) => (
        <option value={r.id} key={r.id}>
          {runLabel(r.label, t)} · {short(r.id)} · {stamp(r.created, lang)}
        </option>
      ))}
    </Select>
  )
}
export const formatLabels: Record<string, string> = {
  html: 'HTML',
  markdown: 'Markdown',
  json: 'JSON',
  csv: 'CSV',
  junit: 'JUnit XML',
  github: 'GitHub Summary',
}
export function Downloads({ run }: { run: Brief }) {
  const { t, health } = useStudio()
  const [open, set] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    function away(e: Event) {
      if (!ref.current?.contains(e.target as Node)) set(false)
    }
    function esc(e: KeyboardEvent) {
      if (e.key === 'Escape') set(false)
    }
    document.addEventListener('pointerdown', away)
    document.addEventListener('keydown', esc)
    return () => {
      document.removeEventListener('pointerdown', away)
      document.removeEventListener('keydown', esc)
    }
  }, [])
  return (
    <div className="download" ref={ref}>
      <Button icon={Download} aria-expanded={open} onClick={() => set(!open)}>
        {t('Export', '导出')}
        <ChevronDown size={13} />
      </Button>
      {open && (
        <div className="download-list">
          {health.formats.map((f) => (
            <a key={f} onClick={() => set(false)} href={download(run.id, f)} download>
              {formatLabels[f]}
              <Download size={13} />
            </a>
          ))}
        </div>
      )}
    </div>
  )
}
export function AllLink({ page }: { page: Page }) {
  const { t } = useStudio()
  return (
    <button className="link" onClick={() => navigate(page)}>
      {t('View all', '查看全部')}
      <ArrowRight size={14} />
    </button>
  )
}
export function Kpi({
  title,
  value,
  icon: Icon,
  color,
  children,
}: {
  title: string
  value: ReactNode
  icon: LucideIcon
  color: string
  children?: ReactNode
}) {
  return (
    <div className={'kpi panel ' + color}>
      <span className="kpi-label">
        <span className="kpi-icon">
          <Icon size={16} />
        </span>
        {title}
      </span>
      <div className="kpi-data">
        <strong>{value}</strong>
        {children}
      </div>
    </div>
  )
}
export function NoRuns() {
  const { t } = useStudio()
  return (
    <Panel>
      <Empty
        title={t('No runs yet', '还没有运行记录')}
        body={t(
          'Run the Starter 10 suite locally. No keys required.',
          '在本地执行入门 10 项测试，无需密钥。',
        )}
        action={<NewButton />}
      />
    </Panel>
  )
}
