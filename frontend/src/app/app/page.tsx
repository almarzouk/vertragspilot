'use client';

import { useQuery } from '@tanstack/react-query';
import { Upload } from 'lucide-react';
import Link from 'next/link';
import { useLocale, useTranslations } from 'next-intl';
import { ContractLink, DateText, DaysLeft, Money } from '@/components/shared';
import { Card, CardHeader, EmptyState, ErrorState, LinkButton, LoadingState, PageHeader, Stat } from '@/components/ui';
import { api } from '@/lib/api';
import { money } from '@/lib/format';
import { useL } from '@/lib/i18n';
import { can, useMe } from '@/lib/session';
import type { Dashboard } from '@/lib/types';

function Bars({ items, locale }: { items: Dashboard['by_type']; locale: string }) {
  const max = Math.max(1, ...items.map((i) => i.value_cents));
  return (
    <ul className="space-y-3">
      {items.map((i) => (
        <li key={i.key}>
          <div className="flex justify-between gap-3 text-sm">
            <span className="truncate">{i.label}</span>
            <span className="tabular text-muted">
              {i.count} · {money(i.value_cents, locale)}
            </span>
          </div>
          <div className="mt-1 h-2 rounded-full bg-slate-100" aria-hidden>
            <div className="h-2 rounded-full bg-brand-600" style={{ width: `${Math.max(2, (i.value_cents / max) * 100)}%` }} />
          </div>
        </li>
      ))}
    </ul>
  );
}

export default function DashboardPage() {
  const L = useL();
  const locale = useLocale();
  const ts = useTranslations('status');
  const me = useMe();
  const q = useQuery({ queryKey: ['dashboard'], queryFn: () => api<Dashboard>('/reports/dashboard') });
  const first = me.data?.name.split(' ')[0];
  return (
    <>
      <PageHeader
        title={L(`Guten Tag${first ? `, ${first}` : ''}`, `Hello${first ? `, ${first}` : ''}`)}
        description={L('Ihre Fristen, Freigaben und Risiken auf einen Blick.', 'Your deadlines, approvals and risks at a glance.')}
        actions={
          can.createContract(me.data?.role) && (
            <LinkButton href="/app/vertraege/neu">
              <Upload className="size-4" aria-hidden />
              {L('Vertrag hochladen', 'Upload contract')}
            </LinkButton>
          )
        }
      />
      {q.isLoading ? (
        <LoadingState rows={6} />
      ) : q.error || !q.data ? (
        <ErrorState error={q.error} retry={() => q.refetch()} />
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Link href="/app/fristen" className="block rounded-card focus-visible:outline-2">
              <Stat label={L('Kündigungsfristen in 30 Tagen', 'Notice deadlines in 30 days')} value={q.data.deadlines_30} tone={q.data.deadlines_30 ? 'danger' : undefined}
                hint={L(`${q.data.deadlines_90} in 90 Tagen · ${q.data.escalated} eskaliert`, `${q.data.deadlines_90} in 90 days · ${q.data.escalated} escalated`)} />
            </Link>
            <Link href="/app/freigaben" className="block rounded-card">
              <Stat label={L('Warten auf Ihre Freigabe', 'Waiting for your approval')} value={q.data.my_approvals} hint={L(`${q.data.my_reviews} eigene Verträge in Prüfung`, `${q.data.my_reviews} of your contracts in review`)} />
            </Link>
            <Link href="/app/risiken" className="block rounded-card">
              <Stat label={L('Offene Risiken', 'Open risks')} value={q.data.open_risks} tone={q.data.open_high_risks ? 'danger' : undefined}
                hint={L(`davon ${q.data.open_high_risks} hoch`, `${q.data.open_high_risks} high`)} />
            </Link>
            <Stat label={L('Aktive Verträge', 'Active contracts')} value={q.data.active_contracts}
              hint={L(`Jahreswert ${money(q.data.yearly_value_cents, locale)}`, `Yearly value ${money(q.data.yearly_value_cents, locale)}`)} />
          </div>
          <div className="grid gap-6 xl:grid-cols-[2fr_1fr]">
            <Card>
              <CardHeader title={L('Nächste Kündigungsfristen', 'Next notice deadlines')} action={<Link href="/app/fristen" className="text-sm text-brand-700 hover:underline">{L('Alle Fristen', 'All deadlines')}</Link>} />
              {q.data.upcoming.length === 0 ? (
                <EmptyState title={L('Keine offenen Fristen', 'No open deadlines')} />
              ) : (
                <ul className="divide-y divide-line">
                  {q.data.upcoming.map((d) => (
                    <li key={d.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3">
                      <div className="min-w-0">
                        <ContractLink id={d.contract_id} title={d.contract_title} />
                        <p className="text-xs text-muted">
                          {d.counterparty_name ?? '–'} · {L('Kündigung bis', 'Notice by')} <DateText value={d.send_by} /> · {L('Laufzeitende', 'Term ends')} <DateText value={d.term_end} />
                        </p>
                      </div>
                      <DaysLeft days={d.days_left} />
                    </li>
                  ))}
                </ul>
              )}
            </Card>
            <div className="space-y-6">
              <Card>
                <CardHeader title={L('Jahreswert nach Vertragsart', 'Yearly value by type')} />
                <div className="p-5">
                  <Bars items={q.data.by_type} locale={locale} />
                </div>
              </Card>
              <Card>
                <CardHeader title={L('Verträge nach Status', 'Contracts by status')} />
                <ul className="divide-y divide-line text-sm">
                  {q.data.by_status.map((b) => (
                    <li key={b.key} className="flex justify-between px-5 py-2">
                      <Link href={`/app/vertraege?status=${b.key}`} className="hover:underline">{ts.has(b.key as 'active') ? ts(b.key as 'active') : b.key}</Link>
                      <span className="tabular text-muted">{b.count}</span>
                    </li>
                  ))}
                </ul>
              </Card>
              <Card className="p-5 text-sm">
                <p className="font-medium">{L('Pflichten in den nächsten 30 Tagen', 'Obligations due in 30 days')}</p>
                <p className="tabular mt-1 text-2xl font-semibold">{q.data.obligations_due_30}</p>
                <Link href="/app/pflichten" className="mt-1 inline-block text-brand-700 hover:underline">{L('Zu den Pflichten', 'View obligations')}</Link>
              </Card>
            </div>
          </div>
          <p className="text-xs text-muted">
            <Money cents={q.data.yearly_value_cents} /> {L('Jahreswert über alle aktiven Verträge, die Sie sehen dürfen.', 'yearly value across all active contracts you may see.')}
          </p>
        </div>
      )}
    </>
  );
}
