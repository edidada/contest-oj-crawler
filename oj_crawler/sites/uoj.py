"""UOJ 适配器（PHP 静态页，题面 LaTeX 多）。"""

from __future__ import annotations

from typing import Iterator, Optional

from bs4 import BeautifulSoup

from ..base import Problem, SiteAdapter
from ..utils import decode_html, extract_pre_pairs, html_to_markdown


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
            for a in soup.select('a[href^="/problem/"]'):
                parts = [p for p in a["href"].split("/") if p]
                if len(parts) != 2 or not parts[1].isdigit():
                    continue
                pid = parts[1]
                if pid in seen:
                    continue
                seen.add(pid)
                fresh += 1
                title = a.get_text(" ", strip=True)
                yield {
                    "id": pid,
                    "title": title,
                    "url": f"https://uoj.ac/problem/{pid}",
                }
            if fresh == 0:
                break
            page += 1

    def fetch_problem(self, ref: dict) -> Problem:
        resp = self.get(ref["url"])
        soup = BeautifulSoup(decode_html(resp), "lxml")
        node = (
            soup.select_one("article")
            or soup.select_one("div.uoj-content")
            or soup.select_one("div#main")
        )
        html = str(node) if node else ""

        samples = []
        for block in soup.select("div.uoj-sample, table.uoj-sample, .sample"):
            samples.extend(extract_pre_pairs(block))
        if not samples and node is not None:
            pres = node.select("pre")
            for i in range(0, len(pres) - 1, 2):
                samples.append(
                    {
                        "input": pres[i].get_text("\n").strip("\n "),
                        "output": pres[i + 1].get_text("\n").strip("\n "),
                    }
                )

        title_node = soup.select_one("h1") or soup.select_one("div.uoj-content h1")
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