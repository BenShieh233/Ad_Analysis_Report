from __future__ import annotations

import re
from pathlib import Path

import pandas as pd


STOCK_COLUMN_ALIASES = {
    "sku": "shipout_sku",
    "location": "location",
    "standard_qoh": "standard_qoh",
    "damage_qoh": "damage_qoh",
    "inbounding": "inbounding_qty",
    "outbounding": "outbounding_qty",
    "available": "available_qty",
}

STOCK_OUTPUT_COLUMNS = [
    "shipout_sku",
    "available_qty",
    "standard_qoh",
    "damage_qoh",
    "inbounding_qty",
    "outbounding_qty",
    "stock_source_scope",
    "source_row_count",
    "snapshot_date",
    "source_file",
]

MAPPING_OUTPUT_COLUMNS = [
    "promoted_omsid",
    "home_depot_sku",
    "shipout_sku",
    "mapping_source",
    "notes",
]

OMSID_INVENTORY_COLUMNS = [
    "promoted_omsid",
    "home_depot_sku",
    "shipout_sku_list",
    "matched_shipout_sku_list",
    "missing_shipout_sku_list",
    "available_qty",
    "standard_qoh",
    "damage_qoh",
    "inbounding_qty",
    "outbounding_qty",
    "shipout_sku_count",
    "shared_shipout_sku_count",
    "shared_shipout_sku_list",
    "shared_by_omsid_list",
    "shared_by_home_depot_sku_list",
    "shared_inventory_detail",
    "inventory_scope",
    "inventory_match_status",
    "snapshot_date",
]


def normalize_header(value: object) -> str:
    text = str(value).strip()
    text = text.replace("（", "(").replace("）", ")")
    text = re.sub(r"\s+", " ", text)
    return text


def column_key(value: object) -> str:
    text = normalize_header(value).lower()
    text = re.sub(r"[^a-z0-9]+", "_", text)
    return text.strip("_")


def clean_text(series: pd.Series) -> pd.Series:
    text = series.astype("string").str.strip()
    return text.replace({"": pd.NA, "nan": pd.NA, "None": pd.NA})


def clean_number(series: pd.Series) -> pd.Series:
    text = series.astype("string").str.strip()
    text = text.str.replace(r"[\$,]", "", regex=True)
    text = text.replace({"": pd.NA, "nan": pd.NA, "None": pd.NA, "-": pd.NA})
    return pd.to_numeric(text, errors="coerce")


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out.columns = [normalize_header(col) for col in out.columns]
    return out


def normalize_stock(raw: pd.DataFrame, snapshot_date: str, source_file: str) -> pd.DataFrame:
    source = normalize_columns(raw)
    rename = {}
    for col in source.columns:
        key = column_key(col)
        if key in STOCK_COLUMN_ALIASES:
            rename[col] = STOCK_COLUMN_ALIASES[key]

    df = source.rename(columns=rename)
    required = ["shipout_sku", "location"]
    missing = [col for col in required if col not in df.columns]
    if missing:
        raise ValueError(f"Shipout stock table missing required columns: {', '.join(missing)}")

    keep = [
        "shipout_sku",
        "location",
        "standard_qoh",
        "damage_qoh",
        "inbounding_qty",
        "outbounding_qty",
        "available_qty",
    ]
    for col in keep:
        if col not in df.columns:
            df[col] = pd.NA

    out = df[keep].copy()
    out["shipout_sku"] = clean_text(out["shipout_sku"])
    out["location"] = clean_text(out["location"])
    for col in ["standard_qoh", "damage_qoh", "inbounding_qty", "outbounding_qty", "available_qty"]:
        out[col] = clean_number(out[col])
    out = out.dropna(subset=["shipout_sku"])

    rows = []
    for shipout_sku, group in out.groupby("shipout_sku", sort=False, dropna=True):
        location = group["location"].astype("string").str.strip().str.lower()
        multiple = group[location.eq("multiple")]
        if not multiple.empty:
            row = multiple.iloc[0].copy()
            source_scope = "multiple_summary"
        else:
            row = pd.Series(
                {
                    "shipout_sku": shipout_sku,
                    "location": pd.NA,
                    "standard_qoh": group["standard_qoh"].sum(min_count=1),
                    "damage_qoh": group["damage_qoh"].sum(min_count=1),
                    "inbounding_qty": group["inbounding_qty"].sum(min_count=1),
                    "outbounding_qty": group["outbounding_qty"].sum(min_count=1),
                    "available_qty": group["available_qty"].sum(min_count=1),
                }
            )
            source_scope = "summed_locations"

        rows.append(
            {
                "shipout_sku": str(shipout_sku).strip(),
                "available_qty": row["available_qty"],
                "standard_qoh": row["standard_qoh"],
                "damage_qoh": row["damage_qoh"],
                "inbounding_qty": row["inbounding_qty"],
                "outbounding_qty": row["outbounding_qty"],
                "stock_source_scope": source_scope,
                "source_row_count": int(len(group)),
                "snapshot_date": snapshot_date,
                "source_file": source_file,
            }
        )

    return pd.DataFrame(rows, columns=STOCK_OUTPUT_COLUMNS)


def merge_unique_values(series):
    """合并唯一值，单行返回原值，多行用'|'连接"""
    unique_vals = series.dropna().unique()
    if len(unique_vals) == 1:
        return unique_vals[0]
    return '|'.join(map(str, unique_vals))


def merge_stock_table(raw: dict, snapshot_date: str) -> pd.DataFrame:
    dfs = []
    for name, stock in raw.items():
        df = normalize_stock(
            stock,
            snapshot_date=snapshot_date,
            source_file=name,
        )
        dfs.append(df)
    combined_df = pd.concat(dfs, ignore_index=True)

    # 定义聚合规则
    agg_rules = {}

    # 对所有数值列求和
    numeric_cols = [
        "standard_qoh",
        "damage_qoh",
        "inbounding_qty",
        "outbounding_qty",
        "available_qty",
    ]
    for col in numeric_cols:
            agg_rules[col] = 'sum'

    # 特殊列：合并唯一值
    for col in ['stock_source_scope', 'snapshot_date', 'source_file']:
        if col in combined_df.columns:
            agg_rules[col] = merge_unique_values

    result = combined_df.groupby('shipout_sku', as_index=False).agg(agg_rules)
    result.loc[
        result['stock_source_scope'].astype(str).str.contains('multiple_summary', na=False),
        'stock_source_scope'
    ] = 'multiple_summary'

    return result


def find_mapping_columns(raw: pd.DataFrame) -> tuple[str, str | None, list[str]]:
    columns = list(raw.columns)
    normalized = {normalize_header(col): col for col in columns}
    by_key = {column_key(col): col for col in columns}

    omsid_col = by_key.get("omsid")
    if omsid_col is None:
        raise ValueError("Shipout mapping table missing required column: OMSID")

    home_depot_col = normalized.get("Home Depot-CARRO US SKU")
    if home_depot_col is None:
        home_depot_col = next((col for col in columns if "Home Depot" in normalize_header(col)), None)

    shipout_df = raw.copy()
    shipout_df = shipout_df.drop(columns=[omsid_col, home_depot_col])
    shipout_cols = [
        col for col in shipout_df.columns
        if "备注" not in normalize_header(col)
    ]
    if not shipout_cols:
        raise ValueError("Shipout mapping table has no ShipOut SKU columns")

    return omsid_col, home_depot_col, shipout_cols


def normalize_mapping(raw: pd.DataFrame) -> pd.DataFrame:
    source = normalize_columns(raw)
    omsid_col, home_depot_col, shipout_cols = find_mapping_columns(source)
    notes_col = next((col for col in source.columns if column_key(col) in {"notes", "remark"} or normalize_header(col) == "备注"), None)

    base = source.copy()
    base["_promoted_omsid"] = clean_text(base[omsid_col])
    base["_home_depot_sku"] = clean_text(base[home_depot_col]) if home_depot_col else pd.NA
    base["_notes"] = clean_text(base[notes_col]) if notes_col else pd.NA
    base = base.dropna(subset=["_promoted_omsid"])

    rows = []
    for _, row in base.iterrows():
        seen_for_omsid: set[str] = set()
        for col in shipout_cols:
            value = row.get(col)
            if pd.isna(value):
                continue
            shipout_sku = str(value).strip()
            if not shipout_sku or shipout_sku.lower() == "nan":
                continue
            if shipout_sku in seen_for_omsid:
                continue
            seen_for_omsid.add(shipout_sku)
            rows.append(
                {
                    "promoted_omsid": str(row["_promoted_omsid"]).strip(),
                    "home_depot_sku": "" if pd.isna(row["_home_depot_sku"]) else str(row["_home_depot_sku"]).strip(),
                    "shipout_sku": shipout_sku,
                    "mapping_source": normalize_header(col),
                    "notes": "" if pd.isna(row["_notes"]) else str(row["_notes"]).strip(),
                }
            )

    mapping = pd.DataFrame(rows)
    if mapping.empty:
        return pd.DataFrame(columns=MAPPING_OUTPUT_COLUMNS)
    return mapping.drop_duplicates().reset_index(drop=True)


def build_omsid_inventory(
    mapping: pd.DataFrame,
    stock: pd.DataFrame,
    snapshot_date: str,
    promoted_omsids: pd.Series | None = None,
) -> pd.DataFrame:
    mapping = mapping.copy()
    stock = stock.copy()

    if mapping.empty:
        if promoted_omsids is None:
            return pd.DataFrame(columns=OMSID_INVENTORY_COLUMNS)
        requested = pd.DataFrame({"promoted_omsid": clean_text(promoted_omsids).dropna().astype(str).unique()})
        requested["inventory_match_status"] = "no_mapping"
        requested["inventory_scope"] = "no_match"
        requested["snapshot_date"] = snapshot_date
        for col in OMSID_INVENTORY_COLUMNS:
            if col not in requested.columns:
                requested[col] = pd.NA
        return requested[OMSID_INVENTORY_COLUMNS].reset_index(drop=True)

    for col in STOCK_OUTPUT_COLUMNS:
        if col not in stock.columns:
            stock[col] = pd.NA

    shared = (
        mapping.groupby("shipout_sku")["promoted_omsid"]
        .nunique()
        .rename("mapped_omsid_count")
        .reset_index()
    )
    shared_lookup: dict[str, pd.DataFrame] = {
        str(shipout_sku): group[["promoted_omsid", "home_depot_sku"]].drop_duplicates()
        for shipout_sku, group in mapping.groupby("shipout_sku", sort=False)
    }
    mapping = mapping.merge(shared, on="shipout_sku", how="left")
    merged = mapping.merge(stock, on="shipout_sku", how="left")

    rows = []
    for omsid, group in merged.groupby("promoted_omsid", sort=False, dropna=True):
        sku_stock = group.drop_duplicates("shipout_sku")
        matched_skus = sorted(
            sku_stock.loc[sku_stock["available_qty"].notna(), "shipout_sku"].dropna().unique()
        )
        missing_skus = sorted(
            sku_stock.loc[sku_stock["available_qty"].isna(), "shipout_sku"].dropna().unique()
        )
        shared_skus = sorted(sku_stock.loc[sku_stock["mapped_omsid_count"].fillna(0) > 1, "shipout_sku"].dropna().unique())
        matched_stock = sku_stock["available_qty"].notna()
        if not matched_stock.any():
            status = "mapped_but_no_stock"
        else:
            status = "matched"
        if len(shared_skus) == 0:
            scope = "exclusive"
        elif len(shared_skus) == sku_stock["shipout_sku"].nunique():
            scope = "shared"
        else:
            scope = "mixed"

        shared_by_omsids: set[str] = set()
        shared_by_home_depot_skus: set[str] = set()
        shared_detail: list[str] = []
        for shared_sku in shared_skus:
            peers = shared_lookup.get(str(shared_sku), pd.DataFrame())
            peers = peers.loc[peers["promoted_omsid"].astype(str) != str(omsid)]
            if peers.empty:
                continue
            peer_parts = []
            for _, peer in peers.iterrows():
                peer_omsid = str(peer["promoted_omsid"]).strip()
                peer_home_depot_sku = str(peer.get("home_depot_sku", "")).strip()
                if peer_omsid:
                    shared_by_omsids.add(peer_omsid)
                if peer_home_depot_sku:
                    shared_by_home_depot_skus.add(peer_home_depot_sku)
                peer_parts.append(
                    f"{peer_omsid}/{peer_home_depot_sku}" if peer_home_depot_sku else peer_omsid
                )
            if peer_parts:
                shared_detail.append(f"{shared_sku}=>" + "|".join(sorted(peer_parts)))

        first_home_depot = group["home_depot_sku"].replace("", pd.NA).dropna()
        rows.append(
            {
                "promoted_omsid": str(omsid),
                "home_depot_sku": "" if first_home_depot.empty else str(first_home_depot.iloc[0]),
                "shipout_sku_list": ";".join(sorted(sku_stock["shipout_sku"].dropna().unique())),
                "matched_shipout_sku_list": ";".join(matched_skus),
                "missing_shipout_sku_list": ";".join(missing_skus),
                "available_qty": sku_stock["available_qty"].sum(min_count=1),
                "standard_qoh": sku_stock["standard_qoh"].sum(min_count=1),
                "damage_qoh": sku_stock["damage_qoh"].sum(min_count=1),
                "inbounding_qty": sku_stock["inbounding_qty"].sum(min_count=1),
                "outbounding_qty": sku_stock["outbounding_qty"].sum(min_count=1),
                "shipout_sku_count": int(sku_stock["shipout_sku"].nunique()),
                "shared_shipout_sku_count": len(shared_skus),
                "shared_shipout_sku_list": ";".join(shared_skus),
                "shared_by_omsid_list": ";".join(sorted(shared_by_omsids)),
                "shared_by_home_depot_sku_list": ";".join(sorted(shared_by_home_depot_skus)),
                "shared_inventory_detail": ";".join(shared_detail),
                "inventory_scope": scope,
                "inventory_match_status": status,
                "snapshot_date": snapshot_date,
            }
        )

    result = pd.DataFrame(rows, columns=OMSID_INVENTORY_COLUMNS)
    if promoted_omsids is not None:
        requested = pd.DataFrame({"promoted_omsid": clean_text(promoted_omsids).dropna().astype(str).unique()})
        result = requested.merge(result, on="promoted_omsid", how="left")
        result["inventory_match_status"] = result["inventory_match_status"].fillna("no_mapping")
        result["inventory_scope"] = result["inventory_scope"].fillna("no_match")
        result["snapshot_date"] = result["snapshot_date"].fillna(snapshot_date)

    return result.reset_index(drop=True)


def write_shipout_csvs(
    stock: pd.DataFrame,
    mapping: pd.DataFrame,
    omsid_inventory: pd.DataFrame,
    normalized_root: str | Path,
    snapshot_date: str,
) -> dict[str, str]:
    out_dir = Path(normalized_root) / snapshot_date
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "shipout_stock_sku": out_dir / "shipout_stock_sku.csv",
        "shipout_sku_mapping_long": out_dir / "shipout_sku_mapping_long.csv",
        "ad_omsid_inventory": out_dir / "ad_omsid_inventory.csv",
    }
    stock.to_csv(paths["shipout_stock_sku"], index=False, encoding="utf-8-sig")
    mapping.to_csv(paths["shipout_sku_mapping_long"], index=False, encoding="utf-8-sig")
    omsid_inventory.to_csv(paths["ad_omsid_inventory"], index=False, encoding="utf-8-sig")
    return {key: str(path) for key, path in paths.items()}
