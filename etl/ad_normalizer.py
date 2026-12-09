from __future__ import annotations

import re
from pathlib import Path
from datetime import date, timedelta
import pandas as pd

from etl.ad_loader import LoadedSheet


ID_COLUMNS = {
    "campaign_id",
    "platform_id",
    "promoted_brand_id",
    "promoted_pvendor_number",
    "promoted_dept_number",
    "promoted_class_number",
    "promoted_omsid",
    "purchased_sku_raw",
    "purchased_omsid",
    "purchased_dept_number",
    "purchased_class_number",
}


def clean_number(series: pd.Series) -> pd.Series:
    text = series.astype("string").str.strip()
    text = text.str.replace(r"[\$,]", "", regex=True)
    text = text.str.replace("%", "", regex=False)
    text = text.replace({"": pd.NA, "nan": pd.NA, "None": pd.NA, "-": pd.NA})
    return pd.to_numeric(text, errors="coerce")


def clean_percent(series: pd.Series) -> pd.Series:
    text = series.astype("string").str.strip()
    has_percent = text.str.contains("%", regex=False, na=False)
    values = clean_number(text)
    values = values.where(~has_percent, values / 100)
    return values


def clean_date(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors="coerce").dt.date


def clean_text(series: pd.Series) -> pd.Series:
    return series.astype("string").str.strip().fillna("")


def _first_monday_of_february(year: int) -> date:
    d = date(year, 2, 1)
    # weekday(): Monday=0, Sunday=6
    offset = (0 - d.weekday()) % 7
    return d + timedelta(days=offset)


def _to_int_series(s: pd.Series) -> pd.Series:
    return (
        s.astype("string")
         .str.extract(r"(\d+)", expand=False)   
         .astype("Float64")
         .astype("Int64")
    )


def fiscal_week_range_series(fiscal_year: pd.Series, fiscal_week: pd.Series):
    years = pd.unique(fiscal_year.dropna())
    start_map = {y: _first_monday_of_february(int(y)) for y in years}

    start_of_fy = fiscal_year.map(start_map).astype("datetime64[ns]")  
    week_start = start_of_fy + pd.to_timedelta((fiscal_week - 1) * 7, unit="D")
    week_end = week_start + pd.Timedelta(days=6)

    return week_start, week_end


def aggregate_by_week_and_campaign(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    sum_cols = ["clicks", "impressions", "ad_sales", "spend"]
    df[sum_cols] = df[sum_cols].apply(pd.to_numeric, errors="coerce")

    group_cols = ["row_period_text", "campaign_id"]
    df_sum = df.groupby(group_cols, as_index=False)[sum_cols].sum()

    # Remaining fields: Prefer rows with non-empty product_group within the same group; 
    # fall back to empty product_group rows if none.
    df["_pg_valid"] = df["product_group"].notna() & (df["product_group"] != "")
    df_sorted = df.sort_values(
        by=group_cols + ["_pg_valid"],
        ascending=[True] * len(group_cols) + [False]
    )
    
    other_cols = [c for c in df.columns if c not in group_cols + sum_cols + ["_pg_valid"]]
    df_other = df_sorted.groupby(group_cols, as_index=False)[other_cols].first()
    result = pd.merge(df_sum, df_other, on=group_cols, how="left")

    return result


def recompute_common_metrics(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if {"ad_sales", "spend"}.issubset(out.columns):
        out["roas"] = out["ad_sales"].div(out["spend"]).where(out["spend"] > 0)
        out["acos"] = out["spend"].div(out["ad_sales"]).where(out["ad_sales"] > 0)
    if {"clicks", "impressions"}.issubset(out.columns):
        out["ctr"] = out["clicks"].div(out["impressions"]).where(out["impressions"] > 0)
    if {"spend", "clicks"}.issubset(out.columns):
        out["cpc"] = out["spend"].div(out["clicks"]).where(out["clicks"] > 0)
    if {"spend", "impressions"}.issubset(out.columns):
        out["cpm"] = (out["spend"].div(out["impressions"]) * 1000).where(out["impressions"] > 0)
    return out


def normalize_campaign_summary(sheet: LoadedSheet) -> pd.DataFrame:
    raw = sheet.data

    fiscal_year = _to_int_series(raw["Year"])
    fiscal_week = _to_int_series(raw["Week"])
    week_start, week_end = fiscal_week_range_series(fiscal_year, fiscal_week)

    df = pd.DataFrame(
        {
            "row_period_text": clean_text(raw["Week"]),
            "row_period_start": week_start,
            "row_period_end": week_end,
            "row_grain": "week",
            "ad_type": clean_text(raw["Ad Type"]),
            "effective_start_date": clean_date(raw["Effective Start Date"]),
            "date_created": clean_date(raw["Date Created"]),
            "campaign_id": clean_text(raw["Orange Access Campaign ID"]),
            "campaign_name": clean_text(raw["Orange Access Campaign Name"]),
            "campaign_status": clean_text(raw["Status"]),
            "product_count": clean_number(raw["Product Count"]),
            "product_group": clean_text(raw["Product Group"]),
            "source_ctr": clean_percent(raw["Click Through Rate (CTR)"]),
            "clicks": clean_number(raw["Clicks"]),
            "source_cpc": clean_number(raw["Cost Per Click (CPC)"]),
            "source_cpm": clean_number(raw["Cost Per Thousand Impressions (CPM)"]),
            "impressions": clean_number(raw["Impressions"]),
            "source_roas": clean_number(raw["Return on Ad Spend (ROAS) SPA"]),
            "ad_sales": clean_number(raw["SPA Sales"]),
            "spend": clean_number(raw["Total Spend"]),
        }
    )

    df = aggregate_by_week_and_campaign(df)
    
    return recompute_common_metrics(df)


def normalize_promoted_sales(sheet: LoadedSheet) -> pd.DataFrame:
    raw = sheet.data
    df = pd.DataFrame(
        {
            "activity_date": clean_date(raw["Day"]),
            "fiscal_or_calendar_year": clean_text(raw["Year"]),
            "month_name": clean_text(raw["Month Name"]),
            "fiscal_week": clean_text(raw["Week"]),
            "promoted_reporting_brand": clean_text(raw["Promoted Reporting Brand"]),
            "promoted_brand_id": clean_text(raw["Promoted Brand ID"]),
            "promoted_pvendor_number": clean_text(raw["Promoted PVendor Number"]),
            "campaign_name": clean_text(raw["Orange Access Campaign Name"]),
            "campaign_id": clean_text(raw["Orange Access Campaign ID"]),
            "platform": clean_text(raw["Platform"]),
            "platform_id": clean_text(raw["Platform Campaign ID"]),
            "schedule_start_date": clean_date(raw["Scheduled Start Date"]),
            "schedule_end_date": clean_date(raw["Scheduled End Date"]),
            "lifetime_budget": clean_number(raw["Lifetime Budget"]),
            "promoted_dept_number": clean_text(raw["Promoted Dept Number"]),
            "promoted_dept_name": clean_text(raw["Promoted Dept Name"]),
            "promoted_class_number": clean_text(raw["Promoted Class Number"]),
            "promoted_class_name": clean_text(raw["Promoted Class Name"]),
            "promoted_omsid": clean_text(raw["Promoted OMSID Number"]),
            "promoted_omsid_description": clean_text(raw["Promoted OMSID Description"]),
            "clicks": clean_number(raw["Clicks"]),
            "impressions": clean_number(raw["Impressions"]),
            "ad_sales": clean_number(raw["SPA Sales"]),
            "spend": clean_number(raw["Total Spend"]),
            "source_roas": clean_number(raw["Return on Ad Spend (ROAS) SPA"]),
        }
    )
    return recompute_common_metrics(df)


def normalize_purchased_sales(sheet: LoadedSheet) -> pd.DataFrame:
    raw = sheet.data
    df = pd.DataFrame(
        {
            "activity_date": clean_date(raw["Day"]),
            "fiscal_or_calendar_year": clean_text(raw["Year"]),
            "month_name": clean_text(raw["Month Name"]),
            "fiscal_week": clean_text(raw["Week"]),
            "promoted_reporting_brand": clean_text(raw["Promoted Reporting Brand"]),
            "promoted_brand_id": clean_text(raw["Promoted Brand ID"]),
            "promoted_pvendor_number": clean_text(raw["Promoted PVendor Number"]),
            "campaign_name": clean_text(raw["Orange Access Campaign Name"]),
            "campaign_id": clean_text(raw["Orange Access Campaign ID"]),
            "platform": clean_text(raw["Platform"]),
            "platform_id": clean_text(raw["Platform Campaign ID"]),
            "schedule_start_date": clean_date(raw["Scheduled Start Date"]),
            "schedule_end_date": clean_date(raw["Scheduled End Date"]),
            "promoted_dept_number": clean_text(raw["Promoted Dept Number"]),
            "promoted_dept_name": clean_text(raw["Promoted Dept Name"]),
            "promoted_class_number": clean_text(raw["Promoted Class Number"]),
            "promoted_class_name": clean_text(raw["Promoted Class Name"]),
            "promoted_omsid": clean_text(raw["Promoted OMSID Number"]),
            "promoted_omsid_description": clean_text(raw["Promoted OMSID Description"]),
            "purchased_dept_number": clean_text(raw["Purchased Dept Number"]),
            "purchased_dept_name": clean_text(raw["Purchased Dept Name"]),
            "purchased_class_number": clean_text(raw["Purchased Class Number"]),
            "purchased_class_name": clean_text(raw["Purchased Class Name"]),
            "purchased_sku_raw": clean_text(raw["Purchased SKU Number"]),
            "purchased_sku_description": clean_text(raw["Purchased SKU Description"]),
            "purchased_omsid": clean_text(raw["Purchased OMSID Number"]),
            "purchased_omsid_description": clean_text(raw["Purchased OMSID Description"]),
            "transaction_type": clean_text(raw["Transaction Type"]),
            "purchased_sales": clean_number(raw["SPA Sales"]),
        }
    )
    df["is_self_sale"] = df["promoted_omsid"].eq(df["purchased_omsid"])
    df["is_halo_sale"] = ~df["is_self_sale"]
    return df


def normalize_loaded_sheets(loaded: dict[str, LoadedSheet]) -> dict[str, pd.DataFrame]:
    normalized: dict[str, pd.DataFrame] = {}
    if "campaign_summary" in loaded:
        normalized["campaign_summary"] = normalize_campaign_summary(loaded["campaign_summary"])
    if "promoted_sales" in loaded:
        normalized["promoted_sales"] = normalize_promoted_sales(loaded["promoted_sales"])
    if "purchased_sales" in loaded:
        normalized["purchased_sales"] = normalize_purchased_sales(loaded["purchased_sales"])
    return normalized


def write_normalized_csvs(
    normalized: dict[str, pd.DataFrame],
    normalized_root: str | Path,
    package_id: str,
) -> dict[str, str]:
    out_dir = Path(normalized_root) / package_id
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    names = {
        "campaign_summary": "ad_campaign_summary.csv",
        "promoted_sales": "ad_promoted_sales.csv",
        "purchased_sales": "ad_purchased_sales.csv",
    }
    for key, df in normalized.items():
        path = out_dir / names[key]
        df.to_csv(path, index=False, encoding="utf-8-sig")
        paths[key] = str(path)
    return paths
