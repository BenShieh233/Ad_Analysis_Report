# Home Depot Ads Report

A static reporting pipeline for Home Depot advertising exports. The project reads the three Excel files exported from the ads portal, normalizes the data, runs basic QC checks, and writes a self-contained HTML report.

## Inputs

Place one export package under `input/ads/{period}/`, where `{period}` uses `YYYY-MM-DD_to_YYYY-MM-DD`.

```text
input/ads/2026-05-18_to_2026-05-24/
  campaign_summary.xlsx
  promoted_sales.xlsx
  purchased_sales.xlsx
```

The Excel files are expected to use the Home Depot export layout:

- sheet name: `Report`
- metadata rows: first 4 rows
- header row: row 5, loaded with `header=4`

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Generate a report

```powershell
python run_ad_report.py --period 2026-05-18_to_2026-05-24 --analysis-start 2026-05-18 --analysis-end 2026-05-24
```

Useful options:

| Option | Description |
|---|---|
| `--period` | Required. Input folder name under `input/ads/`. |
| `--analysis-start` | Optional default report start date. Falls back to the period start. |
| `--analysis-end` | Optional default report end date. Falls back to the period end. |
| `--config` | Optional config path. Defaults to `config.yaml`. |
| `--no-archive` | Skip copying source files into `raw/ads/`. |

Output files are written to:

```text
outputs/ads/{period}/
  ad_report.html
  ad_qc_report.html
  report_manifest.json
```

## Report behavior

The main report contains Campaign and SKU views. Both views recalculate from the embedded daily data when the user changes the date range or selected metric.

Campaign view highlights the currently selected metric column against the average of campaigns that are active in the selected date window. In this report, `Window Status = Active` means the campaign has Promoted Sales records in the selected `Start` / `End` window. This is separate from the platform status exported from Campaign Summary.

For ratio metrics such as ROAS, the highlight baseline is the arithmetic average of each active campaign's metric value, not `SUM(Sales) / SUM(Spend)`. The overall KPI cards use aggregate totals.

## Data flow

```text
Excel exports
-> input package validation
-> raw archive and package manifest
-> normalized CSV files
-> report marts and QC
-> static HTML report
```

Source ownership:

| Area | Source |
|---|---|
| Spend, clicks, impressions, ad sales | Promoted Sales |
| Self / Halo sales | Purchased Sales |
| Platform status and reconciliation reference | Campaign Summary |

## Project layout

```text
etl/                  loading, validation, normalization, QC
marts/                report-level aggregations
reports/              HTML payload and interactive report renderer
templates/            report shell template
run_ad_report.py      command-line entry point
config.yaml           paths and thresholds
requirements.txt      Python dependencies
```

Local input and generated artifacts are intentionally ignored by Git. Keep Excel exports, normalized CSVs, archives, and report outputs outside commits unless a sanitized sample is added deliberately.

## Validation

```powershell
python -m py_compile run_ad_report.py etl\ad_loader.py etl\ad_normalizer.py etl\ad_validator.py etl\ad_qc.py marts\build_ad_mart.py reports\render_ad_report.py
```
