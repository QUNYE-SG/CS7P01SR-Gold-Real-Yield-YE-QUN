"""Offline dissertation reproduction; never updates the live market system."""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata
import json
import math
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
DATA_SHA256 = 'a2ce326893b0bf90d914adc00d82b6cf6aeee0da03ff23060ee57343b1dca3da'


def read_csv(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def validate_snapshot(path):
    path = Path(path)
    if not path.is_file():
        raise ValueError(f'Frozen dissertation input is missing: {path.name}')
    if hashlib.sha256(path.read_bytes()).hexdigest() != DATA_SHA256:
        raise ValueError('Input SHA-256 differs from the dissertation freeze. No fallback or data refresh is permitted.')
    rows = read_csv(path)
    dates = [r['time'] for r in rows]
    if len(rows) != 2863 or dates[0] != '2015-10-02' or dates[-1] != '2026-11-03':
        raise ValueError('Unexpected frozen date range or row count.')
    if dates != sorted(set(dates)):
        raise ValueError('Input dates must be unique and increasing.')
    return rows


def verify_historical(actual, expected_path):
    expected = {(r['group'], int(r['horizon'])): r for r in read_csv(expected_path)}
    if len(actual) != 20 or len(expected) != 20:
        raise ValueError('Expected all 20 historical combinations.')
    for row in actual:
        old = expected[(row['group'], int(row['horizon']))]
        if row['wins'] != int(old['wins']) or row['sample_count'] != int(old['n']):
            raise ValueError(f'Historical count mismatch: {old}')
        if not math.isclose(row['win_probability'], float(old['win_proportion']), abs_tol=1e-12):
            raise ValueError('Historical win proportion mismatch.')
    return 20


def verify_metrics(actual_path, expected_path):
    actual = read_csv(actual_path)
    expected = {(r['period'], r['model']): r for r in read_csv(expected_path)}
    if len(actual) != 32 or len(expected) != 32:
        raise ValueError('Expected 32 model/period records.')
    checks = 0
    for row in actual:
        old = expected[(row['period'], row['model'])]
        if int(row['n']) != int(old['n']):
            raise ValueError('SVR sample count mismatch.')
        for field in ('mae', 'rmse', 'direction_accuracy', 'actual_mean', 'mean_prediction'):
            if old[field] == '':
                if row[field] != '':
                    raise ValueError('Unexpected directional accuracy for zero baseline.')
                continue
            if not math.isclose(float(row[field]), float(old[field]), rel_tol=1e-9, abs_tol=1e-9):
                raise ValueError(f'SVR mismatch: {row["period"]}/{row["model"]}/{field}')
            checks += 1
    return checks


def verify_uncertainty(actual_path, expected_path):
    actual = json.loads(Path(actual_path).read_text(encoding='utf-8'))
    expected = json.loads(Path(expected_path).read_text(encoding='utf-8'))
    if len(actual) != 2 or len(expected) != 2:
        raise ValueError('Expected two paired bootstrap comparisons.')
    for row, old in zip(actual, expected):
        if row['comparator'] != old['comparator']:
            raise ValueError('Bootstrap comparator mismatch.')
        for field in ('mean_mae_difference', 'lower', 'upper'):
            if not math.isclose(row[field], old[field], rel_tol=1e-9, abs_tol=1e-9):
                raise ValueError(f'Bootstrap mismatch: {field}')
    return 6


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, default=ROOT / 'dissertation_frozen.csv')
    parser.add_argument('--output', type=Path, help='New output directory; existing results are never overwritten.')
    parser.add_argument('--historical-only', action='store_true', help='Standard-library historical reproduction without scientific packages.')
    args = parser.parse_args()
    validate_snapshot(args.data)
    if not args.historical_only:
        for name, version in [('numpy', '2.3.5'), ('scipy', '1.16.3'), ('scikit-learn', '1.8.0'),
                              ('joblib', '1.5.3'), ('threadpoolctl', '3.6.0')]:
            try:
                installed = importlib.metadata.version(name)
            except importlib.metadata.PackageNotFoundError:
                raise ValueError(f'Missing dependency {name}. Install requirements.txt in this Python environment.') from None
            if installed != version:
                raise ValueError(f'{name}: expected {version}, found {installed}. Install requirements.txt.')
    from analysis import load_data
    from build_top2_package import build_package, calculate_rankings
    rows = load_data(args.data)
    rankings, _, metadata = calculate_rankings(rows)
    historical_checks = verify_historical(rankings, ROOT / 'expected_historical_20.csv')
    output = (args.output or ROOT / 'output' / datetime.now(timezone.utc).strftime('assessment_%Y%m%dT%H%M%S_%fZ')).resolve()
    if output.exists():
        raise ValueError('Output already exists; choose a new directory to preserve previous results.')
    output.mkdir(parents=True)
    build_package(args.data.resolve(), output / 'historical')
    report = dict(status='passed', verified_at=datetime.now(timezone.utc).isoformat(),
                  input_sha256=DATA_SHA256, input_rows=len(rows),
                  input_first=metadata['first_date'], input_last=metadata['last_date'],
                  common_ab_count=metadata['common_ab_count'], group_counts=metadata['group_counts'],
                  historical_combinations_checked=historical_checks,
                  mode='historical_only' if args.historical_only else 'full',
                  offline=True, live_system_updated=False,
                  limitations='Retrospective study; not prospective trading evidence or a release-timing audit.')
    if not args.historical_only:
        svr_out = output / 'svr'
        subprocess.run([sys.executable, '-B', str(ROOT / 'svr_experiment.py'),
                        '--input', str(args.data.resolve()), '--out', str(svr_out),
                        '--protect', str(ROOT)], check=True)
        # Load only the models just created by this process, never an untrusted pickle.
        subprocess.run([sys.executable, '-B', str(ROOT / 'verify_svr.py'), str(svr_out)], check=True)
        report['svr_metric_values_checked'] = verify_metrics(svr_out / 'metrics.csv', ROOT / 'expected_svr_metrics.csv')
        report['bootstrap_values_checked'] = verify_uncertainty(svr_out / 'paired_uncertainty.json', ROOT / 'expected_uncertainty.json')
        report['independent_verification'] = json.loads((svr_out / 'independent_verification.json').read_text(encoding='utf-8'))
        protocol = json.loads((svr_out / 'protocol_frozen.json').read_text(encoding='utf-8'))
        report['versions'] = protocol['versions']
        report['usable_svr_samples'] = protocol['usable_samples']
        report['primary_mae_difference'] = json.loads((svr_out / 'paired_uncertainty.json').read_text(encoding='utf-8'))[0]['mean_mae_difference']
    (output / 'verification.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))
    print(f'English dashboard: {output / "historical" / "research_dashboard_en.html"}')
    print(f'Verification report: {output / "verification.json"}')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, FileNotFoundError) as error:
        raise SystemExit(str(error)) from error
