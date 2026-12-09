from __future__ import annotations

from dataclasses import dataclass

from etl.ad_loader import LoadedSheet


EXPECTED_COLUMNS: dict[str, list[str]] = {
    "campaign_summary": [
        "Year",
        "Week",
        "Ad Type",
        "Effective Start Date",
        "Date Created",
        "Orange Access Campaign ID",
        "Orange Access Campaign Name",
        "Status",
        "Product Count",
        "Product Group",
        "Click Through Rate (CTR)",
        "Clicks",
        "Cost Per Click (CPC)",
        "Cost Per Thousand Impressions (CPM)",
        "Impressions",
        "Return on Ad Spend (ROAS) SPA",
        "SPA Sales",
        "Total Spend",
    ],
    "promoted_sales": [
        "Year",
        "Month Name",
        "Week",
        "Day",
        "Promoted Reporting Brand",
        "Promoted Brand ID",
        "Promoted PVendor Number",
        "Orange Access Campaign Name",
        "Orange Access Campaign ID",
        "Platform",
        "Platform Campaign ID",
        "Scheduled Start Date",
        "Scheduled End Date",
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
        "Total Spend",
        "Return on Ad Spend (ROAS) SPA",
    ],
    "purchased_sales": [
        "Year",
        "Month Name",
        "Week",
        "Day",
        "Promoted Reporting Brand",
        "Promoted Brand ID",
        "Promoted PVendor Number",
        "Orange Access Campaign Name",
        "Orange Access Campaign ID",
        "Platform",
        "Platform Campaign ID",
        "Scheduled Start Date",
        "Scheduled End Date",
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
