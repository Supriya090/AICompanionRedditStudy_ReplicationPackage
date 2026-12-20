"""Optional Section 3.6 comparisons. Use only with an appropriate design."""
import argparse
from collections import Counter

import numpy as np
from scipy.stats import chi2_contingency, false_discovery_control, MonteCarloMethod

from study import PRIMARY, EXTRA, OPTIONS, combine, write


def compare(rows, draws=99999):
    tests, cells = [], []

    def test(name, pairs, family):
        counts = Counter(pairs)
        x = sorted({a for a,b in counts})
        y = sorted({b for a,b in counts})
        result = dict(test=name,family=family,n=sum(counts.values()),status='insufficient categories')
        tests.append(result)
        if min(len(x),len(y))<2:
            return
        obs = np.array([[counts[a,b] for b in y] for a in x])
        cross = family=='cross'
        stat,p,_,exp = chi2_contingency(obs,correction=not cross)
        if cross:
            method = MonteCarloMethod(n_resamples=draws,batch=500,rng=np.random.default_rng(20260904))
            p = chi2_contingency(obs,correction=False,method=method).pvalue
        n = obs.sum()
        result.update(status='sparse' if exp.min()<5 else 'ok',chi2=stat,p=p,
                      V=np.sqrt(stat/(n*(min(obs.shape)-1))),min_expected=exp.min())
        for i,a in enumerate(x):
            for j,b in enumerate(y):
                e = exp[i,j]
                denom = np.sqrt(e*(1-obs[i].sum()/n)*(1-obs[:,j].sum()/n))
                cells.append(dict(test=name,row=a,column=b,observed=obs[i,j],expected=e,
                                  lift=obs[i,j]/e,residual=(obs[i,j]-e)/denom))

    for family in ['matched','sensitivity']:
        sample = [r for r in rows if family=='sensitivity' or r['matched']=='1']
        for key in PRIMARY:
            name = family+'_'+key
            test(name+'_presence',((r['tier'],bool(r[key])) for r in sample),family)
            valid = [(r['tier'],r[key]) for r in sample if r[key]]
            test(name+'_composition',valid,family)
            for code in OPTIONS[key]:
                test(name+'_'+code,((tier,v==code) for tier,v in valid),family)
    for a,b in [(EXTRA[0],EXTRA[1]),(PRIMARY[2],EXTRA[2])]:
        test(a+'_by_'+b,((r[a],r[b]) for r in rows if r[a] and r[b]),'response')
    main = [t for t in tests if t['family']!='sensitivity']
    if len(main)==27 and all('p' in t for t in main):
        for t,q in zip(main,false_discovery_control([t['p'] for t in main])):
            t['q'] = q
    else:
        print('Incomplete family. No adjusted p-values computed.')
    for group in ('full','tier1','tier2'):
        for key in PRIMARY[:2]:
            test(group+'_'+key+'_by_rq3',((r[key],r[PRIMARY[2]]) for r in rows
                 if group in ('full',r['tier']) and r[key] and r[PRIMARY[2]]),'cross')
    return tests,cells


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('review')
    p.add_argument('labels')
    p.add_argument('prefix')
    p.add_argument('--draws',type=int,default=99999)
    a = p.parse_args()
    results,cells = compare(list(combine(a.review,a.labels)),a.draws)
    write(a.prefix+'_tests.csv','test family status n min_expected chi2 V p q'.split(),results)
    write(a.prefix+'_cells.csv','test row column observed expected lift residual'.split(),cells)
