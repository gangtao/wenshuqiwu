#!/usr/bin/env python3
"""每天把知乎专栏的新文章同步进这个仓库。

做三件事，只改工作区，不做任何 git 操作：
1. 用知乎官方 CLI 列出本人全部文章，找出仓库里还没有的（按文件名里的文章 id 判断）。
2. 逐篇取全文、下载图片，用 zhihu2md 转成 Markdown，放进 <发表年份>/，重写当年的 index.md。
3. 把已有文章开头信息块里的赞同、收藏、评论数更新成最新的（--no-stats 可关掉）。

取全文每篇消耗 1 次“创作能力”额度；默认给当天别的用途留 20 次，额度不够就停，
没取到的文章下次运行会接着取。列表和额度查询不消耗这项额度。
脚本不读取、不打印任何凭据，凭据由 CLI 自己从钥匙串里取。

用法（需要 beautifulsoup4 和 lxml）：
    python tools/zhihu_sync.py [--work 目录] [--cli CLI路径] [--reserve 20] [--no-stats]
"""
import argparse, html, json, os, re, subprocess, sys, time, urllib.request
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BJ = timezone(timedelta(hours=8))
STAT_RE = re.compile(r'^- 赞同：(\d+)　收藏：(\d+)　评论：(\d+)$', re.M)
IMG = re.compile(r'<img\b[^>]*>', re.I)
ATTR = re.compile(r'([\w-]+)\s*=\s*"([^"]*)"')
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36'


def aid_of(it):
    return it['Url'].rstrip('/').split('/')[-1]


class Cli:
    def __init__(self, path):
        self.path = path

    def run(self, *args):
        try:
            r = subprocess.run([self.path] + list(args), capture_output=True, text=True, timeout=90)
            return json.loads(r.stdout)
        except Exception as e:
            return {'Code': -1, 'Message': 'CLI 调用失败：%s' % str(e)[:200]}

    def creator_remaining(self):
        q = self.run('quota', '--api-id', 'creator')
        if q.get('Code') != 0:
            return None
        for row in q.get('Data') or []:
            if row.get('APIID') == 'creator':
                return row.get('RemainingQuota')
        return None

    def list_articles(self):
        items, offset, pages = [], '0', 0
        while True:
            d = self.run('me', 'contents', '--type', 'article', '--sort', 'ts', '--order', 'desc',
                         '--offset', str(offset), '--limit', '50')
            if d.get('Code') != 0:
                print('列表读取失败：offset', offset, d.get('Code'), d.get('Message'))
                return None
            data = d.get('Data') or {}
            items += data.get('Items') or []
            pages += 1
            pg = data.get('Paging') or {}
            if pg.get('IsEnd') or pages > 60:
                break
            if not pg.get('NextOffset'):
                print('分页信息不完整，列表可能不全')
                return None
            offset = pg['NextOffset']
            time.sleep(.3)
        return [it for it in items if it.get('ContentType') == 'article']


def known_articles():
    """仓库里已有的文章：{文章id: 文件路径}"""
    known = {}
    for yd in os.listdir(ROOT):
        if not re.fullmatch(r'\d{4}', yd):
            continue
        for f in os.listdir(os.path.join(ROOT, yd)):
            if f.endswith('.md') and f[:4].isdigit() and len(f.split('-')) > 3:
                known[f.split('-')[3]] = os.path.join(ROOT, yd, f)
    return known


def fetch_images(work, aid, body, failures):
    """下载正文里的图片到 <work>/images/<id>/NN.xxx，并记下 原图链接 → 文件名（manifest.json）。"""
    d = os.path.join(work, 'images', aid)
    mf = os.path.join(d, 'manifest.json')
    man = json.load(open(mf, encoding='utf-8')) if os.path.exists(mf) else {}
    idx = len(set(man.values()))
    for tag in IMG.findall(body):
        a = {k.lower(): html.unescape(v) for k, v in ATTR.findall(tag)}
        if a.get('eeimg'):                                  # 公式，不是图片
            continue
        cands = [a[k] for k in ('data-original', 'data-actualsrc', 'src') if a.get(k, '').startswith('http')]
        if not cands:
            continue
        hit = [man[c] for c in cands if c in man]
        if hit:
            for c in cands:
                man[c] = hit[0]
            continue
        os.makedirs(d, exist_ok=True)
        got, err = None, ''
        for url in cands:
            for _ in range(2):
                try:
                    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Referer': 'https://zhuanlan.zhihu.com/'})
                    data = urllib.request.urlopen(req, timeout=40).read()
                    if len(data) < 200:
                        raise ValueError('文件太小')
                    got = data
                    break
                except Exception as e:
                    err = str(e)
                    time.sleep(1)
            if got:
                break
        if not got:
            failures.append((aid, cands[0], err))
            continue
        ext = 'jpg'
        if got[:4] == b'\x89PNG':
            ext = 'png'
        elif got[:3] == b'GIF':
            ext = 'gif'
        elif got[:4] == b'RIFF':
            ext = 'webp'
        idx += 1
        fn = '%02d.%s' % (idx, ext)
        with open(os.path.join(d, fn), 'wb') as f:
            f.write(got)
        for c in cands:
            man[c] = fn
    if man:
        os.makedirs(d, exist_ok=True)
        json.dump(man, open(mf, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)


def refresh_stats(items, known):
    """把已有文章信息块里的赞同、收藏、评论数改成列表里的最新值。返回改动过的文件。"""
    changed = []
    for it in items:
        path = known.get(aid_of(it))
        if not path:
            continue
        text = open(path, encoding='utf-8').read()
        m = STAT_RE.search(text[:2000])
        new = (str(it.get('LikeCount', 0)), str(it.get('FavoriteCount', 0)), str(it.get('CommentCount', 0)))
        if m and m.groups() != new:
            line = '- 赞同：%s　收藏：%s　评论：%s' % new
            with open(path, 'w', encoding='utf-8') as f:
                f.write(text[:m.start()] + line + text[m.end():])
            changed.append(path)
    return changed


def main():
    ap = argparse.ArgumentParser(description='把知乎专栏的新文章同步进仓库')
    ap.add_argument('--work', default=os.path.expanduser('~/Downloads/zhihu-articles-sync'), help='放原始数据和图片的工作目录（仓库外）')
    ap.add_argument('--cli', default=os.path.expanduser('~/Library/Application Support/zhihu-cli/current/zhihu-cli'))
    ap.add_argument('--reserve', type=int, default=20, help='给当天别的用途留的“创作能力”次数')
    ap.add_argument('--no-stats', action='store_true', help='不更新已有文章的赞同、收藏、评论数')
    args = ap.parse_args()
    raw_dir = os.path.join(args.work, 'raw', 'content')
    os.makedirs(raw_dir, exist_ok=True)
    if not os.path.exists(args.cli):
        print('找不到知乎 CLI：', args.cli)
        return 2
    cli = Cli(args.cli)

    items = cli.list_articles()
    if items is None:
        return 2
    known = known_articles()
    new = sorted((it for it in items if aid_of(it) not in known), key=lambda it: it['CreatedAt'])
    print('账号文章 %d 篇 | 仓库已有 %d 篇 | 新文章 %d 篇' % (len(items), len(known), len(new)))

    calls, failures, added, pending = 0, [], [], []
    if new:
        todo = [it for it in new if not os.path.exists(os.path.join(raw_dir, aid_of(it) + '.json'))]
        remaining = cli.creator_remaining() if todo else None
        budget = max(0, (remaining or 0) - args.reserve) if todo else 0
        if todo:
            print('“创作能力”额度剩 %s 次，留 %d 次，本次最多取 %d 篇全文' % (remaining, args.reserve, budget))
        for it in todo:
            if calls >= budget:
                break
            d = cli.run('me', 'content', '--content-url', it['Url'])
            calls += 1
            if d.get('Code') != 0 or not (d.get('Data') or {}).get('Body'):
                print('取全文失败，停止：', aid_of(it), d.get('Code'), str(d.get('Message'))[:200])
                break
            json.dump(d, open(os.path.join(raw_dir, aid_of(it) + '.json'), 'w', encoding='utf-8'), ensure_ascii=False)
            time.sleep(.3)
        ready = [it for it in new if os.path.exists(os.path.join(raw_dir, aid_of(it) + '.json'))]
        pending = [it for it in new if it not in ready]
        for it in ready:
            body = json.load(open(os.path.join(raw_dir, aid_of(it) + '.json'), encoding='utf-8'))['Data']['Body']
            fetch_images(args.work, aid_of(it), body, failures)
        if ready:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import zhihu2md
            list_json = os.path.join(args.work, 'new-list.json')
            json.dump(ready, open(list_json, 'w', encoding='utf-8'), ensure_ascii=False)
            zhihu2md.main(raw_dir, list_json, ROOT, by_year=True, img_src=os.path.join(args.work, 'images'))
            added = ready

    stats = []
    if not args.no_stats:
        stats = refresh_stats(items, known)
        if stats:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import zhihu2md
            for yd in sorted({os.path.dirname(p) for p in stats}):
                zhihu2md.rebuild_index(yd)

    # 提交说明，供后面的 git commit 使用
    parts = []
    if added:
        parts.append('新增 %d 篇' % len(added))
    if stats:
        parts.append('更新 %d 篇的赞同收藏数' % len(stats))
    msg = '同步知乎文章：' + ('，'.join(parts) if parts else '没有变化') + '\n'
    if added:
        msg += '\n' + '\n'.join('- %s %s' % (datetime.fromtimestamp(it['CreatedAt'], BJ).strftime('%Y-%m-%d'), it['Title']) for it in added) + '\n'
    with open(os.path.join(args.work, 'commit-msg.txt'), 'w', encoding='utf-8') as f:
        f.write(msg)

    for it in added:
        print('新增：%s %s' % (datetime.fromtimestamp(it['CreatedAt'], BJ).strftime('%Y-%m-%d'), it['Title']))
    for it in pending:
        print('额度不够，下次再取：%s' % it['Title'])
    for aid, url, err in failures:
        print('图片下载失败（正文里保留原链接）：%s %s %s' % (aid, url, err))
    after = cli.creator_remaining() if calls else None
    print('SUMMARY: 新文章 %d | 已加入 %d | 待下次 %d | 更新数据 %d 篇 | 图片失败 %d | 取全文 %d 次%s | CHANGED=%s'
          % (len(new), len(added), len(pending), len(stats), len(failures), calls,
             (' | 创作能力额度还剩 %s' % after) if after is not None else '', 'yes' if (added or stats) else 'no'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
