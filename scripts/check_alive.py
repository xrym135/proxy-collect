import sys
import json
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

import yaml

src, dst = sys.argv[1], sys.argv[2]
TEST_URL = 'http://www.gstatic.com/generate_204'
API = 'http://127.0.0.1:9090/proxies/'

with open(src, encoding='utf-8') as f:
    cfg = yaml.safe_load(f) or {}

names = [p['name'] for p in cfg.get('proxies', [])]


def test(name):
    url = API + urllib.parse.quote(name, safe='') + '/delay?url=' + \
        urllib.parse.quote(TEST_URL, safe='') + '&timeout=5000'
    try:
        with urllib.request.urlopen(url, timeout=9) as r:
            delay = json.load(r).get('delay', 0)
        return name, delay if isinstance(delay, int) and delay > 0 else 0
    except Exception:
        return name, 0


results = {}
with ThreadPoolExecutor(max_workers=32) as pool:
    futures = [pool.submit(test, n) for n in names]
    for future in as_completed(futures):
        name, delay = future.result()
        results[name] = delay

alive = {n for n, d in results.items() if d > 0}
cfg['proxies'] = [p for p in cfg.get('proxies', []) if p['name'] in alive]
for group in cfg.get('proxy-groups', []):
    group['proxies'] = [
        n for n in group.get('proxies', [])
        if n in alive or n in ('DIRECT', 'REJECT')
    ]

if not cfg['proxies']:
    print('all nodes failed; keep previous checked file')
    sys.exit(0)

with open(dst, 'w', encoding='utf-8') as f:
    yaml.safe_dump(cfg, f, allow_unicode=True, sort_keys=False)

print('alive: %d / %d' % (len(alive), len(names)))
