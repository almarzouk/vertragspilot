'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useParams } from 'next/navigation';
import { useState } from 'react';
import { PublicShell } from '@/components/chrome';
import { DateText, DateTimeText } from '@/components/shared';
import { Alert, Button, Card, CardHeader, ErrorState, Field, Input, LoadingState, Textarea, useProblemMessage } from '@/components/ui';
import { api } from '@/lib/api';
import { useL } from '@/lib/i18n';
import type { SharedOut } from '@/lib/types';

export default function SharedContract() {
  const { token } = useParams<{ token: string }>();
  const L = useL();
  const qc = useQueryClient();
  const msg = useProblemMessage();
  const q = useQuery({ queryKey: ['shared', token], queryFn: () => api<SharedOut>(`/public/share/${token}`), retry: false });
  const [name, setName] = useState('');
  const [body, setBody] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const [ok, setOk] = useState(false);
  async function send() {
    setErr(null);
    try {
      await api(`/public/share/${token}/comments`, { method: 'POST', body: { name, body } });
      setBody('');
      setOk(true);
      qc.invalidateQueries({ queryKey: ['shared', token] });
    } catch (e) {
      setErr(msg(e));
    }
  }
  return (
    <PublicShell right={<span />}>
      <div className="mx-auto max-w-3xl px-4 py-10">
        {q.isLoading ? <LoadingState /> : q.error || !q.data ? <ErrorState error={q.error} /> : (
          <div className="space-y-6">
            <div>
              <p className="text-sm text-muted">{L(`Geteilt von ${q.data.company}`, `Shared by ${q.data.company}`)}</p>
              <h1 className="text-2xl font-semibold tracking-tight">{q.data.title}</h1>
              <p className="text-sm text-muted">{q.data.reference} · {q.data.type_name} · <DateText value={q.data.start_date} /> – <DateText value={q.data.end_date} /></p>
            </div>
            <Alert tone="info">{L('Sie sehen nur die Eckdaten, die Ihnen freigegeben wurden. Der Link ist gültig bis ', 'You only see the key data shared with you. The link is valid until ')}<DateText value={q.data.expires_at} />.</Alert>
            <Card>
              <CardHeader title={L('Kommentare', 'Comments')} />
              {q.data.comments.length ? (
                <ul className="divide-y divide-line">{q.data.comments.map((c, i) => <li key={i} className="px-5 py-3 text-sm"><p><span className="font-medium">{c.author}</span> <span className="text-xs text-muted"><DateTimeText value={c.created_at} /></span></p><p className="mt-1 whitespace-pre-wrap">{c.body}</p></li>)}</ul>
              ) : <p className="p-5 text-sm text-muted">{L('Noch keine Kommentare.', 'No comments yet.')}</p>}
              <div className="space-y-3 border-t border-line p-5">
                {ok && <Alert tone="success">{L('Danke, Ihr Kommentar wurde übermittelt.', 'Thank you, your comment was sent.')}</Alert>}
                {err && <Alert tone="danger">{err}</Alert>}
                <Field label={L('Ihr Name', 'Your name')} required>{(p) => <Input {...p} value={name} maxLength={120} onChange={(e) => setName(e.target.value)} />}</Field>
                <Field label={L('Kommentar', 'Comment')} required>{(p) => <Textarea {...p} value={body} maxLength={4000} onChange={(e) => setBody(e.target.value)} />}</Field>
                <Button onClick={send} disabled={name.length < 2 || body.length < 2}>{L('Senden', 'Send')}</Button>
                <p className="text-xs text-muted">{L('Ihr Name und Kommentar werden beim Unternehmen gespeichert. Mehr in der Datenschutzerklärung.', 'Your name and comment are stored by the company. See the privacy policy.')}</p>
              </div>
            </Card>
          </div>
        )}
      </div>
    </PublicShell>
  );
}
