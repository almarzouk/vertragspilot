'use client';

import { useQueryClient } from '@tanstack/react-query';
import { LogIn } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { useTranslations } from 'next-intl';
import { useState } from 'react';
import { api } from '@/lib/api';
import { DEMO_PASSWORD } from '@/lib/demo';
import { Button, useProblemMessage, useToast } from './ui';

/** The demo password is public on purpose: these accounts are read-only in the API. */
export const DEMO_ACCOUNTS = [
  { email: 'demo-verantwortlich@albrecht.example', role: 'owner', company: 'Albrecht Maschinenbau' },
  { email: 'demo-recht@albrecht.example', role: 'legal', company: 'Albrecht Maschinenbau' },
  { email: 'demo-freigabe@albrecht.example', role: 'approver', company: 'Albrecht Maschinenbau' },
  { email: 'demo-gf@albrecht.example', role: 'management', company: 'Albrecht Maschinenbau' },
  { email: 'demo-admin@albrecht.example', role: 'admin', company: 'Albrecht Maschinenbau' },
  { email: 'demo-admin@kessler.example', role: 'admin', company: 'Kessler Logistik' },
] as const;

export function DemoLogins({ compact }: { compact?: boolean }) {
  const t = useTranslations('roles');
  const router = useRouter();
  const qc = useQueryClient();
  const toast = useToast();
  const msg = useProblemMessage();
  const [busy, setBusy] = useState<string | null>(null);

  async function go(email: string) {
    setBusy(email);
    try {
      await api('/auth/login', { method: 'POST', body: { email, password: DEMO_PASSWORD } });
      qc.clear();
      router.push('/app');
    } catch (e) {
      toast(msg(e), 'error');
      setBusy(null);
    }
  }

  return (
    <ul className={compact ? 'grid gap-2' : 'grid gap-2 sm:grid-cols-2 lg:grid-cols-3'}>
      {DEMO_ACCOUNTS.map((a) => (
        <li key={a.email}>
          <Button variant="secondary" className="h-auto w-full justify-between py-2.5 text-left" onClick={() => go(a.email)} loading={busy === a.email} disabled={!!busy}>
            <span>
              <span className="block font-semibold">{t(a.role)}</span>
              <span className="block text-xs font-normal text-muted">{a.company}</span>
            </span>
            <LogIn className="size-4 text-brand-600" aria-hidden />
          </Button>
        </li>
      ))}
    </ul>
  );
}
