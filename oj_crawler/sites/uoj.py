"""UOJ 适配器（PHP 静态页，题面 LaTeX 多）。

实测结构：
- 列表页链接是绝对地址 `https://uoj.ac/problem/1`
- 题面：`article.uoj-article`，样例为 `<h4>输入 #1</h4><pre>...</pre>` / `<h4>输出 #1</h4><pre>...</pre>`（NOIP 导入题是 h2/h3 级别，老题用英文 `input` / `output`）
- 标题：`h1.page-header`，形如 `#1. A + B Problem`
"""

from __future__ import annotations

import re
from typing import Iterator, Optional

from bs4 import BeautifulSoup

from ..base import Problem, SiteAdapter
from ..utils import decode_html, html_to_markdown, max_int_from_links


_SAMPLE_LABEL_RE = re.compile(r"^(input|输入|output|输出)(\s*#?\s*\d+)?$", re.I)


def _parse_samples(node) -> list[dict]:
    """从 `article.uoj-article` 中按 `<h4>输入 #k</h4><pre>`（新版是 `<h3>输入 #k</h3>`）配对样例。

    新版 UOJ/NOIP 导入题用中文标题（`输入 #1` / `输出 #1`，且级别可能是 h2/h3/h4），
    老题用英文（`input` / `output`），两种都认；`输入输出样例 #1`、`输入格式` 等标题不匹配。
    """
    samples: list[dict] = []
    cur: dict = {}
    for h in node.find_all(["h2", "h3", "h4", "h5"]):
        label = h.get_text(" ", strip=True)
        m = _SAMPLE_LABEL_RE.match(label)
        if not m:
            continue
        pre = h.find_next("pre")
        if pre is None:
            continue
        kind = "in" if m.group(1).lower() in ("input", "输入") else "out"
        val = pre.get_text("\n").strip("\n ")
        if kind == "in":
            if cur.get("input") is not None and cur.get("output") is not None:
                samples.append(cur)
            cur = {"input": val}
        else:
            cur["output"] = val
            if "input" in cur:
                samples.append(cur)
                cur = {}
    if cur.get("input") is not None and cur.get("output") is not None:
        samples.append(cur)
    return samples


class UojAdapter(SiteAdapter):
    name = "uoj"
    display_name = "UOJ"
    homepage = "https://uoj.ac/problems"
    delay = 1.5

    def _parse_page(self, page: int):
        resp = self.get(f"https://uoj.ac/problems?page={page}")
        soup = BeautifulSoup(decode_html(resp), "lxml")
        refs = []
        for a in soup.select('a[href*="/problem/"]'):
            m = re.search(r"/problem/(\d+)(?:$|[?#])", a.get("href", ""))
            if not m:
                continue
            pid = m.group(1)
            refs.append(
                {
                    "id": pid,
                    "title": a.get_text(" ", strip=True),
                    "url": f"https://uoj.ac/problem/{pid}",
                }
            )
        return refs, max_int_from_links(soup, r"page=(\d+)")

    def list_problems(self, limit: Optional[int] = None) -> Iterator[dict]:
        first_refs, max_page = self._parse_page(1)
        if max_page >= 1:
            pages = list(range(max_page, 0, -1)) if self.order == "latest" else list(range(1, max_page + 1))
        else:
            pages = list(range(1, 200))
        seen = set()
        for page in pages:
            refs = first_refs if page == 1 else self._parse_page(page)[0]
            fresh = 0
            for r in refs:
                if r["id"] in seen:
                    continue
                seen.add(r["id"])
                fresh += 1
                yield r
            if fresh == 0 and page > 1:
                break

    def fetch_problem(self, ref: dict) -> Problem:
        resp = self.get(ref["url"])
        soup = BeautifulSoup(decode_html(resp), "lxml")
        node = soup.select_one("article.uoj-article") or soup.select_one("div.uoj-content")
        html = str(node) if node else ""

        samples = _parse_samples(node) if node is not None else []

        title_node = soup.select_one("h1.page-header") or soup.select_one("h1")
        title = title_node.get_text(" ", strip=True) if title_node else ref.get("title", "")

        return Problem(
            site=self.name,
            problem_id=ref["id"],
            title=title,
            url=ref["url"],
            statement_html=html,
            statement_markdown=html_to_markdown(html),
            samples=samples,
            metadata={},
        )