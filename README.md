# 闻数起舞

我的个人博客：关注 AI 和大数据。文章首发在[知乎专栏](https://www.zhihu.com/people/gangtao)，这里保存每篇的 Markdown 原文，并用 GitHub Pages 发布成网站：

**https://gangtao.github.io/wenshuqiwu/**

## 目录结构

| 位置 | 内容 |
|---|---|
| `2018/` … `2026/` | 知乎专栏的文章，按发表年份分目录。每篇一个 `日期-知乎文章id-标题.md`，图片在 `<年份>/images/<文章id>/`，`index.md` 是当年的文章列表 |
| `old/` | 2019–2020 年的旧文，每篇一个文件夹（`index.md` 加图片） |
| `site/` | 网站的构建脚本、页面模板和样式 |
| `tools/zhihu2md.py` | 把知乎 CLI 下载的文章原始数据转成 Markdown |
| `tools/zhihu_sync.py` | 每天同步用：找出仓库里还没有的知乎文章，取全文和图片，转成 Markdown，并更新赞同收藏数 |
| `tools/zhihu_fetch_history.py` | 用知乎 CLI 批量下载某个时间之前的全部文章和图片（在额度内，可续传） |
| `.github/workflows/pages.yml` | 推送到 master 后自动构建并发布网站 |

## 加一篇新文章

1. 在装了知乎 CLI 的电脑上运行 `python tools/zhihu_sync.py`（需要 `beautifulsoup4` 和 `lxml`）。它会找出仓库里还没有的文章，下载全文和图片，转成 Markdown 放进当年的目录，并重写当年的 `index.md`。脚本只改文件，不做 git 操作。
   文件开头保留这几行信息，网站靠它们读取标题、日期和数据：

   ```
   # 标题

   - 链接：https://zhuanlan.zhihu.com/p/<文章id>
   - 发表日期：2026-12-14
   - 赞同：0　收藏：0　评论：0

   ---
   ```

2. 推送到 master，几分钟后网站自动更新。

## 本地预览

```bash
pip install -r site/requirements.txt
python3 site/build.py
python3 -m http.server -d _site 8000   # 打开 http://localhost:8000
```

数学公式用随站附带的 [KaTeX](https://katex.org)（MIT 许可，见 `site/assets/katex/LICENSE`）渲染，网站不依赖任何外部字体或脚本，国内访问也不受影响。
