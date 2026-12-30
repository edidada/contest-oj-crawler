"""POJ（北大 OJ）适配器：老式静态页。

页面结构（2026-12 实测）：
- 标题：`<title>1001 -- Exponentiation</title>`
- 题面分节：`<p class="pst">Description</p>` + `<div class="ptx">...</div>`（Input/Output/Hint 同理）
- 样例：`<p class="pst">Sample Input</p><pre class="sio">...</pre>`，输出同样是 `pre.sio`
"""

from __future__ import annotations

import re
from typing import Iterator, Optional

from bs4 import BeautifulSoup

from ..base import Problem, SiteAdapter
from ..utils import decode_html, extract_sections, html_to_markdown, max_int_from_links


class PojAdapter(SiteAdapter):
    name = "poj"
    display_name = "POJ 北大 OJ"
    homepage = "http://poj.org/"
    delay = 4.0  # POJ 老站限流严格，放慢请求

    def list_problems(self, limit: Optional[int] = None) -> Iterator[dict]:
        seen = set()
        resp = self.get("http://poj.org/problemlist?volume=1")
        soup1 = BeautifulSoup(decode_html(resp), "lxml")
        max_vol = max_int_from_links(soup1, r"volume=(\d+)")
        if max_vol >= 1:
            volumes = list(range(max_vol, 0, -1)) if self.order == "latest" else list(range(1, max_vol + 1))
        else:
            volumes = list(range(30, 0, -1)) if self.order == "latest" else list(range(1, 31))
        for volume in volumes:
            if volume == 1:
                soup = soup1
            else:
                r2 = self.get(f"http://poj.org/problemlist?volume={volume}")
                soup = BeautifulSoup(decode_html(r2), "lxml")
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
            if fresh == 0 and max_vol == 0 and volume > 1:
                break

    def fetch_problem(self, ref: dict) -> Problem:
        resp = self.get(ref["url"])
        soup = BeautifulSoup(decode_html(resp), "lxml")

        # 标题优先取 <title> 中 "1001 -- Exponentiation" 的后半段
        title = ref.get("title", "")
        title_tag = soup.find("title")
        if title_tag:
            t = title_tag.get_text(strip=True)
            if "--" in t:
                tail = t.split("--", 1)[1].strip()
                if tail:
                    title = tail
            elif t and not title:
                title = t

        sections = extract_sections(
            soup, "p.pst", content_classes=("ptx", "sio"), content_tags=("div", "pre")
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
            else:
                stmt_parts.append(f"<h3>{heading}</h3>{node}")

        html = "".join(stmt_parts)
        if not html:
            raise RuntimeError("未解析到题面分节（POJ 限流或页面异常）")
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