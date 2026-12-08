'use client';

import { Check, Circle, Clock, X } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { useL } from '@/lib/i18n';
import type { ActionOut, StepOut } from '@/lib/types';
import { DateTimeText } from './shared';
import { cx } from './ui';

export function ApprovalSteps({ steps }: { steps: StepOut[] }) {
  const L = useL();
  const tr = useTranslations('roles');
  const icon = { done: Check, current: Clock, waiting: Circle, rejected: X };
  const label = { done: L('erledigt', 'done'), current: L('ist dran', 'current'), waiting: L('wartet', 'waiting'), rejected: L('abgelehnt', 'rejected') };
  return (
    <ol className="space-y-3">
      {steps.map((s) => {
        const Icon = icon[s.state];
        return (
          <li key={s.position} className="flex items-start gap-3">
            <span className={cx('grid size-7 shrink-0 place-items-center rounded-full', s.state === 'done' && 'bg-green-100 text-green-800', s.state === 'current' && 'bg-amber-100 text-amber-900', s.state === 'waiting' && 'bg-slate-100 text-slate-500', s.state === 'rejected' && 'bg-red-100 text-red-800')}>
              <Icon className="size-4" aria-hidden />
            </span>
            <div className="text-sm">
              <p className="font-medium">{s.position}. {s.name} <span className="font-normal text-muted">({label[s.state]})</span></p>
              <p className="text-xs text-muted">{s.approver_name ?? (s.approver_role ? tr(s.approver_role as 'legal') : '–')}</p>
            </div>
          </li>
        );
      })}
    </ol>
  );
}

export function ApprovalHistory({ actions }: { actions: ActionOut[] }) {
  const L = useL();
  const verbs: Record<string, string> = { submitted: L('eingereicht', 'submitted'), approved: L('freigegeben', 'approved'), rejected: L('abgelehnt', 'rejected'), withdrawn: L('zurückgezogen', 'withdrawn') };
  return (
    <ul className="space-y-3 text-sm">
      {actions.map((a, i) => (
        <li key={i} className="border-l-2 border-line pl-3">
          <p>
            <span className="font-medium">{a.actor_name ?? '–'}</span> {verbs[a.action] ?? a.action}
            {a.on_behalf_of_name && <span className="text-muted"> ({L('in Vertretung für', 'on behalf of')} {a.on_behalf_of_name})</span>}
          </p>
          {a.comment && <p className="mt-0.5 text-muted">„{a.comment}“</p>}
          <p className="text-xs text-muted"><DateTimeText value={a.created_at} /></p>
        </li>
      ))}
    </ul>
  );
}
