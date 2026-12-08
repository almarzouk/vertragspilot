'use client';

import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { Plus } from 'lucide-react';
import Link from 'next/link';
import { Suspense, useState } from 'react';
import { useAction } from '@/components/hooks';
import { Money } from '@/components/shared';
import { CounterpartyForm, useKinds } from '@/components/counterparty-form';
import { Button, Card, EmptyState, ErrorState, Input, LoadingState, Modal, PageHeader, Pagination, Select, Table, Td, Th } from '@/components/ui';
import { api } from '@/lib/api';
import { useL } from '@/lib/i18n';
import { can, useMe } from '@/lib/session';
import type { CounterpartyIn, Page_CounterpartyOut_ } from '@/lib/types';
import { useParamsState } from '@/lib/use-params-state';

function List() {
  const L = useL();
  const me = useMe();
  const kinds = useKinds();
  const { get, set, page } = useParamsState<'q' | 'kind'>();
  const query = { q: get('q'), kind: get('kind'), page, page_size: 25 };
  const q = useQuery({ queryKey: ['counterparties', query], queryFn: () => api<Page_CounterpartyOut_>('/counterparties', { query }), placeholderData: keepPreviousData });
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState<CounterpartyIn>({ name: '', kind: 'supplier', country: 'DE' });
  const create = useAction(() => api('/counterparties', { method: 'POST', body: form }), { invalidate: [['counterparties']], onSuccess: () => setOpen(false) });
  return (
    <>
      <PageHeader title={L('Vertragspartner', 'Counterparties')} description={L('Lieferanten, Kunden und Vermieter mit allen zugehörigen Verträgen.', 'Suppliers, customers and landlords with all their contracts.')}
        actions={can.manageCounterparties(me.data?.role) && <Button onClick={() => setOpen(true)}><Plus className="size-4" aria-hidden />{L('Partner anlegen', 'Add counterparty')}</Button>} />
      <Card>
        <div className="grid gap-3 border-b border-line p-4 sm:grid-cols-[1fr_14rem]" role="search">
          <label><span className="sr-only">{L('Suche', 'Search')}</span><Input type="search" defaultValue={get('q')} onChange={(e) => set({ q: e.target.value })} placeholder={L('Name oder Ort', 'Name or city')} /></label>
          <label><span className="sr-only">{L('Art', 'Kind')}</span><Select value={get('kind')} onChange={(e) => set({ kind: e.target.value })}><option value="">{L('Alle Arten', 'All kinds')}</option>{Object.entries(kinds).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select></label>
        </div>
        {q.isLoading ? <div className="p-4"><LoadingState /></div> : q.error || !q.data ? <ErrorState error={q.error} retry={() => q.refetch()} /> : q.data.items.length === 0 ? <EmptyState title={L('Keine Partner gefunden', 'No counterparties found')} /> : (
          <>
            <Table caption={L('Vertragspartner', 'Counterparties')}>
              <thead><tr><Th>Name</Th><Th>{L('Art', 'Kind')}</Th><Th>{L('Ort', 'City')}</Th><Th className="text-right">{L('Verträge', 'Contracts')}</Th><Th className="text-right">{L('Jahreswert aktiv', 'Active yearly value')}</Th></tr></thead>
              <tbody>
                {q.data.items.map((c) => (
                  <tr key={c.id} className="hover:bg-surface">
                    <Td><Link href={`/app/vertragspartner/${c.id}`} className="font-medium hover:text-brand-700 hover:underline">{c.name}</Link></Td>
                    <Td>{kinds[c.kind ?? 'other'] ?? c.kind}</Td>
                    <Td>{[c.postal_code, c.city].filter(Boolean).join(' ')}{c.country && c.country !== 'DE' ? ` (${c.country})` : ''}</Td>
                    <Td className="tabular text-right">{c.contract_count ?? 0}</Td>
                    <Td className="text-right"><Money cents={c.total_value_cents ?? 0} /></Td>
                  </tr>
                ))}
              </tbody>
            </Table>
            <Pagination page={page} pageSize={25} total={q.data.total} onChange={(p) => set({ page: p })} />
          </>
        )}
      </Card>
      <Modal open={open} onClose={() => setOpen(false)} title={L('Partner anlegen', 'Add counterparty')} footer={<><Button variant="secondary" onClick={() => setOpen(false)}>{L('Abbrechen', 'Cancel')}</Button><Button onClick={() => create.mutate()} loading={create.isPending} disabled={form.name.trim().length < 2}>{L('Speichern', 'Save')}</Button></>}>
        <CounterpartyForm value={form} onChange={setForm} />
      </Modal>
    </>
  );
}

export default function Page() {
  return <Suspense><List /></Suspense>;
}
