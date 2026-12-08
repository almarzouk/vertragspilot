import path from 'node:path';
import { expect, test } from '@playwright/test';
import { login, PRIVATE_PASSWORD, uniqueTitle } from './helpers';

test.skip(!PRIVATE_PASSWORD, 'E2E_PRIVATE_PASSWORD is not set');

/**
 * Main journey from the plan: the owner uploads a software contract, gets suggestions with sources, corrects one field
 * and confirms the rest, sees the auto-renewal risk, submits; the approval chain approves; the notice deadline appears
 * in the calendar.
 */
test('upload, review with sources, risk, approval, deadline in calendar', async ({ page }) => {
  const title = uniqueTitle();
  await login(page, 'einkauf@albrecht.example', PRIVATE_PASSWORD);
  await page.goto('/app/vertraege/neu');
  await page.getByLabel(/Vertragsdatei/).setInputFiles(path.join(__dirname, 'fixtures', 'saas-vertrag.pdf'));
  await page.getByLabel('Titel', { exact: false }).first().fill(title);
  await page.getByLabel('Vertragsart').selectOption({ label: 'Software & IT' });
  await page.getByRole('button', { name: 'Hochladen und auswerten' }).click();

  await expect(page).toHaveURL(/\/pruefung$/);
  await expect(page.getByRole('heading', { name: 'Vorschläge prüfen' })).toBeVisible();
  // Suggestions arrive (the worker or the inline job) with a quote from the document.
  await expect(page.getByText('Nordwind Software GmbH').first()).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText('31.12.2027').first()).toBeVisible();
  await expect(page.locator('mark.citation')).toBeVisible();

  // Correct the jurisdiction, then confirm the rest.
  const juris = page.locator('li', { hasText: 'Gerichtsstand' }).last();
  await juris.getByRole('button', { name: 'Korrigieren' }).click();
  await juris.locator('input').fill('Stuttgart-Feuerbach');
  await juris.getByRole('button', { name: 'Korrektur speichern' }).click();
  await expect(juris.getByText('Korrigiert')).toBeVisible();
  await page.getByRole('button', { name: 'Rest bestätigen' }).click();
  await expect(page.getByText('Alles geprüft')).toBeVisible();

  // Submit for approval.
  await page.getByRole('button', { name: 'Zur Freigabe einreichen' }).click();
  await expect(page).toHaveURL(/tab=freigabe/);
  const contractUrl = page.url().replace(/\?.*$/, '');

  // The auto-renewal risk is flagged with its quote.
  await page.goto(`${contractUrl}?tab=risiken`);
  await expect(page.getByText('Automatische Verlängerung über 12 Monate')).toBeVisible();

  // Approval chain: approver, then legal (software >= 25,000 EUR).
  for (const email of ['freigabe@albrecht.example', 'recht@albrecht.example']) {
    await login(page, email, PRIVATE_PASSWORD);
    await page.goto('/app/freigaben');
    await page.getByRole('link', { name: title }).click();
    await page.getByRole('button', { name: 'Freigeben' }).click();
    await expect(page.getByText('Freigegeben.').first()).toBeVisible();
  }

  // Active now, with the notice deadline in the calendar (send by 30.09.2027 for 31.12.2027 with 3 months).
  await login(page, 'einkauf@albrecht.example', PRIVATE_PASSWORD);
  await page.goto(contractUrl);
  await expect(page.getByText('Aktiv').first()).toBeVisible();
  await page.goto('/app/fristen?range=1100&mine=true');
  const row = page.locator('li', { hasText: title });
  await expect(row).toBeVisible();
  await expect(row.getByText('30.09.2027')).toBeVisible();
});
