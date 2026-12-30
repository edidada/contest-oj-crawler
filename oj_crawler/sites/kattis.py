"""Kattis（open.kattis.com）适配器。

说明：Kattis 列表页没有分页链接（分页靠前端），也没有发布时间字段，
所以「latest」无法按时间排序，统一按站点默认顺序（字母序分页）逐页抓取。
"""

from __future__ import annotations

from typing import Iterator, Optional

from bs4 import BeautifulSoup

from ..base import Problem, SiteAdapter
from ..utils import decode_html, extract_pre_pairs, html_to_markdown


class KattisAdapter(SiteAdapter):
    name = "kattis"
    display_name = "Kattis (open)"
    homepage = "https://open.kattis.com/problems"
    delay = 1.5

    def _parse_page(self, page: int):
        resp = self.get(f"https://open.kattis.com/problems?page={page}")
        soup = BeautifulSoup(decode_html(resp), "lxml")
        refs = []
        for a in soup.select('a[href^="/problems/"]'):
            parts = [p for p in a["href"].split("/") if p]
            if len(parts) != 2:
                continue
            slug = parts[1]
            if slug in ("problems",):
                continue
            refs.append(
                {
                    "id": slug,
                    "title": a.get_text(" ", strip=True),
                    "url": f"https://open.kattis.com/problems/{slug}",
                }
            )
        return refs

    def list_problems(self, limit: Optional[int] = None) -> Iterator[dict]:
        seen = set()
        # 分页按钮形如 data-page="2" data-page-param="page"，页码从 1 开始；?page=1 就是第 1 页（?page=0 与不传等价）
        page = 1
        while page <= 200:
            refs = self._parse_page(page)
            fresh = 0
            for r in refs:
                if r["id"] in seen:
                    continue
                seen.add(r["id"])
                fresh += 1
                yield r
            if fresh == 0:
                break
            page += 1

    def fetch_problem(self, ref: dict) -> Problem:
        resp = self.get(ref["url"])
        soup = BeautifulSoup(decode_html(resp), "lxml")
        title_node = soup.select_one("h1")
        title = title_node.get_text(" ", strip=True) if title_node else ref.get("title", "")
        node = soup.select_one("div.problembody") or soup.select_one("#problem-body")
        html = str(node) if node else ""
        if not html:
            raise RuntimeError("未找到题面容器 div.problembody（可能被限流或页面改版）")

        samples = []
        for table in soup.select("table.sample"):
            pairs = extract_pre_pairs(table)
            samples.extend(pairs)
        if not samples and node is not None:
            samples = extract_pre_pairs(node)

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