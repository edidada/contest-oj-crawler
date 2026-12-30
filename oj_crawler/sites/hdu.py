"""HDU 杭州电子科技大学 OJ 适配器（acm.hdu.edu.cn）。

列表页为 JS 渲染，真实数据在 `p(color,pid,solved,"title",ac,sub)` 调用里：
    p(0,1000,-1,"A + B Problem",340121,1153512)
详情页结构：
    <h1>A + B Problem</h1>
    <div class=panel_title>Problem Description</div><div class=panel_content>...</div>
    ... Sample Input / Sample Output 同样是 panel_title + panel_content（内含 <pre>）
"""

from __future__ import annotations

import re
from typing import Iterator, Optional

from bs4 import BeautifulSoup

from ..base import Problem, SiteAdapter
from ..utils import decode_html, extract_sections, html_to_markdown

_ROW_RE = re.compile(r'p\(\d+\s*,\s*(\d+)\s*,\s*-?\d+\s*,\s*"((?:[^"\\]|\\.)*)"')


class HduAdapter(SiteAdapter):
    name = "hdu"
    display_name = "HDU 杭电 OJ"
    homepage = "https://acm.hdu.edu.cn/"
    delay = 2.0

    def list_problems(self, limit: Optional[int] = None) -> Iterator[dict]:
        seen = set()
        for volume in range(1, 31):
            resp = self.get(f"https://acm.hdu.edu.cn/listproblem.php?vol={volume}")
            text = decode_html(resp)
            fresh = 0
            for m in _ROW_RE.finditer(text):
                pid = m.group(1)
                if pid in seen:
                    continue
                seen.add(pid)
                fresh += 1
                title = m.group(2).replace('\\"', '"').replace("\\\\", "\\")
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

        h1 = soup.find("h1")
        title = h1.get_text(" ", strip=True) if h1 else ref.get("title", "")

        sections = extract_sections(
            soup, "div.panel_title", content_classes=("panel_content",), content_tags=("div",)
        )

        stmt_parts = []
        samples = []
        cur: dict = {}
        for heading, node in sections:
            low = heading.lower()
            if "sample input" in low:
                cur = {"input": node.get_text("\n").strip("\n ")}
            elif "sample output" in low:
                cur["output"] = node.get_text("\n").strip("\n ")
                samples.append(cur)
                cur = {}
            elif heading:
                stmt_parts.append(f"<h3>{heading}</h3>{node}")

        html = "".join(stmt_parts)
        text = soup.get_text(" ", strip=True)
        time_limit = memory_limit = ""
        m = re.search(r"Time Limit:\s*([\d/]+\s*MS[^M]*?)\s*Memory Limit", text)
        if m:
            time_limit = m.group(1).strip()
        m = re.search(r"Memory Limit:\s*([\d/]+\s*K)", text)
        if m:
            memory_limit = m.group(1).strip()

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