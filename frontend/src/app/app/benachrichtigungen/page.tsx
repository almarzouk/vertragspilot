'use client';

import { useQuery } from '@tanstack/react-query';
import Link from 'next/link';
import { useAction } from '@/components/hooks';
import { DateTimeText } from '@/components/shared';
import { Button, Card, EmptyState, ErrorState, LoadingState, PageHeader, cx } from '@/components/ui';
import { api } from '@/lib/api';
import { useL } from '@/lib/i18n';
import type { NotificationList } from '@/lib/types';

export default function Notifications() {
  const L = useL();
  const q = useQuery({ queryKey: ['notifications', 'all'], queryFn: () => api<NotificationList>('/notifications') });
  const inv = [['notifications']];
  const readAll = useAction(() => api('/notifications/read-all', { method: 'POST' }), { invalidate: inv, success: L('Alle gelesen.', 'All read.') });
  const read = useAction((id: string) => api(`/notifications/${id}/read`, { method: 'POST' }), { invalidate: inv, success: L('Gelesen.', 'Read.') });
  return (
    <>
      <PageHeader title={L('Benachrichtigungen', 'Notifications')} description={L('Fristerinnerungen, Freigaben und Eskalationen. In dieser Demo werden keine E-Mails verschickt.', 'Deadline reminders, approvals and escalations. No emails are sent in this demo.')}
        actions={!!q.data?.unread && <Button variant="secondary" onClick={() => readAll.mutate()} loading={readAll.isPending}>{L('Alle als gelesen markieren', 'Mark all as read')}</Button>} />
      <Card>
        {q.isLoading ? <div className="p-4"><LoadingState /></div> : q.error || !q.data ? <ErrorState error={q.error} retry={() => q.refetch()} /> : q.data.items.length === 0 ? <EmptyState title={L('Keine Benachrichtigungen', 'No notifications')} /> : (
          <ul className="divide-y divide-line">
            {q.data.items.map((n) => (
              <li key={n.id} className={cx('flex items-start justify-between gap-3 px-5 py-4 text-sm', !n.read_at && 'bg-brand-50/60')}>
                <div className="min-w-0">
                  <p className="font-medium">{!n.read_at && <span className="sr-only">{L('Ungelesen: ', 'Unread: ')}</span>}{n.link ? <Link href={n.link} className="hover:underline">{n.title}</Link> : n.title}</p>
                  {n.body && <p className="mt-0.5 text-muted">{n.body}</p>}
                  <p className="mt-1 text-xs text-muted"><DateTimeText value={n.created_at} /></p>
                </div>
                {!n.read_at && <Button size="sm" variant="ghost" onClick={() => read.mutate(n.id)}>{L('Gelesen', 'Read')}</Button>}
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  );
}
