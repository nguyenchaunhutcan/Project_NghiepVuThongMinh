import { useEffect, useRef, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import { X } from 'lucide-react';

type Props = { title: string; children: ReactNode; onClose: () => void; busy?: boolean; wide?: boolean };
export function AccountDialog({ title, children, onClose, busy = false, wide = false }: Props) {
  const panel = useRef<HTMLDivElement>(null);
  const latest = useRef({ onClose, busy }); latest.current = { onClose, busy };
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    const overflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    panel.current?.focus();
    const keydown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') { event.preventDefault(); if (!latest.current.busy) latest.current.onClose(); }
      if (event.key === 'Tab') {
        const elements = Array.from(panel.current?.querySelectorAll<HTMLElement>('button:not(:disabled), input:not(:disabled), select:not(:disabled), [tabindex="0"]') ?? []).filter(e => e.getClientRects().length);
        const first = elements[0], last = elements[elements.length - 1];
        if (!first) { event.preventDefault(); panel.current?.focus(); return; }
        if (event.shiftKey && (document.activeElement === first || document.activeElement === panel.current)) { event.preventDefault(); last.focus(); }
        else if (!event.shiftKey && (document.activeElement === last || document.activeElement === panel.current)) { event.preventDefault(); first.focus(); }
      }
    };
    document.addEventListener('keydown', keydown);
    return () => { document.body.style.overflow = overflow; document.removeEventListener('keydown', keydown); previous?.focus(); };
  }, []);
  return createPortal(<div className="fixed inset-0 z-[70] flex items-center justify-center bg-slate-950/45 p-3 backdrop-blur-sm sm:p-6" onMouseDown={event => { if (event.target === event.currentTarget && !busy) onClose(); }}>
    <div ref={panel} role="dialog" aria-modal="true" aria-label={title} tabIndex={-1} className={`relative max-h-[calc(100dvh-1.5rem)] w-full overflow-y-auto rounded-2xl border border-border-subtle bg-surface-container-lowest text-text-primary shadow-2xl outline-none ${wide ? 'max-w-2xl' : 'max-w-md'}`}>
      <button type="button" disabled={busy} aria-label="Đóng cửa sổ" onClick={onClose} className="absolute right-4 top-4 rounded-lg p-2 text-text-secondary hover:bg-surface-container disabled:opacity-40"><X size={19}/></button>
      {children}
    </div>
  </div>, document.body);
}
