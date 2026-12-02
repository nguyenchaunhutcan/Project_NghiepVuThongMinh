import { useEffect, useRef, useState } from 'react';
import type { TabType, RebalancePlan } from '../../types';

type Progress = { steps: number; completed: boolean };
type JourneyProps = {
  activeTab: TabType;
  onNavigate: (tab: TabType) => void;
  userId?: number;
  plan?: RebalancePlan | null;
  // Kept for compatibility with the existing app integration.
  onViewPlan?: () => void;
  canViewPlan?: boolean;
};

async function onboardingRequest(step?: number): Promise<Progress> {
  const options: RequestInit = { credentials: 'include', cache: 'no-store' };
  let path = '/api/v1/account/onboarding';
  if (step !== undefined) {
    const csrf = await fetch('/api/v1/auth/csrf', options);
    const protection = await csrf.json();
    if (!csrf.ok || !protection.data?.token || !protection.data?.headerName) throw Error('Vui lòng đăng nhập lại để lưu tiến độ.');
    options.method = 'PUT';
    options.headers = { [protection.data.headerName]: protection.data.token };
    path += '/' + step;
  }
  const response = await fetch(path, options);
  const payload = await response.json();
  if (!response.ok) throw Error(payload.message || 'Chưa lưu được tiến độ. Vui lòng thử lại.');
  if (!payload.data || ![0, 1, 3, 7, 15].includes(payload.data.steps)) throw Error('Chưa tải được tiến độ hướng dẫn.');
  return payload.data;
}

export function InvestmentJourney({ activeTab, onNavigate, userId, plan }: JourneyProps) {
  const [progress, setProgress] = useState<Progress | null>(null);
  const [panel, setPanel] = useState<0 | 2 | 3 | 4>(0);
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [celebrate, setCelebrate] = useState(false);
  const identity = useRef(userId);
  identity.current = userId;

  useEffect(() => {
    let alive = true;
    setProgress(null);
    setPanel(0);
    setMessage('');
    setCelebrate(false);
    if (userId) onboardingRequest().then(value => { if (alive) setProgress(value); }).catch(() => {});
    return () => { alive = false; };
  }, [userId]);

  useEffect(() => {
    let alive = true;
    if (userId) onboardingRequest().then(value => { if (alive) setProgress(value); }).catch(() => {});
    return () => { alive = false; };
  }, [activeTab, userId]);

  useEffect(() => {
    if (!celebrate) return;
    const timer = window.setTimeout(() => setCelebrate(false), 2200);
    return () => window.clearTimeout(timer);
  }, [celebrate]);

  if (!userId || !progress || (progress.completed && !celebrate)) return null;

  const advance = async (step: number) => {
    const account = userId;
    setBusy(true);
    setMessage('');
    try {
      const value = await onboardingRequest(step);
      if (identity.current !== account) return false;
      setProgress(value);
      if (value.completed) { setCelebrate(true); setPanel(0); }
      return true;
    } catch (error) {
      if (identity.current === account) setMessage(error instanceof Error ? error.message : 'Chưa lưu được tiến độ.');
      return false;
    } finally { if (identity.current === account) setBusy(false); }
  };
  const choose = (step: number) => {
    setMessage('');
    if (step === 1) { setPanel(0); onNavigate('survey'); return; }
    onNavigate('taa');
    if (step === 2) { setPanel(2); return; }
    if (!(progress.steps & 1)) { setPanel(0); setMessage('Bạn cần lưu khảo sát trước.'); onNavigate('survey'); return; }
    if (step === 3 && !(progress.steps & 2)) { setPanel(2); return; }
    if (step === 4 && !(progress.steps & 4)) { setPanel(progress.steps & 2 ? 3 : 2); return; }
    setPanel(step as 3 | 4);
  };
  const labels = ['Khảo sát', 'Phân bổ danh mục', 'Xem kế hoạch', 'Xác nhận thiết lập'];
  const completedCount = [1, 2, 4, 8].filter(bit => progress.steps & bit).length;
  const nextStep = completedCount + 1;
  return <nav aria-label="Các bước đầu tư mô phỏng" className="rounded-xl bg-surface-container-lowest" style={{ padding: '18px', border: '1px solid rgba(5,150,105,0.35)', boxShadow: '0 2px 10px rgba(5,150,105,0.06)' }}>
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h2 className="font-semibold text-text-primary" style={{ fontSize: '16px' }}>Hướng dẫn bắt đầu</h2>
      <span className="rounded-full font-semibold" style={{ padding: '5px 10px', fontSize: '12px', backgroundColor: 'rgba(5,150,105,0.12)', color: '#059669' }} aria-live="polite">Đã hoàn thành {completedCount}/4 bước</span>
    </div>
    <p className="mt-2 text-text-secondary" style={{ fontSize: '13px', lineHeight: '1.5' }}>Làm lần lượt đủ 4 bước để thiết lập danh mục của bạn. Hướng dẫn sẽ tự ẩn sau khi hoàn tất.</p>
    <div role="progressbar" aria-label="Tiến độ thiết lập danh mục" aria-valuemin={0} aria-valuemax={4} aria-valuenow={completedCount} className="mt-3 overflow-hidden rounded-full" style={{ height: '5px', backgroundColor: 'rgba(5,150,105,0.12)' }}>
      <div style={{ height: '100%', width: `${completedCount * 25}%`, backgroundColor: '#059669', transition: 'width 200ms ease' }} />
    </div>
    <ol className="mt-3 grid grid-cols-2 gap-2 lg:grid-cols-4" style={{ fontSize: '13px' }}>
      {labels.map((label, index) => {
        const done = !!(progress.steps & (1 << index));
        const current = index === 0 ? activeTab === 'survey' : panel === index + 1;
        return <li key={label}><button type="button" disabled={busy || celebrate} onClick={() => choose(index + 1)} aria-current={current ? 'step' : undefined}
          style={{ minHeight: '48px', display: 'flex', alignItems: 'center', gap: '10px', border: `1px solid ${done || index + 1 === nextStep ? 'rgba(5,150,105,0.4)' : 'rgba(148,163,184,0.25)'}`, ...(done ? { backgroundColor: 'rgba(5,150,105,0.12)', color: '#059669' } : index + 1 === nextStep ? { backgroundColor: 'rgba(5,150,105,0.06)' } : {}) }}
          className={`w-full rounded-md px-3 py-2 text-left ${done || index + 1 === nextStep ? 'font-semibold' : 'hover:bg-surface-container'}`}>
          <span aria-label={done ? 'Đã hoàn thành' : undefined} style={{ width: '26px', height: '26px', flexShrink: 0, display: 'inline-flex', alignItems: 'center', justifyContent: 'center', borderRadius: '50%', backgroundColor: done || index + 1 === nextStep ? '#059669' : 'rgba(148,163,184,0.14)', ...(done || index + 1 === nextStep ? { color: '#ffffff' } : {}) }}>{done ? '✓' : index + 1}</span><span>{label}</span>
        </button></li>;
      })}
    </ol>
    {celebrate && <p role="status" className="mt-2 text-sm" style={{ color: '#047857' }}>Đã hoàn tất thiết lập!</p>}
    {message && <p role="alert" className="mt-2 text-xs text-accent-rose">{message}</p>}
    {panel !== 0 && !celebrate && <section aria-label="Chi tiết bước hướng dẫn" className="mt-3 border-t border-border-subtle pt-3 text-sm">
      {panel === 2 && <><p>Chọn cách phân bổ bên dưới, rồi tiếp tục với phân bổ hiện tại.</p><button type="button" disabled={busy} className="mt-2 rounded-md bg-accent-emerald px-3 py-2 text-white" onClick={async () => {
        if (!(progress.steps & 1)) { setMessage('Bạn cần lưu khảo sát trước.'); onNavigate('survey'); return; }
        if (await advance(2)) setPanel(3);
      }}>Dùng phân bổ này và xem kế hoạch</button></>}
      {panel === 3 && <><p className="font-semibold">Kế hoạch phân bổ hiện tại</p>
        {plan ? <><p className="mt-2">{plan.executiveSummary}</p><ul className="mt-2">{Object.entries(plan.targetAllocations || {}).map(([asset, weight]) => <li key={asset}>{({ STOCK: 'Cổ phiếu', GOLD: 'Vàng', SAVINGS: 'Tiết kiệm', CASH: 'Tiền mặt' } as Record<string, string>)[asset] || asset}: {(Number(weight) * 100).toLocaleString('vi-VN', { maximumFractionDigits: 2 })}%</li>)}</ul>
          <p className="mt-2 text-xs text-text-secondary">{plan.actions?.length || 0} thao tác được đề xuất. Xem phí và chi tiết trong mục Phân bổ danh mục. Hoàn tất hướng dẫn không thực hiện giao dịch.</p></> : <p className="mt-2">Chưa tải được kế hoạch. Hãy tải lại dữ liệu rồi thử lại.</p>}
        <button type="button" disabled={busy || !plan} className="mt-2 rounded-md bg-accent-emerald px-3 py-2 text-white" onClick={async () => { if (await advance(3)) setPanel(4); }}>Đã xem kế hoạch, tiếp tục</button></>}
      {panel === 4 && <><p>Bạn đã hoàn tất khảo sát, chọn phân bổ và xem kế hoạch. Xác nhận để kết thúc hướng dẫn; không tạo giao dịch.</p>
        <button type="button" disabled={busy} className="mt-2 rounded-md bg-accent-emerald px-3 py-2 text-white" onClick={() => advance(4)}>Xác nhận hoàn tất</button></>}
    </section>}
  </nav>;
}
