"""站点适配器基类、限速 HTTP 会话与 Problem 数据模型。"""

from __future__ import annotations

import os
import random
import time
from dataclasses import asdict, dataclass, field
from typing import Iterator, Optional

import requests

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
}


class SkipProblem(Exception):
    """题目在源站没有可用题面（如仅挂 PDF 链接、分节为空），跳过且不计为抓取失败。"""


class SiteBlockedError(RuntimeError):
    """站点网关按来源 IP 拒绝访问（如 Kong ip-restriction 返回 403 {"message":"Your IP address is not allowed"}）。

    这类拒绝发生在网关层，跟 UA / Cookie / 重试无关：换 UA、加 Referer、重试都不会通过，
    需要站点侧放行当前出口 IP，或改用被站点允许的网络出口。
    """


@dataclass
class Problem:
    """统一的题目数据结构。"""

    site: str
    problem_id: str
    title: str = ""
    url: str = ""
    statement_html: str = ""
    statement_markdown: str = ""
    samples: list = field(default_factory=list)
    tags: list = field(default_factory=list)
    difficulty: str = ""
    time_limit: str = ""
    memory_limit: str = ""
    fetched_at: str = ""
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


class SiteAdapter:
    """站点适配器基类：子类给出 list_problems / fetch_problem 即可。"""

    name: str = ""
    display_name: str = ""
    homepage: str = ""
    needs_cookie: bool = False
    needs_playwright: bool = False
    delay: float = 1.5
    max_retries: int = 3
    headers: dict = {}

    def __init__(
        self,
        cookie: Optional[str] = None,
        delay: Optional[float] = None,
        timeout: int = 30,
        order: str = "latest",
    ):
        self.session = requests.Session()
        self.session.headers.update(DEFAULT_HEADERS)
        if self.headers:
            self.session.headers.update(self.headers)
        cookie = cookie or os.environ.get(f"OJ_COOKIE_{self.name.upper()}", "")
        if cookie:
            self.session.headers["Cookie"] = cookie
        self.cookie = cookie
        self.delay = self.delay if delay is None else max(float(delay), 0.2)
        self.timeout = timeout
        self.order = order if order in ("latest", "default") else "latest"
        self._last_request = 0.0

    # ------------------------------------------------------------------ http
    def _throttle(self) -> None:
        wait = self.delay - (time.monotonic() - self._last_request)
        if wait > 0:
            time.sleep(wait + random.uniform(0, 0.3))

    def request(self, method: str, url: str, **kwargs) -> requests.Response:
        last_exc: Optional[Exception] = None
        for attempt in range(self.max_retries + 1):
            self._throttle()
            try:
                resp = self.session.request(method, url, timeout=self.timeout, **kwargs)
                self._last_request = time.monotonic()
                if resp.status_code == 403:
                    body = (resp.text or "")[:300].strip()
                    if "ip address is not allowed" in body.lower():
                        raise SiteBlockedError(
                            f"站点网关按来源 IP 拒绝访问（HTTP 403: {body}）: {url}；"
                            "当前出口 IP 不在站点白名单内，重试/更换 UA 均无效，"
                            "需等待站点放行或改用被站点允许的网络出口"
                        )
                if resp.status_code in (408, 425, 429, 500, 502, 503, 504):
                    raise requests.HTTPError(f"HTTP {resp.status_code} for {url}")
                resp.raise_for_status()
                return resp
            except SiteBlockedError:
                raise
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                self._last_request = time.monotonic()
                if attempt < self.max_retries:
                    time.sleep(2 * (attempt + 1) + random.uniform(0, 1))
        assert last_exc is not None
        raise last_exc

    def get(self, url: str, **kwargs) -> requests.Response:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs) -> requests.Response:
        return self.request("POST", url, **kwargs)

    # ------------------------------------------------------------- interface
    def list_problems(self, limit: Optional[int] = None) -> Iterator[dict]:
        """返回题目引用列表。每项至少含 id、title、url。limit 为提示值，由调用方截断。"""
        raise NotImplementedError

    def fetch_problem(self, ref: dict) -> Problem:
        """抓取单题。"""
        raise NotImplementedError