"""抓取调度：逐题抓取并落盘，支持断点续抓（已存在 json 的题默认跳过）。"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Callable, Optional

from .base import SiteAdapter, SiteBlockedError, SkipProblem
from .storage import exists, save_problem


def crawl_site(
    adapter: SiteAdapter,
    outdir: Path,
    limit: Optional[int] = None,
    force: bool = False,
    log: Optional[Callable[[str], None]] = None,
    max_consecutive_failures: int = 8,
    skip: int = 0,
) -> dict:
    """抓取单个站点。

    语义：
    - skip 表示跳过题目列表最前面的 N 条引用（用于把一个站点的列表切成多片并行抓，规避单 IP 限流）；
    - limit 表示「本次最多处理多少题」（跳过已下载的题不计入 limit，便于断点续抓）；
    - force=True 时已存在的题也重新抓取；
    - 单题失败只记录错误，不中断整站；连续失败达到阈值（默认 8）提前停止，避免限流时白跑；
    - SkipProblem（源站本身无题面正文，如仅挂 PDF 链接）单独计入 unsupported，不算失败、不触发连续失败中止；
    - 空题面视为抓取失败，不落盘（防止把限流页/错误页当成数据保存）。
    """
    log = log or (lambda msg: print(msg, flush=True))
    stats = {
        "site": adapter.name,
        "saved": 0,
        "skipped": 0,
        "failed": 0,
        "unsupported": 0,
        "unsupported_ids": [],
        "errors": [],
        "consecutive_failures": 0,
        "aborted": False,
        "blocked": False,
        "elapsed": 0.0,
    }
    start = time.monotonic()
    processed = 0
    list_index = 0
    try:
        for ref in adapter.list_problems():
            if limit is not None and processed >= limit:
                break
            pid = str(ref.get("id", ""))
            if not pid:
                continue
            if list_index < skip:
                list_index += 1
                continue
            list_index += 1
            if not force and exists(outdir, adapter.name, pid):
                stats["skipped"] += 1
                continue
            processed += 1
            try:
                problem = adapter.fetch_problem(ref)
                if not (problem.statement_markdown or problem.statement_html):
                    raise RuntimeError("空题面（解析失败或站点限流）")
                save_problem(problem, outdir)
                stats["saved"] += 1
                stats["consecutive_failures"] = 0
                title = (problem.title or "")[:40]
                log(f"[{adapter.name}] ✓ {pid} {title} (题面 {len(problem.statement_markdown)} 字符, 样例 {len(problem.samples)})")
            except SkipProblem as exc:
                stats["unsupported"] += 1
                stats["unsupported_ids"].append(pid)
                log(f"[{adapter.name}] ↷ {pid} 站点无可用题面，跳过: {exc}")
            except Exception as exc:  # noqa: BLE001
                stats["failed"] += 1
                stats["consecutive_failures"] += 1
                stats["errors"].append(f"{pid}: {exc}")
                log(f"[{adapter.name}] ✗ {pid} {exc}")
                if stats["consecutive_failures"] >= max_consecutive_failures:
                    stats["aborted"] = True
                    log(f"[{adapter.name}] 连续失败 {stats['consecutive_failures']} 次，提前停止（可能被限流）")
                    break
    except SiteBlockedError as exc:
        stats["failed"] += 1
        stats["blocked"] = True
        stats["errors"].append(f"list_problems: {exc}")
        log(f"[{adapter.name}] 列表获取失败（站点网关 IP 白名单拒绝）: {exc}")
    except Exception as exc:  # noqa: BLE001
        stats["failed"] += 1
        stats["errors"].append(f"list_problems: {exc}")
        log(f"[{adapter.name}] 列表获取失败: {exc}")
    stats["elapsed"] = round(time.monotonic() - start, 2)
    return stats