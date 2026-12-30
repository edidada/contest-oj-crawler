"""HDU 杭州电子科技大学 OJ 适配器（acm.hdu.edu.cn）。"""

from __future__ import annotations

import re
from typing import Iterator, Optional

from bs4 import BeautifulSoup

from ..base import Problem, SiteAdapter
from ..utils import decode_html, extract_samples_by_label, html_to_markdown


class HduAdapter(SiteAdapter):
    name = "hdu"
    display_name = "HDU 杭电 OJ"
    homepage = "https://acm.hdu.edu.cn/"
    delay = 2.0

    def list_problems(self, limit: Optional[int] = None) -> Iterator[dict]:
        seen = set()
        for volume in range(1, 31):
            resp = self.get(f"https://acm.hdu.edu.cn/listproblem.php?vol={volume}")
            soup = BeautifulSoup(decode_html(resp), "lxml")
            fresh = 0
            for a in soup.select('a[href*="showproblem.php?pid="]'):
                m = re.search(r"pid=(\d+)", a.get("href", ""))
                if not m:
                    continue
                pid = m.group(1)
                if pid in seen:
                    continue
                seen.add(pid)
                fresh += 1
                title = a.get_text(" ", strip=True)
                yield {
                    "id": pid,
                    "title": title,
                    "url": f"https://acm.hdu.edu.cn/showproblem.php?pid={pid}",
                }
            if fresh == 0 and volume > 1:
                break

    def fetch_problem(self, ref: dict) -> Problem:
        resp = self.get(ref["url"])
        soup = BeautifulSoup(decode_html(resp), "lxml")
        node = (
            soup.select_one("#problem-content")
            or soup.select_one("div.problem-content")
            or soup.select_one("#problem")
            or soup.select_one("div.content")
        )
        html = str(node) if node else ""

        samples = extract_samples_by_label(soup, labels_in=("sample input",), labels_out=("sample output",))
        if not samples and node is not None:
            pres = node.select("pre")
            for i in range(0, len(pres) - 1, 2):
                samples.append(
                    {
                        "input": pres[i].get_text("\n").strip("\n "),
                        "output": pres[i + 1].get_text("\n").strip("\n "),
                    }
                )

        text = soup.get_text(" ", strip=True)
        time_limit = memory_limit = ""
        m = re.search(r"Time Limit:\s*([\d.]+\s*\w+)", text)
        if m:
            time_limit = m.group(1)
        m = re.search(r"Memory Limit:\s*([\d.]+\s*\w+)", text)
        if m:
            memory_limit = m.group(1)

        return Problem(
            site=self.name,
            problem_id=ref["id"],
            title=ref.get("title", ""),
            url=ref["url"],
            statement_html=html,
            statement_markdown=html_to_markdown(html),
            samples=samples,
            time_limit=time_limit,
            memory_limit=memory_limit,
            metadata={},
        )