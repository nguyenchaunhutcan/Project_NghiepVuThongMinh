# Equity/ETF research pipeline

Status: **research only, not approved for production**. See `docs/KET_QUA_MODEL_CO_PHIEU_ETF_2026-10-23.md`.

## Environment

From the repository root:

```bash
docker build -f ml/Dockerfile.equity -t equifolio-equity-research ml
mkdir -p ml/reports/equity_v1
```

The environment pins installed package versions and includes `libgomp1` required by LightGBM. Limit training to two CPUs and 4 GB RAM when sharing the host with the application.

Example research run, using the existing immutable snapshot and a **new** output name:

```bash
docker run --rm --cpus=2 --memory=4g \
  --user "$(id -u):$(id -g)" \
  -v "$PWD:/workspace:ro" \
  -v "$PWD/ml/reports/equity_v1:/reports" \
  equifolio-equity-research ml/equity_research.py \
  --snapshot ml/data/research/equity_20261023_kbs_v1 \
  --output /reports/new_run
```

Output directories must not already exist. Existing snapshots/reports are never overwritten. A repeat with the current source is a new research revision; it does not retroactively replace the original run2 protocol/source snapshot.

Tests:

```bash
docker run --rm -v "$PWD:/workspace:ro" equifolio-equity-research \
  -m unittest discover -s ml -p test_equity_research.py -v
```

## Entry points

- `equity_data.py --output NEW_PATH --start YYYY-MM-DD --end YYYY-MM-DD`: save raw broker responses and manifests. End date must be before today. This collector uses VCI as primary and records provider errors explicitly.
- `equity_snapshot.py --source RAW_SNAPSHOT --output NEW_PATH --provider kbs`: explicit primary-provider selection from saved responses. No hidden fallback; the 2026-10-23 snapshot uses this because VCI returned HTTP 403.
- `equity_research.py --snapshot SNAPSHOT --output NEW_PATH`: freeze protocol, build causal features/labels, validate candidate families, lock candidate, evaluate chronological development periods, compare seeds and a lot-aware portfolio screen, export candidate ONNX.
- `equity_review.py --run RUN --snapshot SNAPSHOT --output NEW_PATH`: recalculate flat-score date coverage, ensure the corrected fold-selection denominator does not change the winner, and run post-training cost sensitivity. This is explicitly not a new holdout.
- `equity_predict.py --candidate ARTIFACT --snapshot SNAPSHOT --output NEW_PATH`: checksum-verified **offline** preview. No orders or production model writes.
- `java/EquityOnnxParity.java`: offline comparison with the exact ONNX Runtime JAR used by the backend. Arguments: directory containing ONNX models and matching `*_parity.csv` fixtures. Compile/run using Java 21 and that runtime JAR.

## Interpretation

The target is next-open to open 20 sessions later, minus the matching index return. It is not a probability. Ranking models use an inner temporal calibration split to express score in excess-return units; this mapping also requires empirical quality validation.

Feature-ready prediction rows are not filtered using future labels. Missing labels are reported. Portfolio screen candidate selection uses signal-date features; a missing future valuation fails the entire block and blocks promotion, rather than quietly dropping the failing asset.

`production_eligible=false` is deliberate. Broker agreement, corporate-action adjustment verification, an untouched forward holdout, and certified execution assumptions are still missing. ONNX parity proves technical consistency, not prediction quality.

Artifact contracts include feature order, model hashes, horizon, supported universe, training label boundary, input/output names and offline Java parity evidence. Keep fixtures, contract, input manifest, package lock and original protocol with the model.

## Isolated v2/adaptive continuation

All following commands use the same Docker image and a new output directory. None writes backend resources or the existing market-regime model.

- `equity_crosscheck.py --snapshot SNAPSHOT --output NEW_PATH`: download DNSE/VNDIRECT evidence, with explicit thousand-VND price conversion.
- `equity_crosscheck_replay.py --snapshot SNAPSHOT --evidence EVIDENCE --output NEW_PATH`: exclude ambiguous duplicate secondary bars only from comparison, retaining raw evidence.
- `equity_source_resolution.py --snapshot SNAPSHOT --evidence EVIDENCE --output NEW_PATH`: record corroboration/review decisions without changing canonical prices.
- `equity_v2.py --snapshot SNAPSHOT --output NEW_PATH`: causal as-of feature marks, cross-sectional features and bounded tree-model comparison.
- `equity_adaptive.py --snapshot SNAPSHOT --output NEW_PATH`: bounded rolling Ridge comparison with 20-session refits and strict label maturity at every refit boundary.
- `equity_execution.py`: daily research ledger with settled cash, unsettled proceeds, share locks, lot rounding and missing-session marks. This is not certification of exchange execution assumptions.
- `equity_forward.py collect --day YYYY-MM-DD --output NEW_PATH`: collect a completed same-day weekday snapshot after 16:00 local time.
- `equity_forward.py publish --snapshot SNAPSHOT --selected LOCKED_MODEL_JSON --output NEW_PATH`: fit the locked adaptive configuration and record an immutable **paper** ranking forecast after that completed session. Rejects backdating/stale feature dates.
- `equity_forward.py grade --record FORECAST_JSON --snapshot LATER_SNAPSHOT --output NEW_PATH`: return WAITING until 21 future opens (20 return intervals), then grade one cohort without claiming deployment approval.

Run all current equity tests with `-m unittest discover -s ml -p 'test_equity*.py' -v`.

Latest continuation report: `docs/TIEN_DO_MODEL_CO_PHIEU_ETF_V2_2026-10-23.md`. A paper forecast is saved locally; no daily cron/job has been installed. Both validation allocation searches retained a zero ML tilt, so the application allocation and market-regime model remain unchanged.

## Website reference preview

The October 24 UI integration exposes the immutable October 23 paper ranking as a **reference snapshot**, not an approved ML allocation. `python3 frontend/scripts/publish-equity-ranking.py` verifies the forecast flags and ONNX hash before generating the public JSON. The new screen uses the existing historical optimizer for its separate allocation scenario. No runtime model, trade execution, or daily forecast scheduler is installed by this frontend integration. See `docs/WEB_TOI_UU_CO_PHIEU_ETF_2026-10-24.md`.

## October 24 V3 continuation

`equity_v3.py` performs eight fixed rolling-feature challengers against the retained adaptive Ridge. `equity_v3_cohorts.py` performs four fixed separate stock/ETF-head challengers with no validation cohort regression allowed. Both protocols are written before fitting; existing periods are explicitly exposed development history. Both retained the old baseline on the October 23 completed-session snapshot.

`equity_v3_execution.py` is an isolated capital-parameterized copy of the older ledger. Its default output is regression-tested against the old implementation. `equity_capital_review.py --snapshot SNAPSHOT --predictions CSV --output NEW_PATH` checks fixed 100M/300M/1B capital without selecting a capital or modifying the model policy. Round-lot cash drag materially affects equal-weight comparisons; these simulations still do not certify actual opening-price execution, price adjustment or settlement assumptions.

All scripts require a fresh output directory and leave market-regime resources and website scores untouched. Detailed results and reproducible command: `docs/TIEN_DO_MODEL_CO_PHIEU_ETF_V3_2026-10-24.md`. There are now 34 equity integrity tests.
