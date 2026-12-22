# Deep Agent 详解

`create_deep_agent` 在一个调用工具的循环之上加了什么，用本项目来演示：
一份关于苹果、微软和 Alphabet 的研究报告，由一个主 agent 和三类子 agent
写成。下文每个数字都来自仓库里存有的一次运行。面试中会被问到的要点标为
**面试点（Interview）：**。
英文原文是 `docs/deep_agent_walkthrough.md`。

东西在哪里：

| 内容 | 位置 |
|---|---|
| 要读的报告 | `runs/final-v2-prices-b/report.md`（中文版：`docs/zh/report_final-v2-prices-b.md`） |
| agent 是怎样组装的 | `app/deep/agent.py`（约 150 行） |
| 提示词，按本次范围内的数据生成 | `app/deep/prompts.py` |
| 预算、计量、截断恢复 | `app/deep/limits.py` |
| 证据日志和数据工具 | `app/deep/evidence.py`、`app/deep/tools.py` |
| agent 可以调用的检查 | `app/deep/checks.py`、`app/deep/review.py` |
| agent 永远看不到的评估 | `app/deep/truth.py`、`app/deep/facts.py`、`app/deep/rubric.py` |
| 所有运行汇总在一张表里 | `eval/deep_agent_runs_r2_q2.md`、`eval/deep_agent_cost_and_depth.md` |
| 任意一次运行的经过 | `python scripts/describe_run.py runs/<run_id>` |
| 决策和出过的问题 | `docs/decisions.md`（D24 到 D46）、`docs/deep_agent_debug_log.md` |

目录：1. 我们起步时的循环；2. `create_deep_agent` 组装了什么；3. 四样新增的东西
（规划、文件系统、子 agent、上下文隔离）；4. 本项目在此之上加了什么；5. 一次真实运行；6. MLflow
里的 trace；7. 评估；8. 对照实验；9. 出过的问题；10. 面试题；11. 局限。

---

## 1. 起点：一个循环

take-home（笔试项目）里的 agent（`app/agent.py`）是配得上这个名字的最小形态。
一段对话，两个只读工具（`run_sql`、`search_filings`），外加一个循环：

```
messages = [system, user]
repeat at most 8 times:
    reply = model(messages, tools)
    if reply has no tool call: return reply          # the answer
    run each tool call, append the results to messages
force one last reply with tools switched off        # decision D8
```

模型看过的一切都留在 `messages` 里，每次模型调用都把它们全部重新发送一遍。
回答一个问题时这没有问题：在 dev 集上，agent 每题需要两到四次模型调用、
约 15,000 个 token、4 秒，在 `deepseek-flash` 上 30 次运行通过 25 次
（`eval/dev_phase4_summary.md`）。

写报告时就不行了。第 5 节那份报告依据的是 40 个 SQL 结果和 131 次检索，
每次检索 3,600 到 7,200 个 token（摘录共 640,000 个 token，用 OpenAI 的
`cl100k` tokenizer 计数）。在一段对话里，这些内容每次调用都要重发一遍，
而且最后一次回复必须装下 46,000 个字符的报告。

**面试点（Interview）：什么是 agent？** 一个在循环中借助工具选择下一步行动、
直到它自己判断完成为止的模型。harness（运行框架）是模型之外的一切：循环、
工具、上下文里放什么、什么时候必须停。"Deep agent" 指的是多了四个部分的
harness：一份计划、一个文件系统、子 agent，以及一份很长、很详细的系统提示词。

---

## 2. `create_deep_agent` 组装了什么

`create_deep_agent`（`deepagents` 包，这里是 0.7.54 版）返回一个编译好的
LangGraph 图。它就是 LangChain 的 `create_agent`（一个模型节点和一个工具节点
构成的循环）再加上一叠**中间件**。中间件可以添加工具、添加状态，并包裹每一次
模型调用和每一次工具调用。四样新增的东西全靠这一个机制承载。

从已安装的源码（`deepagents/graph.py`）读出来，主 agent 的默认中间件栈是：

| 中间件 | 它添加了什么 | 在本项目中 |
|---|---|---|
| `FilesystemMiddleware` | 工具 `ls`、`read_file`、`write_file`、`edit_file`、`delete`、`glob`、`grep`，以及沙箱后端上的 `execute` | 换成了我们自己的实例，只保留其中三个（见下文） |
| `SubAgentMiddleware` | `task` 工具，每个子 agent 定义编译成一个 agent | 三个定义；内置的 `general-purpose` 子 agent 已关闭 |
| summarization（摘要压缩） | 在达到模型输入窗口的 85% 时压缩旧消息，并把它们转存到文件 | 从未触发：窗口是 1,048,576 个 token，所有运行中最大的一次请求是 97,263 |
| `PatchToolCallsMiddleware` | 修复历史中某个工具调用没有回复的情况 | 保留 |
| 提示词缓存、记忆、技能、人工介入 | 为 Anthropic、Bedrock、Fireworks 和 OpenAI 模型加缓存标记；`AGENTS.md` 记忆；技能文件夹；审批中断 | 未使用（DeepSeek 会自行缓存重复的前缀；不用记忆、不用技能、不用中断） |
| `TodoListMiddleware` | `write_todos` 工具 | **不在** 0.7 的默认栈里；由我们添加 |

本项目的全部组装就是每种模式一次调用。默认模式下是这样（从 `app/deep/agent.py`
缩短）：

```python
create_deep_agent(
    model=lead_chat,                                   # DeepSeekChat, thinking on
    tools=[check_report, revise_report],               # the lead has no data tools
    system_prompt=prompts.lead_prompt(scope),
    middleware=[TodoListMiddleware(),
                FilesystemMiddleware(backend=backend, tools=["ls", "read_file", "write_file"]),
                DraftCheckMiddleware(checker.lint),    # ours: checks after every write of the draft
                RunMiddleware(run)],                   # ours: budgets, metering, cut-off recovery
    subagents=[analyst_spec, reader_spec, checker_spec],
    permissions=LEAD_PERMISSIONS,                      # write only /report.md and /notes/**
    backend=FilesystemBackend(root_dir=run_dir, virtual_mode=True),
    name="lead")
```

子 agent 是一个字典（`SubAgent`）：`name`、`description`（主 agent 选择时读的
就是它）、`system_prompt`、`tools`、`model`、`middleware`、`permissions`，
以及可选的 `mode`。

```mermaid
flowchart TD
    U[request: companies, dataset] --> L
    subgraph run["runs/&lt;run_id&gt;/  (the only place the agents can write)"]
        L["lead<br/>write_todos, task, ls/read_file/write_file,<br/>check_report, revise_report<br/>no data tools"]
        A["financial_analyst x5<br/>run_sql"]
        R["filing_reader x11<br/>search_filings, verify_quote<br/>one filing per call"]
        C["fact_checker x1<br/>check_report, get_evidence,<br/>run_sql, verify_quote"]
        N[("notes/*.md")]
        D[("report.md")]
        E[("evidence.jsonl<br/>written by the tool wrapper only")]
    end
    L -- "task(description)" --> A & R
    A & R -- "summary (2,000 to 8,000 chars)" --> L
    A & R --> N
    L --> D
    L -- "task: Check /report.md" --> C
    C -- "list of problems" --> L
    A & R & C -. every data call gets an id .-> E
    D -. checked after every write .-> L
```

**面试点（Interview）：LangChain 1.x 里的中间件是什么？** 一个在 agent 循环
周围挂钩子的类：`before_agent`、`before_model`、`wrap_model_call`、
`wrap_tool_call`、`after_model`，外加可选的工具和状态字段。`create_agent`
按顺序把它们组合起来。它取代了以往的做法：每要一种变体，就继承一次 agent
或写一张自定义的图。本项目里，预算、检索窗口、草稿检查和截断恢复是四个小的
中间件类，没有一个需要改动图。

---

## 3. 四样新增的东西

### 3.1 规划：`write_todos`

**它是什么。** 一个工具，把一组 `{content, status}` 条目存进 agent 的状态并
返回它。没有任何东西去执行这个列表。它是模型写给自己的草稿纸，harness 和读者
也能看到。

**在这里。** 主 agent 的提示词给出一套固定流程（收集、撰写、修正、事实核查、
收尾），并要求每一步对应一个 todo 条目。在第 5 节的真实运行中，主 agent 写了
六个条目，更新了两次。

**它换来了什么。** 可见性：`todos.json` 显示一次运行停下时进行到了哪一步。
至于是否更守流程，就难以归功于它了，因为同样的流程也写在提示词里。

**它花了什么。** 一次模型调用。一轮如果只更新列表，就是把整个上下文白白重发
一遍（DL-16：在第一次三家公司的运行中，主 agent 的 22 次调用里有四次是这样）。
现在提示词写明：在调用其他工具的同一轮里更新列表。大多数运行中仍剩下一轮这样的
调用：最后一次更新，就在收尾说明之前。

**面试点（Interview）：todo 列表会让 agent 去做规划吗？** 不会。规划是模型自己
做的；列表让计划变得明确、跨轮持久、可以检查。任务越长，它的价值越大；如果
流程已经由提示词固定（本项目正是如此），它的价值就下降。

### 3.2 文件系统

**它是什么。** 建立在可插拔**后端**之上的文件工具。默认后端把文件放在图的状态
里（虚拟的，线程结束就消失）。`FilesystemBackend` 把它们映射到磁盘上的一个目录；
其他后端把它们映射到某个存储或沙箱。文件有两个用途：agent 可以把大块材料放在
上下文之外的地方，agent 之间也可以交接工作而不必经过消息传递。

**在这里。**

- `FilesystemBackend(root_dir=runs/<run_id>, virtual_mode=True)`：agent 看到的
  是 `/report.md` 和 `/notes/...`；路径不能离开运行目录。
- 提供的工具：`ls`、`read_file`、`write_file`（分析师和阅读员没有 `ls`）。
  不向任何 agent 提供：`execute`（没有 shell）、`delete`、`glob`、`grep`、
  `edit_file`（见下文）。
- 权限按第一条匹配生效：拒绝读取 `/evidence.jsonl`；允许写入 `/report.md` 和
  `/notes/**`（主 agent）或 `/notes/**`（子 agent），其他位置一律拒绝写入。证据
  日志和用量文件由 harness 写入，agent 碰不到。
- 每个子 agent 把完整结果写进 `notes/`，只返回一段简短摘要。主 agent 用
  `write_file` 一次写出报告。

**出过的问题。** deepagents 拒绝对同一文件并行调用 `edit_file`，所以八处修改
花了八次模型调用（DL-15）。现在主 agent 有一个我们自己的工具
`revise_report(edits)`，一次调用应用全部修改并返回检查结果。第一次试跑中的事实
核查员通过 `read_file` 一片一片地读证据日志：67 次调用、3.2 百万 token
（DL-11）；因此有了那条拒绝规则和一个紧凑的 `get_evidence(ids)` 工具。

**面试点（Interview）：为什么要给 agent 一个文件系统？** 上下文卸载和交接。一个
agent 之后可能还要用的 8,000 token 工具结果，如果留在对话里，之后每次调用都要
花 8,000 个 token；如果放在文件里、只留一行指向它的说明，就不花什么。
**面试点（Interview）：怎样让它安全？** 限定根目录，只提供需要的操作，按路径
拒绝，并把证明发生过什么的文件（证据、用量）放在 agent 的写权限之外。

### 3.3 子 agent：`task` 工具

**它是什么。** `task(description, subagent_type)` 运行另一个 agent 直到完成，
把它的最后一条消息作为工具结果返回。主 agent 只看到这条消息。同一轮里的多个
`task` 调用并行运行。

**在这里。** 三个声明式的子 agent，每个只拿到它必需的最少东西（D27）：

| 子 agent | 工具 | 一次调用做什么 | 模型调用上限 |
|---|---|---|---|
| `financial_analyst` | `run_sql` | 一家公司的固定表格，或对比，或股价表格 | 18 |
| `filing_reader` | `search_filings`、`verify_quote` | 一份 10-K 年报：战略、AI、投资、风险、分部驱动因素，每一项都附一段经过核验的引文 | 12 |
| `fact_checker` | `check_report`、`get_evidence`、`run_sql`、`verify_quote` | 写好的草稿：确定性检查看不到的东西 | 22 |

主 agent **没有数据工具**。它无法用自己的 SQL 来作答；它必须委派，并且必须根据
返回的内容来写。

**这个库做的、你应该知道的事。**

- 除非 harness 配置把它禁用，它会添加一个拥有主 agent 全部工具的
  `general-purpose` 子 agent。有了它，主 agent 可以绕开各个专职子 agent
  （DL-10）。这里把它关掉了。
- 任务描述由主 agent 来写。如果提示词允许，它会改写任务，结果就以另一种形式返回
  （DL-20：一张通过了所有检查、却不是规定那张的对比表）。现在任务措辞在主 agent
  的提示词里固定下来（"Company task: Apple (AAPL)."（即：公司任务：苹果（AAPL）。）），
  而版式写在子 agent 的提示词里。
- 子 agent 的回复是自由文本。有一个阅读员把引用缩写成了 "(p. 3)"（DL-17）。
  主 agent 需要的格式写在阅读员的提示词里，漏掉的由检查来捕获。

**面试点（Interview）：什么时候用子 agent 而不是工具？** 当这项工作需要自己的
循环（多次模型调用，中间结果调用方并不需要）；当它可以和其他工作并行；或者当它
需要不同的提示词和更小的工具集。子 agent 就是一个由 agent 来实现的工具。

### 3.4 上下文隔离

**它是什么。** 在默认的 `isolated` 模式下，子 agent 从它自己的系统提示词和任务
描述开始。它看不到主 agent 的对话，主 agent 除了它的回复之外，也看不到子 agent
的对话。

**数字，来自第 5 节的运行。** 十一个阅读员在 67 次模型调用中用了 1,484,933 个
token。从它们那里进入主 agent 上下文的，是十一段摘要，总共 49,777 个字符，约
12,000 个 token。主 agent 的七次模型调用平均每次 47,600 个提示词 token。

**agent 之间的隔离只解决了一半。在子 agent 内部，同样的问题又回来了。** 一个
阅读员如果把十二个检索结果留在对话里，每次调用都要发送约 60,000 个 token 的
摘录。第一次试跑读一份年报用了 864,000 个 token（DL-11）。
`SearchWindowMiddleware`（`app/deep/context.py`）只在检索之后紧接着的那次调用中
把这次检索的摘录给模型看一次，之后的每次请求都把它们替换为一个占位符（编号、
查询、页码）。阅读员的提示词说明了这一点，并要求它在同一轮里核验想保留的内容。
现在一个阅读员每份年报用 108,000 到 201,000 个 token。

**它省下了什么，实测。** 在没有这个窗口的情况下重放第 5 节那次运行的对话记录：
阅读员会多发送 1.9 百万 token，整次运行会是约 4.5 百万 token，而不是 2.6 百万。
换成钱，按 DeepSeek 命中缓存的输入价格，这 1.9 百万 token 是 0.04 元，而窗口本身
因占位符未命中缓存要花 0.02 元。所以在这里它省的是 token（运行预算计的就是
token）和上下文长度（模型要读的就是上下文），几乎不省钱。如果换成对重发的输入
收全价的服务商，同样这些 token 要 1.90 元，几乎又是一次运行的价钱（D29 在第一次
试跑时得出了同样的结论）。本文中工具结果的大小用 `cl100k` 计数；DeepSeek 自己
对同一文本的计数相差不到 3%（用 trace 中阅读员前两次调用的提示词大小核对过）。

**`fork`：另一种模式。** 用 `mode: "fork"`（在 0.7.54 中标为实验性）时，子 agent
接着主 agent 的对话往下走：系统提示词与主 agent 相同（因此服务商的提示词缓存能
复用），带上主 agent 直到这次 `task` 调用为止的消息，然后是一条消息，里面有一段
开场白（"you are the subagent that was just invoked"（即：你就是刚被调用的那个子
agent）），子 agent 自己的指令，以及任务。这是从源码读出来、并离线测试过的
（`tests/test_deep_agent.py::test_fork_mode_hands_a_subagent_the_leads_conversation_and_puts_its_own_instructions_in_the_task`）。
实测差异见第 8 节。

**面试点（Interview）：上下文隔离换来了什么？** 三样东西，而且彼此独立：
（1）容量，当材料比窗口还大时；（2）成本和注意力，因为主 agent 之后的调用不再
携带子 agent 读过的东西；（3）并行，因为隔离的上下文互不依赖。
**面试点（Interview）：它的代价是什么？** 子 agent 只知道任务描述里写的东西，
所以描述含糊，结果也含糊；主 agent 只知道摘要，所以摘要丢掉的东西就没了，除非
它在某个文件里。

---

## 4. 本项目在库之上加了什么

这些都不在 `deepagents` 里。正是这部分让输出变得可检查。

- **证据日志（`app/deep/evidence.py`，D26）。** `run_sql`、`search_filings` 和
  `verify_quote` 外面的包装层把每次调用连同完整结果写进 `evidence.jsonl`，并在
  回复开头加一个编号：`[E012] {...}`。报告在每个数字和每段引文之后引用这个编号。
  数字在 SQL 里就已取整，所以报告里的数字是某个查询结果中的值，而不是模型做的
  算术。
- **循环内的确定性检查（`app/deep/checks.py`，D30）。** 每次写入 `/report.md`
  之后，回复里都带上检查结果：每个数字都出现在它引用的证据里，每段引文都逐字
  出现在它引用的页面上，标题和表格版式都是规定的那些。版式检查只指出缺了哪张表、
  哪一行或哪一列，从不给出数值（D36），所以 agent 无法从检查器那里抄答案。
- **带强制收尾的预算（`app/deep/limits.py`，D28）。** 所有 agent 共用一个
  `RunMiddleware`：6,000,000 个 token、45 分钟、40 次 `task` 调用，以及每个 agent
  的模型调用上限。达到某个上限时，agent 会再得到一次关掉工具的调用，用已有的
  材料来写；报告随后被标为 INCOMPLETE。最终配置的运行中没有一次达到上限。
- **截断恢复（D39）。** DeepSeek 把推理 token 计入 `max_tokens`。有一个主 agent
  在推理里起草报告，结果在 `write_file` 调用中途被截断；这个工具调用无法解析，
  而不含工具调用的回复会结束 agent 循环，于是这次运行花了 3.57 元后"正常"结束，
  却没有报告（DL-21）。现在当回复以 `finish_reason: length` 结束时，中间件会再问
  一次，而且在 `report.md` 存在之前主 agent 不能结束。
- **接着跑一次运行。** `--continue-from runs/<run_id>` 让主 agent 从另一次运行
  保存下来的状态开始。上面那次被截断的运行就是这样花 0.72 元跑完的，而没有从头
  重来。
- **带工具的思考模式（`app/deep/model.py`，D24）。** 在工具对话中，如果之前的某条
  assistant 消息回传时没有带上它的 `reasoning_content`，DeepSeek 会返回 HTTP 400。
  `langchain_deepseek.ChatDeepSeek` 会保存这个字段却不回传，所以 `DeepSeekChat`
  在每次请求时把它补回去。
- **Tracing（D31）。** `mlflow.langchain.autolog()` 写入本地 SQLite 存储。在导入
  LangChain 之前，用环境变量关掉了 LangSmith。

**面试点（Interview）：怎样让 agent 停下来？** 分层，每一层都不依赖模型：图上的
递归上限、每个 agent 的模型调用上限、token 预算、墙钟时间、委派次数上限。到达
其中之一时，不要抛异常：给 agent 最后一次不带工具的调用，拿走它已有的东西，并
标为未完成。**面试点（Interview）：这和 durable execution（持久化执行）有什么
区别？** 从保存的状态接着跑并不是崩溃恢复。LangGraph 的 checkpointer 在每一步
之后保存状态，所以进程死掉后可以从最后一步恢复；本项目只在一次运行结束时保存
状态（D39 写明了这一点）。

---

## 5. 一次真实运行

`runs/final-v2-prices-b`，2026 年 12 月 22 日：在扩展数据上分析苹果、微软和
Alphabet（财报 FY2019 到 FY2026，十一份 10-K 年报，股价截至 2026 年 12 月 21 日）。
2,579,810 个 token，103 次模型调用，3.9 分钟，2.03 元。下面的表格来自
`python scripts/describe_run.py runs/final-v2-prices-b` 的输出（工具一列没有算上
每个子 agent 用来保存笔记的那一次 `write_file`）。

### 5.1 计划

主 agent 的第一次回复写下了列表，并在同一轮里开始干活：

1. Launch all financial_analyst and filing_reader tasks（启动所有 financial_analyst 和 filing_reader 任务）
2. Collect subagent replies and read notes where needed（收集子 agent 的回复，需要时读笔记）
3. Write the full draft to /report.md（把完整草稿写入 /report.md）
4. Fix check_report problems with revise_report until CLEAN（用 revise_report 修正 check_report 指出的问题，直到 CLEAN）
5. Run fact_checker and fix its problems（运行 fact_checker 并修正它指出的问题）
6. Mark todos complete and give closing note（把 todo 标为完成，并给出收尾说明）

它更新了这个列表两次：一次是在启动事实核查员的那一轮，另一次是在收尾说明之前
单独更新。

### 5.2 主 agent 的七轮

| 轮 | 工具调用 | 推理（字符） | 返回到它上下文中的内容（字符） |
|---|---|---|---|
| 1 | `task` x16、`write_todos` | 206 | 77,067 |
| 2 | `write_file`（/report.md，46 KB） | 34,699 | 1,098 |
| 3 | `revise_report` | 1,489 | 264 |
| 4 | `task`（事实核查员）、`write_todos` | 157 | 2,873 |
| 5 | `revise_report` | 0 | 264 |
| 6 | `write_todos` | 0 | 533 |
| 7 | 无：收尾说明 | 0 | 0 |

主 agent 共七次模型调用。第 1 轮把所有不依赖其他工作的事一次性分发出去。第 2 轮
是唯一昂贵的一轮：主 agent 读 77,000 个字符的摘要，并在一次调用里写出整份报告。

### 5.3 十七次子 agent 调用

| 子 agent | 任务（主 agent 写的原文） | 开始 | 耗时 | 模型调用 | Token | 缓存命中 | 元 | 工具 | 返回（字符） |
|---|---|---|---|---|---|---|---|---|---|
| filing_reader | Read the AAPL FY2023 10-K. | +0 s | 37 s | 6 | 123,518 | 38% | 0.117 | verify_quote x26, search_filings x12 | 4,498 |
| filing_reader | Read the AAPL FY2024 10-K. | +0 s | 52 s | 7 | 156,296 | 48% | 0.138 | verify_quote x35, search_filings x12 | 3,811 |
| filing_reader | Read the AAPL FY2025 10-K. | +0 s | 36 s | 6 | 124,293 | 40% | 0.114 | verify_quote x36, search_filings x11 | 3,671 |
| filing_reader | Read the AAPL FY2026 10-K. | +0 s | 37 s | 6 | 127,072 | 37% | 0.123 | verify_quote x26, search_filings x12 | 5,053 |
| filing_reader | Read the GOOGL FY2023 10-K. | +0 s | 47 s | 6 | 136,768 | 39% | 0.139 | verify_quote x40, search_filings x12 | 3,939 |
| filing_reader | Read the MSFT FY2023 10-K. | +0 s | 51 s | 6 | 145,098 | 40% | 0.145 | verify_quote x39, search_filings x12 | 5,158 |
| filing_reader | Read the MSFT FY2024 10-K. | +0 s | 33 s | 6 | 120,836 | 36% | 0.112 | verify_quote x25, search_filings x12 | 4,843 |
| filing_reader | Read the MSFT FY2025 10-K. | +0 s | 46 s | 6 | 144,920 | 40% | 0.140 | verify_quote x35, search_filings x12 | 5,407 |
| filing_reader | Read the MSFT FY2026 10-K. | +0 s | 49 s | 6 | 145,059 | 40% | 0.142 | verify_quote x38, search_filings x12 | 4,832 |
| financial_analyst | Company task: Alphabet (GOOGL). | +0 s | 52 s | 4 | 86,363 | 91% | 0.087 | run_sql x10 | 8,040 |
| financial_analyst | Company task: Apple (AAPL). | +0 s | 54 s | 6 | 116,981 | 93% | 0.084 | run_sql x6 | 5,971 |
| financial_analyst | Company task: Microsoft (MSFT). | +0 s | 32 s | 4 | 68,626 | 91% | 0.056 | run_sql x11 | 7,255 |
| financial_analyst | Comparison task: all companies. | +0 s | 23 s | 3 | 48,949 | 92% | 0.038 | run_sql x2 | 3,139 |
| financial_analyst | Market task: share prices and earnings releases. | +0 s | 14 s | 4 | 47,459 | 94% | 0.021 | run_sql x6 | 2,360 |
| filing_reader | Read the GOOGL FY2024 10-K. | +14 s | 37 s | 6 | 133,865 | 38% | 0.127 | verify_quote x40, search_filings x12 | 4,612 |
| filing_reader | Read the GOOGL FY2025 10-K. | +23 s | 37 s | 6 | 127,208 | 37% | 0.121 | verify_quote x34, search_filings x12 | 3,953 |
| fact_checker | Check /report.md. | +131 s | 97 s | 8 | 364,070 | 88% | 0.159 | run_sql x5, get_evidence x4, check_report, read_file, ls | 2,340 |

这张表里要看的东西：

- **并行。** 第 1 轮的十六次调用加起来是 636 秒的工作量，而从第一次调用开始算起，
  60 秒后全部完成。有两个阅读员晚了 14 秒和 23 秒才开始，恰好是两次最短的调用
  结束的时刻：14 次调用同时运行，两次在等。这与 Python 默认的线程池相符
  （`cpu_count + 4` 个 worker，这里是 10 核），LangGraph 就在这个线程池上运行
  同一轮里的工具调用。整次运行中，784 秒的模型时间装进了 236 秒的墙钟时间。
- **压缩。** 一个阅读员消耗约 135,000 个 token，返回 3,700 到 5,400 个字符。
  完整结果在 `notes/` 里（每份年报 8 到 12 KB），谁想看都可以看。
- **缓存命中率因角色而异。** 分析师的调用有 91% 到 94% 是缓存命中：提示词长而
  固定，结果小。阅读员是 36% 到 48%：阅读员发送的大部分内容是它第一次看到的摘录，
  而检索窗口已经去掉了那些本来会成为缓存命中的旧摘录。在这里，缓存命中占比低不是
  毛病；它是重发的文本被去掉之后剩下的样子。
- **钱花在了哪里。** 阅读员 1.42 元，占 2.03 元的 70%；分析师 0.29；主 agent
  0.17；事实核查员 0.16。按 token 类型：输出 1.09 元（其中推理 0.49），首次看到
  的输入 0.91，命中缓存的输入 0.03。

### 5.4 写出的文件

`notes/financials_AAPL.md`、`financials_MSFT.md`、`financials_GOOGL.md`、
`financials_comparison.md`、`market.md`（分析师）；十一个
`notes/filing_<TICKER>_FY<year>.md`（阅读员）；`notes/fact_check.md`（事实
核查员）；`report.md`（主 agent，46,301 字节，29 张表）。由 harness 写入的：
`evidence.jsonl`（545 条记录）、`usage.json`、`todos.json`、`run.json`、
`checks.json`、`transcripts/`。

### 5.5 草稿、检查、事实核查员

| 时间 | 调用方 | 触发 | 结果 | 有证据支持的数字 | 逐字出现在页面上的引文 |
|---|---|---|---|---|---|
| 136 s | 主 agent | write_file | 4 PROBLEMS | 1129/1133 | 64/64 |
| 140 s | 主 agent | revise_report | CLEAN | 1132/1132 | 64/64 |
| 143 s | fact_checker | check_report | CLEAN | 1132/1132 | 64/64 |
| 241 s | 主 agent | revise_report | CLEAN | 1132/1132 | 64/64 |

第一版草稿有四个问题：一句话里有三个数字没有证据编号（"Dividends paid are 0.0
through FY2023, then 7.4 in FY2024 and 10.0 in FY2025."），以及一个公式里的系数
"100 x" 被当成了数字（这是检查器的误报，后来修好了，DL-31）。一次 `revise_report`
调用就把它们全部清掉了。

接着，事实核查员在它自己的上下文里，去找检查看不到的东西。它对照证据确认了摘要、
对比和股价部分，并列出两个问题，两者都是关于年报**没有**说什么的断言：

> AAPL "Management on AI" bullet 1: the clause "without naming artificial
> intelligence as a product line" is a claim about what the FY2023 filing
> does not say and is not backed by the adjacent quotation (E366 only gives
> the Item 1 business description) [...] — PROBLEM.
>
> （即：AAPL 的 "Management on AI" 第 1 条：其中 "没有把人工智能列为一条产品线" 这一分句，是关于 FY2023 年报没有说什么的断言，旁边的引文并不支持它（该证据只给出了 Item 1 的业务描述）[...] —— 有问题。）

确定性检查发现不了这种问题：这句话旁边的引文是逐字的，页码也对。主 agent 在第 5
轮删掉了这两处断言。

### 5.6 结果是拿什么衡量的

1,132 个数字中有 1,132 个出现在它引用的 SQL 结果里；64 段引文中有 64 段逐字出现在
它引用的页面上；**931 个表格单元格中有 931 个等于用单独的代码从数据库重新计算的
值**；黄金题集中适用的 20 个事实里 20 个一致；评分标准裁判在 7 条标准上 7 条都给了
通过。同一配置的第二次运行（`final-v2-prices-a`）得到的 931 个单元格完全相同，
一位数字都不差（`eval/stability_v2.md`）。

---

## 6. MLflow 里的 trace

在项目根目录下执行（存储 `mlflow.db` 在本地，没有提交）：

```bash
.venv/bin/mlflow ui --backend-store-uri sqlite:///mlflow.db
```

打开 http://127.0.0.1:5000，然后依次点 Experiments、`deep_agent_reports`、Traces。
每次报告运行是一条 trace，以它的运行 id 命名；`run.json` 里存着 trace id。根 span
是主 agent 的图。它下面：每次模型调用一个 span（`DeepSeekChat`），每次工具调用
一个；一个 `task` span 包含整个子 agent 的图，以及其中自己的模型 span 和工具 span，
所以第 1 轮的十六次并行调用显示为十六棵在时间上重叠的兄弟子树。这次运行的 trace
有 1,434 个 span。

trace 适合用来做什么：查看任意一次模型调用的确切消息、看时间线、恢复状态（D39 中
那次被截断的运行，就是从它根 span 的输出接着跑完的）。它不适合用来做什么：按 agent
汇总和算成本，这就是 `usage.json` 存在的原因。

**面试点（Interview）：为什么不用 LangSmith？** 这是本任务的一个约束（不用外部
服务）。一般性的要点是：tracing 是一棵 OpenTelemetry 风格的 span 树，LangChain 的
回调可以接入任何后端；选一个，学会读 trace，因为 trace 就是调试 agent 的方式。

---

## 7. 报告是怎样评估的

五层，按可信程度排序（D30、D38、D41）。

| 层 | 检查什么 | 谁能看到 | 它会出错吗？ |
|---|---|---|---|
| 1. 对照本次运行自身证据的检查（`checks.py`） | 每个数字都在它引用的 SQL 结果里；每段引文都逐字出现在引用的页面上；标题和表格形状 | agent，每次写入之后 | 部分是天然通过的：引用什么是 agent 自己选的 |
| 2. 重新计算的表格（`truth.py`） | 固定表格的每个单元格，对照用纯 Python 从数据库原始行重新算出的值；股价表格则对照价格行和年报发布时间 | 运行期间谁都看不到 | 只有当第二次计算与数据共有同一个 bug 时 |
| 3. 来自黄金题集的事实（`facts.py`） | take-home 黄金答案中陈述的 29 个事实（苹果 FY2025 的收入、增长最快的公司……） | 运行期间谁都看不到 | 不涉及模型 |
| 4. 评分标准裁判（`rubric.py`，`gpt-6-luna`） | 覆盖面、对比、写明局限、不给建议、不下因果结论、写明截止日、股价部分只做描述 | 运行期间谁都看不到 | 会；所以先在改坏的副本上测试它 |
| 5. 稳定性（`scripts/compare_runs.py`） | 同一配置再跑一次：单元格相同吗？结论有矛盾吗？ | - | - |

另外还有反例：针对数据中没有的公司、年份或股价提出的问题和报告请求。

**结果**（所有运行：`eval/deep_agent_runs_r2_q2.md`）：

| 配置 | 运行次数 | 数字在引用的证据中 | 引文逐字出现在页面上 | 重新计算的单元格正确 | 黄金事实 | 评分标准 |
|---|---|---|---|---|---|---|
| v1，子 agent isolated | 3 | 481/481、431/431、427/427 | 61/61、50/50、68/68 | 每次 285/285 | 每次 26/26 | 5/6、5/6、6/6 |
| v2 含股价，子 agent isolated | 2 | 1176/1176、1132/1132 | 44/44、64/64 | 每次 931/931 | 每次 20/20 | 7/7、7/7 |

- **稳定性。** v1：三次运行中 285 个单元格完全相同，每项指标的领先者相同，结论之间
  没有矛盾。v2：两次运行中 931 个单元格完全相同。变化的是选取：三次 v1 运行两两
  之间，在任一方用到的 85 到 91 段引文中共有 21 到 30 段。
- **反例。** 问答 agent 在 v1 上 18 次中拒答 18 次，在 v2 上也是 18 次中 18 次（六个
  问题，每个跑三次）：数据之外的公司、数据范围之前和之后的年份、截止日之后的股价。
  数据里有了股价之后，它给出的理由也正确地变了，从 "the data holds no share prices"
  （即：数据里没有股价）变成 "the price series ends on 2026-12-21"（即：价格序列到
  该日为止）。Deep Agent 在一份报告请求中被要求提供英伟达、FY2015 和 2027 年
  1 月的股价时，逐一说明无法提供（`runs/neg-v1-aapl`）；命令行在任何模型调用之前就
  拒绝数据之外的股票代码。
- **股价问题**（`questions/price_questions_v2.json`，答案由
  `scripts/build_price_questions.py` 计算）：30 个中 30 个正确，包括 "why did the
  stock jump"（即：股价为什么大涨）（给出涨幅，说明数据无法确定原因）和 "will it
  rise"（即：会不会涨）（拒绝预测）。
- **问答 agent 在 v1 上的回归**：dev 25/30（Phase 1：25/30），extra 31/33（30/33），
  路由 30/30 和 33/33，检索 15/15。

**裁判值多少。** 在四份报告上，第一版评分标准把一句只陈述算术的话判为因果结论
（"cutting debt to equity from 1.69 to 1.23"）。第 2 版把这类句子明确列为通过，所有
运行都重新评判了一遍。两版之间，`no_causal` 的判定在 14 份报告中有 7 份发生了变化，
两个方向都有。稳定的判定是背后有一个具体缺失的那些：两份 v1 报告的局限部分没有提到
分部定义的变化；一份没有子 agent 的报告缺少苹果管理层关于 AI 的表述。把裁判那一列
当作值得去读的段落的指引，而不是当作分数。

**面试点（Interview）：怎样评估一个写长文档的 agent？** 先确定什么必须为真，然后
对每一类真，用能判定它的最便宜的工具去检查。数字：重新计算。引文：在页面上做字符串
匹配。结构：解析它。最后才用裁判，用于需要阅读理解的部分，并且要先用已知答案的案例
测试裁判。**面试点（Interview）：为什么循环内的校验器不算评估？** 因为 agent 会针对
它去优化。第 1 层曾经放过一张不是规定那张的表（DL-20）。评估需要 agent 从未见过的
东西：在这里，是第二次计算和来自另一个来源的事实。

---

## 8. 对照实验：子 agent 换来了什么

同一份报告，四种做法。"旧的单循环" 是让 take-home 的 agent 来写这份报告
（`scripts/ablation_single_loop.py`）。"Single" 是不带子 agent 的
`create_deep_agent`：一个拥有全部工具、todo 列表、文件系统和检查的 agent。所有成本
都按非高峰价格计。

**在 v1 上**（六份年报，16 张表，285 个单元格）：

| 配置 | 运行次数 | Token | 模型调用 | 分钟 | 元 | 检索 | 重新计算的单元格 | 引文逐字出现在页面上 | 评分标准（v2） |
|---|---|---|---|---|---|---|---|---|---|
| a. 原样的旧循环（8 步，4,096 个输出 token） | 1 | 328 k | 6 | 1.7 | 0.19 | 18 | 249/285，未完成 | 63/72 | 3/6 |
| a. 旧循环，放宽上限（24 步，32,000 个输出 token） | 1 | 417 k | 6 | 1.9 | 0.22 | 23 | 285/285 | 65/70 | 5/6 |
| b. deep agent，无子 agent | 2 | 924 k、711 k | 16、12 | 3.1、2.6 | 0.40、0.39 | 25、24 | 两次均 285/285 | 69/69、48/48 | 5/6、6/6 |
| c. 子 agent，fork | 2 | 1,745 k、1,712 k | 65、63 | 2.6、2.8 | 1.15、1.13 | 70、71 | 两次均 285/285 | 71/71、66/66 | 5/6、6/6 |
| 子 agent，isolated（默认） | 3 | 1,327 k、1,289 k、1,578 k | 67、64、72 | 3.1、2.8、3.3 | 1.06、1.07、1.13 | 70、71、71 | 每次 285/285 | 61/61、50/50、68/68 | 5/6、5/6、6/6 |

**在 v2 上**（十一份年报；27 张表、870 个单元格，含股价时为 29 张、931 个）：

| 配置 | 运行次数 | Token | 模型调用 | 分钟 | 元 | 检索 | 重新计算的单元格 | 引文逐字出现在页面上 | 评分标准（v2） |
|---|---|---|---|---|---|---|---|---|---|
| 旧循环，放宽上限（30 步，48,000 个输出 token），无股价 | 1 | 776 k | 9 | 2.3 | 0.35 | 27 | 870/870 | 64/73 | 6/6 |
| deep agent，无子 agent，含股价 | 1 | 1,058 k | 22 | 2.8 | 0.39 | 20 | 931/931 | 43/43 | 6/7 |
| 子 agent，isolated，含股价 | 2 | 2,773 k、2,580 k | 110、103 | 4.8、3.9 | 1.99、2.03 | 128、131 | 两次均 931/931 | 44/44、64/64 | 7/7、7/7 |

样本很小：每行一到三次运行。下面列出的差异，都是大于重复运行之间波动的那些。引文这一列
按引文规则 2 测量，它把在行尾断开的复合词读成一个词（D46）；按第一版规则，旧循环那两份
写完的报告各少一段逐字引文（`eval/deep_agent_runs_r2.md`）。

### 数字说明了什么

**1. 表格里的数字不需要子 agent。** 每个跑完的配置都把每个重新计算的单元格做对了，
包括放宽上限之后的旧循环。这些表格是用 SQL 填充的固定版式；这是一个上下文就能完成
的任务。

**2. 旧循环失败在 harness 能修好的两件事上，而不是智力上。** 原样的它无法跑完（报告
装不进 4,096 个输出 token）。放宽上限后它能跑完，但它的引文只有 88% 到 93% 逐字
出现在引用的页面上；每个带有 `verify_quote` 工具且循环内有检查的配置都是 100%。它
也没有证据编号，所以读者无法从一个数字追溯到它的查询。

**3. 没有子 agent 时，deep agent 在 v2 上的价钱只有五分之一，读的东西只有六分之一。**
检索 20 次，对比 128 和 131 次。一次运行的成本几乎恰好等于它读的文本加上它写的文本：

| v2 含股价 | 命中缓存的输入 | 未命中缓存的输入 | 输出 | 合计 |
|---|---|---|---|---|
| isolated（`final-v2-prices-b`） | 1,395 k token，0.03 元 | 913 k，0.91 元 | 272 k，1.09 元 | 2.03 元 |
| single（`abl-v2-prices-single`） | 853 k，0.02 元 | 148 k，0.15 元 | 57 k，0.23 元 | 0.39 元 |

isolated 运行的 913,000 个未命中缓存的输入 token 中，806,000 个属于阅读员，其中大部分
是 131 个检索结果的文本（按 `cl100k` 计 640,000 个 token）：第一次读到的文本。single
agent 读了 20 个检索结果，87,000 个 token。isolated 运行的输出大五倍，因为十一个
阅读员在主 agent 写报告之前要先写笔记和摘要，而且它的输出 token 有 45% 是推理。按
DeepSeek 的缓存价格（未命中缓存价格的五十分之一），重发一段长上下文几乎是免费的，
这就是为什么在这里一个不断增长的上下文很便宜。

**4. 多读的东西大部分没有进入报告。** isolated 的阅读员分别核验了 346 段和 374 段引文；
报告分别只用了 44 段和 64 段。没有子 agent 的报告用了 43 段，来自全部十一份年报。
格式要求每家公司六到八条要点，所以报告大致只容得下这么多。其余的都在 `notes/` 里，
对后续追问有用，在报告里却看不到。在 v1 上，两次无子 agent 的运行中有一次缺少苹果
管理层关于 AI 的表述（这是评分标准发现的唯一一个真正的质量差异），另一次是完整的。

**5. 子 agent 在这里真正换来了什么。**
- 一次独立的复查。事实核查员在 5.5 节找到了两处没有依据的断言，这是任何确定性检查都
  看不到的。在 `single` 模式下没有人做这一遍。
- 有存档的阅读深度：十一份 8 到 12 KB、带核验过引文的笔记。
- 一个上下文始终很小的主 agent（每次调用约 48,000 个 token），这在窗口小的时候很
  重要。这里窗口有一百万 token，single agent 最大的一次请求是 97,263 个 token（子
  agent 运行中是 78,031），所以容量从来不是瓶颈。
- 不是速度：single agent 用 2.8 分钟跑完，子 agent 运行用 3.9 到 4.8 分钟，因为前者
  做的事更少。

**6. `fork` 的成本与 `isolated` 差不多，对结果没有任何改变。** 1.71 到 1.75 百万 token，
对比 1.29 到 1.58；1.13 到 1.15 元，对比 1.06 到 1.13。这里的任务按设计是自包含的，
所以主 agent 的历史里没有阅读员需要的东西。fork 会继承主 agent 的提示词（事实核查员
还继承整段对话），这会增加输入 token，不过大多是缓存命中。fork 适合需要前面说过的
内容的子 agent：用户的偏好、前面步骤的发现。

**7. 有一件事只有循环内的检查抓到了。** single agent 在 v2 上的第一版草稿把证据引用写成
`E001` 而不是 `[E001]`：910 个问题。它先在一行上试着修正，看到问题数下降，然后重写了
整个文件：干净了。如果循环里没有检查，那份草稿就会成为最终报告。

**面试点（Interview）：什么时候不该用多 agent？** 当任务装得进一个上下文、各步骤
互相依赖、而且服务商对重发的前缀缓存得很便宜时。多 agent 换来的是并行、上下文容量和
独立复查；代价是 token（每个子 agent 都要读自己的提示词、写自己的摘要）、协调失败
（DL-13、DL-17、DL-20 都是交接上的 bug），以及更难调试。先从一个 agent 加一个循环内
检查开始；再为并行且读得多的那部分加一个子 agent，为独立复查加一个。
**面试点（Interview）：isolated 还是 fork？** 任务能用一段话说清楚时用 isolated；
子 agent 需要对话内容时用 fork。fork 保住缓存的前缀；isolated 保持上下文小。

---

## 9. 出过的问题，以及每一例教会了什么

这些全都记在 `docs/deep_agent_debug_log.md` 里，附有现象、原因、修复、状态和证据。

| 条目 | 发生了什么 | 教训 |
|---|---|---|
| DL-02 | 思考模式下 HTTP 400：`reasoning_content` 没有回传 | 读清楚服务商关于思考模式配合工具的规则；框架的适配器未必遵守这些规则 |
| DL-10 | 库自己加了一个 `general-purpose` 子 agent | 了解 harness 的默认设置；一个默认值就可能推翻你的设计 |
| DL-11 | 一家公司用了 5.56 百万 token | 上下文随每次调用增长；只需看一次的东西不必再发一遍 |
| DL-12 | 一份单公司报告把苹果和范围之外的公司做了对比 | 按范围生成提示词；不要在单公司运行里留着多公司的模板 |
| DL-13 | 数字正确但证据编号错误：主 agent 从多份回复中抄写时，贴上了最近的那个编号 | 跨过交接的东西必须在另一侧检查 |
| DL-15 | 并行的 `edit_file` 调用被拒绝 | 把修改批量放进一次工具调用 |
| DL-16 | 单独更新一次 todo 要花一次模型调用 | 不改动数据的工具调用应该搭在改动数据的工具调用上一起发 |
| DL-20 | 一张通过了所有检查、却不是规定那张的表 | 从 agent 自身输出推导出来的检查，发现不了错误的规格 |
| DL-21 | 花了 3.57 元却没有报告：回复在输出上限处被截断 | 看 `finish_reason`；推理也计入输出上限；让运行可以接着跑 |
| DL-24 | 裁判把算术判成了因果结论 | 测试裁判；给评分标准加版本号；保留旧的判定 |
| DL-32 | 两次运行被标记为 "uncommitted changes"（即：有未提交的改动），而那个文件它们根本没有导入 | 在运行开始时记录代码版本 |
| DL-34 | 一段正确的引文被拒，因为抽取出的文本在行尾把 "half-billion-user" 断开了；被拒时给出的提示是归一化后的文本，阅读员照着引用，"gemini" 就进了两份报告 | 检查也会误拒：要去测量它（这里是 52 次里的 32 次）。工具交给模型去照抄的东西，必须是你希望拿回来的那种形式 |

---

## 10. 本项目能回答的面试题

**问：用一句话说，什么是 deep agent？** 一个调用工具的循环，加上它写下来的计划、
可以把内容卸载过去的文件系统、可以在隔离的上下文中委派任务的子 agent，以及一份详细的
提示词，全部以中间件的形式组装在一个 LangGraph agent 周围。

**问：带我走一遍一次运行。** 见第 5 节：一轮分发，并行发出十六次子 agent 调用；一轮
撰写；写入后一次确定性检查；一次修正调用；一个独立的事实核查员；第二次修正；一段收尾
说明。主 agent 七次模型调用，总共 103 次。

**问：怎样控制成本？** 在改动任何东西之前，先按 token 类型用钱来度量它。在第 5 节的
运行中：54% 是输出（输出 token 的 45% 是推理），45% 是首次看到的输入，1% 是命中缓存
的输入。所以降低账单的办法是少读、少写、不重复做事：每批修正只用一次模型调用、固定
任务措辞、限制每个 agent 的调用次数、在非高峰时段运行。精简上下文能降低 token 数，
这对 token 预算和小窗口有意义，但当命中缓存的输入只要五十分之一的价钱时，账单几乎
不变。第一次三家公司的运行用了 3.2 百万 token（按非高峰价格 1.71 元）；同一份报告
现在用 1.3 到 1.6 百万 token，花费 1.06 到 1.13 元。

**问：提示词缓存和上下文编辑如何相互影响？** 服务商缓存的是请求的前缀。任何改写对话
中间部分的操作（在这里是把旧的检索结果替换为占位符），都会让缓存的前缀在那个位置
终止，其后的内容按新内容计费。编辑是用缓存命中换更少的 token。这里的实测（3.4 节）：
检索窗口从一次运行中去掉 1.9 百万 token，只省下 0.02 元，因为被去掉的 token 本来会是
价格为五十分之一的缓存命中。同样的编辑放在没有缓存折扣的服务商上，账单会减半。优化
上下文之前，先弄清楚一个命中缓存的 token 的价格。

**问：你怎么知道报告是对的？** 见第 7 节。每个数字都引用一个查询结果并对照它检查；
每个表格单元格都由单独的代码重新计算；引文在所在页面上做字符串匹配；裁判放在最后用，
而且它本身也经过测试。还有，同一配置跑两次，得到相同的数字。

**问：多 agent 系统会在哪里出问题？** 在交接处：任务描述说得太少，摘要丢掉了调用方
需要的东西，调用方没有规定格式。第 9 节的 bug 中有三个属于这一类。修复方式都一样：
把接口写明确（固定的任务措辞、固定的版式、必需的引用格式），然后检查它。

**问：你不会让 agent 做什么？** 写它自己的证据；运行 shell 命令；决定用来检查它的
那个输出的形状；对它报告的数字做算术（由 SQL 取整）；为股价变动给出原因。

**问：思考模式里有什么让你意外的？** 推理 token 计入 `max_tokens`，而模型可能把它们
花在起草答案上。现象是一次运行干干净净地结束了，却什么都没写出来。要为推理单独留预算，
读 `finish_reason`，并告诉模型不要预演。

**问：输出是确定的吗？** 数字是确定的：重复运行中 285 个里 285 个、931 个里 931 个
单元格完全相同，因为它们来自 SQL 和固定版式。引文的选取和行文的侧重点不是确定的，
对比结果会把这些差异列出来，而不是藏起来。

**问：你做的最有用的一样东西是什么？** 循环内的检查，再加上循环外的第二道检查。第一道
让 agent 修正它自己的草稿；第二道告诉你第一道是否可信。

---

## 11. 局限

- 所有 agent 都用同一个模型系列（`deepseek-flash`）；裁判是另一个系列
  （`gpt-6-luna`）。没有在报告上试过 `deepseek-v4-pro`。
- 每种配置一到三次运行。对照实验的结论是方向，不是带误差范围的测量。
- 报告只做描述，不做估值。股价来自单一来源，只对照年报里印出的数字核对过（苹果的
  总回报表、回购平均价格），没有对照第二家数据供应商（D42）。
- 引文核查不区分大小写（DL-34）。从 D46 起，它把在行尾断开的复合词读成一个词；
  在这条规则下还没有跑过报告。
- 事实核查员的判断是模型做出的。它在上面那次运行中找到了真实的问题；但没有任何东西
  度量它漏掉了什么。
- 没有持久化执行：进程被杀掉，这次运行就丢了（D39）。
- 运行目录是唯一的记忆。在一次运行中学到的东西，下一次运行都用不上。
