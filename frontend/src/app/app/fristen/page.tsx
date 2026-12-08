'use client';

import { useQuery } from '@tanstack/react-query';
import { CalendarDays } from 'lucide-react';
import { useLocale } from 'next-intl';
import { Suspense } from 'react';
import { DecisionButtons } from '@/components/deadline-decision';
import { ContractLink, DateText, DaysLeft, Period, useDepartments } from '@/components/shared';
import { Badge, Card, EmptyState, ErrorState, LoadingState, PageHeader, Select, StatusBadge } from '@/components/ui';
import { api } from '@/lib/api';
import { useL } from '@/lib/i18n';
import { useMe } from '@/lib/session';
import type { DeadlineOut } from '@/lib/types';
import { useParamsState } from '@/lib/use-params-state';

function Deadlines() {
  const L = useL();
  const locale = useLocale();
  const me = useMe();
  const depts = useDepartments();
  const { get, set } = useParamsState<'status' | 'mine' | 'department_id' | 'range'>();
  const range = get('range') || '365';
  const today = new Date();
  const to = new Date(today.getTime() + Number(range) * 86400000).toISOString().slice(0, 10);
  const query = { status: get('status') || 'open', mine: get('mine'), department_id: get('department_id'), to: get('status') === 'open' || !get('status') ? to : undefined };
  const q = useQuery({ queryKey: ['deadlines', query], queryFn: () => api<DeadlineOut[]>('/deadlines', { query }) });
  const groups = new Map<string, DeadlineOut[]>();
  for (const d of q.data ?? []) {
    const k = d.send_by.slice(0, 7);
    groups.set(k, [...(groups.get(k) ?? []), d]);
  }
  const monthName = (k: string) => new Date(`${k}-01T12:00:00`).toLocaleDateString(locale === 'en' ? 'en-GB' : 'de-DE', { month: 'long', year: 'numeric' });
  return (
    <>
      <PageHeader
        title={L('Fristenkalender', 'Deadline calendar')}
        description={L(
          'Letzter Tag für den Versand der Kündigung, Werktage und Feiertage in Baden-Württemberg berücksichtigt. § 193 BGB verlängert Kündigungsfristen nicht, deshalb rechnen wir rückwärts auf den letzten Werktag.',
          'Last day to send the notice, accounting for working days and public holidays. § 193 BGB does not extend notice periods, so we count back to the last working day.',
        )}
        actions={
          <a href="/api/v1/deadlines/export.ics" className="inline-flex h-10 items-center gap-2 rounded-lg border border-line bg-white px-4 text-sm font-medium shadow-sm hover:bg-surface">
            <CalendarDays className="size-4" aria-hidden /> {L('In Kalender übernehmen (iCal)', 'Add to calendar (iCal)')}
          </a>
        }
      />
      <Card className="mb-6 grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-4">
        <label><span className="sr-only">Status</span>
          <Select value={get('status') || 'open'} onChange={(e) => set({ status: e.target.value === 'open' ? null : e.target.value })}>
            <option value="open">{L('Offen', 'Open')}</option>
            <option value="decided">{L('Entschieden', 'Decided')}</option>
            <option value="renewed">{L('Verlängert', 'Renewed')}</option>
            <option value="missed">{L('Verpasst', 'Missed')}</option>
          </Select>
        </label>
        <label><span className="sr-only">{L('Zeitraum', 'Period')}</span>
          <Select value={range} onChange={(e) => set({ range: e.target.value })} disabled={!!get('status') && get('status') !== 'open'}>
            <option value="30">{L('Nächste 30 Tage', 'Next 30 days')}</option>
            <option value="90">{L('Nächste 90 Tage', 'Next 90 days')}</option>
            <option value="365">{L('Nächste 12 Monate', 'Next 12 months')}</option>
            <option value="1100">{L('Alle', 'All')}</option>
          </Select>
        </label>
        <label><span className="sr-only">{L('Abteilung', 'Department')}</span>
          <Select value={get('department_id')} onChange={(e) => set({ department_id: e.target.value })}>
            <option value="">{L('Alle Abteilungen', 'All departments')}</option>
            {depts.data?.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </Select>
        </label>
        <label className="inline-flex items-center gap-2 text-sm">
          <input type="checkbox" className="size-4 accent-brand-600" checked={get('mine') === 'true'} onChange={(e) => set({ mine: e.target.checked ? 'true' : null })} />
          {L('Nur meine Verträge', 'My contracts only')}
        </label>
      </Card>
      {q.isLoading ? <LoadingState rows={6} /> : q.error ? <ErrorState error={q.error} retry={() => q.refetch()} /> : !q.data?.length ? (
        <Card><EmptyState title={L('Keine Fristen im Zeitraum', 'No deadlines in this period')} /></Card>
      ) : (
        <div className="space-y-6">
          {[...groups.entries()].map(([k, rows]) => (
            <section key={k} aria-labelledby={`m-${k}`}>
              <h2 id={`m-${k}`} className="mb-2 text-sm font-semibold tracking-wide text-muted uppercase">{monthName(k)} <span className="font-normal">({rows.length})</span></h2>
              <Card>
                <ul className="divide-y divide-line">
                  {rows.map((d) => (
                    <li key={d.id} className="grid gap-3 px-5 py-4 md:grid-cols-[7rem_1fr_auto] md:items-center">
                      <div>
                        <p className="text-lg font-semibold"><DateText value={d.send_by} /></p>
                        {d.status === 'open' ? <DaysLeft days={d.days_left} /> : <StatusBadge status={d.status} />}
                      </div>
                      <div className="min-w-0 text-sm">
                        <ContractLink id={d.contract_id} title={d.contract_title} reference={d.contract_reference} />
                        <p className="text-muted">{d.counterparty_name ?? '–'} · {d.department_name ?? '–'} · {d.owner_name ?? '–'}</p>
                        <p className="text-muted">
                          {L('Laufzeitende', 'Term ends')} <DateText value={d.term_end} /> · {L('Frist', 'Notice')} <Period code={d.notice_period} />
                          {d.auto_renewal_months ? ` · ${L(`sonst +${d.auto_renewal_months} Monate`, `otherwise +${d.auto_renewal_months} months`)}` : ''}
                          {d.escalated && <Badge tone="red" className="ml-2">{L('eskaliert', 'escalated')}</Badge>}
                        </p>
                      </div>
                      {!me.data?.is_demo && <DecisionButtons d={d} invalidate={[['deadlines'], ['dashboard']]} />}
                    </li>
                  ))}
                </ul>
              </Card>
            </section>
          ))}
        </div>
      )}
    </>
  );
}

export default function Page() {
  return <Suspense><Deadlines /></Suspense>;
}
