import { useEffect, useState, type FormEvent } from 'react';
import { Plus, Pencil, Trash2, Target } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { personalRequest, type FinancialGoal } from '../../services/personalTools';
import { AccountDialog } from '../ui/AccountDialog';
import { FormNumberInput } from '../ui/NumberInput';
import { accountInput, accountButton } from '../ui/PasswordField';
import { formatVND } from '../../utils/formatters';

export function FinancialGoals() {
  const { isAuthenticated, user } = useAuth();
  const [goals, setGoals] = useState<FinancialGoal[]>([]);
  const [loading, setLoading] = useState(true); const [busy, setBusy] = useState(false);
  const [error, setError] = useState(''); const [notice, setNotice] = useState('');
  const [editing, setEditing] = useState<FinancialGoal | 'new' | null>(null);
  const [formError, setFormError] = useState(''); const [retry, setRetry] = useState(0);
  const load = async (signal?: AbortSignal) => {
    const result = await personalRequest<FinancialGoal[]>('goals', { signal });
    if (!Array.isArray(result)) throw new Error('Danh sách mục tiêu chưa hợp lệ.');
    if (!signal?.aborted) setGoals(result);
  };
  useEffect(() => {
    setGoals([]); setError(''); setNotice(''); setEditing(null);
    if (!isAuthenticated) { setLoading(false); return; }
    const controller = new AbortController(); setLoading(true);
    load(controller.signal).catch(reason => { if (!controller.signal.aborted) setError(reason.message); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [user?.id, isAuthenticated, retry]);
  const goal = editing && editing !== 'new' ? editing : null;
  const save = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); setFormError(''); setNotice('');
    const values = new FormData(event.currentTarget);
    const payload = { title: String(values.get('title') ?? '').trim(), targetDate: String(values.get('targetDate')),
      targetAmount: Number(values.get('targetAmount')), allocatedAmount: Number(values.get('allocatedAmount')),
      monthlyContribution: Number(values.get('monthlyContribution')), annualRate: Number(values.get('annualRate')), version: goal?.version ?? 0 };
    if (!payload.title) { setFormError('Nhập tên mục tiêu.'); return; }
    setBusy(true);
    try {
      await personalRequest(goal ? `goals/${goal.id}` : 'goals', { method: goal ? 'PUT' : 'POST', body: payload });
      setEditing(null); setNotice('Đã lưu mục tiêu.');
      try { await load(); } catch { setError('Đã lưu nhưng chưa tải lại được danh sách. Bấm Tải lại để kiểm tra trước khi thêm mới.'); }
    } catch (reason) { setFormError(reason instanceof Error ? reason.message : 'Chưa lưu được mục tiêu.'); }
    finally { setBusy(false); }
  };
  const remove = async (item: FinancialGoal) => {
    if (!window.confirm(`Xóa mục tiêu “${item.title}”?`)) return;
    setBusy(true); setError(''); setNotice('');
    try { await personalRequest(`goals/${item.id}`, { method: 'DELETE' }); setGoals(current => current.filter(g => g.id !== item.id)); setNotice('Đã xóa mục tiêu.'); }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Chưa xóa được mục tiêu.'); }
    finally { setBusy(false); }
  };
  return <section className="border-t border-border-subtle py-6" aria-label="Mục tiêu tích lũy">
    <div className="flex flex-wrap items-start justify-between gap-4"><div><h2 className="flex items-center gap-2 text-base font-semibold"><Target size={18} className="text-accent-emerald"/>Mục tiêu tích lũy</h2><p className="mt-2 text-sm leading-relaxed text-text-secondary">Đặt số tiền cần đạt và theo dõi mức góp mỗi tháng. Vốn bạn khai báo chưa tự trích từ ví hoặc sổ tiết kiệm.</p></div>{isAuthenticated && <button type="button" disabled={busy} onClick={() => { setFormError(''); setEditing('new'); }} className="inline-flex shrink-0 items-center gap-2 rounded-lg bg-accent-emerald px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-50"><Plus size={16}/>Thêm mục tiêu</button>}</div>
    {!isAuthenticated ? <p className="mt-5 text-sm text-text-secondary">Đăng nhập để lưu mục tiêu của bạn.</p> : <>
      {loading && <p role="status" className="mt-5 text-sm text-text-secondary">Đang tải mục tiêu...</p>}
      {error && <div className="mt-4"><p role="alert" className="text-sm text-accent-rose">{error}</p><button type="button" onClick={() => setRetry(retry + 1)} className="mt-2 text-sm text-accent-blue">Tải lại mục tiêu</button></div>}
      {notice && <p role="status" className="mt-4 text-sm text-accent-emerald">{notice}</p>}
      {!loading && !error && !goals.length && <p className="mt-5 text-sm text-text-secondary">Chưa có mục tiêu. Bắt đầu bằng số tiền cần đạt và thời hạn của bạn.</p>}
      <div className="mt-4 divide-y divide-border-subtle">{goals.map(item => <article key={item.id} className="space-y-3 py-5">
        <div className="flex flex-wrap items-start justify-between gap-3"><div><h3 className="font-semibold break-words">{item.title}</h3><p className="mt-1 text-xs text-text-secondary">Đến {item.targetDate.split('-').reverse().join('/')} · Mục tiêu {formatVND(item.targetAmount)}</p></div><div className="flex gap-3"><button type="button" disabled={busy} onClick={() => { setFormError(''); setEditing(item); }} aria-label={`Sửa mục tiêu ${item.title}`} className="inline-flex items-center gap-1.5 text-sm text-accent-blue disabled:opacity-50"><Pencil size={14}/>Sửa</button><button type="button" disabled={busy} onClick={() => void remove(item)} aria-label={`Xóa mục tiêu ${item.title}`} className="inline-flex items-center gap-1.5 text-sm text-text-secondary disabled:opacity-50"><Trash2 size={14}/>Xóa</button></div></div>
        <div className="h-1.5 overflow-hidden rounded-full bg-surface-container-high" role="progressbar" aria-label={`Tiến độ ${item.title}`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.max(0, Math.min(100, item.progressPercent))}><div className="h-full bg-accent-emerald" style={{ width: `${Math.max(0, Math.min(100, item.progressPercent))}%` }}/></div>
        <dl className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-3">{[['Vốn đã dành riêng', item.allocatedAmount], ['Dự kiến khi đến hạn', item.projectedAmount], ['Mức góp cần mỗi tháng', item.requiredMonthlyContribution]].map(([label, amount]) => <div key={String(label)}><dt className="text-xs text-text-secondary">{label}</dt><dd className="mt-1 font-medium tabular-nums">{formatVND(Number(amount))}</dd></div>)}</dl>
        <p className="text-xs leading-relaxed text-text-secondary">Góp cuối tháng · Mức tăng giả định {item.annualRate}%/năm · {item.shortfall > 0 ? `Còn thiếu theo kịch bản ${formatVND(item.shortfall)}` : 'Kịch bản hiện tại đạt số tiền mục tiêu'}</p>
      </article>)}</div>
    </>}
    {editing && <AccountDialog title={goal ? 'Sửa mục tiêu tích lũy' : 'Thêm mục tiêu tích lũy'} onClose={() => setEditing(null)} busy={busy} wide><div className="p-6 sm:p-8"><h2 className="pr-8 text-xl font-semibold">{goal ? 'Sửa mục tiêu tích lũy' : 'Thêm mục tiêu tích lũy'}</h2><p className="mt-2 text-sm text-text-secondary">Ước tính với khoản góp cuối tháng và mức tăng cố định bạn chọn.</p><form onSubmit={save} className="mt-6 space-y-5"><fieldset disabled={busy} className="grid gap-4 sm:grid-cols-2">
      <label className="space-y-2 text-sm sm:col-span-2"><span>Tên mục tiêu</span><input name="title" required maxLength={120} defaultValue={goal?.title ?? ''} className={accountInput}/></label>
      <label className="space-y-2 text-sm"><span>Số tiền cần đạt</span><FormNumberInput name="targetAmount" min={1} max={100000000000000} required defaultValue={goal?.targetAmount ?? ''} className={accountInput}/></label>
      <label className="space-y-2 text-sm"><span>Vốn đã dành riêng</span><FormNumberInput name="allocatedAmount" min={0} max={100000000000000} required defaultValue={goal?.allocatedAmount ?? 0} className={accountInput}/></label>
      <label className="space-y-2 text-sm"><span>Góp mỗi tháng</span><FormNumberInput name="monthlyContribution" min={0} max={100000000000000} required defaultValue={goal?.monthlyContribution ?? 0} className={accountInput}/></label>
      <label className="space-y-2 text-sm"><span>Mức tăng giả định mỗi năm</span><FormNumberInput name="annualRate" min={-50} max={50} step={.01} decimalScale={2} required defaultValue={goal?.annualRate ?? 0} className={accountInput}/></label>
      <label className="space-y-2 text-sm sm:col-span-2"><span>Ngày hoàn thành</span><input name="targetDate" type="date" required defaultValue={goal?.targetDate} className={accountInput}/></label>
    </fieldset>{formError && <p role="alert" className="text-sm text-accent-rose">{formError}</p>}<div className="flex justify-end gap-3 border-t border-border-subtle pt-4"><button type="button" disabled={busy} onClick={() => setEditing(null)} className="rounded-lg border border-border-subtle px-4 py-2.5 text-sm">Hủy</button><button type="submit" disabled={busy} className={`${accountButton} sm:w-auto`}>{busy ? 'Đang lưu...' : 'Lưu mục tiêu'}</button></div></form></div></AccountDialog>}
  </section>;
}
