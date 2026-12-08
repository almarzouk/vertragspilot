'use client';

import { useQuery } from '@tanstack/react-query';
import Link from 'next/link';
import { useLocale, useTranslations } from 'next-intl';
import type { ReactNode } from 'react';
import { api } from '@/lib/api';
import { fmt, money, period } from '@/lib/format';
import { useL } from '@/lib/i18n';
import type { DepartmentOut, TypeOut, UserBrief } from '@/lib/types';
import { Badge, cx } from './ui';

export function useTypes() {
  return useQuery({ queryKey: ['contract-types'], queryFn: () => api<TypeOut[]>('/contract-types'), staleTime: 10 * 60_000 });
}
export function useDepartments() {
  return useQuery({ queryKey: ['departments'], queryFn: () => api<DepartmentOut[]>('/departments'), staleTime: 10 * 60_000 });
}
export function usePeople(role?: string) {
  return useQuery({ queryKey: ['people', role ?? ''], queryFn: () => api<UserBrief[]>('/people', { query: { role } }), staleTime: 5 * 60_000 });
}
export function useTypeName() {
  const locale = useLocale();
  return (t?: TypeOut) => (t ? (locale === 'en' ? t.name_en : t.name_de) : '–');
}

export function Money({ cents, per }: { cents: number | null | undefined; per?: string }) {
  const locale = useLocale();
  return <span className="tabular">{money(cents, locale, per)}</span>;
}
export function Period({ code }: { code: string | null | undefined }) {
  const locale = useLocale();
  return <>{period(code, locale)}</>;
}
export function DateText({ value }: { value: string | null | undefined }) {
  const locale = useLocale();
  return <span className="tabular">{fmt.date(value, locale)}</span>;
}
export function DateTimeText({ value }: { value: string | null | undefined }) {
  const locale = useLocale();
  return <span className="tabular">{fmt.dateTime(value, locale)}</span>;
}

/** Days left with colour AND text (never colour alone). */
export function DaysLeft({ days }: { days: number }) {
  const L = useL();
  const tone = days < 0 ? 'red' : days <= 14 ? 'red' : days <= 30 ? 'amber' : days <= 90 ? 'blue' : 'gray';
  const label = days < 0 ? L(`${-days} Tage überfällig`, `${-days} days overdue`) : days === 0 ? L('heute', 'today') : L(`noch ${days} Tage`, `${days} days left`);
  return <Badge tone={tone}>{label}</Badge>;
}

export function FieldLabel({ k }: { k: string }) {
  const t = useTranslations('fields');
  return <>{t.has(k as 'counterparty') ? t(k as 'counterparty') : k}</>;
}

/** Human readable rendering of a stored field value. */
export function FieldValue({ k, value }: { k: string; value: string | null | undefined }) {
  const locale = useLocale();
  const L = useL();
  if (value == null || value === '') return <span className="text-muted">–</span>;
  if (k === 'start_date' || k === 'end_date') return <>{fmt.date(value, locale)}</>;
  if (k === 'notice_period') return <>{period(value, locale)}</>;
  if (k === 'auto_renewal') return <>{value === '0' ? L('Keine', 'None') : L(`um ${value} Monate`, `by ${value} months`)}</>;
  if (k === 'contract_value') {
    const [c, per] = value.split('|');
    return <>{money(Number(c), locale, per)}</>;
  }
  if (k === 'governing_law') return <>{({ DE: L('Deutsches Recht', 'German law'), CH: L('Schweizer Recht', 'Swiss law'), 'US-NY': L('Recht von New York', 'New York law') } as Record<string, string>)[value] ?? value}</>;
  return <>{value}</>;
}

export function KeyValue({ items, className }: { items: [ReactNode, ReactNode][]; className?: string }) {
  return (
    <dl className={cx('grid gap-x-6 gap-y-3 text-sm sm:grid-cols-[minmax(9rem,auto)_1fr]', className)}>
      {items.map(([k, v], i) => (
        <div key={i} className="contents">
          <dt className="text-muted">{k}</dt>
          <dd className="font-medium">{v}</dd>
        </div>
      ))}
    </dl>
  );
}

export function ContractLink({ id, title, reference }: { id: string; title: string; reference?: string }) {
  return (
    <Link href={`/app/vertraege/${id}`} className="font-medium text-ink hover:text-brand-700 hover:underline">
      {title}
      {reference && <span className="ml-1.5 text-xs font-normal text-muted">{reference}</span>}
    </Link>
  );
}

export function RdgNote() {
  const L = useL();
  return (
    <p className="text-xs text-muted">
      {L(
        'Automatisch erzeugter Hinweis aus dem Vertragstext, keine Rechtsberatung (§ 2 RDG). Bitte fachlich prüfen.',
        'Automatically generated from the contract text, not legal advice (§ 2 RDG). Please review.',
      )}
    </p>
  );
}
