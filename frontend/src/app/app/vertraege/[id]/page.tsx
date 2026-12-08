'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ClipboardCheck, MessageSquareText, Trash2 } from 'lucide-react';
import { useParams, useRouter } from 'next/navigation';
import { Suspense, useState } from 'react';
import { Overview } from '@/components/contract/overview';
import { AccessTab, ApprovalTab, CommentsTab, DeadlinesTab, ObligationsTab, RisksTab, TimelineTab, VersionsTab } from '@/components/contract/tabs';
import { useAction } from '@/components/hooks';
import { Button, ConfirmDialog, ErrorState, LinkButton, LoadingState, PageHeader, StatusBadge, cx } from '@/components/ui';
import { api } from '@/lib/api';
import { useL } from '@/lib/i18n';
import type { ContractDetail } from '@/lib/types';
import { useParamsState } from '@/lib/use-params-state';

type Tab = 'uebersicht' | 'fristen' | 'risiken' | 'pflichten' | 'freigabe' | 'fassungen' | 'kommentare' | 'verlauf' | 'zugriff';

function Detail() {
  const { id } = useParams<{ id: string }>();
  const L = useL();
  const router = useRouter();
  const qc = useQueryClient();
  const { get, set } = useParamsState<'tab'>();
  const tab = (get('tab') || 'uebersicht') as Tab;
  const q = useQuery({ queryKey: ['contract', id], queryFn: () => api<ContractDetail>(`/contracts/${id}`) });
  const [del, setDel] = useState(false);
  const [end, setEnd] = useState(false);
  const remove = useAction(() => api(`/contracts/${id}`, { method: 'DELETE' }), { success: L('Entwurf gelöscht.', 'Draft deleted.'), onSuccess: async () => { await qc.invalidateQueries({ queryKey: ['contracts'] }); router.push('/app/vertraege'); } });
  const finish = useAction(() => api(`/contracts/${id}/end`, { method: 'POST' }), { invalidate: [['contract', id]], success: L('Vertrag als beendet markiert.', 'Contract marked as ended.'), onSuccess: () => setEnd(false) });
  if (q.isLoading) return <LoadingState rows={8} />;
  if (q.error || !q.data) return <ErrorState error={q.error} retry={() => q.refetch()} />;
  const c = q.data;
  const tabs: [Tab, string][] = [
    ['uebersicht', L('Übersicht', 'Overview')], ['fristen', L('Fristen', 'Deadlines')], ['risiken', L('Risiken', 'Risks') + (c.open_risks ? ` (${c.open_risks})` : '')],
    ['pflichten', L('Pflichten', 'Obligations')], ['freigabe', L('Freigabe', 'Approval')], ['fassungen', L('Dateien', 'Files')], ['kommentare', L('Kommentare', 'Comments')],
    ['verlauf', L('Verlauf', 'History')], ['zugriff', L('Zugriff', 'Access')],
  ];
  return (
    <>
      <PageHeader
        back={{ href: '/app/vertraege', label: L('Verträge', 'Contracts') }}
        title={c.title}
        description={<span className="inline-flex flex-wrap items-center gap-2">{c.reference} · {c.type_name} <StatusBadge status={c.status} />{c.approval?.status === 'pending' && <span>· {L(`Freigabe Schritt ${c.approval.current_step} von ${c.approval.step_count}`, `Approval step ${c.approval.current_step} of ${c.approval.step_count}`)}</span>}</span>}
        actions={
          <>
            <LinkButton variant="secondary" href={`/app/fragen?contract=${c.id}`}><MessageSquareText className="size-4" aria-hidden />{L('Frage stellen', 'Ask a question')}</LinkButton>
            <LinkButton variant={c.status === 'in_review' || c.status === 'draft' ? 'primary' : 'secondary'} href={`/app/vertraege/${c.id}/pruefung`}><ClipboardCheck className="size-4" aria-hidden />{L('Prüfansicht', 'Review')}</LinkButton>
            {c.can_edit && c.status === 'draft' && <Button variant="danger" onClick={() => setDel(true)}><Trash2 className="size-4" aria-hidden />{L('Entwurf löschen', 'Delete draft')}</Button>}
            {c.can_edit && c.status === 'notice_given' && <Button variant="secondary" onClick={() => setEnd(true)}>{L('Als beendet markieren', 'Mark as ended')}</Button>}
          </>
        }
      />
      <div role="tablist" aria-label={L('Bereiche des Vertrags', 'Contract sections')} className="mb-6 flex gap-1 overflow-x-auto border-b border-line">
        {tabs.map(([k, label]) => (
          <button key={k} role="tab" aria-selected={tab === k} onClick={() => set({ tab: k === 'uebersicht' ? null : k })}
            className={cx('-mb-px border-b-2 px-3 py-2 text-sm font-medium whitespace-nowrap', tab === k ? 'border-brand-600 text-brand-800' : 'border-transparent text-muted hover:text-ink')}>
            {label}
          </button>
        ))}
      </div>
      <div role="tabpanel">
        {tab === 'uebersicht' && <Overview c={c} />}
        {tab === 'fristen' && <DeadlinesTab c={c} />}
        {tab === 'risiken' && <RisksTab c={c} />}
        {tab === 'pflichten' && <ObligationsTab c={c} />}
        {tab === 'freigabe' && <ApprovalTab c={c} />}
        {tab === 'fassungen' && <VersionsTab c={c} />}
        {tab === 'kommentare' && <CommentsTab c={c} />}
        {tab === 'verlauf' && <TimelineTab c={c} />}
        {tab === 'zugriff' && <AccessTab c={c} />}
      </div>
      <ConfirmDialog open={del} onClose={() => setDel(false)} onConfirm={() => remove.mutate()} loading={remove.isPending} danger title={L('Entwurf löschen?', 'Delete draft?')} confirmLabel={L('Endgültig löschen', 'Delete permanently')}>
        {L('Der Entwurf und alle Dateien werden gelöscht. Das kann nicht rückgängig gemacht werden.', 'The draft and all files are deleted. This cannot be undone.')}
      </ConfirmDialog>
      <ConfirmDialog open={end} onClose={() => setEnd(false)} onConfirm={() => finish.mutate()} loading={finish.isPending} title={L('Vertrag beenden?', 'End contract?')} confirmLabel={L('Als beendet markieren', 'Mark as ended')}>
        {L('Ab jetzt läuft die gesetzliche Aufbewahrungsfrist.', 'From now on the statutory retention period runs.')}
      </ConfirmDialog>
    </>
  );
}

export default function Page() {
  return (
    <Suspense>
      <Detail />
    </Suspense>
  );
}
