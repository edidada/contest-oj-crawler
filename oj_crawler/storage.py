"""落盘：每题一份 json（结构化）+ 一份 md（人读），并追加 index.jsonl。"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .base import Problem
from .utils import safe_name


def site_dir(outdir: Path, site: str) -> Path:
    d = Path(outdir) / site
    d.mkdir(parents=True, exist_ok=True)
    return d


def problem_paths(outdir: Path, site: str, problem_id: str):
    d = site_dir(outdir, site)
    stem = safe_name(problem_id)
    return d / f"{stem}.json", d / f"{stem}.md"


def exists(outdir: Path, site: str, problem_id: str) -> bool:
    json_path, _ = problem_paths(outdir, site, problem_id)
    return json_path.exists()


def render_markdown(p: Problem) -> str:
    lines = [f"# [{p.problem_id}] {p.title}".rstrip(), ""]
    meta = [
        ("site", p.site),
        ("problem_id", p.problem_id),
        ("url", p.url),
        ("tags", ", ".join(p.tags) if p.tags else ""),
        ("difficulty", p.difficulty),
        ("time_limit", p.time_limit),
        ("memory_limit", p.memory_limit),
        ("fetched_at", p.fetched_at),
    ]
    for key, val in meta:
        if val not in (None, ""):
            lines.append(f"- **{key}**: {val}")
    lines.append("")
    lines.append("## 题面")
    lines.append("")
    lines.append(p.statement_markdown or p.statement_html or "（题面为空）")
    if p.samples:
        lines.append("")
        lines.append("## 样例")
        for i, s in enumerate(p.samples, 1):
            lines.append("")
            lines.append(f"### 样例 {i}")
            lines.append("")
            if s.get("kind") == "interaction":
                lines.append("交互记录：")
                lines.append("```")
                lines.append(str(s.get("output", "")))
                lines.append("```")
                continue
            lines.append("输入：")
            lines.append("```")
            lines.append(str(s.get("input", "")))
            lines.append("```")
            lines.append("输出：")
            lines.append("```")
            lines.append(str(s.get("output", "")))
            lines.append("```")
    lines.append("")
    return "\n".join(lines)


def save_problem(p: Problem, outdir: Path) -> Path:
    if not p.fetched_at:
        p.fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    json_path, md_path = problem_paths(outdir, p.site, p.problem_id)
    json_path.write_text(
        json.dumps(p.to_dict(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    md_path.write_text(render_markdown(p), encoding="utf-8")
    index_path = Path(outdir) / "index.jsonl"
    with index_path.open("a", encoding="utf-8") as fh:
        fh.write(
            json.dumps(
                {
                    "site": p.site,
                    "problem_id": p.problem_id,
                    "title": p.title,
                    "url": p.url,
                    "has_statement": bool(p.statement_html or p.statement_markdown),
                    "samples": len(p.samples),
                    "fetched_at": p.fetched_at,
                },
                ensure_ascii=False,
            )
            + "\n"
        )
    return json_path