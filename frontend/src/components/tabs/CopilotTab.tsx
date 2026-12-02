import { useState, useRef, useEffect } from 'react';
import { ArrowUp, BookOpen, ChartNoAxesCombined, MessageSquarePlus, Sparkles, X } from 'lucide-react';
import { sendCopilotMessage, type CopilotEvidence, type CopilotReply, type CopilotTurn } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { KnowledgeLibrary } from '../personal/KnowledgeLibrary';
import { MessageMarkdown } from '../copilot/MessageMarkdown';
import { AccountDialog } from '../ui/AccountDialog';

type Message = CopilotTurn & { id: number; response?: CopilotReply };
type Attempt = { text: string; history: CopilotTurn[] };
const SUGGESTIONS = [
  ['Xem lại phân bổ', 'Danh mục của tôi đang lệch mục tiêu ở đâu?'],
  ['Xu hướng thị trường', 'Dự báo VN-Index đang được dùng cho danh mục của tôi là gì?'],
  ['Tỷ trọng vàng', 'Tỷ trọng vàng hiện tại so với mục tiêu của tôi như thế nào?'],
  ['Lãi kép tiết kiệm', 'Lãi kép và tái tục sổ tiết kiệm khác nhau như thế nào?'],
];
function safeUrl(value: string) {
  try { const url = new URL(value); return ['http:', 'https:'].includes(url.protocol) && !url.username && !url.password ? url.href : null; }
  catch { return null; }
}
export function CopilotTab() {
  const { isAuthenticated } = useAuth();
  const [section, setSection] = useState<'chat' | 'documents'>('chat');
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const [source, setSource] = useState<CopilotEvidence | null>(null);
  const pending = useRef<AbortController | null>(null);
  const lastAttempt = useRef<Attempt | null>(null);
  const nextId = useRef(0);
  const end = useRef<HTMLDivElement>(null);
  const field = useRef<HTMLTextAreaElement>(null);
  useEffect(() => () => { pending.current?.abort(); }, []);
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); }, [messages, sending, section]);
  useEffect(() => { if (field.current) { field.current.style.height = 'auto'; field.current.style.height = `${Math.min(field.current.scrollHeight, 144)}px`; } }, [input, section]);

  const send = async (attempt: Attempt, append = true) => {
    if (pending.current || !isAuthenticated) return;
    const controller = new AbortController(); pending.current = controller;
    lastAttempt.current = attempt; setError(''); setSending(true);
    if (append) { setMessages(previous => [...previous, { id: nextId.current++, role: 'user', content: attempt.text }]); setInput(''); }
    try {
      const response = await sendCopilotMessage(attempt.text, attempt.history, controller.signal);
      if (!controller.signal.aborted) {
        setMessages(previous => [...previous, { id: nextId.current++, role: 'assistant', content: response.reply, response }]);
        lastAttempt.current = null;
      }
    } catch (reason) {
      if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'Chưa kết nối được cố vấn. Hãy thử lại.');
    } finally {
      if (pending.current === controller) { pending.current = null; setSending(false); }
    }
  };
  const submit = (text = input) => {
    text = text.trim(); if (!text || text.length > 2000) return;
    void send({ text, history: messages.slice(-8).map(({ role, content }) => ({ role, content: content.slice(0, 2000) })) });
  };
  const reset = () => { setMessages([]); setError(''); setInput(''); setSource(null); lastAttempt.current = null; field.current?.focus(); };
  return <div className="mx-auto w-full min-w-0 max-w-5xl space-y-4">
    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border-subtle">
      <nav aria-label="Cố vấn và tài liệu" className="flex gap-5">
        {([['chat', 'Trò chuyện'], ['documents', 'Tài liệu của bạn']] as const).map(([id, label]) => <button key={id} type="button" aria-pressed={section === id} onClick={() => setSection(id)} className={`border-b-2 py-3 text-sm ${section === id ? 'border-accent-emerald font-semibold text-accent-emerald' : 'border-transparent text-text-secondary'}`}>{label}</button>)}
      </nav>
      {section === 'chat' && messages.length > 0 && <button type="button" onClick={reset} disabled={sending} className="mb-1 inline-flex items-center gap-2 rounded-lg px-2 py-2 text-xs text-text-secondary hover:bg-surface-container disabled:opacity-40"><MessageSquarePlus size={16}/>Trò chuyện mới</button>}
    </div>
    {section === 'documents' ? <KnowledgeLibrary /> : <section aria-label="Trò chuyện với cố vấn" className="flex h-[calc(100dvh-15rem)] min-h-[27rem] max-h-[54rem] min-w-0 flex-col">
      <div role="log" aria-label="Nội dung trò chuyện" aria-live="polite" className="min-h-0 flex-1 space-y-7 overflow-y-auto px-1 py-5 sm:px-4">
        {!messages.length ? <div className="mx-auto flex min-h-full max-w-xl flex-col items-center justify-center pb-6 text-center">
          <div className="mb-5 rounded-2xl bg-accent-emerald/10 p-3 text-accent-emerald"><Sparkles size={25}/></div>
          <h2 className="text-xl font-semibold text-text-primary">Hỏi về danh mục của bạn</h2>
          <p className="mt-2 text-sm leading-relaxed text-text-secondary">Xem lại phân bổ, hiểu dự báo và đối chiếu tài liệu.</p>
          <div className="mt-7 grid w-full grid-cols-1 gap-2 sm:grid-cols-2">
            {SUGGESTIONS.map(([label, query]) => <button type="button" key={label} onClick={() => submit(query)} disabled={!isAuthenticated || sending} className="rounded-xl border border-border-subtle bg-surface-container-lowest px-4 py-3 text-left text-sm text-text-primary transition-colors hover:border-accent-emerald/40 hover:bg-accent-emerald/5 disabled:opacity-40">{label}<span aria-hidden="true" className="float-right text-text-muted">↗</span></button>)}
          </div>
        </div> : messages.map(message => <article key={message.id} aria-label={message.role === 'user' ? 'Bạn' : 'Cố vấn AI'} className={message.role === 'user' ? 'ml-auto max-w-[88%] rounded-2xl bg-surface-container-high px-4 py-3 text-sm text-text-primary sm:max-w-[75%]' : 'max-w-full text-sm text-text-primary'}>
          {message.role === 'user' ? <p className="whitespace-pre-wrap [overflow-wrap:anywhere]">{message.content}</p> : <>
            <div className="mb-2 flex items-center gap-2 text-xs font-semibold text-accent-emerald"><Sparkles size={15}/>Cố vấn AI</div>
            {message.response?.mode === 'DATA_ONLY' && <p className="mb-3 text-xs text-amber-600 dark:text-amber-400">AI chưa sẵn sàng. Đang hiển thị dữ liệu hệ thống và tài liệu tìm được.</p>}
            <MessageMarkdown content={message.content}/>
            {message.response?.sources.length ? <details className="mt-4 border-t border-border-subtle pt-3">
              <summary className="cursor-pointer text-xs font-medium text-text-secondary">Nguồn đối chiếu · {message.response.sources.length}</summary>
              <div className="mt-2 flex flex-wrap gap-2">{message.response.sources.map(item => <button type="button" key={item.id} onClick={() => setSource(item)} className="inline-flex max-w-full items-center gap-2 rounded-lg border border-border-subtle px-3 py-2 text-left text-xs text-text-secondary hover:border-accent-emerald/40 hover:text-accent-emerald">{item.kind === 'DOCUMENT' ? <BookOpen size={14} className="shrink-0"/> : <ChartNoAxesCombined size={14} className="shrink-0"/>}<span className="min-w-0 break-words">[{item.id}] {item.title}</span></button>)}</div>
            </details> : <p className="mt-3 text-xs text-text-muted">Câu trả lời này chưa có nguồn đối chiếu.</p>}
          </>}
        </article>)}
        {sending && <p role="status" className="flex items-center gap-2 text-sm text-text-secondary"><Sparkles size={16} className="animate-pulse text-accent-emerald"/>Đang đối chiếu dữ liệu…</p>}
        <div ref={end}/>
      </div>
      <div className="shrink-0 pt-3">
        {error && <div role="alert" className="mb-3 flex flex-wrap items-center gap-3 text-xs text-accent-rose"><span>{error}</span><button type="button" onClick={() => { if (lastAttempt.current) void send(lastAttempt.current, false); }} className="font-semibold underline">Thử lại</button></div>}
        {!isAuthenticated && <p className="mb-3 text-xs text-text-secondary">Đăng nhập để hỏi về danh mục và tài liệu của bạn.</p>}
        <form onSubmit={event => { event.preventDefault(); submit(); }} className="flex items-end gap-2 rounded-2xl border border-border-subtle bg-surface-container-lowest p-2 focus-within:border-accent-emerald/60">
          <textarea ref={field} aria-label="Câu hỏi cho cố vấn" placeholder="Hỏi về danh mục của bạn…" rows={1} maxLength={2000} value={input} disabled={!isAuthenticated || sending} onChange={event => setInput(event.target.value)} onKeyDown={event => { if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); submit(); } }} className="max-h-36 min-h-10 min-w-0 flex-1 resize-none bg-transparent px-3 py-2 text-sm text-text-primary outline-none placeholder:text-text-muted disabled:opacity-50"/>
          {sending ? <button type="button" aria-label="Dừng trả lời" onClick={() => pending.current?.abort()} className="shrink-0 rounded-xl bg-surface-container-high p-3 text-text-primary"><X size={18}/></button> : <button type="submit" aria-label="Gửi" disabled={!isAuthenticated || !input.trim()} className="shrink-0 rounded-xl bg-accent-emerald p-3 text-white transition-opacity hover:opacity-90 disabled:opacity-40"><ArrowUp size={18}/></button>}
        </form>
        <p className="mt-2 px-1 text-center text-[11px] leading-relaxed text-text-muted">Cố vấn sử dụng AI và có thể mắc sai sót. Hãy kiểm tra thông tin trước khi quyết định.</p>
      </div>
    </section>}
    {source && <AccountDialog title={`Nguồn [${source.id}]`} onClose={() => setSource(null)} wide>
      <div className="space-y-4 p-6 pt-7"><p className="text-xs font-medium text-accent-emerald">{source.kind === 'DOCUMENT' ? 'Tài liệu tham khảo' : 'Dữ liệu từ hệ thống'}</p><h2 className="pr-7 text-lg font-semibold">{source.title}</h2><p className="whitespace-pre-wrap text-sm leading-relaxed text-text-secondary [overflow-wrap:anywhere]">{source.excerpt}</p>{safeUrl(source.url) && <a href={safeUrl(source.url)!} target="_blank" rel="noopener noreferrer" className="inline-block text-sm text-accent-emerald underline underline-offset-4">Mở nguồn gốc ↗</a>}</div>
    </AccountDialog>}
  </div>;
}
