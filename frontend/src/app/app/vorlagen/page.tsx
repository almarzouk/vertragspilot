'use client';

import { useQuery } from '@tanstack/react-query';
import { FileText, Mail } from 'lucide-react';
import Link from 'next/link';
import { Card, EmptyState, ErrorState, LoadingState, PageHeader } from '@/components/ui';
import { api } from '@/lib/api';
import { useL } from '@/lib/i18n';
import type { TemplateOut } from '@/lib/types';

export default function Templates() {
  const L = useL();
  const q = useQuery({ queryKey: ['templates'], queryFn: () => api<TemplateOut[]>('/templates') });
  return (
    <>
      <PageHeader title={L('Vorlagen', 'Templates')} description={L('Verträge und Schreiben aus freigegebenen Klauseln erzeugen. Platzhalter werden geprüft, bevor ein Dokument entsteht.', 'Generate contracts and letters from approved clauses. Placeholders are validated before a document is created.')} />
      {q.isLoading ? <LoadingState /> : q.error || !q.data ? <ErrorState error={q.error} retry={() => q.refetch()} /> : q.data.length === 0 ? <Card><EmptyState title={L('Keine Vorlagen', 'No templates')} /></Card> : (
        <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {q.data.map((t) => {
            const Icon = t.kind === 'letter' ? Mail : FileText;
            return (
              <li key={t.id}>
                <Link href={`/app/vorlagen/${t.id}`} className="block h-full rounded-card border border-line bg-white p-5 shadow-sm hover:border-brand-500">
                  <Icon className="size-6 text-brand-600" aria-hidden />
                  <h2 className="mt-3 font-semibold">{t.name}</h2>
                  <p className="mt-1 text-sm text-muted">{t.description}</p>
                  <p className="mt-3 text-xs text-muted">{t.kind === 'letter' ? L('Schreiben', 'Letter') : L('Vertrag', 'Contract')} · {t.variables?.length ?? 0} {L('Platzhalter', 'placeholders')}</p>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </>
  );
}
