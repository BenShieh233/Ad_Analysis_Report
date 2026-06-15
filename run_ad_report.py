from __future__ import annotations

import argparse
import json
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any

from etl.ad_loader import load_config, load_excel_package, make_package_id
from etl.ad_normalizer import normalize_loaded_sheets, write_normalized_csvs
from etl.ad_qc import build_qc
from etl.ad_validator import validate_loaded_sheets
from marts.build_ad_mart import build_ad_marts
from reports.package_ad_report import bundle_ad_report
from reports.render_ad_report import render_ad_report, render_qc_report
from reports.shipout_sidecar import sync_shipout_sidecar


def parse_period(period: str) -> tuple[date, date]:
    match = re.fullmatch(r"(\d{4}-\d{2}-\d{2})_to_(\d{4}-\d{2}-\d{2})", period)
    if not match:
        raise ValueError("period must use YYYY-MM-DD_to_YYYY-MM-DD")
    return date.fromisoformat(match.group(1)), date.fromisoformat(match.group(2))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate the Home Depot ads static HTML report.")
    parser.add_argument("--period", required=True, help="Input package folder, e.g. 2026-02-01_to_2026-04-30")
    parser.add_argument("--analysis-start", help="Analysis start date, YYYY-MM-DD")
    parser.add_argument("--analysis-end", help="Analysis end date, YYYY-MM-DD")
    parser.add_argument("--config", default="config.yaml", help="Config file path")
    parser.add_argument("--no-archive", action="store_true", help="Skip raw archive copy")
    parser.add_argument(
        "--shipout-snapshot",
        help="Optional normalized Shipout snapshot date, e.g. 2026-06-03",
    )
    parser.add_argument(
        "--bundle",
        action="store_true",
        help="Also create ad_report_bundled.html with Shipout inventory embedded when available.",
    )
    return parser.parse_args()


def write_report_manifest(
    output_dir: Path,
    manifest: dict[str, Any],
    normalized_paths: dict[str, str],
    qc: dict[str, Any],
    report_path: str,
    qc_report_path: str,
    analysis_start: date,
    analysis_end: date,
) -> None:
    payload = {
        **manifest,
        "analysis_start": analysis_start.isoformat(),
        "analysis_end": analysis_end.isoformat(),
        "normalized_paths": normalized_paths,
        "report_path": report_path,
        "qc_report_path": qc_report_path,
        "qc": qc,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "report_manifest.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )


def main() -> None:
    args = parse_args()
    config = load_config(args.config)
    period_start, period_end = parse_period(args.period)
    analysis_start = date.fromisoformat(args.analysis_start) if args.analysis_start else period_start
    analysis_end = date.fromisoformat(args.analysis_end) if args.analysis_end else period_end
    if analysis_start > analysis_end:
        raise ValueError("analysis-start cannot be after analysis-end")

    package_id = make_package_id()
    loaded, manifest = load_excel_package(
        config,
        args.period,
        package_id,
        archive=not args.no_archive,
    )

    validation = validate_loaded_sheets(
        loaded,
        allow_partial_report=bool(config["ads"]["package_policy"]["allow_partial_report"]),
    )
    if validation.errors:
        raise RuntimeError("Schema validation failed:\n" + "\n".join(validation.errors))

    normalized = normalize_loaded_sheets(loaded)
    normalized_paths = write_normalized_csvs(
        normalized,
        config["paths"]["normalized_dir"],
        package_id,
    )
    marts = build_ad_marts(normalized, analysis_start, analysis_end, config)
    qc = build_qc(
        normalized,
        validation.warnings,
        validation.errors,
        analysis_start,
        analysis_end,
        config,
    )

    output_dir = Path(config["paths"]["output_dir"]) / args.period
    shipout_sidecar_path = None
    if args.shipout_snapshot:
        shipout_sidecar_path = sync_shipout_sidecar(
            config.get("shipout", {}).get("normalized_dir", "normalized/shipout"),
            args.shipout_snapshot,
            output_dir,
        )
    report_path = output_dir / "ad_report.html"
    rendered = render_ad_report(
        marts=marts,
        normalized=normalized,
        qc=qc,
        manifest=manifest,
        period=args.period,
        analysis_start=analysis_start.isoformat(),
        analysis_end=analysis_end.isoformat(),
        output_path=report_path,
        template_path=config["paths"]["template_path"],
    )
    qc_report_path = render_qc_report(
        qc=qc,
        manifest=manifest,
        period=args.period,
        analysis_start=analysis_start.isoformat(),
        analysis_end=analysis_end.isoformat(),
        output_path=output_dir / "ad_qc_report.html",
        template_path=config["paths"]["template_path"],
    )
    write_report_manifest(
        output_dir,
        manifest,
        normalized_paths,
        qc,
        rendered,
        qc_report_path,
        analysis_start,
        analysis_end,
    )
    if shipout_sidecar_path:
        report_manifest_path = output_dir / "report_manifest.json"
        report_manifest = json.loads(report_manifest_path.read_text(encoding="utf-8"))
        report_manifest["shipout_snapshot_date"] = args.shipout_snapshot
        report_manifest["shipout_sidecar_path"] = shipout_sidecar_path
        report_manifest_path.write_text(
            json.dumps(report_manifest, ensure_ascii=False, indent=2, default=str),
            encoding="utf-8",
        )
    bundled = None
    if args.bundle:
        bundled = bundle_ad_report(report_path, sidecar_path=shipout_sidecar_path)
        report_manifest_path = output_dir / "report_manifest.json"
        report_manifest = json.loads(report_manifest_path.read_text(encoding="utf-8"))
        report_manifest["bundled_report_path"] = bundled.output_path
        report_manifest["bundled_inventory_embedded"] = bundled.inventory_embedded
        report_manifest_path.write_text(
            json.dumps(report_manifest, ensure_ascii=False, indent=2, default=str),
            encoding="utf-8",
        )
    print(f"Report generated: {rendered}")
    print(f"QC report generated: {qc_report_path}")
    print(f"QC status: {qc['status']}")
    if shipout_sidecar_path:
        print(f"Shipout inventory attached: {shipout_sidecar_path}")
    if bundled:
        print(f"Bundled report generated: {bundled.output_path}")
        print(f"Bundled inventory embedded: {bundled.inventory_embedded}")


if __name__ == "__main__":
    main()
