import { defineConfig } from '@playwright/test'
import path from 'node:path'

const baseURL = 'http://127.0.0.1:18765'
export default defineConfig({
  testDir: 'tests',
  fullyParallel: false,
  workers: 1,
  forbidOnly: !!process.env.CI,
  retries: 0,
  timeout: 90_000,
  expect: { timeout: 15_000 },
  reporter: 'line',
  use: {
    baseURL,
    locale: 'en-US',
    timezoneId: 'UTC',
    viewport: { width: 1440, height: 960 },
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
  webServer: [18765, 18764].map((port) => ({
    command:
      'python -m uvicorn evalspindle.api.app:from_env --factory --host 127.0.0.1 --port ' +
      port +
      ' --no-access-log',
    env: {
      EVALSPINDLE_DB: path.resolve(
        '.evalspindle',
        'browser-' + port + '-' + process.pid + '-' + Date.now() + '.sqlite3',
      ),
      EVALSPINDLE_DEMO: port === 18765 ? '1' : '0',
      EVALSPINDLE_ALLOW_MODELS: '0',
      PYTHONUTF8: '1',
    },
    url: 'http://127.0.0.1:' + port + '/api/health',
    timeout: 120_000,
    reuseExistingServer: false,
  })),
})
