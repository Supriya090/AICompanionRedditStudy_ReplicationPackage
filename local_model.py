"""One request at a time. Only connects to loopback. Review outputs privately."""
import argparse
import http.client
import json
import csv
from study import read, validate, LABELS, PRIMARY, FIELDS, ROOT


def ask(stage, row):
    screen = stage=='relevance'
    prompt = (ROOT/(stage+'.txt')).read_text(encoding='utf8')
    body = row['selftext'][:1000 if screen else 2000]
    payload = dict(model='qwen',temperature=0.1,max_tokens=300 if screen else 350,
                   chat_template_kwargs=dict(enable_thinking=False),
                   messages=[dict(role='system',content=prompt),
                             dict(role='user',content=f"Post title: {row['title']}\nPost text: {body}")])
    conn = http.client.HTTPConnection('127.0.0.1',8181,timeout=600)
    try:
        conn.request('POST','/v1/chat/completions',json.dumps(payload),{'Content-Type':'application/json'})
        reply = conn.getresponse()
        if reply.status!=200:
            raise RuntimeError(f'Local server returned {reply.status}')
        return json.load(reply)['choices'][0]['message']['content'].strip()
    finally:
        conn.close()


def predict(row,stage):
    r = dict.fromkeys(LABELS,'')
    r['id'] = row['id']
    if stage!='coding':
        answer = ask('relevance',row)
        r['relevant'] = {'RELEVANT':'y','NOT_RELEVANT':'n'}[answer]
    else:
        r['relevant'] = 'y'
    if r['relevant']=='y' and stage!='relevance':
        data = json.loads(ask('coding',row))
        for k in FIELDS:
            r[k] = '' if data[k] is None else str(data[k])
        for k in PRIMARY:
            if data[k.replace('_code','_present')] != ('y' if r[k] else 'n'):
                raise ValueError('Inconsistent presence')
    validate(r)
    return r


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('stage',choices=['relevance','coding','both'])
    p.add_argument('review')
    p.add_argument('output')
    args = p.parse_args()
    with open(args.output,'x',encoding='utf8',newline='') as f:
        writer = csv.DictWriter(f,LABELS)
        writer.writeheader()
        for i,row in enumerate(read(args.review),1):
            try:
                result = predict(row,args.stage)
            except (ValueError,KeyError,TypeError,IndexError,AttributeError):
                print('Invalid output at record',i,'requires review')
                result = dict(id=row['id'])
            writer.writerow(result)
            f.flush()
