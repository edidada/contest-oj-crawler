"""离线单元测试：不联网，验证公式保护、落盘、校验与调度逻辑。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from oj_crawler.base import Problem, SiteAdapter, SiteBlockedError, SkipProblem
from oj_crawler.runner import crawl_site
from oj_crawler.storage import render_markdown, save_problem
from oj_crawler.utils import html_to_markdown, normalize_latex, safe_name
from oj_crawler.validate import _check_errors, _check_one, _check_warnings, validate_dir


def test_safe_name():
    assert safe_name("1A") == "1A"
    assert safe_name("abc/def") == "abc_def"
    assert safe_name("") == "unknown"


def test_html_to_markdown_keeps_latex():
    html = '<div><p>Given $n$ and <span>$a_i$</span>, compute $$\\sum_{i=1}^n a_i$$</p></div>'
    md = html_to_markdown(html)
    assert "$n$" in md
    assert "$a_i$" in md
    assert "\\sum_{i=1}^n a_i" in md


def test_codeforces_dollar_triple_normalized():
    html = "<p>Compute $$$a_i + b_i$$$ where $$$n \\le 10^5$$$.</p>"
    md = html_to_markdown(html)
    assert "$$$" not in md
    assert "$a_i + b_i$" in md


def test_normalize_latex():
    assert normalize_latex("$$$x$$$") == "$x$"


def test_save_problem(tmp_path: Path):
    p = Problem(
        site="demo",
        problem_id="1000",
        title="A+B",
        url="http://example.com/1000",
        statement_html="<p>Read $a$ and $b$</p>",
        statement_markdown="Read $a$ and $b$",
        samples=[{"input": "1 2", "output": "3"}],
    )
    path = save_problem(p, tmp_path)
    assert path.exists()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["problem_id"] == "1000"
    md = render_markdown(p)
    assert "## 题面" in md and "## 样例" in md and "1 2" in md
    index = tmp_path / "index.jsonl"
    assert index.exists() and len(index.read_text(encoding="utf-8").splitlines()) == 1


def test_validate_detects_issues():
    base = {"title": "T", "url": "http://x/1", "samples": [{"input": "1", "output": "2"}]}
    ok_text = "Given $n$, compute $n^2$ for all inputs and output the answer modulo 1e9+7."
    assert _check_errors({**base, "statement_markdown": ok_text}) == []
    assert _check_warnings({**base, "statement_markdown": ok_text}) == []
    # 硬错误
    assert "空题面" in _check_one({"statement_markdown": "", "statement_html": ""})
    assert "疑似乱码" in _check_errors({**base, "statement_markdown": "Ã©tÃ© " * 20})
    assert "公式占位符残留" in _check_errors(
        {**base, "statement_markdown": "Given ZZMATHPLACEHOLDER1ZZ compute it modulo 1e9+7 now."}
    )
    assert "标题为空" in _check_errors({**base, "title": "", "statement_markdown": ok_text})
    # 只有分节标题、正文为空（POJ 空题面）→ 硬错误
    hdr_only = "### Description\n\n### Input\n\n### Output\n\n### Source"
    assert any("题面无正文" in e for e in _check_errors({**base, "statement_markdown": hdr_only}))
    # 只有 PDF 链接没有正文 → 硬错误（单列原因）
    pdf_only = "### Description\n\n[Download Problems](/images/20111210problems.pdf)\n\n### Input\n\n### Output"
    assert "题面仅含 PDF 链接(无正文)" in _check_errors({**base, "statement_markdown": pdf_only})
    # 警告
    odd = "Given $n computes n^2 for all inputs and output modulo 1e9+7 please."
    assert any("$ 定界符" in i for i in _check_warnings({**base, "statement_markdown": odd}))
    assert "无样例" in _check_warnings({**base, "samples": [], "statement_markdown": ok_text})
    assert any("cases" in i for i in _check_warnings({**base, "statement_markdown": "$\\begin{cases}1\\end{cases}$ then $\\begin{cases}2$ alone."}))
    assert "疑似 \\xNN 转义残留" in _check_warnings(
        {**base, "statement_markdown": "print \\x20 ok and then compute something long enough for the length rule."}
    )


def test_validate_dir(tmp_path: Path):
    save_problem(
        Problem(
            site="demo",
            problem_id="1",
            title="t",
            url="http://x/1",
            statement_markdown="Given $n$ compute $n^2$ and print it modulo 1e9+7 please.",
            samples=[{"input": "1", "output": "1"}],
        ),
        tmp_path,
    )
    rep = validate_dir(tmp_path)
    assert rep["total"] == 1 and rep["ok"] == 1 and rep["with_issues"] == 0
    rep2 = validate_dir(tmp_path, sample=1)
    assert (tmp_path / "_sample").exists() and rep2["total"] == 1
    # _sample 抽检目录不算站点（否则 --min-per-site 会把 _sample: 0 当题量不足）
    rep3 = validate_dir(tmp_path)
    assert rep3["total"] == 1 and "_sample" not in rep3["sites"]


class FakeAdapter(SiteAdapter):
    name = "fake"
    display_name = "Fake"
    delay = 0.2

    def list_problems(self, limit=None):
        for i in range(1, 6):
            yield {"id": str(i), "title": f"T{i}", "url": f"http://x/{i}"}

    def fetch_problem(self, ref):
        if ref["id"] == "3":
            raise RuntimeError("boom")
        return Problem(site=self.name, problem_id=ref["id"], title=ref["title"], statement_markdown="Given $x$ print $x$.")


def test_crawl_site_limit_and_resume(tmp_path: Path):
    adapter = FakeAdapter()
    s1 = crawl_site(adapter, tmp_path, limit=2, log=lambda m: None)
    assert s1["saved"] == 2 and s1["failed"] == 0
    # 续抓：已存在 1、2 会被跳过，本次再抓 3（失败）、4，共处理 2 题
    s2 = crawl_site(adapter, tmp_path, limit=2, log=lambda m: None)
    assert s2["skipped"] == 2 and s2["failed"] == 1 and s2["saved"] == 1
    s3 = crawl_site(adapter, tmp_path, log=lambda m: None)
    assert s3["skipped"] == 3 and s3["failed"] == 1 and s3["saved"] == 1  # 第 5 题补上


class EmptyAdapter(SiteAdapter):
    name = "empty"
    display_name = "Empty"
    delay = 0.2

    def list_problems(self, limit=None):
        for i in range(1, 15):
            yield {"id": str(i), "title": f"T{i}", "url": f"http://x/{i}"}

    def fetch_problem(self, ref):
        return Problem(site=self.name, problem_id=ref["id"], title="t", url=ref["url"])  # 空题面


def test_crawl_site_rejects_empty_statement_and_aborts(tmp_path: Path):
    stats = crawl_site(EmptyAdapter(), tmp_path, log=lambda m: None, max_consecutive_failures=5)
    assert stats["saved"] == 0
    assert stats["failed"] == 5 and stats["aborted"] is True
    assert not (tmp_path / "empty").exists() or not list((tmp_path / "empty").glob("*.json"))


def test_crawl_site_skip_slice(tmp_path: Path):
    adapter = FakeAdapter()
    s = crawl_site(adapter, tmp_path, skip=2, limit=2, log=lambda m: None)
    # 跳过前 1、2，处理 3（失败）、4（成功）
    assert s["saved"] == 1 and s["failed"] == 1
    assert (tmp_path / "fake" / "4.json").exists() and not (tmp_path / "fake" / "1.json").exists()


class SkipMidAdapter(SiteAdapter):
    name = "skipmid"
    display_name = "SkipMid"
    delay = 0.2

    def list_problems(self, limit=None):
        for i in range(1, 7):
            yield {"id": str(i), "title": f"T{i}", "url": f"http://x/{i}"}

    def fetch_problem(self, ref):
        if ref["id"] in ("2", "3"):
            raise SkipProblem("站点仅提供 PDF 链接，无题面正文")
        return Problem(site=self.name, problem_id=ref["id"], title=ref["title"], statement_markdown="Given $x$ print $x$.")


def test_crawl_site_skip_problem_not_counted_as_failure(tmp_path: Path):
    s = crawl_site(SkipMidAdapter(), tmp_path, log=lambda m: None, max_consecutive_failures=2)
    assert s["saved"] == 4 and s["unsupported"] == 2 and s["failed"] == 0 and s["aborted"] is False
    assert s["unsupported_ids"] == ["2", "3"]


def test_render_interaction_sample():
    p = Problem(
        site="demo",
        problem_id="2",
        title="I",
        statement_markdown="Statement",
        samples=[{"kind": "interaction", "input": "", "output": "> ? 1\n< 2"}],
    )
    md = render_markdown(p)
    assert "交互记录" in md and "? 1" in md


def test_cli_validate_expect_sites(tmp_path: Path, capsys):
    from oj_crawler.cli import main

    save_problem(
        Problem(
            site="demo",
            problem_id="1",
            title="t",
            url="http://x/1",
            statement_markdown="Given $n$ compute $n^2$ and print it modulo 1e9+7 please.",
            samples=[{"input": "1", "output": "1"}],
        ),
        tmp_path,
    )
    # 清单里有 poj 但数据目录里没有 → 返回 1
    rc = main(["validate", "--out", str(tmp_path), "--expect-sites", "demo,poj"])
    assert rc == 1 and "poj" in capsys.readouterr().err
    # 清单与实际一致 → 通过
    rc2 = main(["validate", "--out", str(tmp_path), "--expect-sites", "demo", "--min-per-site", "1"])
    assert rc2 == 0


class _BlockedAdapter(SiteAdapter):
    name = "blocked"
    display_name = "Blocked"
    delay = 0.2

    def list_problems(self, limit=None):
        raise SiteBlockedError("站点网关按来源 IP 拒绝访问（HTTP 403）")
        yield  # pragma: no cover


def test_validate_source_replacement_chars():
    """POJ 老题源站自带 U+FFFD：适配器登记数量后降级为警告，未登记/数量不符仍是硬错误。"""
    base = {"title": "T", "url": "http://x/1", "samples": [{"input": "1", "output": "2"}]}
    text = "The planks have different lengths: \ufffdThe planks are numbered from 1 to N and N is up to 1000."
    assert text.count("\ufffd") == 1
    assert "疑似乱码" in _check_errors({**base, "statement_markdown": text})
    declared = {**base, "statement_markdown": text, "metadata": {"source_replacement_chars": 1}}
    assert _check_errors(declared) == []
    assert any("U+FFFD" in w for w in _check_warnings(declared))
    # 数量对不上（实际 2 处只声明 1 处）→ 仍按硬错误
    text2 = text + " \ufffd extra"
    assert "疑似乱码" in _check_errors({**declared, "statement_markdown": text2})
    # 其它乱码模式即使有登记也仍是硬错误
    bad = "Ã©tÃ© " * 20 + "\ufffd"
    assert "疑似乱码" in _check_errors({**base, "statement_markdown": bad, "metadata": {"source_replacement_chars": 1}})


def test_gateway_ip_block_raises_site_blocked_without_retry():
    """网关 IP 白名单 403（HDU 2027-01 的响应）要直接抛 SiteBlockedError 且不重试。"""
    import requests

    calls = []

    class Dummy(SiteAdapter):
        name = "dummy"
        delay = 0.2

    adapter = Dummy()
    resp = requests.Response()
    resp.status_code = 403
    resp._content = b'{"message":"Your IP address is not allowed"}'
    resp.headers["Content-Type"] = "application/json; charset=utf-8"
    resp.url = "https://acm.hdu.edu.cn/listproblem.php?vol=1"

    def fake_request(*args, **kwargs):
        calls.append(args)
        return resp

    adapter.session.request = fake_request
    with pytest.raises(SiteBlockedError, match="IP"):
        adapter.get("https://acm.hdu.edu.cn/listproblem.php?vol=1")
    assert len(calls) == 1  # 网关 IP 拒绝不重试


def test_crawl_site_reports_blocked_flag(tmp_path: Path):
    stats = crawl_site(_BlockedAdapter(), tmp_path, log=lambda m: None)
    assert stats["blocked"] is True and stats["failed"] == 1 and stats["saved"] == 0