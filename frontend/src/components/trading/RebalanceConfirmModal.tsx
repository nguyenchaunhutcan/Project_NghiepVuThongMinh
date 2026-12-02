import { useEffect, useState } from 'react';
import { AlertTriangle, ArrowDownLeft, ArrowUpRight, Check, LoaderCircle, ShieldCheck } from 'lucide-react';
import { RebalancePlan } from '../../types';
import { formatVND } from '../../utils/formatters';
import { AccountDialog } from '../ui/AccountDialog';

interface RebalanceConfirmModalProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: () => Promise<void>;
  plan: RebalancePlan | null;
  executing: boolean;
}

export function RebalanceConfirmModal({ isOpen, onClose, onConfirm, plan, executing }: RebalanceConfirmModalProps) {
  const [acknowledged, setAcknowledged] = useState(false);
  useEffect(() => { setAcknowledged(false); }, [isOpen, plan?.planToken]);

  if (!isOpen || !plan) return null;

  const actions = plan.actions ?? [];
  const earlyActions = actions.filter(action => action.actionType === 'SETTLE_SAVINGS' && action.earlySettlement);
  const hasEarlySettlement = earlyActions.length > 0;
  const earlySettlementMoney = earlyActions.reduce((sum, action) => sum + (action.estimatedTotalMoney || 0), 0);
  const totalFeesAndTax = (plan.totalEstimatedFees || 0) + (plan.totalEstimatedTax || 0);
  const netCashImpact = plan.netCashImpact || 0;
  const canConfirm = !executing && !!plan.planToken && actions.length > 0 && (!hasEarlySettlement || acknowledged);
  const actionLabels: Record<string, string> = {SELL:'Bán', SETTLE_SAVINGS:'Tất toán tiết kiệm', BUY:'Mua', OPEN_SAVINGS:'Mở tiết kiệm'};

  const handleConfirmClick = async () => {
    if (!canConfirm) return;
    await onConfirm();
  };

  return <AccountDialog title="Xác nhận tái cân bằng mô phỏng" onClose={onClose} busy={executing} wide>
    <header className="px-5 pb-5 pt-6 sm:px-7">
      <h2 className="pr-10 text-xl font-semibold tracking-tight text-text-primary">Xác nhận tái cân bằng</h2>
      <p className="mt-2 max-w-lg text-sm leading-relaxed text-text-secondary">Xem lại {actions.length} thao tác trước khi ghi nhận vào danh mục mô phỏng.</p>
    </header>

    <div className="space-y-6 px-5 pb-6 sm:px-7">
      <dl className="grid grid-cols-1 gap-4 border-y border-border-subtle py-5 sm:grid-cols-2 sm:gap-6">
        <div><dt className="text-xs text-text-secondary">Thay đổi tiền mặt dự kiến</dt><dd className={`mt-2 text-2xl font-semibold tabular-nums ${netCashImpact < 0 ? 'text-text-primary' : 'text-accent-emerald'}`}>{netCashImpact > 0 ? '+' : ''}{formatVND(netCashImpact)}</dd></div>
        <div><dt className="text-xs text-text-secondary">Phí giao dịch và thuế dự kiến</dt><dd className="mt-2 text-2xl font-semibold tabular-nums text-text-primary">{formatVND(totalFeesAndTax)}</dd></div>
      </dl>

      {hasEarlySettlement && <section aria-labelledby="early-settlement-title" className="rounded-lg bg-amber-500/10 p-4">
        <h3 id="early-settlement-title" className="flex items-start gap-2 text-sm font-semibold text-text-primary"><AlertTriangle size={18} className="mt-0.5 shrink-0 text-accent-gold"/>{earlyActions.length} sổ tiết kiệm sẽ được tất toán trước hạn</h3>
        <p className="mt-2 text-sm leading-relaxed text-text-secondary">Dự kiến thu về <strong className="font-semibold tabular-nums text-text-primary">{formatVND(earlySettlementMoney)}</strong> để mua tài sản. Lãi được tính theo chính sách rút trước hạn của ứng dụng.</p>
        <details className="mt-3 text-xs text-text-secondary"><summary className="cursor-pointer py-1 font-medium text-text-primary">Xem các sổ và lý do tất toán</summary><ul className="mt-2 divide-y divide-border-subtle">{earlyActions.map((action,index) => <li key={`${action.ticker}-${index}`} className="py-3"><div className="flex flex-wrap justify-between gap-2 font-semibold text-text-primary"><span>Sổ #{action.ticker}</span><span className="tabular-nums">{formatVND(action.estimatedTotalMoney)}</span></div><p className="mt-1 leading-relaxed">{action.note || action.assetName}</p></li>)}</ul></details>
        <label className="mt-4 flex cursor-pointer items-start gap-2.5 border-t border-border-subtle pt-4 text-sm leading-relaxed text-text-primary"><input type="checkbox" checked={acknowledged} disabled={executing} onChange={event => setAcknowledged(event.target.checked)} className="mt-1 h-4 w-4 shrink-0 accent-emerald-700"/><span>Tôi đồng ý tất toán trước hạn và áp dụng lãi suất rút sớm.</span></label>
      </section>}

      <section aria-labelledby="rebalance-actions-title">
        <h3 id="rebalance-actions-title" className="text-sm font-semibold text-text-primary">Giao dịch dự kiến</h3>
        {actions.length ? <ul className="mt-2 divide-y divide-border-subtle">{actions.map((action,index) => {
          const incoming = action.actionType === 'SELL' || action.actionType === 'SETTLE_SAVINGS';
          const knownAction = !!actionLabels[action.actionType];
          const Icon = incoming ? ArrowDownLeft : ArrowUpRight;
          return <li key={`${action.actionType}-${action.ticker}-${index}`} className="flex items-start gap-3 py-3.5">
            <Icon size={18} className={`mt-1 shrink-0 ${incoming ? 'text-accent-emerald' : 'text-text-secondary'}`} aria-hidden="true"/>
            <div className="min-w-0 flex-1"><p className="text-sm font-medium text-text-primary">{actionLabels[action.actionType] || action.actionType}</p><p className="mt-0.5 break-words text-xs leading-relaxed text-text-secondary">{action.actionType === 'SETTLE_SAVINGS' ? `Sổ #${action.ticker}` : action.assetName || action.ticker}{(action.actionType === 'BUY' || action.actionType === 'SELL') && action.roundedQuantity > 0 ? ` · ${action.roundedQuantity.toLocaleString('vi-VN')} ${action.assetClass === 'GOLD' ? 'chỉ' : 'CP'}` : ''}</p></div>
            <span className={`shrink-0 pt-0.5 text-right text-sm font-semibold tabular-nums ${incoming ? 'text-accent-emerald' : 'text-text-primary'}`}>{knownAction ? incoming ? '+' : '−' : ''}{formatVND(action.estimatedTotalMoney || 0)}</span>
          </li>;
        })}</ul> : <p className="mt-3 text-sm text-text-secondary">Chưa có giao dịch cần thực hiện.</p>}
      </section>

      <p className="text-xs leading-relaxed text-text-secondary">Độ lệch tỷ trọng hiện tại: <strong className="font-medium text-text-primary">{Number.isFinite(plan.maxDriftPercent) ? plan.maxDriftPercent.toLocaleString('vi-VN', {maximumFractionDigits:1}) + '%' : '—'}</strong>. Số dư và tỷ trọng sẽ được tính lại sau khi hoàn tất.</p>
      <p className="flex items-start gap-2 text-xs leading-relaxed text-text-secondary"><ShieldCheck size={16} className="shrink-0"/>Các thao tác chỉ ghi vào danh mục mô phỏng, không đặt lệnh tại công ty chứng khoán.</p>
      {!plan.planToken && <p role="status" className="text-sm text-accent-rose">Kế hoạch chưa sẵn sàng. Đóng cửa sổ và làm mới dữ liệu để thử lại.</p>}
    </div>

    <footer className="sticky bottom-0 flex flex-wrap items-center justify-end gap-3 border-t border-border-subtle bg-surface-container-lowest px-5 py-4 sm:px-7">
      <button type="button" onClick={onClose} disabled={executing} className="rounded-lg px-4 py-2.5 text-sm font-medium text-text-secondary hover:bg-surface-container disabled:opacity-50">Hủy bỏ</button>
      <button type="button" onClick={handleConfirmClick} disabled={!canConfirm} className="inline-flex items-center justify-center gap-2 rounded-lg bg-accent-emerald px-4 py-2.5 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-50">{executing ? <LoaderCircle size={16} className="animate-spin"/> : <Check size={16}/>} {executing ? 'Đang thực hiện…' : 'Xác nhận mô phỏng'}</button>
    </footer>
  </AccountDialog>;
}
