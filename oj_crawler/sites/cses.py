"""CSES Problem Set 适配器（静态站，requests 直连）。"""

from __future__ import annotations

from typing import Iterator, Optional

from bs4 import BeautifulSoup

from ..base import Problem, SiteAdapter
from ..utils import decode_html, extract_pre_pairs, html_to_markdown


class CsesAdapter(SiteAdapter):
    name = "cses"
    display_name = "CSES Problem Set"
    homepage = "https://cses.fi/problemset/"
    delay = 1.5

    def list_problems(self, limit: Optional[int] = None) -> Iterator[dict]:
        resp = self.get(self.homepage)
        soup = BeautifulSoup(decode_html(resp), "lxml")
        seen = set()
        refs = []
        for a in soup.select('a[href^="/problemset/task/"]'):
            href = a["href"].rstrip("/")
            pid = href.split("/")[-1]
            if not pid.isdigit() or pid in seen:
                continue
            seen.add(pid)
            refs.append(
                {
                    "id": pid,
                    "title": a.get_text(" ", strip=True),
                    "url": f"https://cses.fi/problemset/task/{pid}",
                }
            )
        if self.order == "latest":
            refs.sort(key=lambda r: int(r["id"]), reverse=True)
        for r in refs:
            yield r

    def fetch_problem(self, ref: dict) -> Problem:
        resp = self.get(ref["url"])
        soup = BeautifulSoup(decode_html(resp), "lxml")
        title_node = soup.select_one("h1.title") or soup.find("h1")
        title = title_node.get_text(" ", strip=True) if title_node else ref.get("title", "")

        blocks = soup.select("div.content, div.test")
        html = "".join(str(b) for b in blocks)
        samples = []
        for test in soup.select("div.test"):
            pres = test.select("pre")
            if len(pres) >= 2:
                samples.append(
                    {
                        "input": pres[0].get_text("\n").strip("\n "),
                        "output": pres[1].get_text("\n").strip("\n "),
                    }
                )
        if not samples:
            samples = extract_pre_pairs(soup.select_one("div.content"))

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