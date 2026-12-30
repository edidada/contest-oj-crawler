"""解析器离线单测：基于实测页面结构片段，不联网。"""

from __future__ import annotations

from bs4 import BeautifulSoup

from oj_crawler.sites.atcoder import _parse_interactive_tables
from oj_crawler.sites.hdu import _ROW_RE
from oj_crawler.sites.luogu import _lentille
from oj_crawler.sites.poj import PojAdapter
from oj_crawler.sites.uoj import _parse_samples
from oj_crawler.utils import extract_samples_by_label, extract_sections, html_to_markdown, max_int_from_links


def test_max_int_from_links():
    soup = BeautifulSoup(
        '<a href="?page=1"></a><a href="?page=17"></a><a href="listproblem.php?vol=3"></a>', "lxml"
    )
    assert max_int_from_links(soup, r"page=(\d+)") == 17
    assert max_int_from_links(soup, r"vol=(\d+)") == 3
    assert max_int_from_links(soup, r"nope=(\d+)") == 0


def test_hdu_row_regex():
    text = 'p(0,1000,-1,"A + B Problem",340121,1153512);p(1,1001,-1,"Sum Problem",205015,799233);'
    rows = [(m.group(1), m.group(2)) for m in _ROW_RE.finditer(text)]
    assert rows == [("1000", "A + B Problem"), ("1001", "Sum Problem")]


def test_poj_sections_and_samples():
    html = """
    <p class="pst">Description</p>
    <div class="ptx" lang="en-US">Compute $a + b$.</div>
    <p class="pst">Input</p>
    <div class="ptx" lang="en-US">Two integers.</div>
    <p class="pst">Sample Input</p>
    <pre class="sio">1 2
</pre>
    <p class="pst">Sample Output</p>
    <pre class="sio">3
</pre>
    """
    soup = BeautifulSoup(html, "lxml")
    sections = extract_sections(soup, "p.pst", content_classes=("ptx", "sio"), content_tags=("div", "pre"))
    heads = [h for h, _ in sections]
    assert heads == ["Description", "Input", "Sample Input", "Sample Output"]
    assert "$a + b$" in sections[0][1].get_text()
    assert sections[2][1].get_text().strip() == "1 2"


def test_hdu_sections():
    html = """
    <div class=panel_title align=left>Problem Description</div>
    <div class=panel_content>Calculate <i>A + B</i>.<br></div>
    <div class=panel_title align=left>Sample Input</div>
    <div class=panel_content><pre><div>1 1
</div></pre></div>
    """
    soup = BeautifulSoup(html, "lxml")
    sections = extract_sections(soup, "div.panel_title", content_classes=("panel_content",), content_tags=("div",))
    assert [h for h, _ in sections] == ["Problem Description", "Sample Input"]
    md = html_to_markdown(str(sections[0][1]))
    assert "A + B" in md


def test_luogu_lentille_extract():
    html = (
        '<html><head><script id="lentille-context" type="application/json">'
        '{"data":{"problem":{"pid":"P1000","name":"超级玛丽游戏","difficulty":1}}}'
        "</script></head></html>"
    )
    data = _lentille(html)
    assert data is not None
    assert data["data"]["problem"]["pid"] == "P1000"
    assert _lentille("<html></html>") is None


def test_uoj_samples_cn_and_en():
    html = """
    <article class="uoj-article">
      <h3>输入格式</h3><p>第一行两个整数。</p>
      <h3>样例 #1</h3>
      <h4>输入 #1</h4><pre>4 4 2
1 4 6</pre>
      <h4>输出 #1</h4><pre>13</pre>
      <h4>【样例 1 解释】</h4><p>...</p>
      <h3>样例 #2</h3>
      <h4>输入 #2</h4><pre>1 1</pre>
      <h4>输出 #2</h4><pre>2</pre>
    </article>
    """
    node = BeautifulSoup(html, "lxml").select_one("article.uoj-article")
    samples = _parse_samples(node)
    assert samples == [
        {"input": "4 4 2\n1 4 6", "output": "13"},
        {"input": "1 1", "output": "2"},
    ]
    old = BeautifulSoup(
        '<article class="uoj-article"><h4>input</h4><pre>1 2</pre><h4>output</h4><pre>3</pre></article>',
        "lxml",
    ).select_one("article.uoj-article")
    assert _parse_samples(old) == [{"input": "1 2", "output": "3"}]


def test_uoj_samples_h3_level_and_noip_headers():
    html = """
    <article class="uoj-article">
      <h2>输入格式</h2><p>...</p>
      <h2>输入输出样例 #1</h2>
      <h3>输入 #1</h3><pre>2 10 4 1 3 3</pre>
      <h3>输出 #1</h3><pre>4</pre>
      <h2>输入输出样例 #2</h2>
      <h3>输入 #2</h3><pre>3 15 1 7 2 3 3 1</pre>
      <h3>输出 #2</h3><pre>8</pre>
      <h2>说明/提示</h2><h3>【样例 1 解释】</h3><p>...</p>
    </article>
    """
    node = BeautifulSoup(html, "lxml").select_one("article.uoj-article")
    assert _parse_samples(node) == [
        {"input": "2 10 4 1 3 3", "output": "4"},
        {"input": "3 15 1 7 2 3 3 1", "output": "8"},
    ]


def test_atcoder_japanese_sample_labels():
    html = '<div id="task-statement"><h3>入力例 1</h3><pre>1 2</pre><h3>出力例 1</h3><pre>3</pre></div>'
    node = BeautifulSoup(html, "lxml").select_one("#task-statement")
    got = extract_samples_by_label(node, labels_in=("sample input", "入力例"), labels_out=("sample output", "出力例"))
    assert got == [{"input": "1 2", "output": "3"}]


def test_atcoder_interactive_table_samples():
    html = """
    <div id="task-statement">
      <div class="part"><section>
        <h3>Sample Input/Output</h3>
        <table class="table table-bordered">
          <thead><tr><th>Input</th><th>Output</th><th>Description</th></tr></thead>
          <tbody>
            <tr><td><code>3</code></td><td></td><td>The number of juices</td></tr>
            <tr><td></td><td><code>2</code></td><td>number of friends</td></tr>
            <tr><td><code>1</code></td><td></td><td>broken</td></tr>
          </tbody>
        </table>
      </section></div>
      <div class="part"><section><h3>Constraints</h3>
        <table><thead><tr><th>X</th><th>Y</th></tr></thead><tbody><tr><td>1</td><td>2</td></tr></tbody></table>
      </section></div>
    </div>
    """
    node = BeautifulSoup(html, "lxml").select_one("#task-statement")
    assert _parse_interactive_tables(node) == [{"kind": "interaction", "input": "", "output": "> 3\n< 2\n> 1"}]


def test_poj_volume_refs_sorted_latest_first():
    html = '<a href="problem?id=4000">A</a><a href="problem?id=4002">C</a><a href="problem?id=4001">B</a>'
    soup = BeautifulSoup(html, "lxml")
    latest = PojAdapter(order="latest")._volume_refs(soup)
    assert [r["id"] for r in latest] == ["4002", "4001", "4000"]
    default = PojAdapter(order="default")._volume_refs(soup)
    assert [r["id"] for r in default] == ["4000", "4002", "4001"]


class _FakeResp:
    def __init__(self, html: str):
        self.content = html.encode("utf-8")
        self.headers = {"Content-Type": "text/html; charset=utf-8"}


def _poj_page(body: str) -> str:
    return (
        "<html><head><title>4053 -- World of Goo</title></head><body>"
        '<p class="pst">Description</p>' + body +
        '<p class="pst">Input</p><div class="ptx" lang="en-US"></div>'
        '<p class="pst">Output</p><div class="ptx" lang="en-US"></div>'
        '<p class="pst">Source</p><div class="ptx" lang="en-US"></div>'
        "</body></html>"
    )


def test_poj_blank_statement_and_pdf_only_are_skipped():
    import pytest

    from oj_crawler.base import SkipProblem

    ref = {"id": "4053", "title": "World of Goo", "url": "http://poj.org/problem?id=4053"}
    blank = PojAdapter()
    blank.get = lambda url, **kw: _FakeResp(_poj_page('<div class="ptx" lang="en-US"></div>'))
    with pytest.raises(SkipProblem):
        blank.fetch_problem(ref)

    pdf_only = PojAdapter()
    pdf_only.get = lambda url, **kw: _FakeResp(
        _poj_page('<div class="ptx" lang="en-US"><a href="/images/20111210problems.pdf">Download Problems</a></div>')
    )
    with pytest.raises(SkipProblem) as exc:
        pdf_only.fetch_problem(ref)
    assert "PDF" in str(exc.value)


def test_poj_real_statement_parsed():
    page = _poj_page('<div class="ptx" lang="en-US">Given $n$ points, output the minimum spanning tree weight modulo 1e9+7.</div>')
    page = page.replace('</body>', '<p class="pst">Sample Input</p><pre class="sio">1 2\n</pre><p class="pst">Sample Output</p><pre class="sio">3\n</pre></body>')
    ad = PojAdapter()
    ad.get = lambda url, **kw: _FakeResp(page)
    p = ad.fetch_problem({"id": "4053", "title": "World of Goo", "url": "http://poj.org/problem?id=4053"})
    assert p.title == "World of Goo"
    assert "minimum spanning tree" in p.statement_markdown
    assert p.samples == [{"input": "1 2", "output": "3"}]