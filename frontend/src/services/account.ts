import { apiFetch } from './http';
import type { UserProfile } from '../types';
export async function readAccountResponse<T>(response: Response): Promise<T> {
  const payload = await response.json().catch(() => null);
  if (!response.ok || !payload || typeof payload !== 'object') {
    const validation = payload?.status === 'VALIDATION_ERROR' && payload.data && typeof payload.data === 'object'
      ? Object.values(payload.data).filter(value => typeof value === 'string').join('. ') : '';
    throw new Error(validation || payload?.message || (response.status === 401 ? 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.' : 'Chưa kết nối được máy chủ. Hãy thử lại sau.'));
  }
  return payload.data as T;
}
export type UpdateAccount = { username: string; email: string; displayName: string; currentPassword?: string };
export async function getAccount(signal?: AbortSignal): Promise<UserProfile> {
  return readAccountResponse(await apiFetch('/api/v1/account/me', { credentials: 'include', signal }));
}
export async function updateAccount(data: UpdateAccount): Promise<UserProfile> {
  return readAccountResponse(await apiFetch('/api/v1/account/profile', { method: 'PUT', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) }));
}
export async function changeAccountPassword(currentPassword: string, newPassword: string): Promise<void> {
  await readAccountResponse(await apiFetch('/api/v1/account/password', { method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ currentPassword, newPassword }) }));
}
