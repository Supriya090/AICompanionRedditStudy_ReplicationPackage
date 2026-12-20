"""Local submission screening, human review and descriptive analysis."""
import argparse
import csv
import json
import random
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from rules import classify_post

ROOT = Path(__file__).resolve().parent
csv.field_size_limit(10000000)
PRIMARY = ['rq1_code', 'rq2_code', 'rq3_code']
EXTRA = ['disclosure_type', 'rq2_response_type', 'rq3_response_type']
FIELDS = PRIMARY + EXTRA
LABELS = ['id','relevant'] + FIELDS
OPTIONS = {key: [f'{i}.{j}' for j in range(1,n+1)]
           for i,(key,n) in enumerate(zip(PRIMARY,[7,5,7]),1)}
for key in EXTRA:
    line = next(s for s in (ROOT/'coding.txt').read_text(encoding='utf8').splitlines()
                if s.lower().startswith(key+' --'))
    OPTIONS[key] = line.split(': ')[-1].rstrip('.').split(', ')


def read(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        yield from csv.DictReader(f)


def write(path, fields, rows):
    with open(path, 'x', encoding='utf8', newline='') as f:
        writer = csv.DictWriter(f, fields, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


def screen(args):
    groups = {r['subreddit'].lower():r['tier'] for r in read(args.groups)}
    counts = Counter()
    seen = set()
    rng = random.Random(args.seed)
    pools = defaultdict(list)

    def candidates():
        for source in args.files:
            with open(source, encoding='utf-8-sig') as f:
                for line in f:
                    counts['lines'] += 1
                    try:
                        p = json.loads(line)
                    except json.JSONDecodeError:
                        counts['blank_or_malformed'] += 1
                        continue
                    sub = p['subreddit'].lower()
                    tier = p.get('tier') or groups.get(sub)
                    if tier not in ('tier1','tier2') or groups.get(sub,tier) != tier:
                        sys.exit(f'Check community mapping for {sub}')
                    pid = str(p.get('id') or p.get('post_id') or '')
                    if not pid:
                        sys.exit('Missing submission id')
                    if pid in seen:
                        counts['duplicate'] += 1
                        continue
                    seen.add(pid)
                    result = classify_post(p,tier)
                    if not result['included']:
                        counts[tier+'_'+result['excluded_reason']] += 1
                        continue
                    year = p.get('year','')
                    if p.get('created_utc'):
                        year = datetime.fromtimestamp(float(p['created_utc']),timezone.utc).year
                    counts[tier+'_candidate'] += 1
                    body = p.get('selftext') or ''
                    row = dict(id=pid,subreddit=sub,tier=tier,year=year,
                               matched=int(tier=='tier2' or classify_post(p,'tier2')['included']),
                               words=result['word_count'],title=p.get('title') or '',
                               selftext='' if body in ('[removed]','[deleted]') else body)
                    if not args.limit:
                        yield row
                    else:
                        # Reservoir sampling bounds retained text per community.
                        pool = pools[sub]
                        counts['eligible_'+sub] += 1
                        if len(pool)<args.limit:
                            pool.append(row)
                        else:
                            j = rng.randrange(counts['eligible_'+sub])
                            if j<args.limit:
                                pool[j] = row
        for sub in sorted(pools):
            yield from pools[sub]

    write(args.out,['id','subreddit','tier','year','matched','words','title','selftext']+LABELS[1:],candidates())
    print(json.dumps(counts,indent=2,sort_keys=True))


def validate(r):
    if r['relevant'] not in ('y','n'):
        raise ValueError(f"Check relevance for {r['id']}")
    for key in FIELDS:
        if r[key] != '' and (r[key] not in OPTIONS[key] or r['relevant']=='n'):
            raise ValueError(f"Check {key} for {r['id']}")
    if ((r[EXTRA[0]] or r[EXTRA[1]]) and not r[PRIMARY[1]]) or (r[EXTRA[2]] and not r[PRIMARY[2]]):
        raise ValueError(f"Response without primary code for {r['id']}")


def index(path):
    rows = {}
    for r in read(path):
        if not r['id'] or r['id'] in rows:
            raise ValueError('Missing or duplicate ID')
        rows[r['id']] = r
    return rows


def combine(review, labels):
    data = index(labels)
    seen = set()
    for p in read(review):
        pid = p['id']
        if pid in seen or pid not in data:
            raise ValueError('Duplicate review ID or missing label')
        seen.add(pid)
        r = data[pid]
        validate(r)
        if r['relevant']=='y':
            yield {**p, **{k:r[k] for k in FIELDS}}
    if seen != data.keys():
        raise ValueError('Unexpected label IDs')


def describe(rows,out):
    counts = Counter()
    for r in rows:
        year = int(r['year'] or 0)
        period = ('2017-22' if 2017<=year<=2022 else '2023-25' if 2023<=year<=2025
                  else '2026' if year==2026 else 'other/unknown')
        pattern = ''.join(str(i) for i,k in enumerate(PRIMARY,1) if r[k]) or 'none'
        groups = ['full','full/'+r['tier'],'community/'+r['subreddit'],
                  period,period+'/'+r['tier'],'year/'+str(year or 'unknown')]
        if r['matched']=='1':
            groups += ['matched','matched/'+r['tier']]
        elif r['tier']=='tier1':
            groups += ['excluded/tier1']
        for group in groups:
            counts[group,'posts','all'] += 1
            counts[group,'overlap',pattern] += 1
            for key in FIELDS:
                if r[key]:
                    counts[group,'present',key] += 1
                    counts[group,key,r[key]] += 1
    def records():
        for (group,key,value),n in sorted(counts.items()):
            base = counts[group,'present',key] if key in FIELDS else counts[group,'posts','all']
            yield dict(group=group,measure=key,value=value,n=n,base=base,percent=round(100*n/base,3))
    write(out,['group','measure','value','n','base','percent'],records())
    print('Relevant',counts['full','posts','all'],'Matched',counts['matched','posts','all'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(required=True)
    s = sub.add_parser('screen')
    s.add_argument('files',nargs='+')
    s.add_argument('--groups',default=ROOT/'communities.csv')
    s.add_argument('--limit',type=int,default=0,help='maximum per community, 0 for all')
    s.add_argument('--seed',type=int,default=42)
    s.set_defaults(run=screen)
    a = sub.add_parser('analyze')
    a.add_argument('review')
    a.add_argument('labels')
    a.set_defaults(run=lambda x:describe(combine(x.review,x.labels),x.out))
    for p in (s,a):
        p.add_argument('-o','--out',required=True)
    args = parser.parse_args()
    args.run(args)
