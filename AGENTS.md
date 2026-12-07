# Assessment repository boundaries

- The assessment entry point is `reproduce.py`. Its frozen input ends on 2026-11-03.
- Preserve `dissertation_frozen.csv` byte-for-byte; validate its SHA-256 before claiming reproduction.
- Do not silently refresh data, substitute a provider, or change signal definitions or SVR parameters.
- Never run `update_v2_data.py`, daily-update launchers, trading, email, or notification code for assessment.
- Run `python -B -m unittest test_assessment -v` and then `python -B reproduce.py`.
- Never overwrite an existing experiment output. Generated models are local; do not load untrusted joblib files.
- No credentials, signatures, student forms, private email addresses or machine paths in public reports.
- The `tests/` directory is the earlier operational test suite and may require separately excluded historical fixtures. Do not present it as the current self-contained assessment test suite.
- Retain negative results and limitations. The additional yield features did not improve reserved-period MAE in the frozen experiment.
- A successful retrospective reproduction is not a proof of real-time data availability, causal prediction or executable trading returns.
