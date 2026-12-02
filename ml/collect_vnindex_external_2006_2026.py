"""Download and cache external macro, valuation, and financial news data (2005-2026).

Saves to ml/data/external_2006_2026/ without altering existing frozen datasets.
"""
from __future__ import annotations

import datetime
import gzip
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / 'data/external_2006_2026'
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
}

YAHOO_SYMBOLS = {
    'SP500': '%5EGSPC',
    'VIX': '%5EVIX',
    'US10Y': '%5ETNX',
    'DXY': 'DX-Y.NYB',
    'OIL': 'CL=F',
    'GOLD': 'GC=F',
    'EEM': 'EEM',
    'USDVND': 'VND=X',
}

VND_RATIOS = [
    'PRICE_TO_EARNINGS',
    'PRICE_TO_BOOK',
    'DIVIDEND_YIELD',
    'PRICE_TO_SALES',
    'OVER_MA50D_PCT_CR',
    'OVER_MA200D_PCT_CR',
    'NMVALUE_AVG_CR_1M',
    'NMVALUE_AVG_CR_1Y',
]


def fetch_yahoo_series(name: str, symbol: str) -> pd.DataFrame:
    url = (
        f'https://query1.finance.yahoo.com/v8/finance/chart/{symbol}'
        f'?period1=1104537600&period2=1793491200&interval=1d'
    )
    for attempt in range(3):
        try:
            r = requests.get(url, headers=HEADERS, timeout=20)
            r.raise_for_status()
            res = r.json()['chart']['result'][0]
            ts = res['timestamp']
            quote = res['indicators']['quote'][0]
            dates = [
                datetime.datetime.fromtimestamp(t, tz=datetime.timezone.utc).strftime('%Y-%m-%d')
                for t in ts
            ]
            df = pd.DataFrame({
                'Date': pd.to_datetime(dates),
                f'{name}_Close': pd.to_numeric(quote.get('close', []), errors='coerce'),
                f'{name}_High': pd.to_numeric(quote.get('high', []), errors='coerce'),
                f'{name}_Low': pd.to_numeric(quote.get('low', []), errors='coerce'),
            })
            df = df.dropna(subset=[f'{name}_Close']).drop_duplicates('Date').sort_values('Date')
            df = df[df[f'{name}_Close'] > 0].reset_index(drop=True)
            print(f'[Yahoo] {name}: {len(df)} rows ({df.Date.min().date()} -> {df.Date.max().date()})', flush=True)
            return df
        except Exception as e:
            if attempt == 2:
                print(f'[Yahoo] {name} FAILED: {e}', flush=True)
                return pd.DataFrame()
            time.sleep(1 + attempt)
    return pd.DataFrame()


def fetch_vnd_ratios() -> pd.DataFrame:
    frames = []
    for rc in VND_RATIOS:
        url = f'https://api-finfo.vndirect.com.vn/v4/ratios?q=code:VNINDEX~ratioCode:{rc}&size=10000'
        for attempt in range(3):
            try:
                r = requests.get(url, headers=HEADERS, timeout=20)
                r.raise_for_status()
                data = r.json().get('data', [])
                if data:
                    df = pd.DataFrame([
                        {'Date': pd.to_datetime(x['reportDate']), f'vnd_{rc.lower()}': float(x['value'])}
                        for x in data if x.get('value') is not None and np.isfinite(float(x['value']))
                    ])
                    df = df.drop_duplicates('Date').sort_values('Date')
                    frames.append(df.set_index('Date'))
                    print(f'[VND Ratio] {rc}: {len(df)} rows ({df.Date.min().date()} -> {df.Date.max().date()})', flush=True)
                break
            except Exception as e:
                if attempt == 2:
                    print(f'[VND Ratio] {rc} FAILED: {e}', flush=True)
                time.sleep(1 + attempt)
    if not frames:
        return pd.DataFrame()
    out = pd.concat(frames, axis=1).sort_index()
    out.index.name = 'Date'
    return out.reset_index()


def fetch_news_group(group: str, max_pages: int = 35) -> list[dict]:
    items = []
    def fetch_page(page: int) -> list[dict]:
        url = (
            f'https://api-finfo.vndirect.com.vn/v4/news'
            f'?q=locale:VN~newsGroup:{group}&size=100&page={page}&sort=newsDate:desc'
        )
        for attempt in range(3):
            try:
                r = requests.get(url, headers=HEADERS, timeout=15)
                if r.status_code == 200:
                    data = r.json().get('data', [])
                    return [
                        {
                            'newsDate': x.get('newsDate', ''),
                            'newsTime': x.get('newsTime', ''),
                            'newsGroup': x.get('newsGroup', ''),
                            'newsType': x.get('newsType', ''),
                            'tagCodes': x.get('tagCodes', ''),
                            'newsTitle': x.get('newsTitle', ''),
                            'newsAbstract': x.get('newsAbstract', ''),
                        }
                        for x in data
                    ]
            except Exception:
                time.sleep(0.5 * (attempt + 1))
        return []

    first = fetch_page(1)
    if not first:
        return []
    items.extend(first)
    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = {pool.submit(fetch_page, p): p for p in range(2, max_pages + 1)}
        for fut in as_completed(futs):
            res = fut.result()
            if res:
                items.extend(res)
    print(f'[VND News] {group}: fetched {len(items)} articles', flush=True)
    return items


def score_vietnamese_financial_sentiment(df_news: pd.DataFrame) -> pd.DataFrame:
    """Compute daily lexicon-based sentiment and news volume strictly before/at market close."""
    pos_words = [
        'tăng', 'tích cực', 'khởi sắc', 'bứt phá', 'hồi phục', 'phục hồi', 'vượt đỉnh',
        'kỷ lục', 'lạc quan', 'hấp dẫn', 'mua ròng', 'hỗ trợ', 'động lực', 'tăng trưởng',
        'lợi nhuận tăng', 'vượt kế hoạch', 'khả quan', 'dòng tiền vào', 'nâng hạng',
        'hạ lãi suất', 'nới lỏng', 'thặng dư', 'bùng nổ', 'sôi động', 'xanh', 'tím',
    ]
    neg_words = [
        'giảm', 'lao dốc', 'bán tháo', 'áp lực', 'rủi ro', 'tiêu cực', 'thận trọng',
        'bán ròng', 'thủng', 'đỏ lửa', 'sụt giảm', 'suy thoái', 'lạm phát', 'tăng lãi suất',
        'thắt chặt', 'khó khăn', 'thua lỗ', 'nợ xấu', 'bắt bớ', 'khởi tố', 'vi phạm',
        'cảnh báo', 'giải chấp', 'call margin', 'bi quan', 'căng thẳng', 'chiến tranh',
        'suy yếu', 'chững lại', 'mất mốc', 'điều chỉnh', 'rung lắc',
    ]
    records = []
    for row in df_news.itertuples():
        dt_str = str(row.newsDate).strip()[:10]
        if not dt_str:
            continue
        try:
            dt = pd.Timestamp(dt_str)
        except Exception:
            continue
        # If news published after 15:00, shift effective date to next calendar day to prevent lookahead
        tm_str = str(row.newsTime).strip()
        if len(tm_str) >= 5 and tm_str[:2].isdigit():
            hour = int(tm_str[:2])
            if hour >= 15:
                dt = dt + pd.Timedelta(days=1)
        text = (str(row.newsTitle) + ' ' + str(row.newsAbstract)).lower()
        p_cnt = sum(1 for w in pos_words if w in text)
        n_cnt = sum(1 for w in neg_words if w in text)
        is_daily = 1 if row.newsGroup == 'daily_report' else 0
        is_analytic = 1 if row.newsGroup == 'analytic_report' else 0
        records.append({
            'Date': dt,
            'pos': p_cnt,
            'neg': n_cnt,
            'net': p_cnt - n_cnt,
            'is_daily': is_daily,
            'is_analytic': is_analytic,
            'daily_net': (p_cnt - n_cnt) if is_daily else 0,
        })
    if not records:
        return pd.DataFrame(columns=['Date'])
    rdf = pd.DataFrame(records)
    daily = rdf.groupby('Date', as_index=False).agg(
        news_count=('net', 'count'),
        news_pos_sum=('pos', 'sum'),
        news_neg_sum=('neg', 'sum'),
        news_net_sum=('net', 'sum'),
        news_net_mean=('net', 'mean'),
        daily_report_net=('daily_net', 'sum'),
        analytic_count=('is_analytic', 'sum'),
    )
    daily['news_bull_ratio'] = (daily['news_pos_sum'] + 1.0) / (daily['news_pos_sum'] + daily['news_neg_sum'] + 2.0)
    return daily.sort_values('Date').reset_index(drop=True)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # 1. Yahoo Global Macro
    macro_frames = []
    for name, sym in YAHOO_SYMBOLS.items():
        df = fetch_yahoo_series(name, sym)
        if not df.empty:
            df.to_csv(OUT_DIR / f'yahoo_{name}.csv', index=False)
            macro_frames.append(df.set_index('Date'))
    if macro_frames:
        merged_macro = pd.concat(macro_frames, axis=1).sort_index()
        merged_macro.index.name = 'Date'
        merged_macro.reset_index().to_csv(OUT_DIR / 'global_macro_daily.csv', index=False)

    # 2. VNDirect Ratios
    ratios_df = fetch_vnd_ratios()
    if not ratios_df.empty:
        ratios_df.to_csv(OUT_DIR / 'vnd_vnindex_ratios.csv', index=False)

    # 3. VNDirect News
    all_news = []
    for grp, pages in [
        ('daily_report', 20),
        ('analytic_report', 30),
        ('macro_news', 60),
        ('stock_news', 40),
        ('company_news', 40),
    ]:
        all_news.extend(fetch_news_group(grp, max_pages=pages))

    if all_news:
        news_df = pd.DataFrame(all_news).drop_duplicates(subset=['newsDate', 'newsTitle'])
        with gzip.open(OUT_DIR / 'vnd_news_archive.json.gz', 'wt', encoding='utf-8') as f:
            json.dump(news_df.to_dict(orient='records'), f, ensure_ascii=False)
        sent_df = score_vietnamese_financial_sentiment(news_df)
        sent_df.to_csv(OUT_DIR / 'vnd_news_sentiment_daily.csv', index=False)
        print(f'[News Sentiment] {len(sent_df)} daily rows ({sent_df.Date.min().date()} -> {sent_df.Date.max().date()})', flush=True)


if __name__ == '__main__':
    main()
