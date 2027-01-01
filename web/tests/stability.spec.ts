import { expect, test } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import { readFile } from 'node:fs/promises'
import type { Complete } from '../src/types'

test('distinguish repeatable failures, download all pairs and open the exact non-pass', async ({
  page,
  request,
}) => {
  const runs: Complete[] = await (await request.get('/api/runs')).json()
  const run = runs.find((r) => r.label === 'Core regression')!
  const single = runs.find((r) => r.label === 'Initial baseline')!
  const url = '/api/runs/' + run.id + '/stability'
  const expected = await (await request.get(url)).json()
  expect(expected.groups).toHaveLength(72)
  expect(expected.never_passed).toBe(5)
  expect(expected.flaky).toBe(0)
  const writes: string[] = []
  page.on('request', (req) => {
    if (req.method() !== 'GET') writes.push(req.url())
  })
  await page.goto('/#/runs/' + run.id)
  const panel = page.locator('.repeat-panel')
  await expect(panel.getByRole('heading', { name: 'Repeatability' })).toBeVisible()
  const mixed = panel.getByRole('button', { name: /Mixed verdicts/ })
  await mixed.click()
  await expect(panel.getByRole('status')).toHaveText('No pairs match this filter.')
  await panel.getByRole('button', { name: /Never passed/ }).click()
  await expect(panel.getByRole('listitem')).toHaveCount(5)
  const agents = panel.getByRole('combobox', { name: 'Agent for repeatability' })
  await agents.selectOption('reference')
  await expect(panel.getByRole('listitem')).toHaveCount(0)
  await agents.selectOption('quick')
  const row = panel.getByRole('listitem').filter({ hasText: 'tag-scan' })
  await expect(row).toContainText('100%')
  await expect(row).toContainText('Never passed')
  const [file] = await Promise.all([
    page.waitForEvent('download'),
    panel.getByRole('button', { name: /All repeats/ }).click(),
  ])
  expect(JSON.parse(await readFile(await file.path(), 'utf8'))).toEqual(expected)
  const { violations } = await new AxeBuilder({ page })
    .include('.repeat-panel')
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
    .analyze()
  expect(violations.map((v) => [v.id, v.nodes[0].target, v.nodes[0].failureSummary])).toEqual([])
  await row.getByRole('button', { name: /Non-pass #1/ }).press('Enter')
  // Replay adds the selected event to the route once the trial has loaded.
  await expect(page).toHaveURL(new RegExp('#/traces/' + run.id + '/quick/tag-scan/1/\\d+$'))
  await expect(page.getByLabel('Select trial')).toHaveValue('quick/tag-scan/1')
  await page.goto('/#/runs/' + single.id)
  await expect(page.getByRole('heading', { name: 'Trial results' })).toBeVisible()
  await expect(panel).toHaveCount(0)
  expect(writes).toEqual([])
})

test('fit the repeatability controls at mobile width in Chinese', async ({ page, request }) => {
  const runs: Complete[] = await (await request.get('/api/runs')).json()
  const id = runs.find((r) => r.label === 'Core regression')!.id
  await page.setViewportSize({ width: 375, height: 820 })
  await page.goto('/#/runs/' + id)
  await page.getByRole('button', { name: '切换到中文' }).click()
  const panel = page.locator('.repeat-panel')
  await expect(panel.getByRole('heading', { name: '重复运行诊断' })).toBeVisible()
  await panel.getByRole('button', { name: /从未通过/ }).click()
  await expect(panel.getByRole('listitem')).toHaveCount(5)
  const bounds = await panel.boundingBox()
  expect(bounds!.x + bounds!.width).toBeLessThanOrEqual(375)
  expect(await panel.evaluate((el) => el.scrollWidth - el.clientWidth)).toBeLessThanOrEqual(1)
  await panel.getByRole('button', { name: /未通过 #1.*tag-scan/ }).click()
  await expect(page).toHaveURL(new RegExp('#/traces/' + id + '/quick/tag-scan/1/\\d+$'))
  await expect(page.getByLabel('选择试次')).toHaveValue('quick/tag-scan/1')
})
