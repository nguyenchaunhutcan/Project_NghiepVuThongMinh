import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Plus, Search } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { personalRequest, type KnowledgeSource } from '../../services/personalTools';
import { AccountDialog } from '../ui/AccountDialog';
import { accountInput, accountButton } from '../ui/PasswordField';
import { KNOWLEDGE_CONTENT_LIMIT, knowledgeDocumentError } from '../../utils/knowledgeDocumentPolicy';

export function KnowledgeLibrary() {
  const { isAuthenticated, user } = useAuth();
  const [adding, setAdding] = useState(false); const [busy, setBusy] = useState(false);
  const [documentContent, setDocumentContent] = useState('');
  const [error, setError] = useState(''); const [formError, setFormError] = useState(''); const [notice, setNotice] = useState('');
  const [query, setQuery] = useState(''); const [sources, setSources] = useState<KnowledgeSource[]>([]);
  const [searched, setSearched] = useState(false);
  const searchRequest = useRef<AbortController | null>(null);
  useEffect(() => { setSources([]); setQuery(''); setSearched(false); setAdding(false); setError(''); setNotice(''); return () => searchRequest.current?.abort(); }, [user?.id]);
  const search = async (event: FormEvent) => {
    event.preventDefault(); if (!query.trim()) return;
    searchRequest.current?.abort(); const controller = new AbortController(); searchRequest.current = controller;
    setBusy(true); setError(''); setNotice(''); setSources([]); setSearched(false);
    try {
      const result = await personalRequest<KnowledgeSource[]>(`knowledge/search?query=${encodeURIComponent(query.trim())}`, { signal: controller.signal });
      if (!Array.isArray(result)) throw new Error('Kết quả tìm kiếm chưa hợp lệ.');
      if (!controller.signal.aborted) { setSources(result); setSearched(true); }
    } catch (reason) { if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'Chưa tìm được tài liệu.'); }
    finally { if (!controller.signal.aborted) setBusy(false); }
  };
  const ingest = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); const form = new FormData(event.currentTarget);
    const payload = { title: String(form.get('title') ?? '').trim(), source: String(form.get('source') ?? '').trim(), content: String(form.get('content') ?? '').trim() };
    const validationError = knowledgeDocumentError(payload);
    if (validationError) { setFormError(validationError); return; }
    setBusy(true); setFormError(''); setNotice('');
    try { await personalRequest('knowledge/documents', { method: 'POST', body: payload }); setAdding(false); setNotice('Đã lưu tài liệu. Bạn có thể tìm nội dung hoặc hỏi Cố vấn.'); setSources([]); setSearched(false); }
    catch (reason) { setFormError(reason instanceof Error ? reason.message : 'Chưa lưu được tài liệu.'); }
    finally { setBusy(false); }
  };
  return <section className="space-y-5" aria-label="Tài liệu của bạn"><div className="flex flex-wrap items-start justify-between gap-4"><div><h2 className="text-base font-semibold">Tài liệu của bạn</h2><p className="mt-2 max-w-2xl text-sm leading-relaxed text-text-secondary">Lưu nội dung tham khảo để Cố vấn tìm khi trả lời. Tài liệu chỉ được tìm kiếm trong tài khoản của bạn. Cùng tên và nguồn sẽ cập nhật nội dung cũ.</p></div>{isAuthenticated && <button type="button" disabled={busy} onClick={() => { setFormError(''); setDocumentContent(''); setAdding(true); }} className="inline-flex items-center gap-2 rounded-lg bg-accent-emerald px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-50"><Plus size={16}/>Thêm tài liệu</button>}</div>
    {!isAuthenticated ? <p className="text-sm text-text-secondary">Đăng nhập để lưu và tìm tài liệu riêng.</p> : <>
      <form onSubmit={search} className="flex flex-col gap-3 sm:flex-row"><label className="flex flex-1 items-center gap-2 rounded-lg border border-border-subtle bg-surface-container-low px-3"><Search size={17} className="shrink-0 text-text-secondary"/><input aria-label="Tìm nội dung trong tài liệu" placeholder="Tìm nội dung hoặc nhập một câu hỏi..." required maxLength={2000} value={query} onChange={e => { searchRequest.current?.abort(); setBusy(false); setQuery(e.target.value); setSources([]); setSearched(false); setError(''); }} className="min-w-0 flex-1 bg-transparent py-3 text-sm outline-none"/></label><button type="submit" disabled={busy || !query.trim()} className={`${accountButton} sm:w-auto`}>{busy ? 'Đang tìm...' : 'Tìm trong tài liệu'}</button></form>
      {error && <p role="alert" className="text-sm text-accent-rose">{error}</p>}{notice && <p role="status" className="text-sm text-accent-emerald">{notice}</p>}
      {searched && !sources.length && <p className="text-sm text-text-secondary">Không tìm thấy nội dung phù hợp. Thử từ khóa khác hoặc thêm tài liệu.</p>}
      <div className="divide-y divide-border-subtle">{sources.map((source, i) => <article key={`${source.id}-${i}`} className="space-y-2 py-5"><h3 className="font-semibold break-words">{source.title}</h3><p className="text-xs text-text-secondary break-words">Nguồn: {source.source}</p><p className="whitespace-pre-wrap break-words text-sm leading-relaxed">{source.content}</p></article>)}</div>
    </>}
    {adding && <AccountDialog title="Thêm tài liệu" onClose={() => setAdding(false)} busy={busy} wide><div className="p-6 sm:p-8"><h2 className="pr-8 text-xl font-semibold">Thêm tài liệu</h2><p className="mt-2 text-sm text-text-secondary">Chỉ nhận văn bản thuần, tối đa 5.000 ký tự nội dung. Không nhập liên kết hoặc mã HTML vào tên, nguồn hay nội dung.</p><form onSubmit={ingest} className="mt-6 space-y-4"><fieldset disabled={busy} className="space-y-4"><label className="block space-y-2 text-sm"><span>Tên tài liệu</span><input name="title" required maxLength={120} className={accountInput}/></label><label className="block space-y-2 text-sm"><span>Nguồn tài liệu</span><input name="source" required maxLength={500} placeholder="Tên sách, tác giả hoặc ghi chú cá nhân" className={accountInput}/></label><label className="block space-y-2 text-sm"><span>Nội dung văn bản</span><textarea name="content" required maxLength={KNOWLEDGE_CONTENT_LIMIT} value={documentContent} onChange={event => setDocumentContent(event.target.value)} aria-describedby="knowledge-content-count" rows={7} className={accountInput}/><span id="knowledge-content-count" className="block text-xs text-text-secondary">{documentContent.length.toLocaleString('vi-VN')} / 5.000 ký tự</span></label></fieldset>{formError && <p role="alert" className="text-sm text-accent-rose">{formError}</p>}<div className="flex justify-end gap-3 border-t border-border-subtle pt-4"><button type="button" disabled={busy} onClick={() => setAdding(false)} className="rounded-lg border border-border-subtle px-4 py-2.5 text-sm">Hủy</button><button type="submit" disabled={busy} className={`${accountButton} sm:w-auto`}>{busy ? 'Đang lưu...' : 'Lưu tài liệu'}</button></div></form></div></AccountDialog>}
  </section>;
}
