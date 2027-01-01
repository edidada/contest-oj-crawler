# contest-oj-crawler

竞赛题库（OJ / 竞赛平台）题目抓取工具。把分散在各 OJ 的题面、样例、时空限制抓成统一的 JSON + Markdown，保留 LaTeX 公式，支持断点续抓和抽检校验。

## 目录结构

```
contest-oj-crawler/
├── README.md                 本文件：站点清单 + 运行方式
├── 操作记录.md               建目录/建仓过程的记录
├── docs/sites.md             站点清单详表（特点、难点、适配状态）
├── pyproject.toml            打包与依赖
├── oj_crawler/
│   ├── cli.py                命令行入口
│   ├── base.py               SiteAdapter 基类、限速请求、Problem 模型
│   ├── utils.py              GBK/UTF-8 解码、公式保护、HTML→Markdown
│   ├── storage.py            落盘：json + md + index.jsonl
│   ├── runner.py             抓取调度（限速、续抓、失败不中断）
│   ├── validate.py           抽检校验（题量、空题面、公式、乱码）
│   └── sites/                各站点适配器
│       ├── codeforces.py     官方 API + 网页题面
│       ├── luogu.py          _contentOnly JSON 接口（需 Cookie）
│       ├── atcoder.py        kenkoooo 题表 + atcoder.jp 题面
│       ├── cses.py           静态页
│       ├── kattis.py         静态页
│       ├── poj.py            静态页，GBK
│       ├── hdu.py            静态页，GBK
│       └── uoj.py            静态页，LaTeX 多
├── tests/test_core.py        离线单元测试
└── .github/workflows/ci.yml  CI：单测 + 每站实抓 2 题 + 校验 + 上传产物
```

## 题库清单与适配状态

| 站点 | 名称 | 方式 | 状态 | 备注 |
|---|---|---|---|---|
| codeforces | Codeforces | API + 网页 | ✅ 已实现 | 官方 `problemset.problems` API + 题面页 |
| luogu | 洛谷 | SSR 内嵌 JSON | ✅ 已实现 | 解析 `lentille-context` 数据块；匿名可用，Cookie 仅作兜底 |
| atcoder | AtCoder | 资源 + 网页 | ✅ 已实现 | 题表用 kenkoooo `problems.json` |
| cses | CSES Problem Set | 静态页 | ✅ 已实现 | 结构简单 |
| kattis | Kattis (open) | 静态页 | ✅ 已实现 | 题表分页（`?page=1..`，1 基）；无时间序，latest 等同默认顺序 |
| poj | POJ 北大 OJ | 静态页 | ✅ 已实现 | GBK 自动识别；单 IP 约 50 请求限流 → 工作流按「卷 × 分段」并行，覆盖 vol 1–31（题号 1000–4054）全部题目；站点只挂 PDF/空白的题跳过（计入 `unsupported`） |
| hdu | HDU 杭电 OJ | 静态页 | ⚠️ 站点 IP 白名单 | GBK 自动识别转 UTF-8。**2027-01-02 起** `acm.hdu.edu.cn` 前置 Kong 网关按来源 IP 白名单拦截：GitHub Runner / 云主机出口一律返回 `403 {"message":"Your IP address is not allowed"}`（适配器会抛 `SiteBlockedError` 并明确报错），站点放行后重跑即可 |
| uoj | UOJ | 静态页 | ✅ 已实现 | LaTeX 公式多，已做公式保护 |
| acwing | AcWing | 动态页 | ⏳ 待适配 | 富文本 + 登录态，需 Playwright |
| nowcoder | 牛客网 | 动态页 | ⏳ 待适配 | 动态渲染 + 登录，需 Playwright |
| pta | PTA 拼题A | 动态页 | ⏳ 待适配 | 需登录 Cookie（`OJ_COOKIE_PTA`） |
| lanqiao | 蓝桥杯真题 | PDF/网页 | ⏳ 待适配 | 大量 PDF 真题，单独做 PDF 分支 |
| loj | LibreOJ | SPA | ⏳ 待适配 | 走 api.loj.ac 接口 |
| spoj | SPOJ | 动态风控 | ⏳ 待适配 | 有 JS 挑战 / 403，需 Playwright |
| ccpc / noip / noi / 省选 | 专项真题 | 归档页 | 📋 待补 | 官方归档结构不统一，按站点单独适配 |

更详细的站点特点与抓取难点见 [docs/sites.md](docs/sites.md)。

## 运行方式

### 1. 安装

```bash
python -m pip install -e ".[dev]"
```

### 2. 查看站点列表

```bash
python -m oj_crawler sites
python -m oj_crawler sites --json
```

### 3. 抓取单个站点

```bash
# 抓 Codeforces 最新 5 题（--order 默认 latest：最新题/最新比赛优先）
python -m oj_crawler fetch --site codeforces --limit 5 --out data

# 站点原始顺序（从旧到新）
python -m oj_crawler fetch --site codeforces --limit 5 --order default --out data

# 抓洛谷（SSR 页面内嵌数据块，匿名可直接抓；如遇风控可传 Cookie 兜底）
python -m oj_crawler fetch --site luogu --limit 5 --out data
# 需要 Cookie 时：
# export OJ_COOKIE_LUOGU='_uid=...; __client_id=...'   （PowerShell: $env:OJ_COOKIE_LUOGU="_uid=...; __client_id=..."）
# python -m oj_crawler fetch --site luogu --limit 5 --out data --cookie "$OJ_COOKIE_LUOGU"

# 调慢/调快请求间隔（默认按站点 1.5~2 秒）
python -m oj_crawler fetch --site poj --limit 10 --delay 3 --out data

# 已抓过的题跳过；--force 强制重抓
python -m oj_crawler fetch --site poj --limit 10 --out data --force

# 切片并行（POJ 绕开单 IP 限流用）：只抓第 31 卷、跳过卷内前 34 题、再抓 34 题
# PowerShell: $env:OJ_POJ_VOLUME="31"; python -m oj_crawler fetch --site poj --skip 34 --limit 34 --out data
```

### 4. 抓取全部已实现站点

```bash
python -m oj_crawler fetch --site all --limit 2 --out data
```

`--limit` 的语义是「本次最多处理多少题」：已存在的题计入 `skipped`、不占 limit，所以多跑几次就是断点续抓。

`--order latest`（默认）对各站点的含义：

| 站点 | latest 排序依据 | 备注 |
|---|---|---|
| codeforces | contestId 倒序，同场 A→… 正序 | 最新比赛优先；极少数题面为 PDF 的题（如 2296E/I/L）直接解析 PDF 文本 |
| atcoder | 比赛开始时间（kenkoooo `start_epoch_second`）倒序 | 最新 ABC/AWC/ARC 优先 |
| luogu | 题号倒序（P18482 起的最新题优先） | 页数从最后一页往前翻 |
| cses | 题号倒序 | 新题号大 |
| hdu | 卷号倒序（最新 vol 优先） | 卷号从页面分页链接发现 |
| poj | 卷号倒序（卷内题号倒序，最新卷 31 最先） | POJ 单 IP 约 50 请求后限流：`OJ_POJ_VOLUME=<卷号>` 只抓一卷，`--skip/--limit` 卷内切片并行；默认 4 秒/请求 |
| uoj | 页码倒序（总页数自动发现） | 最新比赛/UOJ Challenge 优先 |
| kattis | 无时间字段，等同默认字母序分页 | — |

### 5. 校验与人工抽检

```bash
# 校验全部：输出硬错误 / 警告分布，并写 data/validate_report.json
python -m oj_crawler validate --out data

# 每站随机抽 3 题复制到 data/_sample/ 供人工比对
python -m oj_crawler validate --out data --sample 3

# 有硬错误就以非 0 退出（--strict）；--strict-warnings 警告也失败；--min-per-site 要求每站题量下限
# --expect-sites 要求这些站点的数据必须存在（防止某站产物没合并进来却校验通过）
python -m oj_crawler validate --out data --strict --min-per-site 300 --expect-sites codeforces,luogu,atcoder,cses,kattis,poj,hdu,uoj

# 只校验单站
python -m oj_crawler validate --out data --site luogu --sample 2

# 合并多份产物后重建索引
python -m oj_crawler reindex --out data
```

校验分两档（`oj_crawler/validate.py`）：

| 级别 | 检查项 |
|---|---|
| 硬错误（`--strict` 失败） | 空题面、题面过短(<40 字符)、题面无正文（去标题后正文<20 字：空分节 / 只有 PDF 链接）、标题为空、缺少 url、疑似乱码（`Ã.`/`â€`/`ï¿½`，以及未登记来源的 `U+FFFD`）、公式占位符残留 |
| 警告（默认报告，`--strict-warnings` 才失败） | 无样例、`$` 数量为奇数、`\begin{}`/`\end{}` 环境未闭合、疑似 `\xNN` 转义残留、源站页面自带替换字符 `U+FFFD`（POJ 老题迁移损坏，适配器在 `metadata.source_replacement_chars` 登记数量） |

抓取侧另有保护：**空题面不落盘**（按失败计），单站连续失败 8 次自动中止，避免把限流页当数据保存；源站本身没有题面正文的题（POJ 只挂 PDF 链接/分节为空）抛 `SkipProblem`，计入 `unsupported` 不算失败、不触发中止。

网关层按 IP 白名单拒绝（如 HDU 2027-01-02 起返回的 `403 {"message":"Your IP address is not allowed"}`）会被识别成 `SiteBlockedError`：不做无意义的重试，runner 记 `blocked=True` 并以非 0 退出，日志直接点明是「站点网关 IP 白名单拒绝」而不是题面解析失败；`summary` 仍会因为 `--expect-sites` 缺该站而判失败，不会悄悄把缺站当成功。

### 6. 大规模抓取（GitHub Actions）

`.github/workflows/crawl.yml` 为 `workflow_dispatch` 触发，按站点矩阵并行抓取：

```bash
gh workflow run crawl.yml --repo edidada/contest-oj-crawler -f limit=300 -f order=latest
```

每个站点一个 job（`timeout 120min`）→ 抓取 → 单站校验 → 上传产物；
POJ 另走 `crawl-poj` 矩阵：`volume ∈ [31..1]`（31 卷，题号 1000–4054 全覆盖）× `part ∈ [0,1,2]`（每段 34/34/32 题，job 内 `OJ_POJ_VOLUME=<卷> fetch --skip part*34 --limit 34`），共 93 个 job，因为 POJ 单 IP 约 50 个请求后就会返回空题面；POJ 分片上传产物时 `path` 必须写 `data/`（传 `data/poj/` 会被 upload-artifact 剥掉 `poj/` 这一层，合并后文件掉到 `data/` 根目录，validate 看不到）；
`hdu` 仍保留独立 job：站点网关目前按来源 IP 白名单拦截，失败时日志会写明 `站点网关 IP 白名单拒绝`，且 `summary` 的 `--expect-sites` 会判失败（不静默缺站）；
最后由 `summary` job 合并全部产物、重建 `index.jsonl`、做全量严格校验（`--strict --min-per-site <limit> --expect-sites codeforces,luogu,atcoder,cses,kattis,poj,hdu,uoj`，任一题有问题、题量不足或某站缺数据即失败）并上传 `data-all` 产物。

### 7. 作为库调用

```python
from pathlib import Path
from oj_crawler.runner import crawl_site
from oj_crawler.sites import get_adapter

adapter = get_adapter("codeforces", delay=2.0)
stats = crawl_site(adapter, Path("data"), limit=3)
print(stats)
```

## 输出格式

每道题落盘两份文件，另有一份总索引：

```
data/
├── index.jsonl               每题一行：site / problem_id / title / url / has_statement / samples / fetched_at
├── codeforces/
│   ├── 1A.json               全量结构化数据（题面 html + markdown、样例、标签、时空限制）
│   └── 1A.md                 人读版本：元信息 + ## 题面 + ## 样例
└── luogu/
    ├── P1000.json
    ├── P1000.md
    └── ...
```

`*.json` 字段：`site`、`problem_id`、`title`、`url`、`statement_html`、`statement_markdown`、`samples[]`、`tags[]`、`difficulty`、`time_limit`、`memory_limit`、`fetched_at`、`metadata`。

## GitHub Actions

`.github/workflows/ci.yml` 在 push 到 `main` 时执行：

1. `pytest -q` 离线单测（公式保护、落盘、校验、续抓逻辑）
2. `python -m oj_crawler sites`
3. `python -m oj_crawler fetch --site all --limit 2 --out data`（每站实抓 2 题，单站失败不拖垮整条流水线）
4. `python -m oj_crawler validate --out data --sample 1`
5. 上传 `data/` 产物（保留 7 天），并打印示例 markdown 前 60 行

另有 `crawl.yml` 做按站点并行的大规模抓取 + 全量严格校验（见上文「大规模抓取」）。

## 排查工具

站点改版或疑似被拦截时，先跑探测脚本看返回码、页面结构与关键选择器命中数：

```bash
python scripts/probe.py all          # 探测全部目标
python scripts/probe.py poj-1001     # 单站点探测
```

## 使用约束

- 请求间隔默认 1.5~2 秒并带随机抖动，请勿把 `--delay` 调到 1 秒以下。
- 遵守各站 robots 与使用条款；题目版权归原站/原作者所有，抓取结果仅用于内部学习研究。
- 站点改版后适配器失效是常态：先跑 `--limit 2` 看日志定位，再改对应 `oj_crawler/sites/*.py`。
- 需要登录的站点通过环境变量 `OJ_COOKIE_<SITE>` 或 `--cookie` 传入，不要把 Cookie 写进仓库。