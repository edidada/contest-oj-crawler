"""洛谷适配器。

2026 年起洛谷页面为服务端渲染（Lentille），页面内嵌
`<script id="lentille-context" type="application/json">` 数据块，
匿名即可拿到题表、题面（Markdown）、样例与时空限制，无需 Cookie。
如个别题目/频次被风控，可通过 OJ_COOKIE_LUOGU 传登录 Cookie 兜底。
"""

from __future__ import annotations

import json
import re
from typing import Iterator, Optional

from bs4 import BeautifulSoup

from ..base import Problem, SiteAdapter
from ..utils import decode_html, normalize_latex

_LENTILLE_RE = re.compile(
    r'<script[^>]+id="lentille-context"[^>]*>(.*?)</script>', re.S
)

_DIFFICULTY = {
    0: "暂无评定",
    1: "入门",
    2: "普及-",
    3: "普及/提高-",
    4: "普及+/提高",
    5: "提高+/省选-",
    6: "省选/NOI-",
    7: "NOI/NOI+/CTSC",
}


def _lentille(html: str) -> Optional[dict]:
    m = _LENTILLE_RE.search(html)
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except json.JSONDecodeError:
        return None


class LuoguAdapter(SiteAdapter):
    name = "luogu"
    display_name = "洛谷 Luogu"
    homepage = "https://www.luogu.com.cn/problem/list"
    needs_cookie = False
    delay = 1.5

    def list_problems(self, limit: Optional[int] = None, ptype: str = "P") -> Iterator[dict]:
        base = f"https://www.luogu.com.cn/problem/list?type={ptype}&page={{page}}"

        def fetch_page(page: int):
            resp = self.get(base.format(page=page))
            data = _lentille(decode_html(resp))
            if not data:
                raise RuntimeError("洛谷列表页缺少 lentille-context 数据块（可能被风控，试试设置 OJ_COOKIE_LUOGU）")
            return (data.get("data") or {}).get("problems") or {}

        first = fetch_page(1)
        count = first.get("count") or 0
        per_page = first.get("perPage") or 50
        last_page = max(1, (count + per_page - 1) // per_page)

        if self.order == "latest":
            pages = list(range(last_page, 0, -1))
            cache = {1: first}
        else:
            pages = list(range(1, last_page + 1))
            cache = {1: first}

        for page in pages:
            problems = cache.get(page) or fetch_page(page)
            items = problems.get("result") or []
            if not items:
                continue
            for it in items:
                pid = it.get("pid")
                if not pid:
                    continue
                yield {
                    "id": pid,
                    "title": it.get("name", ""),
                    "difficulty": _DIFFICULTY.get(it.get("difficulty"), str(it.get("difficulty", ""))),
                    "tags": [str(t) for t in it.get("tags") or []],
                    "url": f"https://www.luogu.com.cn/problem/{pid}",
                }

    def fetch_problem(self, ref: dict) -> Problem:
        pid = ref["id"]
        resp = self.get(ref["url"])
        html_text = decode_html(resp)
        soup = BeautifulSoup(html_text, "lxml")
        data = _lentille(html_text)
        prob = ((data or {}).get("data") or {}).get("problem") or {}

        contenu = prob.get("contenu") or {}
        if not contenu:
            # 无 lentille 数据块时，退回 DOM 里取题面
            node = soup.select_one("div#problem, article.uoj-article, article")
            if node is None:
                raise RuntimeError(f"洛谷 {pid} 题面解析失败（页面结构可能已变化）")
            html = str(node)
            return Problem(
                site=self.name,
                problem_id=pid,
                title=ref.get("title", ""),
                url=ref["url"],
                statement_html=html,
                statement_markdown="",
                metadata={},
            )

        parts = []
        for label, key in (
            ("题目背景", "background"),
            ("题目描述", "description"),
            ("输入格式", "formatI"),
            ("输出格式", "formatO"),
            ("提示", "hint"),
        ):
            val = (contenu.get(key) or "").strip()
            if val:
                parts.append(f"## {label}\n\n{val}")
        markdown = normalize_latex("\n\n".join(parts))

        samples = []
        for s in prob.get("samples") or []:
            if isinstance(s, (list, tuple)) and len(s) >= 2:
                samples.append({"input": s[0] or "", "output": s[1] or ""})

        limits = prob.get("limits") or {}
        time_limit = ""
        memory_limit = ""
        if limits.get("time"):
            time_limit = " / ".join(dict.fromkeys(f"{v}ms" for v in limits["time"] if v))
        if limits.get("memory"):
            memory_limit = " / ".join(dict.fromkeys(f"{v}KB" for v in limits["memory"] if v))

        return Problem(
            site=self.name,
            problem_id=pid,
            title=prob.get("name") or ref.get("title", ""),
            url=ref["url"],
            statement_html="",
            statement_markdown=markdown,
            samples=samples,
            tags=ref.get("tags", []),
            difficulty=_DIFFICULTY.get(prob.get("difficulty"), ref.get("difficulty", "")),
            time_limit=time_limit,
            memory_limit=memory_limit,
            metadata={
                "difficulty_id": prob.get("difficulty"),
                "type": prob.get("type"),
                "locale": contenu.get("locale"),
            },
        )