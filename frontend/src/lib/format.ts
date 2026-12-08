import { DateTime } from 'luxon';

export const TZ = 'Europe/Berlin';

/** Accepts ISO strings and the SQL style ("2026-12-07 17:21:00+01") some report queries return. */
const dt = (v: string | Date) => {
  if (v instanceof Date) return DateTime.fromJSDate(v).setZone(TZ);
  const iso = DateTime.fromISO(v);
  return (iso.isValid ? iso : DateTime.fromSQL(v)).setZone(TZ);
};
const loc = (locale: string) => (locale === 'en' ? 'en-GB' : 'de-DE');

export const fmt = {
  date: (v: string | Date | null | undefined, locale = 'de') => (v ? dt(v).setLocale(loc(locale)).toFormat('dd.MM.yyyy') : '–'),
  dateLong: (v: string | Date, locale = 'de') => dt(v).setLocale(loc(locale)).toFormat(locale === 'en' ? 'cccc, d LLLL yyyy' : 'cccc, d. LLLL yyyy'),
  dateShort: (v: string | Date, locale = 'de') => dt(v).setLocale(loc(locale)).toFormat(locale === 'en' ? 'ccc d LLL' : 'ccc d. LLL'),
  time: (v: string | Date) => dt(v).toFormat('HH:mm'),
  dateTime: (v: string | Date | null | undefined, locale = 'de') => (v ? `${fmt.date(v, locale)}, ${dt(v).toFormat('HH:mm')}` : '–'),
  relative: (v: string | Date, locale = 'de') => dt(v).setLocale(loc(locale)).toRelative() ?? '',
  eur: (x: number | null | undefined, locale = 'de') =>
    x == null ? '–' : new Intl.NumberFormat(loc(locale), { style: 'currency', currency: 'EUR', maximumFractionDigits: 0 }).format(x),
  range: (min: number | null, max: number | null, locale = 'de') => (min == null && max == null ? '–' : `${fmt.eur(min, locale)} – ${fmt.eur(max, locale)}`),
  number: (x: number | null | undefined, locale = 'de') => (x == null ? '–' : new Intl.NumberFormat(loc(locale)).format(x)),
  decimal: (x: number | null | undefined, locale = 'de') => (x == null ? '–' : new Intl.NumberFormat(loc(locale), { maximumFractionDigits: 1 }).format(x)),
  percent: (x: number, locale = 'de') => new Intl.NumberFormat(loc(locale), { style: 'percent', maximumFractionDigits: 0 }).format(x),
  bytes: (n: number, locale = 'de') => (n < 1024 * 1024 ? `${fmt.decimal(n / 1024, locale)} KB` : `${fmt.decimal(n / 1024 / 1024, locale)} MB`),
  isoDate: (v: string | Date) => dt(v).toISODate()!,
};

export const today = () => DateTime.now().setZone(TZ).toISODate()!;
export const daysUntil = (v: string) => Math.ceil(dt(v).diff(DateTime.now().setZone(TZ), 'days').days);
/** Berlin wall time (yyyy-MM-ddTHH:mm from a datetime-local input) to an ISO instant. */
export const berlinLocalToIso = (local: string) => DateTime.fromISO(local, { zone: TZ }).toUTC().toISO()!;

/** Money comes from the API as integer cents. */
export const money = (cents: number | null | undefined, locale = 'de', period?: string) => {
  if (cents == null) return '–';
  const v = new Intl.NumberFormat(locale === 'en' ? 'en-GB' : 'de-DE', { style: 'currency', currency: 'EUR', maximumFractionDigits: 0 }).format(cents / 100);
  if (!period || period === 'total') return v;
  const p = { year: locale === 'en' ? 'year' : 'Jahr', month: locale === 'en' ? 'month' : 'Monat' }[period] ?? period;
  return `${v} / ${p}`;
};

/** "3M" → "3 Monate" / "3 months". */
export const period = (code: string | null | undefined, locale = 'de') => {
  if (!code) return '–';
  const m = /^(\d+)([DWM])$/.exec(code);
  if (!m) return code;
  const n = Number(m[1]);
  const de = { D: n === 1 ? 'Tag' : 'Tage', W: n === 1 ? 'Woche' : 'Wochen', M: n === 1 ? 'Monat' : 'Monate' };
  const en = { D: n === 1 ? 'day' : 'days', W: n === 1 ? 'week' : 'weeks', M: n === 1 ? 'month' : 'months' };
  return `${n} ${(locale === 'en' ? en : de)[m[2] as 'D']}`;
};
