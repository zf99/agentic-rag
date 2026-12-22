**这是 `README.md` 里 "Research report (Deep Agent)" 一节的中文版。**

## 研究报告（Deep Agent）

第二个入口用 Deep Agent（基于 LangGraph 的 LangChain `deepagents`）撰写关于苹果、微软和 Alphabet 的股票研究报告：
一个负责计划和委派的主 agent，以及三种子 agent（SQL 分析师、年报阅读员、事实核查员）。
上面的问答 agent、API 和 UI 都没有改动。学习文档是
`docs/deep_agent_walkthrough.md`。

```bash
.venv/bin/python -m app.deep.report --companies AAPL,MSFT,GOOGL --data v2      # about 4 minutes, about CNY 2
.venv/bin/python -m app.deep.report --companies AAPL,MSFT,GOOGL --data v1      # the take-home data: about CNY 1.1
.venv/bin/python -m app.deep.report --companies MSFT --data v2 --run-id my-msft
```

| 选项 | 含义 |
|---|---|
| `--data v1` 或 `v2` | v1：take-home（笔试项目）的数据（FY2023 到 FY2025，六份年报）。v2：FY2019 到 FY2026，十一份年报，现金流，股价到 2026-12-21 |
| `--mode isolated`（默认）、`fork`、`single` | 有自己上下文的子 agent；继承主 agent 对话的子 agent；没有子 agent（成本约为五分之一，读得少得多，没有独立的事实核查） |
| `--no-prices` | 不含股价部分的 v2（早先那些 v2 报告的配置） |
| `--request "..."` | 传给主 agent 的额外请求 |
| `--continue-from runs/<id>` | 从同一范围的另一次运行结束时的状态继续 |
| `--max-tokens`, `--max-minutes`, `--max-task-calls` | 预算；用完其中任何一个时，报告会用已收集的证据收尾，并标记为 INCOMPLETE |

它需要 `DEEPSEEK_API_KEY` 和 `OPENAI_API_KEY`（查询 embedding（向量），总共几美分）。
数据之外的股票代码会在任何模型调用之前被拒绝。agent 只有只读的数据
工具，只能在 `runs/<run_id>/` 内写入，没有 shell，也从不联网。

**去哪里看**

| 内容 | 位置 |
|---|---|
| 报告 | `runs/<run_id>/report.md`。该读的那份：`runs/final-v2-prices-b/report.md`（中文：`docs/zh/report_final-v2-prices-b.md`） |
| 每个数字和引文背后的证据 | `runs/<run_id>/evidence.jsonl`：报告里引用的编号 `[E012]` |
| 每个子 agent 发现了什么 | `runs/<run_id>/notes/` |
| 每个 agent 和每次子 agent 调用的 token、时间和成本 | `runs/<run_id>/usage.json`；`.venv/bin/python scripts/describe_run.py runs/<run_id>` 把这次运行讲成一个故事 |
| trace | `.venv/bin/mlflow ui --backend-store-uri sqlite:///mlflow.db`，然后 Experiments、`deep_agent_reports`、Traces（存储在本地，不在仓库里） |
| 一次运行的评估 | `.venv/bin/python scripts/evaluate_report.py runs/<run_id> --judge` |
| 所有运行放在一张表里 | `eval/deep_agent_runs_r2_q2.md`、`eval/deep_agent_cost_and_depth.md` |
| 稳定性 | `eval/stability_v1.md`（三次运行）、`eval/stability_v2.md`（两次运行） |
| 问答 agent 的回归、反例、股价问题 | `eval/phase4_regression_table.md`、`eval/neg_v1_final_summary.md`、`eval/neg_v2_final_summary.md`、`eval/price_v2_summary.md` |
| 进展、决定、问题 | `docs/progress.md`、`docs/decisions.md`（D18 到 D46）、`docs/deep_agent_debug_log.md` |
| 这些文档和这份报告的中文版 | `docs/zh/` |

**结果**（细节见 walkthrough 的第 7 节）。最终的 v2 报告，两次运行：1,176 个和 1,132 个数字
中的每一个都在它所引用的查询结果里；44 条中的 44 条和 64 条中的 64 条
引文逐字出现在所引用的页面上；931 个单元格中的 931 个都等于由单独的代码从数据库重新计算的值，
两次运行都是如此，且两次之间一致；黄金题集中的 20 条事实里 20 条
吻合；评分标准裁判通过 7 条标准中的 7 条。股价部分
只做描述：不给出涨跌的原因，也不做预测。
