from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from etl.ad_loader import LoadedSheet


EXPECTED_COLUMNS: dict[str, list[str]] = {
    "campaign_summary": [
        "Interval",
        "Ad Type",
        "Effective Start Date",
        "Date Created",
        "Campaign ID",
        "Campaign Name",
        "Status",
        "Product Count",
        "Product Group",
        "Click Through Rate (CTR) (sum)",
        "Clicks (sum)",
        "Cost Per Click (CPC) (sum)",
        "Cost Per Thousand Views (CPM) (sum)",
        "Impressions (sum)",
        "Return on Ad Spend (ROAS) SPA (sum)",
        "SPA Sales (sum)",
        "Spend (sum)",
    ],
    "promoted_sales": [
        "Year",
        "Month Name",
        "Week",
        "Day",
        "Promoted Reporting Brand",
        "Promoted Brand ID",
        "Promoted PVendor Number",
        "Campaign Name",
        "Campaign ID",
        "Platform",
        "Platform ID",
        "Schedule Start Date",
        "Schedule End Date",
        "Lifetime Budget",
        "Promoted Dept Number",
        "Promoted Dept Name",
        "Promoted Class Number",
        "Promoted Class Name",
        "Promoted OMSID Number",
        "Promoted OMSID Description",
        "Clicks",
        "Impressions",
        "SPA Sales",
        "Spend",
        "SPA ROAS",
    ],
    "purchased_sales": [
        "Year",
        "Month Name",
        "Week",
        "Day",
        "Promoted Reporting Brand",
        "Promoted Brand ID",
        "Promoted PVendor Number",
        "Campaign Name",
        "Campaign ID",
        "Platform",
        "Platform ID",
        "Schedule Start Date",
        "Schedule End Date",
        "Lifetime Budget",
        "Promoted Dept Number",
        "Promoted Dept Name",
        "Promoted Class Number",
        "Promoted Class Name",
        "Promoted OMSID Number",
        "Promoted OMSID Description",
        "Purchased Dept Number",
        "Purchased Dept Name",
        "Purchased Class Number",
        "Purchased Class Name",
        "Purchased SKU Number",
        "Purchased SKU Description",
        "Purchased OMSID Number",
        "Purchased OMSID Description",
        "Transaction Type",
        "SPA Sales",
    ],
}


@dataclass(frozen=True)
class ValidationResult:
    warnings: list[str]
    errors: list[str]

    @property
    def ok(self) -> bool:
        return not self.errors


def validate_loaded_sheets(
    loaded: dict[str, LoadedSheet],
    allow_partial_report: bool = True,
) -> ValidationResult:
    warnings: list[str] = []
    errors: list[str] = []

    for key, expected in EXPECTED_COLUMNS.items():
        sheet = loaded.get(key)
        if sheet is None:
            msg = f"缺少文件：{key}"
            if allow_partial_report:
                warnings.append(msg)
            else:
                errors.append(msg)
            continue

        actual = [str(col).strip() for col in sheet.data.columns]
        missing = [col for col in expected if col not in actual]
        if missing:
            errors.append(f"{sheet.file_name} 缺少字段：{', '.join(missing)}")

        unnamed = [col for col in actual if col.startswith("Unnamed:")]
        if len(unnamed) == len(actual):
            errors.append(f"{sheet.file_name} 可能没有使用 header=4 读取真实表头。")

        if sheet.data.empty:
            warnings.append(f"{sheet.file_name} 没有数据行。")

    return ValidationResult(warnings=warnings, errors=errors)
