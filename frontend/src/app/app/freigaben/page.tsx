'use client';

import { useQuery } from '@tanstack/react-query';
import Link from 'next/link';
import { Suspense } from 'react';
import { DateText, Money } from '@/components/shared';
import { Badge, Card, EmptyState, ErrorState, LoadingState, PageHeader, StatusBadge, Table, Tabs, Td, Th } from '@/components/ui';
import { api } from '@/lib/api';
import { useL } from '@/lib/i18n';
import type { RequestOut } from '@/lib/types';
import { useParamsState } from '@/lib/use-params-state';

type Scope = 'inbox' | 'mine' | 'all';

function Approvals() {
  const L = useL();
  const { get, set } = useParamsState<'scope'>();
  const scope = (get('scope') || 'inbox') as Scope;
  const q = useQuery({ queryKey: ['approvals', scope], queryFn: () => api<RequestOut[]>('/approvals', { query: { scope } }) });
  return (
    <>
      <PageHeader title={L('Freigaben', 'Approvals')} description={L('Vier-Augen-Prinzip: eigene Anträge kann niemand selbst freigeben. Vertretungen werden automatisch berücksichtigt.', 'Four-eyes principle: nobody approves their own request. Deputies are taken into account automatically.')} />
      <div className="mb-4">
        <Tabs<Scope> label={L('Ansicht', 'View')} value={scope} onChange={(v) => set({ scope: v === 'inbox' ? null : v })}
          items={[{ value: 'inbox', label: L('Wartet auf mich', 'Waiting for me') }, { value: 'mine', label: L('Meine Anträge', 'My requests') }, { value: 'all', label: L('Alle', 'All') }]} />
      </div>
      <Card>
        {q.isLoading ? <div className="p-4"><LoadingState /></div> : q.error || !q.data ? <ErrorState error={q.error} retry={() => q.refetch()} /> : q.data.length === 0 ? (
          <EmptyState title={scope === 'inbox' ? L('Nichts zu tun', 'Nothing to do') : L('Keine Freigaben', 'No approvals')} description={scope === 'inbox' ? L('Neue Anträge erscheinen hier und in den Benachrichtigungen.', 'New requests appear here and in notifications.') : undefined} />
        ) : (
          <Table caption={L('Freigaben', 'Approvals')}>
            <thead><tr><Th>{L('Vertrag', 'Contract')}</Th><Th>{L('Ablauf', 'Workflow')}</Th><Th>{L('Schritt', 'Step')}</Th><Th className="text-right">{L('Wert', 'Value')}</Th><Th>{L('Eingereicht', 'Submitted')}</Th><Th>Status</Th></tr></thead>
            <tbody>
              {q.data.map((r) => (
                <tr key={r.id} className="hover:bg-surface">
                  <Td>
                    <Link href={`/app/freigaben/${r.id}`} className="font-medium hover:text-brand-700 hover:underline">{r.contract_title}</Link>
                    <p className="text-xs text-muted">{r.contract_reference}{r.open_risks ? <Badge tone="amber" className="ml-2">{L(`${r.open_risks} Risiken`, `${r.open_risks} risks`)}</Badge> : null}</p>
                  </Td>
                  <Td>{r.workflow_name}</Td>
                  <Td>{r.status === 'pending' ? `${r.current_step} / ${r.steps.length}: ${r.steps[r.current_step - 1]?.name ?? ''}` : '–'}{r.on_behalf_of_name && <p className="text-xs text-muted">{L('Vertretung für', 'Deputy for')} {r.on_behalf_of_name}</p>}</Td>
                  <Td className="text-right"><Money cents={r.value_cents} per={r.value_period} /></Td>
                  <Td><DateText value={r.created_at} /><p className="text-xs text-muted">{r.requested_by_name}</p></Td>
                  <Td><StatusBadge status={r.status} /></Td>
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
  return <Suspense><Approvals /></Suspense>;
}
