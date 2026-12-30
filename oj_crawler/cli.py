"""命令行入口：

    python -m oj_crawler sites
    python -m oj_crawler fetch --site codeforces --limit 2 --out data
    python -m oj_crawler fetch --site all --limit 2 --out data
    python -m oj_crawler validate --out data --sample 2
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .runner import crawl_site
from .sites import ADAPTERS, PLANNED, get_adapter, list_sites
from .validate import validate_dir


def cmd_sites(args) -> int:
    rows = list_sites()
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0
    print(f"{'站点':<12}{'状态':<10}说明")
    for r in rows:
        status = "已实现" if r["implemented"] else "待适配"
        note = r.get("note") or ("需要 Cookie" if r["needs_cookie"] else "")
        print(f"{r['name']:<12}{status:<10}{note}")
    return 0


def cmd_fetch(args) -> int:
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    names = list(ADAPTERS) if args.site == "all" else [s.strip() for s in args.site.split(",") if s.strip()]
    results = []
    for name in names:
        if name not in ADAPTERS:
            print(f"[skip] 未知或未实现站点: {name}", file=sys.stderr)
            results.append({"site": name, "saved": 0, "skipped": 0, "failed": 1, "errors": ["未实现"]})
            continue
        adapter = get_adapter(name, cookie=args.cookie, delay=args.delay)
        stats = crawl_site(adapter, outdir, limit=args.limit, force=args.force)
        results.append(stats)
    print("\n== 汇总 ==")
    print(f"{'站点':<12}{'保存':>6}{'跳过':>6}{'失败':>6}{'耗时(s)':>10}")
    for r in results:
        print(f"{r['site']:<12}{r.get('saved',0):>6}{r.get('skipped',0):>6}{r.get('failed',0):>6}{r.get('elapsed',0):>10}")
    saved = sum(r.get("saved", 0) for r in results)
    skipped = sum(r.get("skipped", 0) for r in results)
    failed = sum(r.get("failed", 0) for r in results)
    print(f"合计: 保存 {saved}，跳过 {skipped}，失败 {failed}")
    # 有成功或全部跳过（续抓）即算通过；全失败才返回非 0
    if saved == 0 and skipped == 0 and failed > 0:
        return 1
    return 0


def cmd_validate(args) -> int:
    report = validate_dir(Path(args.out), site=args.site, sample=args.sample)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["total"] == 0:
        print("没有可校验的数据", file=sys.stderr)
        return 1
    if args.strict and report["with_issues"] > 0:
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="oj_crawler", description="竞赛题库（OJ）题目抓取工具")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("sites", help="列出支持的站点")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_sites)

    f = sub.add_parser("fetch", help="抓取题目")
    f.add_argument("--site", default="all", help="站点名（逗号分隔）或 all")
    f.add_argument("--limit", type=int, default=None, help="每个站点本次最多抓取的题数")
    f.add_argument("--out", default="data", help="输出目录，默认 ./data")
    f.add_argument("--force", action="store_true", help="已存在的题目也重新抓取")
    f.add_argument("--delay", type=float, default=None, help="请求间隔秒数，默认按站点设置")
    f.add_argument("--cookie", default=None, help="Cookie 字符串（也可用环境变量 OJ_COOKIE_<SITE>）")
    f.set_defaults(func=cmd_fetch)

    v = sub.add_parser("validate", help="校验抓取结果")
    v.add_argument("--out", default="data")
    v.add_argument("--site", default=None)
    v.add_argument("--sample", type=int, default=0, help="每站随机抽取 N 题复制到 _sample 目录供人工抽检")
    v.add_argument("--strict", action="store_true", help="有问题时返回非 0")
    v.set_defaults(func=cmd_validate)
    return p


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())