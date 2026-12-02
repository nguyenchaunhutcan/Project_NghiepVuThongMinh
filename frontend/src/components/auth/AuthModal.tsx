import { useState, type FormEvent } from 'react';
import { ShieldCheck, ArrowRight } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { AccountDialog } from '../ui/AccountDialog';
import { PasswordField, accountInput, accountButton } from '../ui/PasswordField';
import { passwordError } from '../../utils/passwordPolicy';

type Props = { isOpen: boolean; onClose: () => void; onSuccess?: () => void | Promise<void> };
export function AuthModal({ isOpen, onClose, onSuccess }: Props) {
  // Remounting the form clears credentials and messages each time the dialog opens.
  return isOpen ? <AuthForm onClose={onClose} onSuccess={onSuccess}/> : null;
}
function AuthForm({ onClose, onSuccess }: Omit<Props, 'isOpen'>) {
  const { login, register } = useAuth();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [username, setUsername] = useState('');
  const [email, setEmail] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const registering = mode === 'register';
  const submit = async (event: FormEvent) => {
    event.preventDefault(); setError('');
    if (registering) {
      const invalid = passwordError(password);
      if (invalid) { setError(invalid); return; }
      if (confirm !== password) { setError('Mật khẩu xác nhận chưa khớp.'); return; }
    }
    setBusy(true);
    try {
      if (registering) await register({ username: username.trim(), email: email.trim(), password, displayName: displayName.trim() });
      else await login({ usernameOrEmail: username.trim(), password });
      setPassword(''); setConfirm('');
      await onSuccess?.(); onClose();
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Chưa thể đăng nhập. Hãy thử lại.'); }
    finally { setBusy(false); }
  };
  return <AccountDialog title={registering ? 'Tạo tài khoản' : 'Đăng nhập'} onClose={onClose} busy={busy}>
    <div className="px-6 pb-7 pt-7 sm:px-8 sm:pb-8">
      <div className="mb-7 flex items-center gap-2.5"><span className="rounded-xl bg-accent-emerald/10 p-2.5 text-accent-emerald"><ShieldCheck size={22}/></span><span className="font-semibold">VNxCapital</span></div>
      <h2 className="text-2xl font-semibold tracking-tight">{registering ? 'Bắt đầu với tài khoản của bạn' : 'Chào mừng trở lại'}</h2>
      <p className="mt-2 text-sm leading-relaxed text-text-secondary">{registering ? 'Theo dõi tài sản và xây dựng kế hoạch đầu tư của riêng bạn.' : 'Đăng nhập để tiếp tục theo dõi tài sản của bạn.'}</p>
      <form onSubmit={submit} className="mt-6 space-y-4">
        <fieldset disabled={busy} className="space-y-4">
          {registering && <div><label htmlFor="auth-name" className="mb-2 block text-sm font-medium">Họ và tên <span className="font-normal text-text-muted">· Không bắt buộc</span></label><input id="auth-name" autoComplete="name" maxLength={100} value={displayName} onChange={e => setDisplayName(e.target.value)} className={accountInput}/></div>}
          <div><label htmlFor="auth-username" className="mb-2 block text-sm font-medium">{registering ? 'Tên đăng nhập' : 'Tên đăng nhập hoặc email'}</label><input id="auth-username" required autoComplete="username" autoCapitalize="none" spellCheck={false} maxLength={registering ? 50 : 100} minLength={registering ? 3 : undefined} pattern={registering ? '[a-zA-Z0-9_.-]+' : undefined} title={registering ? 'Dùng chữ không dấu, số, dấu chấm, gạch dưới hoặc gạch ngang' : undefined} value={username} onChange={e => setUsername(e.target.value)} className={accountInput}/></div>
          {registering && <div><label htmlFor="auth-email" className="mb-2 block text-sm font-medium">Email</label><input id="auth-email" type="email" required autoComplete="email" maxLength={100} value={email} onChange={e => setEmail(e.target.value)} className={accountInput}/></div>}
          <PasswordField id="auth-password" label="Mật khẩu" required autoComplete={registering ? 'new-password' : 'current-password'} value={password} onChange={e => setPassword(e.target.value)} aria-describedby={registering ? 'auth-password-help' : undefined}/>
          {registering && <><p id="auth-password-help" className="text-xs leading-relaxed text-text-secondary">Ít nhất 12 ký tự. Bạn có thể dùng một cụm từ dễ nhớ.</p><PasswordField id="auth-confirm" label="Nhập lại mật khẩu" required autoComplete="new-password" value={confirm} onChange={e => setConfirm(e.target.value)}/></>}
        </fieldset>
        {error && <p role="alert" className="rounded-lg bg-accent-rose/10 px-3 py-2.5 text-sm leading-relaxed text-accent-rose">{error}</p>}
        <button type="submit" disabled={busy} className={accountButton}>{busy ? 'Đang xử lý...' : registering ? 'Tạo tài khoản' : 'Đăng nhập'}{!busy && <ArrowRight size={16}/>}</button>
      </form>
      <p className="mt-6 border-t border-border-subtle pt-5 text-center text-sm text-text-secondary">{registering ? 'Đã có tài khoản? ' : 'Chưa có tài khoản? '}<button type="button" disabled={busy} onClick={() => { setMode(registering ? 'login' : 'register'); setError(''); setPassword(''); setConfirm(''); }} className="font-semibold text-accent-emerald">{registering ? 'Đăng nhập' : 'Đăng ký ngay'}</button></p>
    </div>
  </AccountDialog>;
}
