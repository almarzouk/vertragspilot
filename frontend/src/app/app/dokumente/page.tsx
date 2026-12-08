'use client';

import { useQuery } from '@tanstack/react-query';
import { Download } from 'lucide-react';
import Link from 'next/link';
import { DateTimeText } from '@/components/shared';
import { Card, EmptyState, ErrorState, LoadingState, PageHeader, Table, Td, Th } from '@/components/ui';
import { api } from '@/lib/api';
import { useL } from '@/lib/i18n';
import type { DocumentOut } from '@/lib/types';

export default function Documents() {
  const L = useL();
  const q = useQuery({ queryKey: ['documents'], queryFn: () => api<DocumentOut[]>('/documents') });
  return (
    <>
      <PageHeader title={L('Dokumente', 'Documents')} description={L('Aus Vorlagen erzeugte Verträge und Schreiben, zum Beispiel Kündigungsschreiben.', 'Contracts and letters generated from templates, such as termination letters.')} />
      <Card>
        {q.isLoading ? <div className="p-4"><LoadingState /></div> : q.error || !q.data ? <ErrorState error={q.error} retry={() => q.refetch()} /> : q.data.length === 0 ? <EmptyState title={L('Noch keine Dokumente', 'No documents yet')} description={L('Erzeugen Sie ein Dokument unter Vorlagen oder entscheiden Sie eine Kündigung im Fristenkalender.', 'Generate one under templates or decide a termination in the deadline calendar.')} /> : (
          <Table caption={L('Dokumente', 'Documents')}>
            <thead><tr><Th>{L('Titel', 'Title')}</Th><Th>{L('Vorlage', 'Template')}</Th><Th>{L('Erstellt', 'Created')}</Th><Th><span className="sr-only">PDF</span></Th></tr></thead>
            <tbody>
              {q.data.map((d) => (
                <tr key={d.id} className="hover:bg-surface">
                  <Td><Link href={`/app/dokumente/${d.id}`} className="font-medium hover:text-brand-700 hover:underline">{d.title}</Link></Td>
                  <Td>{d.template_name ?? '–'}</Td>
                  <Td><DateTimeText value={d.created_at} /><p className="text-xs text-muted">{d.created_by_name}</p></Td>
                  <Td><a href={`/api/v1/documents/${d.id}/pdf`} className="inline-flex items-center gap-1 text-sm text-brand-700 hover:underline"><Download className="size-4" aria-hidden />PDF</a></Td>
                </tr>
              ))}
            </tbody>
          </Table>
        )}
      </Card>
    </>
  );
}
