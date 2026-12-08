'use client';

import { useQuery } from '@tanstack/react-query';
import Link from 'next/link';
import { Suspense } from 'react';
import { RiskList } from '@/components/contract/tabs';
import { RdgNote } from '@/components/shared';
import { Card, EmptyState, ErrorState, LoadingState, PageHeader, Select } from '@/components/ui';
import { api } from '@/lib/api';
import { useL } from '@/lib/i18n';
import type { FindingOut } from '@/lib/types';
import { useParamsState } from '@/lib/use-params-state';

function Risks() {
  const L = useL();
  const { get, set } = useParamsState<'status' | 'severity'>();
  const query = { status: get('status') || 'open', severity: get('severity') };
  const q = useQuery({ queryKey: ['risks', query], queryFn: () => api<FindingOut[]>('/risks', { query }) });
  const groups = new Map<string, FindingOut[]>();
  for (const r of q.data ?? []) groups.set(r.contract_id, [...(groups.get(r.contract_id) ?? []), r]);
  return (
    <>
      <PageHeader title={L('Risiken', 'Risks')} description={<>{L('Treffer der Prüfregeln über alle Verträge, die Sie sehen dürfen. ', 'Rule findings across all contracts you may see. ')}<RdgNote /></>} />
      <Card className="mb-6 grid gap-3 p-4 sm:grid-cols-3">
        <label><span className="sr-only">Status</span>
          <Select value={get('status') || 'open'} onChange={(e) => set({ status: e.target.value === 'open' ? null : e.target.value })}>
            <option value="open">{L('Offen', 'Open')}</option><option value="accepted">{L('Akzeptiert', 'Accepted')}</option><option value="resolved">{L('Behoben', 'Resolved')}</option>
          </Select>
        </label>
        <label><span className="sr-only">{L('Schwere', 'Severity')}</span>
          <Select value={get('severity')} onChange={(e) => set({ severity: e.target.value })}>
            <option value="">{L('Alle Stufen', 'All levels')}</option><option value="high">{L('Hoch', 'High')}</option><option value="medium">{L('Mittel', 'Medium')}</option><option value="low">{L('Niedrig', 'Low')}</option>
          </Select>
        </label>
        <p className="self-center text-sm text-muted">{q.data ? L(`${q.data.length} Treffer in ${groups.size} Verträgen`, `${q.data.length} findings in ${groups.size} contracts`) : ''}</p>
      </Card>
      {q.isLoading ? <LoadingState rows={6} /> : q.error ? <ErrorState error={q.error} retry={() => q.refetch()} /> : !q.data?.length ? <Card><EmptyState title={L('Keine Risiken', 'No risks')} /></Card> : (
        <div className="space-y-4">
          {[...groups.values()].map((rows) => (
            <Card key={rows[0].contract_id}>
              <div className="border-b border-line px-5 py-3">
                <Link href={`/app/vertraege/${rows[0].contract_id}?tab=risiken`} className="font-semibold hover:text-brand-700 hover:underline">{rows[0].contract_title}</Link>
                <span className="ml-2 text-xs text-muted">{rows[0].contract_reference}</span>
              </div>
              <RiskList rows={rows} invalidate={[['risks']]} />
            </Card>
          ))}
        </div>
      )}
    </>
  );
}

export default function Page() {
  return <Suspense><Risks /></Suspense>;
}
