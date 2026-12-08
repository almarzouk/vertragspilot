'use client';

import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useTranslations } from 'next-intl';
import { useProblemMessage, useToast } from './ui';

/**
 * Standard write action: shows a toast on success or failure and refreshes
 * the given query keys. Demo accounts get the API's read-only message.
 */
export function useAction<TVars = void, TRes = unknown>(fn: (v: TVars) => Promise<TRes>, opts: { success?: string; invalidate?: unknown[][]; onSuccess?: (r: TRes, v: TVars) => void } = {}) {
  const qc = useQueryClient();
  const toast = useToast();
  const msg = useProblemMessage();
  const t = useTranslations('common');
  return useMutation({
    mutationFn: fn,
    onSuccess: async (r, v) => {
      for (const k of opts.invalidate ?? []) await qc.invalidateQueries({ queryKey: k });
      toast(opts.success ?? t('saved'));
      opts.onSuccess?.(r, v);
    },
    onError: (e) => toast(msg(e), 'error'),
  });
}
