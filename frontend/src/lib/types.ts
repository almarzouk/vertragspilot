export * from './api-types';
import type { MeOut } from './api-types';

export type Role = 'legal' | 'owner' | 'approver' | 'management' | 'admin';
export type Me = MeOut & { role: Role };
