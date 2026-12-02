(() => {
const requestedNext = new URLSearchParams(location.search).get('next') || '';
const appDestination = /^\/app\/(?:[a-z0-9-]+)?(?:[?#].*)?$/.test(requestedNext) ? requestedNext : '/app/';
const form = document.querySelector('[data-auth-form]');
const errorBox = document.getElementById('form-error');
const submit = form.querySelector('button[type="submit"]');
const fieldset = form.querySelector('fieldset');
const registering = form.dataset.authForm === 'register';
if (new URLSearchParams(location.search).get('session') === 'expired') {
  document.getElementById('session-notice').hidden = false;
}
function showError(message) { errorBox.textContent = message; errorBox.hidden = false; errorBox.focus(); }
async function sendAuth(path, payload) {
  for (let attempt = 0; attempt < 2; attempt++) {
    const csrf = await fetch('/api/v1/auth/csrf', { credentials: 'include', cache: 'no-store' });
    const protection = await csrf.json();
    if (!csrf.ok || !protection?.data?.token || !protection?.data?.headerName) throw Error('Chưa kết nối được máy chủ. Vui lòng thử lại.');
    const response = await fetch(path, { method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json', [protection.data.headerName]: protection.data.token }, body: JSON.stringify(payload) });
    const result = await response.json().catch(() => null);
    if (response.status === 403 && result?.status === 'CSRF_INVALID' && attempt === 0) continue;
    if (!response.ok || !result?.data?.id) {
      const validation = result?.status === 'VALIDATION_ERROR' && result.data && typeof result.data === 'object' ? Object.values(result.data).filter(value => typeof value === 'string').join('. ') : '';
      throw Error(validation || result?.message || 'Chưa thể xác thực tài khoản. Vui lòng thử lại.');
    }
    return;
  }
}
form.addEventListener('submit', async event => {
  event.preventDefault();
  if (submit.disabled) return;
  errorBox.hidden = true;
  const values = new FormData(form);
  const username = String(values.get('username') || '').trim();
  const password = String(values.get('password') || '');
  if (registering && password.length < 12) { showError('Mật khẩu cần ít nhất 12 ký tự.'); return; }
  if (registering && password !== values.get('confirm')) { showError('Mật khẩu xác nhận chưa khớp.'); return; }
  const payload = registering ? { username, email: String(values.get('email') || '').trim(), displayName: String(values.get('displayName') || '').trim(), password } : { usernameOrEmail: username, password };
  const label = submit.textContent;
  submit.disabled = true; fieldset.disabled = true; submit.textContent = 'Đang xử lý…';
  try {
    await sendAuth(registering ? '/api/v1/auth/register' : '/api/v1/auth/login', payload);
    form.reset();
    window.location.replace(appDestination);
  } catch (error) { showError(error instanceof Error ? error.message : 'Chưa kết nối được máy chủ. Vui lòng thử lại.'); }
  finally { submit.disabled = false; fieldset.disabled = false; submit.textContent = label; }
});

})();
