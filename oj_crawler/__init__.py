"""竞赛题库（OJ）题目抓取工具。

模块划分：
- base      站点适配器基类、限速请求、Problem 数据模型
- utils     HTML 解码、公式保护、HTML 转 Markdown
- storage   落盘（json + md + index.jsonl）
- validate  抽检校验（题量、公式、编码、空题面）
- sites     各站点适配器（codeforces / luogu / atcoder / ...）
- cli       命令行入口
"""

__version__ = "0.1.0"