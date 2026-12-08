'use client';

import { useQuery } from '@tanstack/react-query';
import { Trash2 } from 'lucide-react';
import { useParams } from 'next/navigation';
import { useState } from 'react';
import { useAction } from '@/components/hooks';
import { ContractLink, DateText, KeyValue, Money } from '@/components/shared';
import { Button, Card, CardHeader, EmptyState, ErrorState, Input, LoadingState, Modal, PageHeader, StatusBadge, Table, Td, Th } from '@/components/ui';
import { api } from '@/lib/api';
import { useL } from '@/lib/i18n';
import { can, useMe } from '@/lib/session';
import type { ContactIO, CounterpartyDetail, CounterpartyIn } from '@/lib/types';
import { CounterpartyForm, useKinds } from '@/components/counterparty-form';

export default function CounterpartyPage() {
  const { id } = useParams<{ id: string }>();
  const L = useL();
  const me = useMe();
  const kinds = useKinds();
  const q = useQuery({ queryKey: ['counterparty', id], queryFn: () => api<CounterpartyDetail>(`/counterparties/${id}`) });
  const [edit, setEdit] = useState<CounterpartyIn | null>(null);
  const [contact, setContact] = useState<ContactIO>({ name: '', role: '', email: '', phone: '' });
  const inv = [['counterparty', id], ['counterparties']];
  const save = useAction(() => api(`/counterparties/${id}`, { method: 'PUT', body: edit }), { invalidate: inv, onSuccess: () => setEdit(null) });
  const addContact = useAction(() => api(`/counterparties/${id}/contacts`, { method: 'POST', body: { ...contact, email: contact.email || null } }), { invalidate: inv, onSuccess: () => setContact({ name: '', role: '', email: '', phone: '' }) });
  const delContact = useAction((cid: string) => api(`/counterparties/${id}/contacts/${cid}`, { method: 'DELETE' }), { invalidate: inv });
  if (q.isLoading) return <LoadingState rows={6} />;
  if (q.error || !q.data) return <ErrorState error={q.error} retry={() => q.refetch()} />;
  const c = q.data;
  const editable = can.manageCounterparties(me.data?.role);
  return (
    <>
      <PageHeader back={{ href: '/app/vertragspartner', label: L('Vertragspartner', 'Counterparties') }} title={c.name} description={kinds[c.kind ?? 'other']}
        actions={editable && <Button variant="secondary" onClick={() => setEdit({ name: c.name, kind: c.kind, street: c.street, postal_code: c.postal_code, city: c.city, country: c.country, vat_id: c.vat_id, notes: c.notes })}>{L('Bearbeiten', 'Edit')}</Button>} />
      <div className="grid gap-6 xl:grid-cols-[1fr_2fr]">
        <div className="space-y-6">
          <Card className="p-5">
            <KeyValue items={[
              [L('Anschrift', 'Address'), <span key="a">{c.street}<br />{c.postal_code} {c.city} {c.country}</span>],
              [L('USt-IdNr.', 'VAT ID'), c.vat_id || '–'],
              [L('Verträge', 'Contracts'), c.contract_count ?? 0],
              [L('Jahreswert aktiv', 'Active yearly value'), <Money key="m" cents={c.total_value_cents ?? 0} />],
            ]} />
          </Card>
          <Card>
            <CardHeader title={L('Ansprechpersonen', 'Contacts')} />
            {c.contacts?.length ? (
              <ul className="divide-y divide-line text-sm">
                {c.contacts.map((p) => (
                  <li key={p.id} className="flex items-start justify-between gap-2 px-5 py-3">
                    <div><p className="font-medium">{p.name}</p><p className="text-muted">{p.role}</p><p className="text-muted">{p.email} {p.phone && `· ${p.phone}`}</p></div>
                    {editable && <button onClick={() => delContact.mutate(p.id!)} className="rounded-md p-1.5 text-danger hover:bg-red-50" aria-label={L(`${p.name} entfernen`, `Remove ${p.name}`)}><Trash2 className="size-4" aria-hidden /></button>}
                  </li>
                ))}
              </ul>
            ) : <p className="p-5 text-sm text-muted">{L('Keine Ansprechpersonen', 'No contacts')}</p>}
            {editable && (
              <div className="grid gap-2 border-t border-line p-5">
                <Input placeholder="Name" aria-label="Name" value={contact.name} onChange={(e) => setContact({ ...contact, name: e.target.value })} />
                <Input placeholder={L('Funktion', 'Role')} aria-label={L('Funktion', 'Role')} value={contact.role} onChange={(e) => setContact({ ...contact, role: e.target.value })} />
                <Input placeholder="E-Mail" aria-label="E-Mail" type="email" value={contact.email ?? ''} onChange={(e) => setContact({ ...contact, email: e.target.value })} />
                <Input placeholder={L('Telefon', 'Phone')} aria-label={L('Telefon', 'Phone')} value={contact.phone} onChange={(e) => setContact({ ...contact, phone: e.target.value })} />
                <Button size="sm" onClick={() => addContact.mutate()} disabled={contact.name.length < 2} loading={addContact.isPending}>{L('Hinzufügen', 'Add')}</Button>
              </div>
            )}
          </Card>
        </div>
        <Card>
          <CardHeader title={L('Verträge', 'Contracts')} />
          {c.contracts?.length ? (
            <Table caption={L('Verträge', 'Contracts')}>
              <thead><tr><Th>{L('Vertrag', 'Contract')}</Th><Th>Status</Th><Th>{L('Ende', 'End')}</Th><Th className="text-right">{L('Wert', 'Value')}</Th></tr></thead>
              <tbody>
                {c.contracts.map((x) => (
                  <tr key={x.id}><Td><ContractLink id={x.id} title={x.title} reference={x.reference} /></Td><Td><StatusBadge status={x.status} /></Td><Td><DateText value={x.end_date} /></Td><Td className="text-right"><Money cents={x.value_cents} per={x.value_period} /></Td></tr>
                ))}
              </tbody>
            </Table>
          ) : <EmptyState title={L('Keine sichtbaren Verträge', 'No visible contracts')} />}
        </Card>
      </div>
      <Modal open={!!edit} onClose={() => setEdit(null)} title={L('Partner bearbeiten', 'Edit counterparty')} footer={<><Button variant="secondary" onClick={() => setEdit(null)}>{L('Abbrechen', 'Cancel')}</Button><Button onClick={() => save.mutate()} loading={save.isPending}>{L('Speichern', 'Save')}</Button></>}>
        {edit && <CounterpartyForm value={edit} onChange={setEdit} />}
      </Modal>
    </>
  );
}
