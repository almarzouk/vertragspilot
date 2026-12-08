'use client';

import { useQuery } from '@tanstack/react-query';
import { AlertTriangle, CalendarClock, ClipboardCheck } from 'lucide-react';
import Link from 'next/link';
import { useState } from 'react';
import { useAction } from '@/components/hooks';
import { DateText, DaysLeft, KeyValue, Money, Period, useDepartments, usePeople } from '@/components/shared';
import { Alert, Button, Card, CardHeader, Field, Input, LinkButton, Modal, Select, SeverityBadge, Textarea } from '@/components/ui';
import { api } from '@/lib/api';
import { useL } from '@/lib/i18n';
import type { ContractDetail, FindingOut } from '@/lib/types';

const LAW: Record<string, [string, string]> = { DE: ['Deutsches Recht', 'German law'], CH: ['Schweizer Recht', 'Swiss law'], AT: ['Österreichisches Recht', 'Austrian law'], GB: ['Englisches Recht', 'English law'], 'US-NY': ['Recht von New York', 'New York law'] };

function EditModal({ c, open, onClose }: { c: ContractDetail; open: boolean; onClose: () => void }) {
  const L = useL();
  const depts = useDepartments();
  const owners = usePeople('owner');
  const [form, setForm] = useState({ title: c.title, description: c.description, cost_center: c.cost_center, department_id: c.department_id ?? '', owner_id: c.owner_id ?? '' });
  const save = useAction(() => api(`/contracts/${c.id}`, { method: 'PATCH', body: { ...form, department_id: form.department_id || null, owner_id: form.owner_id || null } }), {
    invalidate: [['contract', c.id], ['contracts']],
    onSuccess: onClose,
  });
  return (
    <Modal open={open} onClose={onClose} title={L('Vertrag bearbeiten', 'Edit contract')} footer={<><Button variant="secondary" onClick={onClose}>{L('Abbrechen', 'Cancel')}</Button><Button onClick={() => save.mutate()} loading={save.isPending}>{L('Speichern', 'Save')}</Button></>}>
      <div className="space-y-4">
        <Field label={L('Titel', 'Title')} required>{(p) => <Input {...p} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />}</Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={L('Abteilung', 'Department')}>{(p) => <Select {...p} value={form.department_id} onChange={(e) => setForm({ ...form, department_id: e.target.value })}>{depts.data?.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</Select>}</Field>
          <Field label={L('Verantwortlich', 'Owner')}>{(p) => <Select {...p} value={form.owner_id} onChange={(e) => setForm({ ...form, owner_id: e.target.value })}>{c.owner_id && !owners.data?.some((o) => o.id === c.owner_id) && <option value={c.owner_id}>{c.owner_name}</option>}{owners.data?.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}</Select>}</Field>
        </div>
        <Field label={L('Kostenstelle', 'Cost centre')}>{(p) => <Input {...p} value={form.cost_center} maxLength={20} onChange={(e) => setForm({ ...form, cost_center: e.target.value })} />}</Field>
        <Field label={L('Beschreibung', 'Description')}>{(p) => <Textarea {...p} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />}</Field>
        <p className="text-xs text-muted">{L('Laufzeit, Frist und Wert ändern Sie in der Prüfansicht, damit jede Änderung mit Beleg protokolliert wird.', 'Term, notice and value are changed in the review screen, so every change is logged with its source.')}</p>
      </div>
    </Modal>
  );
}

export function Overview({ c }: { c: ContractDetail }) {
  const L = useL();
  const [edit, setEdit] = useState(false);
  const risks = useQuery({ queryKey: ['contract-risks', c.id], queryFn: () => api<FindingOut[]>(`/contracts/${c.id}/risks`) });
  const open = risks.data?.filter((r) => r.status === 'open') ?? [];
  return (
    <div className="grid gap-6 xl:grid-cols-[2fr_1fr]">
      <div className="space-y-6">
        {(c.status === 'draft' || c.status === 'in_review') && (
          <Alert tone="info" title={c.fields_pending ? L(`${c.fields_pending} Vorschläge warten auf Prüfung`, `${c.fields_pending} suggestions await review`) : L('Bereit zur Freigabe', 'Ready for approval')}>
            <div className="mt-2">
              <LinkButton href={`/app/vertraege/${c.id}/pruefung`} size="sm">
                <ClipboardCheck className="size-4" aria-hidden /> {L('Zur Prüfansicht', 'Open review')}
              </LinkButton>
            </div>
          </Alert>
        )}
        <Card>
          <CardHeader title={L('Vertragsdaten', 'Contract data')} action={c.can_edit && <Button size="sm" variant="secondary" onClick={() => setEdit(true)}>{L('Bearbeiten', 'Edit')}</Button>} />
          <div className="p-5">
            <KeyValue
              items={[
                [L('Vertragspartner', 'Counterparty'), c.counterparty_id ? <Link className="text-brand-700 hover:underline" href={`/app/vertragspartner/${c.counterparty_id}`}>{c.counterparty_name}</Link> : '–'],
                [L('Vertragsart', 'Type'), c.type_name ?? '–'],
                [L('Abteilung', 'Department'), `${c.department_name ?? '–'}${c.cost_center ? ` · KSt ${c.cost_center}` : ''}`],
                [L('Verantwortlich', 'Owner'), c.owner_name ?? '–'],
                [L("Laufzeit", "Term"), <span key="t"><DateText value={c.start_date} /> – <DateText value={c.end_date} /></span>],
                [L("Kündigungsfrist", "Notice period"), <Period key="n" code={c.notice_period} />],
                [L('Automatische Verlängerung', 'Automatic renewal'), c.auto_renewal_months ? L(`um ${c.auto_renewal_months} Monate`, `by ${c.auto_renewal_months} months`) : L('Nein', 'No')],
                [L('Wert', 'Value'), <Money key="v" cents={c.value_cents} per={c.value_period} />],
                [L('Recht und Gerichtsstand', 'Law and jurisdiction'), `${c.governing_law ? L(...(LAW[c.governing_law] ?? [c.governing_law, c.governing_law])) : '–'}${c.jurisdiction ? ` · ${c.jurisdiction}` : ''}`],
                [L("Unterzeichnet am", "Signed on"), <DateText key="s" value={c.signed_on} />],
              ]}
            />
            {c.description && <p className="mt-5 border-t border-line pt-4 text-sm text-muted">{c.description}</p>}
          </div>
        </Card>
      </div>
      <div className="space-y-6">
        <Card>
          <CardHeader title={<span className="inline-flex items-center gap-2"><CalendarClock className="size-4" aria-hidden />{L('Nächste Frist', 'Next deadline')}</span>} />
          <div className="p-5 text-sm">
            {c.deadline ? (
              <>
                <p className="text-2xl font-semibold"><DateText value={c.deadline.send_by} /></p>
                <p className="mt-1"><DaysLeft days={c.deadline.days_left} /></p>
                <p className="mt-3 text-muted">{c.deadline.explanation}</p>
              </>
            ) : (
              <p className="text-muted">{c.status === 'active' ? L('Keine Frist: Laufzeitende oder Kündigungsfrist fehlen.', 'No deadline: end date or notice period missing.') : L('Fristen werden ab dem Status „Aktiv“ überwacht.', 'Deadlines are tracked once the contract is active.')}</p>
            )}
          </div>
        </Card>
        <Card>
          <CardHeader title={<span className="inline-flex items-center gap-2"><AlertTriangle className="size-4" aria-hidden />{L('Offene Risiken', 'Open risks')}</span>} />
          {open.length === 0 ? (
            <p className="p-5 text-sm text-muted">{L('Keine offenen Risiken.', 'No open risks.')}</p>
          ) : (
            <ul className="divide-y divide-line">
              {open.slice(0, 4).map((r) => (
                <li key={r.id} className="px-5 py-3 text-sm">
                  <div className="flex items-center justify-between gap-2"><span className="font-medium">{r.rule_name}</span><SeverityBadge severity={r.severity} /></div>
                  {r.quote && <p className="mt-1 text-xs text-muted">S. {r.page_no}: „{r.quote.slice(0, 140)}“</p>}
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
      {edit && <EditModal c={c} open={edit} onClose={() => setEdit(false)} />}
    </div>
  );
}
