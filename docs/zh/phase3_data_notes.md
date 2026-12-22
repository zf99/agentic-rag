# Phase 3 数据笔记：v2 数据集

写于 2026-12-22。下面的内容都是在那一次会话中测量或读取的；无法核对的地方，文中会直接说明。

## 1. 构建了什么

`data/v2/` 是紧挨着 take-home（笔试项目）v1 数据的第二个数据集。v1 没有改动：
`data/financials.db` 和 `data/pdfs/` 里的六份 PDF 仍然是原来的 SHA-256 哈希
（哈希固定在 `tests/test_data_v2.py` 里）。

| | v1 | v2 |
|---|---|---|
| 10-K PDF | 6 份（FY2024、FY2025） | 11 份（FY2023 至 FY2026；Alphabet 到 FY2025） |
| 利润表、资产负债表 | FY2023 至 FY2025 | FY2019 至 FY2026（Alphabet 到 FY2025） |
| 现金流量表 | 无 | `cash_flows` 表和 `free_cash_flow` 视图，年份相同 |
| 分部和地区收入 | FY2023 至 FY2025 | FY2021 至 FY2026（Alphabet 到 FY2025），每行带文件和页码 |
| 微软较早的分部构成 | 无 | `segment_revenue_prior_basis`，FY2021 至 FY2024 |
| 来源记录 | 无 | `data_sources`、`value_provenance`、`verified_values` |

主要结果：

- 529 个报表数值（23 个公司年度 x 23 个字段）。359 个在语料库的某页 10-K 上得到确认，153 个来自 XBRL（语料库中没有任何年报印出这些年份），17 个为 NULL，并记录了原因。
- 916 次页面检查：构建过程从每份印出该数字的年报里把数字读回来。913 次与数据库相等。其余 3 次是一处已知的重述（微软的折旧行，见 7.5 节）。
- 没有任何 XBRL 数值与语料库中的 10-K 页面不一致。
- 在 FY2023 至 FY2025 重叠的 693 个单元格里，v2 与 v1 完全相同。
- 每个分部、地区和旧口径合计都精确等于合并收入，一美元不差。

## 2. 重建命令

```bash
# Everything, offline: verifies v1, rebuilds the database, rewrites the manifest (about 2 seconds
# when the extraction check is cached, about 3.5 minutes when it is not).
.venv/bin/python scripts/prepare_data_v2.py --skip-download

# The same with 6 SEC requests: re-checks EDGAR and refreshes companyfacts.
# Needs SEC_USER_AGENT in .env. Renders only PDFs that are missing.
.venv/bin/python scripts/prepare_data_v2.py

# Only the database, from the tracked extracts and the PDFs (about 1.3 seconds).
.venv/bin/python scripts/build_sqlite_v2.py

# The tests (36 tests, about 2 seconds, no network).
.venv/bin/python -m pytest tests/test_data_v2.py -q

# What the extractor finds in any PDF or directory.
.venv/bin/python scripts/check_extraction.py data/v2/pdfs
```

`prepare_data_v2.py` 用三种方式运行过：连续离线运行两次（第二次之后，`data/v2`、`data/pdfs` 和 `data/financials.db` 下的全部 53 个文件字节完全一致）；联网运行一次（6 次请求）；在空的临时目录里联网运行一次（9 次请求，五份 PDF 重新渲染）。临时目录里的构建得到逐字节相同的数据库、相同的提取结果，重新渲染出的 PDF 在每一页上的文本都与这里保留的 PDF 相同。

## 3. 文件

| 路径 | 是否纳入 git | 内容 |
|---|---|---|
| `data/v2/pdfs/`（11 份 PDF） | 是 | 语料库 |
| `data/v2/pdfs_alt/`（3 份 PDF，README） | 是 | 所有者的 FY2023 浏览器打印件，未使用 |
| `data/v2/financials.db` | 是 | 数据库 |
| `data/v2/xbrl_extract/<TICKER>_facts.json` | 是 | 构建所需 companyfacts 数据的精简副本（180 KB、197 KB、117 KB） |
| `data/v2/manifest.json` | 是 | 每个产物的来源 URL、下载时间、SHA-256 和页数 |
| `data/v2/edgar_10k_filings.json` | 是 | EDGAR submissions API 列出的内容，以及对语料库的确认 |
| `data/v2/extraction_check.json` | 是 | `app/tools/pdf_tool.py` 从每份 PDF 提取出的内容 |
| `data/v2/xbrl_raw/`、`data/v2/html_raw/` | 否（git 忽略） | 完整的 companyfacts 和 submissions JSON，年报 HTML |
| `scripts/prepare_data_v2.py` | | 编排所有步骤 |
| `scripts/build_sqlite_v2.py` | | 构建并检查数据库 |
| `scripts/curated_v2.py` | | 手工整理的数字、标签、行标签、页码映射 |
| `scripts/filings_v2.py` | | 十一份年报、EDGAR 确认、下载和渲染 |
| `scripts/xbrl_extract.py` | | companyfacts 下载和精简提取 |
| `scripts/filing_pages.py` | | 把一页 PDF 读成表格行 |
| `scripts/check_extraction.py` | | 用项目的提取器处理 PDF |
| `scripts/sec_http.py` | | SEC 会话：声明的 User-Agent、速率限制、主机白名单 |
| `tests/test_data_v2.py` | | 36 个测试 |

改动的已有文件：`scripts/download_filings.py` 和 `scripts/download_xbrl.py` 通过 `sec_http.sec_headers()` 从 `SEC_USER_AGENT` 取 User-Agent，不再用写死的那个。`download_and_render_filings` 新增了可选参数 `filings=`。其余都没有改，`scripts/prepare_data.py` 仍然照常导入和运行。

## 4. 年报

### 4.1 语料库

| 文件 | 期末 | 提交日 | Accession | 来源 | 页数 | Items 1 / 1A / 1B / 7 / 7A / 8 的起始页 | 文本块 |
|---|---|---|---|---|---|---|---|
| `AAPL_FY2023_10-K.pdf` | 2023-09-30 | 2023-11-03 | `0000320193-23-000106` | playwright-render | 58 | 3 / 7 / 19 / 22 / 28 / 28 | 78 |
| `AAPL_FY2024_10-K.pdf` | 2024-09-28 | 2024-11-01 | `0000320193-24-000123` | copied-from-v1 | 59 | 3 / 7 / 19 / 23 / 29 / 29 | 78 |
| `AAPL_FY2025_10-K.pdf` | 2025-09-27 | 2025-10-31 | `0000320193-25-000079` | copied-from-v1 | 58 | 4 / 7 / 19 / 22 / 28 / 29 | 80 |
| `AAPL_FY2026_10-K.pdf` | 2026-09-26 | 2026-11-03 | `0000320193-26-000026` | playwright-render | 64 | 4 / 8 / 23 / 26 / 32 / 33 | 88 |
| `GOOGL_FY2023_10-K.pdf` | 2023-12-31 | 2024-01-31 | `0001652044-24-000022` | playwright-render | 92 | 5 / 12 / 26 / 29 / 46 / 47 | 116 |
| `GOOGL_FY2024_10-K.pdf` | 2024-12-31 | 2025-02-05 | `0001652044-25-000014` | copied-from-v1 | 98 | 5 / 12 / 28 / 32 / 48 / 51 | 119 |
| `GOOGL_FY2025_10-K.pdf` | 2025-12-31 | 2026-02-05 | `0001652044-26-000018` | copied-from-v1 | 98 | 4 / 9 / 26 / 29 / 44 / 46 | 123 |
| `MSFT_FY2023_10-K.pdf` | 2023-06-30 | 2023-07-27 | `0000950170-23-035122` | playwright-render | 94 | 3 / 20 / 32 / 34 / 48 / 49 | 118 |
| `MSFT_FY2024_10-K.pdf` | 2024-06-30 | 2024-07-30 | `0000950170-24-087843` | copied-from-v1 | 109 | 3 / 20 / 35 / 39 / 54 / 55 | 126 |
| `MSFT_FY2025_10-K.pdf` | 2025-06-30 | 2025-07-30 | `0000950170-25-100235` | copied-from-v1 | 94 | 3 / 16 / 29 / 33 / 47 / 47 | 113 |
| `MSFT_FY2026_10-K.pdf` | 2026-06-30 | 2026-07-29 | `0001193125-26-323660` | playwright-render | 96 | 3 / 14 / 29 / 33 / 47 / 48 | 116 |

共 920 页、1,155 个文本块。六份 v1 年报合计 639 个文本块，即 `data/index/meta.json` 中记录的 `chunk_count`。

- 六份 v1 文件是复制来的（`shutil.copy2`）；它们的 SHA-256 哈希与 v1 的哈希相同。
- 五份新文件于 2026-12-22 的 05:10:22Z 至 05:10:25Z 之间用 Playwright 1.66.1 和 Chromium 161.0.8219.4 渲染，所用 HTML 在 05:09:54Z 至 05:10:01Z 之间下载。HTML 的 SHA-256 在 manifest 里。
- 来源 URL 遵循同一个模式：
  `https://www.sec.gov/Archives/edgar/data/<10-digit CIK>/<accession without dashes>/<document>`，
  文档名为 `aapl-20230930.htm`、`aapl-20240928.htm`、`aapl-20250927.htm`、
  `aapl-20260926.htm`、`goog-20231231.htm`、`goog-20241231.htm`、`goog-20251231.htm`、
  `msft-20230630.htm`、`msft-20240630.htm`、`msft-20250630.htm`、`msft-20260630.htm`。
  完整 URL 在 `data/v2/manifest.json` 里。
- v1 文件没有下载记录。它们从仓库的第一次提交（2026-11-02）起就在仓库里，PDF 元数据显示是 Chromium、Skia/PDF m145，创建于 2026-03-21。manifest 里它们的 `downloaded_at: null`，并说明了原因。

### 4.2 EDGAR 确认

来源：`https://data.sec.gov/submissions/CIK<cik>.json`，CIK 为 0000320193（苹果）、
0000789019（微软）和 0001652044（Alphabet），最后一次获取时间为 2026-12-22T06:09:49Z 至
06:09:50Z。`scripts/filings_v2.confirm_on_edgar` 把十一份年报的 accession、报告日期、提交日期、表单类型和主文档与该 API 逐项比较，任何一项不同就失败。十一份全部一致。

- **苹果 FY2026**：截至 2026-09-26 的 10-K，提交于 2026-11-03，accession
  `0000320193-26-000026`。它是 EDGAR 上苹果最新的年度报告。
- **微软 FY2026**：截至 2026-06-30 的 10-K，提交于 2026-07-29，accession
  `0001193125-26-323660`。它是微软最新的一份。它的 accession 前缀与更早的年份（`0000950170`）不同。前缀标识的是提交年报的机构，不是公司；EDGAR 把这份年报列在微软的 CIK 下，报告日期符合预期。
- **Alphabet FY2026：尚未提交。** 截至 2026-12-22T06:09:50Z，EDGAR 上最新的年度报告是截至 2025-12-31 的 10-K，提交于 2026-02-05
  （`0001652044-26-000018`）。没有任何 10-K、10-K/A 或 10-KT 的报告日期是 2026-12-31，Alphabet 最新的任何类型文件是 2026-12-17 提交的 Form 4。Alphabet 的财年在 12 月 31 日结束，它最近三份 10-K 都在 1 月 31 日至 2 月 5 日之间提交，所以 FY2026 的 10-K 应该在 2027 年 2 月初出现。在此之前，每张表里 Alphabet 都比另外两家少一年。它出现时，`prepare_data_v2.py` 会停下来，并提示把它加进 `filings_v2.V2_FILINGS`。

这项检查的局限：API 的 "recent" 块只保存每家公司最近约 1,000 份任何类型的文件。对 Alphabet 来说，这只回溯到 2023-11-03，所以只列出了它最近的三份 10-K。这已覆盖语料库。

## 5. FY2023 PDF：浏览器打印还是 Playwright 渲染

所有者曾在桌面浏览器里把三份 FY2023 10-K 打印成 PDF（Chrome 158，
2026-12-22 04:34 至 04:36 UTC）。同样三份年报也用 `scripts/download_filings.py` 的流程渲染了一遍（从 EDGAR 取 HTML、内联图片、去掉强制分页、无头 Chromium、相同的 PDF 选项）。两组文件都用 `scripts/check_extraction.py` 经过了项目的提取器。

| | AAPL 打印 / 渲染 | GOOGL 打印 / 渲染 | MSFT 打印 / 渲染 |
|---|---|---|---|
| 页数 | 74 / 58 | 135 / 92 | 117 / 94 |
| Items 1、1A、1B、7、7A、8 的起始页 | 4, 10, 26, 31, 38, 39 / 3, 7, 19, 22, 28, 28 | 6, 18, 42, 48, 69, 72 / 5, 12, 26, 29, 46, 47 | 6, 25, 39, 42, 59, 60 / 3, 20, 32, 34, 48, 49 |
| 样板文字键 | 3 / 1 | 4 / 2 | 5 / 4 |
| 文本块 | 78 / 78 | 119 / 116 | 120 / 118 |
| 文本块内的打印页眉页脚行 | 174 / 0 | 327 / 0 | 312 / 0 |
| 含这类行的文本块 | 62 / 0 | 98 / 0 | 109 / 0 |
| 文本块内的表格行 | 379 / 381 | 617 / 589 | 661 / 664 |
| 文件大小 | 2.6 MB / 0.73 MB | 4.3 MB / 1.44 MB | 9.6 MB / 1.44 MB |

这些数字说明：

- 两个版本都能用：六个 Item 标题在两者中都找到了，数字读出来也一样。三份渲染件中的 15 页利润表、资产负债表、现金流量表、分部和地区页共有 362 个带数字的行；其中 350 行在浏览器打印件里有相同的标签和相同的数字。其余 12 行是换行位置不同的标签（例如 "and 7,464"）和页面附属内容（页脚、页码、脚注标记）。
- 浏览器打印会在每一页加上页眉和页脚：打印时间、文档标题、来源 URL，以及类似 `12/74` 的计数。提取器只会删除含有字母的重复行。标题和 URL 被删除。打印时间和计数不含字母，会留下来：有 174、327 和 312 个这样的行最终进入文本块（文本块相互重叠，所以一页的页眉可能被算两次），分别占全部文本块的 79%、82% 和 91%。每一个都是进入向量化和引用文本的噪声。
- 对微软来说，打印出的标题就是字符串 `10-K`。它成了一个样板文字键，年报正文里 6 行内容恰好是 `10-K` 的行也一并被删掉了。
- 打印件保留了年报 HTML 强制的分页；Playwright 流程用样式覆盖（`download_filings.py` 里的 `OVERRIDE_CSS`）去掉了这些分页。三份打印件中分别有 7、25 和 1 页只有浏览器的页眉和页脚，另有 20、30 和 37 页结束在页面上部四分之三之内（渲染件中为 8、6 和 1）。所以它们的页码与另外八份年报没有可比性（同一份微软年报，117 页对 94 页）。纸张大小和正文字号在两者中相同。

**选择：Playwright 渲染件。** 它们在 `data/v2/pdfs/` 里。三份浏览器打印件用 `git mv` 移到了 `data/v2/pdfs_alt/`，并附有一份重复这张表的 README。没有任何代码读取那个目录。

### 5.1 对照：Chromium 版本会移动分页位置

六份 v1 PDF 是用 Chromium 145（`Skia/PDF m145`）制作的；这台机器上是 161。为了看这有没有影响，六份 v1 年报用 161 重新渲染，并与已提交的文件比较。

| 年报 | 已提交页数 | 重新渲染页数 | 文本相同的页数 |
|---|---|---|---|
| AAPL FY2024 | 59 | 59 | 57 |
| AAPL FY2025 | 58 | 58 | 52 |
| GOOGL FY2024 | 98 | 98 | 87 |
| GOOGL FY2025 | 98 | 99 | 76 |
| MSFT FY2024 | 109 | 109 | 109 |
| MSFT FY2025 | 94 | 94 | 94 |

六份中，两个版本包含的行和词完全相同；只有分页的位置不同。由此得到两个结论：

1. v1 PDF 只复制，不重新渲染。重新渲染会改变字节，进而改变索引签名，还会移动分页位置，因此黄金答案里引用的页码可能不再是承载那段文字的那一页。
2. 五份新 PDF 已提交。`prepare_data_v2.py` 只在 PDF 缺失时才渲染年报，而且如果被引用的数字不在它所属的页上，数据库构建就会失败，所以分页方式不同的渲染不可能悄悄混进来。用相同的 Chromium
   （161.0.8219.4）再渲染一次，五份文件的全部 404 页文本都相同。

## 6. 对十一份 PDF 的提取检查

4.1 节给出了页数、Item 起始页和文本块。此外，对每份 PDF：六个 Item 标题全部找到，且页码递增；没有打印页眉页脚行进入文本块；渲染出 341 至 695 个表格行（共 5,953 个）；最长的文本块是 4,544 至 4,558 个字符。

| 公司 | 目录页 | 样板文字键 |
|---|---|---|
| 苹果（4 份年报） | 3 | `Apple Inc. \| <year> Form 10-K \|` |
| Alphabet（3 份年报） | 3 | `Alphabet Inc.`、`Table of Contents` |
| 微软（4 份年报） | 2（FY2024：2 和 3） | `(In millions)`、`Item`、`PART I`、`PART II` |

值得了解的怪现象：

1. **`(In millions)` 在微软的全部四份年报里都是样板文字键，包括 v1 的两份。** 这一行出现在 94 页中的 29 页（FY2023）、109 页中的 32 页（FY2024）、94 页中的 28 页（FY2025）和 96 页中的 28 页（FY2026），正好在 30% 阈值上或略高于它（28、32、28、28 页）。大多数标题得以保留，因为位于已识别表格内的标题是从表格的单元格框里读出来的。被丢掉的标题：52 个中的 2 个、53 个中的 4 个、48 个中的 5 个和 49 个中的 5 个。`docs/decisions.md` 里的 D2 谈到这个遗留风险时说 "none observed on the six filings"（即：在六份年报上没有观察到）；对 v1 的两份微软年报来说，这并不准确。这是 `app/tools/pdf_tool.py` 里 v1 已有的行为，本任务没有碰它。没有修复。
2. 微软 FY2024 有两页目录；其余十份年报各有一页。
3. 在苹果 FY2023 和 FY2024 以及微软 FY2025 里，Item 7A 和 Item 8 从同一页开始。该页按设计在标题处切开。
4. 微软的报表在它四份年报中的三份里跨页（FY2023、FY2024 和 FY2026；例如 FY2026 的资产负债表在第 49 页和第 50 页）。`curated_v2.STATEMENT_PAGES` 里的页码映射列出了两页。
5. 微软把负数印成 `(44,477 )`，括号前有一个空格。`filing_pages.py` 把它读成 `(44,477)`。

## 7. 结构化数据

### 7.1 来源和选取规则

来源是 SEC companyfacts API，`https://data.sec.gov/api/xbrl/companyfacts/CIK<cik>.json`，
于 2026-12-22 下载，时间为 05:16:18Z（苹果）、05:16:19Z（微软）和 05:16:20Z
（Alphabet）。大约 06:10Z 的第二次下载返回了相同的字节，所以保留了第一次的快照及其下载时间。快照（磁盘上 7.8 MB、10.1 MB 和 6.6 MB）被 git 忽略。纳入 git 的精简提取只保留 38 个概念，且只保留来自 10-K 的、期间为 350 至 380 天或为年末余额的事实：
1,117、1,225 和 719 条。每份提取都记录了来源 URL、下载时间和响应的 SHA-256。数据库只用这些提取构建
（`test_database_rebuilds_from_the_tracked_extracts_without_network` 在屏蔽网络连接的情况下重建数据库，并逐行比较）。

选取规则是 v1 的，从 `scripts/build_sqlite.py` 导入，而不是复制：同样的概念列表；对每个字段和期间，取列表中第一个有 10-K 事实的概念，再取最晚的提交日期。`fiscal_year` 是 `period_end` 的年份。构建时会断言，这样得到的结果与 v1 自己的函数对同样事实给出的结果完全一致。

最晚提交规则在 8 个单元格里选中了重述后的数字。每一个都在 `value_provenance.note` 里记了更早的值：

| 单元格 | 存储值 | 更早的年报所述 |
|---|---|---|
| AAPL eps_basic / eps_diluted FY2019 | 2.99 / 2.97 | 11.97 / 11.89（2019-10-31 提交的 10-K） |
| GOOGL eps_basic / eps_diluted FY2020 | 2.96 / 2.93 | 59.15 / 58.61（2021-02-03 提交的 10-K） |
| GOOGL eps_basic / eps_diluted FY2021 | 5.69 / 5.61 | 113.88 / 112.20（2022-02-02 提交的 10-K） |
| GOOGL total_debt FY2023 | 13,000 | 14,862（2024-01-31 提交的 10-K；见 7.2） |
| MSFT total_debt FY2019 | 72,178 | 72,200（2019-08-01 提交的 10-K） |

每股数据的重述倍数为 4（苹果）和 20（Alphabet）。语料库里没有任何年报解释这一点：在十一份 PDF 中检索 "stock split" 和 "-for-one"，只找到苹果关于股份奖励按一比一结算的那句话。所以存储的注释只写了比例，没有写原因。

### 7.2 对普通规则的偏离

普通规则对 FY2023 至 FY2025 有效。对更早的年份，它在三个地方悄悄改变了一列的含义，另有一个值处于不同的股份口径。每处偏离都在 `curated_v2.py` 里声明，由构建检查，并写入 `data_sources` 和 `value_provenance`。

| 单元格 | 普通规则给出 | 存储值 | 原因 |
|---|---|---|---|
| AAPL `total_debt` FY2019-FY2021 | `LongTermDebtNoncurrent`: 91,807 / 98,667 / 109,106 | `LongTermDebtCurrent + LongTermDebtNoncurrent`: 102,067 / 107,440 / 118,719 | companyfacts 里没有苹果 FY2019 至 FY2021 的 10-K 提供的 `LongTermDebt`（定期债务总额）事实；FY2022 及以后的事实从 FY2023 的 10-K 开始。退而求其次的是单独的非流动部分。这两者之和在 FY2022 至 FY2026 每一年都等于 `LongTermDebt`（由构建检查）。 |
| MSFT `total_operating_expenses` FY2019-FY2022 | 无事实（NULL） | 研发 + 销售和营销 + 一般和管理：39,974 / 43,978 / 45,940 / 52,237 | companyfacts 里没有微软 FY2019 至 FY2022 的 10-K 提供的 `OperatingExpenses` 事实；FY2023 及以后的事实从 FY2025 的 10-K 开始。这三行之和在 FY2023 至 FY2026 等于该标签，并且从 FY2019 起每一年都等于毛利减营业利润。 |
| GOOGL `total_debt` FY2019-FY2022 | `LongTermDebt`: 4,685 / 15,319 / 15,440 / 15,312 | 总债务减融资租赁：4,000 / 14,000 / 13,000 / 13,000 | 在 FY2023 的 10-K 里，Alphabet 的 `LongTermDebt` 事实是 "the aggregate future principal payments for long-term debt, including finance lease liabilities"（即：长期债务的未来本金支付总额，含融资租赁负债）（2023 年为 14,862，第 71-72 页；该合计的内联 XBRL 带有这个标签）。从 FY2024 的 10-K 起，这个事实是票据的面值（2023 年为 13,000），这也是 v1 在 FY2023 至 FY2025 存储的值。相减得到票据面值：FY2023 的 10-K 在第 71 页印出了 2022 和 2023 年的值（票据 13,000 和 13,000；融资租赁 2,142 和 1,746；总债务 15,142 和 14,746）。对 FY2019 至 FY2021，它只依赖这两个标签。 |
| GOOGL `eps_basic`、`eps_diluted` FY2019 | 49.59 / 49.16 | NULL | 从未重述到后来的股份口径：FY2020 和 FY2021 在 FY2022 的 10-K（2023-02-03 提交）里重述了；FY2019 在 FY2021 的 10-K 之后没有事实。如果按原样存储，EPS 一列会从 FY2019 到 FY2020 下降约 17 倍。 |

第二列的普通规则值是从同样的提取里读出来的；Alphabet 债务那一行的值还保存在 `value_provenance.note` 里。

### 7.3 标签和行标签：利润表和资产负债表

标签都是 us-gaap。行标签是年报自己的。页码在 7.6。

| 字段 | 苹果 | 微软 | Alphabet |
|---|---|---|---|
| revenue | `RevenueFromContractWithCustomerExcludingAssessedTax`, "Total net sales" | 同一标签, "Total revenue" | FY2019-FY2024 用同一标签，FY2025 用 `Revenues`, "Revenues" |
| cost_of_revenue | `CostOfGoodsAndServicesSold`, "Total cost of sales" | `CostOfGoodsAndServicesSold`, "Total cost of revenue" | `CostOfRevenue`, "Cost of revenues" |
| gross_profit | `GrossProfit`, "Gross margin" | `GrossProfit`, "Gross margin" | 未报告：NULL |
| research_and_development | `ResearchAndDevelopmentExpense`, "Research and development" | 同 | 同 |
| total_operating_expenses | `OperatingExpenses`, "Total operating expenses" | 见 7.2；分部附注里是 "Operating expenses" | `CostsAndExpenses`, "Total costs and expenses" |
| operating_income | `OperatingIncomeLoss`, "Operating income" | 同 | 同一标签, "Income from operations" |
| net_income | `NetIncomeLoss`, "Net income" | 同 | 同 |
| eps_basic, eps_diluted | `EarningsPerShareBasic`, `EarningsPerShareDiluted`; "Basic", "Diluted" | 同 | 同样的标签, "Basic net income per share ...", "Diluted net income per share ..." |
| total_assets | `Assets`, "Total assets" | 同 | 同 |
| total_liabilities | `Liabilities`, "Total liabilities" | 同 | 同 |
| stockholders_equity | `StockholdersEquity`, "Total shareholders’ equity" | 同一标签, "Total stockholders’ equity" | 同一标签, "Total stockholders’ equity" |
| cash_and_equivalents | `CashAndCashEquivalentsAtCarryingValue`, "Cash and cash equivalents" | 同 | 同 |
| total_debt | `LongTermDebt`（见 7.2）, 债务附注里的 "Total term debt" | `LongTermDebt`, 债务附注里的 "Total debt" | `LongTermDebt`（见 7.2）；债务附注里是 "Total face value of long-term debt"，FY2023 的 10-K 里是 "2014-2020 Notes issuances" |
| short_term_debt | `CommercialPaper`, "Commercial paper" | `CommercialPaper`, "Short-term debt" | `CommercialPaper`, 来自债务附注里的一句话 |
| accounts_receivable | `AccountsReceivableNetCurrent`, "Accounts receivable, net" | 同一标签, "Accounts receivable, net of allowance for doubtful accounts of ..." | 同一标签, "Accounts receivable, net" |
| total_current_assets | `AssetsCurrent`, "Total current assets" | 同 | 同 |
| total_current_liabilities | `LiabilitiesCurrent`, "Total current liabilities" | 同 | 同 |

有三列对每家公司的含义并不相同。这是 v1 的行为，现在写进了 `data_sources.note`：

- **`total_operating_expenses`。** 对 Alphabet 它是总成本和费用，*包含*营业成本。对苹果和微软，它不含营业成本。可与之比较的 Alphabet 数字是 `total_operating_expenses - cost_of_revenue`。
- **`total_debt`。** 苹果和微软：含一年内到期部分的定期债务账面价值。Alphabet：票据面值。都不包含商业票据，商业票据在 `short_term_debt` 里。Alphabet 的不含融资租赁。
- **`gross_profit`。** Alphabet 每一年都是 NULL。用 `revenue - cost_of_revenue` 可以得到。

### 7.4 现金流量表

`cash_flows(id, company_ticker, fiscal_year, period_start, period_end, period_type,
operating_cash_flow, capital_expenditures, depreciation_amortization, share_repurchases,
dividends_paid)`，单位为原始美元。支付的现金存为正数。视图
`free_cash_flow` 是 `operating_cash_flow - capital_expenditures`。

每个字段的标签是逐家公司通过阅读其现金流量表确定的，然后对这个选择做了测试：从 FY2021 起的每个值，都与每份印出该年度的年报的报表页做了比较。

| 字段 | 苹果 | 微软 | Alphabet |
|---|---|---|---|
| operating_cash_flow | `NetCashProvidedByUsedInOperatingActivities`, "Cash generated by operating activities" | 同一标签, "Net cash from operations" | 同一标签, "Net cash provided by operating activities" |
| capital_expenditures | `PaymentsToAcquirePropertyPlantAndEquipment`, "Payments for acquisition of property, plant and equipment" | 同一标签, "Additions to property and equipment" | 同一标签, "Purchases of property and equipment" |
| depreciation_amortization | `DepreciationDepletionAndAmortization`, "Depreciation and amortization" | **没有可用的标签**；从 "Depreciation, amortization, and other" 这一行读取 | `Depreciation`（FY2021 起）, "Depreciation of property and equipment" |
| share_repurchases | `PaymentsForRepurchaseOfCommonStock`, "Repurchases of common stock" | 同一标签, "Common stock repurchased" | 同一标签, "Repurchases of stock" |
| dividends_paid | `PaymentsOfDividends`, "Payments for dividends and dividend equivalents" | `PaymentsOfDividendsCommonStock`, "Common stock cash dividends paid" | `PaymentsOfDividends`（FY2022 起）, "Dividend payments" |

已检查的现金流量表页（`data/v2/pdfs/` 的 PDF 页码，从 1 开始）：

| 年报 | 苹果 | 微软 | Alphabet |
|---|---|---|---|
| FY2023 10-K（印出 FY2021-FY2023） | 33 | 51-52 | 54 |
| FY2024 10-K（FY2022-FY2024） | 35 | 57-58 | 57 |
| FY2025 10-K（FY2023-FY2025） | 34 | 50 | 53 |
| FY2026 10-K（FY2024-FY2026） | 38 | 50-51 | 尚未提交 |

结果：167 次现金流量页检查，164 次相等。对苹果和 Alphabet，每个 XBRL 值都等于每一页。对微软，四个有标签的字段等于每一页；三处差异在手工读取的折旧行（7.5）。逐行记录（文件、页码、印出的标签和印出的数字）在 `verified_values` 里。

各公司不同之处：

- **`depreciation_amortization` 是三条不同的行。** 苹果：折旧和摊销。微软：depreciation, amortization, and other（折旧、摊销和其他）。Alphabet：只有不动产和设备的折旧；它的报表里没有摊销行。不说明这一点，就不要用这一列给三家公司排名。
- **微软的那一行没有标准标签。** FY2023 和 FY2026 年报的内联 XBRL 把它标为 `msft:DepreciationAmortizationAndOther`，这是公司自定义元素，而 companyfacts 只返回标准分类：微软的 companyfacts 里没有任何概念带有报表上的数值。companyfacts 里确实有微软的一个 us-gaap `Depreciation` 事实，但它是不动产和设备附注里四舍五入的折旧费用（FY2021 至 FY2026 为 9,300 / 12,600 / 11,000 / 15,200 / 22,000 / 34,300；FY2026 的 10-K 第 66 页写着 "$34.3 billion, $22.0 billion, and $15.2 billion"），不是报表行（11,686 / 14,460 / 13,861 / 20,958 / 29,433 / 38,534）。这六年是从报表里读出来的，连同页码放在 `curated_v2.FILING_VALUES` 里。FY2019 和 FY2020 是 NULL：语料库里没有年报印出它们。
- **Alphabet 的折旧。** companyfacts 有 FY2021 至 FY2025 的年度 `Depreciation` 事实，第一个来自 FY2023 的 10-K；而 FY2019 或 FY2020 在任何名称含 "Depreciation" 或 "Amortization" 的 us-gaap 概念下都没有年度事实。这两年是 NULL。
- **Alphabet 的分红。** companyfacts 有 FY2022 至 FY2025 的 `PaymentsOfDividends` 事实（0, 0, 7,363, 10,049），FY2018 至 FY2021 则没有。FY2019 至 FY2021 的值 0 来自 FY2023 的 10-K 第 27 页："We have never declared or paid any cash dividend on our common or capital stock."（即：我们从未宣布或支付过任何普通股或股本的现金股息。）FY2024 的 10-K 说分红首次支付是在 2024 年 6 月（第 38、46、83 页）。这三个单元格的来源类型是 `filing-statement`。

### 7.5 年报之间唯一的差异：微软的折旧行

FY2026 的 10-K 重述了它的现金流量表（附注 1，"Recast of Certain Prior Period Information"，第 52 页）："We have recast certain prior period amounts on our consolidated cash flows statements to conform to the current period presentation."（即：我们已重述合并现金流量表中的某些上期金额，以与本期列报方式一致。）附注没有说是哪几行。把 FY2025 的 10-K 的报表与 FY2026 的 10-K 的报表逐行比较，就能看出来：33 行中，FY2024 和 FY2025 有两行不同，金额相同而方向相反。"Depreciation, amortization, and other" 变低，"Net recognized losses (gains) on investments and derivatives" 变高。经营活动现金流净额不变（`test_microsoft_recast_moved_an_amount_between_two_cash_flow_lines`）。

| 财年 | FY2024 10-K p57 | FY2025 10-K p50 | FY2026 10-K p50 | 存储值 |
|---|---|---|---|---|
| FY2024 | 22,287 | 22,287 | 20,958 | 20,958 |
| FY2025 | | 34,153 | 29,433 | 29,433 |
| FY2026 | | | 38,534 | 38,534 |

差额为 1,329 和 4,720。另一行变化的金额相同（FY2024：305 变为 1,634；FY2025：609 变为 5,329）。

选择：采用最新的列报方式，这样 FY2024 至 FY2026 处于同一口径。两种数字都有记录：三份较早的印出值是 `verified_values` 里 `matches = 0` 的行，带有注释，并列在 `curated_v2.KNOWN_DIFFERENCES` 里。构建遇到任何没有列在那里的差异就失败，对任何已列出但不再出现的差异也失败。

这个选择的代价：FY2021 至 FY2023（11,686 / 14,460 / 13,861）只存在于较早的列报方式下，所以这个序列在 FY2023 和 FY2024 之间改变了列报方式。从 13,861 到 20,958 的那一步混合了两种口径。`data_sources.note` 里说明了这一点。

### 7.6 哪些与页面核对过，哪些只有 XBRL

按年报列出的报表页（利润表、资产负债表、现金流量表、债务附注）：

| | FY2023 10-K | FY2024 10-K | FY2025 10-K | FY2026 10-K |
|---|---|---|---|---|
| 苹果 | 29, 31, 33, 45 | 31, 33, 35, 45 | 30, 32, 34, 45 | 34, 36, 38, 51 |
| 微软 | 49, 50-51, 51-52, 70 | 55, 56-57, 57-58, 79 | 48, 49, 50, 69（分部附注 79） | 48-49, 49-50, 50-51, 69（分部附注 81） |
| Alphabet | 52, 51, 54, 71 | 55, 54, 57, 76 | 51, 50, 53, 73 | 尚未提交 |

一份 10-K 印出三年的现金流和两个年末资产负债表，而语料库里最早的年报是 FY2023。所以：

- **FY2021 起的利润表和现金流量值，以及 FY2022 起的资产负债表值：每个非 NULL 的值都至少在一页上得到确认**（359 个值）。
- **FY2019 和 FY2020 的利润表和现金流量值，FY2019 至 FY2021 的资产负债表：只有 XBRL**
  （153 个值，`value_provenance.pdf_check = 'xbrl-only'`）。它们来自后几年已被确认的同一批标签，但语料库里没有任何一页印出它们。其中八个是计算值（7.2）：AAPL total_debt FY2019 至 FY2021、MSFT
  total_operating_expenses FY2019 和 FY2020、GOOGL total_debt FY2019 至 FY2021。

按年报统计的页面检查（相等 / 总数）：AAPL 在它的四份年报里各为 90/90；GOOGL 为 86/86、
84/84、84/84；MSFT 为 73/73、74/75、76/78、76/76。其中十一次检查针对的是句子而不是表格行（Alphabet 的分红和商业票据），十二次是三个印出行之和（微软的营业费用，它的利润表没有合计行）。

构建对全部 23 个公司年度还会强制检查这些算术关系：每个金额都是整数百万；毛利 = 收入 - 营业成本；营业费用 = 毛利 - 营业利润（苹果、微软）；总成本和费用 = 收入 -
营业利润（Alphabet）；资产 = 负债 + 权益。

### 7.7 NULL 单元格

17 个单元格，每个的原因都在 `value_provenance.note` 里：

| 单元格 | 年份 | 原因 |
|---|---|---|
| GOOGL gross_profit | FY2019-FY2025（7） | Alphabet 不报告它（v1 里也是 NULL） |
| GOOGL eps_basic, eps_diluted | FY2019（2） | 股份口径不同，从未重述（7.2） |
| MSFT short_term_debt | FY2020、FY2021、FY2022、FY2026（4） | companyfacts 里没有这些年末的商业票据或短期借款事实，而语料库中涵盖这些年份的两份资产负债表（FY2022 对应 FY2023 的 10-K，FY2026 对应 FY2026 的 10-K）里没有短期债务行。未报告不等于零。FY2019 的标签值为 0；FY2023 至 FY2025 为 0 / 6,693 / 0 |
| MSFT depreciation_amortization | FY2019、FY2020（2） | 没有标准标签，语料库里也没有对应页面 |
| GOOGL depreciation_amortization | FY2019、FY2020（2） | companyfacts 里 FY2021 之前没有年度事实，语料库里也没有对应页面 |

`revenue` 从不为 NULL。`operating_cash_flow`、`capital_expenditures`、`share_repurchases`
和 `dividends_paid` 也从不为 NULL。

## 8. 分部和地区收入

companyfacts 没有分部或地区的拆分，所以这些表是在 `scripts/curated_v2.py` 里手工整理的：62 + 67 + 12 行，每行都有 `source_file` 和 `source_page`。只包含语料库里某份 10-K 印出的年份。每一年取自印出该年份的最新年报。

| 表 | 公司 | 年报中的表 | FY2021 | FY2022 | FY2023 | FY2024-FY2026 |
|---|---|---|---|---|---|---|
| segment_revenue | 苹果 | 附注 2，按产品和服务划分的净销售额 | FY2023 10-K p35 | FY2024 10-K p37 | FY2025 10-K p37 | FY2026 10-K p41 |
| geographic_revenue | 苹果 | Item 7，按报告分部划分的净销售额 | FY2023 10-K p23 | FY2024 10-K p24 | FY2025 10-K p24 | FY2026 10-K p28 |
| segment_revenue | 微软 | 分部附注，当前构成 | 不是这个口径 | 不是这个口径 | FY2025 10-K p79 | FY2026 10-K p81 |
| geographic_revenue | 微软 | 分部附注，美国和其他国家 | FY2023 10-K p81 | FY2024 10-K p92 | FY2025 10-K p80 | FY2026 10-K p81 |
| segment_revenue | Alphabet | 分部附注 | FY2023 10-K p84 | FY2024 10-K p90 | FY2025 10-K p88 | FY2025 10-K p88（到 FY2025） |
| geographic_revenue | Alphabet | 附注 2，按地区划分的收入 | FY2023 10-K p62 | FY2024 10-K p66 | FY2025 10-K p62 | FY2025 10-K p62（到 FY2025） |
| segment_revenue_prior_basis | 微软 | 分部附注，较早的构成 | FY2023 10-K p81 | FY2024 10-K p91 | FY2024 10-K p91 | FY2024 10-K p91（仅 FY2024） |

检查：

- 每个数字都在它所引用的页上，以百万为单位、带千位分隔符印出，负数用括号（Alphabet 2025 年的对冲行是 `(127)`）。
- 每个数字还与每份印出同一年份的其他年报做了比较：261 次页面检查，全部相等。这些表里没有任何收入数字在不同年报之间发生变化。
- **调节，容差为零。** 对每家公司每一年，每张表的各行之和精确等于 `income_statements.revenue`。需要知道的一点：Alphabet 的各行里包含 `Hedging gains (losses)`，两张表里都有，与 v1 一样。它是调节项，不是分部或地区；没有它，Alphabet 就加不平。
- FY2023 至 FY2025 与 v1 完全相同：名称相同、值相同，每张表 36 行中的 36 行都一致。

### 8.1 微软在 2024 年 8 月调整了分部

FY2025 的 10-K（第 5、35 和 51 页）写道："In August 2024, we announced changes to the composition of our segments."（即：2024 年 8 月，我们宣布调整分部的构成。）第 52 页写道："Prior period segment information has been recast to conform to the way we internally manage and monitor our business during fiscal year 2025."（即：上期分部信息已重述，以与我们在 2025 财年内部管理和监控业务的方式一致。）

分部名称没有变；变的是它们的内容：

| 百万美元 | FY2023 当前 / 较早 | FY2024 当前 / 较早 |
|---|---|---|
| Productivity and Business Processes | 94,151 / 69,274 | 106,820 / 77,728 |
| Intelligent Cloud | 72,944 / 87,907 | 87,464 / 105,362 |
| More Personal Computing | 44,820 / 54,734 | 50,838 / 62,032 |
| 合计 | 211,915 / 211,915 | 245,122 / 245,122 |

- `segment_revenue` 对微软**只保存当前构成**：FY2023（重述后，来自 FY2025 的 10-K）以及 FY2024 至 FY2026（来自 FY2026 的 10-K）。FY2025 和 FY2026 的 10-K 在 FY2024 和 FY2025 上一致。
- `segment_revenue_prior_basis` 保存较早的构成，FY2021 至 FY2024，每行都有 `basis_note`。设这张表是为了不丢掉 FY2021 和 FY2022，也为了让关于这次调整的问题（q_014）两边的数字都有。
- 这两者绝不能放进同一条趋势里。因为名称相同，join 或 UNION 看上去不会有错。schema 里的表注释写了这一点。

一个局限，直说：任务把较早的那张表描述为 "as originally reported"（即：按最初报告）。对 FY2023 和 FY2024，这成立。FY2021 是 FY2023 的 10-K 里印出的样子，FY2022 是 FY2023 和 FY2024 的 10-K 里印出的样子（两者一致）。FY2023 的 10-K 在它的分部附注（第 80 页）里写道："We have recast certain prior period amounts to conform to the way we internally manage and monitor our business."（即：我们已重述某些上期金额，以与我们内部管理和监控业务的方式一致。）所以它的 FY2021 和 FY2022 两列可能与 FY2021 和 FY2022 的 10-K 最初报告的不同。那些年报不在语料库里，所以无法核对。

### 8.2 Alphabet 和苹果

**Alphabet。** FY2023 的 10-K（第 84 页）说 "beginning in the first quarter of 2023 DeepMind is reported as part of Alphabet-level activities instead of within Other Bets"（即：自 2023 年第一季度起，DeepMind 作为 Alphabet 层面活动的一部分报告，不再放在 Other Bets 中），以及 "Prior periods have been recast to conform to the current presentation."（即：上期已重述，以与当前列报方式一致。）同一页还说，Google DeepMind（连同 Brain 团队，之前在 Google Services）"prospectively beginning in the second quarter of 2023"（即：自 2023 年第二季度起，按未来适用法）在 Alphabet 层面活动中报告。FY2024 的 10-K（第 90 页）说，通用 AI 模型开发团队从 Google Services 移到 Alphabet 层面活动，"prospectively beginning in the second quarter of 2024"（即：自 2024 年第二季度起，按未来适用法）。FY2024 和 FY2025 的 10-K 里没有重述说明。

核对了什么：2022 和 2023 年的分部收入在每份印出它的年报里都相同，地区收入也是。2021 年只有 FY2023 的 10-K 印出，也就是在它重述之后。所以 `segment_revenue` 里的全部五年都按 FY2023 的 10-K 及以后的列报方式，不需要第二张表。没有核对什么：分部营业利润，这些调整正是关于它的，而数据库里没有它。这两次未来适用的调整意味着 Alphabet 的分部利润在 2023 和 2024 年之间不在同一口径；引用年报分部利润率的报告应当说明这一点。

**苹果。** 四份年报之间产品线和报告分部都没有变化。每份年报里有一句笼统的话（FY2026 的 10-K 第 39 页："Certain prior period amounts in the consolidated financial statements and accompanying notes have been reclassified to conform to the current period’s presentation."（即：合并财务报表及附注中的某些上期金额已重分类，以与本期列报方式一致。）），但苹果全部 360 次页面检查都相等：数据库里的任何数字在年报之间都没有变化。

## 9. v2 与 v1 对比

对 FY2023 至 FY2025，每个 v1 的行在 v2 里都存在，且除 `id` 外的每个 v1 列取值相同：共比较 693 个单元格（公司 18、利润表 126、资产负债表 117、分部收入 216、地区收入 216），0 处差异。在这些年份里，v2 没有多出任何行。`companies`、`income_statements` 和 `balance_sheets` 的 DDL 与 v1 相同。`segment_revenue` 和 `geographic_revenue` 有 v1 的列，外加 `source_file` 和 `source_page`，以及微软的表注释。

## 10. 测试

`tests/test_data_v2.py`：**36 个通过，约 2 秒。** 模块内网络连接被拒绝。它检查 v1 的哈希、语料库和 manifest、EDGAR 确认、schema、行数、年份范围、NULL 的确切集合、v2 对 v1、自由现金流、符号、调节、微软的两种口径、每个手工整理的数字与其页面、全部 916 条已存的页面检查（再检查一遍）、来源记录、Alphabet 债务恒等式、微软现金流重述逐行比较、字段注释所声明的标签覆盖范围、本文档中引用的句子，以及逐行比较的完整重建。

为了确认测试确实会失败，对数据库的临时副本做了 19 处单点改动（差一百万的数字、错误的页码、对调的年份、翻转的符号、删除的行、复制到当前表里的旧口径行，等等）。每一处都至少被一个测试发现；未改动的副本通过。最后加入的两个测试（重述和标签覆盖）读的是 PDF 和提取文件，不是数据库，没有参加这次演练。

这些测试没有覆盖：完整提取（需要几分钟；它的已存结果改为对照 PDF 哈希检查），以及任何需要网络的部分。

## 11. 差异和未决问题

1. **微软折旧，FY2023 到 FY2024** 列报方式改变（7.5）。未决：报告是否应当在 FY2024 之前显示微软的这一列。
2. **微软旧口径 FY2021 和 FY2022** 可能不是最初报告的数字（8.1）。无法用语料库核对。
3. **`total_operating_expenses`、`total_debt` 和 `depreciation_amortization` 在三家公司之间不可比**（7.3、7.4）。前两个问题 v1 里也有。agent 的 SQL 笔记应当写明这一点；事实在 `data_sources.note` 里。
4. **只有 XBRL 的年份**（7.6）依赖这些标签在语料库无法展示的年份里用法相同。对于已经明显不是这样的三个地方，其值是计算出来的或为 NULL（7.2）。可能还有别的，在数字上没有留下痕迹。
5. **Alphabet `LongTermDebt` FY2025 是 49,085**，一年前是 12,000。它在 FY2025 的 10-K 第 73 页，标为 "Total face value of long-term debt"，所以不是错误；它是一个大幅变化，报告应当根据年报加以解释。
6. **EPS 重述**（苹果倍数为 4，Alphabet 为 20）语料库里没有任何年报解释（7.1）。数字是一致的；原因在这里没有记录。
7. **微软年报里作为样板文字的 `(In millions)`**（第 6 节）。已有行为，这里没有修复；D2 的 "none observed" 需要更正。
8. **Alphabet FY2026** 在大约 2027 年 2 月之前缺失。
9. **FY2021 的资产负债表**只有 XBRL，尽管 FY2021 的流量数据已确认，原因是一份 10-K 只印出两个资产负债表。
10. **v1 的 PDF 没有下载记录**（4.1）。
11. **Alphabet 的 companyfacts 里，2015 年有一个值为 47（百万美元）的 `PaymentsOfDividends` 事实**，2013、2014、2016 和 2017 年为 0。这些年份在数据库之外，该事实没有深究。FY2019 至 FY2021 存储的 0 依据的是 FY2023 的 10-K 那句话，而那句话说的是普通股或股本的股息。
12. **这里 "companyfacts has no fact" 指什么。** 是在 2026-12-22 的快照里、针对 10-K 中报告的事实检查的。公司自定义元素从不在 companyfacts 里，所以公司用自己的元素标注的行看起来像是没有标签。

## 12. 遇到的问题

| # | 现象 | 根因 | 修复 | 状态 |
|---|---|---|---|---|
| 1 | 浏览器打印的 PDF 在 79% 至 91% 的文本块里留下打印时间和 `12/74` 计数 | 浏览器的打印页眉和页脚；提取器保留不含字母的重复行 | 用 Playwright 流程渲染这三份年报；打印件移到 `pdfs_alt/` | 已修 |
| 2 | 重新渲染一份 v1 年报，页码不同 | Chromium 161 与 145 的分页相差几行 | v1 PDF 只复制；新 PDF 已提交且不再重新渲染；构建检查引用的页码 | 已缓解 |
| 3 | 在报表的第一页上找不到某一报表行 | 微软的报表在 FY2023、FY2024 和 FY2026 年报里跨页 | 页码映射列出两页 | 已修 |
| 4 | 负数解析失败 | 微软印的是 `(44,477 )` | 词元模式允许空格 | 已修 |
| 5 | 类似 "EMEA (1)" 或 "United States (a)" 的标签与行名不匹配 | 脚注标记是文本层中标签行的一部分 | `filing_pages.label_matches` 忽略末尾的脚注标记 | 已修 |
| 6 | 从 FY2026 的 10-K 第 81 页读取微软 FY2024 分部收入时出现 `IndexError` | 从 FY2025 起，分部是一个标题，下面有一行 "Revenue"，而第一个标题是第 80 页的最后一行，所以第 81 页的第一个 "Revenue" 行上面没有标题 | `filing_pages.nested_row`，读页面时带上前一页的末尾 | 已修 |
| 7 | 地区数字读自错误的列 | 苹果和 Alphabet 的地区表里交错着变化列或百分比列 | 这些表的列步长取 2 | 已修 |
| 8 | 找不到微软现金流那一行的折旧事实 | 公司自定义 XBRL 元素，不在 companyfacts 里；us-gaap `Depreciation` 事实是四舍五入的附注数字 | 六年从报表中读取，附页码 | 已修；FY2019-FY2020 为 NULL |
| 9 | 在普通规则下，较早年份的含义变了（苹果债务、Alphabet 债务、微软营业费用） | 对这些年份，companyfacts 里后来使用的那个标签下没有事实，或同一标签在较早的年报里带的是另一个金额 | 声明的计算值，并带恒等式检查（7.2） | 已修 |
| 10 | Alphabet 的 EPS 在 FY2019 和 FY2020 之间从 49.59 降到 2.96 | FY2019 从未重述到后来的股份口径 | FY2019 存为 NULL | 已修 |
| 11 | Alphabet 在 FY2019-FY2021 缺少分红 | companyfacts 里没有 FY2018-FY2021 的 `PaymentsOfDividends` 事实 | 0 取自 FY2023 的 10-K 的那句话，来源类型 `filing-statement` | 已修 |
| 12 | 一份年报印出的折旧数字与数据库不同 | 微软 FY2026 对现金流量表的重述 | 存最新的列报，较早的印出值记为已知差异 | 已记录 |
| 13 | 测试在 Alphabet 第 71 页找不到 "Future finance lease payments, net and other" | 该标签折成两行，所以数字挂在 "other" 上 | 测试把表当作连续文本来匹配 | 已修 |
| 14 | `curated_v2.py` 里有两条注释写了没有在任何地方读到过的原因（一次拆股；一个较早的标签 "also included" 什么） | 凭记忆写的 | 换成数据显示的内容（比例；"no fact for earlier years"） | 已修 |
| 15 | 存储的 schema 里缺少表注释 | SQLite 不保留放在 `CREATE TABLE` 之前的注释 | 注释移到语句里面 | 已修 |
| 16 | submissions API 上 Alphabet 只显示三份 10-K | "recent" 块只保存约 1,000 份任何类型的文件 | 对语料库已足够；在 JSON 里注明 | 已记录 |
| 17 | companyfacts 快照太大，无法纳入 git | 每家公司在磁盘上 6.6 至 10.1 MB | 精简的、纳入 git 的提取：38 个概念，年度 10-K 事实，每行一条事实 | 已修 |
| 18 | `(In millions)` 在微软的某些文本里被当作样板文字删掉 | 它出现在 30% 的页面上（第 6 节） | 无：`app/tools/pdf_tool.py` 在本任务之外 | 未修 |
| 19 | 字段注释说某个标签 "only from" 某份 10-K 起才使用，最后对提取的检查与此矛盾 | 第一次查看只覆盖 FY2019 起。更早的年报带有 `LongTermDebt`（苹果，年末 2012-2014）、`OperatingExpenses`（微软，FY2011-FY2015）和 `PaymentsOfDividends`（Alphabet，2013-2017） | 注释改成只写它们所指的年份；重建数据库；新增 `test_tag_coverage_stated_in_the_field_notes_matches_the_extracts` | 已修 |
| 20 | 一条字段注释说 FY2026 的 10-K 在两条现金流行之间 "moved" 了一笔金额，而年报并没有这样说 | 是从两个数字推断出来的 | 两份报表逐行比较（33 行，两行不同，金额相等、方向相反）；注释改写；新增测试 | 已修 |

## 13. 行数

| 表 | AAPL | MSFT | GOOGL | 合计 |
|---|---|---|---|---|
| companies | 1 | 1 | 1 | 3 |
| income_statements | 8 | 8 | 7 | 23 |
| balance_sheets | 8 | 8 | 7 | 23 |
| cash_flows | 8 | 8 | 7 | 23 |
| free_cash_flow（视图） | 8 | 8 | 7 | 23 |
| segment_revenue | 30 | 12 | 20 | 62 |
| geographic_revenue | 30 | 12 | 25 | 67 |
| segment_revenue_prior_basis | 0 | 12 | 0 | 12 |
| data_sources | 25 | 26 | 25 | 76 |
| value_provenance | 184 | 184 | 161 | 529 |
| verified_values | 360 | 302 | 254 | 916 |

财年：苹果和微软为 FY2019 至 FY2026，Alphabet 为 FY2019 至 FY2025。手工整理的表：FY2021 至 FY2026（苹果、微软地区），FY2023 至 FY2026（微软分部，当前构成），FY2021 至 FY2025（Alphabet），FY2021 至 FY2024（微软，较早构成）。

## 14. 使用 v2 的代码应该知道什么

- `app.coverage.read_coverage(data/v2/financials.db, data/v2/pdfs)` 可用于这批数据，并给出：SQL 年份 "2019-2026 (GOOGL 2019-2025)"；"the eleven 10-K filings (AAPL and MSFT:
  fiscal years 2023 to 2026; GOOGL: fiscal years 2023 to 2025)"（即：十一份 10-K 年报（AAPL 和 MSFT：2023 至 2026 财年；GOOGL：2023 至 2025 财年））。
- v2 上的 `sql_tool.build_schema_doc` 是 6,922 个字符，约 1,610 个 token（cl100k_base），v1 则是 3,650 个字符、约 860 个 token。三张来源记录表和表注释造成了这个增长。`run_sql` 读取视图和来源记录表无需改动。
- v2 的检索索引还没有构建。那一步要对 1,155 个文本块做 embedding，属于构建命令，不属于本任务。
- 对 v2 的 SQL 笔记的建议补充：支付的现金为正；自由现金流是那个视图；微软的两张分部表不能混用；Alphabet 的 `total_operating_expenses` 包含营业成本；`depreciation_amortization` 是三条不同的行；FY2019 至 FY2020 的值（以及 FY2021 的资产负债表）只有 XBRL；`verified_values` 给出一个数字的文件和页码。
- 报告可以为一个 SQL 数字引用页码：
  `SELECT source_file, source_page, printed_label, printed_value FROM verified_values
  WHERE table_name = 'cash_flows' AND company_ticker = 'MSFT' AND field = 'capital_expenditures'
  AND fiscal_year = 2026` 返回 `MSFT_FY2026_10-K.pdf`、51、"Additions to property and
  equipment"、`(115,948)`。
- v1 必须拒答的问题在 v2 上变得可以回答：微软 FY2023 的风险因素（FY2023 的 10-K 在语料库里）和苹果 FY2021 的收入（利润表从 FY2019 开始）。

## 15. 在这里做出的决定，供决策日志使用

`docs/decisions.md` 没有编辑。以下是属于它的选择：

1. **FY2023 的 PDF 用 Playwright 渲染件**，不用浏览器打印件（第 5 节）：文本块里的打印残留行为 0，对比 174 至 327，并且页码与其他年报可比。
2. **PDF 已提交，永不重新渲染**；v1 PDF 只复制（5.1）。页码就是数据。
3. **一条选取规则，即 v1 的，加上声明的偏离**（7.2）。一个含义会改变的值，要么计算并带恒等式检查，要么存为 NULL。没有任何地方悄悄偏离普通规则。
4. **支付的现金为正；自由现金流 = 经营现金流 - 资本开支。**
5. **现金流的标签逐家公司根据报表选定，再在每一页上测试**（7.4）。微软的折旧行从年报里读取。
6. **重述的行取最新年报的值，较早的印出值保留在记录里**（7.5）。
7. **微软的两种分部构成放在两张表里**（8.1）。
8. **每个存储的值都带来源记录；对于年报页面与数据库之间任何没有列出的差异，构建都会失败。** 目前 916 次检查。
9. **数据库从纳入 git 的提取离线构建**；原始 companyfacts JSON 不纳入 git。
10. **SEC User-Agent 来自 `SEC_USER_AGENT`**；没有任何脚本或数据文件保存它。
