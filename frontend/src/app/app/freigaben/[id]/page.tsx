'use client';

import { useQuery } from '@tanstack/react-query';
import { Check, Undo2, X } from 'lucide-react';
import Link from 'next/link';
import { useParams } from 'next/navigation';
import { useState } from 'react';
import { ApprovalHistory, ApprovalSteps } from '@/components/approval-steps';
import { RiskList } from '@/components/contract/tabs';
import { useAction } from '@/components/hooks';
import { DateTimeText, FieldLabel, FieldValue, Money } from '@/components/shared';
import { Alert, Button, Card, CardHeader, ErrorState, Field, LoadingState, PageHeader, StatusBadge, Textarea } from '@/components/ui';
import { api } from '@/lib/api';
import { useL } from '@/lib/i18n';
import { useMe } from '@/lib/session';
import type { ExtractionOut, FindingOut, RequestOut } from '@/lib/types';

export default function ApprovalDetail() {
  const { id } = useParams<{ id: string }>();
  const L = useL();
  const me = useMe();
  const q = useQuery({ queryKey: ['approval', id], queryFn: () => api<RequestOut>(`/approvals/${id}`) });
  const cid = q.data?.contract_id;
  const ex = useQuery({ queryKey: ['extraction', cid], queryFn: () => api<ExtractionOut>(`/contracts/${cid}/extraction`), enabled: !!cid });
  const risks = useQuery({ queryKey: ['contract-risks', cid], queryFn: () => api<FindingOut[]>(`/contracts/${cid}/risks`), enabled: !!cid });
  const [comment, setComment] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const inv = [['approval', id], ['approvals'], ['dashboard'], ['contract', cid ?? '']];
  const approve = useAction(() => api(`/approvals/${id}/approve`, { method: 'POST', body: { comment } }), { invalidate: inv, success: L('Freigegeben.', 'Approved.'), onSuccess: () => setComment('') });
  const reject = useAction(() => api(`/approvals/${id}/reject`, { method: 'POST', body: { comment } }), { invalidate: inv, success: L('Abgelehnt.', 'Rejected.'), onSuccess: () => setComment('') });
  const withdraw = useAction(() => api(`/approvals/${id}/withdraw`, { method: 'POST' }), { invalidate: inv, success: L('Zurückgezogen.', 'Withdrawn.') });
  if (q.isLoading) return <LoadingState rows={6} />;
  if (q.error || !q.data) return <ErrorState error={q.error} retry={() => q.refetch()} />;
  const r = q.data;
  const pending = r.status === 'pending';
  return (
    <>
      <PageHeader back={{ href: '/app/freigaben', label: L('Freigaben', 'Approvals') }} title={r.contract_title}
        description={<span className="inline-flex flex-wrap items-center gap-2">{r.contract_reference} · {r.workflow_name} <StatusBadge status={r.status} /></span>}
        actions={<Link href={`/app/vertraege/${r.contract_id}`} className="text-sm text-brand-700 hover:underline">{L('Zum Vertrag', 'Open contract')}</Link>} />
      <div className="grid gap-6 xl:grid-cols-[2fr_1fr]">
        <div className="space-y-6">
          <Card>
            <CardHeader title={L('Bestätigte Vertragsdaten', 'Confirmed contract data')} description={<>{L('Wert', 'Value')}: <Money cents={r.value_cents} per={r.value_period} /></>} />
            <dl className="grid gap-x-6 gap-y-3 p-5 text-sm sm:grid-cols-2">
              {ex.data?.fields.map((f) => (
                <div key={f.id}>
                  <dt className="text-muted"><FieldLabel k={f.key} /></dt>
                  <dd className="font-medium"><FieldValue k={f.key} value={f.confirmed_value} />{f.status === 'corrected' && <span className="ml-2 text-xs font-normal text-muted">({L('korrigiert', 'corrected')})</span>}</dd>
                </div>
              ))}
            </dl>
          </Card>
          <Card>
            <CardHeader title={L('Risiken', 'Risks')} />
            {risks.data?.length ? <RiskList rows={risks.data} invalidate={[['contract-risks', r.contract_id]]} /> : <p className="p-5 text-sm text-muted">{L('Keine Risiken gefunden.', 'No risks found.')}</p>}
          </Card>
        </div>
        <div className="space-y-6">
          <Card>
            <CardHeader title={L('Ablauf', 'Steps')} />
            <div className="p-5"><ApprovalSteps steps={r.steps} /></div>
          </Card>
          {pending && r.can_act && (
            <Card className="p-5">
              <h2 className="font-semibold">{L('Ihre Entscheidung', 'Your decision')}</h2>
              {r.on_behalf_of_name && <p className="mt-1 text-sm text-muted">{L(`Sie entscheiden in Vertretung für ${r.on_behalf_of_name}.`, `You decide on behalf of ${r.on_behalf_of_name}.`)}</p>}
              {err && <div className="mt-3"><Alert tone="danger">{err}</Alert></div>}
              <div className="mt-3">
                <Field label={L('Kommentar (bei Ablehnung Pflicht)', 'Comment (required to reject)')}>{(p) => <Textarea {...p} value={comment} onChange={(e) => setComment(e.target.value)} />}</Field>
              </div>
              <div className="mt-3 flex flex-wrap gap-2">
                <Button onClick={() => approve.mutate()} loading={approve.isPending}><Check className="size-4" aria-hidden />{L('Freigeben', 'Approve')}</Button>
                <Button variant="danger" onClick={() => (comment.trim().length < 5 ? setErr(L('Bitte die Ablehnung begründen (mindestens 5 Zeichen).', 'Please give a reason (at least 5 characters).')) : (setErr(null), reject.mutate()))} loading={reject.isPending}><X className="size-4" aria-hidden />{L('Ablehnen', 'Reject')}</Button>
              </div>
            </Card>
          )}
          {pending && !r.can_act && <Alert tone="info">{L('Dieser Schritt wartet auf eine andere Person.', 'This step is waiting for someone else.')}</Alert>}
          {pending && r.requested_by_name === me.data?.name && !me.data?.is_demo && (
            <Button variant="secondary" onClick={() => withdraw.mutate()} loading={withdraw.isPending}><Undo2 className="size-4" aria-hidden />{L('Antrag zurückziehen', 'Withdraw request')}</Button>
          )}
          <Card>
            <CardHeader title={L('Verlauf', 'History')} description={<>{L('Eingereicht', 'Submitted')} <DateTimeText value={r.created_at} /></>} />
            <div className="p-5">{r.message && <p className="mb-3 text-sm">„{r.message}“</p>}<ApprovalHistory actions={r.actions ?? []} /></div>
          </Card>
        </div>
      </div>
    </>
  );
}
