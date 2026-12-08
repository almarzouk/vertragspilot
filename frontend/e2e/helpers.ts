import { expect, type Page } from '@playwright/test';
import { DEMO_PASSWORD } from '../src/lib/demo';

export { DEMO_PASSWORD };
/** Writable accounts use the seed password from the environment (never committed). */
export const PRIVATE_PASSWORD = process.env.E2E_PRIVATE_PASSWORD ?? '';

export async function login(page: Page, email: string, password: string) {
  await page.context().clearCookies();
  await page.goto('/login');
  await page.getByLabel('E-Mail-Adresse').fill(email);
  await page.getByLabel(/^Passwort/).fill(password);
  await page.getByRole('button', { name: 'Anmelden', exact: true }).click();
  await expect(page).toHaveURL(/\/app$/);
}

export const uniqueTitle = () => `E2E SaaS-Vertrag ${Date.now().toString(36)}`;
