'use client';

import { useLocale } from 'next-intl';
import { useCallback } from 'react';

/** Inline bilingual text for page copy: German first, English second. Shared UI strings live in messages/*.json. */
export function useL() {
  const locale = useLocale();
  return useCallback((de: string, en: string) => (locale === 'en' ? en : de), [locale]);
}
