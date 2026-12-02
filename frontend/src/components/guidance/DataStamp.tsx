import { formatSessionDate, formatSourceTime, sessionStatus } from '../../utils/dataFreshness';
export function DataStamp({ session, observedAt, calculatedAt }: { session?: string | null; observedAt?: string | null; calculatedAt?: string | null }) {
 const status=sessionStatus(session);
 const oldObservation=observedAt && Number.isFinite(Date.parse(observedAt)) && Date.now()-Date.parse(observedAt)>36*3600_000;
 return <div className="mt-2 space-y-1 text-[11px] leading-relaxed text-text-secondary" aria-label="Thời điểm dữ liệu">
  <p>Phiên dữ liệu: <time dateTime={formatSessionDate(session)==='Chưa rõ'?undefined:session?.slice(0,10)}>{formatSessionDate(session)}</time></p>
  {observedAt&&<p>Cập nhật nguồn: {formatSourceTime(observedAt)} · giờ Việt Nam</p>}
  {calculatedAt&&<p>Tính toán danh mục: {formatSourceTime(calculatedAt)} · giờ Việt Nam</p>}
  <p className={status.includes('kiểm tra')||oldObservation?'text-amber-600 dark:text-amber-400':''}>{oldObservation?'Cần kiểm tra cập nhật':status} · Không phải giá trực tiếp</p>
  <details><summary className="cursor-pointer underline decoration-dotted underline-offset-2">Cách đọc thời gian</summary><p className="mt-1 max-w-lg">Phiên dữ liệu là ngày của mức giá đang hiển thị. Cập nhật nguồn chỉ xuất hiện khi nguồn cung cấp thời điểm ghi nhận. Thời điểm tính toán danh mục không làm ngày giá trở thành giá trực tiếp. Trạng thái phiên xét ngày thường sau 16 giờ; ngày nghỉ lễ có thể làm chậm phiên mới.</p></details>
 </div>;
}
