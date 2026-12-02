// Imported only after the backend confirms the current cookie session.
try {
  const response = await fetch('/api/v1/auth/me', { credentials: 'include', cache: 'no-store' });
  if (response.status === 401) {
    window.location.replace('/dang-nhap/?session=expired&next=' + encodeURIComponent(location.pathname + location.search + location.hash));
  } else {
    if (!response.ok) throw Error('Chưa kiểm tra được phiên đăng nhập.');
    const payload = await response.json();
    if (!payload?.data?.id) throw Error('Phiên đăng nhập chưa hợp lệ.');
    await import('__APP_ENTRY__');
  }
} catch {
  const root = document.getElementById('root');
  root.className = 'app-status';
  const title = document.createElement('h1'); title.textContent = 'Chưa mở được ứng dụng';
  const text = document.createElement('p'); text.textContent = 'Không kết nối được hoặc chưa tải xong giao diện. Bạn có thể tải lại trang để thử lại.';
  const retry = document.createElement('a'); retry.href = location.pathname + location.search + location.hash; retry.textContent = 'Thử lại';
  const home = document.createElement('a'); home.href = '/'; home.textContent = 'Về trang giới thiệu';
  root.replaceChildren(title, text, retry, home);
}
