import { useEffect, useMemo, useState } from 'react';
import {
  Activity,
  ArrowDownRight,
  ArrowUpRight,
  Filter,
  GitBranch,
  Newspaper,
  RotateCcw,
  Search,
  Sparkles,
  TrendingDown,
  TrendingUp,
} from 'lucide-react';

interface CoreFeature {
  master_rank: number;
  feature: string;
  vi_name: string;
  domain_group: string;
  origin_group: string;
  boruta_confirmed_folds: number;
  boruta_mean_z: number;
  mrmr_mean_rank: number;
  mean_shap: number;
  bull_bear_corr: number;
  direction: string;
  consensus_score: number;
}

interface NewsSample {
  newsDate: string;
  newsGroup: string;
  newsTitle: string;
  net_sentiment: number;
}

interface NewsTopic {
  id: string;
  label: string;
  short_label: string;
  article_count: number;
  active_days: number;
  mean_sentiment: number;
  significant_edges: number;
  samples: NewsSample[];
}

interface NewsEdge {
  topic_id: string;
  topic_name: string;
  feature: string;
  feature_vi: string;
  signal_mode: string;
  n_events: number;
  event_delta_z: number;
  p_event: number;
  granger_f: number;
  p_granger: number;
  best_lag: number;
  spearman_r: number;
  p_spearman: number;
  min_p: number;
}

interface ImpactDataset {
  metadata: {
    news_archive_total: number;
    window_start: string;
    window_end: string;
    total_significant_edges: number;
    ensemble_mrmr75_f1: number;
    single_xgb75_gate_f1: number;
    single_xgb75_pure_ema_f1: number;
  };
  top25_features: CoreFeature[];
  topics: NewsTopic[];
  edges: NewsEdge[];
}

type EdgeFilterMode = 'top23' | 'all41' | 'granger' | 'neg';

export function FeatureNewsImpactPanel() {
  const [data, setData] = useState<ImpactDataset | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedTopicId, setSelectedTopicId] = useState<string | null>('T4_REALESTATE_BOND');
  const [selectedFeature, setSelectedFeature] = useState<string | null>(null);
  const [edgeFilter, setEdgeFilter] = useState<EdgeFilterMode>('top23');
  const [domainFilter, setDomainFilter] = useState<string>('Tất cả');
  const [searchQuery, setSearchQuery] = useState('');
  const [showAll35, setShowAll35] = useState(false);

  useEffect(() => {
    let active = true;
    fetch('/data/feature-news-impact.json')
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((json: ImpactDataset) => {
        if (active) {
          setData(json);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Không tải được dữ liệu đồ thị');
          setLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const featureMap = useMemo(() => {
    const m = new Map<string, CoreFeature>();
    for (const f of data?.top25_features ?? []) {
      m.set(f.feature, f);
    }
    return m;
  }, [data]);

  const topicMap = useMemo(() => {
    const m = new Map<string, NewsTopic>();
    for (const t of data?.topics ?? []) {
      m.set(t.id, t);
    }
    return m;
  }, [data]);

  const visibleEdges = useMemo(() => {
    if (!data) return [];
    let list = data.edges;
    if (edgeFilter === 'granger') {
      list = list.filter((e) => e.p_granger < 0.05);
    } else if (edgeFilter === 'neg') {
      list = list.filter((e) => e.signal_mode === 'neg_news_pressure');
    } else if (edgeFilter === 'top23') {
      list = list.slice(0, 23);
    }
    return list;
  }, [data, edgeFilter]);

  const graphFeatures = useMemo(() => {
    const names = new Set(visibleEdges.map((e) => e.feature));
    return (data?.top25_features ?? [])
      .filter((f) => names.has(f.feature))
      .sort((a, b) => a.master_rank - b.master_rank)
      .slice(0, 14);
  }, [data, visibleEdges]);

  const activeGraphEdges = useMemo(() => {
    const fSet = new Set(graphFeatures.map((f) => f.feature));
    return visibleEdges.filter((e) => fSet.has(e.feature));
  }, [visibleEdges, graphFeatures]);

  const highlightedEdges = useMemo(() => {
    if (!selectedTopicId && !selectedFeature) return activeGraphEdges;
    return activeGraphEdges.filter(
      (e) =>
        (!selectedTopicId || e.topic_id === selectedTopicId) &&
        (!selectedFeature || e.feature === selectedFeature),
    );
  }, [activeGraphEdges, selectedTopicId, selectedFeature]);

  const inspectorEdges = useMemo(() => {
    if (!data) return [];
    if (selectedTopicId) {
      return data.edges.filter((e) => e.topic_id === selectedTopicId);
    }
    if (selectedFeature) {
      return data.edges.filter((e) => e.feature === selectedFeature);
    }
    return data.edges.slice(0, 10);
  }, [data, selectedTopicId, selectedFeature]);

  const domains = useMemo(() => {
    const set = new Set<string>();
    for (const f of data?.top25_features ?? []) {
      set.add(f.domain_group);
    }
    return ['Tất cả', ...Array.from(set)];
  }, [data]);

  const filteredRanking = useMemo(() => {
    if (!data) return [];
    const base = showAll35 ? data.top25_features : data.top25_features.slice(0, 25);
    const q = searchQuery.trim().toLowerCase();
    return base.filter((f) => {
      const domainOk = domainFilter === 'Tất cả' || f.domain_group === domainFilter;
      const qOk =
        !q ||
        f.feature.toLowerCase().includes(q) ||
        f.vi_name.toLowerCase().includes(q) ||
        f.domain_group.toLowerCase().includes(q);
      return domainOk && qOk;
    });
  }, [data, domainFilter, searchQuery, showAll35]);

  if (loading) {
    return (
      <div className="flex min-h-56 items-center justify-center rounded-xl border border-border-subtle bg-surface-container-lowest p-8 text-sm text-text-secondary">
        Đang tải dữ liệu Boruta + mRMR và Đồ thị tác động Tin tức…
      </div>
    );
  }

  if (error || !data) {
    return (
      <div role="alert" className="rounded-xl border border-accent-rose/30 bg-surface-container-lowest p-6 text-sm text-accent-rose">
        Không thể tải dữ liệu phân tích đặc trưng & tin tức ({error ?? 'thiếu dữ liệu'}).
      </div>
    );
  }

  const maxShap = Math.max(...data.top25_features.map((f) => f.mean_shap), 0.01);
  const topics = data.topics;

  // SVG Layout geometry (viewBox 1040 x 560)
  const svgW = 1040;
  const svgH = 560;
  const xTopic = 20;
  const wTopic = 228;
  const xFeat = 385;
  const wFeat = 285;
  const xRegime = 805;
  const wRegime = 210;

  const topicY = (idx: number) => 28 + idx * ((svgH - 56) / Math.max(topics.length - 1, 1));
  const featY = (idx: number) => 34 + idx * ((svgH - 68) / Math.max(graphFeatures.length - 1, 1));
  const regimeNodes = [
    { id: 'BULL', label: 'VN-Index Tăng (Bull +1)', sub: 'TreeSHAP đẩy xác suất tăng', y: 120, color: '#059669' },
    { id: 'SIDE', label: 'Đi ngang (Sideway 0)', sub: 'Vùng cân bằng biến động', y: 280, color: '#d97706' },
    { id: 'BEAR', label: 'VN-Index Giảm (Bear -1)', sub: 'Áp lực rủi ro & đảo chiều', y: 440, color: '#e11d48' },
  ];

  const topicIdxMap = new Map(topics.map((t, i) => [t.id, i]));
  const featIdxMap = new Map(graphFeatures.map((f, i) => [f.feature, i]));
  const activeTopic = selectedTopicId ? topicMap.get(selectedTopicId) : null;
  const activeFeat = selectedFeature ? featureMap.get(selectedFeature) : null;

  return (
    <div className="space-y-5">
      {/* KPI Summary Strip */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-xl border border-border-subtle bg-surface-container-lowest p-4">
          <div className="flex items-center justify-between text-xs text-text-secondary">
            <span>Lọc đặc trưng Boruta + mRMR</span>
            <Filter className="h-4 w-4 text-accent-emerald" />
          </div>
          <p className="mt-2 font-mono text-2xl font-bold text-text-primary">257 → 75</p>
          <p className="mt-1 text-xs text-text-secondary">
            Cắt 70,8% biến dư; Ensemble đạt <strong className="text-accent-emerald">{data.metadata.ensemble_mrmr75_f1.toFixed(2)}%</strong> Mean 5Y F1
          </p>
        </div>

        <div className="rounded-xl border border-border-subtle bg-surface-container-lowest p-4">
          <div className="flex items-center justify-between text-xs text-text-secondary">
            <span>Model đơn gọn (XGBoost 75)</span>
            <Sparkles className="h-4 w-4 text-accent-blue" />
          </div>
          <p className="mt-2 font-mono text-2xl font-bold text-text-primary">{data.metadata.single_xgb75_gate_f1.toFixed(2)}%</p>
          <p className="mt-1 text-xs text-text-secondary">
            Gate+EMA ({data.metadata.single_xgb75_pure_ema_f1.toFixed(2)}% EMA thuần không luật tay)
          </p>
        </div>

        <div className="rounded-xl border border-border-subtle bg-surface-container-lowest p-4">
          <div className="flex items-center justify-between text-xs text-text-secondary">
            <span>Kho tin tức VNDirect</span>
            <Newspaper className="h-4 w-4 text-accent-gold" />
          </div>
          <p className="mt-2 font-mono text-2xl font-bold text-text-primary">
            {data.metadata.news_archive_total.toLocaleString('vi-VN')} bài
          </p>
          <p className="mt-1 text-xs text-text-secondary">
            Chia 9 chủ đề; dời phiên ≥ 15:00 chống rò rỉ tương lai
          </p>
        </div>

        <div className="rounded-xl border border-border-subtle bg-surface-container-lowest p-4">
          <div className="flex items-center justify-between text-xs text-text-secondary">
            <span>Liên kết nhân quả có ý nghĩa</span>
            <GitBranch className="h-4 w-4 text-accent-emerald" />
          </div>
          <p className="mt-2 font-mono text-2xl font-bold text-text-primary">{data.metadata.total_significant_edges} cạnh</p>
          <p className="mt-1 text-xs text-text-secondary">
            Event Study Δ5Z + Granger (p &lt; 0,05) → VN-Index
          </p>
        </div>
      </div>

      {/* Section 1: Interactive 3-Layer Causal Impact Graph */}
      <section className="rounded-xl border border-border-subtle bg-surface-container-lowest p-4 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-border-subtle pb-4">
          <div>
            <h2 className="text-base font-bold text-text-primary">
              Đồ thị tác động 3 tầng: Chủ đề Tin tức → Đặc trưng cốt lõi → VN-Index
            </h2>
            <p className="mt-1 text-xs text-text-secondary">
              Bấm vào một <strong>Chủ đề tin tức</strong> (trái) hoặc <strong>Đặc trưng cốt lõi</strong> (giữa) để xem đường truyền dẫn, chỉ số Granger / Event Study Δ5Z và tin mẫu thực tế.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            {([
              ['top23', 'Top 23 mạnh nhất'],
              ['all41', 'Tất cả 41 cạnh'],
              ['granger', 'Chỉ Granger (p < 0,05)'],
              ['neg', 'Áp lực tin tiêu cực'],
            ] as const).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => setEdgeFilter(key)}
                className={`rounded-md px-2.5 py-1.5 text-xs transition-colors ${
                  edgeFilter === key
                    ? 'bg-accent-emerald-light font-semibold text-accent-emerald'
                    : 'bg-surface-container-low text-text-secondary hover:bg-surface-container'
                }`}
              >
                {label}
              </button>
            ))}
            {(selectedTopicId || selectedFeature) && (
              <button
                type="button"
                onClick={() => {
                  setSelectedTopicId(null);
                  setSelectedFeature(null);
                }}
                className="inline-flex items-center gap-1 rounded-md border border-border-subtle px-2.5 py-1.5 text-xs text-text-secondary hover:bg-surface-container"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Bỏ chọn
              </button>
            )}
          </div>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-5 lg:grid-cols-12">
          {/* SVG 3-Layer Graph */}
          <div className="lg:col-span-8 overflow-x-auto rounded-lg border border-border-subtle bg-surface-container-low/40 p-2">
            <svg viewBox={`0 0 ${svgW} ${svgH}`} className="w-full min-w-[740px] select-none" role="img" aria-label="Đồ thị tác động Tin tức - Đặc trưng - VN-Index">
              {/* Layer 1 -> Layer 2 Edges */}
              {activeGraphEdges.map((e, i) => {
                const ti = topicIdxMap.get(e.topic_id);
                const fi = featIdxMap.get(e.feature);
                if (ti === undefined || fi === undefined) return null;
                const y1 = topicY(ti);
                const y2 = featY(fi);
                const isActive =
                  (!selectedTopicId && !selectedFeature) ||
                  ((!selectedTopicId || e.topic_id === selectedTopicId) &&
                    (!selectedFeature || e.feature === selectedFeature));
                const stroke = e.event_delta_z >= 0 ? '#059669' : '#e11d48';
                const sw = isActive ? Math.min(3.5, 1.2 + Math.abs(e.event_delta_z) * 7) : 0.8;
                const opacity = isActive ? (e.min_p < 0.01 ? 0.85 : 0.55) : 0.09;
                const cx1 = xTopic + wTopic + 48;
                const cx2 = xFeat - 48;
                return (
                  <path
                    key={`${e.topic_id}-${e.feature}-${e.signal_mode}-${i}`}
                    d={`M ${xTopic + wTopic} ${y1} C ${cx1} ${y1}, ${cx2} ${y2}, ${xFeat} ${y2}`}
                    fill="none"
                    stroke={stroke}
                    strokeWidth={sw}
                    strokeDasharray={e.p_granger < 0.05 ? undefined : '4 3'}
                    opacity={opacity}
                  />
                );
              })}

              {/* Layer 2 -> Layer 3 Edges (Core Features -> Bull/Bear via TreeSHAP) */}
              {graphFeatures.map((f, idx) => {
                const y1 = featY(idx);
                const isBull = f.direction.includes('Bull');
                const y2 = isBull ? 120 : 440;
                const isActive =
                  (!selectedTopicId && !selectedFeature) ||
                  highlightedEdges.some((e) => e.feature === f.feature) ||
                  selectedFeature === f.feature;
                const stroke = isBull ? '#059669' : '#e11d48';
                const sw = isActive ? Math.min(3.4, 1.0 + f.mean_shap * 22) : 0.7;
                return (
                  <path
                    key={`shap-${f.feature}`}
                    d={`M ${xFeat + wFeat} ${y1} C ${xFeat + wFeat + 55} ${y1}, ${xRegime - 55} ${y2}, ${xRegime} ${y2}`}
                    fill="none"
                    stroke={stroke}
                    strokeWidth={sw}
                    opacity={isActive ? 0.65 : 0.1}
                  />
                );
              })}

              {/* Layer 1: Topic Nodes */}
              {topics.map((t, idx) => {
                const y = topicY(idx);
                const isSel = selectedTopicId === t.id;
                const isRelated = !selectedFeature || highlightedEdges.some((e) => e.topic_id === t.id);
                return (
                  <g
                    key={t.id}
                    className="cursor-pointer"
                    onClick={() => {
                      setSelectedFeature(null);
                      setSelectedTopicId((prev) => (prev === t.id ? null : t.id));
                    }}
                  >
                    <rect
                      x={xTopic}
                      y={y - 21}
                      width={wTopic}
                      height={42}
                      rx={8}
                      fill={isSel ? '#ecfdf5' : '#ffffff'}
                      stroke={isSel ? '#059669' : '#cbd5e1'}
                      strokeWidth={isSel ? 2 : 1}
                      opacity={isRelated ? 1 : 0.4}
                    />
                    <text x={xTopic + 10} y={y - 3} fontSize="11.5" fontWeight="700" fill="#0f172a">
                      {t.short_label}
                    </text>
                    <text x={xTopic + 10} y={y + 13} fontSize="10" fill="#475569">
                      {t.article_count.toLocaleString('vi-VN')} bài · {t.significant_edges} cạnh · sent {t.mean_sentiment >= 0 ? '+' : ''}
                      {t.mean_sentiment.toFixed(2)}
                    </text>
                  </g>
                );
              })}

              {/* Layer 2: Core Feature Nodes */}
              {graphFeatures.map((f, idx) => {
                const y = featY(idx);
                const isSel = selectedFeature === f.feature;
                const isBull = f.direction.includes('Bull');
                const isRelated =
                  (!selectedTopicId && !selectedFeature) ||
                  highlightedEdges.some((e) => e.feature === f.feature) ||
                  isSel;
                return (
                  <g
                    key={f.feature}
                    className="cursor-pointer"
                    onClick={() => {
                      setSelectedTopicId(null);
                      setSelectedFeature((prev) => (prev === f.feature ? null : f.feature));
                    }}
                  >
                    <rect
                      x={xFeat}
                      y={y - 16}
                      width={wFeat}
                      height={32}
                      rx={6}
                      fill={isSel ? '#eff6ff' : '#ffffff'}
                      stroke={isSel ? '#2563eb' : isBull ? '#86efac' : '#fda4af'}
                      strokeWidth={isSel ? 2 : 1.1}
                      opacity={isRelated ? 1 : 0.35}
                    />
                    <text x={xFeat + 8} y={y - 1} fontSize="10.5" fontWeight="600" fill="#0f172a">
                      #{f.master_rank} {f.vi_name.length > 34 ? `${f.vi_name.slice(0, 33)}…` : f.vi_name}
                    </text>
                    <text x={xFeat + 8} y={y + 11} fontSize="9.5" fill="#64748b">
                      {f.feature} · SHAP {f.mean_shap.toFixed(3)} · {f.direction}
                    </text>
                  </g>
                );
              })}

              {/* Layer 3: Regime Nodes */}
              {regimeNodes.map((r) => (
                <g key={r.id}>
                  <rect
                    x={xRegime}
                    y={r.y - 34}
                    width={wRegime}
                    height={68}
                    rx={10}
                    fill="#ffffff"
                    stroke={r.color}
                    strokeWidth={2}
                  />
                  <text x={xRegime + 12} y={r.y - 5} fontSize="12" fontWeight="700" fill={r.color}>
                    {r.label}
                  </text>
                  <text x={xRegime + 12} y={r.y + 14} fontSize="10" fill="#475569">
                    {r.sub}
                  </text>
                </g>
              ))}
            </svg>
            <div className="mt-2 flex flex-wrap items-center gap-4 px-2 text-[11px] text-text-secondary">
              <span className="inline-flex items-center gap-1.5">
                <span className="h-0.5 w-5 bg-accent-emerald" /> Event Δ5Z &gt; 0 / Bull (+)
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-0.5 w-5 bg-accent-rose" /> Event Δ5Z &lt; 0 / Bear (-)
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-0.5 w-5 bg-text-secondary" /> Nét liền: Nhân quả Granger p &lt; 0,05
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-0.5 w-5 border-t-2 border-dashed border-text-secondary" /> Nét đứt: Event Study / Spearman p &lt; 0,05
              </span>
            </div>
          </div>

          {/* Inspector Panel */}
          <div className="lg:col-span-4 flex flex-col gap-3 rounded-lg border border-border-subtle bg-surface-container-low/50 p-4">
            <div className="border-b border-border-subtle pb-2.5">
              <p className="text-[11px] font-semibold uppercase tracking-wide text-text-secondary">
                {activeTopic
                  ? 'Chi tiết Chủ đề Tin tức'
                  : activeFeat
                    ? `Đặc trưng #${activeFeat.master_rank}`
                    : 'Top liên kết mạnh nhất'}
              </p>
              <h3 className="mt-1 text-sm font-bold text-text-primary">
                {activeTopic
                  ? activeTopic.label
                  : activeFeat
                    ? activeFeat.vi_name
                    : 'Tổng hợp đường truyền dẫn Tin tức → Đặc trưng'}
              </h3>
              {activeTopic && (
                <p className="mt-1 text-xs text-text-secondary">
                  {activeTopic.article_count.toLocaleString('vi-VN')} bài báo ({activeTopic.active_days} phiên) · Sắc thái TB:{' '}
                  <strong className="font-mono">{activeTopic.mean_sentiment >= 0 ? '+' : ''}{activeTopic.mean_sentiment.toFixed(2)}</strong>
                </p>
              )}
              {activeFeat && (
                <p className="mt-1 text-xs text-text-secondary">
                  <code className="font-mono">{activeFeat.feature}</code> · Boruta Z = {activeFeat.boruta_mean_z.toFixed(1)} · SHAP = {activeFeat.mean_shap.toFixed(4)}
                </p>
              )}
            </div>

            <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
              {inspectorEdges.length === 0 ? (
                <p className="text-xs text-text-secondary">Chủ đề này chưa có cạnh vượt ngưỡng |Δ5Z| ≥ 0,10σ và p &lt; 0,05.</p>
              ) : (
                inspectorEdges.map((e, i) => (
                  <div key={`${e.topic_id}-${e.feature}-${i}`} className="rounded-md border border-border-subtle bg-surface-container-lowest p-2.5 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-text-primary truncate">
                        {activeTopic ? e.feature_vi : e.topic_name}
                      </span>
                      <span className={`inline-flex items-center gap-0.5 font-mono font-bold ${e.event_delta_z >= 0 ? 'text-accent-emerald' : 'text-accent-rose'}`}>
                        {e.event_delta_z >= 0 ? <ArrowUpRight className="h-3.5 w-3.5" /> : <ArrowDownRight className="h-3.5 w-3.5" />}
                        {e.event_delta_z >= 0 ? '+' : ''}{e.event_delta_z.toFixed(2)}σ
                      </span>
                    </div>
                    <div className="mt-1 flex flex-wrap gap-x-3 gap-y-0.5 text-[11px] text-text-secondary">
                      <span>{e.signal_mode === 'neg_news_pressure' ? 'Tin tiêu cực' : 'Cường độ tin'} ({e.n_events} sk)</span>
                      <span>p_min = {e.min_p < 0.0001 ? '<1e-4' : e.min_p.toFixed(4)}</span>
                      {e.p_granger < 0.05 && (
                        <span className="font-semibold text-accent-blue">
                          Granger F={e.granger_f.toFixed(2)} (L{e.best_lag})
                        </span>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>

            {activeTopic && activeTopic.samples.length > 0 && (
              <div className="border-t border-border-subtle pt-3">
                <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-text-secondary">
                  Tin mẫu thực tế từ VNDirect
                </p>
                <div className="space-y-1.5 max-h-44 overflow-y-auto pr-1">
                  {activeTopic.samples.slice(0, 4).map((s, idx) => (
                    <div key={idx} className="rounded border border-border-subtle bg-surface-container-lowest px-2.5 py-1.5 text-[11px]">
                      <div className="flex items-center justify-between text-text-muted">
                        <span>{s.newsDate} · {s.newsGroup}</span>
                        <span className={`font-mono font-semibold ${s.net_sentiment >= 0 ? 'text-accent-emerald' : 'text-accent-rose'}`}>
                          {s.net_sentiment >= 0 ? `+${s.net_sentiment}` : s.net_sentiment}
                        </span>
                      </div>
                      <p className="mt-0.5 line-clamp-2 text-text-primary">{s.newsTitle}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </section>

      {/* Section 2: Top-25 Master Ranked Features Table */}
      <section className="rounded-xl border border-border-subtle bg-surface-container-lowest p-4 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border-subtle pb-4">
          <div>
            <h2 className="text-base font-bold text-text-primary">
              Bảng xếp hạng Đặc trưng cốt lõi từ trên xuống (Boruta + mRMR + TreeSHAP)
            </h2>
            <p className="mt-1 text-xs text-text-secondary">
              Tổng hợp đồng thuận trên 5 fold Walk-Forward 2022–2026. Toàn bộ Top 25 đều đạt trạng thái Boruta Confirmed 5/5 folds.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-text-muted" />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Tìm tên biến hoặc ý nghĩa…"
                className="h-8 rounded-md border border-border-subtle bg-surface-container-low pl-8 pr-3 text-xs text-text-primary placeholder:text-text-muted focus:border-accent-emerald focus:outline-none"
              />
            </div>
            <button
              type="button"
              onClick={() => setShowAll35((v) => !v)}
              className="h-8 rounded-md border border-border-subtle px-3 text-xs font-medium text-text-secondary hover:bg-surface-container"
            >
              {showAll35 ? 'Thu gọn Top 25' : 'Xem đủ Top 35'}
            </button>
          </div>
        </div>

        <div className="mt-3 flex flex-wrap gap-1.5">
          {domains.map((dom) => (
            <button
              key={dom}
              type="button"
              onClick={() => setDomainFilter(dom)}
              className={`rounded-full px-3 py-1 text-xs transition-colors ${
                domainFilter === dom
                  ? 'bg-accent-emerald font-semibold text-white'
                  : 'bg-surface-container-low text-text-secondary hover:bg-surface-container'
              }`}
            >
              {dom}
            </button>
          ))}
        </div>

        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[780px] border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-border-subtle text-text-secondary">
                <th className="py-2.5 pr-3 font-semibold">#</th>
                <th className="py-2.5 pr-3 font-semibold">Đặc trưng &amp; Ý nghĩa tiếng Việt</th>
                <th className="py-2.5 pr-3 font-semibold">Nhóm</th>
                <th className="py-2.5 pr-3 text-right font-semibold">Boruta Z</th>
                <th className="py-2.5 pr-3 text-right font-semibold">mRMR Rank</th>
                <th className="py-2.5 pr-3 font-semibold">TreeSHAP</th>
                <th className="py-2.5 text-right font-semibold">Chiều VN-Index</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border-subtle">
              {filteredRanking.map((f) => {
                const isBull = f.direction.includes('Bull');
                const barPct = Math.min(100, (f.mean_shap / maxShap) * 100);
                return (
                  <tr
                    key={f.feature}
                    onClick={() => {
                      setSelectedTopicId(null);
                      setSelectedFeature(f.feature);
                    }}
                    className={`cursor-pointer transition-colors hover:bg-surface-container-low/70 ${
                      selectedFeature === f.feature ? 'bg-accent-emerald-light/40' : ''
                    }`}
                  >
                    <td className="py-2.5 pr-3 font-mono font-bold text-text-primary">{f.master_rank}</td>
                    <td className="py-2.5 pr-3">
                      <p className="font-semibold text-text-primary">{f.vi_name}</p>
                      <p className="font-mono text-[11px] text-text-secondary">{f.feature}</p>
                    </td>
                    <td className="py-2.5 pr-3 text-text-secondary">{f.domain_group}</td>
                    <td className="py-2.5 pr-3 text-right font-mono text-text-primary">{f.boruta_mean_z.toFixed(1)}</td>
                    <td className="py-2.5 pr-3 text-right font-mono text-text-primary">{f.mrmr_mean_rank.toFixed(1)}</td>
                    <td className="py-2.5 pr-3 min-w-[140px]">
                      <div className="flex items-center gap-2">
                        <div className="h-2 flex-1 overflow-hidden rounded-full bg-surface-container">
                          <div
                            className={`h-full rounded-full ${isBull ? 'bg-accent-emerald' : 'bg-accent-rose'}`}
                            style={{ width: `${barPct}%` }}
                          />
                        </div>
                        <span className="w-12 text-right font-mono text-[11px] text-text-primary">
                          {f.mean_shap.toFixed(4)}
                        </span>
                      </div>
                    </td>
                    <td className="py-2.5 text-right">
                      <span
                        className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                          isBull
                            ? 'bg-accent-emerald-light text-accent-emerald'
                            : 'bg-accent-rose-light text-accent-rose'
                        }`}
                      >
                        {isBull ? <TrendingUp className="h-3 w-3" /> : <TrendingDown className="h-3 w-3" />}
                        {f.direction} ({f.bull_bear_corr >= 0 ? '+' : ''}
                        {f.bull_bear_corr.toFixed(2)})
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          {filteredRanking.length === 0 && (
            <div className="flex items-center justify-center gap-2 py-8 text-xs text-text-secondary">
              <Activity className="h-4 w-4" /> Không có đặc trưng nào khớp bộ lọc hiện tại.
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
