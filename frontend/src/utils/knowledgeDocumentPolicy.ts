export const KNOWLEDGE_CONTENT_LIMIT = 5000;

const link = /(?:\b(?:https?|ftp|file|mailto|javascript|data):|\b[a-z][a-z0-9+.-]*:\s*\/\/|\bwww\.|(?:[\p{L}\p{N}](?:[\p{L}\p{N}-]*[\p{L}\p{N}])?\.)+(?:[\p{L}]{2,63}|xn--[a-z0-9-]+)(?![\p{L}\p{N}-])|\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b|\blocalhost(?=[:/\s]|$)|!?\[[^\]\r\n]*\]\([^)]*\))/iu;
const html = /<\s*(?:\/?[a-z][^<>]*|![^<>]*)>/i;
const control = /[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f-\u009f]/u;

export function knowledgeDocumentError(document: { title: string; source: string; content: string }): string {
  for (const [field, text, limit] of [
    ['Tên tài liệu', document.title, 120],
    ['Nguồn tài liệu', document.source, 500],
    ['Nội dung', document.content, KNOWLEDGE_CONTENT_LIMIT],
  ] as const) {
    if (!text.trim()) return `${field} không được để trống.`;
    if (text.length > limit) return `${field} tối đa ${limit} ký tự.`;
    const visible = text.normalize('NFKC').replace(/\p{Cf}/gu, '').replace(/\u3002/g, '.');
    if (link.test(visible) || html.test(visible) || control.test(text)) {
      return `${field} chỉ nhận văn bản thuần, không chứa liên kết hoặc mã HTML.`;
    }
  }
  return '';
}
