'use client';

import { useQuery } from '@tanstack/react-query';
import { Copy, Download, FileUp, Link2, Trash2 } from 'lucide-react';
import Link from 'next/link';
import { useState } from 'react';
import { ApprovalHistory, ApprovalSteps } from '@/components/approval-steps';
import { DecisionButtons } from '@/components/deadline-decision';
import { useAction } from '@/components/hooks';
import { DateText, DateTimeText, DaysLeft, RdgNote, usePeople } from '@/components/shared';
import { Alert, Badge, Button, Card, CardHeader, Checkbox, EmptyState, ErrorState, Field, Input, LoadingState, Modal, Select, SeverityBadge, StatusBadge, Table, Td, Textarea, Th, useToast } from '@/components/ui';
import { api, upload } from '@/lib/api';
import { fmt } from '@/lib/format';
import { useL } from '@/lib/i18n';
import { useMe } from '@/lib/session';
import type { AmendmentOut, CommentOut, ContractDetail, DeadlineOut, FindingOut, ObligationOut, PermissionOut, RequestOut, ShareLinkOut, TimelineItem, VersionOut } from '@/lib/types';
import { useLocale } from 'next-intl';

function useList<T>(key: string, id: string, path: string) {
  return useQuery({ queryKey: [key, id], queryFn: () => api<T[]>(path) });
}

function Wrap<T>({ q, children, empty }: { q: { isLoading: boolean; error: unknown; data?: T[]; refetch: () => unknown }; children: (d: T[]) => React.ReactNode; empty: string }) {
  if (q.isLoading) return <div className="p-5"><LoadingState rows={3} /></div>;
  if (q.error || !q.data) return <ErrorState error={q.error} retry={() => q.refetch()} />;
  if (q.data.length === 0) return <EmptyState title={empty} />;
  return <>{children(q.data)}</>;
}

export function DeadlinesTab({ c }: { c: ContractDetail }) {
  const L = useL();
  const q = useList<DeadlineOut>('contract-deadlines', c.id, `/contracts/${c.id}/deadlines`);
  return (
    <Card>
      <CardHeader title={L('Kündigungsfristen', 'Notice deadlines')} description={L('Berechnet nach §§ 187 bis 193 BGB mit den Feiertagen des Bundeslandes.', 'Calculated per §§ 187–193 BGB with the state holidays.')} />
      <Wrap q={q} empty={L('Keine Fristen', 'No deadlines')}>
        {(rows) => (
          <ul className="divide-y divide-line">
            {rows.map((d) => (
              <li key={d.id} className="space-y-2 px-5 py-4 text-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-medium">{L('Kündigung zugehen bis', 'Notice to be received by')} <DateText value={d.due_on} /> · {L('Versand empfohlen bis', 'send by')} <DateText value={d.send_by} /></p>
                  <div className="flex items-center gap-2"><StatusBadge status={d.status} />{d.status === 'open' && <DaysLeft days={d.days_left} />}</div>
                </div>
                <p className="text-muted">{d.explanation}</p>
                {d.decision && <p>{L('Entscheidung', 'Decision')}: <strong>{d.decision === 'terminate' ? L('Kündigen', 'Terminate') : L('Verlängern', 'Renew')}</strong> {d.decided_by_name && `· ${d.decided_by_name}`} {d.letter_document_id && <Link className="ml-2 text-brand-700 hover:underline" href={`/app/dokumente/${d.letter_document_id}`}>{L('Kündigungsschreiben', 'Termination letter')}</Link>}</p>}
                {c.can_edit && <DecisionButtons d={d} invalidate={[['contract-deadlines', c.id], ['contract', c.id], ['deadlines']]} />}
              </li>
            ))}
          </ul>
        )}
      </Wrap>
    </Card>
  );
}

export function RiskList({ rows, invalidate }: { rows: FindingOut[]; invalidate: unknown[][] }) {
  const L = useL();
  const me = useMe();
  const [target, setTarget] = useState<{ f: FindingOut; status: 'accepted' | 'resolved' | 'open' } | null>(null);
  const [note, setNote] = useState('');
  const upd = useAction(() => api(`/risks/${target!.f.id}/status`, { method: 'POST', body: { status: target!.status, note } }), { invalidate, onSuccess: () => (setTarget(null), setNote('')) });
  return (
    <>
      <ul className="divide-y divide-line">
        {rows.map((r) => (
          <li key={r.id} className="px-5 py-4 text-sm">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="font-medium">{r.rule_name}</p>
                <p className="text-muted">{r.message}</p>
              </div>
              <div className="flex items-center gap-2"><SeverityBadge severity={r.severity} /><StatusBadge status={r.status} /></div>
            </div>
            {r.quote && <blockquote className="mt-2 border-l-4 border-amber-300 bg-amber-50 px-3 py-2 font-serif">„{r.quote}“ <span className="font-sans text-xs text-muted">({L('Seite', 'page')} {r.page_no})</span></blockquote>}
            {r.status !== 'open' && r.resolution_note && <p className="mt-2 text-xs text-muted">{r.resolved_by_name}: {r.resolution_note}</p>}
            {!me.data?.is_demo && (
              <div className="mt-2 flex gap-2">
                {r.status === 'open' ? (
                  <>
                    <Button size="sm" variant="secondary" onClick={() => setTarget({ f: r, status: 'resolved' })}>{L('Als behoben markieren', 'Mark resolved')}</Button>
                    <Button size="sm" variant="ghost" onClick={() => setTarget({ f: r, status: 'accepted' })}>{L('Risiko akzeptieren', 'Accept risk')}</Button>
                  </>
                ) : (
                  <Button size="sm" variant="ghost" onClick={() => setTarget({ f: r, status: 'open' })}>{L('Wieder öffnen', 'Reopen')}</Button>
                )}
              </div>
            )}
          </li>
        ))}
      </ul>
      <Modal open={!!target} onClose={() => setTarget(null)} title={L('Risiko bearbeiten', 'Update risk')} footer={<><Button variant="secondary" onClick={() => setTarget(null)}>{L('Abbrechen', 'Cancel')}</Button><Button onClick={() => upd.mutate()} loading={upd.isPending}>{L('Speichern', 'Save')}</Button></>}>
        {target?.status === 'accepted' && target.f.severity === 'high' && <div className="mb-3"><Alert tone="warning">{L('Hohe Risiken kann nur die Rechtsabteilung akzeptieren.', 'Only legal can accept high risks.')}</Alert></div>}
        <Field label={L('Begründung', 'Reason')}>{(p) => <Textarea {...p} value={note} onChange={(e) => setNote(e.target.value)} />}</Field>
      </Modal>
    </>
  );
}

export function RisksTab({ c }: { c: ContractDetail }) {
  const L = useL();
  const q = useList<FindingOut>('contract-risks', c.id, `/contracts/${c.id}/risks`);
  return (
    <Card>
      <CardHeader title={L('Risiken', 'Risks')} description={<RdgNote />} />
      <Wrap q={q} empty={L('Keine Risiken gefunden', 'No risks found')}>{(rows) => <RiskList rows={rows} invalidate={[['contract-risks', c.id], ['risks']]} />}</Wrap>
    </Card>
  );
}

export function ObligationsTab({ c }: { c: ContractDetail }) {
  const L = useL();
  const q = useList<ObligationOut>('contract-obligations', c.id, `/obligations?contract_id=${c.id}`);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ title: '', recurrence: 'yearly', first_due_on: '' });
  const add = useAction(() => api('/obligations', { method: 'POST', body: { contract_id: c.id, ...form } }), { invalidate: [['contract-obligations', c.id], ['obligations']], onSuccess: () => setOpen(false) });
  const rec: Record<string, string> = { once: L('einmalig', 'once'), monthly: L('monatlich', 'monthly'), quarterly: L('vierteljährlich', 'quarterly'), yearly: L('jährlich', 'yearly') };
  return (
    <Card>
      <CardHeader title={L('Pflichten aus dem Vertrag', 'Contract obligations')} action={c.can_edit && <Button size="sm" variant="secondary" onClick={() => setOpen(true)}>{L('Pflicht hinzufügen', 'Add obligation')}</Button>} />
      <Wrap q={q} empty={L('Keine Pflichten erfasst', 'No obligations')}>
        {(rows) => (
          <ul className="divide-y divide-line">
            {rows.map((o) => (
              <li key={o.id} className="px-5 py-4 text-sm">
                <div className="flex flex-wrap justify-between gap-2">
                  <p className="font-medium">{o.title}</p>
                  <span className="text-muted">{rec[o.recurrence] ?? o.recurrence} · {L('nächste', 'next')} <DateText value={o.next_due_on} /></span>
                </div>
                <p className="text-xs text-muted">{o.responsible_name ?? '–'} · {o.source === 'extracted' ? L('aus dem Vertrag gelesen', 'read from the contract') : L('manuell', 'manual')}</p>
                {o.quote && <p className="mt-1 text-xs text-muted">S. {o.page_no}: „{o.quote}“</p>}
              </li>
            ))}
          </ul>
        )}
      </Wrap>
      <Modal open={open} onClose={() => setOpen(false)} title={L('Pflicht hinzufügen', 'Add obligation')} footer={<><Button variant="secondary" onClick={() => setOpen(false)}>{L('Abbrechen', 'Cancel')}</Button><Button onClick={() => add.mutate()} loading={add.isPending} disabled={form.title.length < 3 || !form.first_due_on}>{L('Speichern', 'Save')}</Button></>}>
        <div className="space-y-4">
          <Field label={L('Was ist zu tun?', 'What has to be done?')} required>{(p) => <Input {...p} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />}</Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={L('Wiederholung', 'Recurrence')}>{(p) => <Select {...p} value={form.recurrence} onChange={(e) => setForm({ ...form, recurrence: e.target.value })}>{Object.entries(rec).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select>}</Field>
            <Field label={L('Erstmals fällig', 'First due')} required>{(p) => <Input {...p} type="date" value={form.first_due_on} onChange={(e) => setForm({ ...form, first_due_on: e.target.value })} />}</Field>
          </div>
        </div>
      </Modal>
    </Card>
  );
}

export function ApprovalTab({ c }: { c: ContractDetail }) {
  const L = useL();
  const q = useList<RequestOut>('contract-approvals', c.id, `/contracts/${c.id}/approvals`);
  return (
    <Wrap q={q} empty={c.status === 'in_review' || c.status === 'draft' ? L('Noch nicht zur Freigabe eingereicht', 'Not submitted for approval yet') : L('Keine Freigaben', 'No approvals')}>
      {(rows) => (
        <div className="space-y-4">
          {rows.map((r) => (
            <Card key={r.id}>
              <CardHeader title={r.workflow_name} description={<><DateTimeText value={r.created_at} /> · {r.requested_by_name}</>} action={<div className="flex items-center gap-2"><StatusBadge status={r.status} /><Link className="text-sm text-brand-700 hover:underline" href={`/app/freigaben/${r.id}`}>{L('Öffnen', 'Open')}</Link></div>} />
              <div className="grid gap-6 p-5 md:grid-cols-2">
                <ApprovalSteps steps={r.steps} />
                {r.actions && <ApprovalHistory actions={r.actions} />}
              </div>
            </Card>
          ))}
        </div>
      )}
    </Wrap>
  );
}

export function VersionsTab({ c }: { c: ContractDetail }) {
  const L = useL();
  const locale = useLocale();
  const toast = useToast();
  const v = useList<VersionOut>('versions', c.id, `/contracts/${c.id}/versions`);
  const a = useList<AmendmentOut>('amendments', c.id, `/contracts/${c.id}/amendments`);
  const [file, setFile] = useState<File | null>(null);
  const [note, setNote] = useState('');
  const [am, setAm] = useState({ title: '', effective_on: '', summary: '' });
  const [amOpen, setAmOpen] = useState(false);
  const addVersion = useAction(async () => {
    const f = new FormData();
    f.append('file', file!);
    f.append('note', note);
    return upload(`/contracts/${c.id}/versions`, f);
  }, { invalidate: [['versions', c.id], ['contract', c.id], ['extraction', c.id]], success: L('Neue Fassung hochgeladen, Auswertung läuft.', 'New version uploaded, analysis running.'), onSuccess: () => (setFile(null), setNote('')) });
  const addAm = useAction(async () => {
    const f = new FormData();
    f.append('title', am.title);
    if (am.effective_on) f.append('effective_on', am.effective_on);
    f.append('summary', am.summary);
    return upload(`/contracts/${c.id}/amendments`, f);
  }, { invalidate: [['amendments', c.id]], onSuccess: () => setAmOpen(false) });
  return (
    <div className="grid gap-6 xl:grid-cols-2">
      <Card>
        <CardHeader title={L('Fassungen', 'Versions')} />
        <Wrap q={v} empty={L('Keine Datei', 'No file')}>
          {(rows) => (
            <ul className="divide-y divide-line">
              {rows.map((x) => (
                <li key={x.id} className="flex items-center justify-between gap-3 px-5 py-3 text-sm">
                  <div>
                    <p className="font-medium">{L('Fassung', 'Version')} {x.version_no}: {x.note || x.filename}</p>
                    <p className="text-xs text-muted">{x.filename} · {x.page_count} {L('Seiten', 'pages')} · {x.size_bytes ? fmt.bytes(x.size_bytes, locale) : ''} · <DateText value={x.created_at} /> · {x.created_by_name}{x.text_quality === 'low' && <Badge tone="amber" className="ml-1">{L('kaum Text', 'little text')}</Badge>}</p>
                  </div>
                  <a href={`/api/v1/files/${x.file_id}`} className="rounded-md p-2 text-brand-700 hover:bg-surface" aria-label={L(`Fassung ${x.version_no} herunterladen`, `Download version ${x.version_no}`)}><Download className="size-4" aria-hidden /></a>
                </li>
              ))}
            </ul>
          )}
        </Wrap>
        {c.can_edit && c.status !== 'in_approval' && (
          <div className="space-y-3 border-t border-line p-5">
            <p className="text-sm font-medium">{L('Neue Fassung hochladen', 'Upload new version')}</p>
            <input type="file" accept=".pdf,.docx" onChange={(e) => setFile(e.target.files?.[0] ?? null)} className="block text-sm" aria-label={L('Datei', 'File')} />
            <Input placeholder={L('Notiz, z. B. „Gegenzeichnung“', 'Note, e.g. “countersigned”')} value={note} onChange={(e) => setNote(e.target.value)} aria-label={L('Notiz', 'Note')} />
            <Button size="sm" onClick={() => (file ? addVersion.mutate() : toast(L('Bitte Datei wählen.', 'Please choose a file.'), 'error'))} loading={addVersion.isPending}><FileUp className="size-4" aria-hidden />{L('Hochladen', 'Upload')}</Button>
          </div>
        )}
      </Card>
      <Card>
        <CardHeader title={L('Nachträge', 'Amendments')} action={c.can_edit && <Button size="sm" variant="secondary" onClick={() => setAmOpen(true)}>{L('Nachtrag erfassen', 'Add amendment')}</Button>} />
        <Wrap q={a} empty={L('Keine Nachträge', 'No amendments')}>
          {(rows) => (
            <ul className="divide-y divide-line">
              {rows.map((x) => (
                <li key={x.id} className="px-5 py-3 text-sm">
                  <p className="font-medium">{x.title}</p>
                  <p className="text-xs text-muted">{L('wirksam ab', 'effective')} <DateText value={x.effective_on} /></p>
                  {x.summary && <p className="mt-1 text-muted">{x.summary}</p>}
                </li>
              ))}
            </ul>
          )}
        </Wrap>
      </Card>
      <Modal open={amOpen} onClose={() => setAmOpen(false)} title={L('Nachtrag erfassen', 'Add amendment')} footer={<><Button variant="secondary" onClick={() => setAmOpen(false)}>{L('Abbrechen', 'Cancel')}</Button><Button onClick={() => addAm.mutate()} loading={addAm.isPending} disabled={am.title.length < 3}>{L('Speichern', 'Save')}</Button></>}>
        <div className="space-y-4">
          <Field label={L('Titel', 'Title')} required>{(p) => <Input {...p} value={am.title} onChange={(e) => setAm({ ...am, title: e.target.value })} />}</Field>
          <Field label={L('Wirksam ab', 'Effective from')}>{(p) => <Input {...p} type="date" value={am.effective_on} onChange={(e) => setAm({ ...am, effective_on: e.target.value })} />}</Field>
          <Field label={L('Zusammenfassung', 'Summary')}>{(p) => <Textarea {...p} value={am.summary} onChange={(e) => setAm({ ...am, summary: e.target.value })} />}</Field>
        </div>
      </Modal>
    </div>
  );
}

export function CommentsTab({ c }: { c: ContractDetail }) {
  const L = useL();
  const q = useList<CommentOut>('comments', c.id, `/contracts/${c.id}/comments`);
  const [body, setBody] = useState('');
  const add = useAction(() => api(`/contracts/${c.id}/comments`, { method: 'POST', body: { body } }), { invalidate: [['comments', c.id]], onSuccess: () => setBody(''), success: L('Kommentar gespeichert.', 'Comment saved.') });
  return (
    <Card>
      <CardHeader title={L('Kommentare', 'Comments')} />
      <Wrap q={q} empty={L('Noch keine Kommentare', 'No comments yet')}>
        {(rows) => (
          <ul className="divide-y divide-line">
            {rows.map((x) => (
              <li key={x.id} className="px-5 py-3 text-sm">
                <p><span className="font-medium">{x.author_name}</span> {x.external && <Badge tone="purple">{L('extern', 'external')}</Badge>} <span className="text-xs text-muted"><DateTimeText value={x.created_at} /></span></p>
                <p className="mt-1 whitespace-pre-wrap">{x.body}</p>
              </li>
            ))}
          </ul>
        )}
      </Wrap>
      <div className="space-y-2 border-t border-line p-5">
        <label htmlFor="new-comment" className="text-sm font-medium">{L('Neuer Kommentar', 'New comment')}</label>
        <Textarea id="new-comment" value={body} onChange={(e) => setBody(e.target.value)} maxLength={4000} />
        <Button size="sm" onClick={() => add.mutate()} loading={add.isPending} disabled={body.trim().length < 2}>{L('Kommentieren', 'Comment')}</Button>
      </div>
    </Card>
  );
}

const ACTIONS: Record<string, [string, string]> = {
  'contract.created': ['Vertrag angelegt', 'Contract created'], 'contract.updated': ['Vertrag geändert', 'Contract updated'], 'version.uploaded': ['Fassung hochgeladen', 'Version uploaded'],
  'field.confirmed': ['Wert bestätigt', 'Value confirmed'], 'field.corrected': ['Wert korrigiert', 'Value corrected'], 'field.rejected': ['Vorschlag verworfen', 'Suggestion rejected'],
  'fields.confirmed_all': ['Alle Vorschläge bestätigt', 'All suggestions confirmed'], 'approval.submitted': ['Zur Freigabe eingereicht', 'Submitted for approval'],
  'approval.approved': ['Freigegeben', 'Approved'], 'approval.rejected': ['Abgelehnt', 'Rejected'], 'approval.withdrawn': ['Zurückgezogen', 'Withdrawn'],
  'deadline.decided': ['Fristentscheidung', 'Deadline decision'], 'risk.status': ['Risiko bearbeitet', 'Risk updated'], 'comment.added': ['Kommentar', 'Comment'],
  'permission.granted': ['Zugriff erteilt', 'Access granted'], 'permission.revoked': ['Zugriff entzogen', 'Access revoked'], 'share.created': ['Freigabelink erstellt', 'Share link created'],
  'share.revoked': ['Freigabelink widerrufen', 'Share link revoked'], 'contract.ended': ['Vertrag beendet', 'Contract ended'], 'amendment.added': ['Nachtrag erfasst', 'Amendment added'],
};

export function TimelineTab({ c }: { c: ContractDetail }) {
  const L = useL();
  const q = useList<TimelineItem>('timeline', c.id, `/contracts/${c.id}/timeline`);
  return (
    <Card>
      <CardHeader title={L('Verlauf', 'History')} description={L('Unveränderliches Protokoll aller Schritte.', 'Immutable log of every step.')} />
      <Wrap q={q} empty={L('Kein Verlauf', 'No history')}>
        {(rows) => (
          <ol className="space-y-0 px-5 py-4">
            {rows.map((t, i) => (
              <li key={i} className="relative border-l-2 border-line pb-4 pl-4 text-sm last:pb-0">
                <span className="absolute top-1 -left-[5px] size-2 rounded-full bg-brand-600" aria-hidden />
                <p><span className="font-medium">{ACTIONS[t.action] ? L(...ACTIONS[t.action]) : t.action}</span> · {t.actor_name ?? L('System', 'System')}</p>
                <p className="text-xs text-muted"><DateTimeText value={t.at} /></p>
              </li>
            ))}
          </ol>
        )}
      </Wrap>
    </Card>
  );
}

export function AccessTab({ c }: { c: ContractDetail }) {
  const L = useL();
  const toast = useToast();
  const perms = useList<PermissionOut>('permissions', c.id, `/contracts/${c.id}/permissions`);
  const links = useList<ShareLinkOut>('share-links', c.id, `/contracts/${c.id}/share-links`);
  const people = usePeople();
  const [user, setUser] = useState('');
  const [canEdit, setCanEdit] = useState(false);
  const [label, setLabel] = useState('');
  const [created, setCreated] = useState<string | null>(null);
  const grant = useAction(() => api(`/contracts/${c.id}/permissions`, { method: 'POST', body: { user_id: user, can_edit: canEdit } }), { invalidate: [['permissions', c.id]], onSuccess: () => setUser('') });
  const revoke = useAction((pid: string) => api(`/contracts/${c.id}/permissions/${pid}`, { method: 'DELETE' }), { invalidate: [['permissions', c.id]] });
  const share = useAction(() => api<ShareLinkOut>(`/contracts/${c.id}/share-links`, { method: 'POST', body: { label, valid_days: 14 } }), {
    invalidate: [['share-links', c.id]],
    onSuccess: (r) => (setCreated(r.url ? `${window.location.origin}${r.url}` : null), setLabel('')),
  });
  const revokeLink = useAction((id: string) => api(`/share-links/${id}/revoke`, { method: 'POST' }), { invalidate: [['share-links', c.id]] });
  return (
    <div className="grid gap-6 xl:grid-cols-2">
      <Card>
        <CardHeader title={L('Zusätzlicher Zugriff', 'Additional access')} description={L('Für Personen außerhalb der Abteilung.', 'For people outside the department.')} />
        <Wrap q={perms} empty={L('Nur die Abteilung und die Rechtsabteilung haben Zugriff.', 'Only the department and legal have access.')}>
          {(rows) => (
            <ul className="divide-y divide-line">
              {rows.map((p) => (
                <li key={p.id} className="flex items-center justify-between px-5 py-3 text-sm">
                  <span>{p.user_name} <span className="text-muted">· {p.can_edit ? L('darf bearbeiten', 'can edit') : L('darf lesen', 'can read')}</span></span>
                  {c.can_edit && <button onClick={() => revoke.mutate(p.id)} className="rounded-md p-1.5 text-danger hover:bg-red-50" aria-label={L(`Zugriff von ${p.user_name} entziehen`, `Revoke access of ${p.user_name}`)}><Trash2 className="size-4" aria-hidden /></button>}
                </li>
              ))}
            </ul>
          )}
        </Wrap>
        {c.can_edit && (
          <div className="space-y-3 border-t border-line p-5">
            <Field label={L('Person', 'Person')}>{(p) => <Select {...p} value={user} onChange={(e) => setUser(e.target.value)}><option value="">{L('Bitte wählen', 'Please choose')}</option>{people.data?.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</Select>}</Field>
            <Checkbox checked={canEdit} onChange={(e) => setCanEdit(e.target.checked)} label={L('Darf bearbeiten', 'Can edit')} />
            <Button size="sm" onClick={() => grant.mutate()} disabled={!user} loading={grant.isPending}>{L('Zugriff erteilen', 'Grant access')}</Button>
          </div>
        )}
      </Card>
      <Card>
        <CardHeader title={L('Link für Vertragspartner', 'Link for the counterparty')} description={L('Zeigt nur Eckdaten und erlaubt Kommentare. Gültig 14 Tage, jederzeit widerrufbar.', 'Shows key data only and allows comments. Valid for 14 days, revocable any time.')} />
        <Wrap q={links} empty={L('Keine Links', 'No links')}>
          {(rows) => (
            <Table>
              <thead><tr><Th>{L('Bezeichnung', 'Label')}</Th><Th>{L('Gültig bis', 'Valid until')}</Th><Th>{L('Aufrufe', 'Views')}</Th><Th><span className="sr-only">{L('Aktionen', 'Actions')}</span></Th></tr></thead>
              <tbody>
                {rows.map((l) => (
                  <tr key={l.id}>
                    <Td>{l.label || '–'}</Td>
                    <Td>{l.revoked_at ? <Badge>{L('widerrufen', 'revoked')}</Badge> : <DateText value={l.expires_at} />}</Td>
                    <Td className="tabular">{l.view_count}</Td>
                    <Td>{!l.revoked_at && c.can_edit && <Button size="sm" variant="ghost" onClick={() => revokeLink.mutate(l.id)}>{L('Widerrufen', 'Revoke')}</Button>}</Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}
        </Wrap>
        {c.can_edit && (
          <div className="space-y-3 border-t border-line p-5">
            {created && (
              <Alert tone="success" title={L('Link erstellt. Er wird nur jetzt angezeigt.', 'Link created. It is shown only now.')}>
                <div className="mt-1 flex items-center gap-2">
                  <code className="min-w-0 flex-1 truncate text-xs">{created}</code>
                  <Button size="sm" variant="secondary" onClick={() => navigator.clipboard.writeText(created).then(() => toast(L('Kopiert.', 'Copied.')))}><Copy className="size-4" aria-hidden />{L('Kopieren', 'Copy')}</Button>
                </div>
              </Alert>
            )}
            <Input placeholder={L('Bezeichnung, z. B. „Abstimmung Nordwind“', 'Label, e.g. “Review with Nordwind”')} value={label} onChange={(e) => setLabel(e.target.value)} aria-label={L('Bezeichnung', 'Label')} />
            <Button size="sm" onClick={() => share.mutate()} loading={share.isPending}><Link2 className="size-4" aria-hidden />{L('Link erstellen', 'Create link')}</Button>
          </div>
        )}
      </Card>
    </div>
  );
}

