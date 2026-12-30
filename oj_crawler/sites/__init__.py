"""站点适配器注册表。"""

from __future__ import annotations

from typing import Dict, Type

from ..base import SiteAdapter
from .atcoder import AtCoderAdapter
from .codeforces import CodeforcesAdapter
from .cses import CsesAdapter
from .hdu import HduAdapter
from .kattis import KattisAdapter
from .luogu import LuoguAdapter
from .poj import PojAdapter
from .uoj import UojAdapter

ADAPTERS: Dict[str, Type[SiteAdapter]] = {
    cls.name: cls
    for cls in (
        CodeforcesAdapter,
        LuoguAdapter,
        AtCoderAdapter,
        CsesAdapter,
        KattisAdapter,
        PojAdapter,
        HduAdapter,
        UojAdapter,
    )
}

# 已列入题库清单但尚未实现适配器 / 需要浏览器或登录态的站点
PLANNED = {
    "acwing": "富文本 + 登录态，后续用 Playwright 适配",
    "nowcoder": "动态渲染 + 登录，后续用 Playwright 适配",
    "pta": "需要登录（Cookie），后续按 OJ_COOKIE_PTA 适配",
    "lanqiao": "真题大量为 PDF，单独做 PDF 抓取分支",
    "loj": "LibreOJ 为 SPA，走 api.loj.ac 接口，待适配",
    "spoj": "有 JS 挑战与 403 风控，后续用 Playwright 适配",
}


def get_adapter(name: str, **kwargs) -> SiteAdapter:
    key = name.lower()
    if key not in ADAPTERS:
        raise KeyError(f"未知站点: {name}，可选: {', '.join(ADAPTERS)}")
    return ADAPTERS[key](**kwargs)


def list_sites() -> list:
    rows = []
    for name, cls in ADAPTERS.items():
        rows.append(
            {
                "name": name,
                "display_name": cls.display_name,
                "homepage": cls.homepage,
                "needs_cookie": cls.needs_cookie,
                "delay": cls.delay,
                "implemented": True,
            }
        )
    for name, note in PLANNED.items():
        rows.append(
            {
                "name": name,
                "display_name": name,
                "homepage": "",
                "needs_cookie": True,
                "delay": None,
                "implemented": False,
                "note": note,
            }
        )
    return rows