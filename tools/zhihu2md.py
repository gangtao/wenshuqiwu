#!/usr/bin/env python3
"""把知乎 CLI 下载的文章原始 JSON（me content 的返回）转成 Markdown。

用法：python3 tools/zhihu2md.py <raw/content 目录> <list.json> <输出目录，如 2026/>

- 输出文件名、开头信息块与 2026/ 下已有文件一致，正文重新从 HTML 转换，
  保留表格、代码块语言、公式（$...$ / $$...$$）、图注和外链。
- 图片按正文中出现的顺序对应 images/<文章id>/NN.xxx（已下载的本地文件）；
  本地没有的保留原链接。
"""
import json, os, re, sys, urllib.parse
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
    def __init__(self, local_imgs):
        self.local = local_imgs  # {index: relpath}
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
        src = self.local.get(self.img_i) or n.get('data-original') or n.get('src') or ''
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


def main(raw_dir, list_json, out_dir):
    items = json.load(open(list_json, encoding='utf-8'))
    existing = {f.split('-')[3]: f for f in os.listdir(out_dir) if f.endswith('.md') and f[:4].isdigit()}
    n = 0
    for it in items:
        aid = it['Url'].rstrip('/').split('/')[-1]
        d = json.load(open(os.path.join(raw_dir, aid + '.json'), encoding='utf-8'))['Data']
        imgdir = os.path.join(out_dir, 'images', aid)
        local = {}
        if os.path.isdir(imgdir):
            for f in os.listdir(imgdir):
                stem = f.split('.')[0]
                if stem.isdigit():
                    local[int(stem)] = f'images/{aid}/{f}'
        conv = Conv(local)
        soup = BeautifulSoup(d['Body'], 'lxml')
        body = conv.block(soup.body or soup)
        body = re.sub(r'\n{3,}', '\n\n', body).strip()
        date = datetime.fromtimestamp(it['CreatedAt'], BJ).strftime('%Y-%m-%d')
        head = (f"# {d['Title']}\n\n- 链接：{it['Url']}\n- 发表日期：{date}\n"
                f"- 赞同：{it['LikeCount']}　收藏：{it['FavoriteCount']}　评论：{it['CommentCount']}\n\n---\n\n")
        fname = existing.get(aid)
        if not fname:
            print('no existing file for', aid, file=sys.stderr)
            continue
        with open(os.path.join(out_dir, fname), 'w', encoding='utf-8') as f:
            f.write(head + body + '\n')
        n += 1
    print('converted', n)

if __name__ == '__main__':
    main(*sys.argv[1:4])
