#!/usr/bin/env python3
"""把知乎 CLI 下载的文章原始 JSON（me content 的返回）转成 Markdown。

用法：python3 tools/zhihu2md.py <raw/content 目录> <list.json> <输出目录，如 2026/>
      python3 tools/zhihu2md.py <raw/content 目录> <list.json> <仓库根目录> --by-year --images <图片目录>
      （第二种按发表年份分到 <年份>/，复制图片，并生成每年的 index.md；还没下载全文的文章会跳过）

- 输出文件名、开头信息块与 2026/ 下已有文件一致，正文重新从 HTML 转换，
  保留表格、代码块语言、公式（$...$ / $$...$$）、图注和外链。
- 图片按正文中出现的顺序对应 images/<文章id>/NN.xxx（已下载的本地文件）；
  本地没有的保留原链接。
"""
import json, os, re, shutil, sys, urllib.parse
from datetime import datetime, timezone, timedelta
from bs4 import BeautifulSoup, NavigableString, Tag

BJ = timezone(timedelta(hours=8))

def unwrap_link(href):
    if href and href.startswith('https://link.zhihu.com/?target='):
        return urllib.parse.unquote(href.split('target=', 1)[1])
    return href or ''

def esc_cell(s):
    return s.replace('|', '\\|').replace('\n', '<br>').strip()

class Conv:
    def __init__(self, local_imgs, by_url=None):
        self.local = local_imgs  # {index: relpath}
        self.byurl = by_url or {}  # {原图链接: relpath}，有它就按链接对应
        self.img_i = 0

    def inline(self, node):
        out = []
        for c in node.children:
            out.append(self.inl(c))
        return ''.join(out)

    def inl(self, n):
        if isinstance(n, NavigableString):
            t = str(n)
            return t
        if not isinstance(n, Tag):
            return ''
        name = n.name
        if name in ('b', 'strong'):
            t = self.inline(n).strip()
            return f'**{t}**' if t else ''
        if name in ('i', 'em'):
            t = self.inline(n).strip()
            return f'*{t}*' if t else ''
        if name == 'code':
            t = n.get_text()
            tick = '``' if '`' in t else '`'
            return f'{tick}{t}{tick}'
        if name == 'br':
            return '  \n'
        if name == 'a':
            href = unwrap_link(n.get('href'))
            # 链接卡片：知乎把长链接拆成 invisible/visible/ellipsis 三段
            if n.find('span', class_='visible') or n.find('span', class_='invisible'):
                text = href
            else:
                text = self.inline(n).strip() or href
            if n.get('data-draft-type') == 'link-card':
                title = n.get('data-text') or text
                return f'[{title}]({href})'
            return f'[{text}]({href})' if href else text
        if name == 'img':
            return self.img(n)
        if name == 'sup':
            return f'<sup>{self.inline(n)}</sup>'
        if name == 'span':
            return self.inline(n)
        return self.inline(n)

    def img(self, n):
        if n.get('eeimg'):
            tex = n.get('alt') or ''
            if n.get('eeimg') == '2':
                return f'\n\n$$\n{tex}\n$$\n\n'
            return f'${tex}$'
        self.img_i += 1
        hit = next((self.byurl[n.get(k)] for k in ('data-original', 'data-actualsrc', 'src') if n.get(k) in self.byurl), None)
        src = hit or self.local.get(self.img_i) or n.get('data-original') or n.get('src') or ''
        return f'![]({src})'

    def block(self, node, depth=0):
        parts = []
        for c in node.children:
            if isinstance(c, NavigableString):
                t = str(c).strip()
                if t:
                    parts.append(t)
                continue
            if not isinstance(c, Tag):
                continue
            parts.append(self.blk(c, depth))
        return '\n\n'.join(p for p in parts if p and p.strip())

    def blk(self, n, depth=0):
        name = n.name
        if name in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
            lvl = int(name[1])
            return '#' * lvl + ' ' + self.inline(n).strip()
        if name == 'p':
            return self.inline(n).strip()
        if name == 'hr':
            return '---'
        if name == 'blockquote':
            inner = self.block(n) if n.find(['p', 'ul', 'ol', 'pre']) else self.inline(n).strip()
            return '\n'.join('> ' + l if l else '>' for l in inner.split('\n'))
        if name == 'figure':
            img = n.find('img')
            cap = n.find('figcaption')
            s = self.img(img) if img else ''
            if cap and cap.get_text(strip=True):
                s = s.replace('![]', '![' + cap.get_text(strip=True).replace(']', '］') + ']', 1)
                s += '\n\n*' + cap.get_text(strip=True) + '*'
            return s
        if name == 'img':
            return self.img(n)
        if name in ('ul', 'ol'):
            return self.lst(n, depth)
        if name == 'pre':
            code = n.find('code')
            lang = ''
            if code:
                for cl in code.get('class', []):
                    if cl.startswith('language-'):
                        lang = cl[9:]
                text = code.get_text()
            else:
                text = n.get_text()
            if lang == 'text':
                lang = ''
            fence = '````' if '```' in text else '```'
            return f'{fence}{lang}\n{text.rstrip()}\n{fence}'
        if name == 'div':
            return self.block(n, depth)
        if name == 'table':
            return self.table(n)
        if name == 'a' and n.get('data-draft-type') == 'link-card':
            return self.inl(n)
        return self.inl(n).strip()

    def lst(self, n, depth):
        lines = []
        i = 0
        for li in n.children:
            if not isinstance(li, Tag):
                continue
            if li.name in ('ul', 'ol'):  # 知乎有时会把子列表直接嵌在列表里
                lines.append(self.lst(li, depth + 1))
                continue
            i += 1
            mark = f'{i}.' if n.name == 'ol' else '-'
            pad = '  ' * depth
            sub = []
            txt = []
            for c in li.children:
                if isinstance(c, Tag) and c.name in ('ul', 'ol'):
                    sub.append(self.lst(c, depth + 1))
                elif isinstance(c, Tag) and c.name == 'p':
                    txt.append(self.inline(c).strip())
                else:
                    txt.append(self.inl(c))
            lines.append(f'{pad}{mark} ' + ' '.join(t for t in ''.join(txt).split('\n')).strip())
            lines.extend(sub)
        return '\n'.join(lines)

    def table(self, n):
        rows = n.find_all('tr')
        if not rows:
            return ''
        grid = [[esc_cell(self.inline(c)) for c in r.find_all(['th', 'td'])] for r in rows]
        w = max(len(r) for r in grid)
        grid = [r + [''] * (w - len(r)) for r in grid]
        out = ['| ' + ' | '.join(grid[0]) + ' |', '|' + '---|' * w]
        out += ['| ' + ' | '.join(r) + ' |' for r in grid[1:]]
        return '\n'.join(out)


def fname_for(it, aid):
    """日期-文章id-标题.md；标题去掉文件名里不能用的字符，空白换成 -，最多 60 字"""
    date = datetime.fromtimestamp(it['CreatedAt'], BJ).strftime('%Y-%m-%d')
    t = re.sub(r'[\\/:*?"<>|]', '', it['Title']).strip()
    t = re.sub(r'\s+', '-', t)[:60]
    return f"{date}-{aid}-{t}.md"          # 不在 f-string 里写反斜杠，旧版 Python 也能跑

HEAD_RE = re.compile(r'# (.+)\n\n- 链接：(\S+)\n- 发表日期：(\d{4}-\d{2}-\d{2})\n- 赞同：(\d+)　收藏：(\d+)　评论：(\d+)\n')

def rebuild_index(year_dir):
    """按目录里现有的文章重写 <年份>/index.md（标题、日期、赞同、收藏都取自每篇开头的信息块）。"""
    rows = []
    for f in os.listdir(year_dir):
        if not (f.endswith('.md') and f[:4].isdigit()):
            continue
        m = HEAD_RE.match(open(os.path.join(year_dir, f), encoding='utf-8').read(2000))
        if m:
            rows.append((m.group(3), f.split('-')[3], f) + m.groups())
    rows.sort(key=lambda r: (r[0], r[1].zfill(24)), reverse=True)
    year = os.path.basename(os.path.normpath(year_dir))
    with open(os.path.join(year_dir, 'index.md'), 'w', encoding='utf-8') as out:
        out.write(f"# 知乎文章 {year}\n\n共 {len(rows)} 篇。数据取自 {datetime.now(BJ).strftime('%Y-%m-%d')}。\n\n")
        out.write('| 日期 | 标题 | 本地文件 | 赞同 | 收藏 |\n|---|---|---|---|---|\n')
        for date, aid, f, title, url, _, up, fav, cm in rows:
            title = title.replace('|', '｜')
            out.write(f"| {date} | [{title}]({url}) | [md](<{f}>) | {up} | {fav} |\n")
    return len(rows)

def main(raw_dir, list_json, out_dir, by_year=False, img_src=None):
    """by_year：out_dir 是仓库根目录，每篇按发表年份放进 <年份>/，并生成 <年份>/index.md。
    img_src：下载脚本存图片的目录（<img_src>/<文章id>/NN.xxx 加 manifest.json），会复制到 <年份>/images/<文章id>/。"""
    items = json.load(open(list_json, encoding='utf-8'))
    n = missing = 0
    per_year, totals = {}, {}
    for it in items:
        aid = it['Url'].rstrip('/').split('/')[-1]
        year = datetime.fromtimestamp(it['CreatedAt'], BJ).strftime('%Y')
        totals[year] = totals.get(year, 0) + 1
        odir = os.path.join(out_dir, year) if by_year else out_dir
        raw = os.path.join(raw_dir, aid + '.json')
        if not os.path.exists(raw):
            missing += 1
            continue
        os.makedirs(odir, exist_ok=True)
        d = json.load(open(raw, encoding='utf-8'))['Data']
        imgdir = os.path.join(odir, 'images', aid)
        byurl = {}
        src = os.path.join(img_src, aid) if img_src else None
        if src and os.path.isdir(src):
            os.makedirs(imgdir, exist_ok=True)
            for f in os.listdir(src):
                if f == 'manifest.json':
                    byurl = {u: f'images/{aid}/{fn}' for u, fn in json.load(open(os.path.join(src, f), encoding='utf-8')).items()}
                else:
                    shutil.copyfile(os.path.join(src, f), os.path.join(imgdir, f))
        local = {}
        if os.path.isdir(imgdir):
            for f in os.listdir(imgdir):
                stem = f.split('.')[0]
                if stem.isdigit():
                    local[int(stem)] = f'images/{aid}/{f}'
        conv = Conv({} if byurl else local, byurl)
        soup = BeautifulSoup(d['Body'], 'lxml')
        body = conv.block(soup.body or soup)
        body = re.sub(r'\n{3,}', '\n\n', body).strip()
        date = datetime.fromtimestamp(it['CreatedAt'], BJ).strftime('%Y-%m-%d')
        head = (f"# {d['Title']}\n\n- 链接：{it['Url']}\n- 发表日期：{date}\n"
                f"- 赞同：{it['LikeCount']}　收藏：{it['FavoriteCount']}　评论：{it['CommentCount']}\n\n---\n\n")
        existing = {f.split('-')[3]: f for f in os.listdir(odir) if f.endswith('.md') and f[:4].isdigit()}
        fname = existing.get(aid) or fname_for(it, aid)
        with open(os.path.join(odir, fname), 'w', encoding='utf-8') as f:
            f.write(head + body + '\n')
        per_year.setdefault(year, []).append((it, fname))
        n += 1
    if by_year:
        for year in per_year:
            rebuild_index(os.path.join(out_dir, year))
    print('converted', n, '| not downloaded yet', missing)
    return per_year

if __name__ == '__main__':
    a = sys.argv[1:]
    img = a[a.index('--images') + 1] if '--images' in a else None
    main(a[0], a[1], a[2], by_year='--by-year' in a, img_src=img)
