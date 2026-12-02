type Protection = { token: string; headerName: string };
let protection: Promise<Protection> | undefined;
function csrf(): Promise<Protection> {
  return protection ??= fetch('/api/v1/auth/csrf', { credentials: 'include', cache: 'no-store' })
    .then(async response => {
      const payload = await response.json();
      if (!response.ok || !payload?.data?.token || !payload?.data?.headerName) throw new Error('Không lấy được phiên bảo vệ. Vui lòng thử lại.');
      return payload.data;
    }).catch(error => { protection = undefined; throw error; });
}
/** Only replay requests explicitly rejected by the CSRF filter before reaching a controller. */
export async function apiFetch(input: string, options: RequestInit = {}): Promise<Response> {
  if (!input.startsWith('/api/v1/')) return fetch(input, options);
  const settings = { ...options, credentials: 'include' as RequestCredentials };
  if (['GET', 'HEAD', 'OPTIONS'].includes((options.method || 'GET').toUpperCase())) return fetch(input, settings);
  const send = async () => {
    const token = await csrf();
    options.signal?.throwIfAborted();
    const headers = new Headers(options.headers);
    headers.set(token.headerName, token.token);
    return fetch(input, { ...settings, headers });
  };
  let response = await send();
  if (response.status === 403 && (await response.clone().json().catch(() => null))?.status === 'CSRF_INVALID') {
    protection = undefined;
    response = await send();
  }
  if (response.ok && ['/api/v1/auth/login', '/api/v1/auth/register', '/api/v1/auth/logout', '/api/v1/account/password'].includes(input)) protection = undefined;
  return response;
}
