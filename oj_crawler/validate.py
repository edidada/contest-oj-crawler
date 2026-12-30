"""抽检校验：题量、空题面、标题、公式定界符、LaTeX 环境、乱码、样例覆盖。"""

from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import List, Optional

_MOJIBAKE_RE = re.compile(r"(Ã.|â€|ï¿½|\ufffd)")
_PLACEHOLDER_RE = re.compile(r"ZZMATHPLACEHOLDER\d+ZZ")


def _check_one(data: dict) -> List[str]:
    issues: List[str] = []
    md = data.get("statement_markdown") or ""
    html = data.get("statement_html") or ""
    if not md and not html:
        issues.append("空题面")
        return issues
    text = md or html
    if len(text) < 40:
        issues.append(f"题面过短({len(text)}字符)")
    if not (data.get("title") or "").strip():
        issues.append("标题为空")
    if not data.get("url"):
        issues.append("缺少 url")
    if not data.get("samples"):
        issues.append("无样例")
    if _MOJIBAKE_RE.search(text):
        issues.append("疑似乱码")
    if _PLACEHOLDER_RE.search(text):
        issues.append("公式占位符残留")
    # 公式定界符平衡：去掉 $$ 后再数 $，应为偶数
    t = text.replace("$$", "")
    if t.count("$") % 2 != 0:
        issues.append("$ 定界符不成对")
    if text.count("$$") % 2 != 0:
        issues.append("$$ 定界符不成对")
    for env in ("equation", "align", "aligned", "cases", "matrix", "pmatrix", "bmatrix"):
        if text.count(f"\\begin{{{env}}}") != text.count(f"\\end{{{env}}}"):
            issues.append(f"{env} 环境未闭合")
    # 转义残留
    if "\\x" in text and "\\times" not in text:
        issues.append("存在可疑转义残留")
    return issues


def validate_dir(outdir: Path, site: Optional[str] = None, sample: int = 0) -> dict:
    """校验 outdir 下某个站点（或全部站点）的抓取结果，并给出统计信息。"""
    outdir = Path(outdir)
    sites = sorted([p.name for p in outdir.iterdir() if p.is_dir()]) if outdir.exists() else []
    if site:
        sites = [s for s in sites if s == site]
    report = {"total": 0, "ok": 0, "with_issues": 0, "sites": {}, "issue_counts": {}}
    for s in sites:
        files = sorted((outdir / s).glob("*.json"))
        site_report = {
            "total": len(files),
            "ok": 0,
            "with_issues": 0,
            "with_samples": 0,
            "avg_chars": 0,
            "ids": [],
            "issues": [],
        }
        total_chars = 0
        for f in files:
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except Exception as exc:  # noqa: BLE001
                site_report["with_issues"] += 1
                site_report["issues"].append({"file": f.name, "issues": [f"JSON 解析失败: {exc}"]})
                continue
            site_report["ids"].append(str(data.get("problem_id", f.stem)))
            text = data.get("statement_markdown") or data.get("statement_html") or ""
            total_chars += len(text)
            if data.get("samples"):
                site_report["with_samples"] += 1
            issues = _check_one(data)
            if issues:
                site_report["with_issues"] += 1
                site_report["issues"].append({"file": f.name, "issues": issues})
                for it in issues:
                    report["issue_counts"][it] = report["issue_counts"].get(it, 0) + 1
            else:
                site_report["ok"] += 1
        site_report["avg_chars"] = round(total_chars / len(files)) if files else 0
        report["sites"][s] = site_report
        report["total"] += site_report["total"]
        report["ok"] += site_report["ok"]
        report["with_issues"] += site_report["with_issues"]

        if sample:
            files_pool = files
            picked = random.sample(files_pool, min(sample, len(files_pool)))
            sample_dir = outdir / "_sample"
            sample_dir.mkdir(exist_ok=True)
            for f in picked:
                md = f.with_suffix(".md")
                if md.exists():
                    (sample_dir / f"{s}__{md.name}").write_text(md.read_text(encoding="utf-8"), encoding="utf-8")
    return report