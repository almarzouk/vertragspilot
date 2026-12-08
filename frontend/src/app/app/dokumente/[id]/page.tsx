'use client';

import { useQuery } from '@tanstack/react-query';
import { Download } from 'lucide-react';
import Link from 'next/link';
import { useParams } from 'next/navigation';
import { DateTimeText } from '@/components/shared';
import { Card, ErrorState, LoadingState, PageHeader } from '@/components/ui';
import { api } from '@/lib/api';
import { useL } from '@/lib/i18n';
import type { DocumentOut } from '@/lib/types';

export default function DocumentPage() {
  const { id } = useParams<{ id: string }>();
  const L = useL();
  const q = useQuery({ queryKey: ['document', id], queryFn: () => api<DocumentOut>(`/documents/${id}`) });
  if (q.isLoading) return <LoadingState rows={6} />;
  if (q.error || !q.data) return <ErrorState error={q.error} retry={() => q.refetch()} />;
  const d = q.data;
  return (
    <>
      <PageHeader back={{ href: '/app/dokumente', label: L('Dokumente', 'Documents') }} title={d.title}
        description={<>{d.template_name} · <DateTimeText value={d.created_at} /> · {d.created_by_name}{d.contract_id && <> · <Link href={`/app/vertraege/${d.contract_id}`} className="underline">{L('Vertrag', 'Contract')}</Link></>}</>}
        actions={<a href={`/api/v1/documents/${d.id}/pdf`} className="inline-flex h-10 items-center gap-2 rounded-lg bg-brand-600 px-4 text-sm font-medium text-white hover:bg-brand-700"><Download className="size-4" aria-hidden />PDF</a>} />
      <Card className="mx-auto max-w-3xl p-10"><pre className="font-serif text-[15px] leading-relaxed whitespace-pre-wrap">{d.body}</pre></Card>
    </>
  );
}
