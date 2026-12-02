import { useEffect, useRef, useState } from 'react';
import { RefreshCw, LogIn, LogOut, Sun, Moon, ChevronDown, UserRound, KeyRound, CalendarDays } from 'lucide-react';
import { TabType, UserProfile } from '../../types';
import { useAuth } from '../../context/AuthContext';
import { useTheme } from '../../context/ThemeContext';

interface HeaderProps {
  activeTab: TabType;
  profile: UserProfile | null;
  loading: boolean;
  onRefresh: () => void;
  onOpenAuth: () => void;
  onOpenAccount: (section: 'profile' | 'security') => void;
}

const titles: Record<TabType, string> = {
  overview: 'Tổng quan tài sản', market: 'Thị trường', ledger: 'Sổ giao dịch',
  markowitz: 'Tối ưu cổ phiếu', taa: 'Phân bổ danh mục', savings: 'Sổ tiết kiệm',
  survey: 'Khảo sát', copilot: 'Cố vấn', comparison: 'So sánh đầu tư',
};

export function Header({ activeTab, profile, loading, onRefresh, onOpenAuth, onOpenAccount }: HeaderProps) {
  const { isAuthenticated, logout, user } = useAuth();
  const { isDark, toggleTheme } = useTheme();
  const currentProfile = user || profile;
  const [accountOpen, setAccountOpen] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);
  const [logoutError, setLogoutError] = useState('');
  const accountRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!accountOpen) return;
    const dismiss = (event: MouseEvent) => {
      if (!accountRef.current?.contains(event.target as Node)) setAccountOpen(false);
    };
    document.addEventListener('mousedown', dismiss);
    return () => document.removeEventListener('mousedown', dismiss);
  }, [accountOpen]);
  const toolClass = 'inline-flex h-9 w-9 items-center justify-center rounded-md text-text-secondary hover:bg-surface-container hover:text-text-primary disabled:opacity-50';
  return (
    <header className="sticky top-0 z-30 flex h-14 shrink-0 items-center justify-between gap-3 border-b border-border-subtle bg-surface-container-lowest px-4 sm:px-8">
      <div className="min-w-0 truncate text-xs text-text-secondary"><span className="hidden sm:inline">Tài sản <span className="mx-2 text-text-muted">/</span></span>{titles[activeTab]}</div>
      <div className="flex shrink-0 items-center gap-1"><span className="mr-3 hidden items-center gap-2 text-xs text-text-secondary lg:inline-flex"><CalendarDays size={16}/>{new Intl.DateTimeFormat('vi-VN', {timeZone: 'Asia/Ho_Chi_Minh',day:'2-digit',month:'2-digit',year:'numeric'}).format(new Date())}</span>
        <button type="button" onClick={onRefresh} disabled={loading} aria-label="Làm mới dữ liệu" title="Làm mới dữ liệu" className={toolClass}>
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
        </button>
        <button type="button" onClick={toggleTheme} aria-label={isDark ? 'Chuyển sang giao diện sáng' : 'Chuyển sang giao diện tối'}
          title={isDark ? 'Chuyển sang giao diện sáng' : 'Chuyển sang giao diện tối'} className={toolClass}>
          {isDark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
        </button>
        {isAuthenticated && currentProfile ? (
          <div ref={accountRef} className="relative ml-2 border-l border-border-subtle pl-3"
            onKeyDown={event => { if (event.key === 'Escape') { setAccountOpen(false); triggerRef.current?.focus(); } }}>
            <button ref={triggerRef} type="button" aria-expanded={accountOpen} aria-controls="account-actions" aria-label={`Tài khoản ${currentProfile.username}`}
              onClick={() => setAccountOpen(open => !open)} className="flex h-9 items-center gap-2 rounded-md px-1.5 text-sm text-text-primary hover:bg-surface-container">
              <span className="flex h-7 w-7 items-center justify-center rounded-full bg-surface-container-high text-xs font-semibold uppercase">{currentProfile.username.substring(0, 2)}</span>
              <span className="hidden max-w-44 truncate sm:block">{currentProfile.displayName || currentProfile.username}</span>
              {currentProfile.role === 'ADMIN' && <span className="rounded bg-accent-emerald/10 px-1.5 py-0.5 text-[10px] text-accent-emerald">Admin</span>}
              <ChevronDown className="h-3.5 w-3.5 text-text-secondary" />
            </button>
            {accountOpen && <div id="account-actions" className="absolute right-0 top-full mt-2 w-60 rounded-lg border border-border-subtle bg-surface-container-lowest p-1 shadow-lg">
              <div className="border-b border-border-subtle px-3 py-3"><p className="truncate text-sm font-semibold">{currentProfile.displayName || currentProfile.username}</p><p className="mt-1 truncate text-xs text-text-secondary">{currentProfile.email}</p></div>
              <button type="button" onClick={() => { setAccountOpen(false); triggerRef.current?.focus(); onOpenAccount('profile'); }} className="flex w-full items-center gap-2 rounded-md px-3 py-2.5 text-left text-sm hover:bg-surface-container"><UserRound size={16}/>Thông tin tài khoản</button>
              <button type="button" onClick={() => { setAccountOpen(false); triggerRef.current?.focus(); onOpenAccount('security'); }} className="flex w-full items-center gap-2 rounded-md px-3 py-2.5 text-left text-sm hover:bg-surface-container"><KeyRound size={16}/>Đổi mật khẩu</button>
              <button type="button" disabled={loggingOut} onClick={async () => {
                setLoggingOut(true);
                setLogoutError('');
                try {
                  await logout();
                  setAccountOpen(false);
                  onRefresh();
                } catch {
                  setLogoutError('Chưa đăng xuất được. Phiên đăng nhập vẫn có thể còn hiệu lực. Vui lòng thử lại.');
                } finally {
                  setLoggingOut(false);
                }
              }} className="flex w-full items-center gap-2 rounded-md px-3 py-2.5 text-left text-sm text-text-primary hover:bg-surface-container disabled:opacity-50">
                <LogOut className="h-4 w-4" />{loggingOut ? 'Đang đăng xuất…' : 'Đăng xuất'}
              </button>
              {logoutError && <p role="alert" className="px-3 py-2 text-xs text-text-secondary">{logoutError}</p>}
            </div>}
          </div>
        ) : <button type="button" onClick={onOpenAuth} className="ml-2 inline-flex items-center gap-2 rounded-md bg-accent-emerald px-3 py-2 text-xs font-semibold text-white hover:opacity-90"><LogIn className="h-4 w-4" />Đăng nhập</button>}
      </div>
    </header>
  );
}
