import { expect, test } from '@playwright/test';
import { DEMO_PASSWORD, login, PRIVATE_PASSWORD } from './helpers';

test('signed-out visitors are sent to the login', async ({ page }) => {
  await page.goto('/app/vertraege');
  await expect(page).toHaveURL(/\/login\?next=/);
});

test('API rejects requests without a session', async ({ request }) => {
  const r = await request.get('/api/v1/contracts');
  expect(r.status()).toBe(401);
});

test('an owner cannot open a contract of another department', async ({ page }) => {
  test.skip(!PRIVATE_PASSWORD, 'E2E_PRIVATE_PASSWORD is not set');
  await login(page, 'einkauf@albrecht.example', PRIVATE_PASSWORD);
  const list = await page.request.get('/api/v1/contracts?mine=true&page_size=5');
  const id = (await list.json()).items[0].id as string;
  await login(page, 'it@albrecht.example', PRIVATE_PASSWORD);
  await page.goto(`/app/vertraege/${id}`);
  await expect(page.getByText('Kein Zugriff')).toBeVisible();
  const r = await page.request.get(`/api/v1/contracts/${id}`);
  expect(r.status()).toBe(403);
});

test('another company cannot see the contract at all', async ({ page }) => {
  await login(page, 'demo-recht@albrecht.example', DEMO_PASSWORD);
  const id = ((await (await page.request.get('/api/v1/contracts?page_size=1')).json()).items[0].id) as string;
  await login(page, 'demo-admin@kessler.example', DEMO_PASSWORD);
  const r = await page.request.get(`/api/v1/contracts/${id}`);
  expect(r.status()).toBe(404);
});

test('demo accounts can read and ask, but not write', async ({ page }) => {
  await login(page, 'demo-verantwortlich@albrecht.example', DEMO_PASSWORD);
  await expect(page.getByText('Demo: nur lesen')).toBeVisible();
  const types = await (await page.request.get('/api/v1/contract-types')).json();
  const r = await page.request.post('/api/v1/contracts', {
    data: { title: 'Darf nicht entstehen', type_id: types[0].id },
    headers: { Origin: 'http://localhost:3870' },
  });
  expect(r.status()).toBe(403);
  expect((await r.json()).code).toBe('demo_read_only');

  await page.goto('/app/fragen');
  await page.getByRole('button', { name: 'Welche Verträge verlängern sich automatisch?' }).click();
  await expect(page.getByText('Belegstellen')).toBeVisible();
});
