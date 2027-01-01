import { expect, test, type APIRequestContext, type Page } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import path from 'node:path'
import type { Complete, Diff, Report } from '../src/types'

async function examples(request: APIRequestContext) {
  const runs: Complete[] = await (await request.get('/api/runs')).json()
  const get = (label: string) => runs.find((r) => r.label === label)!
  return { core: get('Core regression'), repair: get('Function repair'), orders: get('Order lifecycle') }
}

const rate = (value: number | null) => Number((value! * 100).toFixed(2)) + '%'
const button = (page: Page, name: string) => page.getByRole('button', { name, exact: true })
const fits = async (page: Page) => {
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth),
  ).toBeLessThanOrEqual(1)
}
async function audit(page: Page, selector: string) {
  const { violations } = await new AxeBuilder({ page })
    .include(selector)
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
    .analyze()
  expect(violations.map((v) => [v.id, v.nodes[0].target, v.nodes[0].failureSummary])).toEqual([])
}

test('navigate the task map, inspect an exact repeat and reopen the recorded event without a new run', async ({
  page,
  request,
}) => {
  const { core } = await examples(request)
  const report: Report = await (await request.get('/api/runs/' + core.id + '?lite=true')).json()
  const { tasks } = report.manifest.plan.suite
  const writes: string[] = []
  page.on('request', (req) => {
    if (req.method() !== 'GET') writes.push(req.url())
  })
  // Exercise clipboard denial without changing the computer's clipboard.
  await page.addInitScript(() => Object.defineProperty(navigator, 'clipboard', { value: undefined }))
  await page.goto('/?context=private#/runs/' + core.id)
  await page.getByRole('button', { name: /Copy run ID/ }).click()
  await expect(page.getByRole('textbox', { name: 'Copy run ID' })).toHaveValue(core.id)
  await page.keyboard.press('Escape')
  const heat = page.getByRole('toolbar', { name: 'Task pass rates' })
  const active = heat.getByRole('button', { pressed: true })
  await expect(heat.getByRole('button')).toHaveCount(tasks.length * 2)
  await expect(heat.locator('[tabindex="0"]')).toHaveCount(1)
  await active.focus()
  await page.keyboard.press('ArrowRight')
  await expect(active).toHaveAccessibleName(new RegExp('Quick.*' + tasks[1].id))
  await page.keyboard.press('ArrowDown')
  await expect(active).toHaveAccessibleName(new RegExp('Reference.*' + tasks[1].id))
  await page.keyboard.press('End')
  await expect(active).toHaveAccessibleName(new RegExp(tasks.at(-1)!.id))
  await button(page, 'Next issue').click()
  await expect(active).toBeFocused()
  await expect(page.locator('.heat-detail')).toContainText('0/2 passed')
  await heat.getByRole('button', { name: /Quick.*tag-scan/ }).click()
  await page.getByLabel('Recorded trial').selectOption('2')
  await audit(page, '.task-map')
  await page
    .locator('.task-map')
    .screenshot({ path: path.resolve('test-results', 'review', 'task-map.png') })
  await button(page, 'Open trace').click()
  await expect(page.getByLabel('Select trial')).toHaveValue('quick/tag-scan/2')
  await button(page, 'Restart replay').click()
  await button(page, 'Next event').click()
  const data = await page.locator('.event-detail pre').textContent()
  const sequence = (await page.locator('.event-detail .between span').textContent())!.slice(1)
  await button(page, 'Copy event link').click()
  const link = await page.getByRole('textbox', { name: 'Copy event link' }).inputValue()
  expect(link).toBe(
    new URL(page.url()).origin + '/#/traces/' + core.id + '/quick/tag-scan/2/' + sequence,
  )
  await page.goto(link)
  await expect(page.locator('.event-detail pre')).toHaveText(data!)
  await expect(page.getByRole('slider')).toHaveValue('1')
  await page.getByLabel('Failures only').check()
  await page.getByLabel('Select trial').selectOption('quick/tag-scan/1')
  await expect(page.getByLabel('Failures only')).toBeChecked()
  await expect(page.getByLabel('Select trial')).toHaveValue('quick/tag-scan/1')
  await expect(page.getByLabel('Select trial').locator('option')).toHaveCount(core.summary.failed)
  await page.goto(link.slice(0, link.lastIndexOf('/')) + '/999999')
  await expect(page.getByText('Event not found in this trial')).toBeVisible()
  await button(page, 'Open recorded trial').click()
  await expect(page.locator('.timeline')).toBeVisible()
  await page.goto('/#/traces/' + core.id + '/quick/tag-scan/999999')
  await expect(page.getByText('Trial not found in this run')).toBeVisible()
  await expect(page.locator('.timeline')).toHaveCount(0)
  expect(writes).toEqual([])
})

test('inspect the measured latency tail with a keyboard and copy its event locator', async ({
  page,
  request,
}) => {
  const { core } = await examples(request)
  const report: Report = await (await request.get('/api/runs/' + core.id + '?lite=true')).json()
  const longest = report.results.reduce((a, b) => (a.elapsed_ms < b.elapsed_ms ? b : a))
  const clipboard: string[] = []
  await page.exposeFunction('recordCopy', (value: string) => {
    clipboard.push(value)
  })
  await page.addInitScript(() =>
    Object.defineProperty(navigator, 'clipboard', {
      value: {
        writeText: (text: string) =>
          (window as unknown as { recordCopy: (s: string) => Promise<void> }).recordCopy(text),
      },
    }),
  )
  await page.goto('/#/runs/' + core.id)
  await page.getByRole('button', { name: /Copy run ID/ }).click()
  await expect.poll(() => clipboard[0]).toBe(core.id)
  const histogram = page.getByRole('radiogroup', { name: 'Duration ranges' })
  const bars = histogram.getByRole('radio')
  await expect(bars.last()).toBeChecked()
  const labels = await histogram.locator('label span').allTextContents()
  expect(labels.reduce((n, s) => n + Number(s), 0)).toBe(report.results.length)
  // Native radio groups do not wrap on every engine. Check adjacent moves in both directions.
  await bars.last().focus()
  await page.keyboard.press('ArrowLeft')
  await expect(bars.nth(labels.length - 2)).toBeChecked()
  await page.keyboard.press('ArrowRight')
  await expect(bars.last()).toBeChecked()
  await expect(page.locator('.duration-detail')).toContainText(longest.task_name)
  await audit(page, '.histogram')
  await page
    .locator('.histogram')
    .screenshot({ path: path.resolve('test-results', 'review', 'duration.png') })
  await button(page, 'Slowest trace').click()
  await expect(page.getByLabel('Select trial')).toHaveValue(
    [longest.agent, longest.task_id, longest.trial].join('/'),
  )
  await button(page, 'Copy event link').click()
  await expect.poll(() => clipboard[1]).toBe(page.url())
})

test('compare matched task evidence independently of whole runs and show unavailable costs explicitly', async ({
  page,
  request,
}) => {
  const { core, repair, orders } = await examples(request)
  const selection = { before: core.id, base: 'quick', after: repair.id, candidate: 'reference' }
  const diff: Diff = await (await request.post('/api/compare', { data: selection })).json()
  const quick = core.summary.agents.quick
  expect(diff.success.before).not.toBe(quick.success)
  // Simulate absent provider fields by withholding two values from the measured run.
  await page.route(/\/api\/runs(?:\?.*)?$/, async (route) => {
    const response = await route.fetch()
    const runs: Complete[] = await response.json()
    const stats = runs.find((r) => r.id === core.id)!.summary.agents.quick
    stats.mean_usd = null
    stats.dimensions.cost = null
    await route.fulfill({ response, json: runs })
  })
  await page.goto('/#/compare/' + core.id + '/quick/' + repair.id + '/reference')
  const chart = page.locator('.scatter')
  await expect(chart).toContainText(diff.matched + ' matched tasks')
  await expect(chart.locator('.cost-columns').nth(1)).toContainText(rate(diff.success.before))
  await button(page, 'Full runs').click()
  await expect(chart.locator('.cost-columns').nth(1)).toContainText(rate(quick.success))
  await expect(chart.locator('.unmeasured')).toContainText('Unavailable')
  await expect(chart.locator('.unmeasured')).not.toContainText('$0.00')
  await expect(chart.locator('.cost-columns').nth(2)).toContainText('$0.00')
  await expect(chart.locator('.plot circle').last()).toHaveAttribute('fill', 'var(--green)')
  await button(page, 'Values').click()
  const scores = page.getByRole('table', { name: 'Quality scores for full runs' })
  await expect(scores.locator('tbody tr')).toHaveCount(7)
  await expect(scores.getByRole('row', { name: /Cost/ })).toContainText('Unavailable')
  await expect(scores.getByRole('row', { name: /Completion/ })).toContainText(
    rate(quick.dimensions.completion),
  )
  await page.setViewportSize({ width: 360, height: 820 })
  await fits(page)
  await audit(page, '.quality-profile')
  await page.getByLabel('Baseline run').selectOption(orders.id)
  await expect(chart).toContainText('No matching task versions')
  await expect(chart.locator('svg.plot')).toHaveCount(0)
  await button(page, 'Full runs').click()
  await expect(chart.locator('svg.plot')).toBeVisible()
  await page.goto('/#/compare/missing-run/quick/' + core.id + '/reference')
  await expect(page.getByText('Comparison unavailable')).toBeVisible()
  await expect(page.locator('.gate-band')).toHaveCount(0)
  await expect(page).toHaveURL(/#\/compare\/missing-run\//)
})

test.describe('touch and translated controls', () => {
  test.use({ hasTouch: true, viewport: { width: 360, height: 820 } })
  test('open a specific trace and inspect overlapping points in Chinese dark mode', async ({
    page,
    request,
  }) => {
    const { core } = await examples(request)
    await page.goto('/#/runs/' + core.id)
    await button(page, 'Toggle theme').tap()
    await page.getByRole('button', { name: '切换到中文' }).tap()
    const heat = page.getByRole('toolbar', { name: '任务通过率热力图' })
    await heat.getByRole('button', { name: /Quick.*tag-scan/ }).tap()
    await expect(page.locator('.heat-detail')).toContainText('通过 0/2 次')
    await fits(page)
    await audit(page, '.task-map')
    await page
      .locator('.task-map')
      .screenshot({ path: path.resolve('test-results', 'review', 'task-map-mobile.png') })
    await button(page, '打开轨迹').tap()
    await expect(page.getByLabel('选择试次')).toHaveValue('quick/tag-scan/1')
    await page.goto('/#/compare/' + core.id + '/quick/' + core.id + '/quick')
    const chart = page.locator('.scatter')
    const points = chart.getByRole('button', { name: /Quick/ })
    await expect(points).toHaveCount(2)
    await points.nth(0).tap()
    await expect(points.nth(0)).toHaveAttribute('aria-pressed', 'true')
    await points.nth(1).tap()
    await expect(points.nth(0)).toHaveAttribute('aria-pressed', 'false')
    await expect(points.nth(1)).toHaveAttribute('aria-pressed', 'true')
    await button(page, '数值').tap()
    await expect(page.locator('.profile-values')).toBeVisible()
    await fits(page)
    await audit(page, '.scatter')
    await chart.screenshot({ path: path.resolve('test-results', 'review', 'cost-mobile.png') })
  })
})
