"""Download Arctic Shift submissions into one JSONL file per community."""
import argparse
import csv
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

URL = 'https://arctic-shift.photon-reddit.com/api/posts/search'
BOUNDED = {'ChatGPT', 'OpenAI', 'artificial', 'ArtificialInteligence',
           'grok', 'Chatbots', 'chatbot'}
FIELDS = 'id subreddit title selftext link_flair_text created_utc'.split()


def midnight(day):
    return int(datetime.strptime(day, '%Y-%m-%d').replace(tzinfo=timezone.utc).timestamp())


def fetch(**params):
    for attempt in range(6):
        delay = 2 ** attempt
        time.sleep(1)
        try:
            with urlopen(URL + '?' + urlencode(params), timeout=60) as response:
                records = json.load(response)['data']
                if not isinstance(records, list):
                    raise ValueError('Unexpected response')
                return records
        except HTTPError as error:
            if error.code not in (422, 429, 500, 502, 503, 504) or attempt == 5:
                raise
            delay = max(delay, int(error.headers.get('Retry-After','5')))
        except OSError:
            if attempt == 5:
                raise
        time.sleep(delay)


def download(name, start, stop, folder):
    target = folder / (name + '.jsonl')
    if target.exists():
        print(name, 'already downloaded')
        return
    start = max(start, midnight('2022-11-30')) if name in BOUNDED else start
    partial = target.with_suffix('.partial')
    cursor = start - 1
    count = 0
    with partial.open('w', encoding='utf8') as out:
        while cursor < stop - 1:
            page = fetch(subreddit=name, after=cursor, before=stop, sort='asc', limit=100)
            if not page:
                break
            last = int(page[-1]['created_utc'])
            # Re-fetch the last second of full pages to avoid splitting ties.
            end = last - 1 if len(page) == 100 else last
            if end <= cursor:
                raise RuntimeError(f'Pagination stalled in {name} at {cursor}')
            for post in page:
                if cursor < int(post['created_utc']) <= end and int(post['created_utc']) < stop:
                    row = {key: post.get(key) for key in FIELDS}
                    out.write(json.dumps(row, ensure_ascii=False) + '\n')
                    count += 1
            cursor = end
            if len(page) < 100:
                break
    partial.rename(target)
    print(name, count, 'posts')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    parser.add_argument('--start', type=midnight, default='2017-03-14')
    parser.add_argument('--end', type=midnight, default='2026-08-20')
    args = parser.parse_args()
    if args.start > args.end:
        parser.error('Start must be on or before end')
    args.folder.mkdir(parents=True, exist_ok=True)
    with Path(__file__).with_name('communities.csv').open(encoding='utf8') as source:
        for community in csv.DictReader(source):
            download(community['subreddit'], args.start, args.end + 86400, args.folder)
