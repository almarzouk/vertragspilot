'use client';

import { useQuery } from '@tanstack/react-query';
import Link from 'next/link';
import { Suspense, useState, type FormEvent } from 'react';
import { useTypeName, useTypes } from '@/components/shared';
import { Button, Card, EmptyState, ErrorState, Input, LoadingState, PageHeader, Select, StatusBadge } from '@/components/ui';
import { api } from '@/lib/api';
import { useL } from '@/lib/i18n';
import type { SearchHit } from '@/lib/types';
import { useParamsState } from '@/lib/use-params-state';

function Search() {
  const L = useL();
  const types = useTypes();
  const typeName = useTypeName();
  const { get, set } = useParamsState<'q' | 'type_id'>();
  const [text, setText] = useState(get('q'));
  const query = { q: get('q'), type_id: get('type_id') };
  const q = useQuery({ queryKey: ['search', query], queryFn: () => api<SearchHit[]>('/search', { query }), enabled: query.q.length >= 2 });
  const submit = (e: FormEvent) => { e.preventDefault(); set({ q: text.trim() }); };
  return (
    <>
      <PageHeader title={L('Volltextsuche', 'Full-text search')} description={L('Sucht im Text aller Verträge, die Sie sehen dürfen, nach Wörtern und ähnlicher Bedeutung.', 'Searches the text of all contracts you may see, by words and similar meaning.')} />
      <Card className="mb-6 p-4">
        <form onSubmit={submit} role="search" className="grid gap-3 sm:grid-cols-[1fr_14rem_auto]">
          <label><span className="sr-only">{L('Suchbegriff', 'Search term')}</span><Input type="search" value={text} onChange={(e) => setText(e.target.value)} placeholder={L('z. B. Vertragsstrafe, Verbraucherpreisindex, Gerichtsstand', 'e.g. penalty, consumer price index, jurisdiction')} /></label>
          <label><span className="sr-only">{L('Vertragsart', 'Type')}</span><Select value={get('type_id')} onChange={(e) => set({ type_id: e.target.value })}><option value="">{L('Alle Arten', 'All types')}</option>{types.data?.map((t) => <option key={t.id} value={t.id}>{typeName(t)}</option>)}</Select></label>
          <Button type="submit">{L('Suchen', 'Search')}</Button>
        </form>
      </Card>
      {!query.q ? null : q.isLoading ? <LoadingState rows={5} /> : q.error ? <ErrorState error={q.error} retry={() => q.refetch()} /> : !q.data?.length ? <Card><EmptyState title={L('Keine Treffer', 'No results')} /></Card> : (
        <Card>
          <ul className="divide-y divide-line">
            {q.data.map((h, i) => (
              <li key={i} className="px-5 py-4 text-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <Link href={`/app/vertraege/${h.contract_id}/pruefung`} className="font-medium hover:text-brand-700 hover:underline">{h.contract_title}</Link>
                  <span className="flex items-center gap-2 text-xs text-muted">{h.contract_reference} · {L('Seite', 'page')} {h.page_no} <StatusBadge status={h.status} /></span>
                </div>
                <p className="mt-1 font-serif text-muted">… {h.snippet} …</p>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </>
  );
}

export default function Page() {
  return <Suspense><Search /></Suspense>;
}
