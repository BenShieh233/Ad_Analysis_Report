from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from etl.ad_loader import load_config
from reports.render_shipout_network import render_shipout_inventory_network


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render a static full Shipout inventory network page.")
    parser.add_argument("--snapshot-date", required=True, help="Shipout snapshot date, e.g. 2026-06-03")
    parser.add_argument("--config", default="config.yaml", help="Config file path")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = load_config(args.config)
    normalized_root = Path(config.get("shipout", {}).get("normalized_dir", "normalized/shipout"))
    source_dir = normalized_root / args.snapshot_date
    mapping_path = source_dir / "shipout_sku_mapping_long.csv"
    stock_path = source_dir / "shipout_stock_sku.csv"
    inventory_path = source_dir / "ad_omsid_inventory.csv"
    for path in [mapping_path, stock_path, inventory_path]:
        if not path.exists():
            raise FileNotFoundError(f"Required file not found: {path}")

    mapping = pd.read_csv(mapping_path, dtype=str)
    stock = pd.read_csv(stock_path, dtype=str)
    inventory = pd.read_csv(inventory_path, dtype=str)
    output_path = Path("outputs/shipout") / args.snapshot_date / "shipout_inventory_network.html"
    rendered = render_shipout_inventory_network(mapping, stock, inventory, args.snapshot_date, output_path)
    print(f"Shipout inventory network generated: {rendered}")


if __name__ == "__main__":
    main()
