"""解析器离线单测：基于实测页面结构片段，不联网。"""

from __future__ import annotations

from bs4 import BeautifulSoup

from oj_crawler.sites.hdu import _ROW_RE
from oj_crawler.sites.luogu import _lentille
from oj_crawler.utils import extract_sections, html_to_markdown, max_int_from_links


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