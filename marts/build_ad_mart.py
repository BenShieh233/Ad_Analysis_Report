from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd


def _between(df: pd.DataFrame, col: str, start: date, end: date) -> pd.DataFrame:
    if df.empty or col not in df:
        return df.copy()
    dates = pd.to_datetime(df[col], errors="coerce").dt.date
    return df.loc[(dates >= start) & (dates <= end)].copy()


def _ratio(numerator: float, denominator: float) -> float | None:
    if denominator and denominator != 0:
        return numerator / denominator
    return None


def _add_metrics(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["roas"] = out["ad_sales"].div(out["spend"]).where(out["spend"] > 0)
    out["acos"] = out["spend"].div(out["ad_sales"]).where(out["ad_sales"] > 0)
    out["ctr"] = out["clicks"].div(out["impressions"]).where(out["impressions"] > 0)
    out["cpc"] = out["spend"].div(out["clicks"]).where(out["clicks"] > 0)
    out["cpm"] = (out["spend"].div(out["impressions"]) * 1000).where(out["impressions"] > 0)
    return out


def build_daily_mart(normalized: dict[str, pd.DataFrame], start: date, end: date) -> pd.DataFrame:
    promoted = normalized.get("promoted_sales", pd.DataFrame())
    purchased = normalized.get("purchased_sales", pd.DataFrame())

    if promoted.empty:
        daily = pd.DataFrame(columns=["activity_date", "spend", "ad_sales", "clicks", "impressions"])
    else:
        p = _between(promoted, "activity_date", start, end)
        daily = (
            p.groupby("activity_date", dropna=False)[["spend", "ad_sales", "clicks", "impressions"]]
            .sum()
            .reset_index()
        )

    if purchased.empty:
        daily["self_sales"] = 0.0
        daily["halo_sales"] = 0.0
    else:
        q = _between(purchased, "activity_date", start, end)
        sales = (
            q.assign(
                self_sales=lambda x: x["purchased_sales"].where(x["is_self_sale"], 0),
                halo_sales=lambda x: x["purchased_sales"].where(x["is_halo_sale"], 0),
            )
            .groupby("activity_date", dropna=False)[["self_sales", "halo_sales"]]
            .sum()
            .reset_index()
        )
        daily = daily.merge(sales, on="activity_date", how="outer")

    for col in ["spend", "ad_sales", "clicks", "impressions", "self_sales", "halo_sales"]:
        if col not in daily:
            daily[col] = 0.0
    daily = daily.fillna(0)
    daily["purchased_sales"] = daily["self_sales"] + daily["halo_sales"]
    daily = _add_metrics(daily)
    daily["halo_pct"] = daily["halo_sales"].div(daily["purchased_sales"]).where(daily["purchased_sales"] > 0)
    return daily.sort_values("activity_date")


def build_weekly_mart(normalized: dict[str, pd.DataFrame], start: date, end: date) -> pd.DataFrame:
    promoted = normalized.get("promoted_sales", pd.DataFrame())
    if promoted.empty:
        return pd.DataFrame()
    p = _between(promoted, "activity_date", start, end).copy()
    p["week_start"] = pd.to_datetime(p["activity_date"]).dt.to_period("W-SUN").dt.start_time.dt.date
    weekly = p.groupby("week_start")[["spend", "ad_sales", "clicks", "impressions"]].sum().reset_index()
    return _add_metrics(weekly).sort_values("week_start")


def build_campaign_mart(normalized: dict[str, pd.DataFrame], start: date, end: date, top_n: int) -> pd.DataFrame:
    promoted = normalized.get("promoted_sales", pd.DataFrame())
    if promoted.empty:
        return pd.DataFrame()
    p = _between(promoted, "activity_date", start, end)
    grouped = (
        p.groupby(["campaign_id", "campaign_name"], dropna=False)[["spend", "ad_sales", "clicks", "impressions"]]
        .sum()
        .reset_index()
    )
    return _add_metrics(grouped).sort_values("spend", ascending=False).head(top_n)


def build_sku_mart(normalized: dict[str, pd.DataFrame], start: date, end: date, top_n: int) -> pd.DataFrame:
    promoted = normalized.get("promoted_sales", pd.DataFrame())
    purchased = normalized.get("purchased_sales", pd.DataFrame())
    if promoted.empty:
        return pd.DataFrame()

    p = _between(promoted, "activity_date", start, end)
    sku = (
        p.groupby(["promoted_omsid", "promoted_omsid_description"], dropna=False)[
            ["spend", "ad_sales", "clicks", "impressions"]
        ]
        .sum()
        .reset_index()
    )

    if not purchased.empty:
        q = _between(purchased, "activity_date", start, end)
        sales = (
            q.assign(
                self_sales=lambda x: x["purchased_sales"].where(x["is_self_sale"], 0),
                halo_sales=lambda x: x["purchased_sales"].where(x["is_halo_sale"], 0),
            )
            .groupby("promoted_omsid", dropna=False)[["self_sales", "halo_sales"]]
            .sum()
            .reset_index()
        )
        sku = sku.merge(sales, on="promoted_omsid", how="left")
    else:
        sku["self_sales"] = 0.0
        sku["halo_sales"] = 0.0

    sku[["self_sales", "halo_sales"]] = sku[["self_sales", "halo_sales"]].fillna(0)
    sku["purchased_sales"] = sku["self_sales"] + sku["halo_sales"]
    sku = _add_metrics(sku)
    sku["halo_pct"] = sku["halo_sales"].div(sku["purchased_sales"]).where(sku["purchased_sales"] > 0)
    return sku.sort_values("spend", ascending=False).head(top_n)


def build_summary(daily: pd.DataFrame, normalized: dict[str, pd.DataFrame]) -> dict[str, Any]:
    spend = float(daily["spend"].sum()) if not daily.empty else 0.0
    ad_sales = float(daily["ad_sales"].sum()) if not daily.empty else 0.0
    clicks = float(daily["clicks"].sum()) if not daily.empty else 0.0
    impressions = float(daily["impressions"].sum()) if not daily.empty else 0.0
    self_sales = float(daily["self_sales"].sum()) if "self_sales" in daily else 0.0
    halo_sales = float(daily["halo_sales"].sum()) if "halo_sales" in daily else 0.0
    purchased_sales = self_sales + halo_sales

    promoted = normalized.get("promoted_sales", pd.DataFrame())
    return {
        "total_spend": spend,
        "total_ad_sales": ad_sales,
        "total_clicks": clicks,
        "total_impressions": impressions,
        "roas": _ratio(ad_sales, spend),
        "acos": _ratio(spend, ad_sales),
        "ctr": _ratio(clicks, impressions),
        "cpc": _ratio(spend, clicks),
        "cpm": _ratio(spend * 1000, impressions),
        "self_sales": self_sales,
        "halo_sales": halo_sales,
        "purchased_sales": purchased_sales,
        "halo_pct": _ratio(halo_sales, purchased_sales),
        "active_campaign_count": int(promoted["campaign_id"].nunique()) if not promoted.empty else 0,
        "promoted_sku_count": int(promoted["promoted_omsid"].nunique()) if not promoted.empty else 0,
        "ad_cvr": None,
    }


def build_ad_marts(
    normalized: dict[str, pd.DataFrame],
    start: date,
    end: date,
    config: dict[str, Any],
) -> dict[str, Any]:
    daily = build_daily_mart(normalized, start, end)
    weekly = build_weekly_mart(normalized, start, end)
    campaign = build_campaign_mart(
        normalized,
        start,
        end,
        int(config["ads"]["top_n"]["campaigns_by_spend"]),
    )
    sku = build_sku_mart(
        normalized,
        start,
        end,
        int(config["ads"]["top_n"]["promoted_omsids_by_spend"]),
    )
    return {
        "summary": build_summary(daily, normalized),
        "daily": daily,
        "weekly": weekly,
        "campaign": campaign,
        "sku": sku,
    }
