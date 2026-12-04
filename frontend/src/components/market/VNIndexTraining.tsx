import { useEffect, useState } from 'react';
import { apiFetch } from '../../services/http';
import { formatSessionDate } from '../../utils/dataFreshness';

type TrainingStatus = {
  state: 'idle' | 'running' | 'ready' | 'failed';
  error?: string;
  model: { trainedAt: string; dataSession: string; samples: number } | null;
};

const completionTime = new Intl.DateTimeFormat('vi-VN', {
  dateStyle: 'short', timeStyle: 'medium', timeZone: 'Asia/Ho_Chi_Minh',
});

export function VNIndexTraining({ horizon, forecasting, onForecast }: {
  horizon: number;
  forecasting: boolean;
  onForecast: () => void;
}) {
  const [status, setStatus] = useState<TrainingStatus>();
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState('');
  const route = `/api/v1/demo/train-vnindex?horizon=${horizon}`;

  const request = async (options: RequestInit) => {
    const response = await apiFetch(route, { cache: 'no-store', ...options });
    const payload = await response.json();
    if (!response.ok && response.status !== 409) throw new Error(payload.message || 'Không lấy được trạng thái huấn luyện.');
    return payload.data as TrainingStatus;
  };

  useEffect(() => {
    const controller = new AbortController();
    let timer: number | undefined;
    const update = async () => {
      try {
        const data = await request({ signal: controller.signal });
        if (controller.signal.aborted) return;
        setStatus(data);
        setError('');
        if (data.state === 'running') timer = window.setTimeout(update, 1000);
      } catch (reason) {
        if (controller.signal.aborted) return;
        setError(reason instanceof Error ? reason.message : 'Không lấy được trạng thái huấn luyện.');
        timer = window.setTimeout(update, 2500);
      }
    };
    void update();
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [route, starting]);

  const train = async () => {
    setStarting(true);
    setError('');
    try {
      setStatus(await request({ method: 'POST' }));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Không thể bắt đầu huấn luyện.');
    } finally {
      setStarting(false);
    }
  };

  const busy = starting || status?.state === 'running';
  const button = 'rounded-lg border border-border-subtle px-3 py-2 text-sm font-semibold disabled:opacity-50';

  return <div className="space-y-2 rounded-lg border border-border-subtle p-3">
    <div className="flex flex-wrap gap-2">
      <button type="button" className={button} disabled={busy} onClick={() => void train()}>
        {busy ? 'Đang huấn luyện…' : 'Huấn luyện lại'}
      </button>
      <button type="button" className={button} disabled={!status?.model || busy || forecasting} onClick={onForecast}>
        Dự báo lại
      </button>
    </div>
    {busy && <p role="status" className="text-xs text-text-secondary">Đang huấn luyện Logistic cho kỳ hạn đã chọn.</p>}
    {status?.model && <p className="text-xs text-text-secondary">
      Logistic đã train xong lúc {completionTime.format(new Date(status.model.trainedAt))}
      {' · '}Dữ liệu đến phiên {formatSessionDate(status.model.dataSession)}{' · '}{status.model.samples.toLocaleString('vi-VN')} mẫu
    </p>}
    {(status?.error || error) && <p role="alert" className="text-xs text-accent-rose">{status?.error || error}</p>}
  </div>;
}
