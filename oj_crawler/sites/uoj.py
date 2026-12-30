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
from ..utils import decode_html, html_to_markdown


class UojAdapter(SiteAdapter):
    name = "uoj"
    display_name = "UOJ"
    homepage = "https://uoj.ac/problems"
    delay = 1.5

    def list_problems(self, limit: Optional[int] = None) -> Iterator[dict]:
        page = 1
        seen = set()
        while True:
            resp = self.get(f"https://uoj.ac/problems?page={page}")
            soup = BeautifulSoup(decode_html(resp), "lxml")
            fresh = 0
            for a in soup.select('a[href*="/problem/"]'):
                m = re.search(r"/problem/(\d+)(?:$|[?#])", a.get("href", ""))
                if not m:
                    continue
                pid = m.group(1)
                if pid in seen:
                    continue
                seen.add(pid)
                fresh += 1
                yield {
                    "id": pid,
                    "title": a.get_text(" ", strip=True),
                    "url": f"https://uoj.ac/problem/{pid}",
                }
            if fresh == 0:
                break
            page += 1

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