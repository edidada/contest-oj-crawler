"""洛谷适配器：走站内 _contentOnly JSON 接口（需要 Cookie 才能稳定拿题面）。"""

from __future__ import annotations

from typing import Iterator, Optional

from ..base import Problem, SiteAdapter
from ..utils import normalize_latex

_LIST = "https://www.luogu.com.cn/problem/list?type={ptype}&page={page}&_contentOnly=1"
_DETAIL = "https://www.luogu.com.cn/problem/{pid}?_contentOnly=1"


class LuoguAdapter(SiteAdapter):
    name = "luogu"
    display_name = "洛谷 Luogu"
    homepage = "https://www.luogu.com.cn/problem/list"
    needs_cookie = True
    delay = 1.5
    headers = {
        "x-luogu-type": "content-only",
        "Referer": "https://www.luogu.com.cn/problem/list",
        "Accept": "application/json, text/plain, */*",
    }

    def list_problems(self, limit: Optional[int] = None, ptype: str = "P") -> Iterator[dict]:
        page = 1
        while True:
            resp = self.get(_LIST.format(ptype=ptype, page=page))
            data = resp.json()
            current = data.get("currentData") or {}
            problems = current.get("problems") or {}
            items = problems.get("result") or []
            if not items:
                break
            for it in items:
                pid = it.get("pid")
                if not pid:
                    continue
                tags = []
                for t in it.get("tags") or []:
                    tags.append(t.get("name") if isinstance(t, dict) else str(t))
                yield {
                    "id": pid,
                    "title": it.get("title", ""),
                    "difficulty": str(it.get("difficulty", "")),
                    "tags": tags,
                    "url": f"https://www.luogu.com.cn/problem/{pid}",
                }
            count = problems.get("count") or 0
            per_page = problems.get("perPage") or len(items)
            if page * per_page >= count:
                break
            page += 1

    def fetch_problem(self, ref: dict) -> Problem:
        pid = ref["id"]
        resp = self.get(_DETAIL.format(pid=pid))
        data = resp.json()
        prob = (data.get("currentData") or {}).get("problem")
        if not prob:
            raise RuntimeError(
                f"洛谷 {pid} 未拿到题面：可能触发风控或需要登录，请设置环境变量 OJ_COOKIE_LUOGU"
            )
        content = normalize_latex(prob.get("content") or "")
        samples = []
        for s in prob.get("samples") or []:
            if isinstance(s, (list, tuple)) and len(s) >= 2:
                samples.append({"input": s[0] or "", "output": s[1] or ""})
        limits = prob.get("limits") or {}
        time_limit = ""
        memory_limit = ""
        if limits.get("time"):
            time_limit = " / ".join(f"{v}ms" for v in limits["time"] if v)
        if limits.get("memory"):
            memory_limit = " / ".join(f"{v}KB" for v in limits["memory"] if v)
        return Problem(
            site=self.name,
            problem_id=pid,
            title=prob.get("title") or ref.get("title", ""),
            url=ref["url"],
            statement_html="",
            statement_markdown=content,
            samples=samples,
            tags=ref.get("tags", []),
            difficulty=ref.get("difficulty", ""),
            time_limit=time_limit,
            memory_limit=memory_limit,
            metadata={"difficulty": prob.get("difficulty"), "type": prob.get("type")},
        )