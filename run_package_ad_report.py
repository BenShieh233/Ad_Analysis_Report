from __future__ import annotations

import argparse
from pathlib import Path

from etl.ad_loader import load_config
from reports.package_ad_report import bundle_ad_report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a single-file ads report and embed Shipout inventory when available."
    )
    parser.add_argument("--period", required=True, help="Ads output period under outputs/ads.")
    parser.add_argument("--config", default="config.yaml", help="Config file path.")
    parser.add_argument("--output", help="Optional bundled HTML output path.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = load_config(args.config)
    report_path = Path(config["paths"]["output_dir"]) / args.period / "ad_report.html"
    result = bundle_ad_report(report_path, args.output)
    print(f"Bundled report generated: {result.output_path}")
    if result.inventory_embedded:
        print(f"Shipout inventory embedded: {result.inventory_source}")
    else:
        print("Shipout inventory not found; bundled report contains ads data only.")


if __name__ == "__main__":
    main()
