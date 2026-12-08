'use client';

import { Suspense } from 'react';
import { AuditAdmin, DelegationsAdmin, DepartmentsAdmin, RulesAdmin, SettingsAdmin, TypesAdmin, UsersAdmin, WorkflowsAdmin } from '@/components/admin';
import { PageHeader, cx } from '@/components/ui';
import { useL } from '@/lib/i18n';
import { useMe } from '@/lib/session';
import { useParamsState } from '@/lib/use-params-state';

function Admin() {
  const L = useL();
  const me = useMe();
  const role = me.data?.role;
  const { get, set } = useParamsState<'tab'>();
  const tabs = [
    ['benutzer', L('Benutzer', 'Users'), role === 'admin'],
    ['abteilungen', L('Abteilungen', 'Departments'), role === 'admin'],
    ['vertragsarten', L('Vertragsarten', 'Contract types'), role === 'admin'],
    ['ablaeufe', L('Freigabeabläufe', 'Workflows'), role === 'admin'],
    ['regeln', L('Prüfregeln', 'Risk rules'), role === 'admin' || role === 'legal'],
    ['vertretungen', L('Vertretungen', 'Deputies'), true],
    ['einstellungen', L('Einstellungen', 'Settings'), role === 'admin'],
    ['protokoll', L('Protokoll', 'Audit log'), role === 'admin' || role === 'legal'],
  ].filter((t) => t[2]) as [string, string, boolean][];
  const tab = get('tab') || tabs[0]?.[0];
  return (
    <>
      <PageHeader title={L('Verwaltung', 'Administration')} description={L('Einstellungen nur für Ihr Unternehmen. Es gibt keinen übergreifenden Plattform-Zugang.', 'Settings for your company only. There is no cross-company platform access.')} />
      <div role="tablist" aria-label={L('Bereiche', 'Sections')} className="mb-6 flex gap-1 overflow-x-auto border-b border-line">
        {tabs.map(([k, label]) => (
          <button key={k} role="tab" aria-selected={tab === k} onClick={() => set({ tab: k })} className={cx('-mb-px border-b-2 px-3 py-2 text-sm font-medium whitespace-nowrap', tab === k ? 'border-brand-600 text-brand-800' : 'border-transparent text-muted hover:text-ink')}>{label}</button>
        ))}
      </div>
      <div role="tabpanel">
        {tab === 'benutzer' && <UsersAdmin />}
        {tab === 'abteilungen' && <DepartmentsAdmin />}
        {tab === 'vertragsarten' && <TypesAdmin />}
        {tab === 'ablaeufe' && <WorkflowsAdmin />}
        {tab === 'regeln' && <RulesAdmin />}
        {tab === 'vertretungen' && <DelegationsAdmin />}
        {tab === 'einstellungen' && <SettingsAdmin />}
        {tab === 'protokoll' && <AuditAdmin />}
      </div>
    </>
  );
}

export default function Page() {
  return <Suspense><Admin /></Suspense>;
}
