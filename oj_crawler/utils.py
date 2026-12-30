"""通用工具：响应解码、文件名清洗、公式保护、HTML -> Markdown。"""

from __future__ import annotations

import re
from typing import List, Tuple

from bs4 import BeautifulSoup

# 常见的 LaTeX 定界：$$$...$$$（Codeforces）、$$...$$、\(...\)、\[...\]、$...$
_MATH_RE = re.compile(
    r"(\$\$\$.*?\$\$\$|\$\$.*?\$\$|\\\[.*?\\\]|\\\(.*?\\\)|(?<!\$)\$[^$\n]+?\$(?!\$))",
    re.S,
)

_PLACEHOLDER = "ZZMATHPLACEHOLDER{}ZZ"
_PLACEHOLDER_RE = re.compile(r"ZZMATHPLACEHOLDER(\d+)ZZ")

_SCRIPT_RE = re.compile(r"<(script|style)\b[^>]*>.*?</\1>", re.S | re.I)


def safe_name(problem_id: str) -> str:
    """把题号清洗成安全文件名（去掉路径分隔符等）。"""
    s = re.sub(r"[^0-9A-Za-z._+-]+", "_", str(problem_id)).strip("_")
    return s or "unknown"


def decode_html(resp) -> str:
    """按响应头 / meta 推断编码后解码，兼容 PoJ、HDU 等 GBK 老站。"""
    content = resp.content
    charset = None
    ct = resp.headers.get("Content-Type", "")
    m = re.search(r"charset=([\w-]+)", ct, re.I)
    if m:
        charset = m.group(1)
    if not charset:
        head = content[:4096]
        m = re.search(rb"charset=[\"']?([\w-]+)", head, re.I)
        if m:
            charset = m.group(1).decode("ascii", "ignore")
    candidates = [c for c in (charset, "utf-8", "gb18030") if c]
    for enc in candidates:
        try:
            return content.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return content.decode("utf-8", errors="replace")


def protect_math(html: str) -> Tuple[str, List[str]]:
    """把公式片段替换成占位符，避免 markdownify 破坏 LaTeX。"""
    store: List[str] = []

    def repl(m: re.Match) -> str:
        store.append(m.group(0))
        return _PLACEHOLDER.format(len(store) - 1)

    return _MATH_RE.sub(repl, html), store


def restore_math(text: str, store: List[str]) -> str:
    def repl(m: re.Match) -> str:
        idx = int(m.group(1))
        return store[idx] if 0 <= idx < len(store) else m.group(0)

    return _PLACEHOLDER_RE.sub(repl, text)


def normalize_latex(text: str) -> str:
    """统一各家公式定界符：Codeforces 的 $$$ 统一成 $。"""
    text = text.replace("$$$", "$")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def html_to_markdown(html: str) -> str:
    """HTML 转 Markdown，保护 LaTeX 公式不被转义。"""
    if not html:
        return ""
    html = _SCRIPT_RE.sub("", html)
    protected, store = protect_math(html)
    try:
        from markdownify import markdownify as _md

        text = _md(protected, heading_style="ATX", bullets="-")
    except Exception:
        text = BeautifulSoup(protected, "lxml").get_text("\n")
    text = restore_math(text, store)
    return normalize_latex(text)


def pdf_to_markdown(content: bytes) -> str:
    """从 PDF 字节提取题面文本（Codeforces 少数题目直接以 PDF 提供题面）。

    只做纯文本提取：去掉多余空白、合并多余空行；公式在 PDF 里本身就是排版后的字符，
    提取结果按原顺序保留。失败时抛 RuntimeError，由上层决定重试或跳过。
    """
    import io

    try:
        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover - 依赖在 pyproject 中声明
        raise RuntimeError(f"缺少 pypdf，无法解析 PDF 题面: {exc}") from exc
    try:
        reader = PdfReader(io.BytesIO(content))
        pages = [(page.extract_text() or "") for page in reader.pages]
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"PDF 题面解析失败: {exc}") from exc
    text = "\n".join(pages).replace("\r\n", "\n").replace("\r", "\n").replace("\f", "\n")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.split("\n")]
    out: List[str] = []
    for ln in lines:
        if ln or (out and out[-1]):
            out.append(ln)
    return normalize_latex("\n".join(out))


def extract_pre_pairs(node) -> List[dict]:
    """把容器内连续的 <pre> 两两配对成样例（input / output）。"""
    if node is None:
        return []
    pres = node.select("pre")
    samples = []
    for i in range(0, len(pres) - 1, 2):
        samples.append(
            {
                "input": pres[i].get_text("\n").strip("\n "),
                "output": pres[i + 1].get_text("\n").strip("\n "),
            }
        )
    return samples


def max_int_from_links(soup, pattern: str) -> int:
    """从页面链接 href 中按正则取数字，返回最大值（用于发现最后一页 / 最大卷号）。"""
    nums = []
    for a in soup.select("a[href]"):
        m = re.search(pattern, a.get("href", ""))
        if m:
            try:
                nums.append(int(m.group(1)))
            except (TypeError, ValueError):
                pass
    return max(nums) if nums else 0


def extract_sections(soup, heading_selector: str, content_classes=(), content_tags=("div", "pre")):
    """按标题节点（POJ 的 p.pst / HDU 的 div.panel_title）抽取标题后紧跟的内容节点。

    返回 [(heading_text, node), ...]，node 为 BeautifulSoup Tag。
    """
    sections = []
    for h in soup.select(heading_selector):
        heading = h.get_text(" ", strip=True)
        sib = h.find_next_sibling()
        while sib is not None:
            if getattr(sib, "name", None) in content_tags:
                cls = sib.get("class") or []
                if not content_classes or any(c in cls for c in content_classes):
                    sections.append((heading, sib))
                    break
            sib = sib.find_next_sibling()
    return sections


def extract_samples_by_label(soup, labels_in=("sample input",), labels_out=("sample output",)) -> List[dict]:
    """按标题文案（Sample Input / Sample Output）配对样例，适配 AtCoder、HDU 等页面。"""
    samples: List[dict] = []
    current: dict = {}
    for tag in soup.find_all(["h3", "h4", "p", "div", "b", "strong"]):
        try:
            txt = tag.get_text(" ", strip=True).lower()
        except Exception:
            continue
        if not txt or len(txt) > 80:
            continue
        pre = tag.find_next("pre")
        if pre is None:
            continue
        val = pre.get_text("\n").strip("\n ")
        if any(lbl in txt for lbl in labels_in):
            if current.get("input") is not None and current.get("output") is not None:
                samples.append(current)
            current = {"input": val}
        elif any(lbl in txt for lbl in labels_out) and "input" not in txt:
            current["output"] = val
            if "input" in current:
                samples.append(current)
                current = {}
    if current.get("input") is not None and current.get("output") is not None:
        samples.append(current)
    return samples