import type { Metadata, Viewport } from 'next';
import { NextIntlClientProvider } from 'next-intl';
import { getLocale, getTranslations } from 'next-intl/server';
import { DemoBanner } from '@/components/chrome';
import { Providers } from '@/components/providers';
import './globals.css';

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations('meta');
  return {
    title: { default: 'VertragsPilot', template: '%s · VertragsPilot' },
    description: t('description'),
    robots: process.env.NEXT_PUBLIC_DEMO_MODE === 'true' ? { index: false, follow: false } : undefined,
  };
}

export const viewport: Viewport = { themeColor: '#0f6e68' };

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const locale = await getLocale();
  const t = await getTranslations('chrome');
  return (
    <html lang={locale}>
      <body className="min-h-screen">
        <a href="#main" className="skip-link">
          {t('skipToContent')}
        </a>
        <NextIntlClientProvider>
          <Providers>
            <DemoBanner />
            {children}
          </Providers>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
