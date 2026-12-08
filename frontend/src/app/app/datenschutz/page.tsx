'use client';

import { useQuery } from '@tanstack/react-query';
import { ContractLink, DateText } from '@/components/shared';
import { Alert, Card, CardHeader, EmptyState, ErrorState, LoadingState, PageHeader, Table, Td, Th } from '@/components/ui';
import { api } from '@/lib/api';
import { useL } from '@/lib/i18n';
import type { RetentionRow } from '@/lib/types';

export default function Privacy() {
  const L = useL();
  const q = useQuery({ queryKey: ['retention'], queryFn: () => api<RetentionRow[]>('/reports/retention') });
  return (
    <>
      <PageHeader title={L('Datenschutz und Aufbewahrung', 'Privacy and retention')} description={L('Beendete Verträge, deren gesetzliche Aufbewahrungsfrist (§ 257 HGB, § 147 AO) in den nächsten 12 Monaten endet. Auskunft und Anonymisierung von Personen finden Sie unter Verwaltung › Benutzer.', 'Ended contracts whose statutory retention period ends within 12 months. Access and anonymisation requests for people are under Administration › Users.')} />
      <div className="mb-6"><Alert tone="info">{L('Die Frist beginnt mit dem Ende des Kalenderjahres, in dem der Vertrag endete. Gelöscht wird nie automatisch, sondern nach Prüfung.', 'The period starts at the end of the calendar year in which the contract ended. Nothing is deleted automatically; deletion follows a review.')}</Alert></div>
      <Card>
        <CardHeader title={L('Löschvorschläge', 'Deletion proposals')} />
        {q.isLoading ? <div className="p-4"><LoadingState /></div> : q.error || !q.data ? <ErrorState error={q.error} retry={() => q.refetch()} /> : q.data.length === 0 ? <EmptyState title={L('Derzeit nichts zu löschen', 'Nothing to delete at the moment')} /> : (
          <Table caption={L('Löschvorschläge', 'Deletion proposals')}>
            <thead><tr><Th>{L('Vertrag', 'Contract')}</Th><Th>{L('Art', 'Type')}</Th><Th>{L('Beendet', 'Ended')}</Th><Th>{L('Aufbewahrung', 'Retention')}</Th><Th>{L('Löschen ab', 'Delete from')}</Th></tr></thead>
            <tbody>{q.data.map((r) => (
              <tr key={r.contract_id}><Td><ContractLink id={r.contract_id} title={r.title} reference={r.reference} /></Td><Td>{r.type_name}</Td><Td><DateText value={r.end_date} /></Td><Td>{L(`${r.retention_years} Jahre`, `${r.retention_years} years`)}</Td><Td><DateText value={r.delete_after} /></Td></tr>
            ))}</tbody>
          </Table>
        )}
      </Card>
    </>
  );
}
