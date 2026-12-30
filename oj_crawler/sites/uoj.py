"""UOJ 适配器（PHP 静态页，题面 LaTeX 多）。

实测结构：
- 列表页链接是绝对地址 `https://uoj.ac/problem/1`
- 题面：`article.uoj-article`，样例以 `<h4>input</h4><pre>...</pre>` / `<h4>output</h4><pre>...</pre>`
- 标题：`h1.page-header`，形如 `#1. A + B Problem`
"""

from __future__ import annotations

import re
from typing import Iterator, Optional

from bs4 import BeautifulSoup

from ..base import Problem, SiteAdapter
from ..utils import decode_html, html_to_markdown, max_int_from_links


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

        samples = []
        cur: dict = {}
        if node is not None:
            for h4 in node.find_all("h4"):
                label = h4.get_text(" ", strip=True).lower()
                pre = h4.find_next("pre")
                if pre is None:
                    continue
                val = pre.get_text("\n").strip("\n ")
                if label.startswith("input"):
                    if cur.get("input") is not None and cur.get("output") is not None:
                        samples.append(cur)
                    cur = {"input": val}
                elif label.startswith("output"):
                    cur["output"] = val
                    if "input" in cur:
                        samples.append(cur)
                        cur = {}
        if cur.get("input") is not None and cur.get("output") is not None:
            samples.append(cur)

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