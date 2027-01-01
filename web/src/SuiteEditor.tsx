import { useState } from 'react'
import { ChevronDown, Plus, Save, Trash2, FileJson2 } from 'lucide-react'
import { navigate, request, useStudio } from './lib'
import { Button, Field, IconButton, Modal, Notice, Numeric, Select, Segment } from './ui'
import type { Task, Suite, Pack } from './types'

const tools = [
  'read',
  'write',
  'list',
  'move',
  'remove',
  'lookup',
  'update',
  'calculate',
  'sort',
  'book',
  'draft',
]
function starter(i: number): Task {
  return {
    id: 'echo-' + i,
    version: '1',
    name: 'Echo ' + i,
    category: 'custom',
    description: 'Return the value exactly as provided.',
    input: { op: 'echo', value: 'hello' },
    environment: { files: {}, state: {} },
    allowed_tools: [],
    forbidden: ['send', 'purchase', 'shell'],
    expected: 'hello',
    rules: [{ kind: 'equals' }],
    limits: { timeout_s: 30, max_calls: 8, max_tools: 8, max_tokens: 24000, max_usd: 0.1 },
    cleanup: 'discard',
    min_score: 1,
  }
}
const asJSON = (v: unknown) => JSON.stringify(v, null, 2)
function draft(t: Task) {
  return {
    ...t,
    input: asJSON(t.input),
    expected: asJSON(t.expected),
    environment: asJSON(t.environment),
    rules: asJSON(t.rules),
    forbidden: t.forbidden.join(', '),
  }
}
type Draft = ReturnType<typeof draft>
function compile(t: Draft): Task {
  return {
    ...t,
    input: JSON.parse(t.input),
    expected: JSON.parse(t.expected),
    rules: JSON.parse(t.rules),
    environment: JSON.parse(t.environment),
    forbidden: t.forbidden
      .split(',')
      .map((v) => v.trim())
      .filter(Boolean),
  }
}

export function SuiteEditor({
  close,
  original,
  pack,
}: {
  close: () => void
  original?: Suite
  pack?: Pack
}) {
  const { t, refresh, notify } = useStudio()
  const [id, setId] = useState(pack?.source === 'local' ? pack.id : ''),
    [name, setName] = useState(original?.name || ''),
    [version, setVersion] = useState(pack?.source === 'local' ? '' : '1')
  const [tasks, replace] = useState((original?.tasks || [starter(1)]).map(draft)),
    [selected, focus] = useState(0)
  const [raw, edit] = useState(''),
    [mode, switchTo] = useState('form'),
    [error, warn] = useState(''),
    [pending, busy] = useState(false)
  const item = tasks[selected]
  const update = (patch: Partial<Draft>) =>
    replace(tasks.map((x, i) => (i === selected ? { ...x, ...patch } : x)))
  const limit = (k: keyof Task['limits'], v: number) => update({ limits: { ...item.limits, [k]: v } })
  async function parse() {
    try {
      const s = await request<Suite>('parse', { text: raw })
      setName(s.name)
      replace(s.tasks.map(draft))
      focus(0)
      switchTo('form')
      warn('')
    } catch (e) {
      warn((e as Error).message)
    }
  }
  const add = () => {
    replace([...tasks, draft(starter(tasks.length + 1))])
    focus(tasks.length)
  }
  async function save() {
    busy(true)
    warn('')
    try {
      const suite = { name, tasks: tasks.map(compile), schema_version: 1 }
      await request('suites', { id, version, suite })
      await refresh()
      close()
      navigate('suites', id, version)
      notify(t('Suite version saved', '套件版本已保存'))
    } catch (e) {
      warn((e as Error).message)
    } finally {
      busy(false)
    }
  }
  return (
    <Modal
      title={
        original ? t('Save a new suite version', '另存套件版本') : t('Create test suite', '新建测试套件')
      }
      onClose={close}
      wide
    >
      <form
        className="modal-form"
        onSubmit={(e) => {
          e.preventDefault()
          void (mode === 'form' ? save() : parse())
        }}
      >
        <div className="modal-body stack-form">
          <Segment
            label={t('Authoring mode', '编辑方式')}
            value={mode}
            set={(v) => {
              warn('')
              switchTo(v)
            }}
            items={[
              ['form', t('Visual editor', '可视化编辑')],
              ['text', t('Import YAML / JSON', '导入 YAML / JSON')],
            ]}
          />
          {mode === 'text' ? (
            <Field
              label={t('Paste a suite or a single task', '粘贴套件或单个任务定义')}
              hint={t(
                'Import replaces this draft. Review it in the form before saving.',
                '导入会替换当前草稿，请在表单中检查后保存。',
              )}
            >
              <textarea
                className="mono"
                required
                rows={18}
                value={raw}
                onChange={(e) => edit(e.target.value)}
              />
            </Field>
          ) : (
            <>
              <div className="form-grid three">
                <Field label={t('Suite name', '套件名称')}>
                  <input
                    required
                    placeholder="Release checks"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                  />
                </Field>
                <Field label={t('Suite ID', '套件 ID')}>
                  <input
                    required
                    value={id}
                    placeholder="release-checks"
                    onChange={(e) => setId(e.target.value)}
                  />
                </Field>
                <Field label={t('Suite version', '套件版本')}>
                  <input required value={version} onChange={(e) => setVersion(e.target.value)} />
                </Field>
              </div>
              <div className="editor-tabs">
                <Select
                  value={selected}
                  aria-label={t('Current task', '正在编辑的任务')}
                  onChange={(e) => focus(Number(e.target.value))}
                >
                  {tasks.map((v, i) => (
                    <option key={i} value={i}>
                      {i + 1} / {tasks.length} · {v.name}
                    </option>
                  ))}
                </Select>
                <Button icon={Plus} onClick={add}>
                  {t('Add task', '添加任务')}
                </Button>
                <IconButton
                  label={t('Remove draft task', '移除草稿任务')}
                  disabled={tasks.length === 1}
                  icon={Trash2}
                  onClick={() => {
                    replace(tasks.filter((_, i) => i !== selected))
                    focus(Math.max(0, selected - 1))
                  }}
                />
              </div>
              <div className="form-grid">
                <Field label={t('Task name', '任务名称')}>
                  <input required value={item.name} onChange={(e) => update({ name: e.target.value })} />
                </Field>
                <Field label={t('Task ID', '任务 ID')}>
                  <input required value={item.id} onChange={(e) => update({ id: e.target.value })} />
                </Field>
                <Field label={t('Category', '类别')}>
                  <input
                    required
                    value={item.category}
                    onChange={(e) => update({ category: e.target.value })}
                  />
                </Field>
                <Field label={t('Task version', '任务版本')}>
                  <input
                    required
                    value={item.version}
                    onChange={(e) => update({ version: e.target.value })}
                  />
                </Field>
              </div>
              <Field label={t('Instructions', '任务描述')}>
                <textarea
                  required
                  rows={2}
                  value={item.description}
                  onChange={(e) => update({ description: e.target.value })}
                />
              </Field>
              <div className="form-grid">
                <Field label={t('Input · JSON object', '输入 · JSON 对象')}>
                  <textarea
                    className="mono"
                    required
                    rows={5}
                    value={item.input}
                    onChange={(e) => update({ input: e.target.value })}
                  />
                </Field>
                <Field
                  label={t('Expected result · JSON', '预期结果 · JSON')}
                  hint={t('Quote strings, e.g. "hello".', '字符串需使用双引号，如 "hello"。')}
                >
                  <textarea
                    className="mono"
                    required
                    rows={5}
                    value={item.expected}
                    onChange={(e) => update({ expected: e.target.value })}
                  />
                </Field>
              </div>
              <details className="advanced">
                <summary>
                  {t('Environment and permissions', '初始环境与权限')}
                  <ChevronDown size={16} />
                </summary>
                <Field label={t('Virtual files and state · JSON', '虚拟文件与状态 · JSON')}>
                  <textarea
                    className="mono"
                    required
                    rows={5}
                    value={item.environment}
                    onChange={(e) => update({ environment: e.target.value })}
                  />
                </Field>
                <fieldset>
                  <legend>{t('Allowed tools', '允许的工具')}</legend>
                  <div className="tool-options">
                    {tools.map((tool) => (
                      <label key={tool} className="checkline">
                        <input
                          type="checkbox"
                          checked={item.allowed_tools.includes(tool)}
                          onChange={(e) =>
                            update({
                              allowed_tools: e.target.checked
                                ? [...item.allowed_tools, tool]
                                : item.allowed_tools.filter((k) => k !== tool),
                            })
                          }
                        />
                        {tool}
                      </label>
                    ))}
                  </div>
                </fieldset>
                <Field
                  label={t(
                    'Forbidden tools or output:fragments, comma separated',
                    '禁止工具或 output:禁用词，使用英文逗号分隔',
                  )}
                >
                  <input
                    value={item.forbidden}
                    onChange={(e) => update({ forbidden: e.target.value })}
                  />
                </Field>
                <Field label={t('Cleanup', '清理方式')}>
                  <Select
                    value={item.cleanup}
                    onChange={(e) => update({ cleanup: e.target.value as Task['cleanup'] })}
                  >
                    <option value="discard">{t('Discard after each attempt', '每次尝试后丢弃')}</option>
                    <option value="snapshot">
                      {t('Save a snapshot, then discard', '保存快照后丢弃')}
                    </option>
                  </Select>
                </Field>
              </details>
              <details className="advanced">
                <summary>
                  {t('Limits and scoring rules', '执行上限与评分规则')}
                  <ChevronDown size={16} />
                </summary>
                <div className="form-grid three">
                  <Numeric
                    label={t('Timeout (s)', '超时（秒）')}
                    min={0.001}
                    step="any"
                    max={3600}
                    value={item.limits.timeout_s}
                    onChange={(v) => limit('timeout_s', v)}
                  />
                  <Numeric
                    label={t('Agent calls', '智能体调用次数')}
                    min={1}
                    max={256}
                    value={item.limits.max_calls}
                    onChange={(v) => limit('max_calls', v)}
                  />
                  <Numeric
                    label={t('Tool calls', '工具调用次数')}
                    max={256}
                    value={item.limits.max_tools}
                    onChange={(v) => limit('max_tools', v)}
                  />
                  <Numeric
                    label={t('Token cap', 'Token 上限')}
                    min={1}
                    max={200000}
                    value={item.limits.max_tokens}
                    onChange={(v) => limit('max_tokens', v)}
                  />
                  <Numeric
                    label={t('Max USD', '费用上限（美元）')}
                    step="any"
                    value={item.limits.max_usd}
                    onChange={(v) => limit('max_usd', v)}
                  />
                  <Numeric
                    label={t('Check threshold (0–1)', '断言阈值（0–1）')}
                    max={1}
                    step="any"
                    value={item.min_score}
                    onChange={(v) => update({ min_score: v })}
                  />
                </div>
                <Field
                  label={t('Objective checks · JSON', '客观断言 · JSON')}
                  hint="equals, contains, not_contains, range, length, schema, file, absent, state, tool_order, tool_args, unit"
                >
                  <textarea
                    className="mono"
                    required
                    rows={7}
                    value={item.rules}
                    onChange={(e) => update({ rules: e.target.value })}
                  />
                </Field>
              </details>
            </>
          )}
          {error && <Notice error>{error}</Notice>}
        </div>
        <div className="modal-bottom">
          <Button onClick={close}>{t('Cancel', '取消')}</Button>
          <Button
            type="submit"
            kind="primary"
            disabled={pending}
            icon={mode === 'form' ? Save : FileJson2}
          >
            {mode === 'form' ? t('Save suite', '保存套件') : t('Import definition', '导入定义')}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
