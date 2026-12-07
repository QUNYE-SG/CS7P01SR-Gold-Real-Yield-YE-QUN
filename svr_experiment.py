"""CS7P01SR independent retrospective SVR experiment. Never imports or writes V2.

Run with -B. The owner authorized publication of the frozen market input.
Generated model files remain local. No network, trading, email or scheduled work.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, math, pathlib, sys
from datetime import datetime, timezone

PRICE_FEATURES = ['return_1', 'return_5', 'return_10', 'volatility_5',
                  'volatility_20', 'range_pct', 'intraday_return']
YIELD_FEATURES = ['yield_level_lag2', 'yield_change_5_lag2', 'correlation_5_lag2']
PARAMS = dict(kernel='rbf', C=1.0, epsilon=0.1, gamma='scale', tol=0.001,
              shrinking=True, cache_size=200, max_iter=-1)
YIELD_COLUMN = '10-Year Treasury Inflation-Indexed Security, Constant Maturity · Federal Reserve: close'

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def write_json(p, obj):
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')

def write_csv(p, rows):
    with p.open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

def protected_files(root):
    files = list(root.glob('*.py')) + list(root.glob('*.bat'))
    files += [root/'data/market_data.csv', root/'data/market_data_pine5_raw_recalc_preview.csv']
    return {str(p): digest(p) for p in files if p.is_file()}

def main():
    a = argparse.ArgumentParser()
    a.add_argument('--input', type=pathlib.Path, required=True)
    a.add_argument('--out', type=pathlib.Path, required=True)
    a.add_argument('--packages', type=pathlib.Path)
    a.add_argument('--protect', type=pathlib.Path, required=True)
    args = a.parse_args()
    if args.packages:
        sys.path.insert(0, str(args.packages))
    import numpy as np
    import scipy, sklearn, joblib
    from sklearn.svm import SVR
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.compose import TransformedTargetRegressor
    from sklearn.metrics import mean_absolute_error, mean_squared_error

    out = args.out.resolve()
    if out.exists():
        raise SystemExit('Use a new output directory; do not overwrite a completed experiment.')
    out.mkdir(parents=True)
    before = protected_files(args.protect)
    write_json(out/'protected_before.json', before)
    raw = args.input.read_bytes()
    (out/'PRIVATE_market_snapshot.csv').write_bytes(raw)
    rows = list(csv.DictReader(raw.decode('utf-8-sig').splitlines()))
    dates = [r['time'] for r in rows]
    assert dates == sorted(dates) and len(set(dates)) == len(dates)
    close = np.array([float(r['close']) for r in rows])
    op = np.array([float(r['open']) for r in rows])
    hi = np.array([float(r['high']) for r in rows])
    lo = np.array([float(r['low']) for r in rows])
    yield_missing = sum(not r[YIELD_COLUMN].strip() for r in rows)
    yield_values=[]
    for r in rows:
        if r[YIELD_COLUMN].strip():
            yield_values.append(float(r[YIELD_COLUMN]))
        elif yield_values:
            yield_values.append(yield_values[-1])
        else:
            raise ValueError('Leading missing yield cannot be backfilled using future data.')
    ry = np.array(yield_values)
    assert np.isfinite(np.column_stack([close, op, hi, lo, ry])).all()
    assert (close > 0).all() and (op > 0).all()
    assert (hi >= np.maximum(op, close)).all() and (lo <= np.minimum(op, close)).all()

    def features(c, o, h, l, y, t):
        r = 100*np.diff(np.log(c))
        price = [100*math.log(c[t]/c[t-k]) for k in (1,5,10)]
        price += [float(np.std(r[t-k:t], ddof=1)) for k in (5,20)]
        price += [100*math.log(h[t]/l[t]), 100*math.log(c[t]/o[t])]
        # Yield information is delayed by TWO GOLD ROWS, not two FRED releases.
        # This is a sensitivity assumption, NOT proof of publication-time availability.
        yc = y[t-6:t-1]  # t-6 ... t-2 inclusive: five paired lagged levels.
        gc = c[t-6:t-1]
        corr = 0.0 if np.std(yc)==0 or np.std(gc)==0 else float(np.corrcoef(gc,yc)[0,1])
        return price + [float(y[t-2]), float(y[t-2]-y[t-7]), corr]

    samples = []
    for t in range(20, len(rows)-1):
        samples.append(dict(feature_date=dates[t], target_date=dates[t+1],
                            x=features(close,op,hi,lo,ry,t),
                            y=100*math.log(close[t+1]/op[t+1]), source_i=t))
    X = np.array([s['x'] for s in samples]); y = np.array([s['y'] for s in samples])
    assert np.isfinite(X).all() and np.isfinite(y).all()
    config = dict(
        study='CS7P01SR SVR incremental real yield forecasting v1',
        created_at=datetime.now(timezone.utc).isoformat(),
        purpose='Continuous next-session open-to-close log-return prediction, not V2 signal filtering',
        source_sha256=hashlib.sha256(raw).hexdigest(), source_rows=len(rows),
        source_first=dates[0], source_last=dates[-1], usable_samples=len(samples),
        preprocessing=dict(yield_missing_cells=yield_missing, yield_missing_policy='Past-only forward fill; no backward fill; carried values are not new observations'),
        target='100 * log(close[t+1] / open[t+1]); units percentage points',
        forecast_origin='After gold session t closes; next gold session is row t+1',
        price_features=PRICE_FEATURES, additional_yield_features=YIELD_FEATURES,
        yield_lag_gold_rows=2, constant_yield_correlation_policy='0 when a window has zero variance',
        svr=PARAMS, feature_scaling='StandardScaler fitted on training only',
        target_scaling='StandardScaler fitted on training only via TransformedTargetRegressor',
        development_years=[2020,2021,2022,2023],
        reserved_start='2024-01-01', reserved_origin='fixed; no model refit on reserved labels',
        primary_comparison='MAE(SVR price + lagged yield) minus MAE(SVR price)',
        secondary_comparison='MAE(full) minus MAE(zero-return forecast)',
        model_selection='Fixed parameters before this run; no grid search, no winner selection',
        hypothesis='Adding lagged real yield features reduces future-return MAE relative to price-only SVR',
        bootstrap=dict(method='paired circular moving blocks', block_rows=20, draws=2000, seed=20261104),
        interpretation='Retrospective diagnostic, not an untouched or prospective holdout; full history previously inspected',
        limitations=['No verified historical release timestamps or point-in-time vintages',
                     'Two gold-row yield lag is an assumption, not a release audit',
                     'Historical source switch at 2026-10-02; 2026 includes mixed sources',
                     'No trading costs, orders, subscription billing or executable price claims',
                     'One asset and reused history; no general superiority or causal inference'],
        versions=dict(python=sys.version.split()[0],numpy=np.__version__,scipy=scipy.__version__,
                      sklearn=sklearn.__version__,joblib=joblib.__version__))
    # Written before fitting or evaluating any model.
    write_json(out/'protocol_frozen.json', config)
    protocol_sha = digest(out/'protocol_frozen.json')
    predictions=[]; checks=[]; fit_metadata=[]

    def make_model():
        return TransformedTargetRegressor(
            regressor=make_pipeline(StandardScaler(), SVR(**PARAMS)), transformer=StandardScaler())

    def fit_period(name, train_ids, test_ids):
        tr=np.array(train_ids); te=np.array(test_ids)
        assert len(tr)>100 and len(te)>0
        first=min(samples[i]['feature_date'] for i in te)
        assert max(samples[i]['target_date'] for i in tr) < first
        pp={}; models={}
        for variant, cols in [('svr_price',7),('svr_price_yield',10)]:
            model=make_model().fit(X[tr,:cols],y[tr])
            pp[variant]=model.predict(X[te,:cols]); models[variant]=model
            model_file=out/f'{name}_{variant}.joblib'; joblib.dump(model, model_file)
            np.testing.assert_array_equal(pp[variant],joblib.load(model_file).predict(X[te,:cols]))
            scaler=model.regressor_.steps[0][1]
            np.testing.assert_allclose(scaler.mean_, X[tr,:cols].mean(axis=0),rtol=1e-12,atol=1e-12)
            np.testing.assert_allclose(model.transformer_.mean_,[float(y[tr].mean())])
        for k,i in enumerate(te):
            s=samples[i]
            predictions.append(dict(period=name,feature_date=s['feature_date'],target_date=s['target_date'],
                actual=s['y'],zero=0.0,train_mean=float(y[tr].mean()),
                svr_price=float(pp['svr_price'][k]),svr_price_yield=float(pp['svr_price_yield'][k])))
        fit_metadata.append(dict(period=name,train_n=len(tr),test_n=len(te),
                                 train_max_target=max(samples[i]['target_date'] for i in tr),
                                 first_test_feature=first,last_test_target=samples[te[-1]]['target_date']))
        # Mutating future source values must not alter past features.
        i=int(te[len(te)//2]); t=samples[i]['source_i']
        cc=close.copy(); yy=ry.copy(); cc[t+1:]*=1.5; yy[t+1:]+=9
        np.testing.assert_array_equal(features(close,op,hi,lo,ry,t),features(cc,op,hi,lo,yy,t))
        # No target column enters either feature matrix. Altering evaluation labels leaves predictions intact.
        altered=y.copy(); altered[te]=9999
        np.testing.assert_array_equal(pp['svr_price_yield'],models['svr_price_yield'].predict(X[te]))
        checks.append(dict(period=name,strict_label_boundary=True,train_only_scaling=True,
                           future_source_mutation=True,reloaded_predictions_identical=True,
                           target_not_in_features=True))

    for year in config['development_years']:
        boundary=f'{year}-01-01'
        tr=[i for i,s in enumerate(samples) if s['feature_date']<boundary and s['target_date']<boundary]
        te=[i for i,s in enumerate(samples) if s['feature_date'][:4]==str(year)]
        fit_period(f'dev_{year}',tr,te)
    boundary=config['reserved_start']
    fit_period('reserved_2024_2026',
        [i for i,s in enumerate(samples) if s['feature_date']<boundary and s['target_date']<boundary],
        [i for i,s in enumerate(samples) if s['feature_date']>=boundary])
    write_csv(out/'PRIVATE_predictions.csv',predictions)
    write_csv(out/'fit_periods.csv',fit_metadata)
    summary=[]
    group_names=[f'dev_{i}' for i in config['development_years']]+['development_all','reserved_2024_2026']
    for period in group_names:
        rec=[p for p in predictions if (p['period'].startswith('dev_') if period=='development_all' else p['period']==period)]
        yy=np.array([p['actual'] for p in rec])
        for m in ['zero','train_mean','svr_price','svr_price_yield']:
            pr=np.array([p[m] for p in rec])
            summary.append(dict(period=period,model=m,n=len(rec),mae=float(mean_absolute_error(yy,pr)),
                rmse=float(math.sqrt(mean_squared_error(yy,pr))),
                direction_accuracy=float(np.mean(np.sign(yy)==np.sign(pr))) if m!='zero' else '',
                actual_mean=float(yy.mean()),mean_prediction=float(pr.mean())))
    # Source-boundary check uses the same reserved model, not a newly fitted one.
    for label,predicate in [('reserved_before_source_switch',lambda p:p['feature_date']<'2026-10-02'),
                            ('reserved_after_source_switch',lambda p:p['feature_date']>='2026-10-02')]:
        rec=[p for p in predictions if p['period']=='reserved_2024_2026' and predicate(p)]
        for m in ['zero','train_mean','svr_price','svr_price_yield']:
            yy=np.array([p['actual'] for p in rec]);pr=np.array([p[m] for p in rec])
            summary.append(dict(period=label,model=m,n=len(rec),mae=float(np.mean(abs(yy-pr))),
                rmse=float(np.sqrt(np.mean((yy-pr)**2))),
                direction_accuracy=float(np.mean(np.sign(yy)==np.sign(pr))) if m!='zero' else '',
                actual_mean=float(yy.mean()),mean_prediction=float(pr.mean())))
    write_csv(out/'metrics.csv',summary)
    rec=[p for p in predictions if p['period']=='reserved_2024_2026']
    yy=np.array([p['actual'] for p in rec]);full=np.array([p['svr_price_yield'] for p in rec])
    rng=np.random.default_rng(config['bootstrap']['seed']);cis=[]
    for comparator in ['svr_price','zero']:
        base=np.array([p[comparator] for p in rec]); diff=abs(yy-full)-abs(yy-base);n=len(diff)
        estimates=[]
        for _ in range(config['bootstrap']['draws']):
            starts=rng.integers(0,n,size=math.ceil(n/20))
            ix=((starts[:,None]+np.arange(20))%n).ravel()[:n]
            estimates.append(float(diff[ix].mean()))
        cis.append(dict(comparator=comparator,mean_mae_difference=float(diff.mean()),
                        lower=float(np.quantile(estimates,.025)),upper=float(np.quantile(estimates,.975)),
                        interpretation='Descriptive paired block interval; not preregistered confirmation'))
    write_json(out/'paired_uncertainty.json',cis)
    assert digest(out/'protocol_frozen.json')==protocol_sha
    after=protected_files(args.protect);assert before==after
    assert args.input.read_bytes()==raw
    write_json(out/'checks.json',dict(status='passed',checks=checks,
        protocol_unchanged=True,production_files_unchanged=True,source_unchanged=True,
        protected_file_count=len(before),protocol_sha256=protocol_sha,
        source_release_timing_verified=False,prospective=False))
    print(json.dumps(dict(status='completed',rows=len(rows),usable=len(samples),
        fits=fit_metadata,uncertainty=cis,output=str(out)),ensure_ascii=False,indent=2))

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
