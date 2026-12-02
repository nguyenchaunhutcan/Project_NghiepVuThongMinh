import React, { useState } from 'react';
import ReactDOM from 'react-dom/client';
import { AuthProvider, useAuth } from '../context/AuthContext';
import { ThemeProvider, useTheme } from '../context/ThemeContext';
import { AuthModal } from '../components/auth/AuthModal';
import { ResearchDiagnostics } from './ResearchDiagnostics';
import '../index.css';

try { localStorage.removeItem('gemini_api_key'); } catch { /* Storage may be unavailable. */ }
function ResearchPage() {
  const { user, isAuthenticated, isLoading, logout } = useAuth();
  const { toggleTheme, isDark } = useTheme();
  const [loginOpen, setLoginOpen] = useState(false);
  const [logoutError, setLogoutError] = useState('');
  const [loggingOut, setLoggingOut] = useState(false);
  return <div className="min-h-screen bg-surface text-text-primary">
    <header className="border-b border-border-subtle bg-surface-container-lowest px-4 py-4 sm:px-8"><div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4"><a href="/" className="text-sm font-semibold">VNxCapital · Về danh mục</a><div className="flex items-center gap-4"><button type="button" onClick={toggleTheme} className="text-sm text-text-secondary">{isDark ? 'Giao diện sáng' : 'Giao diện tối'}</button>{isAuthenticated && <button type="button" disabled={loggingOut} onClick={async () => {
        setLoggingOut(true); setLogoutError('');
        try { await logout(); }
        catch { setLogoutError('Chưa đăng xuất được. Phiên đăng nhập vẫn có thể còn hiệu lực. Vui lòng thử lại.'); }
        finally { setLoggingOut(false); }
      }} className="text-sm text-text-secondary disabled:opacity-50">{loggingOut ? 'Đang đăng xuất…' : 'Đăng xuất'}</button>}</div></div></header>
    {logoutError && <p role="alert" className="mx-auto max-w-6xl px-4 pt-4 text-sm text-text-secondary">{logoutError}</p>}
    <main className="mx-auto max-w-6xl space-y-6 px-4 py-7 sm:px-8"><div><h1 className="text-xl font-semibold">Nghiên cứu model</h1><p className="mt-2 max-w-3xl text-sm leading-relaxed text-text-secondary">Trạng thái kỹ thuật và báo cáo kiểm chứng được tách khỏi luồng đầu tư. Trang này không sửa khẩu vị, phân bổ hoặc tạo giao dịch.</p></div>
      {isLoading ? <p role="status">Đang kiểm tra phiên đăng nhập...</p> : isAuthenticated ? <ResearchDiagnostics key={user?.id}/> : <section className="border-t border-border-subtle pt-6"><p className="text-sm text-text-secondary">Đăng nhập để đọc dữ liệu nghiên cứu.</p><button type="button" onClick={() => setLoginOpen(true)} className="mt-4 rounded-lg bg-accent-emerald px-5 py-2.5 text-sm font-semibold text-white">Đăng nhập</button></section>}
    </main><AuthModal isOpen={loginOpen} onClose={() => setLoginOpen(false)}/>
  </div>;
}
ReactDOM.createRoot(document.getElementById('root') as HTMLElement).render(<React.StrictMode><ThemeProvider><AuthProvider><ResearchPage /></AuthProvider></ThemeProvider></React.StrictMode>);
