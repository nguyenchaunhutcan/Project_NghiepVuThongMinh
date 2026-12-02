"""Transparent post-training development review; never promotes a model."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from equity_data import load_snapshot, digest, save_json
from equity_research import make_panel, prediction_metrics, portfolio_screen, block_interval


def review(run, snapshot, output):
    run, output = Path(run), Path(output)
    output.mkdir(parents=True, exist_ok=False)
    frame = pd.read_csv(run / 'development_predictions.csv', parse_dates=['date', 'label_end', 'entry_date'])
    report = json.loads((run / 'report.json').read_text())
    frames, manifest = load_snapshot(snapshot)
    _, calendar, _ = make_panel(frames)
    protocol = dict(mode='POST_TRAINING_DEVELOPMENT_REVIEW', prediction_sha256=digest(run / 'development_predictions.csv'),
        original_report_sha256=digest(run / 'report.json'), evaluator_sha256=digest(__file__),
        pipeline_sha256=digest(Path(__file__).with_name('equity_research.py')),
        correction='Constant-score dates count as zero IC; zero-ranked folds are not omitted',
        costs=[1., 1.5, 2.], costs_status='post-training sensitivity, not a new untouched test',
        production_eligible=False)
    save_json(output / 'protocol.json', protocol)
    corrected = []
    for start, group in frame.groupby('split_start'):
        corrected.append(dict(start=str(start), all=prediction_metrics(group),
            stocks=prediction_metrics(group.loc[group.is_etf.eq(0)]), etfs=prediction_metrics(group.loc[group.is_etf.eq(1)])))
    trials = json.loads((run / 'trials.json').read_text())
    for trial in trials:
        trial['all_fold_ic'] = float(np.mean([m['rank_ic'] or 0. for m in trial['validation']]))
    best = max(trials, key=lambda t: t['all_fold_ic'])
    # Refuse to reuse a model if correcting the selection denominator changes the winner.
    same = (best['id'], best['separate']) == (report['selected']['id'], report['selected']['separate'])
    outcomes = []
    for multiplier in protocol['costs']:
        screen = portfolio_screen(frame, frames, calendar, cost_multiplier=multiplier)
        if screen['curve']:
            curve = pd.DataFrame(screen.pop('curve')).drop_duplicates('date', keep='last').set_index('date')
            curve.to_csv(output / f'nav_cost_{multiplier}.csv')
            for strategy, metrics in screen['metrics'].items():
                daily = curve[strategy].pct_change().dropna()
                metrics['annual_volatility_observed_opens'] = float(daily.std() * np.sqrt(252))
                metrics['sharpe_zero_rf_observed_opens'] = float(daily.mean() / daily.std() * np.sqrt(252)) if daily.std() > 0 else None
                metrics['warning'] = 'Observed opens only; missing blocks prevent complete return-path interpretation'
        screen['period_advantage_95pct'] = {base: block_interval([p['model'] - p[base] for p in screen['periods']]) for base in ['equal', 'historical']}
        outcomes.append(dict(cost_multiplier=multiplier, screen=screen))
    # A leakage/metadata-safe artifact may still have no economic advantage.
    quality = dict(status='NOT_APPROVED', production_eligible=False, selection_unchanged_after_denominator_fix=same,
        corrected_development_metrics=corrected, cost_sensitivity=outcomes,
        failed_gates=report['failed_gates'] + ['Paired screening interval is not strictly positive against both required baselines'],
        independent_holdout=False, source_adjustment_verified=False, tradability_certified=False)
    save_json(output / 'review.json', quality)
    print(json.dumps(dict(status=quality['status'], selection_unchanged=same,
         positive_ic_folds=sum(f['all']['rank_ic'] > 0 for f in corrected), folds=len(corrected))))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--run', type=Path, required=True)
    p.add_argument('--snapshot', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    review(a.run, a.snapshot, a.output)
