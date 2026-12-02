import { Component, Suspense, type ReactNode } from 'react';

/** Keep navigation available if a tab chunk is slow or unavailable after a deployment. */
export class TabContent extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (this.state.failed) return (
      <div role="alert" className="rounded-xl border border-border-subtle bg-surface-container-lowest p-6 text-sm">
        <p className="font-medium">Chưa mở được mục này.</p>
        <p className="mt-2 text-text-secondary">Bạn có thể chuyển sang mục khác hoặc tải lại trang để thử lại.</p>
        <button type="button" onClick={() => window.location.reload()} className="mt-4 rounded-lg bg-accent-emerald px-4 py-2 font-semibold text-white">Tải lại trang</button>
      </div>
    );
    return (
      <Suspense fallback={<div role="status" aria-live="polite" aria-busy="true" className="flex min-h-40 items-center justify-center gap-3 text-sm text-text-secondary"><span aria-hidden="true" className="h-4 w-4 animate-spin rounded-full border-2 border-border-subtle border-t-accent-emerald"/>Đang mở mục…</div>}>
        {this.props.children}
      </Suspense>
    );
  }
}
