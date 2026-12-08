'use client';

import { useL } from '@/lib/i18n';
import type { CounterpartyIn } from '@/lib/types';
import { Field, Input, Select } from './ui';

export function useKinds() {
  const L = useL();
  return { supplier: L('Lieferant', 'Supplier'), customer: L('Kunde', 'Customer'), landlord: L('Vermieter', 'Landlord'), partner: L('Partner', 'Partner'), other: L('Sonstige', 'Other') } as Record<string, string>;
}

export function CounterpartyForm({ value, onChange }: { value: CounterpartyIn; onChange: (v: CounterpartyIn) => void }) {
  const L = useL();
  const kinds = useKinds();
  const f = (k: keyof CounterpartyIn) => ({ value: (value[k] as string) ?? '', onChange: (e: { target: { value: string } }) => onChange({ ...value, [k]: e.target.value }) });
  return (
    <div className="space-y-4">
      <Field label={L('Name', 'Name')} required>{(p) => <Input {...p} {...f('name')} />}</Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={L('Art', 'Kind')}>{(p) => <Select {...p} {...f('kind')}>{Object.entries(kinds).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select>}</Field>
        <Field label={L('USt-IdNr.', 'VAT ID')}>{(p) => <Input {...p} {...f('vat_id')} />}</Field>
      </div>
      <Field label={L('Straße', 'Street')}>{(p) => <Input {...p} {...f('street')} />}</Field>
      <div className="grid gap-4 sm:grid-cols-[8rem_1fr_6rem]">
        <Field label={L('PLZ', 'Postcode')}>{(p) => <Input {...p} {...f('postal_code')} />}</Field>
        <Field label={L('Ort', 'City')}>{(p) => <Input {...p} {...f('city')} />}</Field>
        <Field label={L('Land', 'Country')}>{(p) => <Input {...p} maxLength={2} {...f('country')} />}</Field>
      </div>
    </div>
  );
}

