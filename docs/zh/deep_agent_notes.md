# Deep Agent 面试笔记：约束该放在 prompt 还是代码里

这一篇只讲 Deep Agent，不讲 take-home 的问答 agent。

所有数字都是在这个分支上量的，可以照着它指的文件复核：
`runs/<id>/transcripts/lead.json`、`runs/<id>/run.json`、`runs/<id>/usage.json`。
这篇是从 `docs/decisions.md` 的 **D47** 延伸出来的（中文在
`docs/zh/decisions_D18_D47.md`）。英文版是 `docs/deep_agent_notes.md`。

---

## 0. 一句话主张

**不是所有 prompt 里的要求都该升级成代码强制。** 我有一个反例，而且是量过的。

这句话反直觉 —— 常识是「能在代码里保证的，就别靠模型自觉」。我这里的情况是：
强制不出来，强制出来的是反的，而且强制会把做对的行为打成做错。

---

## 1. 事实：`write_todos` 的约束是怎么被破坏的

### 背景

lead 的 prompt 第 1 条（`app/deep/prompts.py:411`）：

> In your first turn, call write_todos (one item per step below) **together with** every
> independent `task` call: one financial_analyst call per company, and one filing_reader
> call per filing. Later, update the todo list only in the same turn as another tool call,
> **never in a turn of its own: every turn sends your whole context again.**

两条要求：第一轮要有计划；之后不许单独为了改 todo 发一轮。

### 实测（18 次有 lead 的跑，另有 3 次 old-loop 消融没有 lead）

| 项 | 结果 |
|---|---|
| 第一轮调了 `write_todos` | **18 / 18** |
| 只调 `write_todos`、没有别的工具的轮次 | **13 轮，分布在 8 次跑里** |

统计来源：`runs/<id>/transcripts/lead.json`，每条 assistant 消息的 `tool_calls` 列表。

### 13 轮分成互不相干的两类

**第一类：7 轮，最早的两次跑（`dev01-v1-aapl` 3 轮、`dev02-v1` 4 轮）。**
模型把 "together with" 读成了「然后」。它自己的原话，`dev02-v1` 第 1 轮：

> I'll start by planning the work, **then** launch all independent calls in one turn.

它懂「那些 task 要一起发」—— 第 2 轮确实一口气发了 10 个。它只是把 `write_todos`
摘出去当前置步骤了。`dev03-v2-msft` 起读对了：

> I'll start by setting up the todo list and launching all independent subagent calls
> **together**.

**同一句 prompt，一字未改**（b4cab14 / b36583e / 1a4eb0d 三个提交里逐字相同，
1a4eb0d 只多了 `{market_call}` 占位符）。所以是同一句话的两种读法，不是改动造成的。
`dev02-v1` 之后 16 次跑没再出现。

**第二类：6 轮，每次跑一轮，位置都是倒数第二轮，内容都是把清单全标完成。**
prompt 第 4 条要求「在修掉问题的 `revise_report` 同一轮里标记完成」，但新的检查结果
正是那次调用的返回带回来的 —— 同轮标记等于宣布一个自己还不知道的结果。
`dev03-v2-msft` 把话说明白了：

> The report reads correctly after all fixes. Marking the work complete.

**先确认，再标记。模型做的是对的，prompt 那条要求本身不自洽。**

---

## 2. 为什么不加代码强制（三条，按这个顺序讲）

### (a) `tool_choice` 表达不了这条规则

能说的只有四种：`auto` / `none` / `required`（必须调点什么，不管哪个）/
`{"type":"function","function":{"name":"write_todos"}}`（这轮就调这一个）。

最后一种是排他的。而我的要求是「`write_todos` **和** 16 个 `task` 在同一条消息里」——
这是个关于**组合**的约束，上面四种没有一种能表达。

**一旦钉死，就恰好禁掉了规则本身要求的那 16 个并行调用。手段和目的互斥。**

这条最硬，因为它不是「我觉得没必要」，是「用了会错」。

### (b) 事后校验 + 打回，会打回做对的那一方

唯一能表达组合约束的办法是：让它自由输出，检查返回的 `tool_calls` 里有没有
`write_todos`，没有就塞一条 HumanMessage 让它重答（复用现有的
`MAX_SEND_BACKS` / `run.sent_back` 机制）。

但这会打回第二类 —— 而第二类的行为是对的。在那里满足指令的唯一办法，是提前声明一个
还没拿到的结果。**加拦截 = 逼它说谎。**

### (c) 第一类已经自己消失了

`dev02-v1` 之后 16 次跑没再出现。针对它的强制是一段**永远不执行的代码**，但永远要被
阅读、维护、解释。

### 附带：`tool_choice` 在这里本来就不可靠

`app/deep/limits.py:176` 的注释是实测记录：

```python
if message is not None and message.tool_calls:    # tool_choice="none" was not honoured
    message.tool_calls = []
```

设了 `tool_choice="none"`，DeepSeek 照样吐 tool_calls，得在代码里手动抹掉。
**真正硬的那一层不在 API 参数，在自己的后处理里。**

这个细节在面试里当可信度锚点用 —— 一听就知道是真跑过的。

---

## 3. 成本：**别拿它当主理由**

| | 数 |
|---|---|
| 8 次相关跑合计 | 15.006 CNY |
| 13 个空轮约 | **0.280 CNY，占 1.9%** |
| lead 的 prompt 缓存命中率 | **75% – 97%** |

所以空轮不贵，**打回重答也不贵**（缓存命中高，重发 context 便宜）。

**成本论据两边都不成立。** 我一开始说过「拦截比违反更贵」，算完之后撤回了。

反噬在这里：如果理由真是「省 token」，那强制反而变得有吸引力 —— 对方接一句
「那你花 2% 去拦，不是赚吗」就没话说了。

口径：每轮的数是 lead 成本 ÷ 模型调用次数。`usage.json` 只存每个 agent 的合计，
不是每次调用，所以这是平均值，不是那几轮的实际成本。**这个限制要主动说。**

---

## 4. 诚实那一段（这段比结论值钱）

> 如果 prompt 没有冻结，我会改措辞而不是改框架：把 "together with every independent
> `task` call" 改成 "in the same assistant message as"，第 4 条改成在检查结果之后标记。
> 没改是因为 prompt 哈希（v1 `01c82f268a0a2e73`，v2 `6745ef67376928dc`）记在每个
> `run.json` 里，要保住 D40 / D45 的对比就得把 18 次跑全部重做。
>
> **冻结是理由，不是判断现在的措辞是对的。**

两种说法差别很大：「我们权衡后认为不需要修」是找补；「我知道该怎么修，但重跑的代价更高，
所以留着并写明」是交代真实处境。后者更可信，而且顺带说明你**有**冻结基线这个实践。

---

## 5. fan-out 的设计（第二个可讲的点）

### 第 1 轮实际发了什么（`final-v2-prices-b`，trace `tr-bf5e1a32…`）

17 个 tool call = **1 个 `write_todos` + 16 个 `task`**。

注意：不是 16 个工具，是**同一个工具 `task` 调了 16 次**，参数不同。

```
 1. write_todos
 2-4.  financial_analyst   AAPL / MSFT / GOOGL
 5.    financial_analyst   Comparison task: all companies
 6.    financial_analyst   Market task: share prices and earnings releases
 7-17. filing_reader       11 份年报各一个
```

### 拆分不是模型想的，是 `scope` 算的

```
analyst 数 = 公司数 + (有对比 ? 1 : 0) + (有股价 ? 1 : 0)
reader  数 = 年报份数
```

18 次跑零偏差：

| 配置 | analyst / reader | 合计 |
|---|---|---|
| v1，3 公司 6 年报 | 4 / 6 | 10 |
| v2，3 公司 11 年报 | 4 / 11 | 15 |
| v2 + 股价 | 5 / 11 | 16 |
| 只做 MSFT，4 年报 | 1 / 4 | 5 |
| 只做 AAPL + 股价 | 2 / 4 | 6 |
| 只做 AAPL，2 年报 | 1 / 2 | 3 |

同配置的三次跑（`final-v1-a/b/c`）拆得一模一样。

**骨架确定，内部自由**：模型决定的是每个 `filing_reader` 进去之后搜什么、读哪几页、
哪句值得 `verify_quote`；以及第 4 轮那次自己判断还缺东西、补发的一个 `task`。

### 并行收益（`final-v2-prices-b`）

| | 时间 |
|---|---|
| 17 个子 agent 串行相加 | 733.4 秒 ≈ 12.2 分钟 |
| 实际 | 236.5 秒 ≈ 3.9 分钟 |
| 倍数 | **3.1×** |

单个子 agent 最短 14.3 秒，最长 97.1 秒。

### 我主动拍平了一条依赖边 ← 这句要说

「横向对比」本来可以做成依赖前三家分析结果的**下游节点**。我给
`financial_analyst` 配了 `run_sql`，让它自己查库，于是它和前三个平级，不用等。

**不是题目里没有依赖，是我把 join 点收到了 lead 一个地方**（D27：lead 没有数据工具，
每个子 agent 只拿它最少需要的）。

别说「我的任务简单所以没依赖」—— 那是把设计特征说成能力缺失。

---

## 6. 分层原则：按可验证性，不按重要性

| 能不能算出来 | 能不能便宜地检查 | 做法 | 本项目的例子 |
|---|---|---|---|
| 能 | — | **别问模型，直接算** | todo 列表（scope 已知）；`--companies TSLA` 在任何 model call 之前就拒了 |
| 不能 | 能 | 让模型做，代码查 | `check_report` 核对每个数字和它引的 evidence id；`verify_quote` 核对引文逐字在该页 |
| 不能 | 不能 | 只能 prompt，然后**测** | 「不准写因果句」这类 |

中间那档才是 agent 工程的主战场，也是 Deep Agent 多花 6–8 倍成本买到的东西。

**很多「怎么让模型听话」的问题，正确答案是「这件事不该问模型」。**

注意这条原则不是教条：todo 列表是「能算出来，让模型发也没好处」所以可以直接塞；
fan-out 是「能算出来，但让模型发有别的好处」（结果要回到 lead 的 context，由它追加
补发），所以留着。**要看后面还有没有依赖。**

---

## 7. 多 agent 到底买到了什么（消融数据）

| | 数据 | 表格单元格 | 引文逐字核对 | rubric | 成本 CNY |
|---|---|---|---|---|---|
| 单循环（原限制） | v1 | 249/285 | 63/72 | 3/6 | 0.39（跑不完，被输出上限截断）|
| 单循环（放宽） | v1 | 285/285 | 64/70 | 5/6 | 0.44 |
| 单循环（放宽） | v2 | 870/870 | 63/73 | 5/6 | 0.71 |
| **Deep Agent** | v1 | 285/285 | 75/75 | 6/6 | 3.42 |
| **Deep Agent** | v2 | 870/870 | 93/93 | 6/6 | 4.29 |

**一个循环、没有子 agent，照样把所有表格数字算对了，花 1/6 到 1/8 的钱。**

多花的钱买到的是：每条引文都在原页上验过（93/93 对 63/73）、每个数字背后有
evidence id、读得更多（129 次检索对 27 次）、不自己编因果句（两个单循环报告都没过
这条 rubric）。

所以正确说法不是「复杂任务要用多 agent」，而是：

> 多 agent 的结构不是为了把活干完 —— 单循环也能干完。它是为了**让每一步可核查**。
> 我量过差价，是 6 到 8 倍，然后判断这个价钱值不值。

---

## 8. 生产环境怎么做（被追问时的答案）

### 原则

**模型回答「有哪些活」，代码回答「什么顺序」。** 模型没有全局视野，每轮只看得到自己
那点 context，不擅长调度。

### 静态 fan-out vs 动态 fan-out

| | 第二层有几个任务 | 例子 |
|---|---|---|
| 静态（我的） | 跑之前算得出 | 11 份年报 → 11 个 reader |
| 动态（真难点） | **取决于上一层结果** | 「读合同找出所有供应商，再逐个查」 |

动态 fan-out 拍不平。做法：**层内并行，层间由代码算**。

```
第 0 层并行 → 收结构化结果（不是散文）
    ↓
代码从结果算出第 1 层（不是让模型想）
    ↓
校验（查环、去重、上限、白名单）→ 第 1 层并行
```

两个要点：**结构化输出**（下一层不能靠解析散文）、**代码算下一层**（模型只负责
「找出了哪些」，不负责「所以派几个任务」）。再加个闸：下一层任务数要有上限。

### 部分失败才是真难点，不是排序

两种策略：快速失败（交易、下单）vs 降级继续（报告、分析）。
关键是**绝不能让下游在输入缺失时静默跑完**。

我实现的是降级继续，四处：

| 位置 | 做什么 |
|---|---|
| `limits.py:250` | 子 agent 崩溃 → `SUBAGENT_FAILED` ToolMessage，不抛异常 |
| `limits.py:236` | 预算不够 → `TASK_REFUSED`，让 lead 用手头的收尾 |
| `limits.py:111` | `run.incomplete` 汇总 |
| `report.py:136` | `finalise_report` 在报告顶部贴 INCOMPLETE 横幅，写明哪部分没做 |

**但要主动交代：21 次跑里 `failed_tasks` = 0、`refused_tasks` = 0，这条分支从没真实
触发过。** 两次被标 INCOMPLETE 的跑都是别的原因（`abl-v1-oldloop` 输出上限截断、
`final-v2-1` 报告没写出来就结束）。

> 降级代码是唯一一种「不主动触发就永远不知道对不对」的代码。正常路径每次跑都在验证，
> 失败路径不注入故障就一次都没验证过。

### 「互相卡住」的三种来源

| 来源 | 防法 |
|---|---|
| 计划里真的有环 | 校验时查出来直接拒绝，几毫秒 |
| 模型调度打转 | 硬上限 `max_task_calls = 40` → `TASK_REFUSED`；再加重复调用检测（问答 agent 有，D11）|
| 共享资源抢占 | **单一写入者**：子 agent 只能写 `/notes/**`，`/report.md` 只有 lead 能写，`revise_report` 还有 `write_lock` |

第三种最隐蔽 —— 它不报错，只是结果错。并行执行下，单一写入者比任何调度策略都重要。

### 数据动态变化要拆成两种

- **两次跑之间变**（出了新年报）：重算 `scope` 即可，不产生依赖问题。
- **一次跑之中变**：真问题 —— 第 3 个子 agent 和第 11 个看到的数不一致，报告自相矛盾
  且事后查不出来。

**答案是快照 + 版本钉死，这个我做了**：`data/v2/manifest.json` 每个文件记来源 URL、
下载时间、行数、起止日期、SHA-256；股价记了 cutoff `2026-12-21`；`run.json` 记
`git_commit` 和 `prompt_sha256`。

> 不要让 agent 读一个会变的东西，让它读一个被钉住的版本。

### 两样都有时还要加

幂等键、节点级重试（区分可重试/不可重试）、中间结果可寻址（断点续跑）、**故障注入测试**。

---

## 9. 读 trace 的坑（我自己踩过）

MLflow **每个工具调用各记一个 `tools` span**，不是每次 `ToolNode` 执行记一个。
所以 16 个并行 `task` 加旁边的 `write_todos` 会画成 **17 个同层 `tools` span**。

**不能用 span 时长或层级判轮次。** 我用「26ms 的壳装不下 54s 的子节点」推出是不同轮，
推错了。

正确读法：

- **一轮 = lead 那一层上的一个 `model` span + 跟着它的那些 `tools` span**
- `TodoListMiddleware.after_model` 每轮出现一次，标同一个边界
- 长 `tools` span 里面的 `model` span 深两层（在 `task` > `<子 agent>` 里），那是子
  agent 自己的循环，不是 lead 的轮次
- trace 对应到 run：`run.json` 里的 `mlflow.trace_id`

---

## 10. 口述版（90 秒）

1. **抛反直觉的结论**：这里我**没有**加代码强制，尽管 prompt 里的要求被破坏了 13 次。
2. **给三条判据**：机制表达不了（钉死 `tool_choice` 会禁掉要并行的 16 个 task）；
   拦截会把做对的打成做错（模型等检查结果再标完成是对的）；剩下那类已经不再发生。
3. **插可信度锚点**：`tool_choice="none"` DeepSeek 都不遵守，得自己抹 `tool_calls`。
4. **落到分层表**：能算的别问模型，能查的让模型做代码查，都不能的只能 prompt 然后测。
5. **交代短板**：降级路径写了但 0 次触发，只过了单元测试。

**判据可以带走复用**：违反过吗？违反的代价大吗？强制手段的语义和要求本身冲突吗？
这三条在我这里分别是「有，13 次」「不大，1.9%」「冲突」。

---

## 11. 还没做、被问到要承认的

- 故障注入：降级路径没有真实验证过。
- `tests/deep_fakes.py` 的 scripted model 到底覆盖了子 agent 崩溃这条分支没有 ——
  **讲之前先确认**，别凭印象说。
- 「13 个空轮」这条观察没有单独的 DL 编号（`docs/deep_agent_debug_log.md` 的 DL 序列
  到 DL-34），现在只写在 D47 的 **Seen.** 里。
