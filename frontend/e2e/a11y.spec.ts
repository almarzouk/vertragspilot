import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';
import { DEMO_PASSWORD, login } from './helpers';

async function check(page: Page) {
  const r = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze();
  const serious = r.violations.filter((v) => v.impact === 'serious' || v.impact === 'critical');
  expect(serious.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).slice(0, 3).join(', ')}`)).toEqual([]);
}

for (const path of ['/', '/login', '/impressum', '/datenschutz', '/barrierefreiheit']) {
  test(`no serious WCAG 2.1 AA violations on ${path}`, async ({ page }) => {
    await page.goto(path);
    await page.waitForLoadState('networkidle');
    await check(page);
  });
}

test('no serious WCAG violations in the app', async ({ page }) => {
  await login(page, 'demo-recht@albrecht.example', DEMO_PASSWORD);
  for (const path of ['/app', '/app/vertraege', '/app/fristen', '/app/freigaben', '/app/risiken', '/app/pflichten', '/app/fragen', '/app/vertragspartner', '/app/vorlagen', '/app/klauseln', '/app/berichte', '/app/verwaltung']) {
    await page.goto(path);
    await page.waitForLoadState('networkidle');
    await check(page);
  }
  const id = ((await (await page.request.get('/api/v1/contracts?status=active&page_size=1')).json()).items[0].id) as string;
  for (const path of [`/app/vertraege/${id}`, `/app/vertraege/${id}/pruefung`]) {
    await page.goto(path);
    await page.waitForLoadState('networkidle');
    await check(page);
  }
});
