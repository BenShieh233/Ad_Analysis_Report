# Home Depot 广告分析报告

## 项目简介

本项目用于处理 Home Depot 广告后台导出的 Campaign Summary、Promoted Sales 和 Purchased Sales，并生成可交互的 HTML 广告分析报告。

报告包含广告视图、SKU 视图、日期区间筛选、指标对比、详情分析、数据质检，以及基于 Promoted OMSID 的 Shipout 库存信息和库存关系拓扑。

广告数据和库存数据采用独立处理流程。更新其中一类数据时，不需要重新处理另一类数据。

## 主要功能

- Campaign 和 Promoted OMSID 两个分析视图。
- Spend、Ad Sales、ROAS、ACoS、CTR、CPC、Self Sales、Halo Sales 等指标。
- 根据当前日期窗口重新计算表格、图表和 KPI。
- 选中指标列相对当前窗口有效对象平均值的颜色提示。
- Campaign 与 Promoted OMSID 详情页内双向跳转。
- Campaign SKU Movement 和关联广告持续时间分析。
- Shipout 库存数量、匹配状态、共享范围和缺失编码提示。
- OMSID 与 Shipout SKU 完整连通关系拓扑。
- 广告数据覆盖、Spend 对账和 Sales 对账检查。
- HTML 表格导出。
- 可发送的库存内嵌单文件报告。

## 环境安装

在项目根目录执行：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

后续运行前先进入项目目录并激活虚拟环境：

```powershell
cd C:\Users\cs\OneDrive\Desktop\carro\ad-report
.\.venv\Scripts\Activate.ps1
```

## 输入文件

### 广告数据

每个广告数据包放在独立的日期范围目录中：

```text
input/ads/{period}/
  campaign_summary.xlsx
  promoted_sales.xlsx
  purchased_sales.xlsx
```

示例：

```text
input/ads/2026-01-01_to_2026-06-15/
  campaign_summary.xlsx
  promoted_sales.xlsx
  purchased_sales.xlsx
```

`{period}` 必须使用 `YYYY-MM-DD_to_YYYY-MM-DD` 格式。

广告 Excel 默认要求：

- Sheet 名称：`Report`
- 前 4 行为元数据
- 第 5 行为表头

### Shipout 库存数据

```text
input/shipout/
  shipout_sku_mapping.xlsx
  {snapshot-date}/
    shipout_stock.xlsx
```

示例：

```text
input/shipout/
  shipout_sku_mapping.xlsx
  2026-06-15/
    shipout_stock.xlsx
```

映射表默认读取 `Home Depot CARRO US` Sheet。

## 标准运行 SOP

### 1. 处理库存数据

当库存表或 OMSID 映射表更新后，先生成标准化库存结果：

```powershell
python run_shipout_inventory.py --snapshot-date 2026-06-15
```

输出目录：

```text
normalized/shipout/2026-06-15/
  shipout_stock_sku.csv
  shipout_sku_mapping_long.csv
  ad_omsid_inventory.csv
  shipout_inventory_manifest.json
```

### 2. 生成广告报告

以下命令会处理广告数据、接入 `2026-06-15` 库存快照，并生成普通报告和可发送的单文件报告：

```powershell
python run_ad_report.py --period 2026-01-01_to_2026-06-15 --analysis-start 2026-05-15 --analysis-end 2026-06-14 --shipout-snapshot 2026-06-15 --bundle
```

参数说明：

| 参数 | 说明 |
|---|---|
| `--period` | `input/ads/` 下的广告数据包目录。 |
| `--analysis-start` | 报告默认分析开始日期。 |
| `--analysis-end` | 报告默认分析结束日期。 |
| `--shipout-snapshot` | 接入已经标准化的库存快照。 |
| `--bundle` | 同时生成库存数据内嵌的单文件报告。 |
| `--no-archive` | 不复制广告源文件到 `raw/ads/`。 |
| `--config` | 指定配置文件，默认使用 `config.yaml`。 |

输出目录：

```text
outputs/ads/2026-01-01_to_2026-06-15/
  ad_report.html
  ad_report_bundled.html
  ad_qc_report.html
  report_manifest.json
  shipout_inventory_payload.js
```

### 3. 发送报告

发送给其他用户时，优先发送：

```text
ad_report_bundled.html
```

该文件已经内嵌 Shipout 库存数据，不需要同时发送 `shipout_inventory_payload.js`。

Plotly 图表和 Excel 导出库仍通过 CDN 加载，因此打开报告时需要网络连接。

## 日常更新 SOP

### 只更新广告数据

1. 替换 `input/ads/{period}/` 下的三个广告 Excel。
2. 保留原有标准化库存快照。
3. 重新运行广告报告：

```powershell
python run_ad_report.py --period 2026-01-01_to_2026-06-15 --analysis-start 2026-05-15 --analysis-end 2026-06-14 --shipout-snapshot 2026-06-15 --bundle
```

该操作不会重新读取或清洗 Shipout Excel。

### 只更新库存数据

1. 将新库存表放入新的快照日期目录。
2. 运行库存流程并同步到已有广告报告：

```powershell
python run_shipout_inventory.py --snapshot-date 2026-06-15 --sync-ad-period 2026-01-01_to_2026-06-15
```

该操作只更新标准化库存结果和报告目录中的 `shipout_inventory_payload.js`，不会重跑广告 ETL，也不会改写 `ad_report.html`。

3. 重新打包可发送版本：

```powershell
python run_package_ad_report.py --period 2026-01-01_to_2026-06-15
```

### 同步多个广告报告

```powershell
python run_shipout_inventory.py --snapshot-date 2026-06-15 --sync-ad-period 2026-01-01_to_2026-06-15 --sync-ad-period 2026-02-01_to_2026-04-30
```

每个报告同步后，需要分别重新执行单文件打包。

## 报告使用说明

### 广告视图

- 按 Campaign 汇总当前日期窗口内的广告表现。
- 点击 Campaign ID 展开广告详情。
- Campaign SKU Movement 可跳转到对应 Promoted OMSID 详情。
- 选中指标列使用背景色显示高于或低于窗口平均值。

### SKU 视图

- 按 Promoted OMSID 汇总广告表现。
- 点击 OMSID 展开 SKU 详情。
- 可查看关联 Campaign，并直接跳转到 Campaign 详情。
- 接入库存后显示库存卡片、匹配状态和关系拓扑。

### 库存口径

- `可用库存` 为 OMSID 命中的 Shipout SKU 的 Available Qty 合计。
- `独占` 表示关联 Shipout SKU 未被其他 OMSID 使用。
- `共享` 表示关联 Shipout SKU 全部被其他 OMSID 使用。
- `混合` 表示同时存在独占和共享 Shipout SKU。
- 共享库存会在多个 OMSID 中重复显示，不能跨 OMSID 直接相加。
- `已匹配` 表示至少一个映射 Shipout SKU 在库存表中找到记录。
- `有映射但无库存` 表示映射存在，但所有编码均未在库存表中命中。
- `无映射` 表示当前 OMSID 未维护 Shipout SKU 映射。

### 平均值颜色

- 平均值只使用当前 Start/End 窗口内存在 Promoted Sales 数据的对象。
- Campaign 视图和 SKU 视图分别计算各自平均值。
- ROAS 等比例指标使用各对象指标值的算术平均值。
- 总 KPI 卡片仍使用汇总值，例如总 ROAS 使用 `SUM(Ad Sales) / SUM(Spend)`。

## 输出文件

| 文件 | 用途 |
|---|---|
| `ad_report.html` | 普通广告报告，通过同目录 sidecar 读取库存。 |
| `ad_report_bundled.html` | 库存数据已内嵌，可单独发送。 |
| `shipout_inventory_payload.js` | 普通报告使用的库存数据 sidecar。 |
| `ad_qc_report.html` | 广告数据质检报告。 |
| `report_manifest.json` | 输入文件、日期、QC、库存快照和打包状态记录。 |

## 常见问题

| 问题 | 处理方式 |
|---|---|
| `Required Shipout normalized file not found` | 先运行对应日期的 `run_shipout_inventory.py`。 |
| `Shipout stock table missing required columns` | 检查库存下载表的字段名称和文件版本。 |
| `Shipout mapping table missing required column: OMSID` | 检查映射表 OMSID 列和 `Home Depot CARRO US` Sheet。 |
| 普通报告提示未附加库存 | 检查 `shipout_inventory_payload.js` 是否与 HTML 位于同一目录。 |
| 页面显示“无映射” | 当前广告 OMSID 未维护在 Shipout 映射表中。 |
| 单文件报告库存不是最新数据 | 运行库存同步后，重新执行 `run_package_ad_report.py`。 |
| 图表未显示 | 检查网络是否可以访问 Plotly CDN。 |

## 项目结构

```text
etl/                         数据加载、清洗和验证
marts/                       广告分析数据集
reports/                     HTML 渲染、库存 sidecar 和打包模块
templates/                   报告页面模板
input/ads/                   广告输入文件
input/shipout/               库存和映射输入文件
normalized/                  标准化输出
outputs/ads/                 广告报告输出
run_ad_report.py             广告报告入口
run_shipout_inventory.py     库存处理入口
run_package_ad_report.py     单文件打包入口
config.yaml                  项目配置
```
