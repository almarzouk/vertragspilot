'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useRouter } from 'next/navigation';
import { useCallback } from 'react';
import { api } from './api';
import type { Me, Role } from './types';

export function useMe() {
  return useQuery({ queryKey: ['me'], queryFn: () => api<Me>('/auth/me'), staleTime: 5 * 60_000 });
}

export function useLogout() {
  const qc = useQueryClient();
  const router = useRouter();
  return useCallback(async () => {
    await api('/auth/logout', { method: 'POST' }).catch(() => undefined);
    qc.clear();
    router.replace('/login');
  }, [qc, router]);
}

const any = (...roles: Role[]) => (r?: Role) => !!r && roles.includes(r);

/** UI hints only: the API enforces every permission itself. */
export const can = {
  createContract: any('legal', 'owner', 'admin'),
  manageCounterparties: any('legal', 'owner', 'admin'),
  approvals: any('approver', 'legal', 'management', 'admin', 'owner'),
  manageRules: any('legal', 'admin'),
  manageClauses: any('legal'),
  manageTemplates: any('legal', 'admin'),
  reports: any('legal', 'management', 'admin'),
  admin: any('admin'),
  audit: any('admin', 'legal'),
};
