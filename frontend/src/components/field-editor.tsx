'use client';

import { useState } from 'react';
import { useL } from '@/lib/i18n';
import { Input, Select } from './ui';

/** Typed input for one extracted field; returns the API's canonical string (ISO date, "3M", "cents|period" ...). */
export function FieldEditor({ k, initial, onChange, id }: { k: string; initial: string | null; onChange: (v: string) => void; id?: string }) {
  const L = useL();
  const [a, setA] = useState(() => {
    if (!initial) return '';
    if (k === 'notice_period') return initial.replace(/[DWM]$/, '');
    if (k === 'contract_value') return String(Number(initial.split('|')[0]) / 100);
    return initial;
  });
  const [b, setB] = useState(() => {
    if (k === 'notice_period') return initial?.slice(-1) || 'M';
    if (k === 'contract_value') return initial?.split('|')[1] || 'year';
    return '';
  });
  const emit = (x: string, y: string) => {
    if (k === 'notice_period') onChange(x ? `${x}${y}` : '');
    else if (k === 'contract_value') onChange(x ? `${Math.round(Number(x.replace(',', '.')) * 100)}|${y}` : '');
    else onChange(x);
  };
  if (k === 'start_date' || k === 'end_date')
    return <Input id={id} type="date" value={a} onChange={(e) => (setA(e.target.value), emit(e.target.value, b))} />;
  if (k === 'auto_renewal')
    return (
      <Select id={id} value={a} onChange={(e) => (setA(e.target.value), emit(e.target.value, b))}>
        <option value="0">{L('Keine automatische Verlängerung', 'No automatic renewal')}</option>
        {[1, 3, 6, 12, 24, 36, 60].map((n) => <option key={n} value={n}>{L(`um ${n} Monate`, `by ${n} months`)}</option>)}
      </Select>
    );
  if (k === 'governing_law')
    return (
      <Select id={id} value={a} onChange={(e) => (setA(e.target.value), emit(e.target.value, b))}>
        <option value="DE">{L('Deutsches Recht', 'German law')}</option>
        <option value="AT">{L('Österreichisches Recht', 'Austrian law')}</option>
        <option value="CH">{L('Schweizer Recht', 'Swiss law')}</option>
        <option value="GB">{L('Englisches Recht', 'English law')}</option>
        <option value="US-NY">{L('Recht von New York', 'New York law')}</option>
      </Select>
    );
  if (k === 'notice_period' || k === 'contract_value')
    return (
      <div className="flex gap-2">
        <Input id={id} inputMode="decimal" value={a} onChange={(e) => (setA(e.target.value), emit(e.target.value, b))} aria-label={k === 'notice_period' ? L('Anzahl', 'Amount') : L('Betrag in Euro', 'Amount in euros')} />
        <Select value={b} onChange={(e) => (setB(e.target.value), emit(a, e.target.value))} aria-label={L('Einheit', 'Unit')} className="w-40">
          {k === 'notice_period' ? (
            <>
              <option value="M">{L('Monate', 'months')}</option>
              <option value="W">{L('Wochen', 'weeks')}</option>
              <option value="D">{L('Tage', 'days')}</option>
            </>
          ) : (
            <>
              <option value="year">{L('pro Jahr', 'per year')}</option>
              <option value="month">{L('pro Monat', 'per month')}</option>
              <option value="total">{L('gesamt', 'total')}</option>
            </>
          )}
        </Select>
      </div>
    );
  return <Input id={id} value={a} maxLength={200} onChange={(e) => (setA(e.target.value), emit(e.target.value, b))} />;
}
