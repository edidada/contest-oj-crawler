"""CSES Problem Set 适配器（静态站，requests 直连）。"""

from __future__ import annotations

from typing import Iterator, Optional

from bs4 import BeautifulSoup

from ..base import Problem, SiteAdapter
from ..utils import decode_html, html_to_markdown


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
            pres = soup.select("div.content pre")
            if len(pres) >= 2:
                for i in range(0, len(pres) - 1, 2):
                    samples.append(
                        {
                            "input": pres[i].get_text("\n").strip("\n "),
                            "output": pres[i + 1].get_text("\n").strip("\n "),
                        }
                    )
            elif len(pres) == 1:
                # 交互题：Example 只有一个 pre（交互记录）
                samples.append(
                    {"kind": "interaction", "input": "", "output": pres[0].get_text("\n").strip("\n ")}
                )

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