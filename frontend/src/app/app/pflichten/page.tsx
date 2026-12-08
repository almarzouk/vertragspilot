'use client';

import { useQuery } from '@tanstack/react-query';
import { Check } from 'lucide-react';
import { Suspense } from 'react';
import { useAction } from '@/components/hooks';
import { ContractLink, DateText, DaysLeft } from '@/components/shared';
import { Button, Card, EmptyState, ErrorState, LoadingState, PageHeader, StatusBadge, Table, Tabs, Td, Th } from '@/components/ui';
import { api } from '@/lib/api';
import { useL } from '@/lib/i18n';
import { useMe } from '@/lib/session';
import type { TaskOut } from '@/lib/types';
import { useParamsState } from '@/lib/use-params-state';

function Tasks() {
  const L = useL();
  const me = useMe();
  const { get, set } = useParamsState<'status' | 'mine'>();
  const status = (get('status') || 'open') as 'open' | 'done';
  const query = { status, mine: get('mine') };
  const q = useQuery({ queryKey: ['obligation-tasks', query], queryFn: () => api<TaskOut[]>('/obligation-tasks', { query }) });
  const done = useAction((id: string) => api(`/obligation-tasks/${id}/done`, { method: 'POST', body: { note: '' } }), { invalidate: [['obligation-tasks'], ['dashboard']], success: L('Als erledigt markiert.', 'Marked as done.') });
  return (
    <>
      <PageHeader title={L('Pflichten', 'Obligations')} description={L('Wiederkehrende Aufgaben aus Verträgen, etwa Berichte anfordern, Versicherungsnachweise prüfen oder Preisanpassungen kontrollieren.', 'Recurring tasks from contracts, such as requesting reports, checking insurance certificates or reviewing price adjustments.')} />
      <div className="mb-4 flex flex-wrap items-center gap-4">
        <Tabs<'open' | 'done'> label="Status" value={status} onChange={(v) => set({ status: v === 'open' ? null : v })} items={[{ value: 'open', label: L('Offen', 'Open') }, { value: 'done', label: L('Erledigt', 'Done') }]} />
        <label className="inline-flex items-center gap-2 text-sm"><input type="checkbox" className="size-4 accent-brand-600" checked={get('mine') === 'true'} onChange={(e) => set({ mine: e.target.checked ? 'true' : null })} />{L('Nur meine', 'Mine only')}</label>
      </div>
      <Card>
        {q.isLoading ? <div className="p-4"><LoadingState /></div> : q.error || !q.data ? <ErrorState error={q.error} retry={() => q.refetch()} /> : q.data.length === 0 ? <EmptyState title={L('Keine Aufgaben', 'No tasks')} /> : (
          <Table caption={L('Pflichten', 'Obligations')}>
            <thead><tr><Th>{L('Fällig', 'Due')}</Th><Th>{L('Aufgabe', 'Task')}</Th><Th>{L('Vertrag', 'Contract')}</Th><Th>{L('Verantwortlich', 'Responsible')}</Th><Th>Status</Th></tr></thead>
            <tbody>
              {q.data.map((t) => (
                <tr key={t.id}>
                  <Td><DateText value={t.due_on} />{t.status === 'open' && <div className="mt-1"><DaysLeft days={t.days_left} /></div>}</Td>
                  <Td className="font-medium">{t.obligation_title}{t.note && <p className="text-xs font-normal text-muted">{t.note}</p>}</Td>
                  <Td><ContractLink id={t.contract_id} title={t.contract_title} /></Td>
                  <Td>{t.responsible_name ?? '–'}</Td>
                  <Td>{t.status === 'open' && !me.data?.is_demo ? <Button size="sm" variant="secondary" onClick={() => done.mutate(t.id)} loading={done.isPending && done.variables === t.id}><Check className="size-4" aria-hidden />{L('Erledigt', 'Done')}</Button> : <StatusBadge status={t.status} />}</Td>
                </tr>
              ))}
            </tbody>
          </Table>
        )}
      </Card>
    </>
  );
}

export default function Page() {
  return <Suspense><Tasks /></Suspense>;
}
