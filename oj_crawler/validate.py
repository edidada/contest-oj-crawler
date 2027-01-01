"""抽检校验：区分硬错误（数据不可用）与警告（需人工看一眼）。

硬错误（`--strict` 时返回非 0）：
- 空题面、题面过短(<40 字符)、题面无正文（只剩分节标题 / 只有 PDF 链接 / 空白，去标题后正文<20 字）、
  标题为空、缺少 url、疑似乱码（Ã./â€/ï¿½；U+FFFD 只有适配器登记了源站自带数量时才降级为警告）、公式占位符残留
警告（默认只报告，可加 `--strict-warnings` 升级为失败）：
- 无样例、$ 定界符数量为奇数、LaTeX 环境未闭合、疑似 \\xNN 转义残留、源站页面自带替换字符 U+FFFD
"""

from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import List, Optional

_MOJIBAKE_RE = re.compile(r"(Ã.|â€|ï¿½)")
_PLACEHOLDER_RE = re.compile(r"ZZMATHPLACEHOLDER\d+ZZ")
_HEX_ESCAPE_RE = re.compile(r"\\x[0-9a-fA-F]{2}")
_LATEX_ENVS = ("equation", "align", "aligned", "cases", "matrix", "pmatrix", "bmatrix")
_HEADING_LINE_RE = re.compile(r"^\s{0,3}#{1,6}\s.*$", re.M)
_MD_LINK_RE = re.compile(r"\[([^\]]*)\]\(([^)]+)\)")
_PDF_LINK_RE = re.compile(r"\]\([^)]*\.pdf[^)]*\)", re.I)


def _text_of(data: dict) -> str:
    return data.get("statement_markdown") or data.get("statement_html") or ""


def _body_chars(md: str) -> int:
    """去掉标题行、链接地址、空白和标点后剩下的正文字符数（字母/数字/汉字）。"""
    s = _HEADING_LINE_RE.sub("", md)
    s = _MD_LINK_RE.sub(r"\1", s)
    return len(re.sub(r"[\s\W_]+", "", s))


def _check_errors(data: dict) -> List[str]:
    """硬错误：数据本身不可用。"""
    errors: List[str] = []
    md = (data.get("statement_markdown") or "").strip()
    html = (data.get("statement_html") or "").strip()
    if not md and html:
        from .utils import html_to_markdown

        md = html_to_markdown(html).strip()
    if not md:
        return ["空题面"]
    text = md
    if len(text) < 40:
        errors.append(f"题面过短({len(text)}字符)")
    body = _body_chars(text)
    if body < 20:
        if _PDF_LINK_RE.search(text):
            errors.append("题面仅含 PDF 链接(无正文)")
        else:
            errors.append(f"题面无正文(仅 {body} 字)")
    if not (data.get("title") or "").strip():
        errors.append("标题为空")
    if not data.get("url"):
        errors.append("缺少 url")
    if _MOJIBAKE_RE.search(text):
        errors.append("疑似乱码")
    n_fffd = text.count("\ufffd")
    if n_fffd:
        declared = (data.get("metadata") or {}).get("source_replacement_chars")
        # 源站 HTML 本身就带 U+FFFD（如 POJ 老题迁移损坏的列表符号），适配器已登记数量 → 只警告；
        # 未登记或数量对不上，说明是抓取/解码环节引入的，仍按硬错误处理
        if not (isinstance(declared, int) and declared == n_fffd):
            errors.append("疑似乱码")
    if _PLACEHOLDER_RE.search(text):
        errors.append("公式占位符残留")
    return errors


def _check_warnings(data: dict) -> List[str]:
    """警告：不一定错（交互题无样例、代码块里有 $ 等），但值得人工确认。"""
    warnings: List[str] = []
    text = _text_of(data)
    if not text:
        return warnings
    if not data.get("samples"):
        warnings.append("无样例")
    total_dollar = text.count("$")
    if total_dollar % 2 != 0:
        warnings.append("$ 定界符数量为奇数")
    for env in _LATEX_ENVS:
        if text.count(f"\\begin{{{env}}}") != text.count(f"\\end{{{env}}}"):
            warnings.append(f"{env} 环境未闭合")
    if _HEX_ESCAPE_RE.search(text):
        warnings.append("疑似 \\xNN 转义残留")
    n_fffd = text.count("\ufffd")
    if n_fffd and (data.get("metadata") or {}).get("source_replacement_chars") == n_fffd:
        warnings.append(f"源站页面自带替换字符 U+FFFD ×{n_fffd}")
    return warnings


def _check_one(data: dict) -> List[str]:
    """兼容旧接口：返回硬错误列表。"""
    return _check_errors(data)


def validate_dir(outdir: Path, site: Optional[str] = None, sample: int = 0) -> dict:
    """校验 outdir 下某个站点（或全部站点）的抓取结果，并给出统计信息。"""
    outdir = Path(outdir)
    sites = (
        sorted(p.name for p in outdir.iterdir() if p.is_dir() and not p.name.startswith("_"))
        if outdir.exists()
        else []
    )
    if site:
        sites = [s for s in sites if s == site]
    report = {
        "total": 0,
        "ok": 0,
        "with_issues": 0,
        "with_warnings": 0,
        "sites": {},
        "issue_counts": {},
        "warning_counts": {},
    }
    for s in sites:
        files = sorted((outdir / s).glob("*.json"))
        site_report = {
            "total": len(files),
            "ok": 0,
            "with_issues": 0,
            "with_warnings": 0,
            "with_samples": 0,
            "avg_chars": 0,
            "issues": [],
            "warnings": [],
        }
        total_chars = 0
        for f in files:
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except Exception as exc:  # noqa: BLE001
                site_report["with_issues"] += 1
                site_report["issues"].append({"file": f.name, "issues": [f"JSON 解析失败: {exc}"]})
                continue
            text = _text_of(data)
            total_chars += len(text)
            if data.get("samples"):
                site_report["with_samples"] += 1
            errors = _check_errors(data)
            warnings = _check_warnings(data)
            if errors:
                site_report["with_issues"] += 1
                site_report["issues"].append({"file": f.name, "issues": errors})
                for it in errors:
                    report["issue_counts"][it] = report["issue_counts"].get(it, 0) + 1
            if warnings:
                site_report["with_warnings"] += 1
                site_report["warnings"].append({"file": f.name, "issues": warnings})
                for it in warnings:
                    report["warning_counts"][it] = report["warning_counts"].get(it, 0) + 1
            if not errors:
                site_report["ok"] += 1
        site_report["avg_chars"] = round(total_chars / len(files)) if files else 0
        report["sites"][s] = site_report
        report["total"] += site_report["total"]
        report["ok"] += site_report["ok"]
        report["with_issues"] += site_report["with_issues"]
        report["with_warnings"] += site_report["with_warnings"]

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