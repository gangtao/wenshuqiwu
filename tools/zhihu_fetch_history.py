#!/usr/bin/env python3
"""用知乎官方 CLI 下载本人 2026 年以前的全部文章（全文原始 JSON 和图片）。
可以重复运行：已经下载的文章和图片会跳过。只在免费额度内调用，额度不够就停。
不读取、不打印任何凭据；凭据由 CLI 自己从钥匙串里取。
"""
import html, json, os, re, subprocess, sys, time, urllib.request
from datetime import datetime, timezone, timedelta

CLI = os.path.expanduser('~/Library/Application Support/zhihu-cli/current/zhihu-cli')
HERE = os.path.dirname(os.path.abspath(__file__))
RAW_LIST = os.path.join(HERE, 'raw', 'list'); RAW_CONTENT = os.path.join(HERE, 'raw', 'content'); IMAGES = os.path.join(HERE, 'images')
RESERVE = 20                                      # 给当天别的用途留的“创作能力”次数
BJ = timezone(timedelta(hours=8))
CUTOFF = datetime(2026, 1, 1, tzinfo=BJ).timestamp()   # 只要这之前发表的
LOG = open(os.path.join(HERE, 'fetch.log'), 'a', encoding='utf-8')

def log(*a):
    s = ' '.join(str(x) for x in a); print(s, flush=True); LOG.write(s + '\n'); LOG.flush()

def cli(*args):
    r = subprocess.run([CLI, *args], capture_output=True, text=True, timeout=90)
    try:
        return json.loads(r.stdout)
    except Exception:
        return {'Code': -1, 'Message': 'bad output, exit %s: %s' % (r.returncode, (r.stdout or r.stderr)[:300])}

def creator_remaining():
    q = cli('quota', '--api-id', 'creator')
    if q.get('Code') != 0: return None, q.get('Message')
    for row in q.get('Data') or []:
        if row.get('APIID') == 'creator': return row.get('RemainingQuota'), None
    return None, 'no creator row'

def list_articles():
    items, offset, pages = [], '0', 0
    while True:
        d = cli('me', 'contents', '--type', 'article', '--sort', 'ts', '--order', 'desc', '--offset', str(offset), '--limit', '50')
        if d.get('Code') != 0: log('list failed at offset', offset, d.get('Code'), d.get('Message')); return None
        json.dump(d, open(os.path.join(RAW_LIST, 'page%s.json' % offset), 'w', encoding='utf-8'), ensure_ascii=False)
        data = d.get('Data') or {}; items += data.get('Items') or []; pages += 1
        pg = data.get('Paging') or {}
        if pg.get('IsEnd') or pages > 40: break
        if not pg.get('NextOffset'): log('paging incomplete: no NextOffset'); break
        offset = pg['NextOffset']; time.sleep(.3)
    return items

IMG = re.compile(r'<img\b[^>]*>', re.I); ATTR = re.compile(r'([\w-]+)\s*=\s*"([^"]*)"')

def fetch_images(aid, body):
    d = os.path.join(IMAGES, aid); mf = os.path.join(d, 'manifest.json')
    man = json.load(open(mf, encoding='utf-8')) if os.path.exists(mf) else {}
    n_ok = n_fail = 0; idx = len(set(man.values()))
    for tag in IMG.findall(body):
        a = {k.lower(): html.unescape(v) for k, v in ATTR.findall(tag)}
        if a.get('eeimg'): continue                                   # 公式，不是图片
        cands = [a.get(k) for k in ('data-original', 'data-actualsrc', 'src') if a.get(k) and a[k].startswith('http')]
        if not cands: continue
        if any(c in man for c in cands):
            fn = next(man[c] for c in cands if c in man)
            for c in cands: man[c] = fn
            continue
        os.makedirs(d, exist_ok=True)
        got = None
        for url in cands:
            for attempt in range(2):
                try:
                    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36', 'Referer': 'https://zhuanlan.zhihu.com/'})
                    data = urllib.request.urlopen(req, timeout=40).read()
                    if len(data) < 200: raise ValueError('too small')
                    got = data; break
                except Exception as e:
                    err = str(e); time.sleep(1)
            if got: break
        if not got:
            n_fail += 1; open(os.path.join(HERE, 'image-failures.log'), 'a', encoding='utf-8').write('%s\t%s\t%s\n' % (aid, cands[0], err)); continue
        ext = (re.search(r'\.(jpe?g|png|gif|webp)(?:\?|$)', cands[0].lower()) or [None, 'jpg'])[1].replace('jpeg', 'jpg')
        if got[:4] == b'\x89PNG': ext = 'png'
        elif got[:3] == b'GIF': ext = 'gif'
        elif got[:2] == b'\xff\xd8': ext = 'jpg'
        elif got[:4] == b'RIFF': ext = 'webp'
        idx += 1; fn = '%02d.%s' % (idx, ext)
        open(os.path.join(d, fn), 'wb').write(got)
        for c in cands: man[c] = fn
        n_ok += 1
    if man: json.dump(man, open(mf, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    return n_ok, n_fail

def main():
    for p in (RAW_LIST, RAW_CONTENT, IMAGES): os.makedirs(p, exist_ok=True)
    log('=== run', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    if not os.path.exists(CLI): log('CLI not found'); return 2
    items = list_articles()
    if items is None: return 2
    old = [it for it in items if it.get('ContentType') == 'article' and it.get('CreatedAt', 0) < CUTOFF]
    old.sort(key=lambda it: -it['CreatedAt'])
    json.dump(old, open(os.path.join(HERE, 'list.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    by_year = {}
    for it in old: y = datetime.fromtimestamp(it['CreatedAt'], BJ).year; by_year[y] = by_year.get(y, 0) + 1
    log('articles in account:', len(items), '| before 2026:', len(old), '| by year:', json.dumps(dict(sorted(by_year.items()))))
    aid = lambda it: it['Url'].rstrip('/').split('/')[-1]
    todo = [it for it in old if not os.path.exists(os.path.join(RAW_CONTENT, aid(it) + '.json'))]
    remaining, err = creator_remaining()
    log('creator quota remaining:', remaining, err or '', '| full texts still to fetch:', len(todo))
    if todo and remaining is None: log('cannot read quota, stopping without fetching'); return 3
    budget = max(0, (remaining or 0) - RESERVE) if todo else 0
    calls = 0
    for it in todo:
        if calls >= budget: break
        d = cli('me', 'content', '--content-url', it['Url']); calls += 1
        if d.get('Code') != 0 or not (d.get('Data') or {}).get('Body'):
            log('[%d] FAILED %s code=%s %s -- stopping' % (calls, aid(it), d.get('Code'), str(d.get('Message'))[:200])); break
        json.dump(d, open(os.path.join(RAW_CONTENT, aid(it) + '.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        log('[%d] ok %s %d' % (calls, aid(it), len(d['Data']['Body']))); time.sleep(.3)
    # 图片：对所有已下载全文的文章补齐（不消耗 API 额度）
    ok = fail = 0
    for it in old:
        p = os.path.join(RAW_CONTENT, aid(it) + '.json')
        if os.path.exists(p):
            a, b = fetch_images(aid(it), json.load(open(p, encoding='utf-8'))['Data']['Body']); ok += a; fail += b
    have = sum(1 for it in old if os.path.exists(os.path.join(RAW_CONTENT, aid(it) + '.json')))
    after, _ = creator_remaining()
    log('SUMMARY: before-2026 articles %d | full texts on disk %d | still missing %d | content calls this run %d | images downloaded this run %d, failed %d | creator quota remaining now %s'
        % (len(old), have, len(old) - have, calls, ok, fail, after))
    return 0

if __name__ == '__main__':
    sys.exit(main())
