import { test, expect } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'

test('sensitivity, budget scenarios and both decision downloads use the same recorded runs', async ({
  page,
  request,
}) => {
  const initialRuns = await (await request.get('/api/runs')).json()
  const found = initialRuns.find((r: { label: string }) => r.label === 'Core regression')
  const id = found.id
  const selection = { before: id, after: id, base: 'quick', candidate: 'reference' }
  const scenario = { monthly_trials: 2500, monthly_cap_usd: 0 }
  const input = { ...selection, scenario }
  const expected = await (await request.post('/api/analysis', { data: input })).json()
  const connections = new Set<string>()
  page.on('request', (req) => {
    if (/^https?:/.test(req.url())) connections.add(new URL(req.url()).hostname)
  })
  await page.goto('/#/compare/' + id)
  const brief = page.locator('.brief')
  await expect(brief).toContainText('36 paired')
  await expect(brief).toContainText('95% task mix interval')
  await expect(brief.locator('.brief-tag')).toHaveText('Pass')
  await brief.getByText('Monthly cost scenario', { exact: true }).click()
  await brief.getByLabel('Trials per month').fill('2500')
  await brief.getByLabel('Monthly cap in USD (optional)').fill('0')
  await expect(brief.getByText('Download brief')).toBeDisabled()
  await brief.getByRole('button', { name: 'Calculate' }).click()
  await expect(brief.locator('.projected')).toContainText('2,500 trials per month')
  await expect(brief.getByText('Within cap')).toHaveCount(2)
  await page.screenshot({
    path: path.resolve('test-results', 'review', 'decision.png'),
    animations: 'disabled',
    fullPage: true,
  })
  const getFile = async (name: string) => {
    const [download] = await Promise.all([
      page.waitForEvent('download'),
      brief.getByRole('button', { name, exact: true }).click(),
    ])
    return fs.readFileSync(await download.path(), 'utf8')
  }
  const json = JSON.parse(await getFile('Download decision JSON'))
  expect(json).toEqual(expected)
  expect(json.candidate.monthly_usd).toBe(0)
  expect(json.improvements).toHaveLength(5)
  expect(await getFile('Download brief')).toEqual(
    await (await request.post('/api/analysis?fmt=markdown', { data: input })).text(),
  )
  await brief.getByRole('button', { name: 'Clear' }).click()
  await expect(brief.locator('.projected')).toHaveCount(0)
  await page.getByLabel('Candidate agent').selectOption('quick')
  await expect(brief).toContainText('Choose another run or agent')
  await page.getByRole('button', { name: '切换到中文' }).click()
  await expect(brief).toContainText('两侧选择相同')
  await page.getByLabel('候选智能体').selectOption('reference')
  await expect(brief.locator('.brief-tag')).toHaveText('通过')
  await page.setViewportSize({ width: 360, height: 840 })
  await brief.getByText('月费用测算').click()
  await brief.getByLabel('每月试次数').fill('200')
  await brief.getByRole('button', { name: '测算' }).click()
  await expect(brief).toContainText('200 次/月')
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth),
  ).toBeLessThanOrEqual(1)
  expect([...connections]).toEqual(['127.0.0.1'])
  const runs = await (await request.get('/api/runs')).json()
  expect(runs).toEqual(initialRuns)
})
