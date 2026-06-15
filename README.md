# Home Depot Ads Analysis Report

Static HTML reporting for Home Depot advertising exports with optional Shipout inventory integration.

## Documentation

- [中文说明](ADS_REPORT_README_CN.md)
- [English Guide](ADS_REPORT_README_EN.md)

## Main Commands

```powershell
python run_shipout_inventory.py --snapshot-date 2026-06-15

python run_ad_report.py --period 2026-01-01_to_2026-06-15 --analysis-start 2026-05-15 --analysis-end 2026-06-14 --shipout-snapshot 2026-06-15 --bundle
```

The bundled output can be shared as a single HTML file:

```text
outputs/ads/{period}/ad_report_bundled.html
```
