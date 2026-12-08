'use client';

import { useState } from 'react';
import { useL } from '@/lib/i18n';
import type { DeadlineOut } from '@/lib/types';
import { api } from '@/lib/api';
import { useAction } from './hooks';
import { DateText } from './shared';
import { Alert, Button, Checkbox, Field, Modal, Textarea } from './ui';

export function DecisionButtons({ d, invalidate }: { d: DeadlineOut; invalidate: unknown[][] }) {
  const L = useL();
  const [mode, setMode] = useState<'terminate' | 'renew' | null>(null);
  const [comment, setComment] = useState('');
  const [letter, setLetter] = useState(true);
  const decide = useAction(
    () => api<DeadlineOut>(`/deadlines/${d.id}/decision`, { method: 'POST', body: { decision: mode, comment, generate_letter: letter } }),
    { invalidate, success: mode === 'terminate' ? L('Kündigung entschieden.', 'Termination decided.') : L('Verlängerung entschieden.', 'Renewal decided.'), onSuccess: () => setMode(null) },
  );
  if (d.status !== 'open') return null;
  return (
    <>
      <div className="flex flex-wrap gap-2">
        <Button size="sm" variant="danger" onClick={() => setMode('terminate')}>{L('Kündigen', 'Terminate')}</Button>
        <Button size="sm" variant="secondary" onClick={() => setMode('renew')}>{L('Verlängern lassen', 'Let it renew')}</Button>
      </div>
      <Modal
        open={!!mode}
        onClose={() => setMode(null)}
        title={mode === 'terminate' ? L('Vertrag kündigen', 'Terminate contract') : L('Verlängerung bestätigen', 'Confirm renewal')}
        footer={
          <>
            <Button variant="secondary" onClick={() => setMode(null)}>{L('Abbrechen', 'Cancel')}</Button>
            <Button variant={mode === 'terminate' ? 'danger' : 'primary'} onClick={() => decide.mutate()} loading={decide.isPending}>{L('Entscheidung speichern', 'Save decision')}</Button>
          </>
        }
      >
        <div className="space-y-4 text-sm">
          <p>
            <strong>{d.contract_title}</strong>
            <br />
            {L('Laufzeitende', 'Term ends')} <DateText value={d.term_end} />, {L('Kündigung muss zugehen bis', 'notice must be received by')} <DateText value={d.due_on} />.
          </p>
          {mode === 'terminate' ? (
            <>
              <Checkbox checked={letter} onChange={(e) => setLetter(e.target.checked)} label={L('Kündigungsschreiben aus der Vorlage erzeugen', 'Generate termination letter from template')} description={L('Das Schreiben erscheint unter Dokumente und muss noch unterschrieben und nachweisbar zugestellt werden.', 'The letter appears under documents and still has to be signed and delivered with proof.')} />
              <Alert tone="warning">{L('Die Kündigung wirkt erst mit Zugang beim Vertragspartner (§ 130 BGB). Bitte mit Nachweis versenden.', 'Notice is effective only when received by the counterparty (§ 130 BGB). Please send with proof of delivery.')}</Alert>
            </>
          ) : (
            <p className="text-muted">{L('Der Vertrag läuft weiter, die nächste Frist wird automatisch berechnet.', 'The contract continues; the next deadline is calculated automatically.')}</p>
          )}
          <Field label={L('Kommentar', 'Comment')}>{(p) => <Textarea {...p} value={comment} onChange={(e) => setComment(e.target.value)} maxLength={2000} />}</Field>
        </div>
      </Modal>
    </>
  );
}
