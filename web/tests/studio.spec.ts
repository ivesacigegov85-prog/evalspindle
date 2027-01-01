import { test, expect } from '@playwright/test'
import type { Page } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import path from 'node:path'

const screenshot = async (page: Page, name: string) => {
  await page.evaluate(() => document.fonts.ready)
  const capture = () =>
    page.screenshot({
      path: path.resolve('test-results', 'review', name + '.png'),
      fullPage: true,
      animations: 'disabled',
    })
  // On an overloaded host Chromium can transiently reject the capture itself.
  // Only repeat that command. Application failures and assertions still fail immediately.
  try {
    await capture()
  } catch (error) {
    if (!String(error).includes('Page.captureScreenshot')) throw error
    await page.evaluate(() => new Promise<void>((done) => requestAnimationFrame(() => done())))
    await capture()
  }
}
const ready = async (page: Page, title: string) => {
  await expect(page.getByRole('heading', { name: title, level: 1, exact: true })).toBeVisible()
}
test('dashboard reads live data, pages render and themes persist', async ({ page, request }) => {
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  await page.goto('/')
  await ready(page, 'Dashboard')
  const runs = await (await request.get('/api/runs')).json()
  const count = runs.slice(0, 10).reduce((v: number, row: { total: number }) => v + row.total, 0)
  await expect(page.locator('.kpi').first()).toContainText(String(count))
  await expect(page.locator('.trend svg.plot')).toBeVisible()
  await screenshot(page, 'dashboard')
  await page.getByRole('button', { name: 'Cost', exact: true }).click()
  await expect(page.getByRole('group', { name: 'API cost' })).toBeVisible()
  await page.getByRole('button', { name: 'Time', exact: true }).click()
  await page.getByLabel('Run range').selectOption('5')
  await expect(page.locator('.trend svg.plot circle')).toHaveCount(5)
  await page.getByRole('button', { name: 'Toggle theme' }).click()
  await page.getByRole('button', { name: '切换到中文' }).click()
  await page.reload()
  await ready(page, '概览')
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  await screenshot(page, 'dashboard-zh-dark')
  await page.getByLabel('Switch to English').click()
  await page.getByRole('button', { name: 'Toggle theme' }).click()
  for (const [key, title] of [
    ['agents', 'Agents'],
    ['suites', 'Test Suites'],
    ['experiments', 'Experiments'],
    ['runs', 'Runs'],
    ['traces', 'Traces'],
    ['compare', 'Compare'],
    ['benchmarks', 'Benchmarks'],
    ['reports', 'Reports'],
    ['settings', 'Settings'],
  ]) {
    await page.locator('aside a[href="#/' + key + '"]').click()
    await ready(page, title)
    await expect(page.locator('.busy')).toHaveCount(0)
    if (key === 'traces') await expect(page.locator('.timeline')).toBeVisible()
    if (key === 'compare') await expect(page.locator('.radar')).toBeVisible()
    await screenshot(page, key)
    await expect(page.locator('main')).not.toContainText('Not Found')
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
      key,
    ).toBeTruthy()
  }
  expect(errors).toEqual([])
})
test('responsive screens fit phones, tablet and compact desktop', async ({ page }) => {
  for (const width of [390, 768, 1280]) {
    await page.setViewportSize({ width, height: 860 })
    await page.goto('/#/dashboard')
    await ready(page, 'Dashboard')
    await screenshot(page, 'dashboard-' + width)
    if (width <= 1000) await page.getByLabel('Open navigation').click()
    await page.getByRole('link', { name: 'Compare', exact: true }).click()
    await expect(page.locator('.radar')).toBeVisible()
    for (const [key, selector] of [
      ['compare', '.radar'],
      ['runs', '.run-table'],
      ['experiments', '.variant'],
      ['traces', '.timeline'],
      ['settings', '.settings-grid'],
      ['agents', '.agent-card'],
      ['suites', 'table'],
      ['benchmarks', '.category-card'],
      ['reports', '.report-row'],
    ]) {
      await page.goto('/#/' + key)
      await expect(page.locator(selector).first()).toBeVisible()
      if (width === 390) await screenshot(page, key + '-phone')
      const over = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
      expect(over, key + ' at ' + width).toBeLessThanOrEqual(1)
    }
  }
})
for (const mode of ['light', 'dark'] as const) {
  test('WCAG audit on all ten screens in ' + mode, async ({ page }) => {
    test.setTimeout(180000)
    await page.goto('/')
    await ready(page, 'Dashboard')
    if (mode === 'dark') {
      await page.getByRole('button', { name: 'Toggle theme' }).click()
      await page.getByRole('button', { name: '切换到中文' }).click()
      await ready(page, '概览')
    }
    const issues: string[] = []
    for (const [key, selector] of [
      ['dashboard', '.trend svg'],
      ['agents', '.agent-card'],
      ['suites', 'table'],
      ['experiments', '.variant'],
      ['runs', '.run-table'],
      ['traces', '.timeline'],
      ['compare', '.brief-grid'],
      ['benchmarks', '.category-card'],
      ['reports', '.report-row'],
      ['settings', '.settings-grid'],
    ]) {
      await page.goto('/#/' + key)
      await expect(page.locator(selector).first()).toBeVisible()
      if (key === 'compare') {
        await page.locator('.projection summary').click()
        await page.locator('.brief-method summary').click()
      }
      await page.evaluate(() => document.fonts.ready)
      if (key === 'traces') {
        const evidence = page.locator('pre[tabindex="0"]').first()
        await expect(evidence).toBeVisible()
        await evidence.focus()
        await expect(evidence).toBeFocused()
        await page.keyboard.press('PageDown')
        await expect.poll(() => evidence.evaluate((el) => el.scrollTop)).toBeGreaterThan(0)
      }
      const { violations } = await new AxeBuilder({ page })
        .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
        .analyze()
      for (const v of violations) {
        issues.push(
          [
            key,
            v.id,
            v.impact,
            v.nodes.length,
            ...v.nodes.slice(0, 2).map((n) => n.target.join(' ') + ' ' + n.failureSummary),
          ].join(' · '),
        )
      }
    }
    expect(issues).toEqual([])
  })
}
