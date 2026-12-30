"""AtCoder 适配器：题目清单用 kenkoooo 公开资源，题面抓 atcoder.jp 页面。"""

from __future__ import annotations

import re
from typing import Iterator, Optional

from bs4 import BeautifulSoup

from ..base import Problem, SiteAdapter
from ..utils import decode_html, extract_samples_by_label, html_to_markdown

_RESOURCE = "https://kenkoooo.com/atcoder/resources/problems.json"
_CONTESTS = "https://kenkoooo.com/atcoder/resources/contests.json"


def _parse_interactive_tables(node) -> list[dict]:
    """交互题在 AtCoder 上的样例是表头为 Input / Output / Description 的表格，解析成一条交互记录。

    非交互题没有 Sample Input / Sample Output 文本块时也会顺带检查；只有表头同时含 Input 与 Output 才认。
    """
    samples: list[dict] = []
    for table in node.select("table"):
        heads = [th.get_text(" ", strip=True).lower() for th in table.select("thead th")]
        if "input" not in heads or "output" not in heads:
            continue
        idx_in = heads.index("input")
        idx_out = heads.index("output")
        lines: list[str] = []
        for tr in table.select("tbody tr"):
            tds = tr.find_all("td")
            if len(tds) <= max(idx_in, idx_out):
                continue
            inp = tds[idx_in].get_text(" ", strip=True)
            out = tds[idx_out].get_text(" ", strip=True)
            if inp:
                lines.append(f"> {inp}")
            if out:
                lines.append(f"< {out}")
        if lines:
            samples.append({"kind": "interaction", "input": "", "output": "\n".join(lines)})
    return samples


class AtCoderAdapter(SiteAdapter):
    name = "atcoder"
    display_name = "AtCoder"
    homepage = "https://atcoder.jp/contests/"
    delay = 1.5

    def list_problems(self, limit: Optional[int] = None) -> Iterator[dict]:
        resp = self.get(_RESOURCE)
        data = resp.json()
        start = {}
        try:
            for c in self.get(_CONTESTS).json():
                # kenkoooo contests.json 字段名是 start_epoch_second
                start[c.get("id")] = c.get("start_epoch_second") or c.get("start_epoch") or 0
        except Exception:  # noqa: BLE001
            start = {}
        seen = set()
        refs = []
        for p in data:
            pid = p.get("id")
            cid = p.get("contest_id")
            if not pid or not cid or pid in seen:
                continue
            seen.add(pid)
            refs.append(
                {
                    "id": pid,
                    "contest_id": cid,
                    "index": p.get("problem_index", ""),
                    "title": p.get("title") or p.get("name") or "",
                    "url": f"https://atcoder.jp/contests/{cid}/tasks/{pid}",
                    # 比赛开始时间倒序（负号），同一比赛内按 A/B/C… 正序
                    "sort_key": (-(start.get(cid, 0) or 0), cid, p.get("problem_index", "")),
                }
            )
        if self.order == "latest":
            refs.sort(key=lambda r: r["sort_key"])
        for r in refs:
            yield r

    def fetch_problem(self, ref: dict) -> Problem:
        resp = self.get(ref["url"] + "?lang=en")
        html_text = decode_html(resp)
        soup = BeautifulSoup(html_text, "lxml")
        node = soup.select_one("#task-statement")
        html = str(node) if node else ""

        samples = extract_samples_by_label(
            node or soup,
            # 部分比赛（如 Xmas Contest / AJO）没有英文版，`?lang=en` 下仍是日文标题「入力例 k / 出力例 k」
            labels_in=("sample input", "入力例"),
            labels_out=("sample output", "出力例"),
        )
        if not samples and node is not None:
            samples = _parse_interactive_tables(node)

        time_limit = memory_limit = ""
        m = re.search(r"Time Limit:\s*([\d.]+\s*sec)", soup.get_text(" ", strip=True))
        if m:
            time_limit = m.group(1)
        m = re.search(r"Memory Limit:\s*(\d+\s*MB)", soup.get_text(" ", strip=True))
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
            metadata={"contest_id": ref.get("contest_id"), "index": ref.get("index")},
        )