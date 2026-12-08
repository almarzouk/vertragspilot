'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, CheckCheck, Pencil, Quote, RefreshCw, Send, X } from 'lucide-react';
import { useParams, useRouter } from 'next/navigation';
import { useEffect, useMemo, useRef, useState } from 'react';
import { FieldEditor } from '@/components/field-editor';
import { FieldLabel, FieldValue, RdgNote } from '@/components/shared';
import { useAction } from '@/components/hooks';
import { Alert, Badge, Button, Card, CardHeader, ErrorState, LoadingState, PageHeader, Spinner, StatusBadge, cx } from '@/components/ui';
import { api } from '@/lib/api';
import { useL } from '@/lib/i18n';
import type { ContractDetail, ExtractionOut, FieldOut } from '@/lib/types';

function Highlighted({ text, quote, active }: { text: string; quote: string | null; active: boolean }) {
  const ref = useRef<HTMLElement>(null);
  useEffect(() => {
    if (active && ref.current) ref.current.scrollIntoView({ block: 'center', behavior: 'smooth' });
  }, [active, quote]);
  if (!quote) return <>{text}</>;
  const i = text.indexOf(quote);
  if (i < 0) return <>{text}</>;
  return (
    <>
      {text.slice(0, i)}
      <mark ref={ref} className="citation">{quote}</mark>
      {text.slice(i + quote.length)}
    </>
  );
}

function FieldRow({ f, selected, onSelect, canEdit, cid }: { f: FieldOut; selected: boolean; onSelect: () => void; canEdit: boolean; cid: string }) {
  const L = useL();
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState<string>(f.confirmed_value ?? f.suggested_value ?? '');
  const inv = [['extraction', cid], ['contract', cid]];
  const confirm = useAction((v: string | null) => api(`/fields/${f.id}/confirm`, { method: 'POST', body: { value: v } }), { invalidate: inv, success: L('Übernommen.', 'Saved.'), onSuccess: () => setEditing(false) });
  const reject = useAction(() => api(`/fields/${f.id}/reject`, { method: 'POST' }), { invalidate: inv, success: L('Als nicht zutreffend markiert.', 'Marked as not applicable.') });
  const decided = f.status !== 'suggested';
  const shown = f.confirmed_value ?? f.suggested_value;
  const conf = Math.round(f.confidence * 100);
  return (
    <li className={cx('px-5 py-4', selected && 'bg-brand-50')}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-semibold tracking-wide text-muted uppercase"><FieldLabel k={f.key} /></p>
          <p className="mt-0.5 text-base font-medium"><FieldValue k={f.key} value={shown} /></p>
          {f.status === 'corrected' && f.suggested_value && (
            <p className="text-xs text-muted">{L('Vorschlag war', 'Suggestion was')}: <FieldValue k={f.key} value={f.suggested_value} /></p>
          )}
        </div>
        <div className="flex shrink-0 flex-col items-end gap-1">
          <StatusBadge status={f.suggested_value == null && f.status === 'suggested' ? 'missing' : f.status} />
          {f.suggested_value != null && <span className="text-xs text-muted">{L(`Sicherheit ${conf} %`, `Confidence ${conf}%`)}</span>}
        </div>
      </div>
      {f.citations.length > 0 && (
        <button onClick={onSelect} className="mt-2 inline-flex items-start gap-1.5 rounded-md text-left text-xs text-brand-700 hover:underline" aria-pressed={selected}>
          <Quote className="mt-0.5 size-3.5 shrink-0" aria-hidden />
          <span>
            {L(`Seite ${f.citations[0].page_no}`, `Page ${f.citations[0].page_no}`)}: „{f.citations[0].quote.slice(0, 120)}{f.citations[0].quote.length > 120 ? '…' : ''}“
          </span>
        </button>
      )}
      {canEdit && editing && (
        <div className="mt-3 space-y-2">
          <FieldEditor k={f.key} initial={shown ?? null} onChange={setValue} />
          <div className="flex gap-2">
            <Button size="sm" onClick={() => confirm.mutate(value)} loading={confirm.isPending} disabled={!value}>{L('Korrektur speichern', 'Save correction')}</Button>
            <Button size="sm" variant="ghost" onClick={() => setEditing(false)}>{L('Abbrechen', 'Cancel')}</Button>
          </div>
        </div>
      )}
      {canEdit && !editing && (
        <div className="mt-3 flex flex-wrap gap-2">
          {!decided && f.suggested_value != null && (
            <Button size="sm" onClick={() => confirm.mutate(null)} loading={confirm.isPending}>
              <Check className="size-4" aria-hidden /> {L('Bestätigen', 'Confirm')}
            </Button>
          )}
          <Button size="sm" variant="secondary" onClick={() => setEditing(true)}>
            <Pencil className="size-4" aria-hidden /> {f.suggested_value == null && !decided ? L('Wert eintragen', 'Enter value') : L('Korrigieren', 'Correct')}
          </Button>
          {!decided && (
            <Button size="sm" variant="ghost" onClick={() => reject.mutate()} loading={reject.isPending}>
              <X className="size-4" aria-hidden /> {L('Trifft nicht zu', 'Not applicable')}
            </Button>
          )}
        </div>
      )}
    </li>
  );
}

export default function ReviewPage() {
  const { id } = useParams<{ id: string }>();
  const L = useL();
  const router = useRouter();
  const qc = useQueryClient();
  const contract = useQuery({ queryKey: ['contract', id], queryFn: () => api<ContractDetail>(`/contracts/${id}`) });
  const ex = useQuery({
    queryKey: ['extraction', id],
    queryFn: () => api<ExtractionOut>(`/contracts/${id}/extraction`),
    refetchInterval: (q) => (q.state.data?.job && ['queued', 'running'].includes(q.state.data.job.status) ? 2000 : false),
  });
  const [sel, setSel] = useState<string | null>(null);
  const fields = ex.data?.fields ?? [];
  const selected = fields.find((f) => f.id === sel) ?? fields.find((f) => f.citations.length) ?? null;
  const quote = selected?.citations[0] ?? null;
  const pageRef = useRef<HTMLDivElement>(null);
  const confirmAll = useAction(() => api(`/contracts/${id}/extraction/confirm-all`, { method: 'POST' }), {
    invalidate: [['extraction', id], ['contract', id]],
    success: L('Alle offenen Vorschläge bestätigt.', 'All open suggestions confirmed.'),
  });
  const rerun = useAction(() => api(`/contracts/${id}/extraction/rerun`, { method: 'POST' }), { invalidate: [['extraction', id]], success: L('Auswertung gestartet.', 'Analysis started.') });
  const submit = useAction(() => api(`/contracts/${id}/submit`, { method: 'POST', body: { message: '' } }), {
    success: L('Zur Freigabe eingereicht.', 'Submitted for approval.'),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['contract', id] });
      router.push(`/app/vertraege/${id}?tab=freigabe`);
    },
  });
  const running = ex.data?.job && ['queued', 'running'].includes(ex.data.job.status);
  const pages = useMemo(() => ex.data?.pages ?? [], [ex.data]);

  if (ex.isLoading || contract.isLoading) return <LoadingState rows={8} />;
  if (ex.error || !ex.data || !contract.data) return <ErrorState error={ex.error ?? contract.error} retry={() => ex.refetch()} />;
  const c = contract.data;
  const canSubmit = ex.data.can_edit && ex.data.pending === 0 && fields.length > 0 && ['draft', 'in_review'].includes(c.status);

  return (
    <>
      <PageHeader
        title={L('Vorschläge prüfen', 'Review suggestions')}
        back={{ href: `/app/vertraege/${id}`, label: c.title }}
        description={L(
          'Links der Vertragstext mit der markierten Belegstelle, rechts die vorgeschlagenen Daten. Erst bestätigte Werte zählen für Fristen und Berichte.',
          'On the left the contract text with the highlighted source, on the right the suggested data. Only confirmed values count for deadlines and reports.',
        )}
        actions={
          ex.data.can_edit && (
            <>
              <Button variant="secondary" onClick={() => rerun.mutate()} loading={rerun.isPending} disabled={!!running}>
                <RefreshCw className="size-4" aria-hidden /> {L('Neu auswerten', 'Re-analyse')}
              </Button>
              <Button variant="secondary" onClick={() => confirmAll.mutate()} loading={confirmAll.isPending} disabled={!ex.data.pending}>
                <CheckCheck className="size-4" aria-hidden /> {L('Rest bestätigen', 'Confirm the rest')}
              </Button>
              <Button onClick={() => submit.mutate()} loading={submit.isPending} disabled={!canSubmit}>
                <Send className="size-4" aria-hidden /> {L('Zur Freigabe einreichen', 'Submit for approval')}
              </Button>
            </>
          )
        }
      />
      {running && (
        <Alert tone="info">
          <Spinner label={L('Der Vertrag wird gelesen und ausgewertet …', 'The contract is being read and analysed …')} />
        </Alert>
      )}
      {ex.data.job?.status === 'failed' && <Alert tone="danger" title={L('Auswertung fehlgeschlagen', 'Analysis failed')}>{ex.data.job.error}</Alert>}
      {ex.data.text_quality === 'low' && (
        <Alert tone="warning" title={L('Wenig lesbarer Text', 'Little readable text')}>
          {L('Die Datei enthält kaum Text (vermutlich ein Scan). Bitte Werte von Hand eintragen.', 'The file contains little text (probably a scan). Please enter values manually.')}
        </Alert>
      )}
      <div className="mt-4 grid gap-6 xl:grid-cols-[minmax(0,1.25fr)_minmax(22rem,1fr)]">
        <Card className="min-w-0">
          <CardHeader title={L(`Vertragstext · Fassung ${ex.data.version_no ?? '–'}`, `Contract text · version ${ex.data.version_no ?? '–'}`)} description={quote ? L(`Markiert: Seite ${quote.page_no}`, `Highlighted: page ${quote.page_no}`) : undefined} />
          <div ref={pageRef} className="max-h-[75vh] space-y-6 overflow-y-auto p-5" tabIndex={0} aria-label={L('Vertragstext', 'Contract text')}>
            {pages.length === 0 && <p className="text-sm text-muted">{L('Noch kein Text vorhanden.', 'No text yet.')}</p>}
            {pages.map((p) => (
              <section key={p.page_no} aria-label={L(`Seite ${p.page_no}`, `Page ${p.page_no}`)}>
                <p className="mb-2 text-xs font-semibold tracking-wide text-muted uppercase">{L('Seite', 'Page')} {p.page_no}</p>
                <div className="font-serif text-[15px] leading-relaxed whitespace-pre-wrap">
                  <Highlighted text={p.text} quote={quote && quote.page_no === p.page_no ? quote.quote : null} active={!!quote && quote.page_no === p.page_no} />
                </div>
              </section>
            ))}
          </div>
        </Card>
        <div className="space-y-4">
          <Card>
            <CardHeader
              title={L('Vorgeschlagene Daten', 'Suggested data')}
              action={ex.data.pending ? <Badge tone="purple">{L(`${ex.data.pending} offen`, `${ex.data.pending} open`)}</Badge> : <Badge tone="green">{L('Alles geprüft', 'All reviewed')}</Badge>}
            />
            {fields.length === 0 ? (
              <p className="p-5 text-sm text-muted">{running ? L('Wird ausgewertet …', 'Analysing …') : L('Keine Vorschläge.', 'No suggestions.')}</p>
            ) : (
              <ul className="divide-y divide-line">
                {fields.map((f) => (
                  <FieldRow key={f.id} f={f} cid={id} selected={selected?.id === f.id} onSelect={() => setSel(f.id)} canEdit={ex.data.can_edit} />
                ))}
              </ul>
            )}
          </Card>
          <RdgNote />
          {ex.data.job && <p className="text-xs text-muted">{L('Ausgewertet mit', 'Analysed with')}: {ex.data.job.provider === 'stub' ? L('Regelwerk (ohne KI-Dienst)', 'rule engine (no AI service)') : ex.data.job.provider}</p>}
        </div>
      </div>
    </>
  );
}
