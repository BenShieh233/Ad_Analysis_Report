from __future__ import annotations

import hashlib
import html
import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
from jinja2 import Environment, FileSystemLoader, select_autoescape


METRICS = [
    {"key": "spend", "label": "Spend", "format": "currency"},
    {"key": "ad_sales", "label": "Ad Sales", "format": "currency"},
    {"key": "roas", "label": "ROAS", "format": "roas"},
    {"key": "acos", "label": "ACoS", "format": "percent"},
    {"key": "ctr", "label": "CTR", "format": "percent"},
    {"key": "cpc", "label": "CPC", "format": "currency"},
    {"key": "cpm", "label": "CPM", "format": "currency"},
    {"key": "self_sales", "label": "Self Sales", "format": "currency"},
    {"key": "halo_sales", "label": "Halo Sales", "format": "currency"},
    {"key": "halo_pct", "label": "Halo %", "format": "percent"},
]


def fmt_currency(value: Any) -> str:
    if value is None or pd.isna(value):
        return "N/A"
    return f"${float(value):,.2f}"


def fmt_number(value: Any, digits: int = 0) -> str:
    if value is None or pd.isna(value):
        return "N/A"
    return f"{float(value):,.{digits}f}"


def dataframe_table(df: pd.DataFrame, columns: list[tuple[str, str, str]], limit: int | None = None) -> str:
    if df.empty:
        return '<div class="empty-state">当前没有可展示的数据。</div>'
    show = df.head(limit) if limit else df
    head = "".join(f"<th>{html.escape(label)}</th>" for _, label, _ in columns)
    rows = []
    for _, row in show.iterrows():
        cells = []
        for key, _, kind in columns:
            value = row.get(key)
            if kind == "currency":
                text = fmt_currency(value)
            elif kind == "number":
                text = fmt_number(value)
            else:
                text = "" if value is None or pd.isna(value) else str(value)
            cells.append(f"<td>{html.escape(text)}</td>")
        rows.append("<tr>" + "".join(cells) + "</tr>")
    return f'<table class="summary-table"><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table>'


def formula_block() -> str:
    formulas = [
        ("Spend", "Promoted Sales.spend 求和；Campaign Summary 只用于广告层核对"),
        ("Ad Sales", "Promoted Sales.ad_sales 求和，即 SPA Sales"),
        ("Clicks", "Promoted Sales.clicks 求和"),
        ("Impressions", "Promoted Sales.impressions 求和"),
        ("Purchased Sales", "Purchased Sales.purchased_sales 求和，即 Self Sales + Halo Sales"),
        ("ROAS", "Ad Sales / Spend"),
        ("ACoS", "Spend / Ad Sales"),
        ("CTR", "Clicks / Impressions"),
        ("CPC", "Spend / Clicks"),
        ("CPM", "Spend / Impressions * 1000"),
        ("Self Sales", "sum(purchased_sales where promoted_omsid == purchased_omsid)"),
        ("Halo Sales", "sum(purchased_sales where promoted_omsid != purchased_omsid)"),
        ("Halo %", "Halo Sales / Purchased Sales"),
        ("Window Status", "广告视图中的窗口状态。当前选择窗口内观察到该 Campaign 的 Promoted Sales 记录时为 Active，否则为 Inactive。"),
        ("Platform Status", "Campaign Summary 原始 Status 的最新值，作为后台平台状态参考，不替代窗口内投放判断。"),
        ("上一周期", "紧邻当前开始日前的同长度日期区间；若该区间超出文件覆盖范围，则显示 N/A"),
        ("上周同期", "把当前选择区间整体向前平移 7 天；若该区间超出文件覆盖范围，则显示 N/A"),
        ("Ad CVR", "N/A：当前三张输入表没有 units 字段"),
    ]
    return dataframe_table(
        pd.DataFrame(formulas, columns=["metric", "formula"]),
        [("metric", "指标", "text"), ("formula", "计算说明", "text")],
    )


def formula_block() -> str:
    formulas = [
        ("Spend", "Promoted Sales 中 Spend 求和；Campaign Summary 仅用于广告层核对。"),
        ("Ad Sales", "Promoted Sales 中 SPA Sales 求和。"),
        ("Clicks", "Promoted Sales 中 Clicks 求和。"),
        ("Impressions", "Promoted Sales 中 Impressions 求和。"),
        ("Purchased Sales", "Purchased Sales 中 SPA Sales 求和，等于 Self Sales + Halo Sales。"),
        ("ROAS", "Ad Sales / Spend。"),
        ("ACoS", "Spend / Ad Sales。"),
        ("CTR", "Clicks / Impressions。"),
        ("CPC", "Spend / Clicks。"),
        ("CPM", "Spend / Impressions * 1000。"),
        ("Self Sales", "当前 SKU 口径下，promoted_omsid 与 purchased_omsid 相同的 purchased sales。"),
        ("Halo Sales", "当前 SKU 口径下，promoted_omsid 与 purchased_omsid 不同的 purchased sales。"),
        ("Halo %", "Halo Sales / Purchased Sales。"),
        ("Window Status", "广告视图中的窗口状态。当前选择窗口内观察到该 Campaign 的 Promoted Sales 记录时为 Active，否则为 Inactive。"),
        ("Platform Status", "Campaign Summary 原始 Status 的最新值，作为后台平台状态参考，不替代窗口内投放判断。"),
        ("上一周期", "紧邻当前开始日前的同长度日期区间；如果该区间超出文件覆盖范围，则显示 N/A。"),
        ("上周同期", "将当前选择区间整体向前平移 7 天；如果该区间超出文件覆盖范围，则显示 N/A。"),
        ("Ad CVR", "N/A：当前三张输入表没有 units 字段，暂不计算。"),
    ]
    return dataframe_table(
        pd.DataFrame(formulas, columns=["metric", "formula"]),
        [("metric", "指标", "text"), ("formula", "计算说明", "text")],
    )


def qc_body(qc: dict[str, Any]) -> str:
    rows = []
    for key, value in qc.get("coverage", {}).items():
        rows.append(
            {
                "source": key,
                "actual": f"{value.get('min_date') or 'N/A'} to {value.get('max_date') or 'N/A'}",
                "days": value.get("unique_days") if value.get("unique_days") is not None else "N/A",
                "missing": len(value.get("missing_days") or []),
            }
        )
    coverage = dataframe_table(
        pd.DataFrame(rows),
        [
            ("source", "Source", "text"),
            ("actual", "Actual Coverage", "text"),
            ("days", "Unique Days", "text"),
            ("missing", "Missing Days", "text"),
        ],
    )
    notes = qc.get("warnings", []) + qc.get("errors", [])
    if notes:
        note_html = "<ul>" + "".join(f"<li>{html.escape(item)}</li>" for item in notes) + "</ul>"
    else:
        note_html = '<div class="empty-state">未发现阻断性 QC 问题。</div>'
    return f"{coverage}{note_html}"


def _ratio(num: float, den: float) -> float | None:
    return num / den if den else None


def _finish_metrics(row: dict[str, Any]) -> dict[str, Any]:
    row["purchased_sales"] = row.get("self_sales", 0) + row.get("halo_sales", 0)
    row["roas"] = _ratio(row.get("ad_sales", 0), row.get("spend", 0))
    row["acos"] = _ratio(row.get("spend", 0), row.get("ad_sales", 0))
    row["ctr"] = _ratio(row.get("clicks", 0), row.get("impressions", 0))
    row["cpc"] = _ratio(row.get("spend", 0), row.get("clicks", 0))
    row["cpm"] = _ratio(row.get("spend", 0) * 1000, row.get("impressions", 0))
    row["halo_pct"] = _ratio(row.get("halo_sales", 0), row.get("purchased_sales", 0))
    return row


def _json_safe(value: Any) -> Any:
    if pd.isna(value):
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def _records(df: pd.DataFrame) -> list[dict[str, Any]]:
    return [{key: _json_safe(value) for key, value in row.items()} for row in df.to_dict("records")]


def _script_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")


def _slug(kind: str, key: str) -> str:
    digest = hashlib.sha1(f"{kind}:{key}".encode("utf-8")).hexdigest()[:12]
    return f"{kind}_{digest}.html"


def _entity_daily(
    normalized: dict[str, pd.DataFrame],
    key_col: str,
    label_col: str,
) -> pd.DataFrame:
    promoted = normalized.get("promoted_sales", pd.DataFrame())
    purchased = normalized.get("purchased_sales", pd.DataFrame())
    if promoted.empty:
        return pd.DataFrame()

    group_cols = [key_col, label_col, "activity_date"]
    promoted_daily = (
        promoted.groupby(group_cols, dropna=False)[["spend", "ad_sales", "clicks", "impressions"]]
        .sum()
        .reset_index()
    )

    if purchased.empty:
        promoted_daily["self_sales"] = 0.0
        promoted_daily["halo_sales"] = 0.0
    else:
        sales = (
            purchased.assign(
                self_sales=lambda x: x["purchased_sales"].where(x["is_self_sale"], 0),
                halo_sales=lambda x: x["purchased_sales"].where(x["is_halo_sale"], 0),
            )
            .groupby([key_col, "activity_date"], dropna=False)[["self_sales", "halo_sales"]]
            .sum()
            .reset_index()
        )
        promoted_daily = promoted_daily.merge(sales, on=[key_col, "activity_date"], how="left")

    promoted_daily[["self_sales", "halo_sales"]] = promoted_daily[["self_sales", "halo_sales"]].fillna(0)
    for col in ["spend", "ad_sales", "clicks", "impressions", "self_sales", "halo_sales"]:
        promoted_daily[col] = promoted_daily[col].astype(float)
    return promoted_daily.sort_values([key_col, "activity_date"])


def _entity_summaries(entity_daily: pd.DataFrame, key_col: str, label_col: str) -> pd.DataFrame:
    if entity_daily.empty:
        return pd.DataFrame()
    summary = (
        entity_daily.groupby([key_col, label_col], dropna=False)[
            ["spend", "ad_sales", "clicks", "impressions", "self_sales", "halo_sales"]
        ]
        .sum()
        .reset_index()
    )
    rows = []
    for row in summary.to_dict("records"):
        rows.append(_finish_metrics(row))
    return pd.DataFrame(rows).sort_values("spend", ascending=False)


def _campaign_sku_daily(normalized: dict[str, pd.DataFrame]) -> pd.DataFrame:
    promoted = normalized.get("promoted_sales", pd.DataFrame())
    if promoted.empty:
        return pd.DataFrame()
    cols = [
        "campaign_id",
        "campaign_name",
        "activity_date",
        "promoted_omsid",
        "promoted_omsid_description",
        "spend",
        "ad_sales",
    ]
    available = [col for col in cols if col in promoted]
    rows = promoted[available].copy()
    rows["spend"] = rows["spend"].astype(float)
    rows["ad_sales"] = rows["ad_sales"].astype(float)
    return (
        rows.groupby(
            ["campaign_id", "campaign_name", "activity_date", "promoted_omsid", "promoted_omsid_description"],
            dropna=False,
        )[["spend", "ad_sales"]]
        .sum()
        .reset_index()
        .sort_values(["campaign_id", "activity_date", "promoted_omsid"])
    )


def _campaign_lifecycle(normalized: dict[str, pd.DataFrame]) -> pd.DataFrame:
    promoted = normalized.get("promoted_sales", pd.DataFrame())
    if promoted.empty:
        return pd.DataFrame()
    rows = (
        promoted.groupby(["campaign_id", "campaign_name"], dropna=False)
        .agg(
            campaign_first_date=("activity_date", "min"),
            campaign_last_date=("activity_date", "max"),
            campaign_total_days=("activity_date", lambda x: pd.to_datetime(x, errors="coerce").dt.date.nunique()),
            campaign_total_sku_count=("promoted_omsid", "nunique"),
        )
        .reset_index()
    )
    return rows


def _campaign_platform_status(normalized: dict[str, pd.DataFrame]) -> pd.DataFrame:
    campaign = normalized.get("campaign_summary", pd.DataFrame())
    if campaign.empty or "campaign_status" not in campaign:
        return pd.DataFrame(columns=["campaign_id", "platform_status"])
    rows = campaign[["campaign_id", "row_period_end", "campaign_status"]].copy()
    rows["row_period_end"] = pd.to_datetime(rows["row_period_end"], errors="coerce")
    rows = rows.sort_values(["campaign_id", "row_period_end"])
    return rows.groupby("campaign_id", dropna=False).tail(1)[["campaign_id", "campaign_status"]].rename(
        columns={"campaign_status": "platform_status"}
    )


def _sku_campaign_lifecycle(normalized: dict[str, pd.DataFrame]) -> pd.DataFrame:
    promoted = normalized.get("promoted_sales", pd.DataFrame())
    if promoted.empty:
        return pd.DataFrame()
    rows = (
        promoted.groupby(
            ["promoted_omsid", "promoted_omsid_description", "campaign_id", "campaign_name"],
            dropna=False,
        )
        .agg(
            first_date=("activity_date", "min"),
            last_date=("activity_date", "max"),
            active_days=("activity_date", lambda x: pd.to_datetime(x, errors="coerce").dt.date.nunique()),
            spend=("spend", "sum"),
            ad_sales=("ad_sales", "sum"),
        )
        .reset_index()
    )
    return rows.sort_values(["promoted_omsid", "first_date", "campaign_id"])


def _data_bounds(normalized: dict[str, pd.DataFrame]) -> dict[str, str]:
    dates = []
    for key in ["promoted_sales", "purchased_sales"]:
        df = normalized.get(key, pd.DataFrame())
        if not df.empty and "activity_date" in df:
            series = pd.to_datetime(df["activity_date"], errors="coerce").dt.date.dropna()
            dates.extend(series.tolist())
    if not dates:
        return {"dataStart": "", "dataEnd": ""}
    return {"dataStart": min(dates).isoformat(), "dataEnd": max(dates).isoformat()}


def _halo_rows(normalized: dict[str, pd.DataFrame], key_col: str) -> list[dict[str, Any]]:
    purchased = normalized.get("purchased_sales", pd.DataFrame())
    if purchased.empty or key_col not in purchased:
        return []
    cols = [
        key_col,
        "activity_date",
        "purchased_omsid",
        "purchased_omsid_description",
        "purchased_sku_raw",
        "purchased_sales",
        "is_self_sale",
    ]
    available = [col for col in cols if col in purchased]
    rows = purchased[available].copy()
    rows["purchased_sales"] = rows["purchased_sales"].astype(float)
    return _records(rows)


def _main_payload(
    normalized: dict[str, pd.DataFrame],
    period: str,
    analysis_start: str,
    analysis_end: str,
) -> dict[str, Any]:
    campaign_daily = _entity_daily(normalized, "campaign_id", "campaign_name")
    sku_daily = _entity_daily(normalized, "promoted_omsid", "promoted_omsid_description")
    campaign_summary = _entity_summaries(campaign_daily, "campaign_id", "campaign_name")
    sku_summary = _entity_summaries(sku_daily, "promoted_omsid", "promoted_omsid_description")
    campaign_sku_daily = _campaign_sku_daily(normalized)
    campaign_lifecycle = _campaign_lifecycle(normalized)
    campaign_platform_status = _campaign_platform_status(normalized)
    sku_campaign_lifecycle = _sku_campaign_lifecycle(normalized)
    bounds = _data_bounds(normalized)

    campaign_links = {
        str(row["campaign_id"]): "details/" + _slug("campaign", str(row["campaign_id"]))
        for _, row in campaign_summary.iterrows()
    }
    sku_links = {
        str(row["promoted_omsid"]): "details/" + _slug("sku", str(row["promoted_omsid"]))
        for _, row in sku_summary.iterrows()
    }

    return {
        "period": period,
        "analysisStart": analysis_start,
        "analysisEnd": analysis_end,
        **bounds,
        "metrics": METRICS,
        "campaignKey": "campaign_id",
        "campaignLabel": "campaign_name",
        "skuKey": "promoted_omsid",
        "skuLabel": "promoted_omsid_description",
        "campaignDaily": _records(campaign_daily),
        "campaignSkuDaily": _records(campaign_sku_daily),
        "campaignLifecycle": _records(campaign_lifecycle),
        "campaignPlatformStatus": _records(campaign_platform_status),
        "skuCampaignLifecycle": _records(sku_campaign_lifecycle),
        "campaignHaloRows": _halo_rows(normalized, "campaign_id"),
        "skuHaloRows": _halo_rows(normalized, "promoted_omsid"),
        "skuDaily": _records(sku_daily),
        "campaignLinks": campaign_links,
        "skuLinks": sku_links,
    }


def interactive_workspace(payload: dict[str, Any]) -> str:
    payload_json = _script_json(payload)
    vis_script_path = Path("static/vendor/vis-network.min.js")
    if not vis_script_path.exists():
        raise FileNotFoundError(f"Missing local graph library: {vis_script_path}")
    vis_script = vis_script_path.read_text(encoding="utf-8").replace("</script>", "<\\/script>")
    metric_options = "".join(
        f'<option value="{item["key"]}">{html.escape(item["label"])}</option>' for item in METRICS
    )
    return f"""
<nav class="view-index" aria-label="视图目录">
  <div class="view-index-title">视图目录</div>
  <a href="#report-controls">报表控制</a>
  <a href="#tab-campaign">广告视图</a>
  <a href="#tab-sku">SKU 视图</a>
  <a href="#campaign-detail">广告详情</a>
  <a href="#sku-detail">SKU 详情</a>
  <a href="#metric-definitions">指标解释</a>
  <a href="#qc-coverage">QC 覆盖</a>
</nav>
<div class="report-controls" id="report-controls">
  <label>Start <input id="range-start" type="date" value="{html.escape(payload['analysisStart'])}"></label>
  <label>End <input id="range-end" type="date" value="{html.escape(payload['analysisEnd'])}"></label>
  <label>Metric <select id="main-metric">{metric_options}</select></label>
</div>
<div class="definition-note">
  <strong>Window Status：</strong>当前选择窗口内观察到该 Campaign 的 Promoted Sales 记录时为 Active；窗口内没有观察到记录时为 Inactive。
  <strong>Platform Status：</strong>Campaign Summary 原始 Status 的最新值，用于保留后台平台状态参考。
</div>
<div class="tabbar" role="tablist">
  <button class="tab-button active" data-tab="campaign">广告视图</button>
  <button class="tab-button" data-tab="sku">SKU视图</button>
</div>
<div class="tab-panel active" id="tab-campaign">
  <div class="table-search">
    <input id="campaign-search" type="search" placeholder="搜索 Campaign ID 或 Campaign Name">
  </div>
  <div id="campaign-kpis" class="metric-grid"></div>
  <div id="campaign-chart" class="chart-host"></div>
  <div id="campaign-table"></div>
  <div id="campaign-detail" class="inline-detail" hidden>
    <div class="inline-detail-header">
      <div>
        <h3 id="campaign-detail-title">Campaign Detail</h3>
        <p id="campaign-detail-subtitle"></p>
      </div>
      <button class="secondary-button" id="campaign-detail-close" type="button">Close</button>
    </div>
    <div class="definition-note">
      <strong>广告详情口径：</strong>所有 KPI、趋势和对比都只针对当前选中的 Campaign。
    </div>
    <div id="campaign-detail-kpis" class="metric-grid compact-metrics"></div>
    <div class="compare-grid" id="campaign-detail-compare"></div>
    <div id="campaign-detail-metric-chart" class="chart-host"></div>
    <div id="campaign-detail-halo-chart" class="chart-host"></div>
    <div id="campaign-trend-summary"></div>
    <div id="campaign-sku-movement"></div>
    <h3 class="subheading">Purchased SKU / Halo Breakdown</h3>
    <div id="campaign-detail-halo-breakdown"></div>
    <div id="campaign-detail-table"></div>
  </div>
</div>
<div class="tab-panel" id="tab-sku">
  <div class="table-search">
    <input id="sku-search" type="search" placeholder="搜索 Promoted OMSID、SKU 名称或关联 Campaign Name">
  </div>
  <div id="sku-kpis" class="metric-grid"></div>
  <div id="sku-chart" class="chart-host"></div>
  <div id="sku-table"></div>
  <div id="sku-detail" class="inline-detail" hidden>
    <div class="inline-detail-header">
      <div>
        <h3 id="sku-detail-title">SKU Detail</h3>
        <p id="sku-detail-subtitle"></p>
      </div>
      <button class="secondary-button" id="sku-detail-close" type="button">Close</button>
    </div>
    <div class="definition-note">
      <strong>SKU 详情口径：</strong>所有 KPI、趋势和对比都只针对当前选中的 Promoted OMSID。在“关联广告持续时间”中点击 Campaign ID 会跳转到广告主视图，并自动展开对应 Campaign 详情。
    </div>
    <div id="sku-detail-kpis" class="metric-grid compact-metrics"></div>
    <section id="sku-inventory-section" class="inventory-section">
      <div class="inventory-section-header">
        <div>
          <h3 class="subheading">Shipout 库存</h3>
          <p id="sku-inventory-snapshot" class="metric-sub"></p>
        </div>
        <span id="sku-inventory-source" class="inventory-source-badge"></span>
      </div>
      <div id="sku-inventory-message"></div>
      <div id="sku-inventory-cards" class="metric-grid compact-metrics"></div>
      <details class="inventory-metric-help">
        <summary>库存指标说明</summary>
        <div class="inventory-metric-help-grid">
          <div><strong>可用库存</strong><span>该 OMSID 命中的所有 Shipout SKU 的 Available Qty 合计。共享库存会在相关 OMSID 中重复显示，不能跨 OMSID 直接加总。</span></div>
          <div><strong>正常库存</strong><span>该 OMSID 命中的所有 Shipout SKU 的 Standard QoH 合计。</span></div>
          <div><strong>入库中</strong><span>该 OMSID 命中的所有 Shipout SKU 的 Inbounding Qty 合计。</span></div>
          <div><strong>出库中</strong><span>该 OMSID 命中的所有 Shipout SKU 的 Outbounding Qty 合计。</span></div>
          <div><strong>已匹配 Shipout SKU</strong><span>映射表中存在，并且在当前库存快照中找到记录的 Shipout SKU 数量。</span></div>
          <div><strong>缺失 Shipout SKU</strong><span>映射表中存在，但在当前库存快照中没有找到记录的 Shipout SKU 数量。</span></div>
          <div><strong>库存范围</strong><span>独占表示所有关联库存编码仅属于当前 OMSID；共享表示全部被其他 OMSID 共用；混合表示同时存在独占和共享编码。</span></div>
          <div><strong>匹配状态</strong><span>已匹配表示至少一个映射编码命中库存；有映射但无库存表示所有映射编码均未命中；无映射表示当前 OMSID 未维护 Shipout SKU。</span></div>
        </div>
      </details>
      <div class="inventory-layout">
        <div id="sku-inventory-network" class="inventory-network"></div>
        <div id="sku-inventory-node-detail" class="inventory-node-detail"></div>
      </div>
    </section>
    <div class="compare-grid" id="sku-detail-compare"></div>
    <div id="sku-detail-metric-chart" class="chart-host"></div>
    <div id="sku-detail-halo-chart" class="chart-host"></div>
    <div id="sku-campaign-gantt"></div>
    <h3 class="subheading">Purchased SKU / Halo Breakdown</h3>
    <div id="sku-detail-halo-breakdown"></div>
    <div id="sku-detail-table"></div>
  </div>
</div>
<script>{vis_script}</script>
<script src="shipout_inventory_payload.js"></script>
<script type="application/json" id="report-payload">{payload_json}</script>
<script>
(function () {{
  const payload = JSON.parse(document.getElementById('report-payload').textContent);
  const shipoutPayload = window.SHIPOUT_INVENTORY_PAYLOAD || null;
  const startInput = document.getElementById('range-start');
  const endInput = document.getElementById('range-end');
  const metricSelect = document.getElementById('main-metric');
  const campaignSearchInput = document.getElementById('campaign-search');
  const skuSearchInput = document.getElementById('sku-search');
  let activeTab = 'campaign';
  const tableSort = {{
    campaign: {{key: 'spend', dir: 'desc'}},
    sku: {{key: 'spend', dir: 'desc'}},
    detailDaily: {{key: 'activity_date', dir: 'asc'}},
    detailHalo: {{key: 'purchased_sales', dir: 'desc'}},
    detailMovement: {{key: 'currentSpend', dir: 'desc'}}
  }};
  const pageSize = 25;
  const tablePage = {{campaign: 1, sku: 1}};
  const lastMainRows = {{campaign: [], sku: []}};
  const tableRowCounts = {{}};
  const exportTables = {{}};
  let selectedCampaign = null;
  let selectedSku = null;
  let inventoryNetwork = null;

  function inRange(row) {{ return row.activity_date >= startInput.value && row.activity_date <= endInput.value; }}
  function n(value) {{ return Number(value || 0); }}
  function ratio(a, b) {{ return b ? a / b : null; }}
  function fmt(value, kind) {{
    if (value === null || value === undefined || Number.isNaN(value)) return 'N/A';
    if (kind === 'currency') return '$' + Number(value).toLocaleString(undefined, {{minimumFractionDigits: 2, maximumFractionDigits: 2}});
    if (kind === 'percent') return (Number(value) * 100).toFixed(1) + '%';
    if (kind === 'roas') return Number(value).toFixed(2) + 'x';
    return Number(value).toLocaleString(undefined, {{maximumFractionDigits: 0}});
  }}
  function metricDef(key) {{ return payload.metrics.find((m) => m.key === key) || payload.metrics[0]; }}
  function selectedMetricAverage(rows, key) {{
    const values = rows.map((row) => Number(row[key])).filter((value) => Number.isFinite(value));
    return values.length ? values.reduce((sum, value) => sum + value, 0) / values.length : null;
  }}
  function mainMetricCell(row, key, format, selectedKey, average) {{
    const display = fmt(row[key], format);
    if (key !== selectedKey) return `<td>${{display}}</td>`;
    const value = Number(row[key]);
    if (!Number.isFinite(value) || average === null || !Number.isFinite(average)) {{
      return `<td>${{display}}</td>`;
    }}
    const state = value > average ? 'above' : (value < average ? 'below' : 'equal');
    const stateText = state === 'above' ? '高于平均值' : (state === 'below' ? '低于平均值' : '等于平均值');
    return `<td class="metric-avg-cell metric-${{state}}" title="当前选中 Metric：${{stateText}}，${{display}} vs 平均 ${{fmt(average, format)}}">${{display}}</td>`;
  }}
  function sortRows(rows, state) {{
    const dir = state.dir === 'asc' ? 1 : -1;
    return rows.slice().sort((a, b) => {{
      const av = a[state.key];
      const bv = b[state.key];
      const an = Number(av);
      const bn = Number(bv);
      if (!Number.isNaN(an) && !Number.isNaN(bn)) return (an - bn) * dir;
      return String(av ?? '').localeCompare(String(bv ?? ''), undefined, {{numeric: true}}) * dir;
    }});
  }}
  function th(label, key, state) {{
    const mark = state.key === key ? (state.dir === 'asc' ? ' ↑' : ' ↓') : '';
    return `<th><button class="sort-button" data-sort="${{key}}">${{label}}${{mark}}</button></th>`;
  }}
  function bindSort(host, state) {{
    host.querySelectorAll('[data-sort]').forEach((button) => button.addEventListener('click', () => {{
      const key = button.dataset.sort;
      state.dir = state.key === key && state.dir === 'desc' ? 'asc' : 'desc';
      state.key = key;
      tablePage[activeTab] = 1;
      render();
    }}));
  }}
  function bindDetailLinks(host) {{
    host.querySelectorAll('[data-detail-kind][data-detail-key]').forEach((button) => button.addEventListener('click', () => {{
      const detail = {{kind: button.dataset.detailKind, key: button.dataset.detailKey, label: button.dataset.detailLabel || ''}};
      if (detail.kind === 'campaign') {{
        selectedCampaign = detail;
        renderCampaignDetail();
      }} else {{
        selectedSku = detail;
        renderSkuDetail();
      }}
    }}));
  }}
  function activateTab(tab) {{
    activeTab = tab;
    document.querySelectorAll('.tab-button').forEach((item) => item.classList.toggle('active', item.dataset.tab === activeTab));
    document.querySelectorAll('.tab-panel').forEach((panel) => panel.classList.toggle('active', panel.id === 'tab-' + activeTab));
    render();
  }}
  function openCampaignDetailFromLink(campaignId, label) {{
    const key = String(campaignId || '');
    if (!key) return;
    campaignSearchInput.value = key;
    tablePage.campaign = 1;
    selectedCampaign = {{kind: 'campaign', key, label: label || ''}};
    activateTab('campaign');
    renderCampaignDetail(true);
  }}
  function openSkuDetailFromLink(sku, label) {{
    const key = String(sku || '');
    if (!key) return;
    skuSearchInput.value = key;
    tablePage.sku = 1;
    selectedSku = {{kind: 'sku', key, label: label || ''}};
    activateTab('sku');
    renderSkuDetail(true);
  }}
  function addDays(dateText, days) {{
    const d = new Date(dateText + 'T00:00:00');
    d.setDate(d.getDate() + days);
    return d.toISOString().slice(0, 10);
  }}
  function spanDays(start, end) {{ return Math.round((new Date(end) - new Date(start)) / 86400000) + 1; }}
  function rowsIn(rows, start, end) {{ return rows.filter((row) => row.activity_date >= start && row.activity_date <= end); }}
  function aggregateRows(rows) {{
    const total = {{spend: 0, ad_sales: 0, clicks: 0, impressions: 0, self_sales: 0, halo_sales: 0}};
    rows.forEach((row) => Object.keys(total).forEach((field) => total[field] += n(row[field])));
    return finish(total);
  }}
  function delta(curr, prev, key) {{
    if (prev[key] === null || prev[key] === undefined || prev[key] === 0) return 'N/A';
    const d = (curr[key] - prev[key]) / Math.abs(prev[key]);
    return (d >= 0 ? '+' : '') + (d * 100).toFixed(1) + '%';
  }}
  function finish(row) {{
    row.purchased_sales = row.self_sales + row.halo_sales;
    row.roas = ratio(row.ad_sales, row.spend);
    row.acos = ratio(row.spend, row.ad_sales);
    row.ctr = ratio(row.clicks, row.impressions);
    row.cpc = ratio(row.spend, row.clicks);
    row.cpm = ratio(row.spend * 1000, row.impressions);
    row.halo_pct = ratio(row.halo_sales, row.purchased_sales);
    return row;
  }}
  function aggregate(rows, keyName, labelName) {{
    const grouped = new Map();
    rows.filter(inRange).forEach((row) => {{
      const key = String(row[keyName] || '');
      if (!grouped.has(key)) grouped.set(key, {{key, label: row[labelName] || '', spend: 0, ad_sales: 0, clicks: 0, impressions: 0, self_sales: 0, halo_sales: 0}});
      const item = grouped.get(key);
      ['spend', 'ad_sales', 'clicks', 'impressions', 'self_sales', 'halo_sales'].forEach((field) => item[field] += n(row[field]));
    }}); 
    return Array.from(grouped.values()).map(finish).sort((a, b) => b.spend - a.spend);
  }}
  function normText(value) {{ return String(value || '').toLowerCase().trim(); }}
  function applyMainSearch(tab, rows) {{
    const q = normText(tab === 'campaign' ? campaignSearchInput.value : skuSearchInput.value);
    if (!q) return rows;
    return rows.filter((row) => {{
      if (tab === 'campaign') {{
        return normText(row.key).includes(q) || normText(row.label).includes(q);
      }}
      return normText(row.key).includes(q) || normText(row.label).includes(q) || normText(row.campaignNamesText).includes(q);
    }});
  }}
  function platformStatusMap() {{
    const map = new Map();
    (payload.campaignPlatformStatus || []).forEach((row) => map.set(String(row.campaign_id || ''), row.platform_status || 'N/A'));
    return map;
  }}
  function skuCampaignRows(sku) {{
    return (payload.skuCampaignLifecycle || []).filter((row) => String(row.promoted_omsid || '') === String(sku || ''));
  }}
  function skuCampaignNames(sku) {{
    const names = skuCampaignRows(sku).map((row) => row.campaign_name || row.campaign_id || '').filter(Boolean);
    return Array.from(new Set(names));
  }}
  function escapeAttr(value) {{ return escapeHtml(value).replace(/"/g, '&quot;'); }}
  function renderStatus(value) {{
    const cls = String(value || '').toLowerCase() === 'active' ? 'active' : 'inactive';
    return `<span class="status-pill ${{cls}}">${{escapeHtml(value || 'N/A')}}</span>`;
  }}
  function renderPager(tab, totalRows) {{
    const pages = Math.max(1, Math.ceil(totalRows / pageSize));
    tablePage[tab] = Math.min(Math.max(1, tablePage[tab] || 1), pages);
    return `<div class="pager"><button class="secondary-button" data-page-tab="${{tab}}" data-page-dir="-1" type="button">Prev</button><span>Page ${{tablePage[tab]}} / ${{pages}} · ${{totalRows}} rows</span><button class="secondary-button" data-page-tab="${{tab}}" data-page-dir="1" type="button">Next</button></div>`;
  }}
  function renderPager(tab, totalRows) {{
    const pages = Math.max(1, Math.ceil(totalRows / pageSize));
    tablePage[tab] = Math.min(Math.max(1, tablePage[tab] || 1), pages);
    return `<div class="pager"><button class="secondary-button" data-page-tab="${{tab}}" data-page-dir="-1" type="button">上一页</button><span>第 ${{tablePage[tab]}} / ${{pages}} 页 · ${{totalRows}} 行</span><button class="secondary-button" data-page-tab="${{tab}}" data-page-dir="1" type="button">下一页</button></div>`;
  }}
  function bindPager(host) {{
    host.querySelectorAll('[data-page-tab][data-page-dir]').forEach((button) => button.addEventListener('click', () => {{
      const tab = button.dataset.pageTab;
      const total = tableRowCounts[tab] ?? (lastMainRows[tab] || []).length;
      const pages = Math.max(1, Math.ceil(total / pageSize));
      tablePage[tab] = Math.min(Math.max(1, (tablePage[tab] || 1) + Number(button.dataset.pageDir)), pages);
      render();
    }}));
  }}
  function registerExport(key, rows, columns, fileName) {{
    exportTables[key] = {{rows, columns, fileName}};
  }}
  function downloadXlsx(rows, columns, fileName) {{
    if (!rows.length) return;
    if (!window.XLSX) {{
      alert('XLSX 导出组件未加载，请确认浏览器可以访问 SheetJS CDN。');
      return;
    }}
    const aoa = [columns.map(([, label]) => label)].concat(
      rows.map((row) => columns.map(([key]) => row[key] ?? ''))
    );
    const ws = XLSX.utils.aoa_to_sheet(aoa);
    const wb = XLSX.utils.book_new();
    XLSX.utils.book_append_sheet(wb, ws, 'Report');
    XLSX.writeFile(wb, fileName.endsWith('.xlsx') ? fileName : fileName + '.xlsx');
  }}
  function exportRows(tab) {{
    const rows = lastMainRows[tab] || [];
    const columns = tab === 'campaign'
      ? [
          ['key', 'Campaign ID'], ['label', 'Name'], ['windowStatus', 'Window Status'], ['platformStatus', 'Platform Status'],
          ['firstDate', 'First Date'], ['lastDate', 'Last Date'], ['totalDays', 'Duration Days'], ['currentSkuCount', 'SKU Count'],
          ['skuAdded', 'SKU Added vs Prev'], ['skuStopped', 'SKU Stopped vs Prev'], ['spend', 'Spend'], ['ad_sales', 'Ad Sales'],
          ['roas', 'ROAS'], ['acos', 'ACoS'], ['halo_pct', 'Halo %']
        ]
      : [
          ['key', 'Promoted OMSID'], ['label', 'Name'], ['campaignNamesText', 'Campaign Names'], ['campaignCount', 'Campaign Count'],
          ['spend', 'Spend'], ['ad_sales', 'Ad Sales'], ['impressions', 'Impressions'], ['clicks', 'Clicks'], ['roas', 'ROAS'], ['self_sales', 'Self Sales'],
          ['halo_sales', 'Halo Sales'], ['halo_pct', 'Halo %']
        ];
    downloadXlsx(rows, columns, `${{tab}}_view_${{startInput.value}}_to_${{endInput.value}}.xlsx`);
  }}
  function bindExport(host) {{
    host.querySelectorAll('[data-export-tab]').forEach((button) => button.addEventListener('click', () => exportRows(button.dataset.exportTab)));
    host.querySelectorAll('[data-export-key]').forEach((button) => button.addEventListener('click', () => {{
      const item = exportTables[button.dataset.exportKey];
      if (item) downloadXlsx(item.rows, item.columns, item.fileName);
    }}));
  }}
  function previousRange() {{
    const days = Math.round((new Date(endInput.value) - new Date(startInput.value)) / 86400000) + 1;
    const prevEnd = new Date(startInput.value + 'T00:00:00');
    prevEnd.setDate(prevEnd.getDate() - 1);
    const prevStart = new Date(prevEnd);
    prevStart.setDate(prevStart.getDate() - (days - 1));
    return {{start: prevStart.toISOString().slice(0, 10), end: prevEnd.toISOString().slice(0, 10)}};
  }}
  function campaignMeta() {{
    const meta = new Map();
    const prev = previousRange();
    const platform = platformStatusMap();
    const currentSku = new Map();
    const previousSku = new Map();
    payload.campaignSkuDaily.forEach((row) => {{
      const campaignId = String(row.campaign_id || '');
      if (!currentSku.has(campaignId)) currentSku.set(campaignId, new Set());
      if (!previousSku.has(campaignId)) previousSku.set(campaignId, new Set());
      if (row.activity_date >= startInput.value && row.activity_date <= endInput.value) currentSku.get(campaignId).add(String(row.promoted_omsid || ''));
      if (row.activity_date >= prev.start && row.activity_date <= prev.end) previousSku.get(campaignId).add(String(row.promoted_omsid || ''));
    }});
    payload.campaignLifecycle.forEach((row) => {{
      meta.set(String(row.campaign_id || ''), {{
        firstDate: row.campaign_first_date || '',
        lastDate: row.campaign_last_date || '',
        totalDays: Number(row.campaign_total_days || 0),
        totalSkuCount: Number(row.campaign_total_sku_count || 0)
      }});
    }});
    currentSku.forEach((set, campaignId) => {{
      const prevSet = previousSku.get(campaignId) || new Set();
      const info = meta.get(campaignId) || {{firstDate: '', lastDate: '', totalDays: 0, totalSkuCount: 0}};
      const added = Array.from(set).filter((sku) => !prevSet.has(sku)).length;
      const stopped = Array.from(prevSet).filter((sku) => !set.has(sku)).length;
      const inWindow = set.size > 0;
      info.currentSkuCount = set.size;
      info.previousSkuCount = prevSet.size;
      info.skuAdded = added;
      info.skuStopped = stopped;
      info.windowStatus = inWindow ? 'Active' : 'Inactive';
      info.platformStatus = platform.get(campaignId) || 'N/A';
      meta.set(campaignId, info);
    }});
    return meta;
  }}
  function totals(rows) {{
    const total = {{spend: 0, ad_sales: 0, clicks: 0, impressions: 0, self_sales: 0, halo_sales: 0}};
    rows.filter(inRange).forEach((row) => Object.keys(total).forEach((field) => total[field] += n(row[field])));
    return finish(total);
  }}
  function renderKpis(host, total) {{
    const items = [
      ['Spend', fmt(total.spend, 'currency')], ['Ad Sales', fmt(total.ad_sales, 'currency')],
      ['ROAS', fmt(total.roas, 'roas')], ['ACoS', fmt(total.acos, 'percent')],
      ['Self Sales', fmt(total.self_sales, 'currency')], ['Halo Sales', fmt(total.halo_sales, 'currency')],
      ['Halo %', fmt(total.halo_pct, 'percent')]
    ];
    host.innerHTML = items.map(([k, v]) => `<div class="metric-card"><div class="metric-label">${{k}}</div><div class="metric-value">${{v}}</div></div>`).join('');
  }}
  function dailyTotals(rows) {{
    const grouped = new Map();
    rows.filter(inRange).forEach((row) => {{
      const key = row.activity_date;
      if (!grouped.has(key)) grouped.set(key, {{activity_date: key, spend: 0, ad_sales: 0, clicks: 0, impressions: 0, self_sales: 0, halo_sales: 0}});
      const item = grouped.get(key);
      ['spend', 'ad_sales', 'clicks', 'impressions', 'self_sales', 'halo_sales'].forEach((field) => item[field] += n(row[field]));
    }});
    return Array.from(grouped.values()).map(finish).sort((a, b) => a.activity_date.localeCompare(b.activity_date));
  }}
  function renderChart(host, rows) {{
    const metric = metricDef(metricSelect.value);
    Plotly.react(host, [{{
      x: rows.map((row) => row.activity_date),
      y: rows.map((row) => row[metric.key]),
      type: metric.key === 'roas' || metric.key.endsWith('pct') || metric.key === 'acos' || metric.key === 'ctr' ? 'scatter' : 'bar',
      mode: 'lines+markers',
      marker: {{color: '#315c9d'}},
      name: metric.label
    }}], {{
      height: 390,
      margin: {{l: 54, r: 24, t: 24, b: 62}},
      paper_bgcolor: 'white',
      plot_bgcolor: 'white',
      yaxis: {{title: metric.label}}
    }}, {{responsive: true, displaylogo: false}});
  }}
  function renderTable(host, rows, linkMap, idLabel) {{
    const state = tableSort[activeTab];
    const metric = metricDef(metricSelect.value);
    if (activeTab === 'campaign') {{
      const meta = campaignMeta();
      const rowMap = new Map(rows.map((row) => [row.key, row]));
      (payload.campaignLifecycle || []).forEach((item) => {{
        const key = String(item.campaign_id || '');
        if (!rowMap.has(key)) {{
          rowMap.set(key, finish({{
            key,
            label: item.campaign_name || '',
            spend: 0,
            ad_sales: 0,
            clicks: 0,
            impressions: 0,
            self_sales: 0,
            halo_sales: 0
          }}));
        }}
      }});
      const enriched = Array.from(rowMap.values()).map((row) => {{
        const info = meta.get(row.key) || {{}};
        return {{
          ...row,
          ...info,
          windowStatus: info.windowStatus || 'Inactive',
          platformStatus: info.platformStatus || 'N/A',
          firstDate: info.firstDate || '',
          lastDate: info.lastDate || '',
          totalDays: info.totalDays || 0,
          currentSkuCount: info.currentSkuCount || 0,
          skuAdded: info.skuAdded || 0,
          skuStopped: info.skuStopped || 0,
          skuDeltaSort: (info.skuAdded || 0) - (info.skuStopped || 0)
        }};
      }});
      const sorted = sortRows(applyMainSearch('campaign', enriched), state);
      lastMainRows.campaign = sorted;
      tableRowCounts.campaign = sorted.length;
      const campaignMetricKeys = [
        ['spend', 'currency'], ['ad_sales', 'currency'], ['roas', 'roas'], ['acos', 'percent'], ['halo_pct', 'percent']
      ];
      const selectedMetricKey = metricSelect.value;
      const activeCampaignRows = sorted.filter((row) => row.windowStatus === 'Active');
      const campaignAverage = selectedMetricAverage(activeCampaignRows, selectedMetricKey);
      const start = (tablePage.campaign - 1) * pageSize;
      const pageRows = sorted.slice(start, start + pageSize);
      host.innerHTML = `<div class="table-toolbar"><div class="table-toolbar-title">广告表使用 Window Status 判断窗口内观察到的投放，用 Platform Status 保留平台原始状态。</div><div>${{renderPager('campaign', sorted.length)}} <button class="secondary-button" data-export-tab="campaign" type="button">导出 XLSX</button></div></div>` +
        `<table class="summary-table sortable-table"><thead><tr>${{th('Campaign ID', 'key', state)}}${{th('Name', 'label', state)}}${{th('Window Status', 'windowStatus', state)}}${{th('Platform Status', 'platformStatus', state)}}${{th('First Date', 'firstDate', state)}}${{th('Last Date', 'lastDate', state)}}${{th('Duration Days', 'totalDays', state)}}${{th('SKU Count', 'currentSkuCount', state)}}${{th('SKU Δ vs Prev', 'skuDeltaSort', state)}}${{th('Spend', 'spend', state)}}${{th('Ad Sales', 'ad_sales', state)}}${{th('ROAS', 'roas', state)}}${{th('ACoS', 'acos', state)}}${{th('Halo %', 'halo_pct', state)}}</tr></thead><tbody>` +
        pageRows.map((row) => {{
          const skuDelta = `+${{row.skuAdded || 0}} / -${{row.skuStopped || 0}}`;
          const metricCells = campaignMetricKeys.map(([key, format]) => mainMetricCell(row, key, format, selectedMetricKey, campaignAverage)).join('');
          return `<tr><td><button class="link-button" data-detail-kind="campaign" data-detail-key="${{escapeHtml(row.key)}}" data-detail-label="${{escapeHtml(row.label)}}">${{row.key}}</button></td><td>${{escapeHtml(row.label)}}</td><td>${{renderStatus(row.windowStatus)}}</td><td>${{escapeHtml(row.platformStatus)}}</td><td>${{row.firstDate || '-'}}</td><td>${{row.lastDate || '-'}}</td><td>${{fmt(row.totalDays || 0, 'number')}}</td><td>${{fmt(row.currentSkuCount || 0, 'number')}}</td><td>${{skuDelta}}</td>${{metricCells}}</tr>`;
        }}).join('') + '</tbody></table>';
      bindSort(host, state);
      bindDetailLinks(host);
      bindPager(host);
      bindExport(host);
      return;
    }}
    const enrichedSku = rows.map((row) => {{
      const names = skuCampaignNames(row.key);
      return {{...row, campaignNamesText: names.join('; '), campaignCount: names.length}};
    }});
    const sorted = sortRows(applyMainSearch('sku', enrichedSku), state);
    lastMainRows.sku = sorted;
    tableRowCounts.sku = sorted.length;
    const skuMetricKeys = [
      ['spend', 'currency'], ['ad_sales', 'currency'], ['impressions', 'number'], ['clicks', 'number'],
      ['roas', 'roas'], ['self_sales', 'currency'], ['halo_sales', 'currency'], ['halo_pct', 'percent']
    ];
    const selectedMetricKey = metricSelect.value;
    const skuAverage = selectedMetricAverage(sorted, selectedMetricKey);
    const start = (tablePage.sku - 1) * pageSize;
    const pageRows = sorted.slice(start, start + pageSize);
    host.innerHTML = `<div class="table-toolbar"><div class="table-toolbar-title">悬停 Promoted OMSID 可查看该 SKU 关联过的所有 Campaign Name。</div><div>${{renderPager('sku', sorted.length)}} <button class="secondary-button" data-export-tab="sku" type="button">导出 XLSX</button></div></div>` +
      `<table class="summary-table sortable-table"><thead><tr>${{th(idLabel, 'key', state)}}${{th('Name', 'label', state)}}${{th('Campaigns', 'campaignCount', state)}}${{th('Spend', 'spend', state)}}${{th('Ad Sales', 'ad_sales', state)}}${{th('Impressions', 'impressions', state)}}${{th('Clicks', 'clicks', state)}}${{th('ROAS', 'roas', state)}}${{th('Self Sales', 'self_sales', state)}}${{th('Halo Sales', 'halo_sales', state)}}${{th('Halo %', 'halo_pct', state)}}</tr></thead><tbody>` +
    pageRows.map((row) => {{
      const names = row.campaignNamesText ? row.campaignNamesText.split('; ') : [];
      const hover = names.length ? `<div class="sku-hover-card">${{names.map(escapeHtml).join('<br>')}}</div>` : '';
      const metricCells = skuMetricKeys.map(([key, format]) => mainMetricCell(row, key, format, selectedMetricKey, skuAverage)).join('');
      return `<tr><td><span class="sku-hover-wrap"><button class="link-button" data-detail-kind="sku" data-detail-key="${{escapeHtml(row.key)}}" data-detail-label="${{escapeAttr(row.label)}}">${{row.key}}</button>${{hover}}</span></td><td>${{escapeHtml(row.label)}}</td><td>${{fmt(row.campaignCount, 'number')}}</td>${{metricCells}}</tr>`;
    }}).join('') + '</tbody></table>';
    bindSort(host, state);
    bindDetailLinks(host);
    bindPager(host);
    bindExport(host);
  }}
  function detailRows(detail) {{
    if (!detail) return [];
    const source = detail.kind === 'campaign' ? payload.campaignDaily : payload.skuDaily;
    const keyName = detail.kind === 'campaign' ? 'campaign_id' : 'promoted_omsid';
    return source.filter((row) => String(row[keyName] || '') === detail.key).map((row) => finish({{...row}}));
  }}
  function detailHaloRows(detail) {{
    if (!detail) return [];
    const source = detail.kind === 'campaign' ? payload.campaignHaloRows : payload.skuHaloRows;
    const keyName = detail.kind === 'campaign' ? 'campaign_id' : 'promoted_omsid';
    return source.filter((row) => String(row[keyName] || '') === detail.key);
  }}
  function detailCampaignSkuRows(detail) {{
    if (!detail || detail.kind !== 'campaign') return [];
    return payload.campaignSkuDaily.filter((row) => String(row.campaign_id || '') === detail.key);
  }}
  function renderInlineKpis(prefix, total) {{
    const items = [
      ['Spend', fmt(total.spend, 'currency')], ['Ad Sales', fmt(total.ad_sales, 'currency')],
      ['ROAS', fmt(total.roas, 'roas')], ['ACoS', fmt(total.acos, 'percent')],
      ['CTR', fmt(total.ctr, 'percent')], ['Self Sales', fmt(total.self_sales, 'currency')],
      ['Halo Sales', fmt(total.halo_sales, 'currency')], ['Halo %', fmt(total.halo_pct, 'percent')]
    ];
    document.getElementById(prefix + '-kpis').innerHTML = items.map(([k, v]) => `<div class="metric-card"><div class="metric-label">${{k}}</div><div class="metric-value">${{v}}</div></div>`).join('');
  }}
  function renderInlineCompare(prefix, curr, prev, week, prevLabel, weekLabel) {{
    const metric = metricDef(metricSelect.value);
    document.getElementById(prefix + '-compare').innerHTML =
      `<div class="metric-card"><div class="metric-label">当前区间</div><div class="metric-value">${{fmt(curr[metric.key], metric.format)}}</div><div class="metric-sub">${{startInput.value}} to ${{endInput.value}}</div></div>` +
      `<div class="metric-card"><div class="metric-label">上一周期</div><div class="metric-value">${{fmt(prev[metric.key], metric.format)}}</div><div class="metric-sub">${{prevLabel}} · ${{delta(curr, prev, metric.key)}}</div></div>` +
      `<div class="metric-card"><div class="metric-label">上周同期</div><div class="metric-value">${{fmt(week[metric.key], metric.format)}}</div><div class="metric-sub">${{weekLabel}} · ${{delta(curr, week, metric.key)}}</div></div>`;
  }}
  function renderInlineCharts(prefix, rows) {{
    const metric = metricDef(metricSelect.value);
    Plotly.react(prefix + '-metric-chart', [{{
      x: rows.map((row) => row.activity_date),
      y: rows.map((row) => row[metric.key]),
      type: metric.key === 'roas' || metric.key.endsWith('pct') || metric.key === 'acos' || metric.key === 'ctr' ? 'scatter' : 'bar',
      mode: 'lines+markers',
      marker: {{color: '#315c9d'}},
      name: metric.label
    }}], {{height: 360, margin: {{l: 54, r: 24, t: 24, b: 62}}, paper_bgcolor: 'white', plot_bgcolor: 'white', yaxis: {{title: metric.label}}}}, {{responsive: true, displaylogo: false}});
    Plotly.react(prefix + '-halo-chart', [
      {{x: rows.map((row) => row.activity_date), y: rows.map((row) => row.self_sales), type: 'bar', name: 'Self Sales', marker: {{color: '#2f7d67'}}}},
      {{x: rows.map((row) => row.activity_date), y: rows.map((row) => row.halo_sales), type: 'bar', name: 'Halo Sales', marker: {{color: '#b7791f'}}}}
    ], {{height: 320, barmode: 'stack', margin: {{l: 54, r: 24, t: 24, b: 62}}, paper_bgcolor: 'white', plot_bgcolor: 'white', yaxis: {{title: 'Purchased Sales'}}}}, {{responsive: true, displaylogo: false}});
  }}
  function bindDetailSort(host, tableName, state) {{
    host.querySelectorAll(`[data-table="${{tableName}}"][data-sort]`).forEach((button) => button.addEventListener('click', () => {{
      const key = button.dataset.sort;
      state.dir = state.key === key && state.dir === 'desc' ? 'asc' : 'desc';
      state.key = key;
      tablePage[tableName] = 1;
      renderSelectedDetails(false);
    }}));
  }}
  function th2(label, key, state, tableName) {{
    const mark = state.key === key ? (state.dir === 'asc' ? ' ↑' : ' ↓') : '';
    return `<th><button class="sort-button" data-table="${{tableName}}" data-sort="${{key}}">${{label}}${{mark}}</button></th>`;
  }}
  function renderInlineDailyTable(prefix, rows) {{
    const host = document.getElementById(prefix + '-table');
    const state = tableSort.detailDaily;
    const sorted = sortRows(rows, state);
    const pageKey = prefix + '-daily';
    const exportKey = pageKey + '-export';
    const tableName = pageKey;
    const columns = [
      ['activity_date', 'Date'], ['spend', 'Spend'], ['ad_sales', 'Ad Sales'], ['roas', 'ROAS'],
      ['clicks', 'Clicks'], ['impressions', 'Impressions'], ['self_sales', 'Self Sales'], ['halo_sales', 'Halo Sales'], ['halo_pct', 'Halo %']
    ];
    tableRowCounts[pageKey] = sorted.length;
    registerExport(exportKey, sorted, columns, `${{pageKey}}_${{startInput.value}}_to_${{endInput.value}}.xlsx`);
    const pager = renderPager(pageKey, sorted.length);
    const start = (tablePage[pageKey] - 1) * pageSize;
    const pageRows = sorted.slice(start, start + pageSize);
    host.innerHTML = `<div class="table-toolbar"><div class="table-toolbar-title">Daily Detail</div><div>${{pager}} <button class="secondary-button" data-export-key="${{exportKey}}" type="button">导出 XLSX</button></div></div>` +
      `<table class="summary-table sortable-table"><thead><tr>${{th2('Date', 'activity_date', state, tableName)}}${{th2('Spend', 'spend', state, tableName)}}${{th2('Ad Sales', 'ad_sales', state, tableName)}}${{th2('ROAS', 'roas', state, tableName)}}${{th2('Clicks', 'clicks', state, tableName)}}${{th2('Impressions', 'impressions', state, tableName)}}${{th2('Self Sales', 'self_sales', state, tableName)}}${{th2('Halo Sales', 'halo_sales', state, tableName)}}${{th2('Halo %', 'halo_pct', state, tableName)}}</tr></thead><tbody>` +
      pageRows.map((row) => `<tr><td>${{row.activity_date}}</td><td>${{fmt(row.spend, 'currency')}}</td><td>${{fmt(row.ad_sales, 'currency')}}</td><td>${{fmt(row.roas, 'roas')}}</td><td>${{fmt(row.clicks, 'number')}}</td><td>${{fmt(row.impressions, 'number')}}</td><td>${{fmt(row.self_sales, 'currency')}}</td><td>${{fmt(row.halo_sales, 'currency')}}</td><td>${{fmt(row.halo_pct, 'percent')}}</td></tr>`).join('') + '</tbody></table>';
    bindDetailSort(host, tableName, state);
    bindPager(host);
    bindExport(host);
  }}
  function renderInlineHaloBreakdown(prefix, detail, start, end) {{
    const host = document.getElementById(prefix + '-halo-breakdown');
    const grouped = new Map();
    detailHaloRows(detail).filter((row) => row.activity_date >= start && row.activity_date <= end).forEach((row) => {{
      const key = String(row.purchased_omsid || 'UNKNOWN');
      if (!grouped.has(key)) grouped.set(key, {{purchased_omsid: key, purchased_omsid_description: row.purchased_omsid_description || '', purchased_sku_raw: row.purchased_sku_raw || '', purchased_sales: 0, type: row.is_self_sale ? 'Self' : 'Halo'}});
      const item = grouped.get(key);
      item.purchased_sales += n(row.purchased_sales);
      if (row.is_self_sale) item.type = 'Self';
    }});
    const rows = Array.from(grouped.values());
    const total = rows.reduce((sum, row) => sum + row.purchased_sales, 0);
    if (!rows.length) {{ host.innerHTML = '<div class="empty-state">当前日期范围没有 Purchased Sales 明细。</div>'; return; }}
    const state = tableSort.detailHalo;
    const enriched = sortRows(rows.map((row) => ({{...row, share: ratio(row.purchased_sales, total)}})), state);
    const pageKey = prefix + '-halo';
    const exportKey = pageKey + '-export';
    const tableName = pageKey;
    const columns = [
      ['purchased_omsid', 'Purchased OMSID'], ['purchased_omsid_description', 'Description'], ['purchased_sku_raw', 'SKU Raw'],
      ['type', 'Type'], ['purchased_sales', 'Purchased Sales'], ['share', 'Share']
    ];
    tableRowCounts[pageKey] = enriched.length;
    registerExport(exportKey, enriched, columns, `${{pageKey}}_${{start}}_to_${{end}}.xlsx`);
    const pager = renderPager(pageKey, enriched.length);
    const pageStart = (tablePage[pageKey] - 1) * pageSize;
    const pageRows = enriched.slice(pageStart, pageStart + pageSize);
    host.innerHTML = `<div class="table-toolbar"><div class="table-toolbar-title">Purchased SKU / Halo Breakdown</div><div>${{pager}} <button class="secondary-button" data-export-key="${{exportKey}}" type="button">导出 XLSX</button></div></div>` +
      `<table class="summary-table sortable-table"><thead><tr>${{th2('Purchased OMSID', 'purchased_omsid', state, tableName)}}${{th2('Description', 'purchased_omsid_description', state, tableName)}}${{th2('SKU Raw', 'purchased_sku_raw', state, tableName)}}${{th2('Type', 'type', state, tableName)}}${{th2('Purchased Sales', 'purchased_sales', state, tableName)}}${{th2('Share', 'share', state, tableName)}}</tr></thead><tbody>` +
      pageRows.map((row) => `<tr><td>${{row.purchased_omsid}}</td><td>${{escapeHtml(row.purchased_omsid_description)}}</td><td>${{escapeHtml(row.purchased_sku_raw)}}</td><td>${{row.type}}</td><td>${{fmt(row.purchased_sales, 'currency')}}</td><td>${{fmt(row.share, 'percent')}}</td></tr>`).join('') + '</tbody></table>';
    bindDetailSort(host, tableName, state);
    bindPager(host);
    bindExport(host);
  }}
  function renderInlineCampaignTrend(detail, rows) {{
    const host = document.getElementById('campaign-trend-summary');
    if (!detail || detail.kind !== 'campaign') {{ host.innerHTML = ''; return; }}
    const recentEnd = endInput.value;
    const recentStart = addDays(recentEnd, -6);
    const prevEnd = addDays(recentStart, -1);
    const prevStart = addDays(prevEnd, -6);
    const recent = aggregateRows(rowsIn(rows, recentStart, recentEnd));
    const prev = aggregateRows(rowsIn(rows, prevStart, prevEnd));
    const recentSku = new Set();
    const prevSku = new Set();
    detailCampaignSkuRows(detail).forEach((row) => {{
      const sku = String(row.promoted_omsid || '');
      if (row.activity_date >= recentStart && row.activity_date <= recentEnd) recentSku.add(sku);
      if (row.activity_date >= prevStart && row.activity_date <= prevEnd) prevSku.add(sku);
    }});
    const added = Array.from(recentSku).filter((sku) => !prevSku.has(sku)).length;
    const stopped = Array.from(prevSku).filter((sku) => !recentSku.has(sku)).length;
    const items = [
      {{metric: 'Window', recent: recentStart + ' to ' + recentEnd, previous: prevStart + ' to ' + prevEnd, change: ''}},
      {{metric: 'SKU Count', recent: fmt(recentSku.size, 'number'), previous: fmt(prevSku.size, 'number'), change: `+${{added}} / -${{stopped}}`}},
      {{metric: 'Spend', recent: fmt(recent.spend, 'currency'), previous: fmt(prev.spend, 'currency'), change: delta(recent, prev, 'spend')}},
      {{metric: 'Ad Sales', recent: fmt(recent.ad_sales, 'currency'), previous: fmt(prev.ad_sales, 'currency'), change: delta(recent, prev, 'ad_sales')}},
      {{metric: 'ROAS', recent: fmt(recent.roas, 'roas'), previous: fmt(prev.roas, 'roas'), change: delta(recent, prev, 'roas')}},
      {{metric: 'Halo %', recent: fmt(recent.halo_pct, 'percent'), previous: fmt(prev.halo_pct, 'percent'), change: delta(recent, prev, 'halo_pct')}}
    ];
    const exportKey = 'campaign-trend-export';
    const pageKey = 'campaign-trend';
    tableRowCounts[pageKey] = items.length;
    registerExport(exportKey, items, [['metric', 'Metric'], ['recent', 'Recent 7 Days'], ['previous', 'Previous 7 Days'], ['change', 'Change']], `campaign_trend_${{detail.key}}_${{startInput.value}}_to_${{endInput.value}}.xlsx`);
    const pager = renderPager(pageKey, items.length);
    const start = (tablePage[pageKey] - 1) * pageSize;
    const pageRows = items.slice(start, start + pageSize);
    host.innerHTML = '<h3 class="subheading">Campaign Trend Summary</h3>' +
      `<div class="table-toolbar"><div class="table-toolbar-title">Recent 7 Days vs Previous 7 Days</div><div>${{pager}} <button class="secondary-button" data-export-key="${{exportKey}}" type="button">导出 XLSX</button></div></div>` +
      '<table class="summary-table"><thead><tr><th>Metric</th><th>Recent 7 Days</th><th>Previous 7 Days</th><th>Change</th></tr></thead><tbody>' +
      pageRows.map((row) => `<tr><td>${{row.metric}}</td><td>${{row.recent}}</td><td>${{row.previous}}</td><td>${{row.change}}</td></tr>`).join('') + '</tbody></table>';
    bindPager(host);
    bindExport(host);
  }}
  function renderInlineSkuMovement(detail) {{
    const host = document.getElementById('campaign-sku-movement');
    if (!detail || detail.kind !== 'campaign') {{ host.innerHTML = ''; return; }}
    const prev = previousRange();
    const current = new Map();
    const previous = new Map();
    detailCampaignSkuRows(detail).forEach((row) => {{
      const sku = String(row.promoted_omsid || '');
      const target = row.activity_date >= startInput.value && row.activity_date <= endInput.value ? current : (row.activity_date >= prev.start && row.activity_date <= prev.end ? previous : null);
      if (!target) return;
      if (!target.has(sku)) target.set(sku, {{sku, description: row.promoted_omsid_description || '', currentSpend: 0, previousSpend: 0}});
      const item = target.get(sku);
      if (target === current) item.currentSpend += n(row.spend); else item.previousSpend += n(row.spend);
    }});
    const keys = new Set([...current.keys(), ...previous.keys()]);
    const rows = Array.from(keys).map((sku) => {{
      const curr = current.get(sku);
      const prevItem = previous.get(sku);
      return {{sku, description: (curr || prevItem || {{}}).description || '', status: curr && prevItem ? 'Continued' : (curr ? 'Added' : 'Stopped'), currentSpend: curr ? curr.currentSpend : 0, previousSpend: prevItem ? prevItem.previousSpend : 0}};
    }});
    if (!rows.length) {{ host.innerHTML = ''; return; }}
    const state = tableSort.detailMovement;
    const sorted = sortRows(rows, state);
    const pageKey = 'campaign-movement';
    const exportKey = pageKey + '-export';
    const columns = [
      ['sku', 'Promoted OMSID'], ['description', 'Description'], ['status', 'Status'],
      ['currentSpend', 'Current Spend'], ['previousSpend', 'Previous Spend']
    ];
    tableRowCounts[pageKey] = sorted.length;
    registerExport(exportKey, sorted, columns, `${{pageKey}}_${{startInput.value}}_to_${{endInput.value}}.xlsx`);
    const pager = renderPager(pageKey, sorted.length);
    const start = (tablePage[pageKey] - 1) * pageSize;
    const pageRows = sorted.slice(start, start + pageSize);
    host.innerHTML = '<h3 class="subheading">Campaign SKU Movement</h3>' +
      `<div class="table-toolbar"><div class="table-toolbar-title">当前窗口与上一等长窗口的 SKU 变化。</div><div>${{pager}} <button class="secondary-button" data-export-key="${{exportKey}}" type="button">导出 XLSX</button></div></div>` +
      `<table class="summary-table sortable-table"><thead><tr>${{th2('Promoted OMSID', 'sku', state, pageKey)}}${{th2('Description', 'description', state, pageKey)}}${{th2('Status', 'status', state, pageKey)}}${{th2('Current Spend', 'currentSpend', state, pageKey)}}${{th2('Previous Spend', 'previousSpend', state, pageKey)}}</tr></thead><tbody>` +
      pageRows.map((row) => `<tr><td><button class="link-button" data-open-sku="${{escapeAttr(row.sku)}}" data-sku-label="${{escapeAttr(row.description)}}">${{escapeHtml(row.sku)}}</button></td><td>${{escapeHtml(row.description)}}</td><td>${{row.status}}</td><td>${{fmt(row.currentSpend, 'currency')}}</td><td>${{fmt(row.previousSpend, 'currency')}}</td></tr>`).join('') + '</tbody></table>';
    bindDetailSort(host, pageKey, state);
    bindPager(host);
    bindExport(host);
    host.querySelectorAll('[data-open-sku]').forEach((button) => button.addEventListener('click', () => {{
      openSkuDetailFromLink(button.dataset.openSku, button.dataset.skuLabel || '');
    }}));
  }}
  function renderInlineSkuCampaignGantt(detail) {{
    const host = document.getElementById('sku-campaign-gantt');
    if (!detail || detail.kind !== 'sku') {{ host.innerHTML = ''; return; }}
    const rows = skuCampaignRows(detail.key);
    if (!rows.length) {{ host.innerHTML = ''; return; }}
    const starts = rows.map((row) => row.first_date).filter(Boolean).sort();
    const ends = rows.map((row) => row.last_date).filter(Boolean).sort();
    const minDate = starts[0];
    const maxDate = ends[ends.length - 1];
    const totalDays = Math.max(1, spanDays(minDate, maxDate));
    const sorted = rows.slice().sort((a, b) => String(a.first_date || '').localeCompare(String(b.first_date || '')));
    host.innerHTML = '<h3 class="subheading">关联广告持续时间</h3>' +
      `<div class="definition-note">该甘特图使用所选 SKU 在整张 Promoted Sales 表中的完整记录，不受当前日期窗口限制。覆盖范围：${{minDate}} to ${{maxDate}}。</div>` +
      '<div class="gantt-wrap">' + sorted.map((row) => {{
        const left = Math.max(0, (spanDays(minDate, row.first_date) - 1) / totalDays * 100);
        const width = Math.max(2, spanDays(row.first_date, row.last_date) / totalDays * 100);
        const campaignId = String(row.campaign_id || '');
        const campaignName = row.campaign_name || campaignId || 'Campaign';
        const label = `${{escapeHtml(campaignName)}}<br><span class="metric-sub"><button class="link-button" data-open-campaign="${{escapeAttr(campaignId)}}" data-campaign-label="${{escapeAttr(campaignName)}}">${{escapeHtml(campaignId || 'Campaign')}}</button> · ${{row.first_date}} to ${{row.last_date}} · ${{fmt(row.active_days, 'number')}} days</span>`;
        return `<div class="gantt-row"><div class="gantt-label">${{label}}</div><div class="gantt-track"><div class="gantt-bar" style="left:${{left.toFixed(2)}}%;width:${{Math.min(width, 100 - left).toFixed(2)}}%" title="${{escapeAttr(row.campaign_name || row.campaign_id || '')}}"></div></div></div>`;
      }}).join('') + '</div>';
    host.querySelectorAll('[data-open-campaign]').forEach((button) => button.addEventListener('click', () => {{
      openCampaignDetailFromLink(button.dataset.openCampaign, button.dataset.campaignLabel || '');
    }}));
  }}
  function shipoutSplit(value) {{
    return String(value || '').split(';').map((item) => item.trim()).filter(Boolean);
  }}
  function shipoutNumber(value) {{
    if (value === null || value === undefined || String(value).trim() === '') return 'N/A';
    return fmt(value, 'number');
  }}
  function shipoutScopeLabel(value) {{
    return ({{exclusive: '独占', shared: '共享', mixed: '混合', no_match: '无匹配'}})[value] || value || 'N/A';
  }}
  function shipoutMatchLabel(value) {{
    return ({{matched: '已匹配', mapped_but_no_stock: '有映射但无库存', no_mapping: '无映射'}})[value] || value || 'N/A';
  }}
  function shipoutNodeColor(node) {{
    if (node.kind === 'omsid') return '#2563eb';
    if (node.sku_status === 'missing') return '#b42318';
    if (Number(node.mapped_omsid_count || 0) > 1) return '#b7791f';
    return '#0f8a5f';
  }}
  function shipoutComponent(startId) {{
    if (!shipoutPayload) return new Set();
    const adjacency = new Map();
    (shipoutPayload.nodes || []).forEach((node) => adjacency.set(node.id, new Set()));
    (shipoutPayload.edges || []).forEach((edge) => {{
      if (!adjacency.has(edge.from)) adjacency.set(edge.from, new Set());
      if (!adjacency.has(edge.to)) adjacency.set(edge.to, new Set());
      adjacency.get(edge.from).add(edge.to);
      adjacency.get(edge.to).add(edge.from);
    }});
    const seen = new Set();
    const queue = [startId];
    while (queue.length) {{
      const current = queue.shift();
      if (seen.has(current)) continue;
      seen.add(current);
      (adjacency.get(current) || new Set()).forEach((next) => {{
        if (!seen.has(next)) queue.push(next);
      }});
    }}
    return seen;
  }}
  function renderInventoryNodeDetail(node) {{
    const host = document.getElementById('sku-inventory-node-detail');
    if (!node) {{
      host.innerHTML = '<div class="empty-state">点击拓扑图节点查看详情。</div>';
      return;
    }}
    if (node.kind === 'omsid') {{
      host.innerHTML = `<h4>OMSID ${{escapeHtml(node.raw_id)}}</h4>` +
        `<div class="inventory-kv"><span>Home Depot SKU</span><strong>${{escapeHtml(node.home_depot_sku || 'N/A')}}</strong>` +
        `<span>可用库存</span><strong>${{shipoutNumber(node.available_qty)}}</strong>` +
        `<span>匹配状态</span><strong>${{escapeHtml(shipoutMatchLabel(node.inventory_match_status))}}</strong>` +
        `<span>库存范围</span><strong>${{escapeHtml(shipoutScopeLabel(node.inventory_scope))}}</strong></div>`;
      return;
    }}
    host.innerHTML = `<h4>${{escapeHtml(node.raw_id)}}</h4>` +
      `<div class="inventory-kv"><span>可用库存</span><strong>${{shipoutNumber(node.available_qty)}}</strong>` +
      `<span>正常库存</span><strong>${{shipoutNumber(node.standard_qoh)}}</strong>` +
      `<span>入库中</span><strong>${{shipoutNumber(node.inbounding_qty)}}</strong>` +
      `<span>出库中</span><strong>${{shipoutNumber(node.outbounding_qty)}}</strong>` +
      `<span>关联 OMSID 数</span><strong>${{shipoutNumber(node.mapped_omsid_count)}}</strong>` +
      `<span>库存状态</span><strong>${{escapeHtml(node.sku_status || 'N/A')}}</strong></div>`;
  }}
  function renderSkuInventory(omsid) {{
    const cards = document.getElementById('sku-inventory-cards');
    const message = document.getElementById('sku-inventory-message');
    const graphHost = document.getElementById('sku-inventory-network');
    const snapshot = document.getElementById('sku-inventory-snapshot');
    const sourceBadge = document.getElementById('sku-inventory-source');
    if (inventoryNetwork) {{
      inventoryNetwork.destroy();
      inventoryNetwork = null;
    }}
    graphHost.innerHTML = '';
    cards.innerHTML = '';
    snapshot.textContent = shipoutPayload ? `库存快照：${{shipoutPayload.snapshotDate}}` : '未附加库存快照';
    sourceBadge.textContent = shipoutPayload
      ? (window.SHIPOUT_INVENTORY_EMBEDDED ? '库存已内嵌' : '库存已连接')
      : '无库存数据';
    sourceBadge.className = 'inventory-source-badge ' + (shipoutPayload ? 'available' : 'missing');
    if (!shipoutPayload) {{
      message.innerHTML = '<div class="empty-state">当前广告报告未附加 Shipout 库存快照。请生成或同步 shipout_inventory_payload.js。</div>';
      renderInventoryNodeDetail(null);
      return;
    }}
    const inventory = (shipoutPayload.inventoryByOmsid || {{}})[String(omsid)];
    if (!inventory) {{
      message.innerHTML = '<div class="definition-note"><strong>No Mapping：</strong>当前广告 OMSID 未在库存映射结果中找到。</div>';
      renderInventoryNodeDetail(null);
      return;
    }}
    const matched = shipoutSplit(inventory.matched_shipout_sku_list);
    const missing = shipoutSplit(inventory.missing_shipout_sku_list);
    const cardItems = [
      ['可用库存', shipoutNumber(inventory.available_qty)],
      ['正常库存', shipoutNumber(inventory.standard_qoh)],
      ['入库中', shipoutNumber(inventory.inbounding_qty)],
      ['出库中', shipoutNumber(inventory.outbounding_qty)],
      ['已匹配 Shipout SKU', fmt(matched.length, 'number')],
      ['缺失 Shipout SKU', fmt(missing.length, 'number')],
      ['库存范围', escapeHtml(shipoutScopeLabel(inventory.inventory_scope))],
      ['匹配状态', escapeHtml(shipoutMatchLabel(inventory.inventory_match_status))]
    ];
    cards.innerHTML = cardItems.map(([label, value]) => `<div class="metric-card"><div class="metric-label">${{label}}</div><div class="metric-value">${{value}}</div></div>`).join('');
    if (missing.length) {{
      message.innerHTML = `<div class="definition-note"><strong>部分匹配：</strong>${{missing.length}} 个映射 Shipout SKU 未在库存快照中命中：${{escapeHtml(missing.join(', '))}}</div>`;
    }} else if (Number(inventory.available_qty) <= 0) {{
      message.innerHTML = '<div class="definition-note"><strong>库存为零：</strong>映射已命中，但当前可用库存为 0。</div>';
    }} else {{
      message.innerHTML = '';
    }}

    const startId = 'omsid:' + String(omsid);
    const component = shipoutComponent(startId);
    const componentNodes = (shipoutPayload.nodes || []).filter((node) => component.has(node.id));
    const componentEdges = (shipoutPayload.edges || []).filter((edge) => component.has(edge.from) && component.has(edge.to));
    if (!componentNodes.length || !window.vis) {{
      graphHost.innerHTML = '<div class="empty-state">当前 OMSID 没有可展示的库存拓扑关系。</div>';
      renderInventoryNodeDetail(null);
      return;
    }}
    const visNodes = componentNodes.map((node) => ({{
      id: node.id,
      label: node.id === startId ? node.label_text : '',
      shape: 'dot',
      size: node.kind === 'omsid' ? 15 : Math.min(24, 13 + Number(node.mapped_omsid_count || 0) * 2),
      color: {{background: shipoutNodeColor(node), border: shipoutNodeColor(node), highlight: {{background: shipoutNodeColor(node), border: '#111827'}}}},
      font: {{size: 12, face: 'Inter, Segoe UI, Arial', color: '#101828'}},
      borderWidth: 1
    }}));
    const visEdges = componentEdges.map((edge) => ({{
      id: edge.id,
      from: edge.from,
      to: edge.to,
      arrows: {{to: {{enabled: true, scaleFactor: 0.4}}}},
      color: {{color: '#aab4c3', highlight: '#475467'}},
      width: 1
    }}));
    const nodeIndex = new Map(componentNodes.map((node) => [node.id, node]));
    const inventoryNodes = new vis.DataSet(visNodes);
    let labeledNodeId = startId;
    inventoryNetwork = new vis.Network(
      graphHost,
      {{nodes: inventoryNodes, edges: new vis.DataSet(visEdges)}},
      {{
        interaction: {{hover: false}},
        physics: {{stabilization: {{iterations: 120}}, barnesHut: {{gravitationalConstant: -3500, springLength: 125, springConstant: 0.035, damping: 0.25}}}}
      }}
    );
    inventoryNetwork.on('click', (params) => {{
      if (!params.nodes.length) return;
      const nodeId = params.nodes[0];
      if (labeledNodeId !== nodeId) {{
        const current = nodeIndex.get(nodeId);
        inventoryNodes.update([
          {{id: labeledNodeId, label: ''}},
          {{id: nodeId, label: current ? current.label_text : ''}}
        ]);
        labeledNodeId = nodeId;
      }}
      renderInventoryNodeDetail(nodeIndex.get(nodeId));
    }});
    renderInventoryNodeDetail(nodeIndex.get(startId));
  }}
  function renderDetail(detail, prefix, panelId, scrollToPanel = true) {{
    const panel = document.getElementById(panelId);
    if (!detail) {{ panel.hidden = true; return; }}
    panel.hidden = false;
    document.getElementById(prefix + '-title').textContent = (detail.kind === 'campaign' ? 'Campaign' : 'SKU') + ' Detail: ' + detail.key;
    document.getElementById(prefix + '-subtitle').textContent = detail.label || '';
    const rows = detailRows(detail);
    const currentRows = rowsIn(rows, startInput.value, endInput.value);
    const curr = aggregateRows(currentRows);
    const days = spanDays(startInput.value, endInput.value);
    const prevEnd = addDays(startInput.value, -1);
    const prevStart = addDays(prevEnd, -(days - 1));
    const weekStart = addDays(startInput.value, -7);
    const weekEnd = addDays(endInput.value, -7);
    renderInlineKpis(prefix, curr);
    renderInlineCompare(prefix, curr, aggregateRows(rowsIn(rows, prevStart, prevEnd)), aggregateRows(rowsIn(rows, weekStart, weekEnd)), prevStart + ' to ' + prevEnd, weekStart + ' to ' + weekEnd);
    renderInlineCharts(prefix, currentRows);
    renderInlineHaloBreakdown(prefix, detail, startInput.value, endInput.value);
    renderInlineDailyTable(prefix, currentRows);
    if (scrollToPanel) panel.scrollIntoView({{behavior: 'smooth', block: 'start'}});
  }}
  function renderCampaignDetail(scrollToPanel = true) {{
    renderDetail(selectedCampaign, 'campaign-detail', 'campaign-detail', scrollToPanel);
    if (selectedCampaign) {{
      const rows = detailRows(selectedCampaign);
      renderInlineCampaignTrend(selectedCampaign, rows);
      renderInlineSkuMovement(selectedCampaign);
    }}
  }}
  function renderSkuDetail(scrollToPanel = true) {{
    renderDetail(selectedSku, 'sku-detail', 'sku-detail', scrollToPanel);
    if (selectedSku) {{
      renderSkuInventory(selectedSku.key);
      renderInlineSkuCampaignGantt(selectedSku);
    }}
  }}
  function renderSelectedDetails(scrollToPanel = false) {{
    if (activeTab === 'campaign' && selectedCampaign) renderCampaignDetail(scrollToPanel);
    if (activeTab === 'sku' && selectedSku) renderSkuDetail(scrollToPanel);
  }}
  function escapeHtml(value) {{ return String(value || '').replace(/[&<>"']/g, (c) => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c])); }}
  function render() {{
    const rows = activeTab === 'campaign' ? payload.campaignDaily : payload.skuDaily;
    const key = activeTab === 'campaign' ? payload.campaignKey : payload.skuKey;
    const label = activeTab === 'campaign' ? payload.campaignLabel : payload.skuLabel;
    const prefix = activeTab === 'campaign' ? 'campaign' : 'sku';
    renderKpis(document.getElementById(prefix + '-kpis'), totals(rows));
    renderChart(document.getElementById(prefix + '-chart'), dailyTotals(rows));
    renderTable(document.getElementById(prefix + '-table'), aggregate(rows, key, label), activeTab === 'campaign' ? payload.campaignLinks : payload.skuLinks, activeTab === 'campaign' ? 'Campaign ID' : 'Promoted OMSID');
    renderSelectedDetails(false);
  }}
  document.getElementById('campaign-detail-close').addEventListener('click', () => {{
    selectedCampaign = null;
    document.getElementById('campaign-detail').hidden = true;
  }});
  document.getElementById('sku-detail-close').addEventListener('click', () => {{
    selectedSku = null;
    document.getElementById('sku-detail').hidden = true;
  }});
  document.querySelectorAll('.tab-button').forEach((button) => button.addEventListener('click', () => {{
    tablePage[button.dataset.tab] = 1;
    activateTab(button.dataset.tab);
  }}));
  [startInput, endInput, metricSelect].forEach((el) => el.addEventListener('change', () => {{
    tablePage.campaign = 1;
    tablePage.sku = 1;
    render();
  }}));
  [campaignSearchInput, skuSearchInput].forEach((el) => el.addEventListener('input', () => {{
    tablePage.campaign = 1;
    tablePage.sku = 1;
    render();
  }}));
  // 搜索框按回车：自动点击当前过滤结果的第一条详情按钮
  campaignSearchInput.addEventListener('keydown', (e) => {{
    if (e.key === 'Enter') {{
      e.preventDefault(); // 阻止浏览器默认回车行为
      const firstResultBtn = document.querySelector('#campaign-table .link-button');
      if (firstResultBtn) firstResultBtn.click();
    }}
  }});

  skuSearchInput.addEventListener('keydown', (e) => {{
    if (e.key === 'Enter') {{
      e.preventDefault(); // 阻止浏览器默认回车行为
      const firstResultBtn = document.querySelector('#sku-table .link-button');
      if (firstResultBtn) firstResultBtn.click();
    }}
  }});
  render();
}})();
</script>
"""


def detail_workspace(payload: dict[str, Any], back_href: str) -> str:
    payload_json = _script_json(payload)
    metric_options = "".join(
        f'<option value="{item["key"]}">{html.escape(item["label"])}</option>' for item in METRICS
    )
    return f"""
<div class="report-controls">
  <a class="back-link" href="{html.escape(back_href)}">Back to main report</a>
  <label>Start <input id="detail-start" type="date" value="{html.escape(payload['analysisStart'])}"></label>
  <label>End <input id="detail-end" type="date" value="{html.escape(payload['analysisEnd'])}"></label>
  <label>Metric <select id="detail-metric">{metric_options}</select></label>
</div>
<div class="definition-note">
  <strong>当前详情页口径：</strong>所有 KPI、趋势和对比都只针对当前点击进入的广告或 SKU，不代表整张 Promoted Sales 表。
  <strong>对比口径：</strong>上一周期是紧邻当前开始日前的同长度区间；上周同期是当前区间整体向前平移 7 天。
  如果比较区间超出原始文件覆盖范围（{html.escape(payload.get('dataStart', 'N/A'))} to {html.escape(payload.get('dataEnd', 'N/A'))}），则不计算，显示 N/A。
</div>
<div id="detail-kpis" class="metric-grid compact-metrics"></div>
<div class="compare-grid" id="detail-compare"></div>
<div id="detail-metric-chart" class="chart-host"></div>
<div id="detail-halo-chart" class="chart-host"></div>
<div id="detail-campaign-trend-summary"></div>
<div id="detail-campaign-sku-movement"></div>
<h3 class="subheading">Purchased SKU / Halo Breakdown</h3>
<div id="detail-halo-breakdown"></div>
<div id="detail-table"></div>
<script type="application/json" id="detail-payload">{payload_json}</script>
<script>
(function () {{
  const payload = JSON.parse(document.getElementById('detail-payload').textContent);
  const startInput = document.getElementById('detail-start');
  const endInput = document.getElementById('detail-end');
  const metricSelect = document.getElementById('detail-metric');
  const detailSort = {{
    daily: {{key: 'activity_date', dir: 'asc'}},
    halo: {{key: 'purchased_sales', dir: 'desc'}},
    movement: {{key: 'currentSpend', dir: 'desc'}}
  }};
  function n(value) {{ return Number(value || 0); }}
  function ratio(a, b) {{ return b ? a / b : null; }}
  function metricDef(key) {{ return payload.metrics.find((m) => m.key === key) || payload.metrics[0]; }}
  function selectedMetricAverage(rows, key) {{
    const values = rows.map((row) => Number(row[key])).filter((value) => Number.isFinite(value));
    return values.length ? values.reduce((sum, value) => sum + value, 0) / values.length : null;
  }}
  function mainMetricCell(row, key, format, selectedKey, average) {{
    const display = fmt(row[key], format);
    if (key !== selectedKey) return `<td>${{display}}</td>`;
    const value = Number(row[key]);
    if (!Number.isFinite(value) || average === null || !Number.isFinite(average)) {{
      return `<td>${{display}}</td>`;
    }}
    const state = value > average ? 'above' : (value < average ? 'below' : 'equal');
    const stateText = state === 'above' ? '高于平均值' : (state === 'below' ? '低于平均值' : '等于平均值');
    return `<td class="metric-avg-cell metric-${{state}}" title="当前选中 Metric：${{stateText}}，${{display}} vs 平均 ${{fmt(average, format)}}">${{display}}</td>`;
  }}
  function sortRows(rows, state) {{
    const dir = state.dir === 'asc' ? 1 : -1;
    return rows.slice().sort((a, b) => {{
      const av = a[state.key];
      const bv = b[state.key];
      const an = Number(av);
      const bn = Number(bv);
      if (!Number.isNaN(an) && !Number.isNaN(bn)) return (an - bn) * dir;
      return String(av ?? '').localeCompare(String(bv ?? ''), undefined, {{numeric: true}}) * dir;
    }});
  }}
  function th(label, key, state, tableName) {{
    const mark = state.key === key ? (state.dir === 'asc' ? ' ↑' : ' ↓') : '';
    return `<th><button class="sort-button" data-table="${{tableName}}" data-sort="${{key}}">${{label}}${{mark}}</button></th>`;
  }}
  function bindSort(host, tableName, state) {{
    host.querySelectorAll(`[data-table="${{tableName}}"][data-sort]`).forEach((button) => button.addEventListener('click', () => {{
      const key = button.dataset.sort;
      state.dir = state.key === key && state.dir === 'desc' ? 'asc' : 'desc';
      state.key = key;
      render();
    }}));
  }}
  function fmt(value, kind) {{
    if (value === null || value === undefined || Number.isNaN(value)) return 'N/A';
    if (kind === 'currency') return '$' + Number(value).toLocaleString(undefined, {{minimumFractionDigits: 2, maximumFractionDigits: 2}});
    if (kind === 'percent') return (Number(value) * 100).toFixed(1) + '%';
    if (kind === 'roas') return Number(value).toFixed(2) + 'x';
    return Number(value).toLocaleString(undefined, {{maximumFractionDigits: 0}});
  }}
  function addDays(dateText, days) {{
    const d = new Date(dateText + 'T00:00:00');
    d.setDate(d.getDate() + days);
    return d.toISOString().slice(0, 10);
  }}
  function spanDays(start, end) {{ return Math.round((new Date(end) - new Date(start)) / 86400000) + 1; }}
  function finish(row) {{
    row.purchased_sales = row.self_sales + row.halo_sales;
    row.roas = ratio(row.ad_sales, row.spend);
    row.acos = ratio(row.spend, row.ad_sales);
    row.ctr = ratio(row.clicks, row.impressions);
    row.cpc = ratio(row.spend, row.clicks);
    row.cpm = ratio(row.spend * 1000, row.impressions);
    row.halo_pct = ratio(row.halo_sales, row.purchased_sales);
    return row;
  }}
  function rowsIn(start, end) {{ return payload.rows.filter((row) => row.activity_date >= start && row.activity_date <= end); }}
  function haloRowsIn(start, end) {{ return (payload.haloRows || []).filter((row) => row.activity_date >= start && row.activity_date <= end); }}
  function rangeWithinData(start, end) {{ return Boolean(payload.dataStart && payload.dataEnd && start >= payload.dataStart && end <= payload.dataEnd); }}
  function aggregate(rows) {{
    const total = {{spend: 0, ad_sales: 0, clicks: 0, impressions: 0, self_sales: 0, halo_sales: 0}};
    rows.forEach((row) => Object.keys(total).forEach((field) => total[field] += n(row[field])));
    return finish(total);
  }}
  function renderKpis(total) {{
    const items = [
      ['Spend', fmt(total.spend, 'currency')], ['Ad Sales', fmt(total.ad_sales, 'currency')],
      ['ROAS', fmt(total.roas, 'roas')], ['ACoS', fmt(total.acos, 'percent')],
      ['CTR', fmt(total.ctr, 'percent')], ['Self Sales', fmt(total.self_sales, 'currency')],
      ['Halo Sales', fmt(total.halo_sales, 'currency')], ['Halo %', fmt(total.halo_pct, 'percent')]
    ];
    document.getElementById('detail-kpis').innerHTML = items.map(([k, v]) => `<div class="metric-card"><div class="metric-label">${{k}}</div><div class="metric-value">${{v}}</div></div>`).join('');
  }}
  function delta(curr, prev, key) {{
    if (prev[key] === null || prev[key] === undefined || prev[key] === 0) return 'N/A';
    const d = (curr[key] - prev[key]) / Math.abs(prev[key]);
    return (d >= 0 ? '+' : '') + (d * 100).toFixed(1) + '%';
  }}
  function compareItem(title, rangeLabel, curr, other, key, kind, isAvailable) {{
    const value = isAvailable ? fmt(other[key], kind) : 'N/A';
    const sub = isAvailable ? delta(curr, other, key) : '超出文件覆盖范围';
    return `<div class="metric-card"><div class="metric-label">${{title}}</div><div class="metric-value">${{value}}</div><div class="metric-sub">${{rangeLabel}} · ${{sub}}</div></div>`;
  }}
  function renderCompare(curr, prev, week, prevMeta, weekMeta) {{
    const metric = metricDef(metricSelect.value);
    document.getElementById('detail-compare').innerHTML =
      `<div class="metric-card"><div class="metric-label">当前区间</div><div class="metric-value">${{fmt(curr[metric.key], metric.format)}}</div><div class="metric-sub">${{startInput.value}} to ${{endInput.value}}</div></div>` +
      compareItem('上一周期', prevMeta.label, curr, prev, metric.key, metric.format, prevMeta.available) +
      compareItem('上周同期', weekMeta.label, curr, week, metric.key, metric.format, weekMeta.available);
  }}
  function renderCharts(rows) {{
    const metric = metricDef(metricSelect.value);
    Plotly.react('detail-metric-chart', [{{
      x: rows.map((row) => row.activity_date),
      y: rows.map((row) => row[metric.key]),
      type: metric.key === 'roas' || metric.key.endsWith('pct') || metric.key === 'acos' || metric.key === 'ctr' ? 'scatter' : 'bar',
      mode: 'lines+markers',
      marker: {{color: '#315c9d'}},
      name: metric.label
    }}], {{height: 390, margin: {{l: 54, r: 24, t: 24, b: 62}}, paper_bgcolor: 'white', plot_bgcolor: 'white', yaxis: {{title: metric.label}}}}, {{responsive: true, displaylogo: false}});
    Plotly.react('detail-halo-chart', [
      {{x: rows.map((row) => row.activity_date), y: rows.map((row) => row.self_sales), type: 'bar', name: 'Self Sales', marker: {{color: '#2f7d67'}}}},
      {{x: rows.map((row) => row.activity_date), y: rows.map((row) => row.halo_sales), type: 'bar', name: 'Halo Sales', marker: {{color: '#b7791f'}}}}
    ], {{height: 360, barmode: 'stack', margin: {{l: 54, r: 24, t: 24, b: 62}}, paper_bgcolor: 'white', plot_bgcolor: 'white', yaxis: {{title: 'Purchased Sales'}}}}, {{responsive: true, displaylogo: false}});
  }}
  function renderTable(rows) {{
    const host = document.getElementById('detail-table');
    const state = detailSort.daily;
    const sorted = sortRows(rows, state);
    host.innerHTML = `<table class="summary-table sortable-table"><thead><tr>${{th('Date', 'activity_date', state, 'daily')}}${{th('Spend', 'spend', state, 'daily')}}${{th('Ad Sales', 'ad_sales', state, 'daily')}}${{th('ROAS', 'roas', state, 'daily')}}${{th('Clicks', 'clicks', state, 'daily')}}${{th('Impressions', 'impressions', state, 'daily')}}${{th('Self Sales', 'self_sales', state, 'daily')}}${{th('Halo Sales', 'halo_sales', state, 'daily')}}${{th('Halo %', 'halo_pct', state, 'daily')}}</tr></thead><tbody>` +
      sorted.map((row) => `<tr><td>${{row.activity_date}}</td><td>${{fmt(row.spend, 'currency')}}</td><td>${{fmt(row.ad_sales, 'currency')}}</td><td>${{fmt(row.roas, 'roas')}}</td><td>${{fmt(row.clicks, 'number')}}</td><td>${{fmt(row.impressions, 'number')}}</td><td>${{fmt(row.self_sales, 'currency')}}</td><td>${{fmt(row.halo_sales, 'currency')}}</td><td>${{fmt(row.halo_pct, 'percent')}}</td></tr>`).join('') + '</tbody></table>';
    bindSort(host, 'daily', state);
  }}
  function renderCampaignTrendSummary() {{
    const host = document.getElementById('detail-campaign-trend-summary');
    if (payload.kind !== 'campaign') {{
      host.innerHTML = '';
      return;
    }}
    const recentEnd = endInput.value;
    const recentStart = addDays(recentEnd, -6);
    const prevEnd = addDays(recentStart, -1);
    const prevStart = addDays(prevEnd, -6);
    const recentRows = rowsIn(recentStart, recentEnd).map(finish);
    const prevRows = rowsIn(prevStart, prevEnd).map(finish);
    const recent = aggregate(recentRows);
    const prev = aggregate(prevRows);
    const recentSku = new Set();
    const prevSku = new Set();
    (payload.campaignSkuRows || []).forEach((row) => {{
      const sku = String(row.promoted_omsid || '');
      if (row.activity_date >= recentStart && row.activity_date <= recentEnd) recentSku.add(sku);
      if (row.activity_date >= prevStart && row.activity_date <= prevEnd) prevSku.add(sku);
    }});
    const added = Array.from(recentSku).filter((sku) => !prevSku.has(sku)).length;
    const stopped = Array.from(prevSku).filter((sku) => !recentSku.has(sku)).length;
    const deltaText = (value, kind) => {{
      if (value === null || value === undefined || Number.isNaN(value)) return 'N/A';
      return fmt(value, kind);
    }};
    const rows = [
      ['Window', recentStart + ' to ' + recentEnd, prevStart + ' to ' + prevEnd, ''],
      ['SKU Count', fmt(recentSku.size, 'number'), fmt(prevSku.size, 'number'), `+${{added}} / -${{stopped}}`],
      ['Spend', fmt(recent.spend, 'currency'), fmt(prev.spend, 'currency'), delta(recent, prev, 'spend')],
      ['Ad Sales', fmt(recent.ad_sales, 'currency'), fmt(prev.ad_sales, 'currency'), delta(recent, prev, 'ad_sales')],
      ['ROAS', fmt(recent.roas, 'roas'), fmt(prev.roas, 'roas'), delta(recent, prev, 'roas')],
      ['Halo %', fmt(recent.halo_pct, 'percent'), fmt(prev.halo_pct, 'percent'), delta(recent, prev, 'halo_pct')]
    ];
    host.innerHTML = '<h3 class="subheading">Campaign Trend Summary</h3>' +
      '<table class="summary-table"><thead><tr><th>Metric</th><th>Recent 7 Days</th><th>Previous 7 Days</th><th>Change</th></tr></thead><tbody>' +
      rows.map((row) => `<tr><td>${{row[0]}}</td><td>${{row[1]}}</td><td>${{row[2]}}</td><td>${{row[3]}}</td></tr>`).join('') +
      '</tbody></table>';
  }}
  function renderHaloBreakdown(start, end) {{
    const grouped = new Map();
    haloRowsIn(start, end).forEach((row) => {{
      const key = String(row.purchased_omsid || 'UNKNOWN');
      if (!grouped.has(key)) grouped.set(key, {{purchased_omsid: key, purchased_omsid_description: row.purchased_omsid_description || '', purchased_sku_raw: row.purchased_sku_raw || '', purchased_sales: 0, is_self_sale: Boolean(row.is_self_sale)}});
      const item = grouped.get(key);
      item.purchased_sales += n(row.purchased_sales);
      item.is_self_sale = item.is_self_sale || Boolean(row.is_self_sale);
    }});
    const rows = Array.from(grouped.values()).sort((a, b) => b.purchased_sales - a.purchased_sales);
    const total = rows.reduce((sum, row) => sum + row.purchased_sales, 0);
    if (!rows.length) {{
      document.getElementById('detail-halo-breakdown').innerHTML = '<div class="empty-state">当前日期范围没有 Purchased Sales 明细。</div>';
      return;
    }}
    const state = detailSort.halo;
    const enriched = rows.map((row) => ({{...row, type: row.is_self_sale ? 'Self' : 'Halo', share: ratio(row.purchased_sales, total)}}));
    const sorted = sortRows(enriched, state);
    const host = document.getElementById('detail-halo-breakdown');
    host.innerHTML = `<table class="summary-table halo-table sortable-table"><thead><tr>${{th('Purchased OMSID', 'purchased_omsid', state, 'halo')}}${{th('Description', 'purchased_omsid_description', state, 'halo')}}${{th('SKU Raw', 'purchased_sku_raw', state, 'halo')}}${{th('Type', 'type', state, 'halo')}}${{th('Purchased Sales', 'purchased_sales', state, 'halo')}}${{th('Share', 'share', state, 'halo')}}</tr></thead><tbody>` +
      sorted.map((row) => `<tr><td>${{row.purchased_omsid}}</td><td>${{escapeHtml(row.purchased_omsid_description)}}</td><td>${{escapeHtml(row.purchased_sku_raw)}}</td><td>${{row.type}}</td><td>${{fmt(row.purchased_sales, 'currency')}}</td><td>${{fmt(row.share, 'percent')}}</td></tr>`).join('') + '</tbody></table>';
    bindSort(host, 'halo', state);
  }}
  function renderCampaignSkuMovement() {{
    const host = document.getElementById('detail-campaign-sku-movement');
    if (payload.kind !== 'campaign') {{
      host.innerHTML = '';
      return;
    }}
    const days = spanDays(startInput.value, endInput.value);
    const prevEnd = addDays(startInput.value, -1);
    const prevStart = addDays(prevEnd, -(days - 1));
    const current = new Map();
    const previous = new Map();
    (payload.campaignSkuRows || []).forEach((row) => {{
      const sku = String(row.promoted_omsid || '');
      const target = row.activity_date >= startInput.value && row.activity_date <= endInput.value ? current : (row.activity_date >= prevStart && row.activity_date <= prevEnd ? previous : null);
      if (!target) return;
      if (!target.has(sku)) target.set(sku, {{sku, description: row.promoted_omsid_description || '', spend: 0, ad_sales: 0}});
      const item = target.get(sku);
      item.spend += n(row.spend);
      item.ad_sales += n(row.ad_sales);
    }});
    const keys = new Set([...current.keys(), ...previous.keys()]);
    const rows = Array.from(keys).map((sku) => {{
      const curr = current.get(sku);
      const prev = previous.get(sku);
      return {{
        sku,
        description: (curr || prev || {{}}).description || '',
        status: curr && prev ? 'Continued' : (curr ? 'Added' : 'Stopped'),
        currentSpend: curr ? curr.spend : 0,
        previousSpend: prev ? prev.spend : 0,
      }};
    }}).sort((a, b) => b.currentSpend - a.currentSpend || b.previousSpend - a.previousSpend);
    if (!rows.length) {{
      host.innerHTML = '';
      return;
    }}
    const state = detailSort.movement;
    const sorted = sortRows(rows, state);
    host.innerHTML = '<h3 class="subheading">Campaign SKU Movement</h3>' +
      `<table class="summary-table sortable-table"><thead><tr>${{th('Promoted OMSID', 'sku', state, 'movement')}}${{th('Description', 'description', state, 'movement')}}${{th('Status', 'status', state, 'movement')}}${{th('Current Spend', 'currentSpend', state, 'movement')}}${{th('Previous Spend', 'previousSpend', state, 'movement')}}</tr></thead><tbody>` +
      sorted.map((row) => `<tr><td>${{row.sku}}</td><td>${{escapeHtml(row.description)}}</td><td>${{row.status}}</td><td>${{fmt(row.currentSpend, 'currency')}}</td><td>${{fmt(row.previousSpend, 'currency')}}</td></tr>`).join('') + '</tbody></table>';
    bindSort(host, 'movement', state);
  }}
  function escapeHtml(value) {{ return String(value || '').replace(/[&<>"']/g, (c) => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c])); }}
  function render() {{
    const days = spanDays(startInput.value, endInput.value);
    const prevEnd = addDays(startInput.value, -1);
    const prevStart = addDays(prevEnd, -(days - 1));
    const weekStart = addDays(startInput.value, -7);
    const weekEnd = addDays(endInput.value, -7);
    const prevMeta = {{label: prevStart + ' to ' + prevEnd, available: rangeWithinData(prevStart, prevEnd)}};
    const weekMeta = {{label: weekStart + ' to ' + weekEnd, available: rangeWithinData(weekStart, weekEnd)}};
    const currentRows = rowsIn(startInput.value, endInput.value).map(finish);
    const curr = aggregate(currentRows);
    renderKpis(curr);
    renderCompare(curr, aggregate(rowsIn(prevStart, prevEnd)), aggregate(rowsIn(weekStart, weekEnd)), prevMeta, weekMeta);
    renderCharts(currentRows);
    renderCampaignTrendSummary();
    renderCampaignSkuMovement();
    renderHaloBreakdown(startInput.value, endInput.value);
    renderTable(currentRows);
  }}
  [startInput, endInput, metricSelect].forEach((el) => el.addEventListener('change', render));
  render();
}})();
</script>
"""


def _template(template_path: str | Path):
    template_path = Path(template_path)
    env = Environment(
        loader=FileSystemLoader(str(template_path.parent)),
        autoescape=select_autoescape(["html"]),
    )
    return env.get_template(template_path.name)


def _render_shell(
    template_path: str | Path,
    output_path: str | Path,
    page_title: str,
    report_title: str,
    report_subtitle: str,
    sections: list[dict[str, str]],
    qa_items: list[str] | None = None,
) -> str:
    output = _template(template_path).render(
        page_title=page_title,
        report_title=report_title,
        report_subtitle=report_subtitle,
        generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        qa_items=qa_items or [],
        sections=sections,
    )
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(output, encoding="utf-8")
    return str(output_path)


def render_detail_reports(
    normalized: dict[str, pd.DataFrame],
    period: str,
    analysis_start: str,
    analysis_end: str,
    output_dir: str | Path,
    template_path: str | Path,
) -> dict[str, list[str]]:
    output_dir = Path(output_dir)
    detail_dir = output_dir / "details"
    detail_dir.mkdir(parents=True, exist_ok=True)
    rendered = {"campaign": [], "sku": []}
    bounds = _data_bounds(normalized)

    specs = [
        ("campaign", "campaign_id", "campaign_name", "Campaign", _entity_daily(normalized, "campaign_id", "campaign_name")),
        ("sku", "promoted_omsid", "promoted_omsid_description", "SKU", _entity_daily(normalized, "promoted_omsid", "promoted_omsid_description")),
    ]
    campaign_sku_rows = _campaign_sku_daily(normalized)
    campaign_sku_by_key: dict[str, list[dict[str, Any]]] = {}
    if not campaign_sku_rows.empty:
        for row in _records(campaign_sku_rows):
            campaign_sku_by_key.setdefault(str(row.get("campaign_id", "")), []).append(row)
    for kind, key_col, label_col, label, daily in specs:
        if daily.empty:
            continue
        halo_by_key: dict[str, list[dict[str, Any]]] = {}
        for row in _halo_rows(normalized, key_col):
            halo_by_key.setdefault(str(row.get(key_col, "")), []).append(row)
        for entity_key, rows in daily.groupby(key_col, dropna=False):
            entity_key = str(entity_key)
            entity_label = str(rows[label_col].dropna().iloc[0]) if not rows[label_col].dropna().empty else ""
            rows = rows.sort_values("activity_date").copy()
            for col in ["spend", "ad_sales", "clicks", "impressions", "self_sales", "halo_sales"]:
                rows[col] = rows[col].astype(float)
            payload = {
                "kind": kind,
                "key": entity_key,
                "label": entity_label,
                "analysisStart": analysis_start,
                "analysisEnd": analysis_end,
                **bounds,
                "metrics": METRICS,
                "rows": _records(rows),
                "haloRows": halo_by_key.get(entity_key, []),
                "campaignSkuRows": campaign_sku_by_key.get(entity_key, []) if kind == "campaign" else [],
            }
            title = f"{label} Detail: {entity_key}"
            subtitle = f"{label}: {entity_key}"
            if entity_label:
                subtitle = f"{subtitle} · {entity_label}"
            body = detail_workspace(payload, "../ad_report.html")
            path = detail_dir / _slug(kind, entity_key)
            rendered[kind].append(
                _render_shell(
                    template_path,
                    path,
                    title,
                    "Home Depot Ads Report",
                    subtitle,
                    [{"id": "interactive-report", "heading": "交互报表", "body_html": body}, {"id": "metric-definitions", "heading": "指标解释", "body_html": formula_block()}],
                )
            )
    return rendered


def render_ad_report(
    marts: dict[str, Any],
    normalized: dict[str, pd.DataFrame],
    qc: dict[str, Any],
    manifest: dict[str, Any],
    period: str,
    analysis_start: str,
    analysis_end: str,
    output_path: str | Path,
    template_path: str | Path,
) -> str:
    output_path = Path(output_path)
    stale_detail_dir = output_path.parent / "details"
    if stale_detail_dir.exists():
        shutil.rmtree(stale_detail_dir)
    payload = _main_payload(normalized, period, analysis_start, analysis_end)
    summary_intro = (
        f'<p>请求区间：<strong>{html.escape(period)}</strong>；'
        f'默认分析区间：<strong>{html.escape(analysis_start)} to {html.escape(analysis_end)}</strong>；'
        f'Package：<strong>{html.escape(manifest["package_id"])}</strong>。</p>'
        f'<p>点击表格中的 Campaign ID 或 Promoted OMSID，会在当前页面展开对应详情。</p>'
    )
    sections = [
        {
            "id": "interactive-report",
            "heading": "交互报表",
            "body_html": summary_intro + interactive_workspace(payload),
        },
        {
            "id": "metric-definitions",
            "heading": "指标解释",
            "body_html": formula_block(),
        },
        {
            "id": "qc-coverage",
            "heading": "QC 与覆盖范围",
            "body_html": qc_body(qc),
        },
    ]
    return _render_shell(
        template_path,
        output_path,
        "Home Depot Ads Report",
        "Home Depot Ads Report",
        "Campaign Summary / Promoted Sales / Purchased Sales",
        sections,
        qc.get("warnings", []) + qc.get("errors", []),
    )


def render_qc_report(
    qc: dict[str, Any],
    manifest: dict[str, Any],
    period: str,
    analysis_start: str,
    analysis_end: str,
    output_path: str | Path,
    template_path: str | Path,
) -> str:
    manifest_table = dataframe_table(
        pd.DataFrame(
            [
                ("Package ID", manifest.get("package_id")),
                ("Period", period),
                ("Analysis Start", analysis_start),
                ("Analysis End", analysis_end),
                ("Source Type", manifest.get("source_type")),
                ("QC Status", qc.get("status")),
            ],
            columns=["key", "value"],
        ),
        [("key", "Key", "text"), ("value", "Value", "text")],
    )
    sections = [
        {"heading": "QC Summary", "body_html": manifest_table},
        {"heading": "Coverage & Warnings", "body_html": qc_body(qc)},
        {
            "heading": "Manifest",
            "body_html": f'<pre class="json-block">{html.escape(json.dumps(manifest, ensure_ascii=False, indent=2))}</pre>',
        },
    ]
    return _render_shell(
        template_path,
        output_path,
        "Home Depot Ads QC Report",
        "Home Depot Ads QC Report",
        "Data quality, coverage, and package manifest",
        sections,
        qc.get("warnings", []) + qc.get("errors", []),
    )





