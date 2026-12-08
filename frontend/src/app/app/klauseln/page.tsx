'use client';

import { useQuery } from '@tanstack/react-query';
import { Plus } from 'lucide-react';
import Link from 'next/link';
import { useState } from 'react';
import { useAction } from '@/components/hooks';
import { DateText } from '@/components/shared';
import { Badge, Button, Card, EmptyState, ErrorState, Field, Input, LoadingState, Modal, PageHeader, Textarea } from '@/components/ui';
import { api } from '@/lib/api';
import { useL } from '@/lib/i18n';
import { can, useMe } from '@/lib/session';
import type { ClauseOut } from '@/lib/types';

export default function Clauses() {
  const L = useL();
  const me = useMe();
  const [search, setSearch] = useState('');
  const q = useQuery({ queryKey: ['clauses', search], queryFn: () => api<ClauseOut[]>('/clauses', { query: { q: search } }) });
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ key: '', title: '', category: '', body: '' });
  const create = useAction(() => api('/clauses', { method: 'POST', body: form }), { invalidate: [['clauses']], onSuccess: () => setOpen(false) });
  const cats = new Map<string, ClauseOut[]>();
  for (const c of q.data ?? []) cats.set(c.category || '–', [...(cats.get(c.category || '–') ?? []), c]);
  return (
    <>
      <PageHeader title={L('Klauselbibliothek', 'Clause library')} description={L('Freigegebene Standardklauseln mit Versionsverlauf. Vorlagen verwenden immer die aktuelle Fassung.', 'Approved standard clauses with version history. Templates always use the current version.')}
        actions={can.manageClauses(me.data?.role) && <Button onClick={() => setOpen(true)}><Plus className="size-4" aria-hidden />{L('Klausel anlegen', 'Add clause')}</Button>} />
      <Card className="mb-6 p-4"><label><span className="sr-only">{L('Suche', 'Search')}</span><Input type="search" value={search} onChange={(e) => setSearch(e.target.value)} placeholder={L('Klauseln durchsuchen', 'Search clauses')} /></label></Card>
      {q.isLoading ? <LoadingState /> : q.error ? <ErrorState error={q.error} retry={() => q.refetch()} /> : !q.data?.length ? <Card><EmptyState title={L('Keine Klauseln', 'No clauses')} /></Card> : (
        <div className="space-y-6">
          {[...cats.entries()].map(([cat, rows]) => (
            <section key={cat}>
              <h2 className="mb-2 text-sm font-semibold tracking-wide text-muted uppercase">{cat}</h2>
              <ul className="grid gap-4 lg:grid-cols-2">
                {rows.map((c) => (
                  <li key={c.id}>
                    <Link href={`/app/klauseln/${c.id}`} className="block h-full rounded-card border border-line bg-white p-5 shadow-sm hover:border-brand-500">
                      <div className="flex items-center justify-between gap-2"><h3 className="font-semibold">{c.title}</h3><Badge tone="brand">v{c.current_version}</Badge></div>
                      <p className="mt-2 line-clamp-3 font-serif text-sm text-muted">{c.current_body}</p>
                      <p className="mt-2 text-xs text-muted">{c.key} · {L('geändert', 'changed')} <DateText value={c.updated_at} /></p>
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
      )}
      <Modal open={open} onClose={() => setOpen(false)} wide title={L('Klausel anlegen', 'Add clause')} footer={<><Button variant="secondary" onClick={() => setOpen(false)}>{L('Abbrechen', 'Cancel')}</Button><Button onClick={() => create.mutate()} loading={create.isPending} disabled={!form.key || form.title.length < 3 || form.body.length < 10}>{L('Speichern', 'Save')}</Button></>}>
        <div className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-3">
            <Field label={L('Schlüssel', 'Key')} required hint="a-z, 0-9, _">{(p) => <Input {...p} value={form.key} onChange={(e) => setForm({ ...form, key: e.target.value.toLowerCase().replace(/[^a-z0-9_]/g, '') })} />}</Field>
            <Field label={L('Titel', 'Title')} required className="sm:col-span-2">{(p) => <Input {...p} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />}</Field>
          </div>
          <Field label={L('Kategorie', 'Category')}>{(p) => <Input {...p} value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} />}</Field>
          <Field label={L('Text', 'Text')} required>{(p) => <Textarea {...p} rows={8} value={form.body} onChange={(e) => setForm({ ...form, body: e.target.value })} />}</Field>
        </div>
      </Modal>
    </>
  );
}
