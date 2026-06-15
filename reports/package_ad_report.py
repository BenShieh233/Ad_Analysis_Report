from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from reports.shipout_sidecar import SIDECAR_FILE_NAME


SIDECAR_SCRIPT_TAG = f'<script src="{SIDECAR_FILE_NAME}"></script>'


@dataclass(frozen=True)
class BundleResult:
    output_path: str
    inventory_embedded: bool
    inventory_source: str | None


def bundle_ad_report(
    report_path: str | Path,
    output_path: str | Path | None = None,
    sidecar_path: str | Path | None = None,
) -> BundleResult:
    report_path = Path(report_path)
    if not report_path.exists():
        raise FileNotFoundError(f"Ads report not found: {report_path}")

    output_path = Path(output_path) if output_path else report_path.with_name("ad_report_bundled.html")
    detected_sidecar = Path(sidecar_path) if sidecar_path else report_path.parent / SIDECAR_FILE_NAME
    html = report_path.read_text(encoding="utf-8")
    if SIDECAR_SCRIPT_TAG not in html:
        raise ValueError(f"Report does not contain expected inventory script tag: {SIDECAR_SCRIPT_TAG}")

    inventory_embedded = detected_sidecar.exists()
    if inventory_embedded:
        sidecar = detected_sidecar.read_text(encoding="utf-8").replace("</script>", "<\\/script>")
        replacement = (
            "<script>\n"
            f"{sidecar}"
            "window.SHIPOUT_INVENTORY_EMBEDDED = true;\n"
            "</script>"
        )
        inventory_source = str(detected_sidecar)
    else:
        replacement = "<script>window.SHIPOUT_INVENTORY_EMBEDDED = false;</script>"
        inventory_source = None

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html.replace(SIDECAR_SCRIPT_TAG, replacement, 1), encoding="utf-8")
    return BundleResult(
        output_path=str(output_path),
        inventory_embedded=inventory_embedded,
        inventory_source=inventory_source,
    )
