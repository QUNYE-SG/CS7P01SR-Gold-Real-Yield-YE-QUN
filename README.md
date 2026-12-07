# Gold and US Ten-Year Real Yield Signal System

**CS7P01SR dissertation assessment — YE QUN**

This repository supports *Design and Historical Evaluation of a Gold and US Ten-Year Real Yield Signal System*. It contains two separate retrospective studies: a transparent rule-based historical signal analysis and an independent support vector regression (SVR) experiment testing whether lagged real-yield features add predictive value to gold-price features.

The assessment entry point is **`reproduce.py`**. It is fully offline after dependency installation: no Interactive Brokers/TWS connection, FRED API key, live quote, email service or paid subscription is needed. It does not update the operational system. The dissertation is submitted separately; signed student/supervision/ethics forms are deliberately not included here.

## Quick start (Python 3.12)

Download the repository using **Code → Download ZIP**, extract it, and open a terminal in the extracted folder; alternatively clone this repository. Do not run from inside the ZIP archive.

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -B -m unittest test_assessment -v
.\.venv\Scripts\python.exe -B reproduce.py
```

macOS/Linux (with Python 3.12 installed):

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -B -m unittest test_assessment -v
.venv/bin/python -B reproduce.py
```

All five scientific dependencies, including transitive dependencies, are pinned exactly in `requirements.txt`: NumPy 2.3.5, SciPy 1.16.3, scikit-learn 1.8.0, joblib 1.5.3 and threadpoolctl 3.6.0. Python 3.12.14 was used for the original frozen experiment. Do not install unrelated packages into this environment.

For the rule-based study alone, no third-party packages are required:

```sh
python -B reproduce.py --historical-only
```

After setup, Windows users can also double-click `RUN_ASSESSMENT.bat`. Each run uses a new timestamped directory under `output/`. An explicit `--output NEW_DIRECTORY` is supported; existing results are never overwritten. A missing or changed frozen input causes an error, not a silent fallback or a misleading “no signal” result.

## What is reproduced?

| Component | Input/method | Expected evidence |
|---|---|---|
| Historical rules | A+B candidates, five-session spacing, correlation thresholds ±0.80; both extreme groups at horizons 1–10 | All 20 combinations, 330 common complete A+B events, including 16 positive and 31 negative extreme events |
| SVR comparison | Seven price features versus seven price plus three lagged yield features; zero and training-mean baselines | 32 model/period metric records, 2,842 usable samples, 733 reserved-period samples |
| Independent verification | Reconstruct MAE/RMSE and selected feature vectors/predictions; compare to frozen reference results | `independent_verification.json`, `verification.json` |
| Uncertainty | Paired circular 20-row block bootstrap, 2,000 draws, seed 20261104 | Two paired MAE-difference intervals |

Main outputs in `output/<run>/`:

- `historical/research_dashboard_en.html`: English interactive historical dashboard. Open locally in a browser; corresponding Chinese and presentation pages are also generated.
- `historical/ranking_20.csv`: all historical strategy combinations.
- `historical/signal_details.csv`: per-event entry/exit results.
- `svr/metrics.csv`, `svr/fit_periods.csv`, `svr/paired_uncertainty.json`: model results and boundaries.
- `verification.json`: final pass report; full runs check historical counts/proportions, model metrics, uncertainty and independently reconstructed predictions.
- Models and row-level predictions remain local generated outputs. The legacy `PRIVATE_` output prefix is retained for compatibility; it does not indicate that the publicly provided frozen input is hidden.

## Frozen data and provenance

`dissertation_frozen.csv` is the owner-approved public research snapshot: **2,863 rows, 2015-10-02 through 2026-11-03**. It is not current market data.

SHA-256:

```text
a2ce326893b0bf90d914adc00d82b6cf6aeee0da03ff23060ee57343b1dca3da
```

Before 2026-10-02, historical gold prices/correlation originate from the TradingView/OANDA export. From the source switch, gold OHLC uses IBKR XAUUSD MIDPOINT and real yield uses FRED DFII10. The snapshot retains provider/source and observation-date columns where available; earlier exported rows do not contain a complete release-date audit. The historical correlation series preserves the original pre-switch exported indicator rather than pretending to recompute all history from one uniform provider. MIDPOINT is not an executable bid/ask price. DFII10 is a real yield, not the nominal US ten-year Treasury yield.

The older root `market_data_pine5_raw_recalc_preview.csv` is an earlier operational export, **not** the dissertation input. The assessment runner never substitutes it for `dissertation_frozen.csv`. Blank yield cells in the frozen historical experiment are past-only forward-filled under the original protocol; a carried value is not a newly published daily observation. This retrospective protocol is deliberately kept separate from later, stricter daily monitoring rules.

Underlying market series remain subject to their providers' terms. Inclusion here records the research owner's publication instruction, not a new licence or warranty for third-party market data. No claim is made that mixed-source history is point-in-time/vintage-clean.

## Methods and result interpretation

Historical A: real yield is higher than five gold sessions earlier. B: gold close is above the lowest close in the preceding five sessions. A+B candidates are spaced by at least five sessions **before** correlation classification. Positive/negative extreme thresholds are inclusive at +0.80/-0.80. All horizons share events with a complete ten-session forward window. Entry is next-session open; exit is the Nth following session's close. A win means exit exceeds entry, before costs. Historical proportions are not calibrated forecasts or guaranteed future probabilities.

SVR predicts `100 * log(next close / next open)`, in percentage points. Feature/target scalers are fit only on training rows. Development evaluation covers 2020–2023; the reserved 2024–2026 model is fit only before 2024 and is not refit using reserved labels. Parameters are fixed (RBF, C=1, epsilon=0.1, gamma=scale). Yield features use a two-gold-row lag, **an assumption rather than proof of release-time availability**.

The frozen reserved-period MAE is approximately **0.953056** for price-only SVR and **0.963073** for price-plus-yield SVR. The additional yield features therefore **did not improve MAE**: full minus price-only is +0.010017 percentage points, with a descriptive 95% block-bootstrap interval approximately [-0.006869, +0.027869]. This negative finding is retained.

These are exploratory retrospective evaluations using previously inspected history, not an untouched prospective holdout. There is no trading-cost model, causal claim, live execution or claim of general model superiority.

## Repository map and legacy operational code

| Files | Role |
|---|---|
| `reproduce.py`, `test_assessment.py`, `RUN_ASSESSMENT.bat` | Self-contained offline assessment path |
| `svr_experiment.py`, `verify_svr.py` | Frozen independent model experiment and reconstruction |
| `analysis.py`, `build_top2_package.py`, `v2_*.py` | Historical rules, rankings and bilingual dashboards |
| `dissertation_frozen.csv`, `expected_*.csv`, `expected_uncertainty.json` | Input and frozen comparison evidence |
| `requirements.txt`, `.python-version`, `AGENTS.md` | Reproducible environment and maintenance boundaries |
| `update_v2_data.py`, daily-update launchers, notification modules, `app.py`, `tests/` | Preserved earlier operational prototype, **not the assessment entry point** |

Do not use `RUN_DAILY_UPDATE.bat` for assessment. The earlier operational `tests/` suite requires excluded legacy fixtures; it is not claimed to be the self-contained assessment suite. Use the explicit `test_assessment` command above. Environment/account credentials must never be committed. Generated joblib files must not be loaded from untrusted sources.

## 中文说明

本仓库用于论文历史复现，不是日常最新行情系统。使用 Python 3.12，按上面的命令安装固定依赖，再运行 `test_assessment` 和 `reproduce.py`。冻结数据截至 2026 年 11 月 3 日；若数据缺失或哈希不符，程序会明确报错，不会沿用其他文件或假装“无信号”。运行成功后打开 `output/<本次运行>/historical/research_dashboard.html` 查看中文页面。论文签名、导师指导表、账户和密钥不公开。

## Verification on 7 December 2026

Installed the pinned requirements into a new isolated Windows virtual environment (Python 3.12.16); `pip check` reported no broken requirements. All **8 assessment tests passed**. A complete offline run matched **20 historical combinations, 152 metric values and 6 bootstrap values** to the saved frozen references. A separate reconstruction passed **94 metric/prediction checks**. See `ASSESSMENT_VERIFICATION.json` for the machine-readable result and `ASSESSMENT_MANIFEST.json` for the published file hashes. These checks verify reproducibility, not methodological superiority or historical release-time availability. The legacy operational test suite was not rerun as part of this assessment verification.
