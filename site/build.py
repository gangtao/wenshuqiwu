#!/usr/bin/env python3
"""闻数起舞 博客站点构建脚本。

读取仓库里的文章（<年份>/*.md 和 old/*/index.md），生成静态网站到 _site/，
由 GitHub Actions 发布到 GitHub Pages。

本地预览：
    pip install -r site/requirements.txt
    python3 site/build.py
    python3 -m http.server -d _site 8000
"""
import hashlib
import html
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone
from email.utils import format_datetime

import markdown
import pygments
from jinja2 import Environment, FileSystemLoader
from pygments.formatters import HtmlFormatter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, 'site')
OUT = os.path.join(ROOT, os.environ.get('OUT_DIR', '_site'))
SITE_URL = os.environ.get('SITE_URL', 'https://gangtao.github.io/wenshuqiwu/').rstrip('/') + '/'

CONFIG = {
    'title': '闻数起舞',
    'tagline': '关注 AI 和大数据',
    'description': '闻数起舞：关注 AI 和大数据。智能体、论文解读、开源项目和数据工程的中文文章。',
    'author': 'gangtao',
    'zhihu': 'https://www.zhihu.com/people/gangtao',
    'github': 'https://github.com/gangtao/wenshuqiwu',
}

# 按标题关键词归类，一篇可以有多个专题；顺序就是首页筛选按钮的顺序
TOPICS = [
    ('agents', '智能体', r'agent|智能体|harness|脚手架|mcp|skill|技能|多智能体'),
    ('papers', '论文解读', r'论文|arxiv|survey|综述|研究|报告'),
    ('github', '开源项目', r'github|开源|star'),
    ('coding', 'AI 编程', r'claude code|codex|cursor|编程|程序员|工程师|代码|vibe'),
    ('data', '数据', r'数据|iceberg|sql|kafka|流处理|数据库|向量|olap|湖'),
    ('models', '模型与产业', r'openai|anthropic|deepseek|gemini|模型|gpt|claude|qwen|英伟达|黄仁勋|融资|发布'),
]


def slug_heading(value, sep='-'):
    v = re.sub(r'[\s]+', sep, value.strip().lower())
    v = re.sub(r'[^\w一-鿿\-]', '', v)
    return v or 'section'


MATH_INLINE = re.compile(r'(?<![\\$\w])\$(?=\S)([^$\n]{1,300}?)(?<=\S)\$(?![\w$])')
MATH_BLOCK = re.compile(r'^\$\$\n(.+?)\n\$\$$', re.S | re.M)


def protect_math(text):
    """把 $..$ / $$..$$ 换成占位符，避免被 Markdown 当成强调符号。
    行内公式要求含 \\ _ ^ { } 之一或以字母开头、且不含中文，避免把“$20/月”这样的价格误当公式。"""
    store = []

    def keep(s, display):
        store.append((s, display))
        return f'@@MATH{len(store) - 1}@@'

    def inline(m):
        body = m.group(1)
        if re.search(r'[\u3000-\u9fff\uff00-\uffef]', body) or not (
                re.search(r'[\\_^{}]', body) or re.match(r'[A-Za-z]', body)):
            return m.group(0)
        return keep(body, False)

    # 代码块里的 $ 不处理
    parts = re.split(r'(```.*?```|`[^`\n]*`)', text, flags=re.S)
    parts = [p if p.startswith('`') else MATH_INLINE.sub(inline, MATH_BLOCK.sub(
        lambda m: '\n' + keep(m.group(1), True) + '\n', p)) for p in parts]
    return ''.join(parts), store


def restore_math(h, store):
    def rep(m):
        s, display = store[int(m.group(1))]
        s = html.escape(s)
        if display:
            return f'<div class="math">\\[{s}\\]</div>'
        return f'<span class="math">\\({s}\\)</span>'
    h = re.sub(r'<p>@@MATH(\d+)@@</p>', rep, h)
    return re.sub(r'@@MATH(\d+)@@', rep, h)


def md_to_html(text):
    text, store = protect_math(text)
    md = markdown.Markdown(
        extensions=['tables', 'fenced_code', 'codehilite', 'toc', 'sane_lists', 'nl2br'],
        extension_configs={
            'codehilite': {'guess_lang': False, 'css_class': 'hl'},
            'toc': {'slugify': slug_heading, 'toc_depth': '2-3'},
        },
        output_format='html5',
    )
    h = md.convert(text)
    toc = md.toc_tokens
    h = restore_math(h, store)
    # 图片段落 + 紧跟的斜体段落 => figure / figcaption
    h = re.sub(r'<p>(<img [^>]+>)</p>\s*<p><em>(.+?)</em></p>',
               r'<figure>\1<figcaption>\2</figcaption></figure>', h)
    h = re.sub(r'<p>(<img [^>]+>)</p>', r'<figure>\1</figure>', h)
    h = h.replace('<img ', '<img loading="lazy" decoding="async" ')
    h = re.sub(r'<a href="(https?://[^"]+)"', r'<a href="\1" target="_blank" rel="noopener"', h)
    h = re.sub(r'<table>', '<div class="table-wrap"><table>', h)
    h = h.replace('</table>', '</table></div>')
    return h, toc, bool(store)


def plain(md_text, n=110):
    t = re.sub(r'```.*?```', '', md_text, flags=re.S)
    keep = []
    for line in t.split('\n'):
        l = line.strip()
        if not l or l.startswith(('#', '|', '---', '![', '*图', '$$')):
            continue
        keep.append(re.sub(r'^(?:[-*>]|\d+\.)\s+', '', l))
        if sum(len(k) for k in keep) > n * 2:
            break
    t = ' '.join(keep)
    t = re.sub(r'!\[[^\]]*\]\([^)]*\)', '', t)
    t = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', t)
    t = re.sub(r'[*_`>#|]', '', t)
    t = re.sub(r'\s+', ' ', t).strip()
    return t[:n] + ('…' if len(t) > n else '')


def topics_for(title):
    low = title.lower()
    out = [(k, name) for k, name, pat in TOPICS if re.search(pat, low)]
    return out[:3]


HEAD_RE = re.compile(r'^# (.+?)\n\n- 链接：(\S+)\n- 发表日期：(\d{4}-\d{2}-\d{2})\n- 赞同：(\d+)　收藏：(\d+)　评论：(\d+)\n\n---\n\n', re.S)


def load_new():
    """读取所有按年份命名的目录（2026/、2027/ ...）里的文章。"""
    posts = []
    for yd in sorted(d for d in os.listdir(ROOT) if re.fullmatch(r'\d{4}', d)):
        posts += load_year(os.path.join(ROOT, yd), yd)
    return posts


def load_year(src, yd):
    posts = []
    for f in sorted(os.listdir(src)):
        if not (f.endswith('.md') and f[:4].isdigit()):
            continue
        text = open(os.path.join(src, f), encoding='utf-8').read()
        m = HEAD_RE.match(text)
        if not m:
            print('skip (no header):', f, file=sys.stderr)
            continue
        title, url, date, up, fav, cm = m.groups()
        aid = url.rstrip('/').split('/')[-1]
        body = text[m.end():]
        body = body.replace(f'](images/{aid}/', '](')
        posts.append({
            'kind': 'new', 'id': aid, 'title': title, 'zhihu': url, 'date': date,
            'up': int(up), 'fav': int(fav), 'comments': int(cm),
            'body': body, 'source': f'{yd}/{f}',
            'imgdir': os.path.join(src, 'images', aid),
            'path': f'posts/{aid}/', 'topics': topics_for(title),
        })
    return posts


def load_old():
    posts = []
    src = os.path.join(ROOT, 'old')
    if not os.path.isdir(src):
        return posts
    for d in sorted(os.listdir(src)):
        p = os.path.join(src, d, 'index.md')
        if not os.path.isfile(p):
            continue
        text = open(p, encoding='utf-8').read()
        lines = text.split('\n')
        title = lines[0][2:].strip() if lines and lines[0].startswith('# ') else d
        rest = '\n'.join(lines[1:])
        subtitle = ''
        m = re.match(r'\s*## (.+)\n', rest)
        if m:
            subtitle = m.group(1).strip()
            rest = rest[m.end():]
        en = ''
        try:
            raw = json.load(open(os.path.join(src, d, 'raw.json'), encoding='utf-8'))
            if raw and raw[0].get('tag') == 'H1':
                en = raw[0].get('text', '')
        except Exception:
            pass
        # 图片文件名可能含 * 等字符，编码一下
        rest = re.sub(r'!\[([^\]]*)\]\(([^)\s]+)\)',
                      lambda m: f'![{m.group(1)}]({m.group(2) if m.group(2).startswith("http") else m.group(2).replace("*", "%2A")})', rest)
        posts.append({
            'kind': 'old', 'id': d, 'title': title, 'subtitle': subtitle, 'en': en,
            'date': '', 'up': 0, 'fav': 0, 'comments': 0, 'body': rest,
            'source': f'old/{d}/index.md', 'imgdir': os.path.join(src, d),
            'path': f'old/{d}/', 'topics': [('old', '旧文')],
        })
    return posts


def rel(depth):
    return '../' * depth or './'


def write(path, content):
    full = os.path.join(OUT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, 'w', encoding='utf-8') as f:
        f.write(content)


def copy_images(post):
    d = post['imgdir']
    if not os.path.isdir(d):
        return
    dest = os.path.join(OUT, post['path'])
    os.makedirs(dest, exist_ok=True)
    for f in os.listdir(d):
        if f in ('index.md', 'raw.json'):
            continue
        s = os.path.join(d, f)
        if os.path.isfile(s):
            t = os.path.join(dest, f)
            if not os.path.exists(t):
                try:
                    os.link(s, t)
                except OSError:
                    shutil.copy2(s, t)


def asset_version():
    """样式和脚本地址后面的版本号：这些文件的内容一变它就变，浏览器不会沿用缓存里的旧文件。"""
    h = hashlib.sha1()
    for name in ('style.css', 'app.js', 'hero.js'):
        with open(os.path.join(SITE, 'assets', name), 'rb') as f:
            h.update(f.read())
    h.update(pygments.__version__.encode())          # code.css 由 pygments 生成
    return h.hexdigest()[:8]


def main():
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    env = Environment(loader=FileSystemLoader(os.path.join(SITE, 'templates')), autoescape=True)
    env.globals.update(cfg=CONFIG, site_url=SITE_URL, year=datetime.now().year, av=asset_version())

    new = load_new()
    new.sort(key=lambda p: (p['date'], p['id']), reverse=True)
    old = load_old()
    old.sort(key=lambda p: p['title'])

    for p in new + old:
        p['summary'] = plain(p['body'])
        p['minutes'] = max(1, round(len(re.sub(r'\s', '', p['body'])) / 450))

    # 文章页
    for i, p in enumerate(new + old):
        h, toc, has_math = md_to_html(p['body'])
        depth = p['path'].count('/')
        if p['kind'] == 'new':
            newer = new[i - 1] if i > 0 else None
            older = new[i + 1] if i + 1 < len(new) else None
        else:
            newer = older = None
        page = env.get_template('post.html').render(
            root=rel(depth), p=p, content=h, toc=toc, has_math=has_math,
            newer=newer, older=older, page_title=p['title'])
        write(p['path'] + 'index.html', page)
        copy_images(p)

    total_up = sum(p['up'] for p in new)
    total_fav = sum(p['fav'] for p in new)
    featured = sorted(new, key=lambda p: (p['fav'], p['up']), reverse=True)[:6]
    months = []
    for p in new:
        ym = p['date'][:7]
        if not months or months[-1][0] != ym:
            months.append((ym, []))
        months[-1][1].append(p)
    topic_counts = []
    for k, name, _ in TOPICS:
        c = sum(1 for p in new if any(t[0] == k for t in p['topics']))
        if c:
            topic_counts.append((k, name, c))

    search = [{'t': p['title'], 'u': p['path'], 'd': p['date'], 's': p['summary'][:60],
               'k': [t[0] for t in p['topics']], 'o': p['kind'] == 'old',
               'e': p.get('en', '')} for p in new + old]

    write('index.html', env.get_template('index.html').render(
        root='./', new=new, months=months, featured=featured, topics=topic_counts,
        total_up=total_up, total_fav=total_fav, n_old=len(old), page_title=None))
    write('old/index.html', env.get_template('old.html').render(
        root='../', old=old, page_title='旧文（2019–2020）'))
    y0, y1 = (new[-1]['date'][:4], new[0]['date'][:4]) if new else ('', '')
    span = y0 if y0 == y1 else f'{y0}–{y1}'          # 专栏文章覆盖的年份，如 2018–2026
    write('archive/index.html', env.get_template('archive.html').render(
        root='../', new=new, old=old, months=months, span=span, page_title='归档'))
    write('about/index.html', env.get_template('about.html').render(
        root='../', n_new=len(new), n_old=len(old), total_up=total_up, total_fav=total_fav,
        span=span, page_title='关于'))
    write('404.html', env.get_template('404.html').render(root=SITE_URL, page_title='找不到页面'))
    write('search.json', json.dumps(search, ensure_ascii=False, separators=(',', ':')))

    # 订阅和站点地图
    items = []
    for p in new[:30]:
        dt = datetime.strptime(p['date'], '%Y-%m-%d').replace(tzinfo=timezone.utc)
        items.append(
            f"<item><title>{html.escape(p['title'])}</title><link>{SITE_URL}{p['path']}</link>"
            f"<guid>{SITE_URL}{p['path']}</guid><pubDate>{format_datetime(dt)}</pubDate>"
            f"<description>{html.escape(p['summary'])}</description></item>")
    write('feed.xml', '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>'
          f"<title>{CONFIG['title']}</title><link>{SITE_URL}</link>"
          f"<description>{CONFIG['description']}</description><language>zh-CN</language>"
          + ''.join(items) + '</channel></rss>\n')
    urls = [''] + ['archive/', 'old/', 'about/'] + [p['path'] for p in new + old]
    write('sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
          + ''.join(f'<url><loc>{SITE_URL}{u}</loc></url>' for u in urls) + '</urlset>\n')
    write('robots.txt', f'User-agent: *\nAllow: /\nSitemap: {SITE_URL}sitemap.xml\n')
    write('.nojekyll', '')

    # 静态资源
    shutil.copytree(os.path.join(SITE, 'assets'), os.path.join(OUT, 'assets'))
    css = HtmlFormatter(style='friendly').get_style_defs('.hl')
    css_dark = HtmlFormatter(style='monokai').get_style_defs('.hl')
    css_dark = '\n'.join('@media (prefers-color-scheme: dark){' + l + '}' for l in css_dark.splitlines() if l.startswith('.hl'))
    with open(os.path.join(OUT, 'assets', 'code.css'), 'w') as f:
        f.write(css + '\n' + css_dark + '\n.hl{background:transparent!important}\n')
    print(f'built {len(new)} new + {len(old)} old posts -> {OUT}')


if __name__ == '__main__':
    main()
