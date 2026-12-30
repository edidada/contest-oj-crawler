# 题库站点清单与抓取难点

> 对应代码：`oj_crawler/sites/`。已实现的站点可直接 `--site <name>` 抓取；待适配的输出在 `代码待补清单` 一节。

## 一、已实现适配器（8 个）

| 站点 | 键名 | 入口 | 题表获取 | 题面获取 | 编码 | 主要难点 | 状态 |
|---|---|---|---|---|---|---|---|
| Codeforces | `codeforces` | https://codeforces.com/problemset | 官方 API `problemset.problems` | 题面页 `div.problem-statement` | UTF-8 | LaTeX 用 `$$$...$$$` 定界，需转 `$`；非官方 API 有 Cloudflare 风控 | ✅ |
| 洛谷 Luogu | `luogu` | https://www.luogu.com.cn/problem/list | SSR 页面内嵌 `lentille-context` JSON | 同页 `data.problem.contenu` | UTF-8 | 服务端渲染数据块解析；匿名可抓，风控时用 `OJ_COOKIE_LUOGU` 兜底 | ✅ |
| AtCoder | `atcoder` | https://atcoder.jp/contests/ | kenkoooo `resources/problems.json` | `#task-statement` | UTF-8 | 公式用 `<var>` 包裹变量；样例需按 "Sample Input/Output" 标题配对 | ✅ |
| CSES Problem Set | `cses` | https://cses.fi/problemset/ | 首页 `a[href^=/problemset/task/]` | `div.content` / `div.test` | UTF-8 | 纯静态，最稳；样例在 `div.test` | ✅ |
| Kattis (open) | `kattis` | https://open.kattis.com/problems | 分页 `?page=N` | `div.problembody` | UTF-8 | 分页到无新题为止；样例在 `table.sample` | ✅ |
| POJ 北大 OJ | `poj` | http://poj.org/ | `problemlist?volume=N` 按卷 | `p.pst` 分节 + `div.ptx` | GBK | 老页面 GBK 编码；样例在 `pre.sio`（输入输出同 class，按标题配对）；站点老旧偶发超时 | ✅ |
| HDU 杭电 OJ | `hdu` | https://acm.hdu.edu.cn/ | 列表页 JS `p(color,pid,...)` 调用 | `div.panel_title` + `div.panel_content` | GBK/UTF-8 自动 | 列表不是 HTML 标签而是脚本数据，用正则解析 | ✅ |
| UOJ | `uoj` | https://uoj.ac/problems | 分页 `?page=N` | `article.uoj-article` | UTF-8 | 链接为绝对 URL；样例按 `<h4>input/output</h4><pre>` 配对；LaTeX 极多 | ✅ |

## 二、待适配（需要 Cookie / Playwright / 单独分支）

| 站点 | 计划方式 | 难点 | 需要的前置 |
|---|---|---|---|
| AcWing | Playwright | 课程题、富文本 + 视频配套，登录后可见 | 登录态 Cookie |
| 牛客网 | Playwright | 动态渲染、竞赛专区结构复杂、笔试真题需登录 | 登录态 Cookie |
| PTA 拼题A | requests + Cookie | 题目按题集组织，几乎都需要登录 | `OJ_COOKIE_PTA` |
| 蓝桥杯真题库 | PDF 解析分支 | 大量真题是 PDF（省赛/国赛），网页版只有部分 | PDF 下载 + 解析（pdfplumber/pypdf） |
| LibreOJ | API | SPA，需调 `api.loj.ac/api/problem/queryProblemSet` 与 `getProblem` | 接口字段枚举确认 |
| SPOJ | Playwright | 403 风控 + JS 挑战 | 真实浏览器 |
| CCPC 历年真题 | 归档页 | 无统一入口，需按年份逐届配置 | 单站配置 |
| NOIP / NOI 真题 | 官方归档 | 多为 PDF/附件打包 | PDF 分支 |
| 各省省选真题 | 归档页 | 来源分散、结构不统一 | 单站配置 |

## 三、通用质量校验（`oj_crawler/validate.py`）

| 级别 | 检查项 | 规则 |
|---|---|---|
| 硬错误 | 空题面 | `statement_markdown` 和 `statement_html` 都为空 |
| 硬错误 | 题面过短 | 有效文本 < 40 字符 |
| 硬错误 | 标题为空 | `title` 为空 |
| 硬错误 | 缺少 url | `url` 为空 |
| 硬错误 | 疑似乱码 | 出现 `Ã.`、`â€`、`ï¿½`、替换符 `\ufffd` |
| 硬错误 | 公式占位符残留 | 出现 `ZZMATHPLACEHOLDER<N>ZZ` |
| 警告 | 无样例 | `samples` 为空（交互题/输出题可能确实没有） |
| 警告 | `$` 数量为奇数 | 可能公式定界符残缺，也可能是代码块里的 `$` |
| 警告 | LaTeX 环境未闭合 | `\begin{env}` 与 `\end{env}` 不一致（env: equation / align / aligned / cases / matrix / pmatrix / bmatrix） |
| 警告 | 疑似 `\xNN` 转义残留 | 匹配 `\\x[0-9a-fA-F]{2}` |

## 四、已知风险与应对

1. **反爬/限流**：所有适配器统一走 `SiteAdapter.request()`，带最小间隔 + 随机抖动 + 3 次指数退避重试；遇到 429/5xx 自动退避。
2. **站点改版**：解析失败只影响单题（记入 `failed`，不中断整站）；日志会打出失败题号和原因。
3. **登录态泄露**：Cookie 只通过环境变量 / `--cookie` 传入，不进仓库（`data/`、`*.log` 已在 `.gitignore`）。
4. **版权**：抓取结果仅内部研究使用，不二次分发。
5. **合规**：默认 1.5~2 秒/请求，不要调低；大批量抓取建议分批、间隔跑。