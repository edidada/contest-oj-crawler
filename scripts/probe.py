"""站点探测脚本：人工/CI 排查页面结构与反爬拦截情况。

用法：
    python scripts/probe.py luogu-list
    python scripts/probe.py luogu-p1000
    python scripts/probe.py hdu-list
    python scripts/probe.py uoj
    python scripts/probe.py poj-1001
    python scripts/probe.py all
"""

from __future__ import annotations

import re
import sys

import requests

UA = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )
}

TARGETS = {
    "luogu-list": (
        "https://www.luogu.com.cn/problem/list?type=P&page=1&_contentOnly=1",
        {"x-luogu-type": "content-only", "Referer": "https://www.luogu.com.cn/problem/list", "Accept": "application/json"},
    ),
    "luogu-p1000": (
        "https://www.luogu.com.cn/problem/P1000?_contentOnly=1",
        {"x-luogu-type": "content-only", "Referer": "https://www.luogu.com.cn/problem/P1000", "Accept": "application/json"},
    ),
    "hdu-list": ("https://acm.hdu.edu.cn/listproblem.php?vol=1", {}),
    "uoj": ("https://uoj.ac/problems", {}),
    "poj-1001": ("http://poj.org/problem?id=1001", {}),
}


def probe(title: str, url: str, headers: dict) -> None:
    print("=" * 30, title, url, flush=True)
    try:
        r = requests.get(url, headers={**UA, **(headers or {})}, timeout=25)
        txt = r.text
        print("status", r.status_code, "ctype", r.headers.get("content-type"), "len", len(txt), flush=True)
        print("head:", txt[:400].replace("\n", " "), flush=True)
        counts = {
            k: len(re.findall(p, txt))
            for k, p in {
                "pid=": r"pid=\d+",
                "showproblem": r"showproblem\.php\?pid=\d+",
                "/problem/": r"/problem/\d+",
                "p.pst": r'class="pst"',
                "ptx": r'class="ptx"',
                "sio": r'class="sio"',
                "sout": r'class="sout"',
                "feInjection": r"_feInjection",
                "js-bundle": r"<script[^>]+src=",
            }.items()
        }
        print("counts:", counts, flush=True)
        hrefs = re.findall(r'href=["\']?([^"\'\s>]+)', txt)
        print("href sample:", hrefs[:15], flush=True)
        for key in ("_feInjection", "Sample Input", "Sample Output", "showproblem"):
            idx = txt.find(key)
            if idx >= 0:
                print(f"--- around {key!r}:", txt[max(0, idx - 120): idx + 260].replace("\n", " "), flush=True)
    except Exception as exc:  # noqa: BLE001
        print("ERR", type(exc).__name__, str(exc)[:200], flush=True)


def main() -> int:
    names = sys.argv[1:] or ["all"]
    if names == ["all"]:
        names = list(TARGETS)
    for name in names:
        if name not in TARGETS:
            print(f"unknown target: {name}", file=sys.stderr)
            continue
        url, headers = TARGETS[name]
        probe(name, url, headers)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())