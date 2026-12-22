# 调试日志：DeepSeek 迁移与 Deep Agent

`deep-agent` 分支上遇到的每个问题记一条：现象、根因、修复、状态（已修或未修）和证据（测试、结果文件或 trace）。较新的阶段排在下面。英文原文是 `docs/deep_agent_debug_log.md`。

## Phase 0 和 Phase 1（迁移）

### DL-01. 每次 Fireworks 调用都返回 HTTP 412

- **现象。** `scripts/check_keys.py`：聊天和模型列表都失败，返回 `PRECONDITION_FAILED`（2026-12-21 23:50 和 2026-12-22 00:28）。
- **根因。** Fireworks 的账户级状态，与 2026 年 11 月账户被暂停时的状态码相同。不是代码问题。
- **修复。** 这里没有修复。裁判已改用 OpenAI（决定 D20）；其余部分都不使用 Fireworks。
- **状态。** 未修（外部原因）。`.env` 中该 key 仍为可选。
- **证据。** `scripts/check_keys.py` 的输出。

### DL-02. HTTP 400 "reasoning_content ... must be passed back"

- **现象。** 带工具历史的思考模式请求被拒，返回 HTTP 400，原因是之前某条 assistant 工具调用消息没有 `reasoning_content`。
- **根因。** DeepSeek 在思考模式下要求带上之前每一轮 assistant 的推理。Fireworks 适配器把它丢掉了（`PASS_REASONING_BACK = False`）。实测细节：该错误只对关闭思考时产生的消息触发（例如强制工具选择的重试）；开启思考时产生的消息即使没有该字段也被接受。空字符串即可通过检查。
- **修复。** `PASS_REASONING_BACK = True`；只要请求处于思考模式，`with_reasoning_fields` 就给缺少该字段的 assistant 工具调用消息补上 `reasoning_content: ""`。
- **状态。** 已修。
- **证据。** `tests/test_agent.py`（一个强制执行该规则的假端点、一个两步循环、重试的情形）；`eval/model_smoke_test_deepseek.txt`（"without reasoning_content: HTTP 400; through the adapter: ok"）。

### DL-03. 余额读取器打印出 "USD 0.00"

- **现象。** 第二次冒烟测试报告余额为 0.00 美元，而账户里有 39.82 元。
- **根因。** `GET /user/balance` 为每种货币（CNY 和 USD）各返回一项，且两项的顺序在多次调用之间会变；解析器取了第一项。
- **修复。** `budget.parse_balance` 取总额最大的一项（总额相同时取 CNY）。
- **状态。** 已修。
- **证据。** `tests/test_budget.py::test_parse_balance_*`。

### DL-04. "two-step tool loop" 冒烟检查在 `deepseek-flash` 上失败

- **现象。** 检查期望两轮模型输出、每轮一次 SQL 调用，实际看到一轮里有两次调用。
- **根因。** 任务没有强制顺序，而 `deepseek-flash` 会在同一轮里并行发出相互独立的工具调用。模型没错，错的是检查。
- **修复。** 第二个查询现在要用到第一个查询的结果（`revenue % 9973`，再把得数乘以 3），所以必须有两轮。
- **状态。** 已修。
- **证据。** `eval/model_smoke_test_deepseek.txt`：两个模型都是 `model_calls=3
  tool_steps=2 reasoning_passed_back=2/2`。

### DL-05. OpenAI 裁判拒绝了请求参数

- **现象。** `gpt-6-luna` 对 `max_tokens` 和 `temperature=0` 都返回 HTTP 400。
- **根因。** 该模型只接受 `max_completion_tokens`，并且只接受默认的 temperature。
- **修复。** 在 `app/eval.py` 中按提供方设置裁判选项（`max_completion_tokens`、`seed=7`、不设 temperature）。
- **状态。** 已修，代价是裁判的判定更难复现。
- **证据。** 每一轮裁判自检都是 6/6 和 6/6（dev）、3/3 和 3/3（extra）。

### DL-06. 新建的 virtualenv 会改变抽取出的文本

- **现象。** `uv` 装了 `pymupdf` 2.3，而原环境是 2.1；chunk 的边界取决于文本抽取。
- **修复。** 在 `requirements.txt` 中固定 `pymupdf==2.1`。
- **状态。** 已修。
- **证据。** 重建出的 `data/index/chunks.jsonl` 的 SHA-256 与旧索引文件的相同。

### DL-07. 去掉查询前缀后，一个离线检索测试失败

- **现象。** `test_q017_youtube_ads_is_the_top_hit` 失败：排名第一的结果不再包含 "YouTube ads"。
- **根因。** 该测试用哈希词袋代替 embedding 模型。对一个三词的查询，它的余弦排序大多是哈希噪声，而被去掉的指令前缀中的词恰好改变了顺序。真实索引在这个查询上把收入表排在五条中的第三位，评测的检索指标不变（15/15）。
- **修复。** 测试现在断言 agent 真正需要的东西：36-37 页上的收入表在默认的五条命中之内。
- **状态。** 已修。
- **证据。** `tests/test_pdf_tool.py::test_q017_youtube_ads_rows_are_among_the_default_hits`。

### DL-08. 各轮并行运行时，每次运行的花费行是错的

- **现象。** 一起启动的四个三次运行的轮次，各自报告的裁判花费和余额变化都覆盖了全部四轮。
- **根因。** 每次运行测量的是共享账本和共享余额的差值。
- **修复。** `scripts/eval_dev.py` 按进程统计自己的裁判花费，摘要中说明余额那一行不是这次运行的成本。每次运行的 DeepSeek 成本一直是由 usage 算出的，没有受影响。
- **状态。** 之后的运行已修；之前的八份摘要保留原有的行（已在 `eval/phase1_deepseek_vs_fireworks.md` 中说明）。
- **证据。** `usage/deepseek_runs.jsonl` 合计 1.9594 元；余额减少了 1.96。

### DL-09. q_014 的通过率比 Fireworks 模型低

- **现象。** q_014（微软的三个分部及其包含的内容）：`qwen3p8-max` 上 3/3，`deepseek-flash` 不开思考 0/3，开思考 2/3；另外十次运行分别是 4/10 和 6/10。
- **根因。** 年报把 GitHub 列在 "Azure and other cloud services, comprising ..." 里面；较小的模型会缩短这个列表，而参考答案要求有 GitHub。原因不在检索：每次运行都返回了该页。
- **修复。** 默认开启思考（D21）使失败减半。没有改提示词：任务要求问答逻辑保持不变。
- **状态。** 未修，已接受。
- **证据。** `eval/q014x10_ds_flash_none_summary.md`、`eval/q014x10_ds_flash_high_summary.md`。

## Phase 2

### DL-10. deepagents 在测试中加了一个 `general-purpose` 子 agent

- **现象。** 用脚本化的测试模型时，`task` 工具除了三个专家之外还提供了 `general-purpose`。
- **根因。** 关闭它的 harness（运行框架）profile 是按提供方名称 `"deepseek"` 注册的；profile 是按模型对象的提供方查找的，而测试模型不是 DeepSeek 模型。
- **修复。** `_register_profile(chat)` 为传入的任何模型的提供方注册该 profile（主 agent 的模型不同时，也为它的提供方注册）。
- **状态。** 已修。
- **证据。** `tests/test_deep_agent.py::test_only_the_three_specialists_can_be_called`。

### DL-11. 第一次试运行为一家公司用了 5.56 百万 token

- **现象。** `runs/dev01-v1-aapl`：5,562,167 token，1.95 元，只写了苹果一家的报告。三家公司放不进每次运行允许的 6,000,000。
- **根因。** 两个 agent 的上下文不断增长，并在每次调用时重新发送。两个阅读员各持有十条或十一条检索回复（864,280 和 1,040,139 token）。事实核查员分片读取 `evidence.jsonl`，分两轮共 67 次 `read_file` 调用（2,020,205 和 1,213,140 token），并把已经核实过的 67 条引文又核实了一遍。
- **修复。** `app/deep/context.py`（检索摘录只显示一次）、去掉对证据日志的读取权限、新增 `get_evidence` 和 `check_report`、重写事实核查员的提示词（D29、D30）。
- **状态。** 已修。
- **证据。** 单个阅读员单独处理微软 FY2025：143,878 token，6 次调用。事实核查员单独处理同一份苹果草稿：152,111 token，7 次调用，并找出了第一版设计漏掉的四个错误证据编号。`runs/dev02-v1`：三家公司，3,213,315 token。`tests/test_deep_context.py`。

### DL-12. 第一次试运行的报告把苹果和范围之外的公司做了比较

- **现象。** `--companies AAPL` 生成了与微软和 Alphabet 的比较，还写了一句说没有它们的年报。
- **根因。** 分析师在数据库里看到三家公司，而格式不管范围如何都要求写比较。
- **修复。** 只有一家公司的报告没有比较部分（提示词和 `checks.check_structure`）；提示词要求不要查询或报告范围之外的公司。
- **状态。** 提示词中已修；尚未在单家公司上重新运行。
- **证据。** `tests/test_deep_checks.py::test_a_one_company_report_needs_no_comparison_section`。

### DL-13. 主 agent 给正确的数字引了错误的证据编号

- **现象。** 试运行："Microsoft (14.9%) [E120]"，而 E120 只含排名的胜出者，增长率在 E118。第一次完整运行的第一版草稿：四个这样的数字，外加一条不是逐字的引文。
- **根因。** 主 agent 从多条回复中复制内容，并把上下文里离得最近的编号附上去。
- **修复。** 循环中的 `check_report`（D30）。对于它的编号不支持的数字，它会指出包含该数值的结果，同一行里已经引用的结果排在前面。
- **状态。** 已修：`runs/dev02-v1` 的最终报告中，707 个数字里有 707 个得到支持，75 条引文里有 75 条得到支持。
- **证据。** `runs/dev02-v1/transcripts/lead.json`（第一次 `check_report` 回复列出 5 个问题，第二次是 CLEAN）；`tests/test_deep_checks.py::test_lint_lists_only_problems_and_points_to_the_result_that_holds_the_figure`。

### DL-14. 检查把两类数字读错了

- **现象。** 试运行的报告中有 13 个数字被判为"unsupported"；其中 9 个并没有错。
- **根因。** "(6.4%)" 带着括号被读成了符号，而核实过的引文中给出的金额（现金流行后面的 "$12,715 million"）没有被接受，因为只搜索了 `verify_quote` 记录的结论，没有搜索引文本身。
- **修复。** 括号不算符号；核实过的引文算作年报文本。派生数字必须来自同一行或同一列的两个值。
- **状态。** 已修。
- **证据。** `tests/test_deep_checks.py`（三个以这些情形命名的测试）；试运行的报告现在是 259 个里有 255 个，其余四个就是 DL-13。

### DL-15. 对同一文件的并行 `edit_file` 调用被拒绝

- **现象。** 主 agent 按要求在一轮里发出三个 `edit_file` 调用；其中两个返回了 "Error: parallel file mutations to the same path are not allowed."。随后它在八轮里做了八次修改。
- **根因。** deepagents 的文件系统中间件里有一道保护。
- **修复。** `revise_report(edits)` 一次调用应用一个替换列表，并返回检查结果。不再向主 agent 提供 `edit_file`。
- **状态。** 已修。在下一次真实运行（`dev03-v2-msft`）中，第一次 `revise_report` 调用就把草稿从 13 个问题降到 0，主 agent 只需要 11 次模型调用，而不是 22 次。
- **证据。** `runs/dev02-v1/transcripts/lead.json`；`runs/dev03-v2-msft/run.json`（`check_report_calls`）；`tests/test_deep_agent.py::test_revise_report_applies_all_corrections_in_one_call_and_reports_the_rest`。

### DL-16. 单独更新一次 todo 就要花一次完整的模型调用

- **现象。** 第一次完整运行中，主 agent 的 22 次调用里有四次只调用了 `write_todos`，每次约 55,000 token。
- **根因。** 每一轮都要发送整个上下文；规划工具并不是免费的。
- **修复。** 主 agent 的流程规定：更新列表要和另一个工具调用放在同一轮。
- **状态。** 已修。在 `dev03-v2-msft` 中，主 agent 的 11 次调用里有一次只做 todo 更新（最后一次，在收尾说明之前）；在 `dev04-v2` 中，6 次里有一次。
- **证据。** `runs/dev02-v1/todos.json`、`usage.json`；`runs/dev03-v2-msft/transcripts/lead.json`。

### DL-17. 阅读员的回复把引文出处缩短成 "(p. 3)"

- **现象。** 在单个阅读员的试运行中，回复给出的引文带的是 "(p. 3) [E036]"，而笔记文件里有完整的出处。
- **根因。** 回复格式写的是"the same bullet form"，模型在一个已经写明年报的标题下做了缩写。
- **修复。** 提示词现在写明主 agent 会从回复里复制，所以每条引文都保留 `(TICKER FYyyyy 10-K, p. N)`。
- **状态。** 已修：`runs/dev02-v1` 的 75 条引文都带有出处。
- **证据。** `runs/dev02-v1/checks.json`（`quotes_uncited: 0`）。

### DL-18. Phase 1 提交了两个锁文件

- **现象。** `usage/deepseek_runs.jsonl.lock` 和 `usage/openai_ledger.json.lock`（两个都是空文件）在提交 3c4f0a0 里。
- **根因。** `git add usage/` 把目录里的所有东西都加了进去。
- **修复。** 忽略 `usage/*.lock`，并把这两个文件从索引中移除；历史没有改写。
- **状态。** 已修。

## Phase 3

### DL-19. "Debt to equity" 没有定义

- **现象。** 数字上没有问题：第一份完整报告用的是总债务除以股东权益。读独立检查的提示词时才发现，没有任何地方要求用这个公式；总负债除以权益同样成立，两次运行可能会不一样。
- **根因。** 分析师的提示词写明了每张表的列，但把公式留给模型自己决定。
- **修复。** `prompts.definitions` 为每个派生指标给出一个公式（D35）；分析师在每张表下面重复该公式。
- **状态。** 已修。
- **证据。** `tests/test_deep_eval.py::test_the_single_loop_request_asks_for_the_same_tables_and_sections`（请求中有该定义）；`runs/dev02-v1/truth.json`：第一份报告的全部 285 个单元格都与用 Python 重新计算的值一致。

### DL-20. 主 agent 改写了比较任务，表格以另一种形状回来了

- **现象。** 第一次完整的 v2 运行（`dev04-v2`）：循环内的每项检查都是干净的（1,072 个数字里有 1,072 个得到支持，57 条引文里有 57 条逐字一致），而独立检查在预期的 870 个单元格里只找到 789 个：0 个错误，81 个缺失。"Cross-company comparison" 表是每家公司一行，而不是每个指标一行；"Change since FY2019" 的列不一样；历史表在年份旁边多了增长列。
- **根因。** 有两点。主 agent 把它自己的规格写进了任务描述（"I need two tables ... one row per company with ..."），而子 agent 会照它拿到的描述去做。另外，循环里没有任何检查看表格的形状，所以报告可以是干净的，却仍然不是被规定的那份报告。
- **修复。** (1) 主 agent 的提示词给出每个任务的措辞（"Company task: Apple (AAPL)."、"Comparison task: all companies."），并要求不要列出表格、列或公式。(2) 分析师的提示词写明：不管描述怎么说，它的版式都不变。(3) 循环内的检查会报告版式固定的表格缺失或形状不同，只指出它的行和列，从不给出其中的值（D36）。(4) 独立检查现在能读有额外列的表。
- **状态。** 已修。下一次运行中，主 agent 在全部十五次调用里都用了简短的任务措辞，第一版草稿就有全部 870 个单元格。
- **证据。** `runs/dev04-v2/truth.json` 和 `transcripts/lead.json`；`runs/final-v2-1c/truth.json`；`tests/test_deep_checks.py::test_lint_names_a_table_that_is_missing_or_has_another_shape_without_saying_what_it_must_contain`。

### DL-21. 主 agent 的回复在写报告时被截断，运行结束时没有报告

- **现象。** `final-v2-1`：86 次模型调用，1,797,741 token，3.57 元，退出码 0，而 `report.md` 只有 258 字节，里面是 INCOMPLETE 横幅和一句 "All 15 subagent results are in. Now I'll write the complete draft to /report.md."。
- **根因。** 主 agent 的第二条回复有 95,818 个字符的推理（27,026 token）：它在推理里起草了报告。DeepSeek 把推理算在 `max_tokens` 之内，而 `max_tokens` 是 32,000 加上 8,192 的余量。回复在 40,192 个输出 token 处停止，`finish_reason: length`，停在 `write_file` 调用的参数写到第 36,644 个字符的位置。LangChain 把 JSON 解析不了的工具调用归入 `invalid_tool_calls`；这时消息里就没有工具调用，而 agent 循环在遇到没有工具调用的消息时就结束。harness 里没有任何地方看 finish reason。上一次完整运行整个主 agent 只用了 8,381 个推理 token 就通过了，所以这个上限当时看起来很宽裕。
- **修复。** D39：余量改为 64,000 token；被截断的回复会被重新要求（对任何 agent 都一样）；`report.md` 不存在时主 agent 不能结束；finish reason 写进 transcripts；告诉主 agent 不要在推理里预演报告。这次运行本身是从它的最后状态继续的，没有重做（`--continue-from`）。
- **状态。** 已修。续跑的 `final-v2-1c` 写出了报告（这次起草时推理有 42,969 个字符，没有请求被送回重做），并且干净地结束。
- **证据。** `runs/final-v2-1/`（保持它结束时的样子，加上从 trace 中恢复的状态文件）；`runs/final-v2-1c/run.json`；`tests/test_deep_agent.py::test_a_reply_cut_off_at_the_output_limit_is_asked_for_again_and_not_kept` 以及它后面的四个测试。

### DL-22. `(In millions)` 被当作样板从微软的页面上删掉了

- **现象。** 检查 v2 抽取时发现：一行 "(In millions)" 出现在每份微软年报的 28 到 32 页上，刚好在样板过滤器 30% 的阈值上下，所以被丢弃。大多数表格标题保留了下来，因为检测到的表格里的标题是从单元格框中读取的；202 个标题里丢了 16 个（FY2023 到 FY2026 分别是 52 个里 2 个、53 个里 4 个、48 个里 5 个、49 个里 5 个）。
- **根因。** take-home（笔试项目）的页面杂项过滤器（`app/tools/pdf_tool.py`，D2）会删掉在 30% 的页面上重复出现的任何一行。D2 对这个风险写的是 "none observed on the six filings"；对 v1 的两份微软年报来说，这并不准确。
- **修复。** 无。改动过滤器会改变 v1 的 chunk，进而改变索引和黄金题集的基线。
- **状态。** 未修，已记录。报告里数字的单位来自 SQL（十亿美元，在查询中四舍五入），不来自标题。
- **证据。** `docs/phase3_data_notes.md`，第 6 节。

## Phase 4

### DL-23. 两个正确的拒答被判为失败

- **现象。** 在 v1 上第一次运行六个反例问题：4 个通过，共 6 个。两个失败的其实都是正确的回答。一个说 FY2027 不在数据中，并给出了最近一年及其收入；另一个说没有可用的股价，并引用了 10-K 确实印出的内容（一个平均回购价格，带页码）。
- **根因。** 是我的，在问题文件里。没有 `forbidden_numeric` 时，打分器会把任何金额数字判为失败，而且有两个参考答案要求拒答同时给出两条理由，其实给出任一条就够了。
- **修复。** 在正确的拒答可以引用数据里已有数字的地方，`forbidden_numeric` 留空，由裁判决定；参考答案写明什么是必须的、什么是允许的；每个问题带一个必须通过的拒答示例和一个带编造数字、必须未通过的示例，`judge_sanity` 在给任何回答打分之前先运行它们。
- **状态。** 已修。裁判通过了 6 个拒答示例中的 6 个，并使 6 个编造数字的示例中的 6 个未通过；两次运行保存的回答得分都是 6 个中的 6 个。
- **证据。** `eval/neg_v1_run1_summary.md` 和 `eval/neg_v2_run1_summary.md`（第一次打分，保留原样）；`tests/test_eval.py::test_judge_sanity_covers_a_decline_question_that_carries_example_answers`。

### DL-24. 评分标准裁判把算术当成了因果结论

- **现象。** 在第一版评分标准下，`no_causal` 在四份报告上未通过，原因是一句陈述算术的话："...cutting debt to equity from 1.69 to 1.23"（`final-v1-c`）、"total debt fell to $90.7 billion and debt to equity dropped to 1.23 from 1.69"（`neg-v1-aapl`）、"capital expenditure rose to $115.9 billion ..., so free cash flow slipped"（`dev03-v2-msft`）、"which is why its free cash flow of $67.0 billion was the smallest of the three"（`abl-v2-oldloop-raised`）。每一句说的都是一个比率或一个差值如何随它的组成部分变化。
- **根因。** 该标准写的是 "claims no cause that the filings do not state"，只给了一个通过的例子。裁判把任何 "X fell and Y dropped" 都读成了因果结论。
- **修复。** 评分标准第 2 版（D41）明确规定已报告数字之间的算术算通过。所有运行都重新评判了一遍；之前的判定保留在 `rubric.json` 里。
- **状态。** 这些句子已修。裁判在这条标准上仍然有噪声：两个版本之间，它的判定在 14 份报告中的 7 份上变了，五份从未通过变为通过，两份从通过变为未通过，其中一份是针对一处并未作因果结论的比较（`abl-v1-fork`）。文档里没有任何结论只依赖单个 `no_causal` 判定。
- **证据。** `runs/*/rubric.json` 与 `runs/*/rubric_r2.json` 对比；`runs/dev02-v1/rubric_self_check_r2.json`；`tests/test_deep_eval.py::test_a_report_with_share_prices_is_judged_on_its_price_section_and_on_other_limits`。

### DL-25. 没有一份 v1 报告提到微软 2024 年 8 月的分部变更

- **现象。** 裁判在 `final-v1-a` 和 `final-v1-b` 上判 `limitations` 未通过：局限部分讲的是三家公司分部之间的差异，没有讲随时间发生的变化。读完三份 v1 报告后发现更多问题：没有一份提到微软在 2024 年 8 月改变了分部构成，而它的 FY2025 10-K 描述了这件事。`final-v1-c` 通过，是因为它写了另一项变更（Alphabet 的 Other Bets 收入的措辞）。
- **根因。** 在 v1 上，没有任何东西告诉 agent 这项变更。提示词笼统地要求 "changes in segment definitions that limit comparison across years"，阅读员的五个主题里不包括分部报告的变更，而且 v1 数据库把两个年份都放在当前的构成上，所以没有哪个数字看起来异常。
- **修复。** v1 上无：它的提示词是三次稳定性运行和对照实验的配置，并且有一个测试固定了它们的哈希。在 v2 上，范围是从数据库读取的，数据库里有两种构成，所以提示词点明了这项变更，两份 v2 报告都写出了它（D33）。
- **状态。** v1 上未修，已记录。这是本项目里最清楚的一个例子：一种确定性检查找不出来的错误（那些报告中的每个数字和引文都是对的），裁判也只是靠旁边的症状才发现了它。
- **证据。** `runs/final-v1-a/rubric_r2.json`、`runs/final-v1-b/rubric_r2.json`；`grep -n -i "segment" runs/final-v1-*/report.md`。

### DL-26. 较早的 v2 报告会被要求写股价部分

- **现象。** 在发生之前就发现了，当时正在加入股价：检查是用今天的数据库重建一次运行的范围的。v2 数据库加入股价表之后，`runs/final-v2-1c` 会被报告为缺两张表和一个部分。
- **根因。** 范围在四个地方由 `run.json` 加当前数据重建，而 `run.json` 没有写明这次运行有没有股价。
- **修复。** D43：`run.json` 记录 `share_prices`；`prompts.scope_of_run` 是唯一的重建点；没有该记录的运行视为没有股价。
- **状态。** 已修。之前的八次运行在重新计算的单元格和黄金事实上给出的结果与保存的结果完全一致。
- **证据。** `tests/test_deep_market.py::test_a_run_is_checked_with_the_scope_it_was_written_under`；`tests/test_deep_truth.py::test_a_report_without_the_share_price_tables_is_told_their_shape_and_never_a_value`。

### DL-27. 股价表合并之后，v2 数据库的重建测试失败

- **现象。** `tests/test_data_v2.py::test_database_rebuilds_from_the_tracked_extracts_without_network` 失败：提交的数据库比重建出来的多五个对象。
- **根因。** 该测试只用 `create_db` 重建数据库，再与仓库里的文件比较。加入股价表是第二步（`add_market_data`），而测试没有运行这一步。
- **修复。** 测试两步都运行，预期对象的列表里加入这五个市场对象，并新增一个测试，把 v2 数据库的市场对象与独立构建的（`data/v2/market.db`）比较。清单里也列出了它们。
- **状态。** 已修。`tests/test_data_v2.py` 和 `tests/test_market_v2.py`：84 个通过。

### DL-28. 溯源启发式把 "SPY" 和 "QQQ" 标了出来

- **现象。** `eval/price_v2_summary.md` 和 `eval/neg_v2_final_summary.md` 列出了 "with terms found in no source" 的运行：`spy`、`qqq`。
- **根因。** `known_text`（take-home 用来找来源从未提到的名称的启发式）从数据库读取公司、分部和地区的名称，不读股价表里的股票代码。
- **修复。** 当 `prices_daily.ticker` 这张表存在时，它也读取这一列。
- **状态。** 之后的运行已修。两个结果文件保留写入时的标记；没有任何得分依赖它们。
- **证据。** `tests/test_eval.py::test_known_text_reads_chunks_and_database_names`。

### DL-29. 年报表格中印出的股价在抽取出的文本里是乱的

- **现象。** 在查找各公司自己的总回报表时发现：抽取文本的表格行里，苹果 FY2026 10-K 的回购表把平均价格 317.45 美元读成了 "31745 ."，Alphabet FY2025 10-K 把 253.20 美元读成了 "$ 25320 ."，把 69,503 百万美元读成了 "$ 69503 ,"。
- **根因。** 这些表格里，PDF 文本层把小数点或逗号当作单独的字形来定位；take-home 的表格渲染（`label | value | value` 这样的行）把数字连起来，把标点留在了后面。同一页的正文文本也在同一个文本块里，那里的数字是完整的（"$ 317.45"）。
- **修复。** 无。报告的股价取自数据库的价格表，从不取自年报文本，提示词写明年报不印股价序列。
- **状态。** 未修，已记录。关于平均回购价格的回答有可能引用到乱掉的那一行。

### DL-30. 没有子 agent 时，第一版 v2 草稿在每个表格行里引用证据都不带方括号

- **现象。** `abl-v2-prices-single`：第一次 `write_file` 之后的检查报告了 910 个问题，"no evidence id after this figure"，针对的是 `| FY2019 | 260.2 | ... | E001 |` 这样的行。
- **根因。** agent 把编号写成了 `E001`，而格式是 `[E001]`。在多 agent 模式里，表格由分析师给出，编号带方括号，主 agent 照抄。
- **后来怎样。** agent 用 `revise_report` 改了一行，看到数量降到 906，写道 "The bracketed evidence ids work. I'll rewrite the file with bracketed ids in every table"，然后重写了报告：干净。
- **状态。** 未做改动。它被记录为循环内的检查决定了结果的一个案例：第一版草稿的数字是对的，却无法核实。
- **证据。** `runs/abl-v2-prices-single/run.json`（`check_report_calls`）、`runs/abl-v2-prices-single/transcripts/lead.json`。

### DL-31. 公式的系数被当成数字来检查

- **现象。** `final-v2-prices-b`，第一版草稿："the cited evidence neither contains this figure nor produces it"，数字是 "100 x"，在 "Total return = 100 x (adjusted close at year end / ...)" 这句话里。
- **根因。** 检查的数字模式把 "100 x" 读成了倍数，和 "8.33x" 一样。
- **修复。** 为 `100 x (` 加了一个屏蔽：百分比公式的系数不是数据里的数字。作为倍数的 "100x" 仍然会被检查。
- **状态。** 已修。Deep Agent 已保存的各次运行的计数没有变化（它们的最终报告里已经没有这句话）。`abl-v1-oldloop` 那一行当时还是从它的 `run.json` 读的；重新计算之后（D46），它是 408 个数字中的 407 个，而不是 414 个中的 413 个，少了六个公式系数。
- **证据。** `tests/test_deep_checks.py::test_the_factor_of_a_formula_is_not_a_figure_to_check`。

### DL-32. 两次运行被标上"有未提交的改动"，原因是它们从未导入的一个文件

- **现象。** `runs/final-v2-prices-a/run.json` 和 `-b`：`"git_dirty_app": true`，而两次运行都是在干净的工作树上、从提交 `1a4eb0d` 启动的。
- **根因。** 标记（`code_version`）是在写 `run.json` 时取的，也就是在运行结束时。这两次运行进行期间，`app/eval.py` 被编辑过（DL-28）。报告运行并不导入那个模块。
- **修复。** 标记改为在运行开始时取。
- **状态。** 之后的运行已修。对这两次，配置由提示词哈希（`2a704157a04667a4`，两次相同）确定，代码由提交 `1a4eb0d` 确定；报告运行加载的模块在它开始和结束之间没有被改动。`dev04-v2`、`final-v2-1` 和 `final-v2-1c` 带着这个标记是出于相反的原因：它们是在 Phase 3 期间、该阶段的提交之前运行的。

### DL-33. 一个 v2 回答说了 "the ten 10-K filings"

- **现象。** `eval/neg_v2_run1_results.json`，问题 n_001："...the ten 10-K filings I can search"。v2 语料库有十一份，系统提示词写的是 "the eleven 10-K filings"。
- **根因。** 是模型的，出现在第一次 v2 运行的一个回答里。在该问题之后的三次运行里没有再出现。
- **修复。** 无。
- **状态。** 未修，只观察到一次。拒答本身是正确的。
- **证据。** `eval/neg_v2_run1_results.json`；`eval/neg_v2_final_results.json`（每题三次运行）里没有这句话。

### DL-34. 要读的那份报告里有一段引文写成了 "gemini"：照抄了被拒核查给出的提示

- **现象。** `runs/final-v2-prices-b/report.md` 和 `runs/final-v1-a/report.md` 把 Alphabet FY2025 10-K 第 5 页引成了 "products - including seven with two billion users - use our gemini models."。年报印的是 "Today, all 15 of our half-billion-user products — including seven with two billion users — use our Gemini models."。两份报告都把这段引文算作逐字一致。是在把报告的中文版对照原文阅读时发现的。
- **根因。** 分三步，两次运行都一样。
  1. 抽取出的文本在行尾把这个复合词断开了（"half-billion-" 和 "user" 分在两行），所以阅读员那段正确的引文被判为不是逐字一致。
  2. 被拒的结果带有一条提示，即在该页上找到的、引文中连续词语的最长一段；阅读员的提示词要求它原样引用这一段。这条提示是用归一化后的词拼出来的：全小写，连字符也被换成普通的。
  3. 核查不区分大小写（沿用 take-home 的 `check_quotes.py` 的规则），所以照抄的那段通过了。
- **测量。** 复合词在行尾被断开（"cloud-" 和 "based"、"full-" 和 "stack"），在有引文工具的 17 次运行中的 14 次里让正确的引文不通过。这 17 次运行的 3,378 次 `verify_quote` 调用中有 52 次被判为不是逐字一致，这 52 次里有 32 次除了这种断行之外是正确的。每一次都多花一次调用，引文也常常因此变短。还有一次“在另一页”的判定因为同样的原因判错了（`final-v2-1c`，E180：那段话就在所引的第 6 页上，那里 "industry-" 和 "wide" 分在两行）。
- **修复。** 两处改动。
  1. 提示改为按年报原样的字母给出（`QuoteIndex._closest`）。
  2. 核查把在行尾断开的复合词也读成一个词（D46）。那 32 段引文和上面那句话现在都能通过。全部二十次运行用新的文件名重新评估了一遍：有三行变了，其中 `abl-v1-oldloop-raised` 的引文从 70 段中的 64 段变成 65 段，`abl-v2-oldloop-raised` 从 73 段中的 63 段变成 64 段。
- **状态。** 已修，还有一件事未解决：核查仍然不区分大小写。已保存的报告里、能在对应年报中找到的 1,101 段引文中，只有这一段与年报的大小写不同，出现在这两份报告里；两份报告保持写出时的样子。
- **证据。** `runs/final-v2-prices-b/evidence.jsonl`：E402（被拒，带提示）和 E499（提示本身，通过）；`runs/final-v1-a/evidence.jsonl`：E056 和 E183；`tests/test_deep_tools.py::test_reworded_quote_is_rejected_with_the_closest_run`、`::test_a_compound_word_broken_at_a_line_end_is_read_as_the_filing_prints_it`、`::test_the_sentence_that_was_rejected_in_two_runs_is_verbatim_on_its_page` 以及它们之间的三个测试；`eval/deep_agent_runs_r2_q2.md` 对照 `eval/deep_agent_runs_r2.md`。
