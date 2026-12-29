# 计划：迁移到 DeepSeek，以及一个撰写研究报告的 Deep Agent

写于 2026-12-22，Phase 0 结束时，分支 `deep-agent`
（基于：`main` 的 1df9120，标签 `fireworks-takehome-final`）。英文原文是 `docs/deep_agent_plan.md`。

## 1. 起点

- 未改动代码的离线测试集：206 通过，2 跳过，126 s
  （新的虚拟环境，`pymupdf==2.1`，与原环境一致）。
- 用来对比的基线（Fireworks，`qwen3p8-max`，每题三次运行）：dev 29/30，路由 30/30，检索 15/15，每题 6.0 s
  和 15.9k token；extra 30/33，4.6 s，14.1k token。
- 密钥，用 `scripts/check_keys.py` 检查：DeepSeek 可用（余额
  40.05 元），OpenAI embedding（向量）可用，**Fireworks 在聊天和模型列表上返回 HTTP 412
  PRECONDITION_FAILED**，与 11 月账号被停用时的错误相同。因此裁判改用 OpenAI。
- 以下事实读自各提供方当前的文档和已安装的包（不是凭记忆）：
  - DeepSeek：模型 `deepseek-flash` 和 `deepseek-v4-pro`；思考模式默认开启
    （`thinking: {"type": "enabled" | "disabled"}`，`reasoning_effort`
    为 `low | high | max`，`none` 关闭思考）；请求里带工具时，之前每一条 `reasoning_content` 都必须传回，否则 API
    返回 400；`tool_choice: "required"` 在思考模式下被拒绝；usage
    报告 `prompt_cache_hit_tokens` 和 `prompt_cache_miss_tokens`；
    `GET /user/balance`；402 表示余额用尽。
  - DeepSeek 每 1M token 的价格，非高峰 / 高峰（高峰为工作日北京时间 09:00-12:00 和
    14:00-18:00）：flash 命中缓存 0.02 / 0.04 元，未命中缓存 1 / 2 元，输出 4 / 8 元；v4-pro 为 0.15 / 0.30、4.5 / 9、13.5 / 27。
  - OpenAI：`text-embedding-3-small` 每 1M token 0.02 美元；每个输入最多 8,192
    token，每个请求最多 2,048 个输入和 300,000 token。当前最便宜的聊天模型：
    `gpt-6-luna`（输入 0.10 美元，输出 0.50 美元）。
  - `deepagents` 0.7.54（`create_deep_agent`），`langchain` 1.7.1，`langgraph`
    1.3.5，`langchain-deepseek` 1.2.1，`mlflow` 3.19.0。`write_todos` 需要主动开启
    （`TodoListMiddleware`），除非 harness（运行框架）的配置关闭它，否则会加入一个 `general-purpose` 子 agent，
    子 agent 接受 `mode: "isolated" | "fork"`，
    而 `ChatDeepSeek` 会把 `reasoning_content` 读入
    `additional_kwargs`，但不会把它传回去。

## 2. 每个阶段改什么

### Phase 1：聊天用 DeepSeek，embedding 用 OpenAI（问答逻辑不变）

| 文件 | 改动 |
|---|---|
| `app/config.py` | `DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL`、`DEEPSEEK_MODEL`、`OPENAI_API_KEY`、`OPENAI_EMBEDDING_MODEL`；`FIREWORKS_API_KEY` 改为可选；新增 `Dataset`（v1 或 v2：数据库、PDF 目录、索引目录） |
| `app/llm.py` | 一个客户端拆成两个：`ChatLLM`（DeepSeek）和 `Embedder`（OpenAI，按 token 分批，花费账本，查询向量缓存） |
| `app/budget.py` | 价格表，按缓存命中与未命中、按高峰时段拆分的每次调用成本，用量账本，OpenAI 的 3 美元硬上限，DeepSeek 余额 |
| `app/agent.py` | `fireworks_chat_fn` 变成通用的 OpenAI 兼容适配器；思考开关和强度改用 DeepSeek 的形式；默认传回 `reasoning_content`；usage 里加入缓存命中和未命中的 token；系统提示词里的数据范围来自数据集 |
| `app/tools/pdf_tool.py` | 检索从不构建或重建索引（只报告构建命令）；按 token 分批；查询没有指令前缀；可选的财年来自语料 |
| `app/eval.py`, `scripts/eval_dev.py` | 裁判改用 OpenAI（`gpt-6-luna`），第二个裁判默认关闭，裁判花费计入上限，结果写到新的文件名下 |
| `scripts/smoke_test_models.py` | `deepseek-flash` 和 `deepseek-v4-pro`：一次工具调用，带思考的两步工具循环，没有 `reasoning_content` 时的 400；一次 OpenAI embedding |
| `scripts/download_*.py` | SEC `User-Agent` 来自 `SEC_USER_AGENT` |
| `data/index/` | Fireworks 索引移到 `data/index_fireworks_qwen3/`（`git mv`）；OpenAI 索引用命令构建一次后提交 |

验收：离线测试集全绿；在 DeepSeek 上运行 dev 和 extra，每题一次运行，与 Fireworks 基线并排放在
`eval/phase1_deepseek_vs_fireworks.md`（通过率、路由、检索、延迟、token、成本）。

### Phase 2：基于现有数据的 Deep Agent v1

新包 `app/deep/`：

| 模块 | 作用 |
|---|---|
| `model.py` | 会传回 `reasoning_content` 的 `ChatDeepSeek` 子类；思考开关 |
| `evidence.py` | 带编号的证据日志，`runs/<run_id>/evidence.jsonl` |
| `tools.py` | 围绕现有 `run_sql` 和 `search_filings` 的 LangChain 工具（验证和上限相同），加上 `verify_quote`；每次调用及其结果都记为证据 `E001`、`E002`、…… |
| `quotes.py` | 与 `scripts/check_quotes.py` 共用的引文检查 |
| `prompts.py` | 主 agent 和子 agent 的提示词，报告提纲 |
| `limits.py` | 运行预算：token（6M）、墙钟时间、模型调用次数、`task` 调用次数；强制收尾，并把报告标记为不完整 |
| `usage.py` | 每个 agent 的 token、时间和成本 |
| `agent.py` | `create_deep_agent(...)`：`FilesystemBackend(root_dir=runs/<run_id>, virtual_mode=True)`，没有 shell 后端，`TodoListMiddleware`，三个子 agent |
| `report.py` | `python -m app.deep.report --companies AAPL,MSFT,GOOGL --data v1` |
| `checks.py` | 对写完的报告做确定性检查（Phase 4） |

主 agent 用 `write_todos` 做计划，用 `task` 委派，只读取返回的
摘要。子 agent：`filing_reader`（每次调用读一份年报；`search_filings`、`verify_quote`；写入 `notes/`），`financial_analyst`
（只用 `run_sql`；展示公式），`fact_checker`（`run_sql`、`verify_quote`；
重新核对草稿里的每个数字和引文）。没有 `execute` 工具，不用 LangSmith；用
`mlflow.langchain.autolog()` 把 trace 记到本地存储。
首先在思考模式下做 LangChain 路径的两步工具调用检查。

### Phase 3：更多数据，放在 `data/v2/` 下（v1 不动）

- 年报：复制原来的六份，三份 FY2023 年报（把浏览器打印出的 PDF
  与用原来的 Playwright 流程重新渲染的版本对比；保留更干净的那一套），微软和苹果的 FY2026 在 EDGAR 上确认后加入。
  Alphabet 的 FY2026 10-K 要到大约 2027 年 2 月才到期。
- 来自 SEC companyfacts 的结构化数据：利润表和资产负债表
  FY2019 到最新；新增 `cash_flows` 表（经营现金流、资本开支、折旧与摊销、回购、分红）和
  `free_cash_flow` 视图，每个标签都对照现金流量表那一页检查。
- 分部和地区收入由人工整理，年份限于语料中某份年报印出的那些年份，每个数字都带文件和页码。微软 2024 年 8 月之前的
  分部口径放进单独的表，这样两种口径永远不会出现在同一条趋势里。
- 股价（最后做，如果还有钱）：三只股票、SPY 和 QQQ 从 2019 年起的复权日收盘价；来自 8-K Item 2.02 的业绩发布日期；只做描述。
- 提示词和工具描述里的数据范围改为参数。黄金题集
  仍然只是 v1 的回归测试；v2 能回答的拒答类问题要么给出新的参考答案，要么跳过，文档会说明是哪种。

### Phase 4：评估

1. 问答 agent 在 v1 上的回归，三次运行。
2. 报告检查，先做确定性检查：每个带标记的数字都从它的证据重新计算；每条引文都逐字出现在所引用的那一页；黄金题集作为检查清单
   （`questions/report_fact_checks.json`）；新数据的事实由代码计算；最后是评分标准裁判。
3. 稳定性：同一配置运行两三次；数字必须一致。
4. 反例：数据之外的公司、范围之外的年份、
   截止日之后的股价。
5. 对照实验，每个一次运行，按这个顺序：单循环 agent 写报告；
   没有子 agent 的 deep agent；fork 模式的子 agent。

## 3. 预算

| 项目 | 估算 |
|---|---|
| 索引 v1（639 个块，约 0.8M token）和 v2（约 1.6M） | 0.05 美元 |
| OpenAI 上的裁判调用，所有轮次 | 0.10 到 0.30 美元 |
| dev + extra，一次运行（约 320k token） | 0.3 到 1.0 元，视思考模式和高峰时段而定 |
| dev + extra，三次运行，最终 | 1.5 到 3 元 |
| 一次报告运行（2M 到 3M token，多数命中缓存） | 1 到 3 元 |
| 报告：v1、v2、两次稳定性重复、三个对照实验、反例 | 10 到 20 元 |

预期总计：40 元可用额度中的 15 到 28 元，OpenAI 上不到 1 美元
（硬上限 3 美元）。每个阶段和每次报告运行之前都会读取余额；
遇到 402 或 `is_available: false` 就停止所有模型调用。高峰时段（美国东部时间 20:00 到
23:00 和 01:00 到 05:00）DeepSeek 价格翻倍，所以三次运行的评估、稳定性重复和对照实验在工作顺序允许的情况下，
都安排在高峰之后。

## 4. 一开始就知道的风险

- 思考模式：没有 `reasoning_content` 时的 400，`required` 被拒绝，
  以及推理 token 计入 `max_tokens`。每一项都要有测试。
- `deepagents` 处于 0.7.x，变化很快；fork 模式被标为实验性。
  版本已固定。
- 更便宜的裁判可能比 Fireworks 的裁判更宽松或更严格；
  健全性检查（参考答案通过，改坏的参考答案未通过）决定它能不能用，
  对比表会说明裁判换了。
- 浏览器打印的 PDF 可能会破坏页眉去除和章节检测。
- 报告很长；数字和引文检查必须是机械的，因为
  裁判模型发现不了一个错的数字。
