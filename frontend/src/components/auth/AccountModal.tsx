import { useEffect, useState, type FormEvent } from 'react';
import { UserRound, ShieldCheck, ArrowRight } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { AccountDialog } from '../ui/AccountDialog';
import { PasswordField, accountInput, accountButton } from '../ui/PasswordField';
import { getAccount, updateAccount, changeAccountPassword } from '../../services/account';
import { passwordError } from '../../utils/passwordPolicy';
import type { UserProfile } from '../../types';

type Props = { initialSection: 'profile' | 'security'; onClose: () => void; onUpdated: () => Promise<void>; onPasswordChanged: () => void };
export function AccountModal({ initialSection, onClose, onUpdated, onPasswordChanged }: Props) {
  const { logout, refreshUser } = useAuth();
  const [section, setSection] = useState(initialSection);
  const [account, setAccount] = useState<UserProfile | null>(null);
  const [name, setName] = useState(''); const [username, setUsername] = useState(''); const [email, setEmail] = useState('');
  const [current, setCurrent] = useState(''); const [next, setNext] = useState(''); const [confirm, setConfirm] = useState('');
  const [busy, setBusy] = useState(false); const [loading, setLoading] = useState(true);
  const [error, setError] = useState(''); const [notice, setNotice] = useState('');
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    const controller = new AbortController(); setLoading(true); setError('');
    getAccount(controller.signal).then(data => {
      if (!data?.id || typeof data.username !== 'string' || typeof data.email !== 'string') throw new Error('Thông tin tài khoản chưa hợp lệ.');
      setAccount(data); setName(data.displayName ?? ''); setUsername(data.username); setEmail(data.email);
    }).catch(reason => { if (!controller.signal.aborted) setError(reason.message); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [retry]);
  const identityChanged = !!account && (username.trim() !== account.username || email.trim().toLowerCase() !== account.email);
  const dirty = !!account && (name.trim() !== (account.displayName ?? '') || username.trim() !== account.username || email.trim().toLowerCase() !== account.email);
  const save = async (event: FormEvent) => {
    event.preventDefault(); setError(''); setNotice('');
    if (section === 'security') {
      const invalid = passwordError(next);
      if (invalid) { setError(invalid); return; }
      if (next !== confirm) { setError('Mật khẩu xác nhận chưa khớp.'); return; }
      if (current === next) { setError('Mật khẩu mới phải khác mật khẩu hiện tại.'); return; }
    }
    setBusy(true);
    try {
      if (section === 'profile') {
        const updated = await updateAccount({ username: username.trim(), email: email.trim(), displayName: name.trim(), ...(identityChanged ? { currentPassword: current } : {}) });
        setAccount(updated); setName(updated.displayName ?? ''); setUsername(updated.username); setEmail(updated.email); setCurrent('');
        await refreshUser(); await onUpdated(); setNotice('Đã lưu thông tin tài khoản.');
      } else {
        await changeAccountPassword(current, next);
        setCurrent(''); setNext(''); setConfirm('');
        await logout(); onPasswordChanged();
      }
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Chưa lưu được thay đổi.'); }
    finally { setBusy(false); }
  };
  return <AccountDialog title="Cài đặt tài khoản" onClose={onClose} busy={busy} wide>
    <div className="p-6 sm:p-8">
      <div className="pr-10"><p className="text-xs font-medium uppercase tracking-wider text-accent-emerald">Tài khoản của bạn</p><h2 className="mt-2 text-2xl font-semibold">{section === 'profile' ? 'Thông tin cá nhân' : 'Bảo mật tài khoản'}</h2><p className="mt-2 text-sm text-text-secondary">{section === 'profile' ? 'Quản lý tên hiển thị và thông tin đăng nhập.' : 'Cập nhật mật khẩu để bảo vệ tài khoản của bạn.'}</p></div>
      <div className="mt-6 flex gap-5 border-b border-border-subtle" role="tablist" aria-label="Cài đặt tài khoản">{([{ id: 'profile', label: 'Thông tin', Icon: UserRound }, { id: 'security', label: 'Mật khẩu', Icon: ShieldCheck }] as const).map(({ id, label, Icon }) => <button key={id} type="button" role="tab" aria-selected={section === id} disabled={busy} onClick={() => { setSection(id); setCurrent(''); setNext(''); setConfirm(''); setError(''); setNotice(''); }} className={`flex items-center gap-2 border-b-2 py-3 text-sm ${section === id ? 'border-accent-emerald font-semibold text-accent-emerald' : 'border-transparent text-text-secondary'}`}><Icon size={16}/>{label}</button>)}</div>
      {loading ? <p role="status" className="py-10 text-sm text-text-secondary">Đang tải thông tin...</p> : !account ? <div className="py-6"><p role="alert" className="text-sm text-accent-rose">{error}</p><button type="button" onClick={() => setRetry(retry + 1)} className="mt-4 text-sm text-accent-emerald">Tải lại thông tin</button></div> : <form onSubmit={save} className="mt-6 space-y-5">
        <fieldset disabled={busy} className="space-y-5">
          {section === 'profile' ? <>
            <div><label htmlFor="account-name" className="mb-2 block text-sm font-medium">Họ và tên</label><input id="account-name" autoComplete="name" value={name} maxLength={100} onChange={e => setName(e.target.value)} className={accountInput}/></div>
            <div className="grid gap-5 sm:grid-cols-2"><div><label htmlFor="account-username" className="mb-2 block text-sm font-medium">Tên đăng nhập</label><input id="account-username" required minLength={3} maxLength={50} pattern="[a-zA-Z0-9_.-]+" title="Dùng chữ không dấu, số, dấu chấm, gạch dưới hoặc gạch ngang" autoComplete="username" value={username} onChange={e => setUsername(e.target.value)} className={accountInput}/></div><div><label htmlFor="account-email" className="mb-2 block text-sm font-medium">Email</label><input id="account-email" type="email" required maxLength={100} autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} className={accountInput}/></div></div>
            {identityChanged && <><PasswordField id="account-verify-password" label="Mật khẩu hiện tại" autoComplete="current-password" required value={current} onChange={e => setCurrent(e.target.value)}/><p className="text-xs leading-relaxed text-text-secondary">Cần xác nhận mật khẩu khi đổi tên đăng nhập hoặc email. Email này chưa được xác minh.</p></>}
            <div className="flex flex-wrap gap-x-8 gap-y-3 border-t border-border-subtle pt-4 text-xs text-text-secondary"><p>Khẩu vị đầu tư: <span className="text-text-primary">{account.riskScore ?? '—'}/100 điểm</span></p>{account.createdAt && <p>Tham gia từ {new Date(account.createdAt).toLocaleDateString('vi-VN')}</p>}</div>
          </> : <>
            <PasswordField id="account-old-password" label="Mật khẩu hiện tại" required autoComplete="current-password" value={current} onChange={e => setCurrent(e.target.value)}/>
            <PasswordField id="account-new-password" label="Mật khẩu mới" required autoComplete="new-password" aria-describedby="new-password-help" value={next} onChange={e => setNext(e.target.value)}/>
            <p id="new-password-help" className="text-xs text-text-secondary">Ít nhất 12 ký tự. Bạn có thể dùng một cụm từ dễ nhớ.</p>
            <PasswordField id="account-confirm-password" label="Nhập lại mật khẩu mới" required autoComplete="new-password" value={confirm} onChange={e => setConfirm(e.target.value)}/>
            <p className="border-t border-border-subtle pt-4 text-sm leading-relaxed text-text-secondary">Sau khi đổi mật khẩu, tất cả phiên đăng nhập sẽ hết hiệu lực. Bạn cần đăng nhập lại bằng mật khẩu mới.</p>
          </>}
        </fieldset>
        {error && <p role="alert" className="rounded-lg bg-accent-rose/10 p-3 text-sm text-accent-rose">{error}</p>}
        {notice && <p role="status" className="text-sm text-accent-emerald">{notice}</p>}
        <div className="flex flex-col-reverse gap-3 border-t border-border-subtle pt-5 sm:flex-row sm:justify-end"><button type="button" onClick={onClose} disabled={busy} className="rounded-lg border border-border-subtle px-5 py-3 text-sm text-text-secondary">Đóng</button><button type="submit" disabled={busy || (section === 'profile' && !dirty)} className={`${accountButton} sm:w-auto`}>{busy ? 'Đang lưu...' : section === 'profile' ? 'Lưu thay đổi' : 'Đổi mật khẩu'}<ArrowRight size={16}/></button></div>
      </form>}
    </div>
  </AccountDialog>;
}
