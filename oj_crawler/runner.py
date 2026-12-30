"""抓取调度：逐题抓取并落盘，支持断点续抓（已存在 json 的题默认跳过）。"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Callable, Optional

from .base import SiteAdapter
from .storage import exists, save_problem


def crawl_site(
    adapter: SiteAdapter,
    outdir: Path,
    limit: Optional[int] = None,
    force: bool = False,
    log: Optional[Callable[[str], None]] = None,
) -> dict:
    """抓取单个站点。

    语义：
    - limit 表示「本次最多处理多少题」（跳过已下载的题不计入 limit，便于断点续抓）；
    - force=True 时已存在的题也重新抓取；
    - 单题失败只记录错误，不中断整站。
    """
    log = log or (lambda msg: print(msg, flush=True))
    stats = {
        "site": adapter.name,
        "saved": 0,
        "skipped": 0,
        "failed": 0,
        "errors": [],
        "elapsed": 0.0,
    }
    start = time.monotonic()
    processed = 0
    try:
        for ref in adapter.list_problems():
            if limit is not None and processed >= limit:
                break
            pid = str(ref.get("id", ""))
            if not pid:
                continue
            if not force and exists(outdir, adapter.name, pid):
                stats["skipped"] += 1
                continue
            processed += 1
            try:
                problem = adapter.fetch_problem(ref)
                save_problem(problem, outdir)
                stats["saved"] += 1
                title = (problem.title or "")[:40]
                log(f"[{adapter.name}] ✓ {pid} {title} (题面 {len(problem.statement_markdown)} 字符, 样例 {len(problem.samples)})")
            except Exception as exc:  # noqa: BLE001
                stats["failed"] += 1
                stats["errors"].append(f"{pid}: {exc}")
                log(f"[{adapter.name}] ✗ {pid} {exc}")
    except Exception as exc:  # noqa: BLE001
        stats["failed"] += 1
        stats["errors"].append(f"list_problems: {exc}")
        log(f"[{adapter.name}] 列表获取失败: {exc}")
    stats["elapsed"] = round(time.monotonic() - start, 2)
    return stats