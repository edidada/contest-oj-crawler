"""打印各站点已抓取题目的摘要（数量、题面长度、样例、题号样例）。"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "data")
    total = 0
    for site_dir in sorted(p for p in out.iterdir() if p.is_dir() and not p.name.startswith("_")):
        files = sorted(site_dir.glob("*.json"))
        total += len(files)
        ids = []
        samples_len = 0
        chars = 0
        for f in files:
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
            ids.append(str(d.get("problem_id", f.stem)))
            samples_len += sum(1 for _ in d.get("samples") or [])
            chars += len(d.get("statement_markdown") or d.get("statement_html") or "")
        n = len(files) or 1
        print(
            f"{site_dir.name:<12} 题目 {len(files):>4}  均题面 {chars // n:>5} 字符  "
            f"样例合计 {samples_len:>4}  题号前3 {ids[:3]}  后3 {ids[-3:]}"
        )
    print(f"合计 {total} 题")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())