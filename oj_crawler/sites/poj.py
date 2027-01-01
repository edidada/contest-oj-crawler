"""POJ（北大 OJ）适配器：老式静态页。

页面结构（2026-12 实测）：
- 标题：`<title>1001 -- Exponentiation</title>`
- 题面分节：`<p class="pst">Description</p>` + `<div class="ptx">...</div>`（Input/Output/Hint 同理）
- 样例：`<p class="pst">Sample Input</p><pre class="sio">...</pre>`，输出同样是 `pre.sio`
- 部分 ICPC 题（4000-4048 区间大量存在）站点本身只挂了一个 PDF 链接或正文为空，这类题抛 SkipProblem 不落盘

限流：POJ 单 IP 大约 45-50 个请求后就会被封（页面仍返回 200 但题面为空），
因此 crawl 工作流把 POJ 拆成「卷 × 分段」的多个并行 job，每个 job 只发 ~35 个请求；
单卷过滤用环境变量 OJ_POJ_VOLUME=<卷号>，卷内切分用 `fetch --skip N --limit M`。
"""

from __future__ import annotations

import os
import re
from typing import Iterator, Optional

from bs4 import BeautifulSoup

from ..base import Problem, SiteAdapter, SkipProblem
from ..utils import decode_html, extract_sections, html_to_markdown, max_int_from_links

# 一个卷的题目列表页有 100 题，按 34/34/32 切成 3 段，每段 1 次列表页 + ≤34 次题面页
VOLUME_PARTS = 3
PART_SIZE = 34


class PojAdapter(SiteAdapter):
    name = "poj"
    display_name = "POJ 北大 OJ"
    homepage = "http://poj.org/"
    delay = 4.0  # POJ 老站限流严格，放慢请求

    def _volume_refs(self, soup) -> list[dict]:
        refs = []
        seen = set()
        for a in soup.select('a[href*="problem?id="]'):
            href = a.get("href", "")
            m = re.search(r"id=(\d+)", href)
            if not m:
                continue
            pid = m.group(1)
            if pid in seen:
                continue
            seen.add(pid)
            refs.append(
                {
                    "id": pid,
                    "title": a.get_text(" ", strip=True),
                    "url": f"http://poj.org/problem?id={pid}",
                }
            )
        if self.order == "latest":
            refs.sort(key=lambda r: int(r["id"]), reverse=True)
        return refs

    def list_problems(self, limit: Optional[int] = None) -> Iterator[dict]:
        seen = set()
        env_vol = os.environ.get("OJ_POJ_VOLUME", "").strip()
        soup1 = None
        if env_vol.isdigit():
            volumes = [int(env_vol)]
        else:
            resp = self.get("http://poj.org/problemlist?volume=1")
            soup1 = BeautifulSoup(decode_html(resp), "lxml")
            max_vol = max_int_from_links(soup1, r"volume=(\d+)")
            if max_vol >= 1:
                volumes = list(range(max_vol, 0, -1)) if self.order == "latest" else list(range(1, max_vol + 1))
            else:
                volumes = list(range(30, 0, -1)) if self.order == "latest" else list(range(1, 31))
        for volume in volumes:
            if volume == 1 and soup1 is not None:
                soup = soup1
            else:
                r2 = self.get(f"http://poj.org/problemlist?volume={volume}")
                soup = BeautifulSoup(decode_html(r2), "lxml")
            for r in self._volume_refs(soup):
                if r["id"] in seen:
                    continue
                seen.add(r["id"])
                yield r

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
        body_chunks = []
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
                body_chunks.append(node.get_text(" "))
                stmt_parts.append(f"<h3>{heading}</h3>{node}")

        html = "".join(stmt_parts)
        if not html:
            raise RuntimeError("未解析到题面分节（POJ 限流或页面异常）")
        # 分节标题在、正文却是空的：站点本身没录题面（或只挂了一个 PDF 链接），不是抓取失败
        # 注意只统计正文节点文本，不能把 Description/Input/Output 这些分节标题算进去
        body_text = re.sub(r"\s+", "", "".join(body_chunks))
        if len(body_text) < 20:
            m = re.search(r'href="([^"]+\.pdf)"', html, re.I)
            if m:
                raise SkipProblem(f"站点仅提供 PDF 链接 {m.group(1)}，无题面正文")
            raise SkipProblem("站点题面正文为空")

        text = soup.get_text(" ", strip=True)
        time_limit = memory_limit = ""
        m = re.search(r"Time Limit:\s*(\d+MS)", text)
        if m:
            time_limit = m.group(1)
        m = re.search(r"Memory Limit:\s*(\d+K)", text)
        if m:
            memory_limit = m.group(1)

        md = html_to_markdown(html)
        metadata: dict = {}
        # 老题（如 1037/1114/1179/1265/1346/1451/1469/1522）源站 HTML 本身就带 U+FFFD 替换字符
        # （原本的列表符号 / 引号在站点数据迁移时已损坏，浏览器打开同样是 ），
        # 保持与源站一致不擅自改写，只记录数量，校验器据此把它降级为警告而不是硬错误。
        n_repl = md.count("\ufffd")
        if n_repl:
            metadata["source_replacement_chars"] = n_repl

        return Problem(
            site=self.name,
            problem_id=ref["id"],
            title=title,
            url=ref["url"],
            statement_html=html,
            statement_markdown=md,
            samples=samples,
            time_limit=time_limit,
            memory_limit=memory_limit,
            metadata=metadata,
        )