from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pandas as pd


def safe_ratio(numerator: float, denominator: float) -> float | None:
    if denominator and denominator != 0:
        return numerator / denominator
    return None


def date_coverage(df: pd.DataFrame, date_col: str, start: date, end: date) -> dict[str, Any]:
    if df.empty or date_col not in df:
        return {
            "min_date": None,
            "max_date": None,
            "unique_days": 0,
            "expected_days": (end - start).days + 1,
            "missing_days": [],
        }

    dates = pd.to_datetime(df[date_col], errors="coerce").dt.date.dropna()
    actual = {d for d in dates if start <= d <= end}
    expected = {start + timedelta(days=i) for i in range((end - start).days + 1)}
    missing = sorted(expected - actual)
    return {
        "min_date": min(actual).isoformat() if actual else None,
        "max_date": max(actual).isoformat() if actual else None,
        "unique_days": len(actual),
        "expected_days": len(expected),
        "missing_days": [d.isoformat() for d in missing],
    }


def campaign_promoted_spend_reconciliation(
    campaign: pd.DataFrame,
    promoted: pd.DataFrame,
    analysis_start: date,
    analysis_end: date,
) -> dict[str, Any]:
    raw_campaign_spend = float(campaign["spend"].sum())
    raw_promoted_spend = float(promoted["spend"].sum())

    campaign_scope = campaign.copy()
    excluded_non_pla_spend = 0.0
    if "ad_type" in campaign_scope.columns and campaign_scope["ad_type"].eq("PLA").any():
        non_pla = campaign_scope[~campaign_scope["ad_type"].eq("PLA")]
        excluded_non_pla_spend = float(non_pla["spend"].sum())
        campaign_scope = campaign_scope[campaign_scope["ad_type"].eq("PLA")]

    starts = pd.to_datetime(campaign_scope["row_period_start"], errors="coerce").dt.date
    in_scope = starts.ge(analysis_start) & starts.le(analysis_end)
    excluded_partial_start_spend = float(campaign_scope.loc[~in_scope, "spend"].sum())
    campaign_scope = campaign_scope.loc[in_scope].copy()

    compare_week_starts = set(
        pd.to_datetime(campaign_scope["row_period_start"], errors="coerce").dt.date.dropna()
    )
    promoted_scope = promoted.copy()
    activity_dates = pd.to_datetime(promoted_scope["activity_date"], errors="coerce")
    week_starts = (activity_dates - pd.to_timedelta(activity_dates.dt.weekday, unit="D")).dt.date
    if compare_week_starts:
        promoted_scope = promoted_scope.loc[week_starts.isin(compare_week_starts)]

    campaign_spend = float(campaign_scope["spend"].sum())
    promoted_spend = float(promoted_scope["spend"].sum())
    return {
        "campaign_spend": campaign_spend,
        "promoted_spend": promoted_spend,
        "diff": promoted_spend - campaign_spend,
        "raw_campaign_spend": raw_campaign_spend,
        "raw_promoted_spend": raw_promoted_spend,
        "raw_diff": raw_promoted_spend - raw_campaign_spend,
        "excluded_non_pla_campaign_spend": excluded_non_pla_spend,
        "excluded_partial_start_campaign_spend": excluded_partial_start_spend,
        "compare_week_count": len(compare_week_starts),
        "scope": "Campaign Summary PLA rows with row_period_start inside analysis window; Promoted Sales rows whose week_start matches those Campaign Summary intervals.",
    }


def build_qc(
    normalized: dict[str, pd.DataFrame],
    validation_warnings: list[str],
    validation_errors: list[str],
    analysis_start: date,
    analysis_end: date,
    config: dict[str, Any],
) -> dict[str, Any]:
    warnings = list(validation_warnings)
    errors = list(validation_errors)
    coverage: dict[str, Any] = {}

    if "promoted_sales" in normalized:
        coverage["promoted_sales"] = date_coverage(
            normalized["promoted_sales"], "activity_date", analysis_start, analysis_end
        )
    if "purchased_sales" in normalized:
        coverage["purchased_sales"] = date_coverage(
            normalized["purchased_sales"], "activity_date", analysis_start, analysis_end
        )
    if "campaign_summary" in normalized:
        campaign = normalized["campaign_summary"]
        starts = pd.to_datetime(campaign["row_period_start"], errors="coerce").dt.date.dropna()
        ends = pd.to_datetime(campaign["row_period_end"], errors="coerce").dt.date.dropna()
        coverage["campaign_summary"] = {
            "min_date": min(starts).isoformat() if not starts.empty else None,
            "max_date": max(ends).isoformat() if not ends.empty else None,
            "unique_days": None,
            "expected_days": (analysis_end - analysis_start).days + 1,
            "missing_days": [],
        }

    for key, item in coverage.items():
        if item.get("missing_days"):
            warnings.append(
                f"{key} 在分析区间缺少 {len(item['missing_days'])} 天数据。"
            )

    reconciliation = {}
    promoted = normalized.get("promoted_sales")
    campaign = normalized.get("campaign_summary")
    purchased = normalized.get("purchased_sales")
    tolerance_abs = float(config["ads"]["reconciliation"]["amount_tolerance_abs"])
    tolerance_pct = float(config["ads"]["reconciliation"]["amount_tolerance_pct"])

    if promoted is not None and campaign is not None:
        reconciliation["campaign_vs_promoted_spend"] = campaign_promoted_spend_reconciliation(
            campaign,
            promoted,
            analysis_start,
            analysis_end,
        )
        campaign_spend = reconciliation["campaign_vs_promoted_spend"]["campaign_spend"]
        spend_diff = reconciliation["campaign_vs_promoted_spend"]["diff"]
        allowed = max(tolerance_abs, abs(campaign_spend) * tolerance_pct)
        if abs(spend_diff) > allowed:
            warnings.append(
                f"Campaign Summary spend 与 Promoted Sales spend 差异为 {spend_diff:,.2f}。"
            )

    if promoted is not None and purchased is not None:
        promoted_sales = float(promoted["ad_sales"].sum())
        purchased_sales = float(purchased["purchased_sales"].sum())
        reconciliation["promoted_vs_purchased_sales"] = {
            "promoted_ad_sales": promoted_sales,
            "purchased_sales": purchased_sales,
            "diff": promoted_sales - purchased_sales,
        }

    status = "pass"
    if warnings:
        status = "warning"
    if errors:
        status = "error"

    return {
        "status": status,
        "warnings": warnings,
        "errors": errors,
        "coverage": coverage,
        "reconciliation": reconciliation,
    }
