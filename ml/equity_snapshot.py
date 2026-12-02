"""Explicit provider choice from saved responses; creates a NEW immutable snapshot."""
import argparse
import json
from pathlib import Path
import shutil
import pandas as pd
from equity_data import UNIVERSE, audit_frame, digest, save_json


def select_primary(source, output, provider):
    source, output = Path(source), Path(output)
    original = json.loads((source / 'manifest.json').read_text())
    output.mkdir(parents=True, exist_ok=False)
    (output / 'sources').mkdir()
    manifest = dict(original, parent_manifest_sha256=digest(source / 'manifest.json'),
                    explicit_primary_provider=provider, audits={}, csv_sha256={},
                    source_selection_reason='VCI returned HTTP 403; explicit KBS development snapshot, not cross-source verified')
    for ticker in UNIVERSE + ['VNINDEX']:
        key = f'{provider}_{ticker}'
        if key not in original['sources']:
            continue
        for ext in ['csv', 'json']:
            shutil.copy2(source / 'sources' / f'{key}.{ext}', output / 'sources' / f'{key}.{ext}')
        if digest(output / 'sources' / f'{key}.json') != original['sources'][key]['response_sha256']:
            raise ValueError(f'Source response changed: {key}')
        frame = pd.read_csv(source / 'sources' / f'{key}.csv', parse_dates=['Date'])
        manifest['audits'][ticker] = audit_frame(frame)
        frame.to_csv(output / f'{ticker}.csv', index=False)
        manifest['csv_sha256'][ticker] = digest(output / f'{ticker}.csv')
    manifest['sources'] = {k: v for k, v in original['sources'].items() if k.startswith(provider + '_')}
    save_json(output / 'manifest.json', manifest)
    print('Explicit provider:', provider, 'assets:', len(manifest['csv_sha256']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--provider', choices=['vci', 'kbs'], required=True)
    args = parser.parse_args()
    select_primary(args.source, args.output, args.provider)
