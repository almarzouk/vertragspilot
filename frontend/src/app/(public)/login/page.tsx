'use client';

import { useQueryClient } from '@tanstack/react-query';
import { useRouter, useSearchParams } from 'next/navigation';
import { Suspense, useState, type FormEvent } from 'react';
import { DEMO } from '@/components/chrome';
import { DemoLogins } from '@/components/demo-logins';
import { Alert, Button, Card, Field, Input, useProblemMessage } from '@/components/ui';
import { api } from '@/lib/api';
import { DEMO_PASSWORD } from '@/lib/demo';
import { useL } from '@/lib/i18n';

function LoginForm() {
  const L = useL();
  const router = useRouter();
  const params = useSearchParams();
  const qc = useQueryClient();
  const msg = useProblemMessage();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!email.includes('@') || !password) {
      setError(L('Bitte E-Mail-Adresse und Passwort eingeben.', 'Please enter email and password.'));
      return;
    }
    setError(null);
    setBusy(true);
    try {
      await api('/auth/login', { method: 'POST', body: { email, password } });
      qc.clear();
      const next = params.get('next');
      router.push(next && next.startsWith('/app') ? next : '/app');
    } catch (err) {
      setError(msg(err));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate className="space-y-4">
      {error && <Alert tone="danger">{error}</Alert>}
      <Field label={L('E-Mail-Adresse', 'Email')} required>
        {(p) => <Input {...p} type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} />}
      </Field>
      <Field label={L('Passwort', 'Password')} required>
        {(p) => <Input {...p} type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />}
      </Field>
      <Button type="submit" className="w-full" size="lg" loading={busy}>
        {L('Anmelden', 'Sign in')}
      </Button>
    </form>
  );
}

export default function LoginPage() {
  const L = useL();
  return (
    <div className="mx-auto grid max-w-5xl gap-8 px-4 py-14 md:grid-cols-2">
      <Card className="p-8">
        <h1 className="text-2xl font-semibold tracking-tight">{L('Anmelden', 'Sign in')}</h1>
        <p className="mt-1 mb-6 text-sm text-muted">{L('Melden Sie sich mit Ihrem Firmenkonto an.', 'Sign in with your company account.')}</p>
        <Suspense>
          <LoginForm />
        </Suspense>
      </Card>
      {DEMO && (
        <div>
          <h2 className="text-lg font-semibold">{L('Demo ausprobieren', 'Try the demo')}</h2>
          <p className="mt-1 mb-4 text-sm text-muted">
            {L(`Ein Klick meldet Sie mit einer Rolle an. Passwort für alle Demo-Konten: ${DEMO_PASSWORD}`, `One click signs you in with a role. Password for all demo accounts: ${DEMO_PASSWORD}`)}
          </p>
          <DemoLogins compact />
          <p className="mt-4 text-xs text-muted">
            {L('Demo-Konten können alles sehen und Fragen stellen, aber nichts ändern. Die Daten werden jede Nacht um 05:10 Uhr zurückgesetzt.', 'Demo accounts can see everything and ask questions, but cannot change anything. Data is reset every night at 05:10 Berlin time.')}
          </p>
        </div>
      )}
    </div>
  );
}
