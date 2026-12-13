"""Independent Python implementation of Gohl and Schrauth (2024), Tables 1 and A.8.
Source data and specifications: https://doi.org/10.17632/hvk9hknxcm.1 (CC BY 4.0).
Run python replicate.py for the bundled extracts, or python replicate.py "Data Repository.zip".
Only reads the public data and table files. No authors' code is executed.
"""
import sys
import hashlib
import re
import zipfile
from pathlib import Path
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'reference'
SOURCE.mkdir(exist_ok=True)
COV = 'feiertag windspeed temperature niederschlag rainsq tempsq windsq'.split()
FE = ['state_year', 'state_month', 'dow', 'statid']
POLL = 'lnpm10day lnpm25day lnno2day pm10day pm25day no2day'.split()
KEEP = 'statid station_name date year month bl dow typeofstation ferien meanfuel treatgroup placebo post weekend kreis aqi'.split() + COV + POLL


def load_data():
    if len(sys.argv) > 1:
        archive = Path(sys.argv[1])
        if hashlib.sha256(archive.read_bytes()).hexdigest() != 'd83109da77effba59dc03baf7a994603fd358c02510d81d57c6d4f6d10115213':
            raise ValueError('Expected the original Data Repository.zip file from Mendeley, version 1')
        with zipfile.ZipFile(archive) as z:
            with z.open('Data Repository/dta/air_pollution.dta') as f:
                df = pd.read_stata(f, columns=KEEP, convert_categoricals=False)
            for name in ['main_day', 'main_pollutant']:
                tex = z.read('Data Repository/tables/' + name + '.tex').decode('latin1')
                rows = tex.splitlines()
                line = next(i for i, r in enumerate(rows) if r.startswith('Interaction'))
                obs = next(r for r in rows if r.startswith('Observations'))
                nums = lambda row: re.findall(r'-?\d+\.\d+', row)
                target = pd.DataFrame(dict(coef=nums(rows[line]), se=nums(rows[line+1]), n=re.findall(r'\d+',obs)))
                target.to_csv(SOURCE / (name+'.csv'), index=False)
        df = df.loc[(df.typeofstation == 3) & (df.ferien != 1) & (df.month.between(5,9))].copy()
        for col in df.select_dtypes(include=['float32']):
            df[col] = df[col].astype(float)
        df.to_csv(SOURCE / 'traffic_days.csv.gz', index=False, float_format='%.17g')
    return pd.read_csv(SOURCE / 'traffic_days.csv.gz', float_precision='round_trip')


def absorb(a, df):
    # Alternating projections remove the four groups of fixed effects.
    groups = [pd.factorize(df[k])[0] for k in FE]
    counts = [np.bincount(g)[:, None] for g in groups]
    for step in range(1000):
        change = 0.
        for ids, n in zip(groups, counts):
            means = np.column_stack([np.bincount(ids, weights=col) for col in a.T]) / n
            a -= means[ids]
            change = max(change, float(np.abs(means).max()))
        if change < 1e-11:
            return a
    raise RuntimeError('Fixed effects failed to converge')


def fit(data, outcome, lo, hi, placebo=False):
    df = data.loc[data.month.between(lo,hi)].copy()
    if placebo:
        df = df.loc[df.year != 2022].copy()
        df['inter'] = df.placebo * df.post
    else:
        post = df.month.eq(9) if lo == 8 else df.post.eq(1)
        df['inter'] = (df.treatgroup.eq(1) & post).astype(int)
    # Year-specific fuel slopes span the same space as fuel plus interactions.
    x = ['inter'] + COV
    for year in sorted(df.year.unique()):
        col = 'fuel' + str(year)
        df[col] = df.meanfuel * 100 * df.year.eq(year)
        x.append(col)
    df = df.dropna(subset=[outcome, 'kreis'] + FE + x).copy()
    while True:
        old = len(df)
        for g in FE:
            df = df.loc[df.groupby(g)[g].transform('size') > 1]
        if len(df) == old:
            break
    a = absorb(df[[outcome]+x].to_numpy(dtype=float, copy=True), df)
    y, X = a[:,0], a[:,1:]
    coef, _, rank, _ = np.linalg.lstsq(X, y, rcond=None)
    if rank != len(x):
        raise ValueError('Regression is rank deficient')
    # District-clustered sandwich SE with station effects nested in districts.
    resid = y - X @ coef
    k = pd.factorize(df.kreis)[0]
    G, N = len(np.unique(k)), len(y)
    assert df.groupby('statid').kreis.nunique().max() == 1
    yweight = X @ np.linalg.inv(X.T @ X)[:,0]
    scores = np.bincount(k, weights=resid*yweight)
    F = pd.get_dummies(df[FE[:3]].astype(str),dtype=float).to_numpy()
    dfe = np.linalg.matrix_rank(F.T @ F)
    correction = (N-1)/(N-rank-dfe) * G/(G-1)
    se = np.sqrt(scores @ scores * correction)
    return df, coef[0], se, G


def main():
    df = load_data()
    df['state_year'] = list(zip(df.bl,df.year))
    df['state_month'] = list(zip(df.bl,df.month))
    df['log_aqi'] = np.log(df.aqi.where(df.aqi > 0))
    assert set(df.year) == {2018,2019,2022}
    assert (df.weekend == df.dow.isin([0,6])).all()
    records = []
    for table, filename in [('1','main_day'), ('A.8','main_pollutant')]:
        targets = pd.read_csv(SOURCE / (filename+'.csv'))
        for j, row in targets.iterrows():
            lo, hi = (8,9) if j==6 else (5,6+j%3)
            if table == 'A.8':
                lo, hi = 5,6
            placebo = table == '1' and j in [3,4,5]
            outcome = 'log_aqi' if table == '1' else POLL[j]
            sample, b, se, G = fit(df, outcome, lo, hi, placebo)
            r = dict(table=table,column=j+1,variable=outcome,first_month=lo,last_month=hi,
                     placebo=placebo,stations=sample.statid.nunique(),districts=G,n=len(sample),
                     reference_n=int(row.n),coefficient=b,reference_coef=row.coef,
                     clustered_se=se,reference_se=row.se,match_n=len(sample)==int(row.n),
                     match_coef=round(b,4)==row.coef,match_se=round(se,4)==row.se)
            print(table,j+1,len(sample),r['stations'],G,round(b,6),round(se,6),r['match_n'],r['match_coef'],r['match_se'])
            records.append(r)
            if table=='1' and j==0:
                sample.groupby(['statid','station_name','kreis','year']).size().rename('included_days').to_csv(ROOT/'column1_stations.csv')
    results = pd.DataFrame(records)
    results.to_csv(ROOT/'replication.csv', index=False)
    # Exploratory extension. Both log concentrations must be measured on the
    # identical station-day, using the authors' existing daytime variables.
    restricted = df.dropna(subset=['lnpm10day','lnpm25day'])
    rows = []
    keys = None
    for j, outcome in enumerate(['lnpm10day','lnpm25day'], 1):
        orig = next(r for r in records if r['table']=='A.8' and r['column']==j)
        sample, b, se, G = fit(restricted, outcome, 5, 6)
        ids = set(zip(sample.statid,sample.date))
        assert len(ids)==len(sample) and (keys is None or keys==ids)
        keys = ids
        rows.append(dict(variable=outcome, original_n=orig['n'], original_stations=orig['stations'],
                        original_coef=orig['coefficient'], original_se=orig['clustered_se'],
                        original_pct=100*np.expm1(orig['coefficient']), common_n=len(sample),
                        common_stations=sample.statid.nunique(), common_districts=G, common_coef=b,
                        common_se=se, common_pct=100*np.expm1(b),
                        change_pp=100*(np.exp(b)-np.exp(orig['coefficient']))))
    ext = pd.DataFrame(rows)
    ext.to_csv(ROOT/'common_sample.csv', index=False)
    print(ext.to_string(index=False))
    # A paired test on log(PM10) - log(PM2.5) uses the covariance of both outcomes.
    # This contrast concerns the two coefficients on the shared sample only.
    joint = restricted.copy()
    joint['log_ratio'] = joint.lnpm10day - joint.lnpm25day
    check, delta, se, G = fit(joint, 'log_ratio', 5, 6)
    assert set(zip(check.statid, check.date)) == keys
    assert abs(delta-(rows[0]['common_coef']-rows[1]['common_coef'])) < 1e-8
    contrast = pd.DataFrame([dict(contrast='lnPM10 - lnPM2.5', n=len(check),
        districts=G, beta=delta, cluster_se=se, low95_normal=delta-1.96*se,
        high95_normal=delta+1.96*se)])
    contrast.to_csv(ROOT/'paired_contrast.csv', index=False)
    print(contrast.to_string(index=False))
    if not results[['match_n','match_coef','match_se']].all().all():
        raise AssertionError('One or more table entries differ. Review replication.csv.')


if __name__ == '__main__':
    main()

