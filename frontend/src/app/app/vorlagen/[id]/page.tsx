'use client';

import { useQuery } from '@tanstack/react-query';
import { useParams, useRouter } from 'next/navigation';
import { useState } from 'react';
import { useAction } from '@/components/hooks';
import { useDepartments } from '@/components/shared';
import { Alert, Badge, Button, Card, CardHeader, Checkbox, ErrorState, Field, Input, LoadingState, PageHeader, Select } from '@/components/ui';
import { api } from '@/lib/api';
import { useL } from '@/lib/i18n';
import { useMe } from '@/lib/session';
import type { DocumentOut, TemplateOut } from '@/lib/types';

export default function TemplatePage() {
  const { id } = useParams<{ id: string }>();
  const L = useL();
  const router = useRouter();
  const me = useMe();
  const depts = useDepartments();
  const q = useQuery({ queryKey: ['template', id], queryFn: () => api<TemplateOut>(`/templates/${id}`) });
  const [values, setValues] = useState<Record<string, string>>({});
  const [title, setTitle] = useState('');
  const [createContract, setCreateContract] = useState(false);
  const [dept, setDept] = useState('');
  const gen = useAction(
    () => api<DocumentOut>(`/templates/${id}/generate`, { method: 'POST', body: { values, title: title || q.data?.name, create_contract: createContract, department_id: dept || null } }),
    { success: L('Dokument erzeugt.', 'Document generated.'), onSuccess: (d) => router.push(d.contract_id && createContract ? `/app/vertraege/${d.contract_id}` : `/app/dokumente/${d.id}`) },
  );
  if (q.isLoading) return <LoadingState rows={6} />;
  if (q.error || !q.data) return <ErrorState error={q.error} retry={() => q.refetch()} />;
  const t = q.data;
  const missing = (t.variables ?? []).filter((v) => v.required && !values[v.name]);
  const preview = (t.body ?? '').replace(/\{\{(\w+)\}\}/g, (_, k: string) => values[k] || `[${(t.variables ?? []).find((v) => v.name === k)?.label ?? k}]`);
  return (
    <>
      <PageHeader back={{ href: '/app/vorlagen', label: L('Vorlagen', 'Templates') }} title={t.name} description={t.description} />
      <div className="grid gap-6 xl:grid-cols-2">
        <Card className="p-5">
          <h2 className="mb-4 font-semibold">{L('Angaben', 'Values')}</h2>
          <div className="space-y-4">
            <Field label={L('Titel des Dokuments', 'Document title')}>{(p) => <Input {...p} value={title} placeholder={t.name} onChange={(e) => setTitle(e.target.value)} />}</Field>
            {(t.variables ?? []).map((v) => (
              <Field key={v.name} label={v.label} required={v.required} hint={v.var_type === 'money' ? L('Betrag in Cent, z. B. 1200000 für 12.000 €', 'Amount in cents, e.g. 1200000 for €12,000') : undefined}>
                {(p) => <Input {...p} type={v.var_type === 'date' ? 'date' : v.var_type === 'number' || v.var_type === 'money' ? 'number' : 'text'} value={values[v.name] ?? ''} onChange={(e) => setValues({ ...values, [v.name]: e.target.value })} />}
              </Field>
            ))}
            {t.kind === 'contract' && (
              <>
                <Checkbox checked={createContract} onChange={(e) => setCreateContract(e.target.checked)} label={L('Als Vertragsentwurf anlegen', 'Create as contract draft')} description={L('Das PDF wird erste Fassung eines neuen Vertrags und durchläuft Prüfung und Freigabe.', 'The PDF becomes version 1 of a new contract and goes through review and approval.')} />
                {createContract && <Field label={L('Abteilung', 'Department')}>{(p) => <Select {...p} value={dept} onChange={(e) => setDept(e.target.value)}><option value="">{me.data?.department_name ?? '–'}</option>{depts.data?.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</Select>}</Field>}
              </>
            )}
            {missing.length > 0 && <Alert tone="info">{L(`Noch offen: ${missing.map((m) => m.label).join(', ')}`, `Still missing: ${missing.map((m) => m.label).join(', ')}`)}</Alert>}
            <Button onClick={() => gen.mutate()} loading={gen.isPending} disabled={missing.length > 0}>{L('Dokument erzeugen', 'Generate document')}</Button>
          </div>
        </Card>
        <Card>
          <CardHeader title={L('Vorschau', 'Preview')} action={<div className="flex flex-wrap gap-1">{t.clause_keys?.map((k) => <Badge key={k} tone="brand">{k}</Badge>)}</div>} />
          <pre className="max-h-[70vh] overflow-auto p-5 font-serif text-sm whitespace-pre-wrap">{preview}</pre>
          <p className="px-5 pb-4 text-xs text-muted">{L('Klauseln [[clause:…]] werden beim Erzeugen mit der aktuell freigegebenen Fassung aus der Klauselbibliothek ersetzt.', 'Clauses [[clause:…]] are replaced with the currently approved version from the clause library when generating.')}</p>
        </Card>
      </div>
    </>
  );
}
