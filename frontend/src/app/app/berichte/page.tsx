'use client';

import { useQuery } from '@tanstack/react-query';
import { useLocale } from 'next-intl';
import { ContractLink, DateText, FieldLabel, Money } from '@/components/shared';
import { Card, CardHeader, ErrorState, LoadingState, PageHeader, Table, Td, Th } from '@/components/ui';
import { api } from '@/lib/api';
import { money } from '@/lib/format';
import { useL } from '@/lib/i18n';
import type { AccuracyRow, Bucket, RenewalRow, UsageOut } from '@/lib/types';

function BarList({ rows }: { rows: Bucket[] }) {
  const locale = useLocale();
  const max = Math.max(1, ...rows.map((r) => r.value_cents));
  return (
    <ul className="space-y-3 p-5">
      {rows.map((r) => (
        <li key={r.key}>
          <div className="flex justify-between gap-2 text-sm"><span className="truncate">{r.label}</span><span className="tabular text-muted">{r.count} · {money(r.value_cents, locale)}</span></div>
          <div className="mt-1 h-2 rounded-full bg-slate-100" aria-hidden><div className="h-2 rounded-full bg-brand-600" style={{ width: `${Math.max(2, (r.value_cents / max) * 100)}%` }} /></div>
        </li>
      ))}
    </ul>
  );
}

export default function Reports() {
  const L = useL();
  const dept = useQuery({ queryKey: ['r-dept'], queryFn: () => api<Bucket[]>('/reports/value-by-department') });
  const cp = useQuery({ queryKey: ['r-cp'], queryFn: () => api<Bucket[]>('/reports/value-by-counterparty', { query: { limit: 10 } }) });
  const ren = useQuery({ queryKey: ['r-ren'], queryFn: () => api<RenewalRow[]>('/reports/renewals') });
  const acc = useQuery({ queryKey: ['r-acc'], queryFn: () => api<AccuracyRow[]>('/reports/extraction-accuracy') });
  const ai = useQuery({ queryKey: ['r-ai'], queryFn: () => api<UsageOut>('/reports/ai-usage') });
  if (dept.error) return <ErrorState error={dept.error} />;
  return (
    <>
      <PageHeader title={L('Berichte', 'Reports')} description={L('Werte sind Jahreswerte aktiver Verträge (Monatswerte × 12).', 'Values are yearly values of active contracts (monthly × 12).')} />
      <div className="grid gap-6 xl:grid-cols-2">
        <Card><CardHeader title={L('Jahreswert nach Abteilung', 'Yearly value by department')} />{dept.data ? <BarList rows={dept.data} /> : <div className="p-5"><LoadingState /></div>}</Card>
        <Card><CardHeader title={L('Top 10 Vertragspartner', 'Top 10 counterparties')} />{cp.data ? <BarList rows={cp.data} /> : <div className="p-5"><LoadingState /></div>}</Card>
        <Card className="xl:col-span-2">
          <CardHeader title={L('Automatische Verlängerungen', 'Automatic renewals')} description={L('Was passiert, wenn niemand handelt.', 'What happens if nobody acts.')} />
          {ren.data ? (
            <Table caption={L('Automatische Verlängerungen', 'Automatic renewals')}>
              <thead><tr><Th>{L('Vertrag', 'Contract')}</Th><Th>{L('Verlängerung', 'Renewal')}</Th><Th>{L('Laufzeitende', 'Term ends')}</Th><Th>{L('Kündigen bis', 'Notice by')}</Th><Th className="text-right">{L('Wert', 'Value')}</Th></tr></thead>
              <tbody>{ren.data.slice(0, 25).map((r) => (
                <tr key={r.contract.id}><Td><ContractLink id={r.contract.id} title={r.contract.title} /><p className="text-xs text-muted">{r.contract.counterparty_name}</p></Td><Td>{L(`${r.renewal_months} Monate`, `${r.renewal_months} months`)}</Td><Td><DateText value={r.term_end} /></Td><Td><DateText value={r.send_by} /></Td><Td className="text-right"><Money cents={r.contract.value_cents} per={r.contract.value_period} /></Td></tr>
              ))}</tbody>
            </Table>
          ) : <div className="p-5"><LoadingState /></div>}
        </Card>
        <Card>
          <CardHeader title={L('Genauigkeit der Vorschläge', 'Suggestion accuracy')} description={L('Gemessen: Anteil der Vorschläge, die Menschen unverändert bestätigt haben.', 'Measured: share of suggestions people confirmed unchanged.')} />
          {acc.data ? (
            <Table caption={L('Genauigkeit', 'Accuracy')}>
              <thead><tr><Th>{L('Feld', 'Field')}</Th><Th className="text-right">{L('Bestätigt', 'Confirmed')}</Th><Th className="text-right">{L('Korrigiert', 'Corrected')}</Th><Th className="text-right">{L('Quote', 'Rate')}</Th></tr></thead>
              <tbody>{acc.data.map((a) => (
                <tr key={a.key}><Td><FieldLabel k={a.key} /></Td><Td className="tabular text-right">{a.confirmed}</Td><Td className="tabular text-right">{a.corrected}</Td><Td className="tabular text-right font-medium">{a.accuracy == null ? '–' : `${Math.round(a.accuracy * 100)} %`}</Td></tr>
              ))}</tbody>
            </Table>
          ) : <div className="p-5"><LoadingState /></div>}
        </Card>
        <Card>
          <CardHeader title={L('KI-Nutzung und Budget', 'AI usage and budget')} />
          {ai.data ? (
            <div className="space-y-2 p-5 text-sm">
              <p>{L('Anbieter', 'Provider')}: <strong>{ai.data.provider === 'stub' ? L('Regelwerk ohne externen Dienst', 'Rule engine, no external service') : ai.data.provider}</strong></p>
              <p>{L('Heute', 'Today')}: {ai.data.spent_today_cents.toFixed(2)} ct {L('von', 'of')} {ai.data.daily_budget_cents} ct {L('Tageslimit', 'daily cap')}</p>
              <p>{L('Dieser Monat', 'This month')}: {ai.data.spent_month_cents.toFixed(2)} ct {L('von', 'of')} {ai.data.monthly_budget_cents} ct</p>
              <p className="text-xs text-muted">{L('Ist ein Limit erreicht, arbeitet VertragsPilot automatisch mit dem Regelwerk weiter.', 'When a cap is reached VertragsPilot falls back to the rule engine automatically.')}</p>
            </div>
          ) : <div className="p-5"><LoadingState /></div>}
        </Card>
      </div>
    </>
  );
}
