'use client';

import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { Download, Upload } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { Suspense } from 'react';
import { ContractLink, DateText, Money, Period, useDepartments, useTypeName, useTypes } from '@/components/shared';
import { Badge, Card, EmptyState, ErrorState, Input, LinkButton, LoadingState, PageHeader, Pagination, Select, SeverityBadge, StatusBadge, Table, Td, Th } from '@/components/ui';
import { api } from '@/lib/api';
import { useL } from '@/lib/i18n';
import { can, useMe } from '@/lib/session';
import type { Page_ContractListItem_ } from '@/lib/types';
import { useParamsState } from '@/lib/use-params-state';

const STATUSES = ['draft', 'in_review', 'in_approval', 'active', 'notice_given', 'ended'];

function ContractList() {
  const L = useL();

  const ts = useTranslations('status');
  const me = useMe();
  const { get, set, page } = useParamsState<'q' | 'status' | 'type_id' | 'department_id' | 'mine' | 'risk' | 'sort' | 'expiring_days'>();
  const types = useTypes();
  const depts = useDepartments();
  const typeName = useTypeName();
  const query = { q: get('q'), status: get('status'), type_id: get('type_id'), department_id: get('department_id'), mine: get('mine'), risk: get('risk'),
    sort: get('sort') || '-updated', expiring_days: get('expiring_days'), page, page_size: 25 };
  const q = useQuery({ queryKey: ['contracts', query], queryFn: () => api<Page_ContractListItem_>('/contracts', { query }), placeholderData: keepPreviousData });
  const exportUrl = (f: string) => `/api/v1/contracts/export?fmt=${f}${get('q') ? `&q=${encodeURIComponent(get('q'))}` : ''}${get('status') ? `&status=${get('status')}` : ''}`;

  return (
    <>
      <PageHeader
        title={L('Verträge', 'Contracts')}
        description={L('Alle Verträge, die Sie sehen dürfen. Filter bleiben in der Adresse erhalten.', 'All contracts you may see. Filters stay in the address.')}
        actions={
          <>
            <a href={exportUrl('xlsx')} className="inline-flex h-10 items-center gap-2 rounded-lg border border-line bg-white px-4 text-sm font-medium shadow-sm hover:bg-surface">
              <Download className="size-4" aria-hidden /> Excel
            </a>
            <a href={exportUrl('csv')} className="inline-flex h-10 items-center gap-2 rounded-lg border border-line bg-white px-4 text-sm font-medium shadow-sm hover:bg-surface">
              <Download className="size-4" aria-hidden /> CSV
            </a>
            {can.createContract(me.data?.role) && (
              <LinkButton href="/app/vertraege/neu">
                <Upload className="size-4" aria-hidden /> {L('Hochladen', 'Upload')}
              </LinkButton>
            )}
          </>
        }
      />
      <Card>
        <div className="grid gap-3 border-b border-line p-4 md:grid-cols-3 xl:grid-cols-6" role="search">
          <label className="xl:col-span-2">
            <span className="sr-only">{L('Suche', 'Search')}</span>
            <Input type="search" placeholder={L('Titel, Aktenzeichen, Partner …', 'Title, reference, counterparty …')} defaultValue={get('q')} onChange={(e) => set({ q: e.target.value })} />
          </label>
          <label>
            <span className="sr-only">Status</span>
            <Select value={get('status')} onChange={(e) => set({ status: e.target.value })}>
              <option value="">{L('Alle Status', 'All statuses')}</option>
              {STATUSES.map((s) => <option key={s} value={s}>{ts(s as 'active')}</option>)}
            </Select>
          </label>
          <label>
            <span className="sr-only">{L('Vertragsart', 'Contract type')}</span>
            <Select value={get('type_id')} onChange={(e) => set({ type_id: e.target.value })}>
              <option value="">{L('Alle Arten', 'All types')}</option>
              {types.data?.map((t) => <option key={t.id} value={t.id}>{typeName(t)}</option>)}
            </Select>
          </label>
          <label>
            <span className="sr-only">{L('Abteilung', 'Department')}</span>
            <Select value={get('department_id')} onChange={(e) => set({ department_id: e.target.value })}>
              <option value="">{L('Alle Abteilungen', 'All departments')}</option>
              {depts.data?.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </Select>
          </label>
          <label>
            <span className="sr-only">{L('Sortierung', 'Sort')}</span>
            <Select value={get('sort') || '-updated'} onChange={(e) => set({ sort: e.target.value })}>
              <option value="-updated">{L('Zuletzt geändert', 'Recently changed')}</option>
              <option value="end_date">{L('Laufzeitende', 'End of term')}</option>
              <option value="-value">{L('Wert absteigend', 'Value, high first')}</option>
              <option value="title">{L('Titel A–Z', 'Title A–Z')}</option>
              <option value="reference">{L('Aktenzeichen', 'Reference')}</option>
            </Select>
          </label>
          <div className="flex flex-wrap items-center gap-3 text-sm md:col-span-3 xl:col-span-6">
            {[
              ['mine', 'true', L('Nur meine', 'Mine only')],
              ['risk', 'high', L('Hohes Risiko', 'High risk')],
              ['expiring_days', '90', L('Frist in 90 Tagen', 'Deadline within 90 days')],
            ].map(([k, v, label]) => (
              <label key={k} className="inline-flex items-center gap-2">
                <input type="checkbox" className="size-4 accent-brand-600" checked={get(k as 'mine') === v} onChange={(e) => set({ [k]: e.target.checked ? v : null })} />
                {label}
              </label>
            ))}
          </div>
        </div>
        {q.isLoading ? (
          <div className="p-4"><LoadingState rows={8} /></div>
        ) : q.error || !q.data ? (
          <ErrorState error={q.error} retry={() => q.refetch()} />
        ) : q.data.items.length === 0 ? (
          <EmptyState title={L('Keine Verträge gefunden', 'No contracts found')} description={L('Passen Sie die Filter an.', 'Adjust the filters.')} />
        ) : (
          <>
            <Table caption={L('Verträge', 'Contracts')}>
              <thead>
                <tr>
                  <Th>{L('Vertrag', 'Contract')}</Th>
                  <Th>{L('Partner', 'Counterparty')}</Th>
                  <Th>Status</Th>
                  <Th>{L('Laufzeitende', 'Term ends')}</Th>
                  <Th>{L('Frist', 'Notice')}</Th>
                  <Th className="text-right">{L('Wert', 'Value')}</Th>
                  <Th>{L('Risiko', 'Risk')}</Th>
                </tr>
              </thead>
              <tbody>
                {q.data.items.map((c) => (
                  <tr key={c.id} className="hover:bg-surface">
                    <Td>
                      <ContractLink id={c.id} title={c.title} />
                      <p className="text-xs text-muted">{c.reference} · {c.type_name} · {c.department_name ?? '–'}</p>
                    </Td>
                    <Td>{c.counterparty_name ?? '–'}</Td>
                    <Td><StatusBadge status={c.status} /></Td>
                    <Td>
                      <DateText value={c.end_date} />
                      {c.auto_renewal_months ? <p className="text-xs text-muted">{L(`+${c.auto_renewal_months} Mon. autom.`, `+${c.auto_renewal_months} mo. auto`)}</p> : null}
                    </Td>
                    <Td>
                      <Period code={c.notice_period} />
                      {c.next_deadline && <p className="text-xs text-muted">{L('bis', 'by')} <DateText value={c.next_deadline} /></p>}
                    </Td>
                    <Td className="text-right"><Money cents={c.value_cents} per={c.value_period} /></Td>
                    <Td>{c.max_risk ? <SeverityBadge severity={c.max_risk} /> : c.open_risks ? <Badge>{c.open_risks}</Badge> : <span className="text-muted">–</span>}</Td>
                  </tr>
                ))}
              </tbody>
            </Table>
            <Pagination page={page} pageSize={25} total={q.data.total} onChange={(p) => set({ page: p })} />
          </>
        )}
      </Card>
    </>
  );
}

export default function Page() {
  return (
    <Suspense>
      <ContractList />
    </Suspense>
  );
}
