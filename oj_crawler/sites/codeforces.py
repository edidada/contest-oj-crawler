"""Codeforces 适配器：题目列表走官方 API，题面走网页。"""

from __future__ import annotations

import re
import time
from typing import Iterator, Optional

from bs4 import BeautifulSoup

from ..base import Problem, SiteAdapter
from ..utils import decode_html, html_to_markdown, pdf_to_markdown

_API = "https://codeforces.com/api/problemset.problems"


class CodeforcesAdapter(SiteAdapter):
    name = "codeforces"
    display_name = "Codeforces"
    homepage = "https://codeforces.com/problemset"
    delay = 2.0
    headers = {"Referer": "https://codeforces.com/problemset"}

    def list_problems(self, limit: Optional[int] = None) -> Iterator[dict]:
        resp = self.get(_API)
        data = resp.json()
        if data.get("status") != "OK":
            raise RuntimeError(f"Codeforces API 返回异常: {data.get('comment')}")
        seen = set()
        refs = []
        for p in data["result"]["problems"]:
            cid = p.get("contestId")
            idx = p.get("index")
            if cid is None or idx is None:
                continue
            pid = f"{cid}{idx}"
            if pid in seen:
                continue
            seen.add(pid)
            refs.append(
                {
                    "id": pid,
                    "contest_id": cid,
                    "index": idx,
                    "title": p.get("name", ""),
                    "rating": p.get("rating"),
                    "tags": p.get("tags", []),
                    "url": f"https://codeforces.com/problemset/problem/{cid}/{idx}",
                    # 比赛号倒序、同场题目 A/B/C… 正序
                    "sort_key": (-cid, idx),
                }
            )
        if self.order == "latest":
            refs.sort(key=lambda r: r["sort_key"])
        for r in refs:
            yield r

    def fetch_problem(self, ref: dict) -> Problem:
        node = None
        soup = None
        for attempt in range(3):
            resp = self.get(ref["url"])
            ctype = (resp.headers.get("Content-Type") or "").lower()
            content = resp.content or b""
            # 少数题目（如 2296E/I/L）题面直接以 PDF 返回而不是 HTML 页面
            if "pdf" in ctype or content[:5] == b"%PDF-":
                text = pdf_to_markdown(content)
                if len(text) < 40:
                    raise RuntimeError(f"PDF 题面提取文本过短({len(text)} 字符)")
                return Problem(
                    site=self.name,
                    problem_id=ref["id"],
                    title=ref.get("title", ""),
                    url=ref["url"],
                    statement_html="",
                    statement_markdown=text,
                    samples=[],
                    tags=ref.get("tags", []),
                    difficulty=str(ref["rating"]) if ref.get("rating") is not None else "",
                    metadata={
                        "contest_id": ref.get("contest_id"),
                        "index": ref.get("index"),
                        "rating": ref.get("rating"),
                        "statement_format": "pdf",
                    },
                )
            soup = BeautifulSoup(decode_html(resp), "lxml")
            node = soup.select_one("div.problem-statement")
            if node is not None:
                break
            time.sleep(2 + 2 * attempt)  # 被限流/返回错误页时退避重试
        if node is None:
            raise RuntimeError("未找到 div.problem-statement（可能被限流或页面改版）")
        html = str(node)

        samples = []
        for sample in soup.select("div.sample-test"):
            ins = [pre.get_text("\n").strip() for pre in sample.select("div.input pre")]
            outs = [pre.get_text("\n").strip() for pre in sample.select("div.output pre")]
            for a, b in zip(ins, outs):
                samples.append({"input": a, "output": b})
            # 交互题：sample-test 里是 interaction-log，没有 input/output 对
            for log_node in sample.select("div.interaction-log pre"):
                text = (log_node.get("data-content") or log_node.get_text("\n")).strip("\n ")
                if text:
                    samples.append({"kind": "interaction", "input": "", "output": text})
        if not samples:
            for log_node in soup.select("div.interaction-log pre"):
                text = (log_node.get("data-content") or log_node.get_text("\n")).strip("\n ")
                if text:
                    samples.append({"kind": "interaction", "input": "", "output": text})

        tl = ml = ""
        tl_node = soup.select_one("div.time-limit")
        ml_node = soup.select_one("div.memory-limit")
        if tl_node:
            m = re.search(r"([\d.]+\s*\w+)", tl_node.get_text(" ", strip=True).replace("time limit per test", ""))
            tl = m.group(1) if m else ""
        if ml_node:
            m = re.search(r"([\d.]+\s*\w+)", ml_node.get_text(" ", strip=True).replace("memory limit per test", ""))
            ml = m.group(1) if m else ""

        return Problem(
            site=self.name,
            problem_id=ref["id"],
            title=ref.get("title", ""),
            url=ref["url"],
            statement_html=html,
            statement_markdown=html_to_markdown(html),
            samples=samples,
            tags=ref.get("tags", []),
            difficulty=str(ref["rating"]) if ref.get("rating") is not None else "",
            time_limit=tl,
            memory_limit=ml,
            metadata={"contest_id": ref.get("contest_id"), "index": ref.get("index"), "rating": ref.get("rating")},
        )