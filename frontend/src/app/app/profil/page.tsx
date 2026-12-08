'use client';

import { useState } from 'react';
import { LocaleSwitcher } from '@/components/chrome';
import { useAction } from '@/components/hooks';
import { KeyValue } from '@/components/shared';
import { Alert, Button, Card, CardHeader, Field, Input, PageHeader } from '@/components/ui';
import { api } from '@/lib/api';
import { useL } from '@/lib/i18n';
import { useMe } from '@/lib/session';
import { useTranslations } from 'next-intl';

export default function Profile() {
  const L = useL();
  const tr = useTranslations('roles');
  const me = useMe();
  const [cur, setCur] = useState('');
  const [next, setNext] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const change = useAction(() => api('/auth/me/password', { method: 'POST', body: { current_password: cur, new_password: next } }), { success: L('Passwort geändert.', 'Password changed.'), onSuccess: () => (setCur(''), setNext('')) });
  const u = me.data;
  if (!u) return null;
  return (
    <>
      <PageHeader title={L('Profil', 'Profile')} />
      <div className="grid max-w-4xl gap-6 lg:grid-cols-2">
        <Card className="p-5">
          <KeyValue items={[[L('Name', 'Name'), u.name], ['E-Mail', u.email], [L('Rolle', 'Role'), tr(u.role)], [L('Abteilung', 'Department'), u.department_name ?? '–'], [L('Unternehmen', 'Company'), u.tenant.name], [L('Sprache', 'Language'), <LocaleSwitcher key="l" />]]} />
        </Card>
        <Card>
          <CardHeader title={L('Passwort ändern', 'Change password')} />
          <form className="space-y-4 p-5" onSubmit={(e) => { e.preventDefault(); if (next.length < 12) { setErr(L('Mindestens 12 Zeichen.', 'At least 12 characters.')); return; } setErr(null); change.mutate(); }}>
            {u.is_demo && <Alert tone="info">{L('Demo-Konten können das Passwort nicht ändern.', 'Demo accounts cannot change the password.')}</Alert>}
            <Field label={L('Aktuelles Passwort', 'Current password')} required>{(p) => <Input {...p} type="password" autoComplete="current-password" value={cur} onChange={(e) => setCur(e.target.value)} />}</Field>
            <Field label={L('Neues Passwort', 'New password')} required error={err ?? undefined} hint={L('Mindestens 12 Zeichen.', 'At least 12 characters.')}>{(p) => <Input {...p} type="password" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} />}</Field>
            <Button type="submit" loading={change.isPending} disabled={u.is_demo}>{L('Ändern', 'Change')}</Button>
          </form>
        </Card>
      </div>
    </>
  );
}
