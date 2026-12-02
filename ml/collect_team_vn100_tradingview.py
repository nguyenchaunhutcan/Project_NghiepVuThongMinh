"""Archive one full daily HOSE:VN100 series. Requires websocket-client.

This collects a fresh raw snapshot only, not a second per-provider price CSV.
To rebuild the frozen dataset use the existing archived response instead.
"""
import argparse
import hashlib
import json
import random
import re
import string
import time
from datetime import datetime, timezone
from pathlib import Path

import websocket

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True, help='New raw evidence directory')
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=False)
session = 'cs_' + ''.join(random.choices(string.ascii_lowercase, k=12))
messages = [
    ('set_auth_token', ['unauthorized_user_token']),
    ('chart_create_session', [session, '']),
    ('resolve_symbol', [session, 'symbol_1', '={"symbol":"HOSE:VN100","adjustment":"splits","session":"regular"}']),
    ('create_series', [session, 's1', 's1', 'symbol_1', 'D', 5000, '']),
]
url = 'wss://data.tradingview.com/socket.io/websocket?from=chart%2F'
connection = websocket.create_connection(url, origin='https://www.tradingview.com', timeout=10)
raw = ''
try:
    for method, params in messages:
        body = json.dumps({'m': method, 'p': params}, separators=(',', ':'))
        connection.send('~m~' + str(len(body)) + '~m~' + body)
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        chunk = connection.recv()
        raw += chunk
        if re.fullmatch(r'~m~\d+~m~~h~\d+', chunk):
            connection.send(chunk)
        if 'series_completed' in chunk:
            break
    assert 'series_completed' in raw, 'Incomplete series; do not publish this snapshot'
finally:
    connection.close()
(args.output / 'tradingview_raw.txt').write_text(raw)
(args.output / 'request.json').write_text(json.dumps(dict(url=url, messages=messages,
    downloaded_at=datetime.now(timezone.utc).isoformat(), raw_sha256=hashlib.sha256(raw.encode()).hexdigest()), indent=2))
print('Saved raw series to', args.output)
