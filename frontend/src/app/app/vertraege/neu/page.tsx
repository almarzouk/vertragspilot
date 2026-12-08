'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import { FileUp } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { useState, type FormEvent } from 'react';
import { useDepartments, useTypeName, useTypes } from '@/components/shared';
import { Alert, Button, Card, Field, Input, PageHeader, Select, useProblemMessage } from '@/components/ui';
import { api, upload } from '@/lib/api';
import { fmt } from '@/lib/format';
import { useL } from '@/lib/i18n';
import { useMe } from '@/lib/session';
import type { ContractDetail, Page_CounterpartyOut_ } from '@/lib/types';

export default function NewContract() {
  const L = useL();
  const router = useRouter();
  const qc = useQueryClient();
  const msg = useProblemMessage();
  const me = useMe();
  const types = useTypes();
  const typeName = useTypeName();
  const depts = useDepartments();
  const cps = useQuery({ queryKey: ['counterparties', 'all'], queryFn: () => api<Page_CounterpartyOut_>('/counterparties', { query: { page_size: 100 } }) });
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState('');
  const [typeId, setTypeId] = useState('');
  const [dept, setDept] = useState('');
  const [cp, setCp] = useState('');
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    const errs: Record<string, string> = {};
    if (!file) errs.file = L('Bitte eine PDF- oder DOCX-Datei wählen.', 'Please choose a PDF or DOCX file.');
    else if (file.size > 15 * 1024 * 1024) errs.file = L('Die Datei ist größer als 15 MB.', 'The file is larger than 15 MB.');
    if (title.trim().length < 3) errs.title = L('Mindestens 3 Zeichen.', 'At least 3 characters.');
    if (!typeId) errs.type = L('Bitte eine Vertragsart wählen.', 'Please choose a contract type.');
    setErrors(errs);
    if (Object.keys(errs).length) return;
    const form = new FormData();
    form.append('file', file!);
    form.append('title', title.trim());
    form.append('type_id', typeId);
    if (dept) form.append('department_id', dept);
    if (cp) form.append('counterparty_id', cp);
    setBusy(true);
    setError(null);
    try {
      const c = await upload<ContractDetail>('/contracts/upload', form);
      await qc.invalidateQueries({ queryKey: ['contracts'] });
      router.push(`/app/vertraege/${c.id}/pruefung`);
    } catch (err) {
      setError(msg(err));
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeader
        title={L('Vertrag hochladen', 'Upload contract')}
        back={{ href: '/app/vertraege', label: L('Verträge', 'Contracts') }}
        description={L(
          'Nach dem Hochladen liest VertragsPilot den Text und schlägt die wichtigsten Daten mit Belegstelle vor. Sie prüfen und bestätigen jeden Vorschlag.',
          'After the upload VertragsPilot reads the text and suggests the key data with its source passage. You review and confirm every suggestion.',
        )}
      />
      <Card className="max-w-2xl p-6">
        <form onSubmit={submit} noValidate className="space-y-5">
          {error && <Alert tone="danger">{error}</Alert>}
          <Field label={L('Vertragsdatei (PDF oder DOCX, höchstens 15 MB)', 'Contract file (PDF or DOCX, max 15 MB)')} error={errors.file} required>
            {(p) => (
              <label className="flex cursor-pointer flex-col items-center gap-2 rounded-lg border-2 border-dashed border-line bg-surface px-4 py-8 text-center text-sm hover:border-brand-500">
                <FileUp className="size-7 text-brand-600" aria-hidden />
                <span className="font-medium">{file ? file.name : L('Datei auswählen', 'Choose file')}</span>
                {file && <span className="text-xs text-muted">{fmt.bytes(file.size)}</span>}
                <input
                  {...p}
                  type="file"
                  accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                  className="sr-only"
                  onChange={(e) => {
                    const f = e.target.files?.[0] ?? null;
                    setFile(f);
                    if (f && !title) setTitle(f.name.replace(/\.(pdf|docx)$/i, '').replace(/[_-]+/g, ' '));
                  }}
                />
              </label>
            )}
          </Field>
          <Field label={L('Titel', 'Title')} error={errors.title} required>
            {(p) => <Input {...p} value={title} onChange={(e) => setTitle(e.target.value)} maxLength={250} />}
          </Field>
          <div className="grid gap-5 sm:grid-cols-2">
            <Field label={L('Vertragsart', 'Contract type')} error={errors.type} required>
              {(p) => (
                <Select {...p} value={typeId} onChange={(e) => setTypeId(e.target.value)}>
                  <option value="">{L('Bitte wählen', 'Please choose')}</option>
                  {types.data?.map((t) => <option key={t.id} value={t.id}>{typeName(t)}</option>)}
                </Select>
              )}
            </Field>
            <Field label={L('Abteilung', 'Department')} hint={L('Leer lassen für Ihre eigene Abteilung.', 'Leave empty for your own department.')}>
              {(p) => (
                <Select {...p} value={dept} onChange={(e) => setDept(e.target.value)}>
                  <option value="">{me.data?.department_name ?? L('Eigene Abteilung', 'Own department')}</option>
                  {depts.data?.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                </Select>
              )}
            </Field>
          </div>
          <Field label={L('Vertragspartner (optional)', 'Counterparty (optional)')} hint={L('Wird sonst aus dem Vertrag vorgeschlagen.', 'Otherwise suggested from the contract.')}>
            {(p) => (
              <Select {...p} value={cp} onChange={(e) => setCp(e.target.value)}>
                <option value="">{L('Aus dem Vertrag lesen', 'Read from the contract')}</option>
                {cps.data?.items.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </Select>
            )}
          </Field>
          <Alert tone="info">
            {L(
              'Bitte keine echten personenbezogenen Daten in der Demo hochladen. Anweisungen im Vertragstext werden als Text behandelt, nie als Befehl.',
              'Please do not upload real personal data in the demo. Instructions inside a contract are treated as text, never as commands.',
            )}
          </Alert>
          <div className="flex justify-end">
            <Button type="submit" loading={busy}>{L('Hochladen und auswerten', 'Upload and analyse')}</Button>
          </div>
        </form>
      </Card>
    </>
  );
}
