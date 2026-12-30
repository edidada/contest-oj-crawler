"""临时诊断脚本（跑完删除）：确认 CF 2296E、POJ 4049/1000、Kattis 第 2 页的真实情况。"""

from __future__ import annotations

import re
import time

import requests

UA = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


def get(url: str, **kw):
    return requests.get(url, headers={**UA, **kw.pop("headers", {})}, timeout=30, **kw)


def probe_cf():
    print("=" * 20, "CF 2296E", flush=True)
    try:
        r = get("https://codeforces.com/problemset/problem/2296/E")
        t = r.text
        print("status", r.status_code, "len", len(t), flush=True)
        print("has problem-statement:", "problem-statement" in t, "pdf count:", t.count(".pdf"), flush=True)
        m = re.search(r"<title>(.*?)</title>", t, re.S)
        print("title:", (m.group(1).strip() if m else "")[:120], flush=True)
        for kw in ("problem-statement", "statement", "pdf", "Problem is not", "not available", "output-only", "Output Only", "interactive"):
            i = t.find(kw)
            if i >= 0:
                print(f"around {kw!r}:", re.sub(r"\s+", " ", t[max(0, i - 150): i + 250]), flush=True)
        links = sorted(set(re.findall(r'href="([^"]+\.pdf[^"]*)"', t)))
        print("pdf links:", links[:10], flush=True)
        # 看看 contest 页面的题目列表
        r2 = get("https://codeforces.com/contest/2296")
        t2 = r2.text
        print("contest page status", r2.status_code, "len", len(t2), flush=True)
        probs = re.findall(r'href="(/contest/2296/problem/[^"]+)"[^>]*>([^<]*)<', t2)
        print("contest problems:", probs[:30], flush=True)
    except Exception as exc:  # noqa: BLE001
        print("CF ERR", repr(exc)[:300], flush=True)


def probe_poj():
    print("=" * 20, "POJ", flush=True)
    try:
        r = get("http://poj.org/problemlist?volume=1")
        t = r.text
        vols = sorted(set(int(x) for x in re.findall(r"volume=(\d+)", t)))
        print("volume=1 status", r.status_code, "len", len(t), "volumes:", vols, flush=True)
        print("problem links on volume=1:", len(re.findall(r"problem\?id=\d+", t)), flush=True)
    except Exception as exc:  # noqa: BLE001
        print("POJ list ERR", repr(exc)[:300], flush=True)
    for pid in ("4049", "1000"):
        try:
            r = get(f"http://poj.org/problem?id={pid}")
            t = r.text
            m = re.search(r"<title>(.*?)</title>", t, re.S)
            txt = re.sub(r"<[^>]+>", " ", t)
            txt = re.sub(r"\s+", " ", txt)
            print(
                f"POJ {pid}: status", r.status_code, "len", len(t),
                "pst", t.count('class="pst"'), "ptx", t.count('class="ptx"'),
                "title", (m.group(1).strip() if m else "")[:80],
                "| text:", txt[:250],
                flush=True,
            )
        except Exception as exc:  # noqa: BLE001
            print(f"POJ {pid} ERR", repr(exc)[:300], flush=True)
        time.sleep(4)


def probe_kattis():
    print("=" * 20, "Kattis", flush=True)
    for page in (1, 2):
        try:
            r = get(f"https://open.kattis.com/problems?page={page}")
            slugs = []
            for m in re.finditer(r'href="/problems/([a-z0-9]+)"', r.text):
                s = m.group(1)
                if s not in slugs:
                    slugs.append(s)
            print(f"kattis page={page} status", r.status_code, "len", len(r.text), "first:", slugs[:4], "n:", len(slugs), flush=True)
        except Exception as exc:  # noqa: BLE001
            print("kattis ERR", repr(exc)[:300], flush=True)


if __name__ == "__main__":
    probe_cf()
    probe_poj()
    probe_kattis()