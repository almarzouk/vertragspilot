'use client';

import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { Download, Plus, Trash2 } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { useState } from 'react';
import { useL } from '@/lib/i18n';
import { api } from '@/lib/api';
import { useParamsState } from '@/lib/use-params-state';
import type { AuditOut, DelegationOut, DepartmentOut, Page_AuditOut_, Page_UserOut_, RuleIn, RuleOut, SettingsIO, StepIO, TypeOut, UserCreated, UserIn, UserOut, WorkflowIn, WorkflowOut } from '@/lib/types';
import { useAction } from './hooks';
import { DateText, DateTimeText, Money, useDepartments, usePeople, useTypeName, useTypes } from './shared';
import { Alert, Badge, Button, Card, CardHeader, Checkbox, ConfirmDialog, EmptyState, ErrorState, Field, Input, LoadingState, Modal, Pagination, Select, SeverityBadge, Table, Td, Textarea, Th } from './ui';

const ROLES = ['legal', 'owner', 'approver', 'management', 'admin'] as const;

export function UsersAdmin() {
  const L = useL();
  const tr = useTranslations('roles');
  const depts = useDepartments();
  const { get, set, page } = useParamsState<'uq' | 'urole' | 'udept'>();
  const query = { q: get('uq'), role: get('urole'), department_id: get('udept'), page, page_size: 25 };
  const q = useQuery({ queryKey: ['users', query], queryFn: () => api<Page_UserOut_>('/users', { query }), placeholderData: keepPreviousData });
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState<UserIn>({ email: '', name: '', role: 'owner', department_id: null });
  const [created, setCreated] = useState<UserCreated | null>(null);
  const [edit, setEdit] = useState<UserOut | null>(null);
  const [anon, setAnon] = useState<UserOut | null>(null);
  const create = useAction(() => api<UserCreated>('/users', { method: 'POST', body: form }), { invalidate: [['users']], onSuccess: (u) => (setCreated(u), setOpen(false)) });
  const patch = useAction(() => api(`/users/${edit!.id}`, { method: 'PATCH', body: { role: edit!.role, department_id: edit!.department_id, is_active: edit!.is_active, name: edit!.name } }), { invalidate: [['users']], onSuccess: () => setEdit(null) });
  const anonymize = useAction(() => api(`/users/${anon!.id}/anonymize`, { method: 'POST' }), { invalidate: [['users']], success: L('Konto anonymisiert.', 'Account anonymised.'), onSuccess: () => setAnon(null) });
  return (
    <Card>
      <CardHeader title={L('Benutzer', 'Users')} action={<Button size="sm" onClick={() => setOpen(true)}><Plus className="size-4" aria-hidden />{L('Benutzer anlegen', 'Add user')}</Button>} />
      {created && <div className="p-4"><Alert tone="success" title={L('Konto angelegt', 'Account created')}>{L('Einmaliges Startpasswort (bitte sicher übergeben):', 'One-time initial password (hand over securely):')} <code className="font-mono">{created.initial_password}</code></Alert></div>}
      <div className="grid gap-3 border-b border-line p-4 sm:grid-cols-3" role="search">
        <label><span className="sr-only">{L('Suche', 'Search')}</span><Input type="search" defaultValue={get('uq')} placeholder={L('Name oder E-Mail', 'Name or email')} onChange={(e) => set({ uq: e.target.value })} /></label>
        <label><span className="sr-only">{L('Rolle', 'Role')}</span><Select value={get('urole')} onChange={(e) => set({ urole: e.target.value })}><option value="">{L('Alle Rollen', 'All roles')}</option>{ROLES.map((r) => <option key={r} value={r}>{tr(r)}</option>)}</Select></label>
        <label><span className="sr-only">{L('Abteilung', 'Department')}</span><Select value={get('udept')} onChange={(e) => set({ udept: e.target.value })}><option value="">{L('Alle Abteilungen', 'All departments')}</option>{depts.data?.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</Select></label>
      </div>
      {q.isLoading ? <div className="p-4"><LoadingState /></div> : q.error || !q.data ? <ErrorState error={q.error} /> : (
        <>
          <Table caption={L('Benutzer', 'Users')}>
            <thead><tr><Th>Name</Th><Th>{L('Rolle', 'Role')}</Th><Th>{L('Abteilung', 'Department')}</Th><Th>{L('Letzte Anmeldung', 'Last sign-in')}</Th><Th><span className="sr-only">{L('Aktionen', 'Actions')}</span></Th></tr></thead>
            <tbody>
              {q.data.items.map((u) => (
                <tr key={u.id}>
                  <Td><p className="font-medium">{u.name} {u.is_demo && <Badge tone="amber">Demo</Badge>} {!u.is_active && <Badge>{L('inaktiv', 'inactive')}</Badge>} {u.anonymized_at && <Badge>{L('anonymisiert', 'anonymised')}</Badge>}</p><p className="text-xs text-muted">{u.email}</p></Td>
                  <Td>{tr(u.role as 'legal')}</Td>
                  <Td>{u.department_name ?? '–'}</Td>
                  <Td><DateText value={u.last_login_at} /></Td>
                  <Td className="whitespace-nowrap">
                    {!u.anonymized_at && <Button size="sm" variant="ghost" onClick={() => setEdit(u)}>{L('Bearbeiten', 'Edit')}</Button>}
                    <a href={`/api/v1/users/${u.id}/export`} className="inline-flex h-8 items-center gap-1 rounded-lg px-2 text-sm hover:bg-brand-50" aria-label={L(`Auskunft für ${u.name} (Art. 15 DSGVO)`, `Data export for ${u.name} (Art. 15 GDPR)`)}><Download className="size-4" aria-hidden />Art. 15</a>
                    {!u.anonymized_at && !u.is_demo && <Button size="sm" variant="ghost" onClick={() => setAnon(u)}>Art. 17</Button>}
                  </Td>
                </tr>
              ))}
            </tbody>
          </Table>
          <Pagination page={page} pageSize={25} total={q.data.total} onChange={(p) => set({ page: p })} />
        </>
      )}
      <Modal open={open} onClose={() => setOpen(false)} title={L('Benutzer anlegen', 'Add user')} footer={<><Button variant="secondary" onClick={() => setOpen(false)}>{L('Abbrechen', 'Cancel')}</Button><Button onClick={() => create.mutate()} loading={create.isPending} disabled={!form.email.includes('@') || form.name.length < 2}>{L('Anlegen', 'Create')}</Button></>}>
        <div className="space-y-4">
          <Field label="Name" required>{(p) => <Input {...p} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />}</Field>
          <Field label="E-Mail" required>{(p) => <Input {...p} type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />}</Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={L('Rolle', 'Role')}>{(p) => <Select {...p} value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as UserIn['role'] })}>{ROLES.map((r) => <option key={r} value={r}>{tr(r)}</option>)}</Select>}</Field>
            <Field label={L('Abteilung', 'Department')}>{(p) => <Select {...p} value={form.department_id ?? ''} onChange={(e) => setForm({ ...form, department_id: e.target.value || null })}><option value="">–</option>{depts.data?.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</Select>}</Field>
          </div>
        </div>
      </Modal>
      <Modal open={!!edit} onClose={() => setEdit(null)} title={L('Benutzer bearbeiten', 'Edit user')} footer={<><Button variant="secondary" onClick={() => setEdit(null)}>{L('Abbrechen', 'Cancel')}</Button><Button onClick={() => patch.mutate()} loading={patch.isPending}>{L('Speichern', 'Save')}</Button></>}>
        {edit && (
          <div className="space-y-4">
            <Field label="Name">{(p) => <Input {...p} value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} />}</Field>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label={L('Rolle', 'Role')}>{(p) => <Select {...p} value={edit.role} onChange={(e) => setEdit({ ...edit, role: e.target.value })}>{ROLES.map((r) => <option key={r} value={r}>{tr(r)}</option>)}</Select>}</Field>
              <Field label={L('Abteilung', 'Department')}>{(p) => <Select {...p} value={edit.department_id ?? ''} onChange={(e) => setEdit({ ...edit, department_id: e.target.value || null })}><option value="">–</option>{depts.data?.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</Select>}</Field>
            </div>
            <Checkbox checked={edit.is_active} onChange={(e) => setEdit({ ...edit, is_active: e.target.checked })} label={L('Konto aktiv', 'Account active')} />
          </div>
        )}
      </Modal>
      <ConfirmDialog open={!!anon} onClose={() => setAnon(null)} onConfirm={() => anonymize.mutate()} loading={anonymize.isPending} danger title={L('Konto anonymisieren?', 'Anonymise account?')} confirmLabel={L('Anonymisieren', 'Anonymise')}>
        {L(`Name und E-Mail von ${anon?.name} werden unwiderruflich entfernt, die Anmeldung gesperrt. Verträge und Protokolle bleiben ohne Personenbezug erhalten (Art. 17 DSGVO).`, `Name and email of ${anon?.name} are removed irreversibly and sign-in is blocked. Contracts and logs remain without personal reference (Art. 17 GDPR).`)}
      </ConfirmDialog>
    </Card>
  );
}

export function DepartmentsAdmin() {
  const L = useL();
  const q = useQuery({ queryKey: ['departments'], queryFn: () => api<DepartmentOut[]>('/departments') });
  const [form, setForm] = useState({ name: '', cost_center: '' });
  const add = useAction(() => api('/departments', { method: 'POST', body: form }), { invalidate: [['departments']], onSuccess: () => setForm({ name: '', cost_center: '' }) });
  const del = useAction((id: string) => api(`/departments/${id}`, { method: 'DELETE' }), { invalidate: [['departments']] });
  return (
    <Card>
      <CardHeader title={L('Abteilungen', 'Departments')} />
      {q.data ? (
        <Table caption={L('Abteilungen', 'Departments')}>
          <thead><tr><Th>Name</Th><Th>{L('Kostenstelle', 'Cost centre')}</Th><Th className="text-right">{L('Personen', 'People')}</Th><Th className="text-right">{L('Verträge', 'Contracts')}</Th><Th><span className="sr-only">{L('Aktionen', 'Actions')}</span></Th></tr></thead>
          <tbody>{q.data.map((d) => (
            <tr key={d.id}><Td className="font-medium">{d.name}</Td><Td>{d.cost_center}</Td><Td className="tabular text-right">{d.user_count}</Td><Td className="tabular text-right">{d.contract_count}</Td>
              <Td>{!d.user_count && !d.contract_count && <button className="rounded-md p-1.5 text-danger hover:bg-red-50" onClick={() => del.mutate(d.id)} aria-label={L(`${d.name} löschen`, `Delete ${d.name}`)}><Trash2 className="size-4" aria-hidden /></button>}</Td></tr>
          ))}</tbody>
        </Table>
      ) : <div className="p-4"><LoadingState /></div>}
      <div className="flex flex-wrap items-end gap-3 border-t border-line p-5">
        <Field label="Name" className="min-w-56 flex-1">{(p) => <Input {...p} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />}</Field>
        <Field label={L('Kostenstelle', 'Cost centre')}>{(p) => <Input {...p} value={form.cost_center} onChange={(e) => setForm({ ...form, cost_center: e.target.value })} />}</Field>
        <Button onClick={() => add.mutate()} disabled={form.name.length < 2} loading={add.isPending}>{L('Hinzufügen', 'Add')}</Button>
      </div>
    </Card>
  );
}

export function TypesAdmin() {
  const L = useL();
  const q = useTypes();
  const [edit, setEdit] = useState<TypeOut | null>(null);
  const save = useAction(() => api(`/contract-types/${edit!.id}`, { method: 'PUT', body: { name_de: edit!.name_de, name_en: edit!.name_en, requires_dpa: edit!.requires_dpa, retention_years: edit!.retention_years } }), { invalidate: [['contract-types']], onSuccess: () => setEdit(null) });
  return (
    <Card>
      <CardHeader title={L('Vertragsarten', 'Contract types')} description={L('Aufbewahrungsfrist und ob eine Auftragsverarbeitung (AVV) erwartet wird.', 'Retention period and whether a data processing agreement is expected.')} />
      {q.data ? (
        <Table caption={L('Vertragsarten', 'Contract types')}>
          <thead><tr><Th>Name</Th><Th>English</Th><Th>AVV</Th><Th>{L('Aufbewahrung', 'Retention')}</Th><Th><span className="sr-only">{L('Aktionen', 'Actions')}</span></Th></tr></thead>
          <tbody>{q.data.map((t) => (
            <tr key={t.id}><Td className="font-medium">{t.name_de}</Td><Td>{t.name_en}</Td><Td>{t.requires_dpa ? L('erwartet', 'expected') : '–'}</Td><Td>{L(`${t.retention_years} Jahre`, `${t.retention_years} years`)}</Td><Td><Button size="sm" variant="ghost" onClick={() => setEdit(t)}>{L('Bearbeiten', 'Edit')}</Button></Td></tr>
          ))}</tbody>
        </Table>
      ) : <div className="p-4"><LoadingState /></div>}
      <Modal open={!!edit} onClose={() => setEdit(null)} title={L('Vertragsart bearbeiten', 'Edit contract type')} footer={<><Button variant="secondary" onClick={() => setEdit(null)}>{L('Abbrechen', 'Cancel')}</Button><Button onClick={() => save.mutate()} loading={save.isPending}>{L('Speichern', 'Save')}</Button></>}>
        {edit && (
          <div className="space-y-4">
            <Field label="Name (DE)">{(p) => <Input {...p} value={edit.name_de} onChange={(e) => setEdit({ ...edit, name_de: e.target.value })} />}</Field>
            <Field label="Name (EN)">{(p) => <Input {...p} value={edit.name_en} onChange={(e) => setEdit({ ...edit, name_en: e.target.value })} />}</Field>
            <Field label={L('Aufbewahrung in Jahren', 'Retention in years')}>{(p) => <Select {...p} value={edit.retention_years} onChange={(e) => setEdit({ ...edit, retention_years: Number(e.target.value) })}><option value={6}>6 (§ 257 Abs. 4 HGB)</option><option value={8}>8</option><option value={10}>10 (§ 147 AO)</option></Select>}</Field>
            <Checkbox checked={edit.requires_dpa} onChange={(e) => setEdit({ ...edit, requires_dpa: e.target.checked })} label={L('Auftragsverarbeitung erwartet (Art. 28 DSGVO)', 'Data processing agreement expected (Art. 28 GDPR)')} />
          </div>
        )}
      </Modal>
    </Card>
  );
}

export function WorkflowsAdmin() {
  const L = useL();
  const tr = useTranslations('roles');
  const types = useTypes();
  const typeName = useTypeName();
  const depts = useDepartments();
  const q = useQuery({ queryKey: ['workflows'], queryFn: () => api<WorkflowOut[]>('/workflows') });
  const empty: WorkflowIn = { name: '', contract_type_id: null, department_id: null, min_value_cents: 0, priority: 0, is_active: true, steps: [{ position: 1, name: L('Fachliche Freigabe', 'Business approval'), approver_role: 'approver' }] };
  const [edit, setEdit] = useState<(WorkflowIn & { id?: string }) | null>(null);
  const save = useAction(() => (edit!.id ? api(`/workflows/${edit!.id}`, { method: 'PUT', body: edit }) : api('/workflows', { method: 'POST', body: edit })), { invalidate: [['workflows']], onSuccess: () => setEdit(null) });
  const del = useAction((id: string) => api(`/workflows/${id}`, { method: 'DELETE' }), { invalidate: [['workflows']] });
  const setStep = (i: number, s: Partial<StepIO>) => setEdit({ ...edit!, steps: edit!.steps.map((x, j) => (j === i ? { ...x, ...s } : x)) });
  return (
    <Card>
      <CardHeader title={L('Freigabeabläufe', 'Approval workflows')} description={L('Der passendste Ablauf (Vertragsart, Abteilung, Mindestwert, Priorität) wird beim Einreichen gewählt.', 'The best matching workflow (type, department, minimum value, priority) is chosen on submit.')} action={<Button size="sm" onClick={() => setEdit(empty)}><Plus className="size-4" aria-hidden />{L('Ablauf anlegen', 'Add workflow')}</Button>} />
      {q.isLoading ? <div className="p-4"><LoadingState /></div> : !q.data?.length ? <EmptyState title={L('Keine Abläufe', 'No workflows')} /> : (
        <ul className="divide-y divide-line">
          {q.data.map((w) => (
            <li key={w.id} className="flex flex-wrap items-start justify-between gap-3 px-5 py-4 text-sm">
              <div>
                <p className="font-medium">{w.name} {!w.is_active && <Badge>{L('inaktiv', 'inactive')}</Badge>}</p>
                <p className="text-muted">{w.contract_type_name ?? L('alle Arten', 'all types')} · {w.department_name ?? L('alle Abteilungen', 'all departments')} · {L('ab', 'from')} <Money cents={w.min_value_cents ?? 0} /> · {L('Priorität', 'priority')} {w.priority}</p>
                <p className="mt-1">{w.steps.map((s) => `${s.position}. ${s.name} (${s.approver_role ? tr(s.approver_role) : '–'})`).join(' → ')}</p>
              </div>
              <div className="flex gap-1">
                <Button size="sm" variant="ghost" onClick={() => setEdit({ ...w })}>{L('Bearbeiten', 'Edit')}</Button>
                <button className="rounded-md p-1.5 text-danger hover:bg-red-50" onClick={() => del.mutate(w.id)} aria-label={L(`${w.name} löschen`, `Delete ${w.name}`)}><Trash2 className="size-4" aria-hidden /></button>
              </div>
            </li>
          ))}
        </ul>
      )}
      <Modal wide open={!!edit} onClose={() => setEdit(null)} title={edit?.id ? L('Ablauf bearbeiten', 'Edit workflow') : L('Ablauf anlegen', 'Add workflow')} footer={<><Button variant="secondary" onClick={() => setEdit(null)}>{L('Abbrechen', 'Cancel')}</Button><Button onClick={() => save.mutate()} loading={save.isPending} disabled={!edit?.name || !edit.steps.length}>{L('Speichern', 'Save')}</Button></>}>
        {edit && (
          <div className="space-y-4">
            <Field label="Name" required>{(p) => <Input {...p} value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} />}</Field>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label={L('Vertragsart', 'Type')}>{(p) => <Select {...p} value={edit.contract_type_id ?? ''} onChange={(e) => setEdit({ ...edit, contract_type_id: e.target.value || null })}><option value="">{L('alle', 'all')}</option>{types.data?.map((t) => <option key={t.id} value={t.id}>{typeName(t)}</option>)}</Select>}</Field>
              <Field label={L('Abteilung', 'Department')}>{(p) => <Select {...p} value={edit.department_id ?? ''} onChange={(e) => setEdit({ ...edit, department_id: e.target.value || null })}><option value="">{L('alle', 'all')}</option>{depts.data?.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</Select>}</Field>
              <Field label={L('Mindestwert in Euro (Jahreswert)', 'Minimum value in euros (yearly)')}>{(p) => <Input {...p} type="number" min={0} value={(edit.min_value_cents ?? 0) / 100} onChange={(e) => setEdit({ ...edit, min_value_cents: Math.round(Number(e.target.value) * 100) })} />}</Field>
              <Field label={L('Priorität', 'Priority')}>{(p) => <Input {...p} type="number" value={edit.priority ?? 0} onChange={(e) => setEdit({ ...edit, priority: Number(e.target.value) })} />}</Field>
            </div>
            <fieldset className="space-y-2">
              <legend className="text-sm font-medium">{L('Schritte', 'Steps')}</legend>
              {edit.steps.map((s, i) => (
                <div key={i} className="grid gap-2 sm:grid-cols-[2rem_1fr_12rem_auto] sm:items-center">
                  <span className="text-sm text-muted">{i + 1}.</span>
                  <Input aria-label={L(`Name Schritt ${i + 1}`, `Step ${i + 1} name`)} value={s.name} onChange={(e) => setStep(i, { name: e.target.value })} />
                  <Select aria-label={L(`Rolle Schritt ${i + 1}`, `Step ${i + 1} role`)} value={s.approver_role ?? ''} onChange={(e) => setStep(i, { approver_role: e.target.value as StepIO['approver_role'] })}>{ROLES.map((r) => <option key={r} value={r}>{tr(r)}</option>)}</Select>
                  <button className="rounded-md p-1.5 text-danger hover:bg-red-50" onClick={() => setEdit({ ...edit, steps: edit.steps.filter((_, j) => j !== i).map((x, j) => ({ ...x, position: j + 1 })) })} aria-label={L(`Schritt ${i + 1} entfernen`, `Remove step ${i + 1}`)}><Trash2 className="size-4" aria-hidden /></button>
                </div>
              ))}
              <Button size="sm" variant="secondary" onClick={() => setEdit({ ...edit, steps: [...edit.steps, { position: edit.steps.length + 1, name: '', approver_role: 'legal' }] })}>{L('Schritt hinzufügen', 'Add step')}</Button>
            </fieldset>
            <Checkbox checked={edit.is_active ?? true} onChange={(e) => setEdit({ ...edit, is_active: e.target.checked })} label={L('Aktiv', 'Active')} />
          </div>
        )}
      </Modal>
    </Card>
  );
}

export function RulesAdmin() {
  const L = useL();
  const q = useQuery({ queryKey: ['risk-rules'], queryFn: () => api<RuleOut[]>('/risk-rules') });
  const empty: RuleIn & { id?: string } = { name: '', kind: 'pattern', params: { pattern: '', mode: 'present' }, severity: 'medium', message: '', is_active: true };
  const [edit, setEdit] = useState<(RuleIn & { id?: string }) | null>(null);
  const save = useAction(() => (edit!.id ? api(`/risk-rules/${edit!.id}`, { method: 'PUT', body: edit }) : api('/risk-rules', { method: 'POST', body: edit })), { invalidate: [['risk-rules']], onSuccess: () => setEdit(null) });
  const rescan = useAction(() => api<{ contracts: number; findings: number }>('/risk-rules/rescan', { method: 'POST' }), { invalidate: [['risk-rules'], ['risks']], success: L('Alle Verträge neu geprüft.', 'All contracts re-checked.') });
  const kinds: Record<string, string> = { pattern: L('Textmuster', 'Text pattern'), auto_renewal_max: L('Verlängerung länger als', 'Renewal longer than'), foreign_law: L('Fremdes Recht', 'Foreign law'), missing_dpa: L('Fehlende AVV', 'Missing DPA') };
  return (
    <Card>
      <CardHeader title={L('Prüfregeln', 'Risk rules')} description={L('Muster werden vor dem Speichern auf gefährliche Konstrukte geprüft (ReDoS).', 'Patterns are checked for dangerous constructs (ReDoS) before saving.')}
        action={<div className="flex gap-2"><Button size="sm" variant="secondary" onClick={() => rescan.mutate()} loading={rescan.isPending}>{L('Alle neu prüfen', 'Re-check all')}</Button><Button size="sm" onClick={() => setEdit(empty)}><Plus className="size-4" aria-hidden />{L('Regel', 'Rule')}</Button></div>} />
      {q.isLoading ? <div className="p-4"><LoadingState /></div> : q.error ? <ErrorState error={q.error} /> : (
        <ul className="divide-y divide-line">
          {q.data?.map((r) => (
            <li key={r.id} className="flex flex-wrap items-start justify-between gap-3 px-5 py-4 text-sm">
              <div className="min-w-0">
                <p className="font-medium">{r.name} <SeverityBadge severity={r.severity} /> {!r.is_active && <Badge>{L('inaktiv', 'inactive')}</Badge>}</p>
                <p className="text-muted">{kinds[r.kind] ?? r.kind}{r.kind === 'pattern' && <code className="ml-2 rounded bg-surface px-1 text-xs">{String(r.params.pattern)}</code>}{r.kind === 'auto_renewal_max' && ` ${String(r.params.max_months)} ${L('Monate', 'months')}`}</p>
                <p className="mt-1 text-muted">{r.message}</p>
              </div>
              <div className="flex items-center gap-2"><span className="text-xs text-muted">{L(`${r.open_findings ?? 0} offen`, `${r.open_findings ?? 0} open`)}</span><Button size="sm" variant="ghost" onClick={() => setEdit({ ...r, kind: r.kind as RuleIn['kind'], severity: r.severity as RuleIn['severity'] })}>{L('Bearbeiten', 'Edit')}</Button></div>
            </li>
          ))}
        </ul>
      )}
      <Modal wide open={!!edit} onClose={() => setEdit(null)} title={L('Prüfregel', 'Risk rule')} footer={<><Button variant="secondary" onClick={() => setEdit(null)}>{L('Abbrechen', 'Cancel')}</Button><Button onClick={() => save.mutate()} loading={save.isPending} disabled={!edit?.name || !edit.message}>{L('Speichern', 'Save')}</Button></>}>
        {edit && (
          <div className="space-y-4">
            <Field label="Name" required>{(p) => <Input {...p} value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} />}</Field>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label={L('Art', 'Kind')}>{(p) => <Select {...p} value={edit.kind} onChange={(e) => setEdit({ ...edit, kind: e.target.value as RuleIn['kind'], params: e.target.value === 'pattern' ? { pattern: '', mode: 'present' } : e.target.value === 'auto_renewal_max' ? { max_months: 12 } : {} })}>{Object.entries(kinds).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select>}</Field>
              <Field label={L('Schwere', 'Severity')}>{(p) => <Select {...p} value={edit.severity} onChange={(e) => setEdit({ ...edit, severity: e.target.value as RuleIn['severity'] })}><option value="high">{L('Hoch', 'High')}</option><option value="medium">{L('Mittel', 'Medium')}</option><option value="low">{L('Niedrig', 'Low')}</option></Select>}</Field>
            </div>
            {edit.kind === 'pattern' && (
              <div className="grid gap-4 sm:grid-cols-[1fr_12rem]">
                <Field label={L('Muster (regulärer Ausdruck)', 'Pattern (regular expression)')}>{(p) => <Input {...p} className="font-mono" value={String(edit.params?.pattern ?? '')} onChange={(e) => setEdit({ ...edit, params: { ...edit.params, pattern: e.target.value } })} />}</Field>
                <Field label={L('Treffer wenn', 'Finding when')}>{(p) => <Select {...p} value={String(edit.params?.mode ?? 'present')} onChange={(e) => setEdit({ ...edit, params: { ...edit.params, mode: e.target.value } })}><option value="present">{L('vorhanden', 'present')}</option><option value="absent">{L('fehlt', 'absent')}</option></Select>}</Field>
              </div>
            )}
            {edit.kind === 'auto_renewal_max' && <Field label={L('Höchstens Monate', 'Max months')}>{(p) => <Input {...p} type="number" value={Number(edit.params?.max_months ?? 12)} onChange={(e) => setEdit({ ...edit, params: { max_months: Number(e.target.value) } })} />}</Field>}
            <Field label={L('Hinweis für die Fachabteilung', 'Message for the business')} required>{(p) => <Textarea {...p} value={edit.message} onChange={(e) => setEdit({ ...edit, message: e.target.value })} />}</Field>
            <Checkbox checked={edit.is_active ?? true} onChange={(e) => setEdit({ ...edit, is_active: e.target.checked })} label={L('Aktiv', 'Active')} />
          </div>
        )}
      </Modal>
    </Card>
  );
}

export function DelegationsAdmin() {
  const L = useL();
  const people = usePeople();
  const me = useQuery({ queryKey: ['me'], queryFn: () => api<{ role: string }>('/auth/me') });
  const q = useQuery({ queryKey: ['delegations'], queryFn: () => api<DelegationOut[]>('/delegations') });
  const [form, setForm] = useState({ user_id: '', substitute_id: '', starts_on: '', ends_on: '', reason: '' });
  const add = useAction(() => api('/delegations', { method: 'POST', body: { ...form, user_id: form.user_id || null } }), { invalidate: [['delegations']], onSuccess: () => setForm({ user_id: '', substitute_id: '', starts_on: '', ends_on: '', reason: '' }) });
  const del = useAction((id: string) => api(`/delegations/${id}`, { method: 'DELETE' }), { invalidate: [['delegations']] });
  return (
    <Card>
      <CardHeader title={L('Vertretungen', 'Deputies')} description={L('Während einer Abwesenheit darf die Vertretung Freigaben erteilen. Jede Entscheidung wird mit „in Vertretung“ protokolliert.', 'During an absence the deputy may approve. Every decision is logged as “on behalf of”.')} />
      {q.data?.length ? (
        <Table caption={L('Vertretungen', 'Deputies')}>
          <thead><tr><Th>{L('Abwesend', 'Absent')}</Th><Th>{L('Vertretung', 'Deputy')}</Th><Th>{L('Zeitraum', 'Period')}</Th><Th>{L('Grund', 'Reason')}</Th><Th><span className="sr-only">{L('Aktionen', 'Actions')}</span></Th></tr></thead>
          <tbody>{q.data.map((d) => (
            <tr key={d.id}><Td>{d.user_name}</Td><Td>{d.substitute_name}</Td><Td><DateText value={d.starts_on} /> – <DateText value={d.ends_on} /></Td><Td>{d.reason}</Td><Td><button className="rounded-md p-1.5 text-danger hover:bg-red-50" onClick={() => del.mutate(d.id)} aria-label={L('Vertretung löschen', 'Delete deputy')}><Trash2 className="size-4" aria-hidden /></button></Td></tr>
          ))}</tbody>
        </Table>
      ) : <EmptyState title={L('Keine Vertretungen', 'No deputies')} />}
      <div className="grid gap-3 border-t border-line p-5 sm:grid-cols-2 lg:grid-cols-5 lg:items-end">
        {me.data?.role === 'admin' && <Field label={L('Abwesende Person', 'Absent person')}>{(p) => <Select {...p} value={form.user_id} onChange={(e) => setForm({ ...form, user_id: e.target.value })}><option value="">{L('Ich selbst', 'Myself')}</option>{people.data?.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</Select>}</Field>}
        <Field label={L('Vertretung', 'Deputy')} required>{(p) => <Select {...p} value={form.substitute_id} onChange={(e) => setForm({ ...form, substitute_id: e.target.value })}><option value="">{L('Bitte wählen', 'Please choose')}</option>{people.data?.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</Select>}</Field>
        <Field label={L('Von', 'From')} required>{(p) => <Input {...p} type="date" value={form.starts_on} onChange={(e) => setForm({ ...form, starts_on: e.target.value })} />}</Field>
        <Field label={L('Bis', 'Until')} required>{(p) => <Input {...p} type="date" value={form.ends_on} onChange={(e) => setForm({ ...form, ends_on: e.target.value })} />}</Field>
        <Button onClick={() => add.mutate()} disabled={!form.substitute_id || !form.starts_on || !form.ends_on} loading={add.isPending}>{L('Hinzufügen', 'Add')}</Button>
      </div>
    </Card>
  );
}

export function SettingsAdmin() {
  const L = useL();
  const q = useQuery({ queryKey: ['settings'], queryFn: () => api<SettingsIO>('/settings') });
  const [s, setS] = useState<SettingsIO | null>(null);
  const cur = s ?? q.data;
  const save = useAction(() => api('/settings', { method: 'PUT', body: cur }), { invalidate: [['settings']] });
  if (!cur) return <LoadingState />;
  return (
    <Card className="max-w-2xl">
      <CardHeader title={L('Einstellungen', 'Settings')} />
      <div className="space-y-4 p-5">
        <Checkbox checked={cur.ai_enabled} onChange={(e) => setS({ ...cur, ai_enabled: e.target.checked })} label={L('Externen KI-Dienst verwenden, wenn eingerichtet', 'Use the external AI service when configured')} description={L('Sonst arbeitet VertragsPilot nur mit dem Regelwerk auf dem eigenen Server.', 'Otherwise VertragsPilot only uses the rule engine on its own server.')} />
        <Field label={L('Monatsbudget KI in Cent', 'Monthly AI budget in cents')}>{(p) => <Input {...p} type="number" min={0} value={cur.ai_monthly_budget_cents} onChange={(e) => setS({ ...cur, ai_monthly_budget_cents: Number(e.target.value) })} />}</Field>
        <Field label={L('Erinnerungen (Tage vor Frist, kommagetrennt)', 'Reminders (days before deadline, comma separated)')}>{(p) => <Input {...p} value={cur.reminder_days.join(', ')} onChange={(e) => setS({ ...cur, reminder_days: e.target.value.split(',').map((x) => Number(x.trim())).filter((x) => x > 0) })} />}</Field>
        <Field label={L('Eskalation an die Geschäftsführung (Tage vor Frist ohne Entscheidung)', 'Escalate to management (days before deadline without decision)')}>{(p) => <Input {...p} type="number" min={1} value={cur.escalation_days} onChange={(e) => setS({ ...cur, escalation_days: Number(e.target.value) })} />}</Field>
        <Button onClick={() => save.mutate()} loading={save.isPending}>{L('Speichern', 'Save')}</Button>
      </div>
    </Card>
  );
}

export function AuditAdmin() {
  const L = useL();
  const { get, set, page } = useParamsState<'action'>();
  const query = { action: get('action'), page, page_size: 50 };
  const q = useQuery({ queryKey: ['audit', query], queryFn: () => api<Page_AuditOut_>('/audit', { query }), placeholderData: keepPreviousData });
  return (
    <Card>
      <CardHeader title={L('Protokoll', 'Audit log')} description={L('Unveränderlich: Einträge können in der Datenbank weder geändert noch gelöscht werden.', 'Immutable: entries cannot be changed or deleted in the database.')} />
      <div className="border-b border-line p-4"><label><span className="sr-only">{L('Aktion filtern', 'Filter action')}</span><Input defaultValue={get('action')} placeholder={L('Aktion, z. B. approval.approved', 'Action, e.g. approval.approved')} onChange={(e) => set({ action: e.target.value })} /></label></div>
      {q.isLoading ? <div className="p-4"><LoadingState /></div> : q.error || !q.data ? <ErrorState error={q.error} /> : (
        <>
          <Table caption={L('Protokoll', 'Audit log')}>
            <thead><tr><Th>{L('Zeit', 'Time')}</Th><Th>{L('Person', 'Person')}</Th><Th>{L('Aktion', 'Action')}</Th><Th>{L('Objekt', 'Object')}</Th><Th>IP</Th></tr></thead>
            <tbody>{q.data.items.map((a: AuditOut) => (
              <tr key={a.id}><Td className="whitespace-nowrap"><DateTimeText value={a.created_at} /></Td><Td>{a.actor_name ?? 'System'}</Td><Td><code className="text-xs">{a.action}</code></Td><Td className="text-xs text-muted">{a.entity} {a.entity_id?.slice(0, 8)}</Td><Td className="text-xs text-muted">{a.ip}</Td></tr>
            ))}</tbody>
          </Table>
          <Pagination page={page} pageSize={50} total={q.data.total} onChange={(p) => set({ page: p })} />
        </>
      )}
    </Card>
  );
}
