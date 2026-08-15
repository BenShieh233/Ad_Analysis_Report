from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from etl.shipout_normalizer import column_key, normalize_header


@dataclass(frozen=True)
class ShipoutValidationResult:
    warnings: list[str]
    errors: list[str]

    @property
    def ok(self) -> bool:
        return not self.errors


def validate_shipout_raw(stock_raw: list[pd.DataFrame], mapping_raw: pd.DataFrame) -> ShipoutValidationResult:
    warnings: list[str] = []
    errors: list[str] = []

    for name, df in stock_raw.items():
        stock_keys = {column_key(col) for col in df.columns}
        for required in ["sku", "location"]:
            if required not in stock_keys:
                errors.append(f"shipout_stock.xlsx missing required column: {required}")

        useful_stock = {"standard_qoh", "inbounding", "outbounding", "available"}
        missing_stock = sorted(useful_stock - stock_keys)
        if missing_stock:
            warnings.append(f"{name} missing optional quantity columns: {', '.join(missing_stock)}")

    mapping_headers = [normalize_header(col) for col in mapping_raw.columns]
    mapping_keys = {column_key(col) for col in mapping_raw.columns}
    if "omsid" not in mapping_keys:
        errors.append("shipout_sku_mapping.xlsx missing required column: OMSID")
    shipout_cols = [col for col in mapping_headers if col.lower().startswith("shipout sku")]
    if not shipout_cols:
        errors.append("shipout_sku_mapping.xlsx has no ShipOut SKU columns")

    return ShipoutValidationResult(warnings=warnings, errors=errors)


def validate_shipout_normalized(
    stock: pd.DataFrame,
    mapping: pd.DataFrame,
    omsid_inventory: pd.DataFrame,
) -> ShipoutValidationResult:
    warnings: list[str] = []
    errors: list[str] = []

    if stock.empty:
        errors.append("normalized Shipout stock is empty")
    if mapping.empty:
        errors.append("normalized Shipout mapping is empty")

    if not stock.empty:
        duplicated_stock = stock.loc[stock["shipout_sku"].duplicated(), "shipout_sku"].dropna().unique()
        if len(duplicated_stock):
            errors.append(f"stock normalization produced duplicate shipout_sku rows: {len(duplicated_stock)}")

        no_available = int(stock["available_qty"].isna().sum()) if "available_qty" in stock.columns else len(stock)
        if no_available:
            warnings.append(f"{no_available} Shipout SKU rows have no available_qty")

    if not mapping.empty:
        no_stock = sorted(set(mapping["shipout_sku"]) - set(stock["shipout_sku"]))
        if no_stock:
            sample = ", ".join(no_stock[:10])
            warnings.append(f"{len(no_stock)} mapped Shipout SKU values are not found in stock table. Sample: {sample}")

        shared = mapping.groupby("shipout_sku")["promoted_omsid"].nunique()
        shared = shared[shared > 1]
        if not shared.empty:
            warnings.append(f"{len(shared)} Shipout SKU values are mapped to multiple OMSIDs")

        empty_omsid = int(mapping["promoted_omsid"].astype("string").str.strip().eq("").sum())
        if empty_omsid:
            warnings.append(f"{empty_omsid} mapping rows have empty OMSID after cleaning")

    if not omsid_inventory.empty:
        status_counts = omsid_inventory["inventory_match_status"].value_counts(dropna=False).to_dict()
        no_mapping = int(status_counts.get("no_mapping", 0))
        mapped_no_stock = int(status_counts.get("mapped_but_no_stock", 0))
        if no_mapping:
            warnings.append(f"{no_mapping} promoted OMSIDs have no Shipout SKU mapping")
        if mapped_no_stock:
            warnings.append(f"{mapped_no_stock} promoted OMSIDs are mapped but have no stock match")

    return ShipoutValidationResult(warnings=warnings, errors=errors)
