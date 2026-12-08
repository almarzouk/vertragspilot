import { cookies, headers } from 'next/headers';
import { getRequestConfig } from 'next-intl/server';

export const LOCALES = ['de', 'en'] as const;
export type Locale = (typeof LOCALES)[number];

/** German first. The choice is kept in a technically necessary cookie, so no consent banner is needed. */
export default getRequestConfig(async () => {
  const fromCookie = (await cookies()).get('locale')?.value;
  const fromHeader = (await headers()).get('accept-language')?.toLowerCase().startsWith('en') ? 'en' : 'de';
  const locale: Locale = fromCookie === 'en' || fromCookie === 'de' ? fromCookie : fromHeader;
  return {
    locale,
    timeZone: 'Europe/Berlin',
    messages: (await import(`../messages/${locale}.json`)).default,
  };
});
