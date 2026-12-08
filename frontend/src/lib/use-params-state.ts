'use client';

import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { useCallback } from 'react';

/** Filter state lives in the URL, so lists can be shared and survive a reload. */
export function useParamsState<K extends string>() {
  const sp = useSearchParams();
  const router = useRouter();
  const path = usePathname();
  const get = useCallback((k: K) => sp.get(k) ?? '', [sp]);
  const set = useCallback(
    (patch: Partial<Record<K | 'page', string | number | null>>) => {
      const next = new URLSearchParams(sp.toString());
      for (const [k, v] of Object.entries(patch)) {
        if (v === null || v === undefined || v === '') next.delete(k);
        else next.set(k, String(v));
      }
      if (!('page' in patch)) next.delete('page');
      router.replace(`${path}${next.size ? `?${next}` : ''}`, { scroll: false });
    },
    [sp, router, path],
  );
  return { get, set, page: Number(sp.get('page') ?? 1) || 1 };
}
