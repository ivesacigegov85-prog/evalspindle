import { test, expect } from '@playwright/test'
import type { Page } from '@playwright/test'
import path from 'node:path'
import fs from 'node:fs'

const btn = (p: Page, name: string) => p.getByRole('button', { name, exact: true })
const heading = (p: Page, name: string) => p.getByRole('heading', { name, exact: true, level: 1 })
const shot = async (p: Page, name: string) =>
  p.screenshot({
    path: path.resolve('test-results', 'review', name + '.png'),
    animations: 'disabled',
    fullPage: true,
  })

test('start a comparison, inspect the gate, replay a failed trial and download JSON', async ({
  page,
}) => {
  const unexpected: string[] = []
  page.on('pageerror', (e) => unexpected.push(e.message))
  await page.goto('/')
  await btn(page, 'New run').click()
  await page.getByLabel('Run name').fill('First local comparison')
  await page.getByRole('combobox', { name: 'Test suite' }).selectOption('core@1')
  await page.locator('button.choice').filter({ hasText: 'Quick' }).click()
  await page.getByLabel('Repeats').fill('2')
  await expect(page.locator('.run-estimate')).toContainText('144 trials')
  await shot(page, 'new-run')
  await btn(page, 'Start run').click()
  await expect(heading(page, 'First local comparison')).toBeVisible({ timeout: 20000 })
  await expect(page.locator('.page-head .status')).toHaveText('Completed', { timeout: 25000 })
  await expect(page.locator('.warning')).toContainText('Quick')
  await expect(page.locator('.heat-row')).toHaveCount(2)
  await expect(page.locator('.explorer-match')).toContainText('Reference')
  await page.getByLabel('Mean USD limit per trial').fill('0')
  await page.getByLabel('Minimum pass rate (%)').fill('80')
  await expect(page.locator('.explorer-match')).toContainText('2 eligible')
  await shot(page, 'detail')
  await btn(page, 'Export').click()
  const [download] = await Promise.all([
    page.waitForEvent('download'),
    page.locator('.download-list a').filter({ hasText: 'JSON' }).click(),
  ])
  const report = JSON.parse(fs.readFileSync(await download.path(), 'utf-8'))
  expect(report.results).toHaveLength(144)
  expect(report.comparisons[0].regressions).toContain('tag-scan')
  await btn(page, 'Compare').click()
  await expect(page.locator('.gate-band')).toContainText('5 regressed')
  await page.locator('.config-diff summary').click()
  await expect(page.locator('.config-diff')).toContainText('model')
  await btn(page, 'Regressions').click()
  await expect(page.locator('tbody tr')).toHaveCount(5)
  await btn(page, 'First difference Extract unique issue tags').click()
  const evidence = page.locator('.difference-grid')
  await expect(evidence.locator('.code pre')).toHaveCount(2)
  const payloads = await evidence.locator('.code pre').allTextContents()
  expect(payloads[0]).not.toBe(payloads[1])
  await shot(page, 'difference')
  const focusEvent = (await evidence.locator('.between b').last().textContent())!.split('#').pop()!
  await btn(page, 'Open candidate trace').click()
  await expect(page.locator('.event-detail .between span')).toHaveText('#' + focusEvent)
  await expect(page.locator('.event-detail pre')).toHaveText(payloads[1])
  await page.goBack()
  await expect(page.locator('tbody tr')).toHaveCount(5)
  await btn(page, 'Trace Extract unique issue tags').click()
  await expect(page.locator('.timeline')).toBeVisible()
  const trial = report.results.find(
    (row: { agent: string; task_id: string; trial: number }) =>
      row.agent === 'quick' && row.task_id === 'tag-scan' && row.trial === 1,
  )
  const weighted = Number((trial.score * 100).toFixed(1)) + '%'
  await expect(page.locator('.weighted-score .panel-top > b')).toHaveText(weighted)
  await expect(page.locator('.score-dimensions dt')).toHaveCount(7)
  await expect(page.locator('.score-dimensions > div').last()).toContainText('100%')
  await expect(page.locator('.check-count')).toContainText('passed')
  const post: string[] = []
  page.on('request', (req) => {
    if (req.method() === 'POST') post.push(req.url())
  })
  await btn(page, 'Restart replay').click()
  await expect(page.getByRole('slider')).toHaveValue('0')
  await btn(page, 'Next event').click()
  await expect(page.getByRole('slider')).toHaveValue('1')
  await btn(page, 'Replay').click()
  await expect(page.getByRole('slider')).toHaveValue('2')
  await btn(page, 'Pause').click()
  expect(post).toEqual([])
  expect(unexpected).toEqual([])
})

test('visual authoring, immutable suite, prompt and agent profiles', async ({ page }) => {
  await page.goto('/#/suites')
  await btn(page, 'Create suite').click()
  await page.getByLabel('Suite name').fill('Local proof')
  await page.getByLabel('Suite ID').fill('local-proof')
  await shot(page, 'suite-editor')
  await btn(page, 'Save suite').click()
  await expect(heading(page, 'Local proof')).toBeVisible()
  await btn(page, 'Run suite').click()
  await btn(page, 'Start run').click()
  await expect(page.locator('.page-head .status')).toHaveText('Completed')
  await expect(page.locator('.kpi').nth(1)).toContainText('100%')
  await page.goto('/#/experiments')
  await btn(page, 'New prompt').click()
  await page.getByLabel('Prompt ID').fill('portable')
  await page.getByLabel('Instructions').fill('Normalize case')
  await btn(page, 'Save version').click()
  await expect(page.getByText('portable', { exact: true })).toBeVisible()
  await page.goto('/#/agents')
  await btn(page, 'Add agent').click()
  await page.getByLabel('Agent ID').fill('custom-profile')
  await page.getByLabel('Load saved prompt').selectOption('0')
  await expect(page.getByLabel('Instructions')).toHaveValue('Normalize case')
  await btn(page, 'Save agent').click()
  await expect(page.locator('.agent-card').first()).toContainText('custom-profile')
  await page.goto('/#/experiments')
  await btn(page, 'Test revisions').click()
  await btn(page, 'Start run').click()
  await expect(page.locator('.page-head .status')).toHaveText('Completed')
  await btn(page, 'Compare').click()
  await expect(page.locator('.gate-band')).toContainText('3 improved')
})

test('YAML import, filtering, keyboard navigation and defaults', async ({ page }) => {
  await page.goto('/#/suites')
  await btn(page, 'Create suite').click()
  await btn(page, 'Import YAML / JSON').click()
  await page
    .locator('dialog textarea')
    .fill(
      'id: custom\nname: Imported task\ndescription: Echo this\ninput: {value: apple}\nexpected: apple\n',
    )
  await btn(page, 'Import definition').click()
  await expect(page.getByLabel('Suite name')).toHaveValue('Imported task')
  await page.getByLabel('Suite ID').fill('imported')
  await btn(page, 'Save suite').click()
  await expect(heading(page, 'Imported task')).toBeVisible()
  await page.keyboard.press('Control+k')
  await page.getByPlaceholder('Search pages, runs, suites or agents').fill('Settings')
  await page.keyboard.press('Enter')
  await expect(heading(page, 'Settings')).toBeVisible()
  await page.getByLabel('Concurrency').fill('2')
  await btn(page, 'Save defaults').click()
  await page.goto('/#/runs')
  await btn(page, 'New run').click()
  await expect(page.getByLabel('Concurrency')).toHaveValue('2')
  await page.keyboard.press('Escape')
  await page.getByLabel('Search runs…').fill('Core regression')
  await expect(page.locator('tbody tr')).toHaveCount(1)
  await page.getByLabel('Search runs…').fill('absent')
  await expect(page.getByText('No matching runs')).toBeVisible()
})

test('pause and resume a multi-trial run from the web', async ({ page }) => {
  await page.goto('/')
  await btn(page, 'New run').click()
  await page.getByLabel('Run name').fill('Checkpoint test')
  await page.getByLabel('Repeats').fill('35')
  await page.getByLabel('Concurrency').fill('2')
  await btn(page, 'Start run').click()
  await page.locator('.active-run').getByRole('button', { name: 'Pause' }).click()
  await expect(page.locator('.page-head .status')).toHaveText('Paused', { timeout: 20000 })
  await btn(page, 'Resume').click()
  await btn(page, 'Resume').last().click()
  await expect(page.locator('.page-head .status')).toHaveText('Completed', { timeout: 30000 })
  await expect(page.locator('.kpi').first()).toContainText('350')
})
