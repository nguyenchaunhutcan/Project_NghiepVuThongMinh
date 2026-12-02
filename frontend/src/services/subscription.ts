import { apiFetch } from './http';
import { readAccountResponse } from './account';
export type Access = { userId: number; role: 'USER' | 'ADMIN'; plan: 'FREE' | 'PRO'; canForecast: boolean; paidThrough: string | null; autoRenew: boolean; paymentStatus: string; demoEnabled: boolean; demoCardOk: boolean };
export type ModelInfo = { id: string; name: string; horizon: string; available: boolean; asOf: string | null; dataMode: string };
export type Forecast = { ticker: string; modelId: string; modelName: string; direction: string; upScore: number; asOf: string; horizonSessions: number; coverage: 'TRAINING_UNIVERSE' | 'UNSEEN_SYMBOL'; historySessions: number; evaluation: { dnse_unseen?: { accuracy: number; auc: number }; accuracy: number; auc: number; majority_accuracy: number; test_start: string; test_end: string }; dataSource: string; notice: string };
export async function subscriptionRequest<T>(path: string, method = 'GET', body?: unknown, key?: string, signal?: AbortSignal): Promise<T> {
  return readAccountResponse<T>(await apiFetch(path, { method, signal, cache: 'no-store', headers: { ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}), ...(key ? { 'Idempotency-Key': key } : {}) }, ...(body !== undefined ? { body: JSON.stringify(body) } : {}) }));
}
