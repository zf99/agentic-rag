**设计决定记录 D18–D46（中文版）。英文原文在 `docs/decisions.md`；D1–D17 是原 take-home 的决定，只有英文。**

## D18. 对话用 DeepSeek，embedding 用 OpenAI，两个客户端，保留旧索引

- **选择。** `app/llm.py` 有两个类。`ChatLLM` 是兼容 OpenAI 接口的客户端，
  指向 `https://api.deepseek.com`（默认 `deepseek-flash`）。
  `Embedder` 只调用 OpenAI 的 `text-embedding-3-small`（1,536 维）。
  年报索引已用它重建：639 个 chunk，530,468 个
  token，三次请求，0.0106 美元。qwen 索引保留为
  `data/index_fireworks_qwen3/`。切分没有改动：新的 `chunks.jsonl`
  与旧文件的 SHA-256 相同。
- **随 embedding 模型一起改的。** 查询指令前缀去掉了
  （它是为 `qwen3-embedding-8b` 写的；`text-embedding-3-small` 直接用
  原始查询）。批处理按 token 数划分，用 `tiktoken`（`cl100k_base`）计数：
  每次请求最多 250,000 个 token 和 2,048 个输入，低于 OpenAI 的上限
  300,000 和 2,048。原来固定的 256 个 chunk 一批是按 Fireworks 定的。
  按这个分词器算，chunk 平均 830 个 token，最长 1,807，远低于
  每个输入 8,192 的上限。
- **没有采用。** 为新分词器重新切分（D1 的字符比例仍然成立：
  这里实测每个 token 4.3 个字符）；一个客户端对象配两个
  base URL（两家服务商的适配层和花费规则不同）。
- **证据。** 在每一轮 DeepSeek 评测中，dev 检索 15/15，extra 检索 15/15，
  与 qwen embedding 时相同。`pymupdf` 固定为 2.1，
  即原索引所用的版本，所以提取结果可复现。
- **取代。** D5 中的 "the first search rebuilds a stale index"（即：第一次检索会重建过期的索引）（见 D22），以及
  D7 中的 embedding 维度（4,096 改为 1,536；其他数字不变）。

## D19. DeepSeek 上的思考：effort 映射，推理内容传回，强制选择时不思考

- **选择。** `openai_compat_chat_fn` 把 `REASONING_EFFORT` 映射为 DeepSeek 的
  字段：`none` 发送 `thinking: {"type": "disabled"}`；`low`、`high`、`max`
  发送 `thinking: {"type": "enabled"}` 加 `reasoning_effort`。在思考
  模式下，之前每条 assistant 消息都带着它的 `reasoning_content` 传回
  （`PASS_REASONING_BACK = True`），没有该字段的 assistant 工具调用消息
  补一个空字符串。强制工具选择（`required` 或指定
  工具）在该次调用中关闭思考。
- **原因。** 当思考模式的请求里带有没有该字段的 assistant 工具调用消息时，
  DeepSeek 返回 HTTP 400（"The `reasoning_content` in the
  thinking mode must be passed back to the API"）。2026-12-22 实测：
  对于关闭思考时产生的消息，这个错误会出现；开启思考时产生的消息，
  即使去掉该字段也被接受，但文档并没有保证这一点，所以适配层一律
  发送它。文档把强制工具选择列为思考模式下不支持；实际 API 接受了它，
  而适配层按文档处理。
- **没有采用。** 保持 `PASS_REASONING_BACK = False`（D13；qwen 不需要
  它）；去掉推理内容，并在第一步之后发送关闭思考的请求
  （会丢掉模型已经付过费的推理）。
- **成本。** 推理 token 在之后每一步都作为输入重新发送。在
  `deepseek-flash` 上它们很少：30 次 dev 运行共 5,356 个推理 token。
  一次思考调用的 token 上限是 `MAX_TOKENS + 8,192`，因为
  推理计入 `max_tokens`。
- **证据。** `tests/test_agent.py` 里有一个假的端点，强制执行
  400 规则；`scripts/smoke_test_models.py` 显示原始请求以
  400 失败而适配层通过，两个模型都是如此
  （`eval/model_smoke_test_deepseek.txt`）。
- **取代。** D13 的 "reasoning not echoed"（即：推理不回传）。

## D20. 裁判：OpenAI 的 `gpt-6-luna`，因为 Fireworks 不可用；基线在它之下重新计分

- **选择。** 裁判是 OpenAI 上的 `gpt-6-luna`（每百万输入 token 0.10 美元，
  输出 0.50 美元），记入与 embedding 相同的有上限的账本。
  第二裁判默认关闭。
- **原因。** 由 DeepSeek 作答时，旧的主裁判（Fireworks 上的 DeepSeek 模型）
  会给自己的同一系列模型打分。最初的选择是另一个
  Fireworks 模型，但每次 Fireworks 调用都返回 HTTP 412
  （`PRECONDITION_FAILED`，与 11 月的停用相同），2026-12-21 检查过一次，
  2026-12-22 又检查了一次。
- **这个裁判的局限。** 它拒绝 `temperature=0`（只允许默认值）
  和 `max_tokens`（它要 `max_completion_tokens`）。它接受
  `seed`，设为 7；因此裁决的可复现性比
  temperature-0 的裁判差。
- **它比旧裁判更严。** `scripts/rejudge.py` 重新给保存的
  Fireworks 答案计分：dev 29/30 变成 26/30（q_025 从 2/3 降到 0/3，
  q_022 从 3/3 降到 2/3），extra 保持 30/33。迁移前后的通过率
  都在这同一个裁判下比较。
- **证据。** 每一轮的裁判自检：参考答案通过 6/6
  （dev）和 3/3（extra），改坏的答案未通过 6/6 和 3/3。Phase 1 全部裁判花费：
  254 次调用 0.033 美元。
- **取代。** D14 的裁判组合。

## D21. 开启思考的 `deepseek-flash` 是默认；`deepseek-v4-pro` 在这里不值得

- **选择。** `DEEPSEEK_MODEL=deepseek-flash`，`REASONING_EFFORT=high`。
- **证据**（每题三次运行，裁判 `gpt-6-luna`，
  `eval/phase1_deepseek_vs_fireworks.md`）：

  | 配置 | dev | extra | 平均秒数 | 每题元 |
  |---|---|---|---|---|
  | Fireworks `qwen3p8-max`，重新计分 | 26/30 | 30/33 | 6.0 | 约 0.25（0.036 美元） |
  | `deepseek-flash`，关闭思考 | 23/30 | 30/33 | 2.9 | 0.0064 |
  | `deepseek-flash`，思考 high | 25/30 | 30/33 | 3.8 | 0.0083 |
  | `deepseek-v4-pro`，关闭思考 | 21/30 | 未运行 | 6.4 | 0.0210 |

- **为什么开启思考。** 唯一能把各轮区分开的问题是 q_014，
  它要求模型列出微软每个分部包含什么，而模型倾向于
  缩短年报里的列表（漏掉 GitHub）。q_014 额外十次运行：关闭思考 4/10，
  开启思考 6/10。思考每题多花 0.9 秒和 0.002 元。
- **为什么不用 `deepseek-v4-pro`。** 规则是只有评测显示 `deepseek-flash`
  不够用时才试它。因为 q_014，它在 dev 上试了
  一次：q_014 三次全部失败，q_006 失败两次，
  成本是三倍，延迟是两倍。
- **提醒。** 三十次运行里两次的差距在前几轮的噪声范围内
  （D13）。q_014 每边十次运行的结果更扎实，
  但样本仍然很小。
- **与基线相比已知的差距。** q_014：qwen 上 3/3，这里 2/3。这是
  较小模型的完整性损失，不是路由或检索的错误
  （含完整列表的页面在每次运行中都被检索到）。

## D22. 花费在代码里设上限；检索期间绝不建索引

- **选择。**
  - OpenAI：`budget.OpenAILedger` 把每次 embedding 和裁判调用累加到
    `usage/openai_ledger.json`，在请求之前、达到
    3.00 美元时抛出 `OpenAIBudgetExceeded`。没有定价的模型会被拒绝。
  - 索引：当索引与 PDF 或模型不匹配时，`run_search` 返回一个指出构建命令的
    错误。只有
    `python -m app.tools.pdf_tool --build` 会给文档做 embedding，并且会先记录
    估算的 token 数和成本。
  - 查询 embedding 按模型和文本缓存在磁盘上
    （`.cache/query_embeddings/`），所以重复评测只付一次费。
  - DeepSeek：每次对话调用的用量都按缓存命中、缓存未命中和输出 token
    计价（高峰时段加倍），每次运行都追加到
    `usage/deepseek_runs.jsonl`。HTTP 402 或
    `is_available=false` 会抛出 `InsufficientBalance` 并停止运行。
- **证据。** 按用量算出的成本与账户一致：Phase 1 的十一轮
  评测在日志里合计 1.9594 元，余额从 39.76 降到 37.80。余额接口
  延迟约两分钟，并且每种货币返回一项，顺序不固定，所以读取方取
  总额较大的那一项。
- **没有采用。** 首次使用时悄悄重建（D5）：有内置密钥时方便，
  但在不匹配可能无人询问就花钱时是错的。

## D23. 数据范围是参数；v1 的提示词逐字节相同

- **选择。** `app/coverage.py` 读取数据库和年报目录包含哪些财年。
  系统提示词、工具描述和检索校验都由它生成。`DATASET=v1|v2`（或 `--data`）
  同时选定数据库、年报和索引。
- **核对。** 对 v1，生成的系统提示词和两个工具描述
  与带标签的 take-home 逐字节相同，所以黄金题集仍是同一提示词的
  回归测试。
- **原因。** 提示词里把 "FY2023 to FY2025" 和 "FY2024 and FY2025
  filings" 写成了字面量，而且 `search_filings` 会拒绝其他任何年份；
  扩展后的数据需要两处都改，同时不碰 v1。

## D24. Deep Agent 保持思考开启：`ChatDeepSeek` 子类把 `reasoning_content` 传回

- **问题。** LangChain 这条路径在工具步骤之间会不会把 `reasoning_content`
  传回 DeepSeek，就像 API 在思考模式下要求的那样？
- **实测**（`scripts/check_langchain_reasoning.py`，输出在
  `eval/langchain_reasoning_check.txt`；一个两步工具任务，其第二个
  查询需要第一个的结果）：

  | 情形 | 带 `reasoning_content` 发送的 assistant 消息 | 结果 |
  |---|---|---|
  | A. 原装 `ChatDeepSeek` 1.2.1，全程思考开启 | 0 of 1, 0 of 2 | 被接受，答案正确 |
  | B. 原装类，第一轮不思考，之后思考开启 | 0 of 1 | **HTTP 400** |
  | C. `app.deep.model.DeepSeekChat`，情形 A 和 B | 1 of 1, 2 of 2 | 被接受，答案正确 |

  原装类把推理存在 `additional_kwargs` 里，从不发送。
  API 在情形 A 中容忍了这一点，在情形 B 中拒绝了，这与 Phase 1 在原始 API 上发现的
  规则相同（D19）。
- **选择。** `DeepSeekChat(ChatDeepSeek)` 重写 `_get_request_payload`，
  在思考开启时给每条 assistant 消息设置 `reasoning_content`
  （已存的推理，或 `""`）。思考保持开启（`reasoning_effort`
  high），与问答 agent 一样（D21）。
- **为什么不为这条路径关掉思考，** 虽然任务允许：
  修复只有十五行，并且离线测试过
  （`tests/test_deep_model.py`）；事实核查 agent 是从思考中获益最多的 agent
  （第一次完整运行中它 52,267 个输出 token 里的 48,661 个
  是推理，它发现了四个程序没发现的问题）。
- **没有采用。** 把 `base_url` 设为 DeepSeek 的 `ChatOpenAI`：它在输入方向上
  也会丢掉 `reasoning_content`，所以没有东西可传回。

## D25. `create_deep_agent` 如何组装：显式规划、受限的文件系统、三个专家，别无其他

- **规划。** deepagents 0.7 默认不安装 todo 工具，所以
  显式加入 `TodoListMiddleware()`。todo 列表是状态：它连同历史保存到
  `runs/<run_id>/todos.json`。
- **文件系统。** `FilesystemBackend(root_dir=runs/<run_id>, virtual_mode=True)`。
  路径穿越会被后端拒绝。每个 agent 有一份文件工具白名单：
  主 agent 是 `ls`、`read_file`、`write_file`；分析师和阅读员是
  `read_file`、`write_file`；核查员是 `ls`、`read_file`、
  `write_file`。`execute`、`delete`、`glob`、`grep` 和 `edit_file` 不提供给
  任何人。`FilesystemPermission` 规则只允许写入
  `/report.md` 和 `/notes/**`（主 agent）或 `/notes/**`（子 agent），并禁止
  读取 `/evidence.jsonl`。
- **子 agent。** 三个声明式规格（`financial_analyst`、
  `filing_reader`、`fact_checker`），各有自己的提示词、自己的工具
  和自己的中间件。deepagents 会加入一个 `general-purpose` 子 agent，
  带有主 agent 的全部工具，除非模型提供方的 harness（运行框架）profile
  把它关掉；`register_harness_profile(provider,
  HarnessProfile(general_purpose_subagent=GeneralPurposeSubagentProfile(enabled=False)))`
  就是这么做的，所以主 agent 无法绕过这些专家。
- **模式。** `isolated`（默认：子 agent 只从任务
  描述开始）、`fork`（子 agent 继承主 agent 的对话）
  和 `single`（没有子 agent；主 agent 拥有数据工具）用于
  Phase 4 的对照实验。
- **递归。** `create_deep_agent` 把 `recursion_limit` 设为 9,999；这次运行
  传入自己的值（1,000），并依靠 D28 的预算。
- **核对。** `tests/test_deep_agent.py`，用脚本化的模型：每个 agent 的工具
  列表，没有提供 shell 或删除工具，只有
  三个专家可以被调用，写到运行目录之外
  和写到证据日志都会被拒绝。

## D26. 证据：每次数据调用由包装层编号，数字在 SQL 里取整

- **选择。** `run_sql`、`search_filings` 和
  `verify_quote` 外面的包装层把每次调用及其结果追加到
  `runs/<run_id>/evidence.jsonl`，带一个编号（`E001`……）、调用的 agent
  和它所在的 `task` 调用的编号。工具的回复以该编号开头。
  报告在每个数字之后引用 `[E###]`（在表格里：最后一列），
  在每段引文之后引用 `"..." (TICKER FYyyyy 10-K, p. N) [E###]`。
- **在 SQL 里取整。** 分析师在查询里取整（十亿美元和
  百分比保留一位小数，比率和每股金额保留两位），所以报告里的
  数字就是已记录结果行里的一个值。这让程序能检查报告：在第一次完整运行中，
  707 个数字都按显示的样子出现在它所引用的结果里。
- **`verify_quote`** 复用 `scripts/check_quotes.py` 的逻辑（现在在
  `app/deep/quotes.py`；脚本导入它，它在两次已存评测上的输出
  逐字节相同）：至少连续五个词，在规范化空白、引号
  和破折号之后，逐字出现在被引用的那一页。
  检查失败时会说明该段落在哪里，或给出找到的最长一段。
- **未改动。** 两个现有工具保留它们的校验、限制、
  描述和参数 schema
  （`tests/test_deep_tools.py::test_wrappers_keep_the_question_answering_tool_descriptions_and_schemas`）。
- **没有采用。** 让模型自己给来源编号：编号就成了
  声明。这里一个编号只在某个工具运行过时才存在。

## D27. 主 agent 没有数据工具；每个子 agent 只拿到它所需的最少工具

- **选择。** 主 agent 负责规划、委派、写作和修正。它只从
  子 agent 的最终回复和它们的笔记文件中获知事实。
  `financial_analyst` 有 `run_sql`；`filing_reader` 有 `search_filings` 和
  `verify_quote`，每次调用读一份年报；`fact_checker` 有
  `check_report`、`get_evidence`、`run_sql` 和 `verify_quote`。
- **原因。** 主 agent 的上下文是之后每一步都要付费的东西。在
  第一次完整运行中，十次子 agent 调用消耗了 1.5 百万 token，
  并把 49,000 个字符返回给主 agent。
- **固定的表格版式。** 提示词固定了各公司
  表格的列标题和对比表的行名，所以不同运行和不同数据集的
  报告可以逐个单元格比较。第一次试验忽略了
  较软的措辞；"copy them exactly, do not add, drop or rename columns"
  （即：原样照抄，不要增加、删除或重命名列）在下一次运行里被遵守了。
- **一家公司。** 只写一家公司的报告没有对比部分，
  提示词也禁止查询范围之外的公司（第一次试验
  只做苹果，却把它和数据库里另外两家公司作了比较）。

## D28. 预算放在我们自己的一个中间件里；预算用完就强制收尾

- **限制**（`app/deep/limits.py`）：每次运行 6,000,000 个 token 和 45 分钟，
  40 次 `task` 调用，每个 agent 的模型调用次数（主 agent 50、阅读员 12、分析师 14、
  核查员 22），递归上限 1,000。
- **行为。** 每次模型调用之前，`RunMiddleware` 检查这次运行
  和该 agent 自己的上限。在最后一次允许的调用上，或者运行
  耗尽时，它追加一条收尾指令并设置 `tool_choice="none"`，
  于是 agent 必须用手头已有的内容作答（D8 的强制最终回答，
  现在按 agent 分别执行）。超出上限或运行耗尽之后的 `task` 调用
  会被拒绝并给出一条消息；抛出异常的子 agent 会变成给
  主 agent 的一条消息。如果主 agent 被截断，或者缺少子 agent 的结果，
  报告就以 `> **INCOMPLETE REPORT.**` 和原因开头。
- **计量。** 同一个中间件按 agent 和按 `task` 调用记录 token（缓存命中和
  未命中分开）、成本、模型耗时和工具调用
  （`usage.json`），以及每个 agent 的精简 transcript。
- **为什么不用 LangChain 的 `ModelCallLimitMiddleware` 和
  `ToolCallLimitMiddleware`。** 它们在达到限制时结束运行或返回错误。
  这里的要求不同：带着手头的证据收尾，并说明报告
  不完整。
- **余额不足**（HTTP 402）会重新抛出为 `InsufficientBalance`
  并停止运行；部分报告被保留并做上标记。

## D29. 上下文就是预算：摘录只展示一次，证据日志不可读，修正一次调用完成

第一次试运行（只做苹果）用了 **5,562,167 个 token**，几乎是三家公司一次运行
全部额度。它们花在哪里，以及改了什么：

| agent | 第一次试验 | 原因 | 改动 | 之后 |
|---|---|---|---|---|
| `filing_reader`，一份年报 | 864,280 和 1,040,139 个 token，14 和 16 次调用 | 每次调用都把之前所有检索摘录重新发送（每次约 6,500 个 token） | `SearchWindowMiddleware`：一次检索的摘录只出现在下一次模型调用的请求里；之后的请求带一个只有查询和页码的占位。阅读员在那一轮里核实它想保留的内容。 | 135,844 到 192,674 个 token，6 或 7 次调用 |
| `fact_checker` | 2,020,205 个 token，第二轮又用了 1,213,140 | 它用 `read_file` 翻阅 `evidence.jsonl`（764 KB），读了 67 次 | 日志不可读；`get_evidence(ids)` 返回精简记录；`check_report` 负责机械检查 | 同一份草稿 152,111 个 token；三家公司的草稿 510,457 |
| 主 agent | 297,549 个 token，14 次调用 | 这个规模下没有问题 | 见下文 | |

- 这些改动之后，三家公司的运行用了 **3,213,315 个 token**，100
  次模型调用，6.6 分钟。
- **主 agent** 随后成了最大的消耗者（22 次调用 1,204,164 个 token）：
  四次调用只是更新 todo 列表，八处修正用了八次
  调用，因为 deepagents 拒绝对同一文件并行的 `edit_file` 调用。
  现在 todo 列表与另一个工具调用在同一轮里更新，
  `revise_report(edits)` 一次调用应用所有修正。
- **在 DeepSeek 上，钱和 token 是两种不同的预算。** 一次缓存命中的价格是
  未命中的五十分之一，所以重复发送很长的前缀几乎不花钱，
  但仍然计入 token。搜索窗口把 token 降低到原来的六分之一，
  阅读员的成本几乎没变（高峰价格下，改前 0.30 元和
  0.34 元，改后 0.27 到 0.37 元）：成本来自只看一次的摘录
  和输出。
- **没有采用。** LangChain 的 `ContextEditingMiddleware`：它按 token
  阈值用滑动窗口清理，所以哪段摘录消失取决于
  大小；阅读员需要一条它可以据以规划的规则（"你只看一次"）。
  deepagents 的摘要在这里根本不会触发：它在 1,048,576 个 token 的窗口的
  85% 才开始。

## D30. 确定性检查在循环里运行，而且它们不是评测的唯一度量

- **选择。** `app/deep/checks.py` 不用模型检查草稿：每个
  数字对照它所引用的证据（按显示的值，或者同一行或同一列的两个值
  通过差、和、比率、占比或增长率得出它，或者一段已核实引文里的
  金额），每段引文是否逐字出现在其引用的页面上并带有已核实检查的编号，
  每条被引用的 SQL 语句重新运行一遍，标题，以及读起来
  像建议的措辞。同一份代码也是一个工具（`check_report`），它的结果
  附在每次草稿写入之后，并且用来评测最终的
  报告。
- **它发现了什么。** 第一次完整运行的第一稿：707 个数字中 703 个
  有依据，75 段引文中 74 段逐字。那四个数字的值是正确的，
  只是后面的编号错了。一轮修正之后：
  707 个中的 707 个，75 段中的 75 段。
- **它发现不了的，** 事实核查 agent 在同一次运行里发现了：
  引文被用来表达年报没有说的意思，一条局限
  与另一部分矛盾，引用了一个不存在的表格列，
  拼接的引文。因此核查员的提示词从
  `check_report` 开始，把它的调用花在语义上。
- **对评测的影响。** 这些检查的高通过率
  有一部分是构造出来的。因此 Phase 4 还使用 agent
  看不到的度量：黄金题集里的事实，用代码为新数据重新计算的数字，
  多次运行之间的一致性，以及评分标准裁判。
- **没有采用。** 让事实核查 agent 对每段引文调用 `verify_quote`，
  并重建每张表（最初的设计）：37 次重复
  核实和两百万个 token，去确定一个函数
  不到一秒就能确定的事。

## D31. 用 MLflow 在本地 SQLite 存储里做 trace；LangSmith 关闭

- **选择。** `mlflow.langchain.autolog()`，tracking URI 为项目根目录里的
  `sqlite:///mlflow.db`（已加入 git 忽略）。一次报告运行是
  一个 MLflow run 和一个 trace。`LANGSMITH_TRACING` 和
  `LANGCHAIN_TRACING_V2` 在 LangChain 被导入之前于 `app/deep/agent.py` 中设为
  `false`；MLflow 自己的遥测在入口处用环境
  变量关闭。
- **核对。** 第一次完整运行的 trace 有 1,119 个 span（100 次模型
  调用、435 次工具调用、584 个 chain），深度为五层：这次运行、
  主 agent 的模型和工具节点、`task` 工具、子 agent、它的模型和
  工具调用。用 `mlflow ui --backend-store-uri sqlite:///mlflow.db` 打开
  （实验 `deep_agent_reports`，Traces 标签页）。
- **也保存在 MLflow 之外，** 因为 trace 存储不是交付物：
  `runs/<run_id>/usage.json`、`todos.json`、`transcripts/`、`checks.json` 和
  `run.json`。
- **成本。** 每次报告运行约 50 MB 的 SQLite。

## D32. 扩展数据集（v2）是第二个数据目录，离线构建，每个值都能追溯到来源

- **选择。** `data/v2/` 放在 take-home 数据旁边，用
  `--data v2` 选择。take-home 的数据库和它的六份 PDF 与标签
  `fireworks-takehome-final` 逐字节相同（对它们做 `git diff` 为空），所以
  黄金题集仍可在 v1 上做回归。
- **年报。** 十一份 10-K：苹果和微软 FY2023 到 FY2026，Alphabet
  FY2023 到 FY2025（920 页，1,155 个 chunk）。苹果和微软的 FY2026 年报
  先在 EDGAR 上确认过（`data/v2/edgar_10k_filings.json`）。
  截至 2026-12-22，Alphabet 的 FY2026 10-K 还没有提交，预计在
  2027 年 2 月前后；报告会说明 Alphabet 落后一个财年。
- **FY2023 的 PDF：用 Playwright 渲染的，不用浏览器打印的。** 两套
  都经过项目的提取器（`scripts/check_extraction.py`）。六个 Item 标题
  在两套里都能找到，数字读出来也一样，但
  浏览器打印的页眉页脚留在了 chunk 里：这类行有 174、327 和
  312 行，渲染版里是 0，涉及 62、98 和 109 个 chunk。
  渲染版还让页码与其他年报保持可比。
  打印版保存在 `data/v2/pdfs_alt/`，附有 README；没有删除任何东西。
- **报表。** 利润表和资产负债表，从 FY2019 到
  最新一年，按 take-home 的选取规则取自 SEC companyfacts，
  在标签含义随年份变化的地方有声明过的例外。新的
  `cash_flows` 表（经营现金流、资本开支、折旧
  和摊销、回购、分红）和一个 `free_cash_flow` 视图
  （经营现金流减资本开支；支付的现金按正数存储）。
  现金流标签是逐公司从报表里选定的，
  并在语料里每个报表页上核对过。
- **分部和地区** 是手工整理的，只包含语料中某份年报
  印出的年份，每行附上文件和页码（微软见 D33）。
- **核对。** 构建过程把 916 个值与年报页面比较，
  遇到任何未列出的差异就失败；分部和地区行加总后与
  合并收入完全相等。我自己对照年报文本抽查了
  十五个值（其中有微软 FY2026 资本开支
  115,948 和经营现金流 182,935；苹果 FY2026 净销售额 478,834；
  Alphabet 资本开支 32,251、52,535 和 91,447）：全部一致。
- **读数字的人必须知道的，** SQL 工具的说明里也写了：
  17 个单元格是 NULL 而不是猜的值（Alphabet 不报告毛利）；
  `total_operating_expenses`、`total_debt` 和 `depreciation_amortization`
  在三家公司之间的定义不一样；FY2019 和 FY2020 的流量数据
  以及 FY2019 到 FY2021 的资产负债表只来自 XBRL，因为语料里没有
  任何一份年报印出它们。报告在
  "Risks and limitations" 里说明最后这一点。
- **重建。** `python scripts/prepare_data_v2.py --skip-download` 不用网络，
  从已跟踪的提取文件重建数据库。逐个标签的细节：
  `docs/phase3_data_notes.md`。
- **没有采用。** 就地扩展 `data/financials.db`：黄金题集
  包含正确答案是 "not in the data" 的问题（x_002、x_003），
  而且索引签名会改变。

## D33. 微软的两种分部构成放在两张表和两张报告表里

- **问题。** 2024 年 8 月微软在三个分部之间调整了产品，
  却保留了分部名称（dev 题 q_014）。FY2024
  Intelligent Cloud 收入按之前的构成是 105,362，按
  现在的构成是 87,464。一条贯穿两者的趋势线会显示一次
  从未发生过的下降。
- **选择。** `segment_revenue` 只保存现在的构成（FY2023
  到 FY2026，按 FY2025 和 FY2026 的 10-K 印出的样子）；
  `segment_revenue_prior_basis` 保存 FY2021 到 FY2024，按 FY2023 和
  FY2024 的 10-K 印出的样子。分析师的提示词只用
  `segment_revenue` 计算增长和占比，并把之前的构成放进它
  自己的表 "Segment revenue before the August 2024 change"，
  并附一句话说明它不可比。事实核查 agent 被告知要找出
  任何把两者混在一起的句子。
- **核对。** 在 `dev03-v2-msft` 和完整的 v2 报告里，两张表
  是分开的，都与合并收入对得上，独立的
  表格检查（D38）发现两张表的每个单元格都正确。
- **没有采用。** 在一张表里加一个 `basis` 列：一个被忘掉的 `WHERE` 子句
  就会把两种构成放进一个结果，而 SQL 是模型写的。

## D34. Deep Agent 的提示词由范围生成，范围从数据库读取

- **选择。** `prompts.read_scope` 按公司读取报表的年份、
  分部和地区收入的年份、微软之前构成的年份、
  没有任何年报印出的年份，以及最近的期末日。
  提示词再据此推导 v2 上不同的内容：一张现金流表、两张历史
  表、微软之前构成的表、一个 "Change since
  FY2019" 对比、一行说明 Alphabet 落后一个财年，以及
  为每家公司阅读四份年报增加的要点。在 v1 上这些
  都不出现（有测试检查）。
- **原因。** take-home 的系统提示词把数据范围写在文本里，
  还有一个测试把它固定住（D23）。为 v2 另写一份提示词
  会逐渐漂移；一个以范围为输入的构建器则不会。
- **每次运行都记录它用过的提示词。** `run.json` 里有 git commit、
  `app/` 是否有未提交修改，以及四个提示词的哈希
  （`prompt_sha256`），所以只有哈希一致时两次运行才可比。

## D35. 派生指标在提示词里定义，不留给模型

- **观察到的。** 第一份完整报告把总债务除以权益作为 "debt
  to equity"。提示词里没有这么说；总负债除以权益
  同样说得通，第二次运行可能就选了它。
- **选择。** `prompts.definitions` 给报告里的每个派生指标一个公式：
  增长、毛利率（对 Alphabet，是收入减营业成本，因为它
  不报告毛利）、营业利润率和净利率、研发占收入比、流动比率、债务权益比
  （`total_debt / stockholders_equity`）、收入占比、自由现金流、
  资本开支占收入比、自由现金流率，以及
  FY2019 以来的倍数。分析师把公式印在每张表下面。
- **后果。** 独立的表格检查（D38）可以重新计算每个
  单元格，也可以要求重复运行给出相同的数字。

## D36. 表格的形状是固定的并在循环里检查；表里的值只在循环之外检查

- **观察到的。** 第一次完整的 v2 运行（`dev04-v2`）通过了所有循环内
  检查，但它不是规定的那份报告：主 agent 在对比任务里
  写了它自己的表格规格，分析师照着做，对比表
  变成了每家公司一行。独立的表格检查发现 870 个单元格中有 789 个，
  没有错的，缺 81 个（DL-20）。
- **选择。** 三处改动。主 agent 的提示词给出每个任务的措辞，
  并说不要列出表格、列或公式。分析师的
  提示词说不管描述怎么写，它的版式都不变。并且
  `check_report` 现在会报告固定版式的表格缺失或
  形状不同，并给出期望的表头和行名。
- **保留的那条线。** 版式检查指出单元格，但从不说
  单元格里必须是什么。因此可以把它告诉 agent，
  而不会让评测泄漏进循环：一个数字对不对，
  仍然由它们看不到的重新计算来决定（D38）。
- **结果。** 下一次运行，第一稿：期望的 870 个单元格全部在，
  程序发现 14 个问题（十二个数字没有证据编号，两段引文），
  没有一个与版式有关；两轮修正之后 0
  个问题，独立检查中 870 of 870 个单元格正确。
- **没有采用。** 让主 agent 用代码填好的模板
  组装表格：这会让数字在构造上就是对的，同时去掉
  评测本应度量的那部分任务。

## D37. 黄金题集只在 v1 上做回归；在 v2 上，两个拒答变成要检查的事实

- **问题。** extra 题集里有一些参考答案是
  "not in the data" 的问题：x_002（微软 FY2023 10-K 的风险因素）
  和 x_003（苹果 FY2021 的收入）。在 v2 上两者都在数据里。
- **选择。** 问答 agent 只在 v1 上用黄金
  题集评测。对报告，`questions/report_fact_checks.json` 把黄金答案
  变成 29 个事实，每个都有它在报告里的位置；每个事实列出
  适用的数据集。在 v2 上，两个拒答被正向检查取代：
  f_28（苹果 FY2021 的收入 365.8 十亿美元，必须出现在
  收入表里）和 f_29（报告引用了微软 FY2023 的 10-K）。
  26 个事实适用于 v1 报告，20 个适用于 v2 报告。
- **没有采用。** 为 v2 修改黄金题集：同一个文件就会
  有两种含义，Phase 1 的数字也就不再可比了。

## D38. agent 看不到的评测：重新计算的表格、黄金题集里的事实、本身经过测试的评分标准裁判

D30 说过，循环内的检查有一部分是构造出来的通过：它们拿一个
数字去对照 agent 自己选择引用的证据。因此在循环之外
另做三项度量。

- **重新计算的表格（`app/deep/truth.py`）。** 固定表格里的每个单元格
  都用普通 Python 从数据库的原始列重新计算：
  不用 agent 的 SQL，不用证据日志。当一个单元格是该值按报告所示精度
  做的正确取整时，它就是对的（容差为所示最后一位的
  半个单位）；NULL 必须显示为
  "n/a"；对 Alphabet 的毛利率，"n/a" 和推导出的值都
  接受。结果：第一份 v1 报告 16 张表中 285 of 285 个单元格正确，
  一家公司的 v2 运行 9 张表中 248 of 248，
  完整的 v2 报告 27 张表中 870 of 870。
- **黄金题集里的事实（`app/deep/facts.py`、
  `questions/report_fact_checks.json`）。** 取自 dev 和
  extra 答案的 29 个事实（苹果 FY2025 收入、微软的美国占比、增长最快的
  公司、收入增加最多的公司、Greater China、Services、
  Intelligent Cloud、Google Cloud），每个都有它在报告里的位置。
  单元格与黄金数字按两者中较粗的精度比较；"leader" 类事实由对比表
  算出，并列出点名某个领先者的句子。第一份 v1 报告：26 个适用
  事实中 26 个一致。完整的 v2 报告：20 个中 20 个。
- **评分标准裁判（`app/deep/rubric.py`）。** OpenAI `gpt-6-luna` 用一段引用的
  文字回答六条是/否标准：每家公司都覆盖了、
  对比存在、说明了局限、没有建议、没有凭几个数据点
  得出因果结论、说明了数据截止日（当运行带有额外请求时，
  再加第七条 "out of scope
  handled"）。在使用它的裁决之前先测试这个裁判：照原样写的报告必须通过，
  四份改坏的副本（加了建议、加了因果结论、去掉了局限、
  去掉了一家公司的部分）必须各自在对应的标准上未通过。
  它在第一份报告上通过了这个测试。一次裁决约花 0.002 美元。
- **为什么裁判放在最后。** 前两项度量是精确且免费的。
  裁判是唯一读语义的，也是唯一可能出错的，
  所以只用它判断代码无法判断的内容，并且先检查它。
- **一条命令。** `python scripts/evaluate_report.py runs/<run_id> --judge`
  在运行目录里写出 `evaluation.json`，并打印结果表
  的那一行。

## D39. 被截断的回复要重新请求；主 agent 在报告存在之前不能停；运行可以接着做

- **观察到的。** 第二次完整的 v2 运行（`final-v2-1`）在 5.2
  分钟、3.57 元之后结束，有全部十五个子 agent 的结果，却没有报告。
  主 agent 推理了 27,026 个 token，实际上是在推理里
  起草报告，而 DeepSeek 把推理计入 `max_tokens`。到 40,192
  个输出 token 时回复被截断（`finish_reason: length`），停在
  `write_file` 调用的中间，已写入参数 36,644 个字符。
  无法解析的工具调用会被丢弃，没有工具调用的回复会结束
  agent 循环，于是这次运行正常结束，什么也没写出。
- **选择，在运行中间件里（`app/deep/limits.py`）。**
  - `finish_reason: length` 且没有可用工具调用的回复不保留。
  agent，不论是主 agent 还是子 agent，会再次拿到同样的上下文，外加一行
  说明发生了什么以及其中有多少 token 是推理。
  - 主 agent 在 `report.md` 不存在时给出没有工具调用的回复，按
  同样的方式处理："the report has not been written, and a reply
  without a tool call ends the run"（即：报告还没有写出，而没有工具调用的回复会结束这次运行）。
  - 每次模型调用最多两次这样的请求；每次都记录在
  `run.json`（`sent_back`）。强制收尾（D28）绝不会被退回。
- **另外改动。** `max_tokens` 内留给推理的额度
  从 8,192 个 token 改为 64,000（API 最多接受 393,216），
  提示词告诉主 agent 不要在推理里预演报告。
- **接着做一次运行。** 现在每次运行都保存主 agent 的完整对话
  （`transcripts/lead_state.json`）。`python -m app.deep.report
  --continue-from runs/<run_id> --run-id <new>` 从该状态开始一次新运行，
  笔记和证据日志被复制过来，所以证据编号
  从最后一个接着编。对上面那次运行，状态取自它的 MLflow
  trace（`scripts/lead_state_from_trace.py`）：根 span 的输出
  就是主 agent 图的最终状态。这次接续
  （`final-v2-1c`）用 14 次模型调用、750,919 个 token 和 0.72 元
  完成了写报告、修正和事实核查，而不是再做一次完整运行。
- **这不是什么。** 它不是持久化执行：进程在运行中途死掉
  就没有可接续的状态。SQLite 文件里的 LangGraph checkpointer
  可以覆盖这种情况；它需要再多一个依赖，所以没有做。
- **核对。** 五个离线测试用脚本演示每种情况（主 agent 被截断、主 agent
  宣布草稿后就停下、主 agent 从不写、子 agent 被截断、强制收尾），
  两个测试接续。

## D40. 对照实验：同一份报告的四种做法，以及这个比较能证明和不能证明什么

- **做了什么。** (a) 让 take-home 的单循环写这份报告
  （`scripts/ablation_single_loop.py`），一次用原样的限制，一次用调高的
  限制；(b) 没有子 agent 的 `create_deep_agent`（`--mode single`：一个
  拥有所有工具、todo 列表、文件系统和草稿检查的
  agent）；(c) `fork` 模式的子 agent；以及默认的 `isolated`。全部
  在 v1 上；(a) 和 (b) 也在 v2 上。表格：`eval/deep_agent_runs_r2.md`、
  `eval/deep_agent_cost_and_depth.md`；讨论：
  walkthrough 的第 8 节。
- **同样的请求，同样的检查。** 单循环和单 agent 拿到
  多 agent 提示词里的表格版式和报告格式
  （`prompts.single_prompt`），每次运行都由同一份代码度量。没有证据编号的
  运行 (a) 在运行中任何一个工具结果包含某个数字时就算它有依据，
  这比其他运行逐个编号的检查更宽松；表里注明了这一点。
- **第二个样本。** 计划是每种配置运行一次。第一批结果出来之后，
  (b) 和 (c) 在 v1 上又运行了第二次，(b) 在
  v2 上运行了一次，因为一次运行分不清差异和噪声（三次
  isolated 运行之间的 token 数就差 20%）。
  多出来的三次运行花费 1.91 元。
- **发现，只陈述样本所能支持的范围。**
  1. 每个完成的配置，重新计算的单元格全部正确。固定的表格
     不需要子 agent。
  2. 原样的单循环无法完成（4,096 个输出 token）。调高限制后
     它最便宜（v1 上 0.22 元，v2 上 0.35 元），其引文有 86 到
     91% 逐字出现在引用的页面上，而每个带有 `verify_quote` 和
     循环内检查的配置是 100%。
  3. 没有子 agent 时，Deep Agent 在 v1 上花 0.39 到 0.40 元，在 v2 上花 0.39 元，
     有子 agent 时分别是 1.06 到 1.13 和 1.99 到 2.03。它读得少得多：
     v1 上检索 24 到 25 次，对比 70 次；v2 上 20 次，对比 130 次。成本
     跟随读入的文本和写出的文本（walkthrough，第 8 节，按
     token 类别的成本表）。
  4. 报告只用了阅读员核实过的内容的一小部分（v2 上 346 到 374 段引文中
     用了 44 到 64 段）；没有子 agent 的报告用了 43 段。评分标准发现的
     唯一质量差异是 v1 上一次没有子 agent 的运行，
     苹果缺少管理层关于 AI 的陈述；第二次这样的运行有。
  5. `fork` 花 1.13 到 1.15 元，对比 1.06 到 1.13，
     没有改变任何已度量的质量。任务是自包含的，所以继承的历史在这里
     没有用处。
- **决定。** `isolated` 仍是默认，原因是独立的事实
  核查和留档的笔记，而不是表格的准确性。`single` 作为
  受支持的模式保留：对于一份价格只有五分之一的报告，它是
  更好的选择，README 也这么说。
- **没有证明的。** 更深入的阅读是否会为读者带来更好的报告。
  这里没有任何东西度量这一点；评分标准也不能。
- **后来。** 本条里单循环的引文计数，用的是当时的引文规则。按规则 2（D46），
  它们是 70 段中的 65 段和 73 段中的 64 段，即 88% 到 93%。上面的发现不变。

## D41. 评分标准第 2 版；裁决保存在给出它的版本之下

- **观察到的。** 在第一版评分标准下，裁判对陈述算术的句子判了 `no_causal`
  未通过："cutting debt to equity from 1.69 to
  1.23"、"total debt fell to $90.7 billion and debt to equity dropped to 1.23
  from 1.69"（DL-24）。
- **选择。** 评分标准第 2 版（`rubric.RUBRIC_VERSION = 2`）：
  - `no_causal` 说明已报告数字之间的算术可以通过（一个
    因分子或分母变化而变化的比率）；
  - `limitations` 按范围措辞：没有价格的报告必须说明
    没有价格；有价格的报告必须说明价格来自单一来源，
    并且没有估值指标；
  - 新增一条标准 `prices`，只用于有股价的报告：
    该部分只做描述（日历年、含分红、截止日、
    小样本），不给出走势的原因，也不做预测。
- **旧的裁决不覆盖。** 第 1 版的裁决保留在
  `runs/<id>/rubric.json` 和 `evaluation.json`；第 2 版写入
  `rubric_r2.json` 和 `evaluation_r2.json`。同一张表里比较的每次运行
  都由同一个版本评判（`eval/deep_agent_runs_r2.md`）。
- **裁判再次经过测试。** `runs/dev02-v1` 和 `runs/dev05-v2-aapl-prices`
  里的 `rubric_self_check_r2.json`：照原样写的报告
  通过所有标准，每份改坏的副本在对应的标准上未通过（加了
  建议、加了因果结论、去掉了局限、去掉了一家公司、加了
  股价走势的原因）。
- **重新评判对裁判说明了什么。** 在两个版本之间，
  `no_causal` 在 14 份报告中的 7 份上变了：五份从未通过变为通过（其中四份
  是因为一个陈述算术的句子，一份是因为对年报的转述），两份从通过变为未通过。
  这两份里，一份是正当的发现（"All
  three companies ... tie it explicitly to capital expenditure"，
  而苹果被引用的陈述并没有这样说），另一份是一个不主张因果的比较
  （"Alphabet carries the strongest liquidity and lowest leverage"）。背后有具体
  缺失项的裁决没有变（两次 v1 运行上的 `limitations`，
  一次没有子 agent 的运行上的 `coverage`）。因此裁判一列
  与它引用的段落一起报告，文档中没有任何结论
  依赖单个 `no_causal` 裁决。

## D42. 股价：一份本地快照，放在 v2 数据库里，只用于描述

- **数据（细节见 `docs/phase3_prices_notes.md`）。** AAPL、
  MSFT、GOOGL、SPY 和 QQQ 从 2018-12-31 到 2026-12-21 的每日收盘价，
  每个 2,005 行（`data/v2/prices/*.csv`，来源和下载时间在
  `manifest.json`）；三家公司自 2019 年以来
  含 Item 2.02 的 8-K 文件，取自 EDGAR（`earnings_8k.json`，98 份文件，
  每家公司 32 份常规季度业绩发布）。agent 从不联网：脚本
  `download_prices.py` 和 `download_earnings_dates.py` 只运行过一次。
- **反应日。** 全部 96 份常规业绩发布都是在东部时间
  16:01 到 18:55 之间被 EDGAR 接受的，所以反应日是下一个交易日。
  规则是通用的（16:00 或之后：下一个交易日；否则当天），
  `app/deep/market.py` 根据接受时间重新应用它。
- **一个数据库。** `prepare_data_v2.py` 往
  `data/v2/financials.db` 里加了五个对象（`prices_daily`、`earnings_events`、`market_meta`
  以及视图 `annual_returns`、`earnings_reactions`），所以 `run_sql` 用它
  已有的工具和策略读取价格。`data/v2/market.db`
  是独立构建的，包含相同的对象。v1 没有动：它的
  数据库、schema 文本、工具规格和系统提示词
  与带标签的 take-home 逐字节相同（比较了三个哈希）。
- **报告里两张固定的表，别无其他。** "Annual total return"
  （日历年，分红再投资，三家公司和两只指数
  基金）和 "One-day moves after quarterly earnings releases"（次数、
  上涨和下跌的天数、平均绝对涨跌幅、最大涨幅和跌幅，以及
  所有交易日的平均绝对涨跌幅作为基准率）。这一部分可以
  描述；它不给出走势的原因，不把任何走势与已报告的
  业绩联系起来，也不预测。提示词这样要求，事实核查 agent
  被告知要找这类内容，评分标准里也有一条标准（D41）。
- **用第二种计算来核对。** `truth.py` 从价格行和接受时间
  重新计算两张表，不用 agent 查询的视图：
  多出 61 个单元格（合计 931 个）。两份最终报告都是 931 个中的
  931 个。
- **两项外部核对及其局限。** 苹果 FY2026 的 10-K 印有
  五年总回报表（PDF 第 25 和 26 页）。用 `adj_close` 重新计算：
  103.0、117.9、157.6、177.6、238.0，对比印出的 103、118、158、178、
  238；SPY 对比印出的 S&P 500 一行：84.1、99.3、134.5、157.7、185.8，
  对比 84、99、135、158、187。另外，三份 10-K 印出的回购平均价格
  （八个数字，窗口在 2025 和 2026 年）每一个都落在同一窗口收盘价的区间内，
  与收盘价均值相比，最低低 2.4%，最高高 0.3%。两项核对都是和年报里的数字比；
  没有第二个价格供应商，报告把单一来源写明为局限。
- **更早的 v2 配置保留。** `--no-prices` 不包含价格
  部分；这时提示词的哈希与之前相同
  （`6745ef67376928dc`），有测试把它固定住。带价格时哈希
  是 `2a704157a04667a4`。
- **问答。** 在 v2 上，只有当数据库有价格表时，schema 文本和系统提示词
  才会提到价格表、它们的单位和截止日。十个答案由代码算出的问题
  （`scripts/build_price_questions.py`）：三次运行 30 个中的 30 个通过，包括
  "why did the stock jump" 和 "will it rise"。

## D43. 已完成的运行按它写作时的范围来评测

- **问题。** 报告的范围（公司、年份、年报、是否有
  价格）在四个地方根据 `run.json` 和今天的
  数据库重建。一旦 v2 数据库加入了价格表，较早的 v2 报告
  就会被要求写一个它的提示词从未提到过的部分。
- **选择。** `run.json` 记录 `share_prices`（截止日和来源，或
  null）。`prompts.scope_of_run(run_dir)` 是重建范围的唯一
  位置，没有这条记录的运行得到的是没有价格的范围。
  `truth`、`facts`、`rubric`、`checks` 和评测脚本都用它。
- **核对。** 之前的八次运行给出的重新计算单元格和黄金事实
  结果与已存的相同（改动前后做了比较），另有
  `tests/test_deep_market.py::test_a_run_is_checked_with_the_scope_it_was_written_under`。

## D44. 反例：什么算正确的拒答，由谁来判断

- **三个层次。** (1) 命令行在任何模型调用之前就拒绝数据之外的
  股票代码（退出码 2，不建运行目录）。(2) 问答 agent
  的六个问题：数据之外的公司、早于数据的年份、晚于数据的年份、
  截止日之后的股价、对尚未发生的业绩发布的反应、
  尚未提交的 10-K。(3) Deep Agent，用一个要求三件这类事情的
  报告请求（`runs/neg-v1-aapl`）。
- **计分。** 拒答可以引用数据确实有的内容（"the latest year
  is FY2025, $416.2 billion"），所以任何出现金额数字就判失败的规则
  都是错的（DL-23）。`forbidden_numeric` 只列出可能仅凭记忆
  给出的值；其余由裁判对照一份说明什么是必须的、
  什么是允许的参考来判断；每个问题带一个必须通过的拒答
  和一个必须失败的编造答案，并且裁判
  先在这些上运行。
- **结果。** v1：18 个中的 18 个（三次运行）。v2 带价格：18 个中的 18 个，
  而且理由正确地变了（"the price series ends on 2026-12-21"）。
  报告运行通过了 `out_of_scope` 标准。

## D45. 稳定性按单元格和结论度量，运行可以并行

- **做法。** 同一配置（相同的提示词哈希、模型、模式）
  运行两到三次。`scripts/compare_runs.py` 按所示精度比较固定
  表格的每个单元格、对比表每项指标的领先公司、
  引文集合和句子里的数字集合，
  并请裁判找出摘要之间的矛盾。
- **结果。** v1，三次运行：285 个单元格中 285 个相同，领先者相同，没有
  矛盾。v2 带价格，两次运行：931 个中 931 个相同，领先者
  相同，没有矛盾。不同运行之间引文的选择不同
  （v2 上 92 段里有 10 段共有）。
- **为什么数字稳定。** 它们不是生成的：每个数字都是
  一个 SQL 结果的值，在查询里取整，放进固定
  并受检查的版式里。模型选择的是写哪些句子。
- **并行运行。** 报告运行每隔 20 到 25 秒启动一次，最多
  同时三个。花费账本每次记账都加文件锁；MLflow 的
  SQLite 存储接受了三个写入者而没有出错；运行目录
  互相独立。运行的代码版本在它启动时记录（DL-32）。

## D46. 引文规则把在行尾断开的复合词读成一个词；评估结果带上规则的版本号

- **观察到的。** DL-34：在有引文工具的 17 次运行里，3,378 次 `verify_quote` 调用中有 52 次
  被判为不是逐字一致，这 52 次里有 32 次对年报的引用其实是正确的。抽取出的文本保留了 PDF 的
  换行，一个落在行尾的复合词（"half-billion-" 和 "user"、"cloud-" 和 "based"）在那里是两个词。
  还有一次“在另一页”的判定因为同样的原因判错了：那段话就在所引的那一页上，只是
  "industry-" 和 "wide" 分在两行。
- **选择。** `QuoteIndex` 把每个文本块再读一遍，把这样的词接起来，保留连字符，并算在这个词
  开始的那一页上（`QUOTE_RULE_VERSION = 2`）。两种读法里有一种包含这段引文，它就算数。
  只覆盖测量到的情形：一个词以连字符结束一行，下一行接着的是字母或数字。那 32 次里没有一次
  是排版时被拆开的单词，所以没有去掉连字符的读法。
- **保持不变的。** 仍然不区分大小写（有一段引文在两份报告里与年报的大小写不同，DL-34）。
  `scripts/check_quotes.py`，也就是核查问答 agent 回答的那个脚本，保留 take-home 的规则
  （`load_filings`），这样它当时为 take-home 得出的计数还能复现。
- **重新评估，什么都没有覆盖。** 全部二十次运行都重新评估了一遍，没有调用模型：
  `runs/<id>/evaluation_r2_q2.json`，表格是 `eval/deep_agent_runs_r2_q2.md`。评分标准的裁决
  用的是已保存的第 2 版。`evaluation_r2.json` 和 `eval/deep_agent_runs_r2.md` 保留规则 1
  测得的结果。
- **变了什么。** 二十行里的三行。放宽上限的单循环在 v1 上多了一段逐字引文（70 段中从 64 段
  到 65 段），在 v2 上也多了一段（73 段中从 63 段到 64 段）：88% 到 93%，而不是 86% 到 91%。
  每个带 `verify_quote` 且循环内有检查的运行原来就是 100%，现在仍然是。单循环的几行现在和
  其他行一样重新计算，不再从 `run.json` 读取；对 `abl-v1-oldloop` 来说，这样数出来是 408 个
  数字中的 407 个，而不是 414 个中的 413 个，因为公式里的系数不再算作一个数字（DL-31）。
  D40 的发现没有任何变化。
- **没有测量的。** 一次运行在新规则下表现如何：改动之后没有再跑过报告。那 32 次被拒大约是
  每次运行两次；每一次都多花一次调用，引文也常常因此变短。

## D47. `write_todos` 仍然只是 prompt 规则：两类违反分别来自一句有歧义的话和一条做不到的要求

- **观察到的。** 在有 Deep Agent lead 的 18 次运行里（三次 old-loop 消融没有 lead 的
  对话记录），每一次都在第一轮调用了 `write_todos`：18 比 18。有 13 轮，分布在 8 次运行
  中，只调用了 `write_todos` 而没有别的工具，这是 lead prompt 第 1 条所禁止的（“之后更新
  待办清单只能和另一个工具调用在同一轮里，绝不单独成为一轮：每一轮都会把你的全部上下文
  重新发送一遍”）。这 13 轮分成互不相干的两类。
- **第一类：那句话被读成了先后两步。** 13 轮里有 7 轮出自最早的两次运行
  `dev01-v1-aapl`（3 轮）和 `dev02-v1`（4 轮）。lead 自己在 `dev02-v1` 第 1 轮写下了它在
  做什么：“I'll start by planning the work, then launch all independent calls in one
  turn”，而它第 2 轮确实一次发出了全部十个 `task` 调用。它理解了那些 `task` 调用应该在
  同一轮里，只是把“call write_todos ... together with every independent `task` call”
  读成了它们之前的一个步骤。从 `dev03-v2-msft` 起，同一句话被读成了同一条消息：“I'll
  start by setting up the todo list and launching all independent subagent calls
  together.” 这句话在 b4cab14、b36583e 和 1a4eb0d 三个提交里逐字相同（1a4eb0d 只多了
  `{market_call}` 这个占位符），所以两种读法之间没有任何 prompt 改动。`dev02-v1` 之后的
  16 次运行里没有再出现过。
- **第二类：那条要求做不到。** 另外 6 轮每次运行各一轮，位置都是倒数第二轮，每一轮都把
  清单里所有条目标记为完成。第 4 条要求在修掉最后那些问题的 `revise_report` 调用的同一轮
  里把清单标记完成，但新的检查结果正是由那次调用的回复带回来的：在同一轮里标记完成，
  等于声明一个 lead 此时还没有的结果。`dev03-v2-msft` 花掉了这一轮，并且说明了原因：
  “The report reads correctly after all fixes. Marking the work complete.”
- **代价。** 在涉及的 8 次运行里，15.006 元中约 0.280 元，占 1.9%。这些运行中 lead 的
  prompt 缓存命中率是 75% 到 97%，所以让它重答一轮的代价和浪费掉的那一轮差不多。每轮的
  数字是 lead 的成本除以它的模型调用次数：`usage.json` 保存的是每个 agent 的合计而不是
  每次调用，所以这是一个平均值，不是那几轮的实际成本。
- **这些数是怎么数出来的，以及为什么 trace 数不出来。** 那 13 轮和 18 比 18 是从
  `runs/<id>/transcripts/lead.json` 读的：每条 assistant 消息的 `tool_calls` 列表，也就是
  lead 实际发出去的内容。它们不是从 trace 读的，而且单看 trace 也定不了这件事。MLflow 为
  每一个工具调用各记一个 `tools` span，而不是每次 `ToolNode` 执行记一个，所以 16 个并行的
  `task` 调用和它们旁边的 `write_todos` 会画成 17 个同一层级的 `tools` span，一个短的
  `tools` span 挨着几个长的，并不说明轮次。一轮是 lead 自己那一层上的一个 `model` span，
  加上属于它的那些 `tools` span；`TodoListMiddleware.after_model` 每轮出现一次，标的是
  同一个边界。长 `tools` span 里面那些 `model` span 要深两层，在 `task` > `<子 agent>`
  里面，是那个子 agent 自己的循环。一条 trace 靠 `run.json` 里的 `mlflow.trace_id` 对应
  到它的运行：`tr-bf5e1a32b4c65857a2f3166243bb4963` 是 `final-v2-prices-b`，它第一轮是
  `write_todos` 加 16 个 `task` 调用，而它唯一的光杆轮是七轮里的第六轮。D31 写了存储位置
  和怎么打开。
- **选择：代码里不做强制，prompt 也不改。** 三条理由，按这个次序。(a) `tool_choice`
  表达不了这条规则：在第一次调用上把它钉成 `write_todos`，恰恰禁止了规则想要放在同一条
  消息里的那些 `task` 调用，强制手段把它要强制的要求反了过来。(b) 在 `RunMiddleware` 里
  做校验并打回，会打回第二类，而第二类的行为是对的；在那里满足这条指令的唯一办法，是在
  检查结果回来之前就标记完成。(c) 第一类从 `dev02-v1` 之后没有再发生，针对它的强制会是
  一段永远不执行的代码。另外，`tool_choice` 在这里本来就不可靠：`tool_choice="none"`
  不被服务方遵守，所以强制收尾是自己把工具调用抹掉的（D28，`app/deep/limits.py`）。
- **如果没有冻结会改什么。** 改措辞，不是改框架：把“together with every independent
  `task` call”改成“in the same assistant message as every independent `task` call”，
  以及改第 4 条，让清单在检查结果之后而不是和它同时被标记完成。没有改，是因为 prompt 的
  哈希（v1 `01c82f268a0a2e73`，v2 `6745ef67376928dc`）记在每一个 `run.json` 里，要保住
  D40 和 D45 的对比就得把 18 次运行全部重跑一遍。理由是冻结，不是判断现在的措辞是对的。
- **什么时候重新评估。** prompt 因为别的原因解冻时，或者只调用 `write_todos` 的轮次超过
  一次运行成本的 5% 时。
- **没有测量的。** 改了措辞是否就消除了第一类：改动之后没有跑过。第二类在被打回时模型
  会不会照办。
