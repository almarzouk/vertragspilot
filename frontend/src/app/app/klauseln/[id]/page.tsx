'use client';

import { useQuery } from '@tanstack/react-query';
import { useParams } from 'next/navigation';
import { useState } from 'react';
import { useAction } from '@/components/hooks';
import { DateTimeText } from '@/components/shared';
import { Badge, Button, Card, CardHeader, ErrorState, Field, Input, LoadingState, PageHeader, Textarea } from '@/components/ui';
import { api } from '@/lib/api';
import { useL } from '@/lib/i18n';
import { can, useMe } from '@/lib/session';
import type { ClauseOut } from '@/lib/types';

export default function ClausePage() {
  const { id } = useParams<{ id: string }>();
  const L = useL();
  const me = useMe();
  const q = useQuery({ queryKey: ['clause', id], queryFn: () => api<ClauseOut>(`/clauses/${id}`) });
  const [body, setBody] = useState<string | null>(null);
  const [note, setNote] = useState('');
  const inv = [['clause', id], ['clauses']];
  const save = useAction(() => api(`/clauses/${id}/versions`, { method: 'POST', body: { body, note } }), { invalidate: inv, success: L('Neue Fassung freigegeben.', 'New version approved.'), onSuccess: () => (setBody(null), setNote('')) });
  const restore = useAction((v: number) => api(`/clauses/${id}/restore/${v}`, { method: 'POST' }), { invalidate: inv, success: L('Fassung wiederhergestellt.', 'Version restored.') });
  if (q.isLoading) return <LoadingState rows={6} />;
  if (q.error || !q.data) return <ErrorState error={q.error} retry={() => q.refetch()} />;
  const c = q.data;
  const editable = can.manageClauses(me.data?.role);
  return (
    <>
      <PageHeader back={{ href: '/app/klauseln', label: L('Klauselbibliothek', 'Clause library') }} title={c.title} description={`${c.category} · ${c.key}`} />
      <div className="grid gap-6 xl:grid-cols-[3fr_2fr]">
        <Card>
          <CardHeader title={L(`Aktuelle Fassung v${c.current_version}`, `Current version v${c.current_version}`)} action={editable && body === null && <Button size="sm" variant="secondary" onClick={() => setBody(c.current_body)}>{L('Neue Fassung', 'New version')}</Button>} />
          {body === null ? <p className="p-5 font-serif whitespace-pre-wrap">{c.current_body}</p> : (
            <div className="space-y-3 p-5">
              <Field label={L('Text', 'Text')}>{(p) => <Textarea {...p} rows={10} value={body} onChange={(e) => setBody(e.target.value)} />}</Field>
              <Field label={L('Änderungsnotiz', 'Change note')}>{(p) => <Input {...p} value={note} onChange={(e) => setNote(e.target.value)} />}</Field>
              <div className="flex gap-2"><Button onClick={() => save.mutate()} loading={save.isPending}>{L('Als neue Fassung freigeben', 'Approve as new version')}</Button><Button variant="ghost" onClick={() => setBody(null)}>{L('Abbrechen', 'Cancel')}</Button></div>
            </div>
          )}
          {c.used_in && c.used_in.length > 0 && <p className="border-t border-line px-5 py-3 text-sm text-muted">{L('Verwendet in', 'Used in')}: {c.used_in.join(', ')}</p>}
        </Card>
        <Card>
          <CardHeader title={L('Versionen', 'Versions')} />
          <ol className="divide-y divide-line">
            {c.versions?.map((v) => (
              <li key={v.id} className="px-5 py-3 text-sm">
                <div className="flex items-center justify-between gap-2">
                  <p className="font-medium">v{v.version} {v.version === c.current_version && <Badge tone="green">{L('aktuell', 'current')}</Badge>}</p>
                  {editable && v.version !== c.current_version && <Button size="sm" variant="ghost" onClick={() => restore.mutate(v.version)}>{L('Wiederherstellen', 'Restore')}</Button>}
                </div>
                <p className="text-xs text-muted">{v.note} · <DateTimeText value={v.created_at} /></p>
                <details className="mt-1"><summary className="cursor-pointer text-xs text-brand-700">{L('Text anzeigen', 'Show text')}</summary><p className="mt-1 font-serif whitespace-pre-wrap">{v.body}</p></details>
              </li>
            ))}
          </ol>
        </Card>
      </div>
    </>
  );
}
