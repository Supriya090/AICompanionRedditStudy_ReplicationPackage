"""Compare two label CSVs on identical IDs."""
import argparse
from collections import Counter
from study import index, validate, FIELDS, write


def score(pairs):
    table = Counter(pairs)
    n = sum(table.values())
    labels = sorted({v for pair in table for v in pair})
    correct = expected = total_f1 = weighted = 0
    details = []
    for v in labels:
        support = sum(table[v,w] for w in labels)
        predicted = sum(table[w,v] for w in labels)
        tp = table[v,v]
        correct += tp
        expected += support*predicted
        f1 = 2*tp/(support+predicted)
        total_f1 += f1
        weighted += support*f1
        details.append(dict(label=v or '(absent)',support=support,precision=tp/predicted if predicted else 0,
                            recall=tp/support if support else 0,f1=f1))
    kappa = (correct*n-expected)/(n*n-expected) if n*n!=expected else 'undefined'
    return kappa,total_f1/len(labels),weighted/n,details,table


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('reference')
    p.add_argument('comparison')
    p.add_argument('prefix')
    p.add_argument('--stage',choices=['relevant','coding'],default='relevant')
    args = p.parse_args()
    a,b = index(args.reference),index(args.comparison)
    if not a or a.keys()!=b.keys():
        p.error('Use identical nonempty ID sets')
    metrics,counts = [],[]
    for r in [*a.values(),*b.values()]:
        validate(r)
        if args.stage=='coding' and r['relevant']!='y':
            p.error('Use the same human-eligible posts for both coding passes')
    for k in FIELDS if args.stage=='coding' else [args.stage]:
        kap,macro,weighted,details,table = score((a[i][k],b[i][k]) for i in a)
        print(k,'N',len(a),'kappa',kap,'macro F1',macro,'weighted F1',weighted)
        metrics.extend(dict(field=k,**row) for row in details)
        counts.extend(dict(field=k,reference=x,comparison=y,n=n) for (x,y),n in table.items())
    write(args.prefix+'_metrics.csv','field label support precision recall f1'.split(),metrics)
    write(args.prefix+'_confusion.csv','field reference comparison n'.split(),counts)
