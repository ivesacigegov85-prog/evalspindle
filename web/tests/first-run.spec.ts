import AxeBuilder from '@axe-core/playwright'
import { test, expect } from '@playwright/test'
import path from 'node:path'

test.use({ baseURL: 'http://127.0.0.1:18764' })

test('a blank workspace guides a new developer to an actual failing trace', async ({
  page,
  request,
}) => {
  const opened: string[] = []
  page.on('request', (req) => {
    if (req.method() === 'POST') opened.push(new URL(req.url()).pathname)
  })
  expect(await (await request.get('/api/runs')).json()).toEqual([])
  await page.goto('/')
  const welcome = page.locator('.welcome')
  await expect(welcome).toContainText('Compare local agents')
  await expect(welcome).toContainText('evalspindle init agent-check')
  await expect(page.locator('.kpis')).toHaveCount(0)
  const checkA11y = async () => {
    const { violations } = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
      .analyze()
    expect(violations.map((v) => [v.id, v.nodes[0].target])).toEqual([])
  }
  await checkA11y()
  await page.screenshot({
    path: path.resolve('test-results', 'review', 'welcome.png'),
    animations: 'disabled',
  })
  await page.getByRole('button', { name: '切换到中文' }).click()
  await page.setViewportSize({ width: 360, height: 800 })
  await expect(welcome).toContainText('对比本地智能体')
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360)
  await welcome.getByRole('button', { name: '尝试入门 10 项' }).click()
  await expect(page.locator('.run-estimate')).toContainText('10')
  await page.keyboard.press('Escape')
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.getByLabel('Switch to English').click()
  const button = (name: string) => page.getByRole('button', { name, exact: true })
  await button('Compare local agents').focus()
  await page.keyboard.press('Enter')
  await expect(page.locator('.run-estimate')).toContainText('6 trials')
  await checkA11y()
  expect(opened).toEqual([])
  await button('Start run').click()
  await expect(page.locator('.page-head .status')).toHaveText('Completed')
  await button('Compare').click()
  await expect(page.locator('.gate-band')).toContainText('1 regressed')
  await expect(page.locator('.brief-grid')).toContainText('Limited sample')
  await button('Regressions').click()
  await button('Trace Extract unique issue tags').click()
  await expect(page.locator('.timeline')).toBeVisible()
  await button('Restart replay').click()
  await button('Next event').click()
  await expect(page.getByRole('slider')).toHaveValue('1')
  expect(opened.filter((p) => p === '/api/runs')).toHaveLength(1)
  const history = await (await request.get('/api/runs')).json()
  expect(history).toHaveLength(1)
  expect(history[0].summary.passed).toBe(5)
  expect(history[0].summary.cost_usd).toBe(0)
})
