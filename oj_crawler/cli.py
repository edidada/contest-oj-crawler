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
        adapter = get_adapter(name, cookie=args.cookie, delay=args.delay, order=args.order)
        stats = crawl_site(adapter, outdir, limit=args.limit, force=args.force, skip=getattr(args, "skip", 0))
        results.append(stats)
    print("\n== 汇总 ==")
    print(f"{'站点':<12}{'保存':>6}{'跳过':>6}{'不支持':>8}{'失败':>6}{'耗时(s)':>10}")
    for r in results:
        print(
            f"{r['site']:<12}{r.get('saved',0):>6}{r.get('skipped',0):>6}"
            f"{r.get('unsupported',0):>8}{r.get('failed',0):>6}{r.get('elapsed',0):>10}"
        )
        if r.get("unsupported_ids"):
            print(f"  不支持题号({len(r['unsupported_ids'])}): {','.join(r['unsupported_ids'][:60])}")
    saved = sum(r.get("saved", 0) for r in results)
    skipped = sum(r.get("skipped", 0) for r in results)
    unsupported = sum(r.get("unsupported", 0) for r in results)
    failed = sum(r.get("failed", 0) for r in results)
    print(f"合计: 保存 {saved}，跳过 {skipped}，不支持 {unsupported}，失败 {failed}")
    # 有成功或全部跳过（续抓）即算通过；全失败才返回非 0
    if saved == 0 and skipped == 0 and failed > 0:
        return 1
    return 0


def cmd_validate(args) -> int:
    outdir = Path(args.out)
    report = validate_dir(outdir, site=args.site, sample=args.sample)
    print(f"{'站点':<12}{'题量':>6}{'硬错误':>7}{'警告':>6}{'含样例':>7}{'均题面字符':>10}")
    for s, r in report["sites"].items():
        print(f"{s:<12}{r['total']:>6}{r['with_issues']:>7}{r['with_warnings']:>6}{r['with_samples']:>7}{r['avg_chars']:>10}")
    print(f"合计: {report['total']} 题，硬错误 {report['with_issues']} 题，警告 {report['with_warnings']} 题")
    if report["issue_counts"]:
        print("硬错误分布:", json.dumps(report["issue_counts"], ensure_ascii=False))
        for s, r in report["sites"].items():
            for it in r["issues"][:10]:
                print(f"  [错误][{s}] {it['file']}: {'; '.join(it['issues'])}")
    if report["warning_counts"]:
        print("警告分布:", json.dumps(report["warning_counts"], ensure_ascii=False))
        for s, r in report["sites"].items():
            for it in r["warnings"][:5]:
                print(f"  [警告][{s}] {it['file']}: {'; '.join(it['issues'])}")
    # 落盘一份报告（去掉 ids 明细，便于归档）
    slim = {
        "total": report["total"],
        "ok": report["ok"],
        "with_issues": report["with_issues"],
        "with_warnings": report["with_warnings"],
        "issue_counts": report["issue_counts"],
        "warning_counts": report["warning_counts"],
        "sites": {
            s: {
                "total": r["total"],
                "ok": r["ok"],
                "with_issues": r["with_issues"],
                "with_warnings": r["with_warnings"],
                "with_samples": r["with_samples"],
                "avg_chars": r["avg_chars"],
                "issues": r["issues"][:50],
                "warnings": r["warnings"][:50],
            }
            for s, r in report["sites"].items()
        },
    }
    try:
        outdir.mkdir(parents=True, exist_ok=True)
        (outdir / "validate_report.json").write_text(json.dumps(slim, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass

    failed = False
    if report["total"] == 0:
        print("没有可校验的数据", file=sys.stderr)
        return 1
    if args.min_per_site:
        short = {s: r["total"] for s, r in report["sites"].items() if r["total"] < args.min_per_site}
        if short:
            print(f"题量不足 {args.min_per_site}:", json.dumps(short, ensure_ascii=False), file=sys.stderr)
            failed = True
    if getattr(args, "expect_sites", None):
        expected = [s.strip() for s in args.expect_sites.split(",") if s.strip()]
        missing = [s for s in expected if s not in report["sites"]]
        if missing:
            print(f"缺少站点数据: {missing}", file=sys.stderr)
            failed = True
    if args.strict and report["with_issues"] > 0:
        failed = True
    if getattr(args, "strict_warnings", False) and report["with_warnings"] > 0:
        failed = True
    return 1 if failed else 0


def cmd_reindex(args) -> int:
    """从各站点 json 重建 data/index.jsonl（多机/多 job 合并产物后使用）。"""
    from datetime import datetime, timezone

    out = Path(args.out)
    rows = []
    for site_dir in sorted(p for p in out.iterdir() if p.is_dir() and not p.name.startswith("_")):
        for f in sorted(site_dir.glob("*.json")):
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
            rows.append(
                {
                    "site": d.get("site", site_dir.name),
                    "problem_id": d.get("problem_id", f.stem),
                    "title": d.get("title", ""),
                    "url": d.get("url", ""),
                    "has_statement": bool(d.get("statement_html") or d.get("statement_markdown")),
                    "samples": len(d.get("samples") or []),
                    "fetched_at": d.get("fetched_at", ""),
                }
            )
    (out / "index.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + ("\n" if rows else ""),
        encoding="utf-8",
    )
    print(f"reindex: {len(rows)} 条 -> {out / 'index.jsonl'}")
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
    f.add_argument("--skip", type=int, default=0, help="跳过题目列表最前面的 N 条（把列表切片并行抓，规避限流）")
    f.add_argument("--out", default="data", help="输出目录，默认 ./data")
    f.add_argument("--force", action="store_true", help="已存在的题目也重新抓取")
    f.add_argument("--delay", type=float, default=None, help="请求间隔秒数，默认按站点设置")
    f.add_argument("--cookie", default=None, help="Cookie 字符串（也可用环境变量 OJ_COOKIE_<SITE>）")
    f.add_argument(
        "--order",
        choices=["latest", "default"],
        default="latest",
        help="抓取顺序：latest=最新题目/最新比赛优先（默认），default=站点原始顺序",
    )
    f.set_defaults(func=cmd_fetch)

    v = sub.add_parser("validate", help="校验抓取结果")
    v.add_argument("--out", default="data")
    v.add_argument("--site", default=None)
    v.add_argument("--sample", type=int, default=0, help="每站随机抽取 N 题复制到 _sample 目录供人工抽检")
    v.add_argument("--min-per-site", type=int, default=0, help="要求每个站点至少 N 题，不足则返回非 0")
    v.add_argument("--expect-sites", default=None, help="逗号分隔的站点清单；缺任何一个站点的数据就返回非 0（防止某站产物没合并进来却校验通过）")
    v.add_argument("--strict", action="store_true", help="有硬错误时返回非 0")
    v.add_argument("--strict-warnings", action="store_true", help="有警告时也返回非 0")
    v.set_defaults(func=cmd_validate)

    rx = sub.add_parser("reindex", help="从各站点 json 重建 index.jsonl")
    rx.add_argument("--out", default="data")
    rx.set_defaults(func=cmd_reindex)
    return p


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())