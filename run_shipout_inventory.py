from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from etl.ad_loader import load_config
from etl.shipout_loader import load_shipout_tables
from etl.shipout_normalizer import (
    build_omsid_inventory,
    normalize_mapping,
    normalize_stock,
    write_shipout_csvs,
)
from etl.shipout_validator import validate_shipout_normalized, validate_shipout_raw
from reports.shipout_sidecar import sync_shipout_sidecar


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Normalize Shipout inventory and OMSID mapping tables.")
    parser.add_argument("--snapshot-date", required=True, help="Shipout stock snapshot date, e.g. 2026-06-02")
    parser.add_argument("--config", default="config.yaml", help="Config file path")
    parser.add_argument(
        "--promoted-omsids-csv",
        help="Optional CSV containing promoted_omsid values to detect no_mapping cases before report integration.",
    )
    parser.add_argument(
        "--promoted-omsid-column",
        default="promoted_omsid",
        help="Column name in --promoted-omsids-csv. Defaults to promoted_omsid.",
    )
    parser.add_argument(
        "--sync-ad-period",
        action="append",
        default=[],
        help="Ads output period to refresh with this inventory snapshot. May be repeated.",
    )
    return parser.parse_args()


def load_promoted_omsids(path: str | None, column: str) -> pd.Series | None:
    if not path:
        return None
    df = pd.read_csv(path, dtype=str)
    if column not in df.columns:
        raise ValueError(f"{path} missing promoted OMSID column: {column}")
    return df[column]


def main() -> None:
    args = parse_args()
    config = load_config(args.config)
    loaded = load_shipout_tables(config, args.snapshot_date)

    raw_validation = validate_shipout_raw(loaded.stock, loaded.mapping)
    if raw_validation.errors:
        raise RuntimeError("Shipout raw schema validation failed:\n" + "\n".join(raw_validation.errors))

    stock = normalize_stock(
        loaded.stock,
        snapshot_date=args.snapshot_date,
        source_file=str(loaded.stock_path),
    )
    mapping = normalize_mapping(loaded.mapping)
    promoted_omsids = load_promoted_omsids(args.promoted_omsids_csv, args.promoted_omsid_column)
    omsid_inventory = build_omsid_inventory(mapping, stock, args.snapshot_date, promoted_omsids)

    normalized_root = config.get("shipout", {}).get("normalized_dir", "normalized/shipout")
    paths = write_shipout_csvs(stock, mapping, omsid_inventory, normalized_root, args.snapshot_date)

    normalized_validation = validate_shipout_normalized(stock, mapping, omsid_inventory)
    qc = {
        "snapshot_date": args.snapshot_date,
        "stock_path": str(loaded.stock_path),
        "mapping_path": str(loaded.mapping_path),
        "mapping_sheet": loaded.mapping_sheet,
        "warnings": raw_validation.warnings + normalized_validation.warnings,
        "errors": normalized_validation.errors,
        "outputs": paths,
        "row_counts": {
            "shipout_stock_sku": len(stock),
            "shipout_sku_mapping_long": len(mapping),
            "ad_omsid_inventory": len(omsid_inventory),
        },
    }

    out_dir = Path(normalized_root) / args.snapshot_date
    (out_dir / "shipout_inventory_manifest.json").write_text(
        json.dumps(qc, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )

    if qc["errors"]:
        raise RuntimeError("Shipout normalized validation failed:\n" + "\n".join(qc["errors"]))

    print(f"Shipout inventory normalized: {out_dir}")
    print(json.dumps(qc["row_counts"], ensure_ascii=False))
    if qc["warnings"]:
        print("Warnings:")
        for warning in qc["warnings"]:
            print(f"- {warning}")
    for period in args.sync_ad_period:
        ads_output_dir = Path(config["paths"]["output_dir"]) / period
        sidecar = sync_shipout_sidecar(normalized_root, args.snapshot_date, ads_output_dir)
        print(f"Ads inventory sidecar refreshed without rerunning ads: {sidecar}")


if __name__ == "__main__":
    main()
