import { NumberInput } from '../ui/NumberInput';
import { useState, useEffect, useRef } from 'react';
import { PlusCircle, ArrowUpRight, X, Coins, Search } from 'lucide-react';
import { TransactionItem, EquityInjectionPayload, DividendPayload, PortfolioValuation } from '../../types';
import {
  getTransactions,
  recordEquityInjection,
  recordDividend,
  getAvailableCashBalance,
  recordCashWithdrawal,
  getMarketPrices,
  MarketPriceItem
} from '../../services/api';
import { transactionActivity } from '../../utils/transactionActivity';
import { formatVND } from '../../utils/formatters';
import { useToast } from '../../context/ToastContext';

interface LedgerTabProps {
  onRefresh?: () => void;
  onNavigateToSavings?: () => void;
  valuation: PortfolioValuation | null;
}

type AssetCategory = 'CASH' | 'SAVINGS' | 'GOLD' | 'STOCK';
type StockOption = Pick<MarketPriceItem, 'ticker' | 'name' | 'assetClass' | 'price'>;

const ASSET_PRICE_MAP: Record<string, { name: string; price: number; type: string; unit: string }> = {
  VND: { name: 'Tiền mặt Việt Nam Đồng', price: 1, type: 'CASH', unit: '₫' },
  HPG: { name: 'Cổ phiếu Tập đoàn Hòa Phát', price: 28500, type: 'STOCK', unit: 'CP' },
  TCB: { name: 'Cổ phiếu Techcombank', price: 24200, type: 'STOCK', unit: 'CP' },
  FPT: { name: 'Cổ phiếu CTCP FPT', price: 134000, type: 'STOCK', unit: 'CP' },
  VNM: { name: 'Cổ phiếu Vinamilk', price: 68000, type: 'STOCK', unit: 'CP' },
  GOLD_SJC: { name: 'Vàng miếng SJC 999.9', price: 8950000, type: 'GOLD', unit: 'Chỉ' }
};

export function LedgerTab({ onRefresh, onNavigateToSavings, valuation }: LedgerTabProps) {
  const toast = useToast();
  const [transactions, setTransactions] = useState<TransactionItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [showModal, setShowModal] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  // Modal form state: Capital Injection
  const [assetCategory, setAssetCategory] = useState<AssetCategory>('CASH');
  const [selectedTicker, setSelectedTicker] = useState('VND');
  const [stockQuery, setStockQuery] = useState('');
  const [marketAssets, setMarketAssets] = useState<MarketPriceItem[]>([]);
  const [marketAssetsLoading, setMarketAssetsLoading] = useState(false);
  const [amount, setAmount] = useState<string>('50000000');
  const [entryPrice, setEntryPrice] = useState<number>(1);
  const [description, setDescription] = useState('');

  // Modal form state: Corporate Action / Dividend
  const [showDividendModal, setShowDividendModal] = useState(false);
  const [dividendSubmitting, setDividendSubmitting] = useState(false);
  const [dividendTicker, setDividendTicker] = useState('');
  const [dividendType, setDividendType] = useState<'CASH' | 'STOCK'>('CASH');
  const [dividendTotalCash, setDividendTotalCash] = useState('10000000'); // VND
  const [dividendStockQty, setDividendStockQty] = useState('1000'); // Shares

  const [withdrawOpen, setWithdrawOpen] = useState(false);
  const withdrawRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!withdrawOpen) return;
    const previous = document.activeElement as HTMLElement | null;
    const overflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => { document.body.style.overflow = overflow; previous?.focus(); };
  }, [withdrawOpen]);

  const [withdrawAmount, setWithdrawAmount] = useState('');
  const [withdrawNote, setWithdrawNote] = useState('');
  const [withdrawError, setWithdrawError] = useState('');
  const [withdrawing, setWithdrawing] = useState(false);
  const [cashBalance, setCashBalance] = useState<number | null>(null);
  const [filter, setFilter] = useState('all');
  const [page, setPage] = useState(1);
  const activities = transactions.flatMap(transactionActivity).filter(row => filter === 'all' || row.category === filter);
  const pages = Math.max(1, Math.ceil(activities.length / 15));
  const currentPage = Math.min(page, pages);
  const visibleActivities = activities.slice((currentPage - 1) * 15, currentPage * 15);
  const dividendEligibleHoldings = (valuation?.holdings ?? []).filter(
    (holding) => holding.assetClass.toUpperCase() === 'STOCK' && holding.quantity > 0
  );
  const selectedDividendHolding = dividendEligibleHoldings.find(
    (holding) => holding.ticker === dividendTicker
  );
  const fallbackStockOptions: StockOption[] = Object.entries(ASSET_PRICE_MAP)
    .filter(([, asset]) => asset.type === 'STOCK')
    .map(([ticker, asset]) => ({
      ticker,
      name: asset.name.replace(/^Cổ phiếu\s*/i, ''),
      assetClass: 'STOCK',
      price: asset.price
    }));
  const stockOptionMap = new Map<string, StockOption>();
  [...fallbackStockOptions, ...marketAssets.filter((asset) => asset.assetClass.toUpperCase() === 'STOCK')]
    .forEach((asset) => stockOptionMap.set(asset.ticker.toUpperCase(), asset));
  const stockOptions = Array.from(stockOptionMap.values()).sort((a, b) => a.ticker.localeCompare(b.ticker));
  const normalizedStockQuery = stockQuery.trim().toUpperCase();
  const filteredStockOptions = stockOptions.filter((asset) =>
    !normalizedStockQuery ||
    asset.ticker.includes(normalizedStockQuery) ||
    asset.name.toLocaleUpperCase('vi-VN').includes(normalizedStockQuery)
  ).slice(0, 6);

  const loadMarketAssets = async () => {
    if (marketAssets.length || marketAssetsLoading) return;
    setMarketAssetsLoading(true);
    try { setMarketAssets(await getMarketPrices()); }
    finally { setMarketAssetsLoading(false); }
  };

  const openAssetModal = () => {
    setShowModal(true);
    void loadMarketAssets();
  };

  const selectStock = (asset: Pick<MarketPriceItem, 'ticker' | 'price'>) => {
    setSelectedTicker(asset.ticker.toUpperCase());
    setStockQuery(asset.ticker.toUpperCase());
    if (asset.price > 0) setEntryPrice(asset.price);
  };

  const handleStockSearchChange = (value: string) => {
    const normalized = value.toUpperCase();
    const ticker = normalized.trim();
    const exactMatch = stockOptions.find((asset) => asset.ticker === ticker);
    setStockQuery(normalized);
    setSelectedTicker(ticker);
    if (exactMatch?.price && exactMatch.price > 0) setEntryPrice(exactMatch.price);
  };

  const handleAssetCategoryChange = (category: AssetCategory) => {
    setAssetCategory(category);
    if (category === 'CASH') {
      setSelectedTicker('VND');
      setAmount('50000000');
      setEntryPrice(1);
    } else if (category === 'GOLD') {
      setSelectedTicker('GOLD_SJC');
      setAmount('5');
      setEntryPrice(ASSET_PRICE_MAP.GOLD_SJC.price);
    } else if (category === 'STOCK') {
      const firstStock = stockOptions[0];
      setSelectedTicker(firstStock?.ticker ?? 'HPG');
      setStockQuery(firstStock?.ticker ?? 'HPG');
      setAmount('1000');
      setEntryPrice(firstStock?.price ?? ASSET_PRICE_MAP.HPG.price);
      void loadMarketAssets();
    }
  };

  const openDividendModal = () => {
    if (!dividendEligibleHoldings.length) return;
    if (!selectedDividendHolding) setDividendTicker(dividendEligibleHoldings[0].ticker);
    setShowDividendModal(true);
  };
  const loadBalance = async () => {
    try { setCashBalance(await getAvailableCashBalance()); }
    catch { setCashBalance(null); }
  };
  const handleWithdraw = async (event: React.FormEvent) => {
    event.preventDefault();
    const value = Number(withdrawAmount);
    if (!Number.isSafeInteger(value) || value <= 0 || cashBalance == null || value > cashBalance) {
      setWithdrawError('Nhập số tiền nguyên dương trong số dư khả dụng.');
      return;
    }
    setWithdrawing(true); setWithdrawError('');
    try {
      await recordCashWithdrawal({ amount: value, description: withdrawNote.trim() || undefined });
      setWithdrawOpen(false); setWithdrawAmount(''); setWithdrawNote('');
      await Promise.all([fetchTransactions(), loadBalance()]);
      onRefresh?.();
      toast.success('Đã ghi nhận tiền rút khỏi danh mục.', 'Rút tiền');
    } catch (error) {
      setWithdrawError(error instanceof Error ? error.message : 'Không thể rút tiền. Vui lòng thử lại.');
    } finally { setWithdrawing(false); }
  };

  const fetchTransactions = async () => {
    setLoading(true);
    setLoadError('');
    try {
      const data = await getTransactions();
      setTransactions(data);
    } catch (e) {
      setLoadError('Không tải được lịch sử. Vui lòng thử lại.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchTransactions();
    loadBalance();
  }, []);

  const handleTickerChange = (ticker: string) => {
    setSelectedTicker(ticker);
    const info = ASSET_PRICE_MAP[ticker];
    if (info) {
      setEntryPrice(info.price);
      if (ticker === 'VND') setAmount('50000000');
      else if (info.type === 'STOCK') setAmount('1000');
      else if (info.type === 'GOLD') setAmount('5');
    }
  };

  const handleFormSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (assetCategory === 'SAVINGS') {
      setShowModal(false);
      onNavigateToSavings?.();
      return;
    }
    const numAmount = parseFloat(amount);
    if (isNaN(numAmount) || numAmount <= 0) {
      toast.warning("Vui lòng nhập số lượng tài sản hợp lệ (> 0)", "Dữ liệu không hợp lệ");
      return;
    }

    setSubmitting(true);
    try {
      if (assetCategory === 'STOCK') {
        const cleanTicker = selectedTicker.trim().toUpperCase();
        if (!/^[A-Z0-9]{2,10}$/.test(cleanTicker)) {
          throw new Error('Nhập mã chứng khoán hợp lệ, ví dụ HPG hoặc FPT.');
        }
        if (!stockOptions.some((asset) => asset.ticker === cleanTicker)) {
          throw new Error(`Mã ${cleanTicker} chưa được hệ thống hỗ trợ. Chọn mã đã có trong danh sách.`);
        }
      }
      const payload: EquityInjectionPayload = {
        ticker: selectedTicker.trim().toUpperCase(),
        amount: numAmount,
        entryPrice: entryPrice > 0 ? entryPrice : undefined,
        description: description.trim() || `Khai báo nạp tài sản: ${selectedTicker}`
      };
      await recordEquityInjection(payload);
      setShowModal(false);
      setDescription('');
      await Promise.all([fetchTransactions(), loadBalance()]);
      onRefresh?.();
      toast.success(
        "Đã thêm tài sản vào danh mục.",
        "Ghi sổ thành công"
      );
    } catch (err: any) {
      toast.error("Lỗi khai báo tài sản: " + (err.message || err), "Thất bại");
    } finally {
      setSubmitting(false);
    }
  };

  const handleDividendSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedDividendHolding) {
      toast.warning('Chỉ có thể ghi nhận cổ tức cho cổ phiếu đang nắm giữ.', 'Không có cổ phiếu phù hợp');
      return;
    }
    setDividendSubmitting(true);
    try {
      const val = dividendType === 'CASH' ? parseFloat(dividendTotalCash) : parseFloat(dividendStockQty);
      if (isNaN(val) || val <= 0 || (dividendType === 'STOCK' && !Number.isInteger(val))) {
        toast.warning("Vui lòng nhập giá trị hợp lệ (> 0)", "Dữ liệu không hợp lệ");
        return;
      }
      const payload: DividendPayload = {
        ticker: dividendTicker,
        dividendType: dividendType,
        totalAmount: val,
        taxPercent: dividendType === 'CASH' ? 5.0 : 0.0,
        notes: `Ghi nhận cổ tức ${dividendType === 'CASH' ? 'tiền mặt' : 'cổ phiếu'} mã ${dividendTicker}`
      };
      await recordDividend(payload);
      setShowDividendModal(false);
      await Promise.all([fetchTransactions(), loadBalance()]);
      onRefresh?.();
      toast.success(
        dividendType === 'CASH'
          ? `Ghi nhận cổ tức tiền mặt ${dividendTicker} thành công! Đã khấu trừ 5% thuế TNCN và hạch toán vào ví.`
          : `Ghi nhận cổ phiếu thưởng ${dividendTicker} thành công! Số lượng cổ phiếu đã tăng và giá vốn bình quân (WAC) đã được pha loãng.`,
        "Ghi sổ Cổ tức thành công"
      );
    } catch (err: any) {
      toast.error("Lỗi ghi nhận cổ tức: " + (err.message || err), "Thất bại");
    } finally {
      setDividendSubmitting(false);
    }
  };

  const totalCalculatedVnd = (parseFloat(amount) || 0) * (entryPrice || 1);

  return (
    <div className="space-y-6">
      {/* Header and Controls */}
      <div className="page-actions flex flex-wrap items-center justify-end gap-3">

        <div className="flex flex-wrap items-center gap-2.5">
          <button type="button" onClick={() => { setWithdrawError(''); setWithdrawOpen(true); void loadBalance(); }}
            className="inline-flex items-center gap-1.5 rounded-md border border-border-subtle px-3 py-2 text-xs font-medium text-text-primary hover:bg-surface-container">
            <ArrowUpRight className="h-4 w-4" />Rút tiền
          </button>

          <button
            onClick={openDividendModal}
            disabled={!dividendEligibleHoldings.length}
            className="flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-surface-container hover:bg-surface-container-high border border-border-subtle text-text-primary text-xs font-semibold transition-colors cursor-pointer disabled:cursor-not-allowed disabled:opacity-45"
            title={dividendEligibleHoldings.length ? 'Ghi nhận cổ tức cho cổ phiếu đang nắm giữ' : 'Danh mục chưa có cổ phiếu để ghi nhận cổ tức'}
          >
            <Coins className="w-4 h-4 text-amber-500" />
            <span>Ghi nhận cổ tức</span>
          </button>

          <button
            onClick={openAssetModal}
            className="flex items-center gap-2 px-4 py-2 rounded-lg bg-accent-emerald text-white hover:bg-accent-emerald/90 transition-all text-xs font-bold  cursor-pointer"
          >
            <PlusCircle className="w-4 h-4" />
            <span>Nạp tiền / Thêm tài sản</span>
          </button>
        </div>
      </div>

      <section className="bg-surface-container-lowest p-4 sm:p-6" aria-label="Lịch sử giao dịch">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-text-primary">Lịch sử giao dịch</h3>
          <span className="text-xs text-text-secondary">{activities.length} hoạt động</span>
        </div>
        <div className="my-4 flex flex-wrap gap-1" aria-label="Lọc giao dịch">
          {[['all', 'Tất cả'], ['trade', 'Mua / Bán'], ['cash', 'Nạp / Rút'], ['savings', 'Tiết kiệm'], ['dividend', 'Cổ tức'], ['other', 'Khác']].map(([key, label]) =>
            <button key={key} type="button" aria-pressed={filter === key} onClick={() => { setFilter(key); setPage(1); }}
              className={`rounded-md px-3 py-2 text-xs ${filter === key ? 'bg-accent-emerald-light font-semibold text-accent-emerald' : 'text-text-secondary hover:bg-surface-container'}`}>{label}</button>)}
        </div>
        {loading ? <p role="status" className="py-8 text-center text-sm text-text-secondary">Đang tải lịch sử…</p>
          : loadError ? <p role="alert" className="py-6 text-sm text-accent-rose">{loadError} <button onClick={fetchTransactions} className="underline">Thử lại</button></p>
          : !visibleActivities.length ? <p className="py-8 text-center text-sm text-text-secondary">Chưa có giao dịch trong mục này.</p>
          : <>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[560px] text-left text-sm">
                <thead className="border-b border-border-subtle text-xs text-text-secondary"><tr>
                  <th className="py-3 pr-4 font-normal">Thời gian</th><th className="py-3 pr-4 font-normal">Giao dịch</th>
                  <th className="py-3 pr-4 font-normal">Nội dung</th><th className="py-3 text-right font-normal">Số tiền / Giá trị</th>
                </tr></thead>
                <tbody className="divide-y divide-border-subtle">{visibleActivities.map(row => <tr key={row.id} className="align-top">
                  <td className="py-3 pr-4 text-xs tabular-nums text-text-secondary whitespace-nowrap">
                    <span className="block">{new Date(row.date).toLocaleDateString('vi-VN')}</span>
                    <span>{new Date(row.date).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })}</span>
                  </td>
                  <td className="py-3 pr-4 font-medium text-text-primary">{row.action}
                    {row.status !== 'POSTED' && <span className="mt-1 block text-xs text-text-secondary">{row.status === 'PENDING' ? 'Đang xử lý' : row.status === 'FAILED' ? 'Không thành công' : 'Chưa hoàn tất'}</span>}
                  </td>
                  <td className="max-w-sm py-3 pr-4 text-text-secondary">{row.detail}</td>
                  <td className="py-3 text-right tabular-nums text-text-primary whitespace-nowrap">{row.value == null ? '—' : formatVND(row.value)}</td>
                </tr>)}</tbody>
              </table>
            </div>
            {pages > 1 && <div className="mt-4 flex items-center justify-end gap-3 text-xs text-text-secondary">
              <button type="button" disabled={currentPage === 1} onClick={() => setPage(currentPage - 1)} className="rounded px-2 py-2 hover:bg-surface-container disabled:opacity-40">Trước</button>
              <span>Trang {currentPage} / {pages}</span>
              <button type="button" disabled={currentPage === pages} onClick={() => setPage(currentPage + 1)} className="rounded px-2 py-2 hover:bg-surface-container disabled:opacity-40">Sau</button>
            </div>}
          </>}
      </section>

      {withdrawOpen && <div className="!m-0 fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4" onKeyDown={event => { if (event.key === 'Escape' && !withdrawing) setWithdrawOpen(false); }}>
        <div ref={withdrawRef} role="dialog" aria-modal="true" aria-labelledby="withdraw-title"
          onKeyDown={event => {
            if (event.key !== 'Tab') return;
            const controls = withdrawRef.current?.querySelectorAll<HTMLElement>('button:not(:disabled), input:not(:disabled)');
            if (!controls?.length) return;
            if (event.shiftKey && document.activeElement === controls[0]) { event.preventDefault(); controls[controls.length - 1].focus(); }
            else if (!event.shiftKey && document.activeElement === controls[controls.length - 1]) { event.preventDefault(); controls[0].focus(); }
          }} className="w-full max-w-md rounded-xl bg-surface-container-lowest p-5 sm:p-6 shadow-xl">
          <div className="flex items-center justify-between gap-4"><h3 id="withdraw-title" className="text-lg font-semibold text-text-primary">Rút tiền</h3>
            <button type="button" aria-label="Đóng" disabled={withdrawing} onClick={() => setWithdrawOpen(false)} className="rounded-md p-2 text-text-secondary hover:bg-surface-container"><X className="h-4 w-4" /></button>
          </div>
          <p className="mt-2 text-sm text-text-secondary">Ghi nhận tiền rút khỏi danh mục. Ứng dụng không thực hiện chuyển khoản ngân hàng.</p>
          <p className="mt-4 text-sm text-text-secondary">Tiền mặt khả dụng: <strong className="text-text-primary">{cashBalance == null ? 'Đang tải hoặc chưa tải được số dư' : formatVND(cashBalance)}</strong></p>
          {cashBalance == null && <button type="button" onClick={loadBalance} className="mt-1 text-xs text-accent-emerald underline">Tải lại số dư</button>}
          <form onSubmit={handleWithdraw} className="mt-4 space-y-4">
            <div><label htmlFor="withdraw-amount" className="mb-1 block text-sm text-text-primary">Số tiền rút (₫)</label>
              <NumberInput autoFocus id="withdraw-amount"  min="1" step="1" max={cashBalance ?? 0} required disabled={withdrawing} value={withdrawAmount} onValueChange={raw => setWithdrawAmount(raw)}
                className="w-full rounded-md border border-border-subtle bg-surface px-3 py-2 text-text-primary" />
            </div>
            <div><label htmlFor="withdraw-note" className="mb-1 block text-sm text-text-primary">Ghi chú (tùy chọn)</label>
              <input id="withdraw-note" maxLength={255} disabled={withdrawing} value={withdrawNote} onChange={event => setWithdrawNote(event.target.value)}
                className="w-full rounded-md border border-border-subtle bg-surface px-3 py-2 text-text-primary" />
            </div>
            {withdrawError && <p role="alert" className="text-sm text-accent-rose">{withdrawError}</p>}
            <div className="flex justify-end gap-2 border-t border-border-subtle pt-4">
              <button type="button" disabled={withdrawing} onClick={() => setWithdrawOpen(false)} className="rounded-md px-4 py-2 text-sm text-text-secondary hover:bg-surface-container">Hủy</button>
              <button type="submit" disabled={withdrawing || cashBalance == null || Number(withdrawAmount) <= 0 || Number(withdrawAmount) > cashBalance}
                className="rounded-md bg-accent-emerald px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{withdrawing ? 'Đang ghi nhận…' : 'Xác nhận rút tiền'}</button>
            </div>
          </form>
        </div>
      </div>}

      {/* Modal: Nạp tiền / Thêm tài sản */}
      {showModal && (
        <div className="!m-0 fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-3 sm:p-4" onKeyDown={(event) => { if (event.key === 'Escape' && !submitting) setShowModal(false); }}>
          <div role="dialog" aria-modal="true" aria-labelledby="asset-modal-title" className="flex max-h-[90dvh] w-full max-w-lg flex-col overflow-hidden rounded-xl border border-border-subtle bg-surface-container-lowest shadow-xl">
            <div className="flex shrink-0 items-start justify-between gap-4 px-4 pb-4 pt-5 sm:px-6">
              <div>
                <h3 id="asset-modal-title" className="text-base font-semibold text-text-primary">Thêm tài sản</h3>
                <p className="mt-1 text-xs text-text-secondary">Chọn nhóm tài sản trước, sau đó nhập thông tin sở hữu.</p>
              </div>
              <button
                type="button"
                aria-label="Đóng"
                disabled={submitting}
                onClick={() => setShowModal(false)}
                className="rounded-md p-2 text-text-muted hover:bg-surface-container hover:text-text-primary disabled:opacity-50"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div role="tablist" aria-label="Nhóm tài sản" className="grid shrink-0 grid-cols-2 gap-1 border-y border-border-subtle bg-surface-container-low px-4 py-2 sm:grid-cols-4 sm:px-6">
              {([
                ['CASH', 'Tiền mặt'],
                ['SAVINGS', 'Tiết kiệm'],
                ['GOLD', 'Vàng'],
                ['STOCK', 'Chứng khoán']
              ] as [AssetCategory, string][]).map(([category, label]) => (
                <button
                  key={category}
                  type="button"
                  role="tab"
                  aria-selected={assetCategory === category}
                  aria-controls="asset-category-panel"
                  disabled={submitting}
                  onClick={() => handleAssetCategoryChange(category)}
                  className={`min-h-11 rounded-md px-3 py-2 text-xs font-medium transition-colors ${assetCategory === category ? 'bg-surface-container-lowest text-accent-emerald shadow-sm' : 'text-text-secondary hover:bg-surface-container hover:text-text-primary'}`}
                >
                  {label}
                </button>
              ))}
            </div>

            <form onSubmit={handleFormSubmit} className="flex min-h-0 flex-1 flex-col text-sm">
              <div id="asset-category-panel" role="tabpanel" className="min-h-0 flex-1 space-y-5 overflow-y-auto px-4 py-5 sm:px-6">
              {assetCategory === 'CASH' && (
                <div className="space-y-1.5">
                  <label htmlFor="asset-cash-amount" className="block font-medium text-text-primary">Số tiền nạp vào ví</label>
                  <NumberInput id="asset-cash-amount" autoFocus  min="1" step="1" value={amount} onValueChange={(raw) => setAmount(raw)} required disabled={submitting}
                    className="w-full rounded-xl border border-border-subtle bg-surface-container-low px-4 py-4 text-right text-2xl font-semibold tabular-nums text-text-primary focus:border-accent-emerald focus:outline-hidden" />
                  <p className="text-xs text-text-muted">Khoản tiền sẽ được ghi nhận vào số dư VND khả dụng.</p>
                </div>
              )}

              {assetCategory === 'SAVINGS' && (
                <div className="space-y-3">
                  <div>
                    <h4 className="font-medium text-text-primary">Mở sổ từ số dư VND</h4>
                    <p className="mt-1 text-xs leading-5 text-text-secondary">Sổ tiết kiệm cần ngân hàng, kỳ hạn, lãi suất và tùy chọn tái tục nên được quản lý trong khu vực riêng.</p>
                  </div>
                  <div className="rounded-lg bg-surface-container-low p-4 text-xs leading-5 text-text-secondary">
                    Tiền gửi sẽ được trừ từ số dư VND hiện có. Bạn có thể so sánh lãi suất và theo dõi ngày đáo hạn tại mục Sổ tiết kiệm.
                  </div>
                </div>
              )}

              {assetCategory === 'GOLD' && (
                <div className="space-y-4">
                  <div className="space-y-1.5">
                    <label htmlFor="asset-gold-type" className="block font-medium text-text-primary">Loại vàng</label>
                    <select id="asset-gold-type" value={selectedTicker} onChange={(e) => handleTickerChange(e.target.value)} disabled={submitting}
                      className="w-full rounded-md border border-border-subtle bg-surface px-3 py-2.5 text-text-primary focus:border-accent-emerald focus:outline-hidden">
                      <option value="GOLD_SJC">Vàng miếng SJC 999.9</option>
                    </select>
                  </div>
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div className="space-y-1.5"><label htmlFor="asset-gold-amount" className="block font-medium text-text-primary">Số lượng (chỉ)</label>
                      <NumberInput decimalScale={4} id="asset-gold-amount"  min="0.1" step="0.1" value={amount} onValueChange={(raw) => setAmount(raw)} required disabled={submitting}
                        className="w-full rounded-xl border border-border-subtle bg-surface-container-low px-4 py-4 text-right text-2xl font-semibold tabular-nums text-text-primary focus:border-accent-emerald focus:outline-hidden" /></div>
                    <div className="space-y-1.5"><label htmlFor="asset-gold-price" className="block font-medium text-text-primary">Giá vốn mỗi chỉ</label>
                      <NumberInput id="asset-gold-price"  min="1" step="1" value={entryPrice} onValueChange={(raw) => setEntryPrice(Number(raw))} required disabled={submitting}
                        className="w-full rounded-xl border border-border-subtle bg-surface-container-low px-4 py-4 text-right text-2xl font-semibold tabular-nums text-text-primary focus:border-accent-emerald focus:outline-hidden" /></div>
                  </div>
                </div>
              )}

              {assetCategory === 'STOCK' && (
                <div className="space-y-4">
                  <div className="space-y-1.5">
                    <label htmlFor="asset-stock-search" className="block font-medium text-text-primary">Tìm mã chứng khoán</label>
                    <div className="relative">
                      <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-text-muted" />
                      <input id="asset-stock-search" autoFocus value={stockQuery} disabled={submitting}
                        onChange={(e) => handleStockSearchChange(e.target.value)}
                        placeholder="Nhập mã hoặc tên công ty" autoComplete="off"
                        className="w-full rounded-md border border-border-subtle bg-surface py-2.5 pl-9 pr-3 uppercase text-text-primary focus:border-accent-emerald focus:outline-hidden" />
                    </div>
                    <div className="max-h-44 overflow-y-auto rounded-md border border-border-subtle" aria-live="polite">
                      {marketAssetsLoading ? <p className="px-3 py-4 text-xs text-text-muted">Đang tải danh sách mã…</p>
                        : filteredStockOptions.length ? filteredStockOptions.map((asset) => (
                          <button key={asset.ticker} type="button" disabled={submitting} onClick={() => selectStock(asset)}
                            className={`flex w-full items-center justify-between gap-3 border-b border-border-subtle px-3 py-2.5 text-left last:border-b-0 hover:bg-surface-container ${selectedTicker === asset.ticker ? 'bg-accent-emerald-light' : ''}`}>
                            <span className="min-w-0"><strong className="block text-xs text-text-primary">{asset.ticker}</strong><span className="block truncate text-xs text-text-muted">{asset.name}</span></span>
                            <span className="shrink-0 font-mono-num text-xs text-text-secondary">{asset.price > 0 ? formatVND(asset.price) : 'Chưa có giá'}</span>
                          </button>
                        )) : <p className="px-3 py-4 text-xs leading-5 text-text-muted">Không có trong danh sách theo dõi. Bạn vẫn có thể nhập mã hợp lệ và hệ thống sẽ kiểm tra khi ghi nhận.</p>}
                    </div>
                  </div>
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div className="space-y-1.5"><label htmlFor="asset-stock-amount" className="block font-medium text-text-primary">Số lượng cổ phiếu</label>
                      <NumberInput id="asset-stock-amount"  min="1" step="1" value={amount} onValueChange={(raw) => setAmount(raw)} required disabled={submitting}
                        className="w-full rounded-xl border border-border-subtle bg-surface-container-low px-4 py-4 text-right text-2xl font-semibold tabular-nums text-text-primary focus:border-accent-emerald focus:outline-hidden" /></div>
                    <div className="space-y-1.5"><label htmlFor="asset-stock-price" className="block font-medium text-text-primary">Giá vốn mỗi cổ phiếu</label>
                      <NumberInput id="asset-stock-price"  min="1" step="1" value={entryPrice} onValueChange={(raw) => setEntryPrice(Number(raw))} required disabled={submitting}
                        className="w-full rounded-xl border border-border-subtle bg-surface-container-low px-4 py-4 text-right text-2xl font-semibold tabular-nums text-text-primary focus:border-accent-emerald focus:outline-hidden" /></div>
                  </div>
                </div>
              )}

              {assetCategory !== 'SAVINGS' && (
                <>
                  <div className="flex flex-wrap items-baseline justify-between gap-2 rounded-lg bg-surface-container-low px-3 py-3">
                    <span className="text-xs text-text-secondary">Tổng giá trị ghi nhận</span>
                    <span className="font-mono-num text-base font-semibold text-accent-emerald">{formatVND(totalCalculatedVnd)}</span>
                  </div>
                  <div className="space-y-1.5">
                    <label htmlFor="asset-description" className="block font-medium text-text-primary">Ghi chú <span className="font-normal text-text-muted">(không bắt buộc)</span></label>
                    <input id="asset-description" type="text" value={description} onChange={(e) => setDescription(e.target.value)} disabled={submitting}
                      placeholder="Ví dụ: Tài sản đầu kỳ" className="w-full rounded-md border border-border-subtle bg-surface px-3 py-2.5 text-text-primary focus:border-accent-emerald focus:outline-hidden" />
                  </div>
                </>
              )}
              </div>
              <div className="flex shrink-0 flex-col-reverse gap-2 border-t border-border-subtle px-4 py-4 sm:flex-row sm:justify-end sm:px-6">
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => setShowModal(false)}
                  className="min-h-10 rounded-md px-4 py-2 text-sm font-medium text-text-secondary hover:bg-surface-container disabled:opacity-50"
                >
                  Hủy
                </button>
                <button
                  type={assetCategory === 'SAVINGS' ? 'button' : 'submit'}
                  onClick={assetCategory === 'SAVINGS' ? () => { setShowModal(false); onNavigateToSavings?.(); } : undefined}
                  disabled={submitting}
                  className="min-h-10 rounded-md bg-accent-emerald px-4 py-2 text-sm font-semibold text-white hover:bg-accent-emerald/90 disabled:opacity-50"
                >
                  {submitting ? 'Đang ghi nhận…' : assetCategory === 'CASH' ? 'Ghi nhận tiền mặt' : assetCategory === 'SAVINGS' ? 'Đi tới Sổ tiết kiệm' : assetCategory === 'GOLD' ? 'Ghi nhận vàng' : 'Ghi nhận cổ phiếu'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Corporate Action / Dividend Modal */}
      {showDividendModal && (
        <div className="!m-0 fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4" onKeyDown={(event) => { if (event.key === 'Escape' && !dividendSubmitting) setShowDividendModal(false); }}>
          <div role="dialog" aria-modal="true" aria-labelledby="dividend-title" className="flex max-h-[90vh] w-full max-w-lg flex-col overflow-hidden rounded-2xl border border-border-subtle bg-surface-container-lowest shadow-xl">
            <div className="flex shrink-0 items-start justify-between gap-4 border-b border-border-subtle px-5 py-4">
              <div>
                <div className="mb-3 inline-flex rounded-xl bg-accent-emerald-light p-2.5 text-accent-emerald"><Coins className="h-5 w-5" /></div>
                <h3 id="dividend-title" className="text-xl font-semibold text-text-primary">Ghi nhận cổ tức</h3>
                <p className="mt-1 text-xs text-text-secondary">Cập nhật khoản cổ tức đã nhận vào danh mục.</p>
              </div>
              <button
                type="button"
                aria-label="Đóng"
                disabled={dividendSubmitting}
                onClick={() => setShowDividendModal(false)}
                className="rounded-md p-1.5 text-text-muted hover:bg-surface-container hover:text-text-primary disabled:opacity-50"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleDividendSubmit} className="space-y-6 overflow-y-auto p-6 text-sm">
              <div className="space-y-1.5">
                <label htmlFor="dividend-ticker" className="block font-medium text-text-primary">Cổ phiếu trong danh mục</label>
                <select
                  id="dividend-ticker"
                  value={dividendTicker}
                  onChange={(event) => setDividendTicker(event.target.value)}
                  disabled={dividendSubmitting}
                  className="w-full rounded-md border border-border-subtle bg-surface px-3 py-2.5 text-text-primary focus:border-accent-emerald focus:outline-hidden"
                >
                  {dividendEligibleHoldings.map((holding) => (
                    <option key={holding.accountCode} value={holding.ticker}>
                      {holding.ticker} — {holding.assetName} ({new Intl.NumberFormat('vi-VN').format(holding.quantity)} CP)
                    </option>
                  ))}
                </select>
                <p className="text-xs text-text-muted">Chỉ hiển thị các mã đang có số dư lớn hơn 0.</p>
              </div>

              <fieldset className="space-y-2">
                <legend className="font-medium text-text-primary">Hình thức nhận</legend>
                <div className="grid grid-cols-2 rounded-lg bg-surface-container p-1">
                  <button
                    type="button"
                    onClick={() => setDividendType('CASH')}
                    disabled={dividendSubmitting}
                    className={`rounded-md px-3 py-2 text-left transition-colors ${
                      dividendType === 'CASH'
                        ? 'bg-surface-container-lowest text-text-primary shadow-sm'
                        : 'text-text-secondary hover:text-text-primary'
                    }`}
                  >
                    <span className="block text-sm font-medium">Tiền mặt</span>
                    <span className="mt-0.5 block text-xs text-text-muted">Thuế TNCN 5%</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => setDividendType('STOCK')}
                    disabled={dividendSubmitting}
                    className={`rounded-md px-3 py-2 text-left transition-colors ${
                      dividendType === 'STOCK'
                        ? 'bg-surface-container-lowest text-text-primary shadow-sm'
                        : 'text-text-secondary hover:text-text-primary'
                    }`}
                  >
                    <span className="block text-sm font-medium">Cổ phiếu</span>
                    <span className="mt-0.5 block text-xs text-text-muted">Tăng số lượng sở hữu</span>
                  </button>
                </div>
              </fieldset>

              {dividendType === 'CASH' ? (
                <div className="space-y-3">
                  <div className="space-y-1.5">
                    <label htmlFor="dividend-cash" className="block font-medium text-text-primary">Số tiền trước thuế</label>
                    <NumberInput
                      id="dividend-cash"

                      min="1000"
                      step="1000"
                      value={dividendTotalCash}
                      onValueChange={(raw) => setDividendTotalCash(raw)}
                      disabled={dividendSubmitting}
                      className="w-full rounded-xl border border-border-subtle bg-surface-container-low px-4 py-4 text-right text-2xl font-semibold tabular-nums text-text-primary focus:border-accent-emerald focus:outline-hidden"
                      placeholder="10.000.000"
                      required
                    />
                  </div>

                  <div className="space-y-3 rounded-xl border border-accent-emerald/20 bg-accent-emerald-light p-4 text-sm">
                    <div className="flex justify-between text-text-secondary"><span>Thuế khấu trừ (5%)</span><span className="font-mono-num">−{formatVND((parseFloat(dividendTotalCash) || 0) * 0.05)}</span></div>
                    <div className="flex justify-between border-t border-border-subtle pt-2 font-semibold text-text-primary"><span>Thực nhận vào ví</span><span className="font-mono-num text-accent-emerald">{formatVND((parseFloat(dividendTotalCash) || 0) * 0.95)}</span></div>
                  </div>
                </div>
              ) : (
                <div className="space-y-1.5">
                    <label htmlFor="dividend-stock" className="block font-medium text-text-primary">Số cổ phiếu nhận thêm</label>
                    <NumberInput
                      id="dividend-stock"

                      min="1"
                      step="1"
                      value={dividendStockQty}
                      onValueChange={(raw) => setDividendStockQty(raw)}
                      disabled={dividendSubmitting}
                      className="w-full rounded-xl border border-border-subtle bg-surface-container-low px-4 py-4 text-right text-2xl font-semibold tabular-nums text-text-primary focus:border-accent-emerald focus:outline-hidden"
                      placeholder="1.000"
                      required
                    />
                    <p className="text-xs leading-5 text-text-muted">Số lượng sở hữu sẽ tăng, còn tổng giá vốn giữ nguyên; giá vốn bình quân được tính lại tự động.</p>
                </div>
              )}

              <div className="flex items-center justify-end gap-2 border-t border-border-subtle pt-4">
                <button
                  type="button"
                  disabled={dividendSubmitting}
                  onClick={() => setShowDividendModal(false)}
                  className="rounded-md px-4 py-2 text-sm text-text-secondary hover:bg-surface-container disabled:opacity-50"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  disabled={dividendSubmitting || !selectedDividendHolding}
                  className="rounded-md bg-accent-emerald px-4 py-2 text-sm font-semibold text-white hover:bg-accent-emerald/90 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {dividendSubmitting ? 'Đang lưu…' : 'Ghi nhận cổ tức'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
