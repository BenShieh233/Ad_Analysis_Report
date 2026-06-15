from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from reports.render_shipout_network import build_network_payload


SIDECAR_FILE_NAME = "shipout_inventory_payload.js"


def load_shipout_report_payload(
    normalized_root: str | Path,
    snapshot_date: str,
) -> dict[str, Any]:
    source_dir = Path(normalized_root) / snapshot_date
    mapping_path = source_dir / "shipout_sku_mapping_long.csv"
    stock_path = source_dir / "shipout_stock_sku.csv"
    inventory_path = source_dir / "ad_omsid_inventory.csv"
    for path in [mapping_path, stock_path, inventory_path]:
        if not path.exists():
            raise FileNotFoundError(f"Required Shipout normalized file not found: {path}")

    mapping = pd.read_csv(mapping_path, dtype=str)
    stock = pd.read_csv(stock_path, dtype=str)
    inventory = pd.read_csv(inventory_path, dtype=str).fillna("")
    network = build_network_payload(mapping, stock, inventory)
    inventory_by_omsid = {
        str(row["promoted_omsid"]): {
            key: "" if pd.isna(value) else value
            for key, value in row.items()
        }
        for row in inventory.to_dict(orient="records")
    }
    return {
        "snapshotDate": snapshot_date,
        "inventoryByOmsid": inventory_by_omsid,
        "nodes": network["nodes"],
        "edges": network["edges"],
        "stats": network["stats"],
        "sourceFiles": {
            "mapping": str(mapping_path),
            "stock": str(stock_path),
            "inventory": str(inventory_path),
        },
    }


def write_shipout_report_sidecar(
    payload: dict[str, Any],
    output_dir: str | Path,
) -> str:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / SIDECAR_FILE_NAME
    data = json.dumps(payload, ensure_ascii=False, default=str).replace("</", "<\\/")
    path.write_text(
        "window.SHIPOUT_INVENTORY_PAYLOAD = " + data + ";\n",
        encoding="utf-8",
    )
    return str(path)


def sync_shipout_sidecar(
    normalized_root: str | Path,
    snapshot_date: str,
    output_dir: str | Path,
) -> str:
    payload = load_shipout_report_payload(normalized_root, snapshot_date)
    return write_shipout_report_sidecar(payload, output_dir)
