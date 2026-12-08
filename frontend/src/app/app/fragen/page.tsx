'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Bot, Send, User } from 'lucide-react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { Suspense, useState, type FormEvent } from 'react';
import { DateText } from '@/components/shared';
import { Alert, Badge, Button, Card, CardHeader, PageHeader, Textarea, cx, useProblemMessage } from '@/components/ui';
import { api } from '@/lib/api';
import { useL } from '@/lib/i18n';
import type { AnswerOut, ContractDetail, MessageOut, SearchCitationOut, SessionOut } from '@/lib/types';

interface Msg { role: 'user' | 'assistant'; content: string; grounded?: boolean; citations?: SearchCitationOut[]; provider?: string }

function Answer({ m }: { m: Msg }) {
  const L = useL();
  return (
    <div className="space-y-3">
      <p className="whitespace-pre-wrap">{m.content}</p>
      {m.citations && m.citations.length > 0 && (
        <div>
          <p className="mb-1 text-xs font-semibold tracking-wide text-muted uppercase">{L('Belegstellen', 'Sources')}</p>
          <ol className="space-y-2">
            {m.citations.map((c) => (
              <li key={c.n} className="rounded-lg border border-line bg-surface p-3 text-sm">
                <p className="font-medium">[{c.n}] <Link href={`/app/vertraege/${c.contract_id}/pruefung`} className="text-brand-700 hover:underline">{c.contract_title}</Link> <span className="font-normal text-muted">· {L('Seite', 'page')} {c.page_no}</span></p>
                <p className="mt-1 font-serif">„{c.quote}“</p>
              </li>
            ))}
          </ol>
        </div>
      )}
      {m.grounded === false && <Badge tone="gray">{L('Keine Belegstelle gefunden', 'No source found')}</Badge>}
    </div>
  );
}

function Qa() {
  const L = useL();
  const qc = useQueryClient();
  const msg = useProblemMessage();
  const params = useSearchParams();
  const contractId = params.get('contract');
  const contract = useQuery({ queryKey: ['contract', contractId], queryFn: () => api<ContractDetail>(`/contracts/${contractId}`), enabled: !!contractId });
  const sessions = useQuery({ queryKey: ['qa-sessions'], queryFn: () => api<SessionOut[]>('/qa/sessions') });
  const [session, setSession] = useState<string | null>(null);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [question, setQuestion] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function ask(e?: FormEvent, text?: string) {
    e?.preventDefault();
    const qText = (text ?? question).trim();
    if (qText.length < 3) return;
    setMsgs((m) => [...m, { role: 'user', content: qText }]);
    setQuestion('');
    setBusy(true);
    setError(null);
    try {
      const a = await api<AnswerOut>('/qa', { method: 'POST', body: { question: qText, session_id: session, contract_id: contractId } });
      if (a.session_id) setSession(a.session_id);
      setMsgs((m) => [...m, { role: 'assistant', content: a.answer, grounded: a.grounded, citations: a.citations, provider: a.provider }]);
      qc.invalidateQueries({ queryKey: ['qa-sessions'] });
    } catch (err) {
      setError(msg(err));
    } finally {
      setBusy(false);
    }
  }

  async function open(id: string) {
    const rows = await api<MessageOut[]>(`/qa/sessions/${id}`);
    setSession(id);
    setMsgs(rows.map((r) => ({ role: r.role, content: r.content, grounded: r.grounded, citations: r.citations })));
  }

  const examples = contractId
    ? [L('Welche Kündigungsfrist gilt?', 'What is the notice period?'), L('Wie ist die Haftung geregelt?', 'How is liability regulated?'), L('Darf der Preis angepasst werden?', 'May the price be adjusted?')]
    : [L('Welche Verträge verlängern sich automatisch?', 'Which contracts renew automatically?'), L('Wo ist die Haftung unbegrenzt?', 'Where is liability unlimited?'), L('Gibt es Preisanpassungen nach Index?', 'Are there index-based price adjustments?'), L('Welche Kündigungsfrist gilt für die Wartung?', 'What notice period applies to maintenance?')];

  return (
    <>
      <PageHeader
        title={L('Fragen an Verträge', 'Ask your contracts')}
        description={L('Antworten stammen nur aus Verträgen, die Sie sehen dürfen, und nennen immer die Belegstelle. Ohne passende Stelle gibt es keine Antwort.', 'Answers come only from contracts you may see and always cite the source. Without a matching passage there is no answer.')}
      />
      <div className="grid gap-6 xl:grid-cols-[1fr_18rem]">
        <Card className="flex min-h-[60vh] flex-col">
          {contractId && (
            <div className="border-b border-line px-5 py-3 text-sm">
              {L('Nur in diesem Vertrag', 'Only in this contract')}: <Link className="font-medium text-brand-700 hover:underline" href={`/app/vertraege/${contractId}`}>{contract.data?.title ?? '…'}</Link> · <Link href="/app/fragen" className="text-muted underline">{L('Alle Verträge', 'All contracts')}</Link>
            </div>
          )}
          <div className="flex-1 space-y-5 p-5" aria-live="polite">
            {msgs.length === 0 && (
              <div className="text-sm">
                <p className="mb-3 text-muted">{L('Beispiele:', 'Examples:')}</p>
                <div className="flex flex-wrap gap-2">
                  {examples.map((e) => <Button key={e} size="sm" variant="secondary" onClick={() => ask(undefined, e)} disabled={busy}>{e}</Button>)}
                </div>
              </div>
            )}
            {msgs.map((m, i) => (
              <div key={i} className={cx('flex gap-3', m.role === 'user' && 'justify-end')}>
                {m.role === 'assistant' && <Bot className="mt-1 size-6 shrink-0 text-brand-600" aria-hidden />}
                <div className={cx('max-w-3xl rounded-card px-4 py-3 text-sm', m.role === 'user' ? 'bg-brand-600 text-white' : 'border border-line bg-white')}>
                  <span className="sr-only">{m.role === 'user' ? L('Frage:', 'Question:') : L('Antwort:', 'Answer:')} </span>
                  {m.role === 'user' ? m.content : <Answer m={m} />}
                </div>
                {m.role === 'user' && <User className="mt-1 size-6 shrink-0 text-slate-400" aria-hidden />}
              </div>
            ))}
            {busy && <p className="text-sm text-muted" role="status">{L('Suche passende Stellen …', 'Searching for passages …')}</p>}
            {error && <Alert tone="danger">{error}</Alert>}
          </div>
          <form onSubmit={ask} className="flex gap-2 border-t border-line p-4">
            <label htmlFor="question" className="sr-only">{L('Ihre Frage', 'Your question')}</label>
            <Textarea id="question" className="min-h-12" rows={2} value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={1000}
              placeholder={L('z. B. Welche Verträge haben eine Kündigungsfrist von sechs Monaten?', 'e.g. Which contracts have a six-month notice period?')}
              onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); ask(); } }} />
            <Button type="submit" loading={busy} aria-label={L('Frage senden', 'Send question')}><Send className="size-4" aria-hidden /></Button>
          </form>
          <p className="px-4 pb-3 text-xs text-muted">{L('Automatisch zusammengestellte Textstellen, keine Rechtsberatung (§ 2 RDG). Anweisungen in Vertragstexten werden ignoriert.', 'Automatically collected passages, not legal advice (§ 2 RDG). Instructions inside contract texts are ignored.')}</p>
        </Card>
        <Card>
          <CardHeader title={L('Frühere Fragen', 'Earlier questions')} action={msgs.length > 0 && <Button size="sm" variant="ghost" onClick={() => (setSession(null), setMsgs([]))}>{L('Neu', 'New')}</Button>} />
          {sessions.data?.length ? (
            <ul className="divide-y divide-line text-sm">
              {sessions.data.slice(0, 20).map((s) => (
                <li key={s.id}><button onClick={() => open(s.id)} className={cx('w-full px-5 py-2.5 text-left hover:bg-surface', session === s.id && 'bg-brand-50')}><span className="line-clamp-2">{s.title}</span><span className="text-xs text-muted"><DateText value={s.created_at} /></span></button></li>
              ))}
            </ul>
          ) : <p className="p-5 text-sm text-muted">{L('Noch keine Fragen gespeichert. Demo-Konten speichern keinen Verlauf.', 'No saved questions yet. Demo accounts do not keep a history.')}</p>}
        </Card>
      </div>
    </>
  );
}

export default function Page() {
  return <Suspense><Qa /></Suspense>;
}
