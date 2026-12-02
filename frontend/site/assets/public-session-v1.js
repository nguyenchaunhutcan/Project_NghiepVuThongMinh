(() => {
const requestedNext = new URLSearchParams(location.search).get('next') || '';
const appDestination = /^\/app\/(?:[a-z0-9-]+)?(?:[?#].*)?$/.test(requestedNext) ? requestedNext : '/app/';
// The server validates the HttpOnly session cookie. Local profile caches never
// determine whether a visitor is authenticated.
(async function () {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 6000);
  try {
    const response = await fetch('/api/v1/auth/me', { credentials: 'include', cache: 'no-store', signal: controller.signal });
    if (!response.ok) return;
    const payload = await response.json();
    if (payload?.data?.id) window.location.replace(appDestination);
  } catch { /* Keep the public page usable when the server cannot be reached. */ }
  finally { clearTimeout(timeout); }
})();

})();
