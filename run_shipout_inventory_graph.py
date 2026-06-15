from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from etl.ad_loader import load_config
from reports.render_shipout_inventory import render_shipout_inventory_graph


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render a static OMSID inventory graph sample page.")
    parser.add_argument("--snapshot-date", required=True, help="Shipout snapshot date, e.g. 2026-06-02")
    parser.add_argument("--config", default="config.yaml", help="Config file path")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = load_config(args.config)
    normalized_root = Path(config.get("shipout", {}).get("normalized_dir", "normalized/shipout"))
    input_path = normalized_root / args.snapshot_date / "ad_omsid_inventory.csv"
    if not input_path.exists():
        raise FileNotFoundError(f"Inventory file not found: {input_path}")

    inventory = pd.read_csv(input_path, dtype=str)
    output_path = Path("outputs/shipout") / args.snapshot_date / "shipout_inventory_graph.html"
    rendered = render_shipout_inventory_graph(inventory, args.snapshot_date, output_path)
    print(f"Shipout inventory graph generated: {rendered}")


if __name__ == "__main__":
    main()
