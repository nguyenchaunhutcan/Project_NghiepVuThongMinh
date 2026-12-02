/** Browser-local preferences only; never shared between account IDs. */
export function watchlistKey(userId?: number | string) {
  return `equifolio_watchlist_v2:${userId == null ? 'guest' : userId}`;
}
export function parseWatchlist(raw: string | null): string[] {
  try {
    const value: unknown = JSON.parse(raw ?? '[]');
    if (!Array.isArray(value)) return [];
    return [...new Set(value.filter((v): v is string => typeof v === 'string' && /^[A-Z0-9]{2,12}$/.test(v)))].slice(0, 50);
  } catch { return []; }
}
export function searchStock(text: string) {
  return text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/đ/g, 'd').replace(/Đ/g, 'D').toLowerCase().trim();
}
