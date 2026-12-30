"""Kattis（open.kattis.com）适配器。"""

from __future__ import annotations

from typing import Iterator, Optional

from bs4 import BeautifulSoup

from ..base import Problem, SiteAdapter
from ..utils import decode_html, extract_pre_pairs, html_to_markdown, max_int_from_links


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
        return refs, max_int_from_links(soup, r"page=(\d+)")

    def list_problems(self, limit: Optional[int] = None) -> Iterator[dict]:
        first_refs, max_page = self._parse_page(0)
        if self.order == "latest":
            pages = list(range(max_page, 0, -1)) + [0]
        else:
            pages = [0] + list(range(1, max_page + 1))
        seen = set()
        for page in pages:
            refs = first_refs if page == 0 else self._parse_page(page)[0]
            for r in refs:
                if r["id"] in seen:
                    continue
                seen.add(r["id"])
                yield r

    def fetch_problem(self, ref: dict) -> Problem:
        resp = self.get(ref["url"])
        soup = BeautifulSoup(decode_html(resp), "lxml")
        title_node = soup.select_one("h1")
        title = title_node.get_text(" ", strip=True) if title_node else ref.get("title", "")
        node = soup.select_one("div.problembody") or soup.select_one("#problem-body")
        html = str(node) if node else ""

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