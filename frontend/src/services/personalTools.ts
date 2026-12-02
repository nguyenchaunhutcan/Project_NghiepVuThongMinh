import { apiFetch } from './http';
import { readAccountResponse } from './account';

/** Existing authenticated APIs; never falls back to sample data. */
export async function personalRequest<T>(path: string, options: { method?: string; body?: unknown; signal?: AbortSignal } = {}): Promise<T> {
  return readAccountResponse(await apiFetch(`/api/v1/${path}`, {
    method: options.method ?? 'GET', credentials: 'include', cache: 'no-store', signal: options.signal,
    headers: { 'Content-Type': 'application/json' },
    ...(options.body === undefined ? {} : { body: JSON.stringify(options.body) }),
  }));
}
export type FinancialGoal = {
  id: number; title: string; targetAmount: number; allocatedAmount: number; monthlyContribution: number;
  annualRate: number; targetDate: string; version: number; projectedAmount: number;
  requiredMonthlyContribution: number; shortfall: number; progressPercent: number;
};
export type KnowledgeSource = { id: string; title: string; source: string; content: string; chunk: number };
