import sys
import os
import glob
import yaml

src_dir, dst = sys.argv[1], sys.argv[2]

# 本机 Clash Verge 内核版本较旧，不支持这些新协议类型；混进去会导致整份配置校验失败(400)
UNSUPPORTED_TYPES = {'anytls', 'mieru', 'sudoku', 'tuic', 'shadowquic', 'ssh', 'wireguard'}

seen = {}
used_names = set()
stats = []
skipped_types = {}

for path in sorted(glob.glob(os.path.join(src_dir, '*', 'clash.yaml'))):
    site = os.path.basename(os.path.dirname(path))
    try:
        with open(path, encoding='utf-8') as f:
            cfg = yaml.safe_load(f) or {}
    except Exception as e:
        stats.append((site, 'parse_error', str(e)[:80]))
        continue

    if not isinstance(cfg, dict):
        stats.append((site, 'skip', 'not a yaml mapping'))
        continue

    added = 0
    for p in cfg.get('proxies') or []:
        if not isinstance(p, dict):
            continue
        server = str(p.get('server', '')).strip().lower()
        port = str(p.get('port', ''))
        raw_name = str(p.get('name', '')).strip()
        ptype = str(p.get('type', '')).strip().lower()
        if server in ('127.0.0.1', 'localhost', '') or port in ('0', ''):
            continue
        if '采集地址' in raw_name or '订阅信息' in raw_name:
            continue
        if ptype in UNSUPPORTED_TYPES:
            skipped_types[ptype] = skipped_types.get(ptype, 0) + 1
            continue
        ident = (
            str(p.get('type', '')),
            server,
            port,
            str(p.get('uuid') or p.get('password') or p.get('psk') or ''),
        )
        if ident in seen:
            continue

        p = dict(p)
        base = ('[%s] %s' % (site, raw_name))[:80]
        name = base
        i = 2
        while name in used_names:
            suffix = '#%d' % i
            name = base[:80 - len(suffix)] + suffix
            i += 1
        p['name'] = name
        used_names.add(name)
        seen[ident] = p
        added += 1
    stats.append((site, 'added', added))

out = {
    'port': 7890,
    'socks-port': 7891,
    'allow-lan': False,
    'mode': 'rule',
    'external-controller': '127.0.0.1:9090',
    'proxies': list(seen.values()),
    'proxy-groups': [{
        'name': '节点选择',
        'type': 'select',
        'proxies': [p['name'] for p in seen.values()],
    }],
    'rules': ['MATCH,节点选择'],
}

with open(dst, 'w', encoding='utf-8') as f:
    yaml.safe_dump(out, f, allow_unicode=True, sort_keys=False)

print('merged nodes:', len(seen))
for site, status, detail in stats:
    print(site, status, detail)
if skipped_types:
    print('skipped unsupported types:', skipped_types)
