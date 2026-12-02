"""Diagnostic only: isolate round-lot capital effects without model/policy tuning."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
from equity_data import load_snapshot, digest, save_json
from equity_v3_execution import daily_screen

CAPITALS = [100_000_000., 300_000_000., 1_000_000_000.]
SCOPES = [('full', None), ('user_example', ['FPT', 'HPG', 'TCB', 'MBB', 'VNM', 'E1VFVN30'])]

def run(snapshot, predictions, output):
    output = Path(output); output.mkdir(parents=True, exist_ok=False)
    save_json(output / 'protocol.json', dict(mode='CAPITAL_DIAGNOSTIC_NOT_POLICY_SELECTION',
        created_at=datetime.now(timezone.utc).isoformat(), capital=CAPITALS, blends=[0., .5], scopes=SCOPES,
        source_sha256=digest(__file__), ledger_sha256=digest(Path(__file__).parent / 'equity_v3_execution.py'),
        predictions_sha256=digest(predictions), snapshot_sha256=digest(Path(snapshot) / 'manifest.json'),
        model_policy_changes_allowed=False, production_eligible=False,
        interpretation='Cash underinvestment and lot rounding can affect comparisons. No new skill or best capital is selected.'))
    (output / 'source.py').write_bytes(Path(__file__).read_bytes())
    (output / 'ledger.py').write_bytes((Path(__file__).parent / 'equity_v3_execution.py').read_bytes())
    frames, _ = load_snapshot(snapshot)
    market = frames['VNINDEX']; calendar = market.index[(market.Volume > 0) & (market.index.day_of_week < 5)]
    rows = pd.read_csv(predictions, parse_dates=['date', 'label_end', 'entry_date'])
    results = []
    for scope, subset in SCOPES:
        for capital in CAPITALS:
            for blend in [0., .5]:
                result = daily_screen(rows, frames, calendar, blend=blend, subset=subset, starting_cash=capital)
                curve = pd.DataFrame(result['curve'])
                for strategy, values in result['metrics'].items():
                    values['mean_settled_cash_fraction'] = float((curve[strategy + '_cash'] / curve[strategy]).mean())
                    values['terminal_settled_cash_fraction'] = float(values['terminal_cash'] / curve[strategy].iloc[-1])
                results.append(dict(scope=scope, capital=capital, blend=blend, metrics=result['metrics']))
                save_json(output / 'results.json', results)
                print('CAPITAL', scope, capital, blend, 'model', result['metrics']['model']['total_return'],
                      'equal_mean_cash', result['metrics']['equal']['mean_settled_cash_fraction'], flush=True)
    save_json(output / 'report.json', dict(status='DIAGNOSTIC_ONLY', results=results, production_eligible=False,
        no_capital_or_policy_selected=True, market_regime_changed=False,
        limitations=['Same exposed history', 'Unverified provider adjustment', 'Uncertified execution assumptions']))

if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('--snapshot', type=Path, required=True); p.add_argument('--predictions', type=Path, required=True); p.add_argument('--output', type=Path, required=True)
    a = p.parse_args(); run(a.snapshot, a.predictions, a.output)
