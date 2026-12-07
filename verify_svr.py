"""Independent reconstruction of saved metrics and selected model inputs."""
import csv, hashlib, json, math, pathlib, statistics, sys
sys.dont_write_bytecode=True
sys.stdout.reconfigure(encoding='utf-8')
base=pathlib.Path(sys.argv[1])
if len(sys.argv)>2: sys.path.insert(0,sys.argv[2])
import numpy as np
import joblib
cfg=json.loads((base/'protocol_frozen.json').read_text(encoding='utf-8'))
snapshot=base/'PRIVATE_market_snapshot.csv'
assert hashlib.sha256(snapshot.read_bytes()).hexdigest()==cfg['source_sha256']
rows=list(csv.DictReader(snapshot.read_text(encoding='utf-8-sig').splitlines()))
pred=list(csv.DictReader((base/'PRIVATE_predictions.csv').read_text(encoding='utf-8-sig').splitlines()))
metrics=list(csv.DictReader((base/'metrics.csv').read_text(encoding='utf-8-sig').splitlines()))
fit=list(csv.DictReader((base/'fit_periods.csv').read_text(encoding='utf-8-sig').splitlines()))
assert len({p['feature_date'] for p in pred})==len(pred)
key=next(k for k in rows[0] if 'Treasury Inflation' in k)
c=[float(r['close']) for r in rows];ry=[]
for r in rows: ry.append(float(r[key]) if r[key] else ry[-1])
dates=[r['time'] for r in rows];index={d:i for i,d in enumerate(dates)}
comparisons=0
for m in metrics:
    def match(p):
        if m['period']=='development_all': return p['period'].startswith('dev_')
        if m['period'].startswith('reserved_before'): return p['period']=='reserved_2024_2026' and p['feature_date']<'2026-10-02'
        if m['period'].startswith('reserved_after'): return p['period']=='reserved_2024_2026' and p['feature_date']>='2026-10-02'
        return p['period']==m['period']
    rec=[p for p in pred if match(p)]
    errs=[float(p['actual'])-float(p[m['model']]) for p in rec]
    assert len(rec)==int(m['n'])
    assert math.isclose(statistics.mean(abs(x) for x in errs),float(m['mae']),rel_tol=1e-12)
    assert math.isclose(math.sqrt(statistics.mean(x*x for x in errs)),float(m['rmse']),rel_tol=1e-12)
    comparisons+=2
for f in fit:
    ps=[p for p in pred if p['period']==f['period']]
    for p in [ps[0],ps[len(ps)//2],ps[-1]]:
        t=index[p['feature_date']]; assert dates[t+1]==p['target_date']
        yy=100*math.log(float(rows[t+1]['close'])/float(rows[t+1]['open']))
        assert math.isclose(yy,float(p['actual']),abs_tol=1e-12)
        rets=[100*math.log(c[j]/c[j-1]) for j in range(1,t+1)]
        x=[100*math.log(c[t]/c[t-k]) for k in (1,5,10)]
        x += [statistics.stdev(rets[-k:]) for k in (5,20)]
        x += [100*math.log(float(rows[t]['high'])/float(rows[t]['low'])),100*math.log(c[t]/float(rows[t]['open']))]
        ga=c[t-6:t-1];ya=ry[t-6:t-1];gm=statistics.mean(ga);ym=statistics.mean(ya)
        den=math.sqrt(sum((g-gm)**2 for g in ga)*sum((v-ym)**2 for v in ya))
        corr=sum((g-gm)*(v-ym) for g,v in zip(ga,ya))/den if den else 0.
        x += [ry[t-2],ry[t-2]-ry[t-7],corr]
        for variant,n in [('svr_price',7),('svr_price_yield',10)]:
            model=joblib.load(base/f"{f['period']}_{variant}.joblib")
            value=float(model.predict(np.array([x[:n]]))[0])
            assert math.isclose(value,float(p[variant]),rel_tol=1e-9,abs_tol=1e-9)
            comparisons+=1
before=json.loads((base/'protected_before.json').read_text(encoding='utf-8'))
for path,sha in before.items(): assert hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()==sha
result=dict(status='passed',independent_metric_and_prediction_checks=comparisons,
            unique_prediction_origins=len(pred),protected_files=len(before),
            limitations='Does not verify historical release timestamps, vintages or real trading performance')
(base/'independent_verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
