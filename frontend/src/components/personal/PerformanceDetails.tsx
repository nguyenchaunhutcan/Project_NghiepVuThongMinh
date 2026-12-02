import { TrendingUp, TrendingDown, ArrowDownRight } from 'lucide-react';
import { periodPerformance } from '../../utils/periodPerformance';

const percentage = (value: number | null) => value != null && Number.isFinite(value)
  ? `${(value * 100).toLocaleString('vi-VN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}%` : 'Chưa có';

export function PerformanceDetails({ points }: { points: ReadonlyArray<{ date: string; navReturn: number }> }) {
  const metrics = periodPerformance(points);
  return <section className="investment-results mt-5 border-t border-border-subtle pt-4" aria-labelledby="investment-results-title">
    <h3 id="investment-results-title" className="text-sm font-semibold text-text-primary">Kết quả đầu tư</h3>
    {metrics ? <dl className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3 sm:gap-0">{[
      {label:'Tăng trưởng danh mục', value:metrics.totalReturn, description:'Mức tăng trong kỳ đang xem, đã điều chỉnh tiền nạp và rút.', icon:metrics.totalReturn < 0 ? TrendingDown : TrendingUp},
      {label:'Tăng trưởng bình quân năm', value:metrics.annualReturn, description:'Chỉ quy đổi năm khi kỳ đang xem có ít nhất 365 ngày dữ liệu; không phải dự báo.', icon:metrics.annualReturn != null && metrics.annualReturn < 0 ? TrendingDown : TrendingUp},
      {label:'Mức sụt giảm lớn nhất', value:metrics.maxDrawdown, description:'Mức giảm lớn nhất từ một đỉnh trước đó trong kỳ đang xem.', icon:ArrowDownRight},
    ].map(({label,value,description,icon:Icon},index) => <div key={label} className="result-metric min-w-0" title={description}>
      <dt className="text-xs leading-relaxed text-text-secondary">{label}</dt>
      <dd className={`mt-2 flex items-center gap-2 ${value == null ? 'text-sm' : 'text-2xl'} font-semibold tabular-nums ${index === 2 || value == null || value === 0 ? 'text-text-primary' : value < 0 ? 'text-accent-rose' : 'text-accent-emerald'}`}><Icon size={18} strokeWidth={1.75} aria-hidden="true"/>{index === 1 && value == null ? 'Chưa đủ 1 năm dữ liệu' : percentage(value)}</dd>
    </div>)}</dl> : <p className="mt-3 text-sm text-text-secondary">Chưa đủ dữ liệu trong kỳ đã chọn.</p>}
  </section>;
}
