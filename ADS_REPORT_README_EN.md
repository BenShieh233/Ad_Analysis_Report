# Home Depot Ads Analysis Report

## Overview

This project processes Home Depot Campaign Summary, Promoted Sales, and Purchased Sales exports and generates an interactive HTML advertising report.

The report includes Campaign and SKU views, date-range filtering, metric comparison, detail analysis, data quality checks, Shipout inventory metrics, and an OMSID-to-Shipout SKU relationship graph.

Ads and Shipout inventory use separate processing pipelines. Updating one data source does not require rebuilding the other.

## Features

- Campaign and Promoted OMSID analysis views.
- Spend, Ad Sales, ROAS, ACoS, CTR, CPC, Self Sales, and Halo Sales metrics.
- KPI, chart, and table recalculation for the selected date range.
- Above/below-average highlighting for the selected metric.
- Direct navigation between Campaign and Promoted OMSID details.
- Campaign SKU Movement and related Campaign duration analysis.
- Shipout inventory quantities, match status, sharing scope, and missing-code warnings.
- Full connected OMSID and Shipout SKU topology.
- Coverage, Spend reconciliation, and Sales reconciliation checks.
- HTML table export.
- Shareable single-file report with embedded inventory data.

## Setup

Run the following commands from the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

For later runs:

```powershell
cd C:\Users\cs\OneDrive\Desktop\carro\ad-report
.\.venv\Scripts\Activate.ps1
```

## Input Files

### Ads data

Store each ads export package in its own period folder:

```text
input/ads/{period}/
  campaign_summary.xlsx
  promoted_sales.xlsx
  purchased_sales.xlsx
```

Example:

```text
input/ads/2026-01-01_to_2026-06-15/
  campaign_summary.xlsx
  promoted_sales.xlsx
  purchased_sales.xlsx
```

`{period}` must use the `YYYY-MM-DD_to_YYYY-MM-DD` format.

Default Excel layout:

- Sheet: `Report`
- Metadata: first 4 rows
- Header: row 5

### Shipout inventory

```text
input/shipout/
  shipout_sku_mapping.xlsx
  {snapshot-date}/
    shipout_stock.xlsx
```

Example:

```text
input/shipout/
  shipout_sku_mapping.xlsx
  2026-06-15/
    shipout_stock.xlsx
```

The mapping workbook uses the `Home Depot CARRO US` sheet by default.

## Standard Operating Procedure

### 1. Normalize Shipout inventory

Run this step when the stock workbook or OMSID mapping workbook changes:

```powershell
python run_shipout_inventory.py --snapshot-date 2026-06-15
```

Output:

```text
normalized/shipout/2026-06-15/
  shipout_stock_sku.csv
  shipout_sku_mapping_long.csv
  ad_omsid_inventory.csv
  shipout_inventory_manifest.json
```

### 2. Generate the ads report

The following command processes the ads package, attaches the `2026-06-15` inventory snapshot, and creates both the standard report and the shareable bundled report:

```powershell
python run_ad_report.py --period 2026-01-01_to_2026-06-15 --analysis-start 2026-05-15 --analysis-end 2026-06-14 --shipout-snapshot 2026-06-15 --bundle
```

Options:

| Option | Description |
|---|---|
| `--period` | Ads package folder under `input/ads/`. |
| `--analysis-start` | Default report start date. |
| `--analysis-end` | Default report end date. |
| `--shipout-snapshot` | Existing normalized Shipout snapshot to attach. |
| `--bundle` | Also create a single HTML file with embedded inventory data. |
| `--no-archive` | Skip copying source ads files to `raw/ads/`. |
| `--config` | Config file path. Default: `config.yaml`. |

Output:

```text
outputs/ads/2026-01-01_to_2026-06-15/
  ad_report.html
  ad_report_bundled.html
  ad_qc_report.html
  report_manifest.json
  shipout_inventory_payload.js
```

### 3. Share the report

Send this file to report recipients:

```text
ad_report_bundled.html
```

Shipout inventory data is embedded in this file. `shipout_inventory_payload.js` is not required.

Plotly charts and the Excel export library are loaded from a CDN, so an internet connection is required when opening the report.

## Update Procedures

### Ads data only

1. Replace the three Excel files under `input/ads/{period}/`.
2. Keep the existing normalized inventory snapshot.
3. Regenerate the report:

```powershell
python run_ad_report.py --period 2026-01-01_to_2026-06-15 --analysis-start 2026-05-15 --analysis-end 2026-06-14 --shipout-snapshot 2026-06-15 --bundle
```

This does not reload or normalize the Shipout Excel files.

### Inventory data only

1. Place the new stock workbook under its snapshot-date folder.
2. Normalize inventory and update the existing ads report sidecar:

```powershell
python run_shipout_inventory.py --snapshot-date 2026-06-15 --sync-ad-period 2026-01-01_to_2026-06-15
```

This updates the normalized inventory data and `shipout_inventory_payload.js`. It does not run the ads ETL or rewrite `ad_report.html`.

3. Rebuild the shareable report:

```powershell
python run_package_ad_report.py --period 2026-01-01_to_2026-06-15
```

### Update multiple ads reports

```powershell
python run_shipout_inventory.py --snapshot-date 2026-06-15 --sync-ad-period 2026-01-01_to_2026-06-15 --sync-ad-period 2026-02-01_to_2026-04-30
```

Rebuild each bundled report after synchronization.

## Report Functions

### Campaign view

- Aggregates advertising performance by Campaign for the selected date range.
- Opens Campaign details from the Campaign ID.
- Links Campaign SKU Movement rows to the related Promoted OMSID detail.
- Highlights the selected metric relative to the current-window average.

### SKU view

- Aggregates advertising performance by Promoted OMSID.
- Opens SKU details from the OMSID.
- Lists related Campaigns and links directly to Campaign details.
- Displays inventory cards, match status, and the inventory relationship graph.

### Inventory definitions

- `Available Inventory` is the sum of Available Qty for matched Shipout SKUs.
- `Exclusive` means the related Shipout SKUs are not used by another OMSID.
- `Shared` means all related Shipout SKUs are used by other OMSIDs.
- `Mixed` means the OMSID has both exclusive and shared Shipout SKUs.
- Shared inventory appears under multiple OMSIDs and must not be summed across OMSIDs.
- `Matched` means at least one mapped Shipout SKU exists in the stock snapshot.
- `Mapped but no stock` means mappings exist, but none are found in the stock snapshot.
- `No mapping` means no Shipout SKU mapping is maintained for the OMSID.

### Average-based highlighting

- The average includes only entities with Promoted Sales data in the selected Start/End window.
- Campaign and SKU views calculate separate averages.
- Ratio metrics such as ROAS use the arithmetic mean of entity-level metric values.
- Overall KPI cards use aggregate formulas, such as `SUM(Ad Sales) / SUM(Spend)` for total ROAS.

## Output Files

| File | Purpose |
|---|---|
| `ad_report.html` | Standard report that reads inventory from the sidecar file. |
| `ad_report_bundled.html` | Shareable report with embedded inventory data. |
| `shipout_inventory_payload.js` | Inventory sidecar used by the standard report. |
| `ad_qc_report.html` | Ads data quality report. |
| `report_manifest.json` | Input, date range, QC, inventory snapshot, and bundle metadata. |

## Troubleshooting

| Issue | Resolution |
|---|---|
| `Required Shipout normalized file not found` | Run `run_shipout_inventory.py` for the requested snapshot first. |
| `Shipout stock table missing required columns` | Check the stock export fields and workbook version. |
| `Shipout mapping table missing required column: OMSID` | Check the OMSID column and the `Home Depot CARRO US` sheet. |
| Standard report shows no inventory | Keep `shipout_inventory_payload.js` in the same folder as `ad_report.html`. |
| Report shows `No Mapping` | Add the OMSID to the Shipout mapping workbook. |
| Bundled report contains old inventory | Synchronize inventory, then run `run_package_ad_report.py` again. |
| Charts do not render | Check access to the Plotly CDN. |

## Project Structure

```text
etl/                         data loading, normalization, and validation
marts/                       report datasets
reports/                     HTML rendering, inventory sidecar, and packaging
templates/                   report templates
input/ads/                   ads source files
input/shipout/               inventory and mapping source files
normalized/                  normalized outputs
outputs/ads/                 generated reports
run_ad_report.py             ads report entry point
run_shipout_inventory.py     inventory processing entry point
run_package_ad_report.py     single-file packaging entry point
config.yaml                  project configuration
```
