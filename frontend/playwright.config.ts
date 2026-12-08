import { defineConfig, devices } from '@playwright/test';

// The API and the web app are started here unless they already run (local dev).
// CI migrates and seeds a fresh database first (see .github/workflows/ci.yml).
const CI = !!process.env.CI;

export default defineConfig({
  testDir: './e2e',
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  retries: CI ? 1 : 0,
  reporter: CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: 'http://localhost:3870',
    locale: 'de-DE',
    timezoneId: 'Europe/Berlin',
    trace: 'off',
    launchOptions: process.env.PW_CHROMIUM_PATH ? { executablePath: process.env.PW_CHROMIUM_PATH } : undefined,
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    {
      command: CI ? 'JOBS_INLINE=true uv run uvicorn app.main:app --port 8870' : 'uv run uvicorn app.main:app --port 8870',
      cwd: '../api',
      url: 'http://localhost:8870/api/health',
      reuseExistingServer: !CI,
      timeout: 60_000,
    },
    {
      command: 'node scripts/serve-standalone.mjs',
      url: 'http://localhost:3870',
      reuseExistingServer: !CI,
      timeout: 120_000,
    },
  ],
});
