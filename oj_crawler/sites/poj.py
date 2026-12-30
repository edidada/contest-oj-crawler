"""POJ（北大 OJ）适配器：老式静态页，GBK 编码。"""

from __future__ import annotations

import re
from typing import Iterator, Optional

from bs4 import BeautifulSoup

from ..base import Problem, SiteAdapter
from ..utils import decode_html, html_to_markdown


class PojAdapter(SiteAdapter):
    name = "poj"
    display_name = "POJ 北大 OJ"
    homepage = "http://poj.org/"
    delay = 2.0

    def list_problems(self, limit: Optional[int] = None) -> Iterator[dict]:
        seen = set()
        for volume in range(1, 31):
            resp = self.get(f"http://poj.org/problemlist?volume={volume}")
            soup = BeautifulSoup(decode_html(resp), "lxml")
            fresh = 0
            for a in soup.select('a[href*="problem?id="]'):
                href = a.get("href", "")
                m = re.search(r"id=(\d+)", href)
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
                    "url": f"http://poj.org/problem?id={pid}",
                }
            if fresh == 0 and volume > 1:
                break

    def fetch_problem(self, ref: dict) -> Problem:
        resp = self.get(ref["url"])
        soup = BeautifulSoup(decode_html(resp), "lxml")
        title_node = soup.select_one("p.pst") or soup.select_one("div.ptt")
        title = title_node.get_text(" ", strip=True) if title_node else ref.get("title", "")

        body = soup.select_one("div.ptx") or soup.select_one("div#problem")
        html = str(body) if body else ""

        samples = []
        ins = body.select("pre.sio") if body else []
        outs = body.select("pre.sout") if body else []
        for a, b in zip(ins, outs):
            samples.append(
                {
                    "input": a.get_text("\n").strip("\n "),
                    "output": b.get_text("\n").strip("\n "),
                }
            )
        if not samples and body is not None:
            pres = body.select("pre")
            for i in range(0, len(pres) - 1, 2):
                samples.append(
                    {
                        "input": pres[i].get_text("\n").strip("\n "),
                        "output": pres[i + 1].get_text("\n").strip("\n "),
                    }
                )

        text = soup.get_text(" ", strip=True)
        time_limit = memory_limit = ""
        m = re.search(r"Time Limit:\s*(\d+MS)", text)
        if m:
            time_limit = m.group(1)
        m = re.search(r"Memory Limit:\s*(\d+K)", text)
        if m:
            memory_limit = m.group(1)

        return Problem(
            site=self.name,
            problem_id=ref["id"],
            title=title,
            url=ref["url"],
            statement_html=html,
            statement_markdown=html_to_markdown(html),
            samples=samples,
            time_limit=time_limit,
            memory_limit=memory_limit,
            metadata={},
        )