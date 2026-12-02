import { DataStamp } from '../guidance/DataStamp';
import { useState } from 'react';
import { saveAllocationPreference } from '../../services/api';
import {
  Sparkles, Shield, RefreshCw, CheckCircle2,
  AlertTriangle, ArrowRight, Check
} from 'lucide-react';
import { RebalancePlan, UserProfile, PortfolioValuation } from '../../types';
import { formatVND } from '../../utils/formatters';
import { forecastHorizonLabel, regimeLabel, regimeScore, regimeScoreLabel } from '../../utils/regimeDisplay';
import { CustomTargetsModal } from '../profile/CustomTargetsModal';
import { RegimeIndicator } from '../market/RegimeIndicator';
import { useToast } from '../../context/ToastContext';

interface TaaTabProps {
  plan: RebalancePlan | null;
  profile?: UserProfile | null;
  valuation?: PortfolioValuation | null;
  onRefreshData?: () => Promise<void> | void;
  onConfirmRebalance?: () => Promise<void> | void;
  executing?: boolean;
}

export function TaaTab({
  plan,
  profile,
  onRefreshData,
  onConfirmRebalance,
  executing = false,
}: TaaTabProps) {
  const toast = useToast();
  const [saaOpen, setSaaOpen] = useState(false);
  const [savingPreference, setSavingPreference] = useState(false);
  const changePreference = async (mode: 'SAA' | 'TAA', horizon: number) => {
    setSavingPreference(true);
    try {
      await saveAllocationPreference(mode, horizon);
      await onRefreshData?.();
      toast.success('Đã lưu cách phân bổ. Chưa thực hiện giao dịch; bấm Xem kế hoạch để kiểm tra trước khi xác nhận mô phỏng.');
    } catch (error) { toast.error(error instanceof Error ? error.message : 'Không lưu được chế độ'); }
    finally { setSavingPreference(false); }
  };
  const [isApplyingTAA, setIsApplyingTAA] = useState(false);

  if (!plan) return (
    <section className="vnx-panel p-6 space-y-3">
      <h2 className="text-lg font-bold text-text-primary">Chưa có dữ liệu kế hoạch</h2>
      <p className="text-sm text-text-secondary">Tải dữ liệu danh mục để xem tỷ trọng và kế hoạch tái cân bằng.</p>
      {onRefreshData && <button onClick={() => void onRefreshData()} className="rounded-lg border border-border-subtle px-3 py-2 text-sm text-text-primary hover:bg-surface-container">Tải lại dữ liệu</button>}
    </section>
  );

  const currentStockTarget = ((plan?.targetAllocations?.STOCK ?? 0.40) * 100);
  const currentGoldTarget = ((plan?.targetAllocations?.GOLD ?? 0.20) * 100);
  const currentSavingsTarget = ((plan?.targetAllocations?.SAVINGS ?? 0.30) * 100);
  const currentCashTarget = ((plan?.targetAllocations?.CASH ?? 0.10) * 100);

  // SAA targets (mỏ neo gốc từ khảo sát)
  const saaStock = ((plan?.saaTargets?.STOCK ?? plan?.targetAllocations?.STOCK ?? 0.35) * 100);
  const saaGold = ((plan?.saaTargets?.GOLD ?? plan?.targetAllocations?.GOLD ?? 0.35) * 100);
  const saaSavings = ((plan?.saaTargets?.SAVINGS ?? plan?.targetAllocations?.SAVINGS ?? 0.20) * 100);
  const saaCash = ((plan?.saaTargets?.CASH ?? plan?.targetAllocations?.CASH ?? 0.10) * 100);

  // ML predictions
  const stockPrediction = plan?.mlPredictions?.find(p => p.assetClass === 'STOCK');

  const isTAAActive = plan.taaEnabled === true;
  const horizon = plan.horizonSessions ?? 20;
  const handleApplyTAA = async () => {
    setIsApplyingTAA(true);
    try { await onConfirmRebalance?.(); }
    catch (error) { toast.error(error instanceof Error ? error.message : 'Không mở được kế hoạch', 'Thất bại'); }
    finally { setIsApplyingTAA(false); }
  };

  return (
    <div className="signals-page space-y-6 pb-12">
      <section aria-label="Cách phân bổ danh mục" className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h3 className="text-sm font-semibold text-text-primary">Cách phân bổ danh mục</h3>

          </div>
          <label className="flex items-center gap-3 text-xs text-text-secondary">
            Dự báo sau
            <select aria-label="Kỳ hạn dự báo" disabled={savingPreference} value={horizon}
              onChange={event => void changePreference(isTAAActive ? 'TAA' : 'SAA', Number(event.target.value))}
              className="rounded-lg border border-border-subtle bg-surface-container-lowest px-3 py-2 text-sm font-medium text-text-primary disabled:opacity-50">
              {[20, 60, 120].map(value => <option key={value} value={value}>{forecastHorizonLabel(value)}</option>)}
            </select>
          </label>
        </div>
        <p className="text-[11px] text-text-muted">1, 3 và 6 tháng tương ứng 20, 60 và 120 phiên giao dịch.</p>

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {(['SAA', 'TAA'] as const).map(mode => {
            const selected = (mode === 'TAA') === isTAAActive;
            const isLongTerm = mode === 'SAA';
            const weights = isLongTerm
              ? [saaStock, saaGold, saaSavings, saaCash]
              : [currentStockTarget, currentGoldTarget, currentSavingsTarget, currentCashTarget];
            const colors = ['bg-accent-blue', 'bg-accent-gold', 'bg-indigo-500', 'bg-accent-emerald'];
            const labels = ['Cổ phiếu', 'Vàng SJC', 'Tiết kiệm', 'Tiền mặt'];
            const Icon = isLongTerm ? Shield : Sparkles;
            return (
              <article key={mode} className={`allocation-option flex min-w-0 flex-col rounded-xl border p-5 sm:p-6 ${selected ? 'border-accent-emerald bg-accent-emerald/5' : 'border-border-subtle bg-surface-container-lowest'}`}>
                <button type="button" aria-pressed={selected} disabled={savingPreference}
                  onClick={() => void changePreference(mode, horizon)}
                  className="flex w-full items-start gap-3 text-left disabled:opacity-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4">
                  <Icon className={`mt-0.5 h-5 w-5 shrink-0 ${selected ? 'text-accent-emerald' : 'text-text-secondary'}`} />
                  <span className="min-w-0 flex-1">
                    <span className="block text-base font-semibold text-text-primary">{isLongTerm ? 'Giữ phân bổ dài hạn' : 'Theo tín hiệu thị trường'}</span>
                    <span className="mt-1.5 block text-xs leading-5 text-text-secondary">
                      {isLongTerm ? 'Theo tỷ trọng bạn đã lưu.' : 'Điều chỉnh cổ phiếu theo dự báo VN-Index.'}
                    </span>
                  </span>
                  <span aria-hidden="true" className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border ${selected ? 'border-accent-emerald bg-accent-emerald text-white' : 'border-border-highlight'}`}>
                    {selected && <Check className="h-3.5 w-3.5" />}
                  </span>
                </button>

                <div className="mt-5 flex items-center justify-between gap-3 text-xs">
                  <span className={selected ? 'font-semibold text-accent-emerald' : 'text-text-muted'}>{selected ? 'Đang dùng' : ''}</span>
                  <span className="text-text-secondary">{isLongTerm ? `Điểm khảo sát ${profile?.riskScore ?? '—'}/100` : `Dự báo ${forecastHorizonLabel(horizon)}`}</span>
                </div>
                <div aria-hidden="true" className="mt-3 flex h-2 overflow-hidden rounded-full bg-surface-container-high">
                  {weights.map((weight, index) => <span key={labels[index]} className={colors[index]} style={{ width: `${weight}%` }} />)}
                </div>
                <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-4 sm:grid-cols-4">
                  {weights.map((weight, index) => <div key={labels[index]}>
                    <dt className="flex items-center gap-1.5 text-xs text-text-secondary"><span aria-hidden="true" className={`h-1.5 w-1.5 rounded-full ${colors[index]}`} />{labels[index]}</dt>
                    <dd className="mt-1 text-lg font-semibold tabular-nums text-text-primary">{weight.toFixed(1)}<span className="ml-0.5 text-xs font-normal text-text-muted">%</span></dd>
                  </div>)}
                </dl>
                <div className="mt-5 flex min-h-14 flex-wrap items-center justify-between gap-3 border-t border-border-subtle pt-4">
                  {isLongTerm ? <>

                    <button type="button" onClick={() => setSaaOpen(true)} className="rounded-lg border border-border-subtle px-3 py-2 text-xs font-semibold text-text-primary hover:bg-surface-container">Chỉnh tỷ trọng</button>
                  </> : <p className="text-xs leading-5 text-text-secondary">{isTAAActive ? 'Cổ phiếu thay đổi tối đa 10 điểm %. Thiếu dự báo sẽ giữ tỷ trọng dài hạn.' : 'Chọn để điều chỉnh theo dự báo.'}</p>}
                </div>
              </article>
            );
          })}
        </div>

        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1">
            <p className="text-xs text-text-secondary">Chỉ giao dịch sau khi bạn xác nhận kế hoạch.</p>
            {savingPreference && <p role="status" className="text-xs text-accent-emerald">Đang lưu lựa chọn…</p>}
          </div>
          <button onClick={handleApplyTAA} disabled={savingPreference || isApplyingTAA || executing || !plan.planToken || !plan.actions?.length}
            className="inline-flex shrink-0 items-center justify-center gap-2 rounded-lg bg-accent-emerald px-5 py-2.5 text-sm font-semibold text-white hover:bg-accent-emerald/90 disabled:cursor-not-allowed disabled:opacity-50">
            {isApplyingTAA ? 'Đang mở kế hoạch…' : 'Xem kế hoạch'}<ArrowRight className="h-4 w-4" />
          </button>
        </div>
        {isTAAActive && stockPrediction?.nativeForecast?.available === false && <p role="status" className="text-xs text-text-secondary">Chưa có dự báo hợp lệ cho {forecastHorizonLabel(horizon)}. Danh mục đang giữ phân bổ dài hạn.</p>}
      </section>

      {plan.equityNotice && <p role="status" className="text-sm text-text-secondary">{plan.equityNotice}</p>}

      {/* 2.5 ML Regime Predictions & 3-Column Allocation Comparison */}
        <section className="vnx-panel finance-section p-5 sm:p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-4 border-b border-border-subtle pb-4">
            <h3 className="text-base font-semibold text-text-primary">Tỷ trọng và dự báo</h3>
            <RegimeIndicator prediction={stockPrediction} />
          </div>
          {stockPrediction?.nativeForecast?.available && <DataStamp session={stockPrediction.nativeForecast.session}/>}
          <details className="text-xs text-text-secondary">
            <summary className="cursor-pointer font-medium">Chi tiết dự báo</summary>
            <p className="mt-3 leading-5">Dự báo chỉ mang tính tham khảo, không phải khuyến nghị đầu tư</p>
          {/* Cards for ML Signal */}
          <div className="signal-columns grid grid-cols-1 md:grid-cols-2 gap-6">
            {plan.mlPredictions?.map((ml) => (
              <div
                key={ml.assetClass}
                className="signal-column min-w-0 py-3"
              >
                <div className="flex items-center justify-between mb-3">
                  <span className="font-bold text-sm text-text-primary">
                    {ml.assetClass === 'STOCK' ? 'Cổ phiếu VN-Index' : 'Vàng miếng SJC'}
                  </span>
                  <span title={ml.modelName} className="text-[10px] font-mono font-medium text-text-muted px-2 py-0.5 rounded bg-surface-container border border-border-subtle">
                    {ml.nativeForecast ? forecastHorizonLabel(ml.horizonSessions ?? 20) : 'Chưa có dự báo'}
                  </span>
                </div>

                <div className="signal-metrics grid grid-cols-1 sm:grid-cols-3 gap-4 text-left">
                  <div className="py-2 min-w-0">
                    <span className="text-[10px] text-text-muted block font-medium">Tín hiệu</span>
                    <strong
                      className={`text-xs block mt-0.5 ${
                        ml.signal === 1
                          ? 'text-accent-emerald'
                          : ml.signal === -1
                          ? 'text-accent-rose'
                          : 'text-amber-500'
                      }`}
                    >
                      {regimeLabel(ml)}
                    </strong>
                  </div>

                  <div className="py-2 min-w-0">
                    <span className="text-[10px] text-text-muted block font-medium">{regimeScoreLabel(ml)}</span>
                    <strong className="text-xs text-text-primary block mt-0.5 font-mono-num">
                      {regimeScore(ml)}
                    </strong>
                  </div>

                  <div className="py-2 min-w-0">
                    <span className="text-[10px] text-text-muted block font-medium">Điều chỉnh tỷ trọng</span>
                    <strong
                      className={`text-xs block mt-0.5 font-mono-num ${
                        ml.deltaWeight > 0
                          ? 'text-accent-emerald'
                          : ml.deltaWeight < 0
                          ? 'text-accent-rose'
                          : 'text-text-muted'
                      }`}
                    >
                      {ml.deltaWeight > 0 ? '+' : ''}
                      {(ml.deltaWeight * 100).toFixed(1)}%
                    </strong>
                  </div>
                </div>

                {ml.nativeForecast?.available && (
                  <p className="mt-2 text-[11px] text-text-secondary break-words">
                    Dữ liệu ngày {ml.nativeForecast.session}.
                  </p>
                )}
              </div>
            ))}
          </div>

          </details>

          {/* Allocation comparison */}
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-xs">
              <thead>
                <tr className="bg-surface-container-low border-b border-border-subtle text-text-secondary">
                  <th className="text-left py-3 px-4 font-bold">Tài sản</th>
                  <th className="text-center py-3 px-4 font-bold">Phân bổ dài hạn</th>
                  <th className="text-center py-3 px-4 font-bold text-accent-emerald">Mục tiêu hiện tại</th>
                  <th className="text-center py-3 px-4 font-bold">Đang nắm giữ</th>
                  <th className="text-center py-3 px-4 font-bold">Chênh lệch</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle">
                {(['STOCK', 'GOLD', 'SAVINGS', 'CASH'] as const).map((cls) => {
                  const saaVal = (plan?.saaTargets?.[cls] ?? 0) * 100;
                  const taaVal = (plan?.taaTargets?.[cls] ?? plan?.targetAllocations?.[cls] ?? 0) * 100;
                  const actualVal = (plan?.currentAllocations?.[cls] ?? 0) * 100;
                  const drift = actualVal - taaVal;

                  return (
                    <tr key={cls} className="hover:bg-surface-container-low/50 transition-colors">
                      <td className="py-3 px-4 font-bold text-text-primary">
                        {cls === 'STOCK'
                          ? 'Cổ phiếu'
                          : cls === 'GOLD'
                          ? 'Vàng SJC'
                          : cls === 'SAVINGS'
                          ? 'Tiết kiệm'
                          : 'Tiền mặt'}
                      </td>
                      <td className="text-center py-3 px-4 font-mono-num font-semibold text-text-secondary">
                        {saaVal.toFixed(1)}%
                      </td>
                      <td
                        className={`text-center py-3 px-4 font-mono-num font-bold ${
                          taaVal > saaVal
                            ? 'text-accent-emerald'
                            : taaVal < saaVal
                            ? 'text-accent-rose'
                            : 'text-text-primary'
                        }`}
                      >
                        {taaVal.toFixed(1)}%
                        {taaVal !== saaVal && (
                          <span className="text-[10px] ml-1 opacity-75">
                            · {taaVal > saaVal ? '+' : ''}{(taaVal - saaVal).toFixed(1)} điểm %
                          </span>
                        )}
                      </td>
                      <td className="text-center py-3 px-4 font-mono-num font-semibold text-text-primary">
                        {actualVal.toFixed(1)}%
                      </td>
                      <td
                        className={`text-center py-3 px-4 font-mono-num font-bold ${
                          Math.abs(drift) > 5.0 ? 'text-accent-rose' : 'text-text-muted'
                        }`}
                      >
                        {drift > 0 ? '+' : ''}
                        {drift.toFixed(1)}%
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>

      {/* 4. Execution Plan & Action Card */}
      <section className="vnx-panel finance-section p-5 sm:p-6 space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-border-subtle pb-4">
          <div>
            <h3 className="text-base font-bold text-text-primary tracking-tight">
              Kế hoạch tái cân bằng
            </h3>
            <p className="text-xs text-text-secondary">
              Các lệnh dự kiến, chưa thực hiện.
            </p>
          </div>

          {plan?.driftDetected ? (
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-amber-500/15 text-amber-500 text-xs font-bold border border-amber-500/30">
              <AlertTriangle className="w-3.5 h-3.5" />
              Cần cân bằng lại · Lệch {plan.maxDriftPercent.toFixed(1)}%
            </span>
          ) : !plan ? (
            <span className="text-xs text-text-muted">Chưa có kế hoạch để đánh giá</span>
          ) : (
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-accent-emerald-light text-accent-emerald text-xs font-bold border border-accent-emerald/30">
              <CheckCircle2 className="w-3.5 h-3.5" />
              Danh mục nằm trong vùng cân bằng tối ưu
            </span>
          )}
        </div>

        {plan?.actions && plan.actions.length > 0 ? (
          <div className="space-y-4">
            <div className="rebalance-table overflow-x-auto">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="border-b border-border-subtle text-text-muted">
                    <th className="py-2.5 px-3 font-semibold">Loại Lệnh</th>
                    <th className="py-2.5 px-3 font-semibold">Tài Sản</th>
                    <th className="py-2.5 px-3 font-semibold">Khối Lượng</th>
                    <th className="py-2.5 px-3 font-semibold">Giá Dự Tính</th>
                    <th className="py-2.5 px-3 font-semibold text-right">Tổng Giá Trị</th>
                    <th className="py-2.5 px-3 font-semibold text-right">Phí & Thuế</th>
                    <th className="py-2.5 px-3 font-semibold text-right">Dòng Tiền Ròng</th>
                    <th className="py-2.5 px-3 font-semibold">Ghi Chú</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-subtle">
                  {plan.actions.map((act, idx) => {
                    const feeAndTax = (act.estimatedFee || 0) + (act.estimatedTax || 0);
                    const netCash = act.netMoney !== undefined ? act.netMoney : act.estimatedTotalMoney;
                    return (
                      <tr key={idx} className="hover:bg-surface-container-low/50 transition-colors">
                        <td className="py-3 px-3">
                          <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                            act.actionType === 'BUY'
                              ? 'bg-accent-emerald-light text-accent-emerald border border-accent-emerald/20'
                              : act.actionType === 'SELL'
                              ? 'bg-accent-rose-light text-accent-rose border border-accent-rose/20'
                              : act.actionType === 'SETTLE_SAVINGS'
                              ? 'bg-amber-500/15 text-amber-500 border border-amber-500/20'
                              : 'bg-indigo-500/15 text-indigo-400 border border-indigo-500/20'
                          }`}>
                            {act.actionType === 'OPEN_SAVINGS' ? 'Gửi tiết kiệm' :
                             act.actionType === 'SETTLE_SAVINGS' ? 'Tất toán sổ' : act.actionType === 'BUY' ? 'Mua' : act.actionType === 'SELL' ? 'Bán' : act.actionType}
                          </span>
                        </td>
                        <td className="py-3 px-3 font-bold text-text-primary font-mono-num">
                          {act.actionType === 'SETTLE_SAVINGS' ? `Sổ #${act.ticker}` : act.ticker}
                        </td>
                        <td className="py-3 px-3 font-mono-num text-text-primary font-semibold">
                          {act.actionType === 'SETTLE_SAVINGS' || act.actionType === 'OPEN_SAVINGS'
                            ? '-'
                            : `${act.roundedQuantity.toLocaleString('vi-VN')} ${act.ticker === 'GOLD_SJC' || act.assetClass === 'GOLD' ? 'chỉ' : 'CP'}`}
                        </td>
                        <td className="py-3 px-3 font-mono-num text-text-secondary">
                          {act.assetClass === 'SAVINGS' || act.actionType === 'SETTLE_SAVINGS' ? '—' : formatVND(act.estimatedPrice)}
                        </td>
                        <td className="py-3 px-3 font-mono-num font-bold text-text-primary text-right">
                          {formatVND(act.estimatedTotalMoney)}
                        </td>
                        <td className="py-3 px-3 font-mono-num text-text-muted text-right text-[11px]">
                          {feeAndTax > 0 ? formatVND(feeAndTax) : '-'}
                        </td>
                        <td className="py-3 px-3 font-mono-num font-bold text-right text-xs">
                          <span className={act.actionType === 'SELL' || act.actionType === 'SETTLE_SAVINGS' ? 'text-accent-emerald' : act.actionType === 'BUY' ? 'text-accent-rose' : 'text-text-primary'}>
                            {act.actionType === 'SELL' || act.actionType === 'SETTLE_SAVINGS' ? '+' : act.actionType === 'BUY' ? '-' : ''}{formatVND(Math.abs(netCash))}
                          </span>
                        </td>
                        <td className="px-4 py-4 text-xs leading-5 text-text-secondary">
                          {act.note && <details><summary className="cursor-pointer whitespace-nowrap">Xem lý do</summary><p className="mt-2 min-w-48 max-w-sm">{act.note}</p></details>}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            {/* Fee & Tax Transparency Summary Bar */}
            {((plan.totalEstimatedFees || 0) > 0 || (plan.totalEstimatedTax || 0) > 0) && (
              <div className="vnx-detail grid grid-cols-1 sm:grid-cols-3 gap-3 p-3.5     text-xs">
                <div>
                  <span className="text-text-muted text-[11px] block">Phí giao dịch · 0,1%:</span>
                  <span className="font-mono-num font-bold text-text-primary">{formatVND(plan.totalEstimatedFees || 0)}</span>
                </div>
                <div>
                  <span className="text-text-muted text-[11px] block">Thuế bán chứng khoán · 0,1%:</span>
                  <span className="font-mono-num font-bold text-text-primary">{formatVND(plan.totalEstimatedTax || 0)}</span>
                </div>
                <div>
                  <span className="text-text-muted text-[11px] block">Tác Động Tiền Mặt Ròng:</span>
                  <span className={`font-mono-num font-bold ${(plan.netCashImpact || 0) >= 0 ? 'text-accent-emerald' : 'text-accent-rose'}`}>
                    {(plan.netCashImpact || 0) >= 0 ? '+' : ''}{formatVND(plan.netCashImpact || 0)}
                  </span>
                </div>
              </div>
            )}

            {/* Execute Button */}
            <div className="pt-3 border-t border-border-subtle flex flex-col sm:flex-row items-center justify-between gap-3">
              <span className="text-xs text-text-secondary">
                Tổng cộng <strong>{plan.actions.length} lệnh</strong> dự kiến. Giá trị đã gồm phí và thuế.
              </span>
              <button
                onClick={onConfirmRebalance}
                disabled={executing || !plan.planToken}
                className={`py-3 px-6 rounded-xl font-bold text-xs flex items-center justify-center gap-2  transition-all cursor-pointer ${
                  executing
                    ? 'bg-accent-emerald/50 text-white cursor-not-allowed'
                    : 'bg-accent-emerald hover:bg-emerald-600 text-white active:scale-98'
                }`}
              >
                {executing ? (
                  <>
                    <RefreshCw className="w-4 h-4 animate-spin" />
                    <span>Đang thực hiện tái cơ cấu...</span>
                  </>
                ) : (
                  <>
                    <ArrowRight className="w-4 h-4" />
                    <span>Xem và xác nhận kế hoạch mô phỏng</span>
                  </>
                )}
              </button>
            </div>
          </div>
        ) : (
          <div className="py-8 text-center space-y-2">
            <div className={`w-12 h-12 rounded-full border flex items-center justify-center mx-auto ${plan.driftDetected ? 'bg-amber-500/10 border-amber-500/30 text-amber-500' : 'bg-accent-emerald-light border-accent-emerald/30 text-accent-emerald'}`}>
              {plan.driftDetected ? <AlertTriangle className="w-6 h-6" /> : <Check className="w-6 h-6" />}
            </div>
            <h4 className="text-sm font-bold text-text-primary">{!plan ? 'Chưa có dữ liệu kế hoạch' : plan.driftDetected ? 'Danh mục còn lệch, chưa có lệnh khả thi' : 'Danh mục nằm trong ngưỡng tái cân bằng'}</h4>
            <p className="text-xs text-text-muted max-w-md mx-auto">
              {!plan ? 'Tải dữ liệu danh mục để xem kế hoạch.' : plan.driftDetected
                ? `Độ lệch lớn nhất ${plan.maxDriftPercent.toFixed(1)}%. Tiền khả dụng hoặc quy mô lô giao dịch chưa đủ để tạo lệnh.`
                : `Độ lệch lớn nhất ${plan.maxDriftPercent.toFixed(1)}%, không vượt ngưỡng 5%. Chưa cần tái cân bằng.`}
            </p>
          </div>
        )}
      </section>
      <CustomTargetsModal
        isOpen={saaOpen}
        onClose={() => setSaaOpen(false)}
        currentTargets={{ stock: saaStock / 100, gold: saaGold / 100, savings: saaSavings / 100, cash: saaCash / 100 }}
        onSuccess={async () => {
          await onRefreshData?.();
          toast.success('Đã lưu phân bổ dài hạn. Xem kế hoạch mới trước khi xác nhận giao dịch.', 'Đã lưu tỷ trọng');
        }}
      />
    </div>
  );
}
