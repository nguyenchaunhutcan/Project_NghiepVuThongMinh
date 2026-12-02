import { DataStamp } from '../guidance/DataStamp';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Crown, ShieldCheck, Loader2, Sparkles, X } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { AccountDialog } from '../ui/AccountDialog';
import { subscriptionRequest as request, type Access, type Forecast, type ModelInfo } from '../../services/subscription';
const field = 'rounded-lg border border-border-subtle bg-surface px-3 py-2 text-sm text-text-primary';
const button = 'rounded-lg bg-accent-emerald px-4 py-2 text-sm font-semibold text-white disabled:opacity-50';
const date = (value: string) => new Date(value).toLocaleDateString('vi-VN');
type AdminUser = { id: number; username: string; email: string; role: 'USER' | 'ADMIN'; plan: 'FREE' | 'PRO'; paid_through: string | null };

function AdminUsers({ onClose }: { onClose: () => void }) {
 const [query, setQuery] = useState(''), [users, setUsers] = useState<AdminUser[]>([]), [busy, setBusy] = useState(false), [error, setError] = useState(''), [notice, setNotice] = useState('');
 const controller = useRef<AbortController | null>(null);
 const search = async () => { controller.current?.abort(); const c = new AbortController(); controller.current = c; setBusy(true); setError(''); try { setUsers(await request<AdminUser[]>(`/api/v1/admin/users?query=${encodeURIComponent(query)}`, 'GET', undefined, undefined, c.signal)); } catch (e) { if (!c.signal.aborted) setError(e instanceof Error ? e.message : 'Chưa tải được tài khoản.'); } finally { if (!c.signal.aborted) setBusy(false); } };
 useEffect(() => { void search(); return () => controller.current?.abort(); }, []);
 const save = async (u: AdminUser) => { setBusy(true); setError(''); setNotice(''); try { await request(`/api/v1/admin/users/${u.id}/access`, 'PUT', { role: u.role, pro: u.plan === 'PRO' }); setNotice(`Đã cập nhật quyền của ${u.username}.`); } catch (e) { setError(e instanceof Error ? e.message : 'Chưa lưu được.'); } finally { setBusy(false); } };
 return <AccountDialog title="Quản lý tài khoản" onClose={onClose} busy={busy} wide><div className="space-y-4 p-6">
  <h2 className="text-xl font-semibold">Vai trò và gói sử dụng</h2><p className="text-sm text-text-secondary">Vai trò quản trị và gói Pro được quản lý riêng. Cấp Pro ở đây cho 30 ngày, không thu tiền.</p>
  <form className="flex gap-2" onSubmit={e => { e.preventDefault(); void search(); }}><input className={`${field} min-w-0 flex-1`} aria-label="Tìm tài khoản" placeholder="Tên đăng nhập hoặc email" maxLength={80} value={query} onChange={e => setQuery(e.target.value)}/><button className={button} disabled={busy}>Tìm</button></form>
  {error && <p role="alert" className="text-sm text-accent-rose">{error}</p>}{notice && <p role="status" className="text-sm text-accent-emerald">{notice}</p>}
  <div className="max-h-[55vh] space-y-3 overflow-y-auto">{users.map(u => <div key={u.id} className="flex flex-wrap items-center gap-3 rounded-lg border border-border-subtle p-3"><div className="min-w-32 flex-1"><p className="text-sm font-semibold">{u.username}</p><p className="break-all text-xs text-text-muted">{u.email}</p></div><label className="text-xs">Vai trò<select aria-label={`Vai trò ${u.username}`} className={`${field} ml-2`} disabled={busy} value={u.role} onChange={e => setUsers(rows => rows.map(r => r.id === u.id ? { ...r, role: e.target.value as AdminUser['role'] } : r))}><option value="USER">User</option><option value="ADMIN">Admin</option></select></label><label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={u.plan === 'PRO'} disabled={busy} onChange={e => setUsers(rows => rows.map(r => r.id === u.id ? { ...r, plan: e.target.checked ? 'PRO' : 'FREE' } : r))}/>Pro</label><button type="button" className={button} disabled={busy} onClick={() => void save(u)}>Lưu {u.username}</button></div>)}</div>
  {!busy && !users.length && <p className="text-sm text-text-muted">Không có tài khoản phù hợp.</p>}
 </div></AccountDialog>;
}

export function ProStockForecast({ selectedTicker }: { selectedTicker?: string } = {}) {
 const { user, refreshUser } = useAuth();
 const [access, setAccess] = useState<Access | null>(null), [models, setModels] = useState<ModelInfo[]>([]);
 const [loading, setLoading] = useState(false), [busy, setBusy] = useState(false), [error, setError] = useState(''), [notice, setNotice] = useState('');
 const [checkout, setCheckout] = useState(false), [admin, setAdmin] = useState(false), [ticker, setTicker] = useState('FPT'), [selection, setSelection] = useState('all');
 const [results, setResults] = useState<Array<{ id: string; value?: Forecast; error?: string }>>([]);
 const active = useRef<AbortController | null>(null), running = useRef(false);
 const [customTicker, setCustomTicker] = useState(false);
 const forecastTicker = customTicker ? ticker : selectedTicker ?? ticker;
 const latestForecastTicker = useRef(forecastTicker); latestForecastTicker.current = forecastTicker;
 useEffect(() => { setResults([]); }, [forecastTicker]);
 const lastMutation = useRef<{ signature: string; key: string } | null>(null);
 useEffect(() => {
  const c = new AbortController(); active.current?.abort(); active.current = c; lastMutation.current = null; running.current = false;
  setAccess(null); setResults([]); setError(''); setNotice(''); setCheckout(false); setAdmin(false); setBusy(false);
  if (!user) { setLoading(false); return () => c.abort(); }
  setLoading(true);
  Promise.all([request<Access>('/api/v1/subscription', 'GET', undefined, undefined, c.signal), request<ModelInfo[]>('/api/v1/stock-forecasts/models', 'GET', undefined, undefined, c.signal)])
   .then(([a, m]) => { if (!c.signal.aborted) { setAccess(a); setModels(m); } }).catch(e => { if (!c.signal.aborted) setError(e.message); }).finally(() => { if (!c.signal.aborted) setLoading(false); });
  return () => c.abort();
 }, [user?.id]);
 const mutation = async (path: string, method: string, body?: unknown) => {
  if (running.current) return; running.current = true;
  active.current?.abort(); const c = new AbortController(); active.current = c; setBusy(true); setError(''); setNotice('');
  const signature = JSON.stringify([path, body]);
  if (!lastMutation.current || lastMutation.current.signature !== signature) lastMutation.current = { signature, key: crypto.randomUUID() };
  try {
   const a = await request<Access>(path, method, body, lastMutation.current.key, c.signal);
   if (c.signal.aborted) return;
   lastMutation.current = null; setAccess(a); setResults([]); if (path.endsWith('checkout')) setCheckout(false);
   setNotice(a.paymentStatus === 'PAST_DUE' ? 'Gia hạn giả lập thất bại. Gói đã hết hạn và tài khoản trở về Free.' : path.endsWith('checkout') && body && !(body as { success: boolean }).success ? 'Thanh toán giả lập thất bại. Không có khoản tiền nào được thu.' : path.endsWith('checkout') ? `Đã cấp Pro giả lập đến ${date(a.paidThrough ?? '')}. Không thu tiền.` : 'Đã lưu cài đặt gói giả lập. Không thu tiền.');
   await refreshUser();
  } catch (e) { if (!c.signal.aborted) setError(e instanceof Error ? e.message : 'Chưa hoàn tất thao tác. Có thể thử lại với cùng mã yêu cầu.'); }
  finally { if (!c.signal.aborted) { running.current = false; setBusy(false); } }
 };
 const forecast = async (event: FormEvent) => {
  event.preventDefault(); if (!access?.canForecast || running.current) return; running.current = true;
  active.current?.abort(); const c = new AbortController(); active.current = c; setBusy(true); setResults([]); setError(''); setNotice('');
  const requestedTicker = forecastTicker.trim().toUpperCase();
  const ids = selection === 'all' ? models.filter(m => m.available).map(m => m.id) : [selection];
  const outcomes = await Promise.allSettled(ids.map(id => request<Forecast>(`/api/v1/stock-forecasts/${id}?ticker=${encodeURIComponent(requestedTicker)}`, 'GET', undefined, undefined, c.signal)));
  if (!c.signal.aborted) { if (latestForecastTicker.current.trim().toUpperCase() === requestedTicker) setResults(outcomes.map((r, i) => r.status === 'fulfilled' ? { id: ids[i], value: r.value } : { id: ids[i], error: r.reason instanceof Error ? r.reason.message : 'Model chưa sẵn sàng.' })); setBusy(false); running.current = false; }
 };
 return <section className="mb-5 space-y-4 border-t border-border-subtle bg-surface-container-lowest p-4 sm:p-6">
  <div className="flex flex-wrap items-start justify-between gap-3"><div><h2 className="flex items-center gap-2 text-base font-semibold"><Sparkles size={18} className="text-accent-emerald"/>Dự báo từng mã</h2><p className="mt-1 text-xs text-text-secondary">So ba model · Xu hướng sau 20 phiên</p></div><span className="text-xs font-medium text-text-secondary">{access?.plan === 'PRO' ? 'Pro' : 'Free'}{access?.role === 'ADMIN' ? ' · Admin' : ''}</span></div>
  <p className="text-xs leading-relaxed text-text-secondary">Bản thử nghiệm: nâng cấp và gia hạn chỉ giả lập, không thu tiền hoặc nhập thông tin thẻ.</p>
  {loading && <p role="status" className="flex items-center gap-2 text-sm text-text-muted"><Loader2 size={15} className="animate-spin"/>Đang kiểm tra gói...</p>}
  {!user && <p className="text-sm text-text-secondary">Đăng nhập để xem gói sử dụng và thử Pro.</p>}
  {access && <div className="flex flex-wrap items-center gap-3 text-sm">
   {!access.canForecast && <><p className="flex-1 text-text-secondary">Free dùng các tính năng hiện có. Pro mở Logistic, CatBoost và RBF cho từng mã.</p><button type="button" className={button} disabled={busy || !access.demoEnabled} onClick={() => { setError(''); void mutation('/api/v1/subscription/demo/checkout', 'POST', { success: true }); }}><Crown size={14} className="mr-2 inline"/>Nâng cấp Pro (giả lập)</button></>}
   {access.canForecast && <><p className="flex-1 text-text-secondary">{access.paidThrough ? `Pro đến ${date(access.paidThrough)} · ${access.autoRenew ? 'Tự gia hạn giả lập đang bật' : 'Không tự gia hạn'}` : 'Quản trị viên được truy cập cả ba model.'}</p>{access.demoEnabled && <button type="button" className={`${field} text-xs`} disabled={busy} onClick={() => setCheckout(true)}>Quản lý gói giả lập</button>}</>}
   {!access.demoEnabled && <p className="w-full text-xs text-text-muted">Luồng nâng cấp giả lập chưa bật trên máy chủ này.</p>}
   {access.role === 'ADMIN' && <button type="button" className={`${field} flex items-center gap-2`} onClick={() => setAdmin(true)}><ShieldCheck size={15}/>Quản lý tài khoản</button>}
  </div>}
  {error && <p role="alert" className="text-sm text-accent-rose">{error}</p>}{notice && <p role="status" className="text-sm text-accent-emerald">{notice}</p>}
  {access?.canForecast && <>
   <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={customTicker} disabled={busy} onChange={e => { setCustomTicker(e.target.checked); setResults([]); }}/>Nhập mã khác (kể cả ngoài VN100)</label>
   <form onSubmit={forecast} className="flex flex-wrap items-end gap-3 border-t border-border-subtle pt-4"><label className="text-xs text-text-secondary">Mã chứng khoán<input className={`${field} mt-1 block w-32 uppercase`} aria-label="Mã cần dự báo" value={forecastTicker} readOnly={!!selectedTicker && !customTicker} required maxLength={8} pattern="[A-Za-z][A-Za-z0-9]{2,7}" disabled={busy} onChange={e => { setTicker(e.target.value.toUpperCase()); setResults([]); }}/></label><label className="text-xs text-text-secondary">Model<select className={`${field} mt-1 block`} aria-label="Model dự báo" value={selection} disabled={busy} onChange={e => { setSelection(e.target.value); setResults([]); }}><option value="all">So cả ba model</option>{models.map(m => <option key={m.id} value={m.id} disabled={!m.available}>{m.name}{!m.available ? ' · chưa sẵn sàng' : ''}</option>)}</select></label><button className={`${button} flex items-center gap-2`} disabled={busy || !models.some(m => m.available)}>{busy && <Loader2 size={14} className="animate-spin"/>}Xem dự báo</button></form>
   <p className="text-xs leading-relaxed text-text-muted">Cả ba model dùng lịch sử đóng phiên cập nhật theo mã. Cần tối thiểu 61 phiên hợp lệ; lần đầu mở mã mới có thể mất vài giây để tải dữ liệu. Mã ngoài tập huấn luyện được đánh dấu riêng.</p>
   <div className="grid gap-5 lg:grid-cols-3">{results.map(r => <article key={r.id} className="min-w-0 border-t border-border-subtle pt-4"><h3 className="text-sm font-semibold">{models.find(m => m.id === r.id)?.name ?? r.id}</h3>{r.error ? <p role="alert" className="mt-3 text-sm text-accent-rose">{r.error}</p> : r.value && <><p className="mt-1 text-xs text-text-muted">{r.value.ticker}</p><DataStamp session={r.value.asOf}/><p className="mt-2 text-xs text-text-secondary">{r.value.coverage === 'UNSEEN_SYMBOL' ? 'Ngoài tập huấn luyện' : 'Thuộc tập huấn luyện'} · {r.value.historySessions} phiên hợp lệ</p><p className="mt-2 text-xs leading-relaxed text-text-muted">{r.value.notice}</p><p className={`mt-3 text-lg font-semibold ${r.value.direction === 'UP' ? 'text-accent-emerald' : r.value.direction === 'DOWN' ? 'text-accent-rose' : 'text-text-secondary'}`}>{r.value.direction === 'UP' ? 'Nghiêng tăng' : r.value.direction === 'DOWN' ? 'Nghiêng giảm' : 'Chưa rõ xu hướng'}</p><p className="mt-2 text-sm">Điểm tăng <strong className="font-mono-num">{(r.value.upScore * 100).toFixed(1)} / 100</strong></p><details className="mt-3 text-xs text-text-secondary"><summary className="cursor-pointer">Kiểm định lịch sử</summary><p className="mt-2 leading-relaxed">Đúng chiều {(r.value.evaluation.accuracy * 100).toFixed(2)}% · AUC {r.value.evaluation.auc.toFixed(3)} · Đối chứng {(r.value.evaluation.majority_accuracy * 100).toFixed(2)}%. Giai đoạn {date(r.value.evaluation.test_start)}–{date(r.value.evaluation.test_end)}.</p>{r.value.evaluation.dnse_unseen && <p className="mt-2 leading-relaxed">Đối chiếu trên nhóm mã ngoài tập train: đúng chiều {(r.value.evaluation.dnse_unseen.accuracy * 100).toFixed(2)}% · AUC {r.value.evaluation.dnse_unseen.auc.toFixed(3)}. Đây là kết quả của nhóm mã, không phải riêng mã đang xem.</p>}</details></>}</article>)}</div>
   <p className="text-xs leading-relaxed text-text-muted">Chất lượng dự báo còn hạn chế. Kiểm định có giữ riêng 20 mã ngoài tập train và chia theo thời gian; kết quả lịch sử không bảo đảm hiệu quả tương lai. Dự báo tham khảo, không phải khuyến nghị đầu tư.</p>
  </>}
  {checkout && access && <AccountDialog title="Gói Pro giả lập" onClose={() => { if (!busy) setCheckout(false); }} busy={busy}><div className="space-y-4 p-6"><div className="flex items-center justify-between"><h2 className="text-xl font-semibold">Thử gói Pro · 30 ngày</h2><Crown className="text-accent-emerald"/></div><p className="text-sm leading-relaxed text-text-secondary">Đây là môi trường giả lập. Không có thanh toán, không nhập thông tin thẻ, không có khoản tiền nào bị trừ. Thành công giả lập mở Pro trong 30 ngày và bật tự gia hạn giả lập. Bạn có thể tắt tự gia hạn bất cứ lúc nào.</p>{error && <p role="alert" className="text-sm text-accent-rose">{error}</p>}<div className="flex flex-wrap gap-2"><button className={button} type="button" disabled={busy} onClick={() => void mutation('/api/v1/subscription/demo/checkout', 'POST', { success: true })}>Mô phỏng thành công</button><button className={field} type="button" disabled={busy} onClick={() => void mutation('/api/v1/subscription/demo/checkout', 'POST', { success: false })}>Mô phỏng thất bại</button></div>{access.paidThrough && <div className="space-y-3 border-t border-border-subtle pt-4"><label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={access.autoRenew} disabled={busy} onChange={e => void mutation('/api/v1/subscription/demo/settings', 'PUT', { autoRenew: e.target.checked, cardOk: access.demoCardOk })}/>Tự gia hạn giả lập</label><label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={!access.demoCardOk} disabled={busy} onChange={e => void mutation('/api/v1/subscription/demo/settings', 'PUT', { autoRenew: access.autoRenew, cardOk: !e.target.checked })}/>Mô phỏng lần gia hạn tiếp theo thất bại</label><p className="text-xs text-text-muted">Nút dưới kết thúc kỳ giả lập hiện tại ngay và xử lý gia hạn theo cài đặt trên.</p><button className={field} type="button" disabled={busy} onClick={() => void mutation('/api/v1/subscription/demo/renew', 'POST')}>Mô phỏng đến kỳ gia hạn</button></div>}<button type="button" className="flex items-center gap-1 text-sm text-text-muted" disabled={busy} onClick={() => setCheckout(false)}><X size={14}/>Đóng</button></div></AccountDialog>}
  {admin && <AdminUsers onClose={() => setAdmin(false)}/>}
 </section>;
}
