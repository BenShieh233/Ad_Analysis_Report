from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import yaml


@dataclass(frozen=True)
class LoadedSheet:
    key: str
    file_name: str
    source_path: Path
    archived_path: Path | None
    metadata: dict[str, Any]
    data: pd.DataFrame
    file_hash: str


def load_config(path: str | Path = "config.yaml") -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def resolve_package_dir(config: dict[str, Any], period: str) -> Path:
    root = Path(config["paths"]["input_dir"])
    direct = root / period
    if direct.exists():
        return direct

    fallback = Path("input") / period
    if fallback.exists():
        return fallback

    raise FileNotFoundError(
        f"Input package not found. Tried '{direct}' and '{fallback}'."
    )


def make_package_id(now: datetime | None = None) -> str:
    now = now or datetime.now()
    return f"adpkg_{now:%Y%m%d_%H%M%S}"


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_metadata(path: Path, sheet_name: str, metadata_rows: int, header_index: int) -> dict[str, Any]:
    raw = pd.read_excel(path, sheet_name=sheet_name, header=None, nrows=metadata_rows)

    def cell(row: int) -> str:
        if row >= len(raw) or pd.isna(raw.iloc[row, 0]):
            return ""
        return str(raw.iloc[row, 0]).strip()

    return {
        "report_name": cell(0),
        "exported_period_text": cell(1),
        "attribution_note": cell(2),
        "detected_header_row": header_index + 1,
    }


def archive_inputs(
    config: dict[str, Any],
    period: str,
    package_id: str,
    package_dir: Path,
    hashes: dict[str, str],
) -> tuple[Path, dict[str, Any]]:
    raw_dir = Path(config["paths"]["raw_dir"]) / period / package_id
    raw_dir.mkdir(parents=True, exist_ok=True)

    files = {}
    expected = config["ads"]["input"]["expected_files"]
    for key, file_name in expected.items():
        src = package_dir / file_name
        if src.exists():
            dst = raw_dir / file_name
            shutil.copy2(src, dst)
            files[key] = {
                "file_name": file_name,
                "source_path": str(src),
                "archived_path": str(dst),
                "sha256": hashes[key],
            }

    manifest = {
        "package_id": package_id,
        "period": period,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "source_type": config["ads"]["source_type"],
        "files": files,
    }
    (raw_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return raw_dir, manifest


def load_excel_package(
    config: dict[str, Any],
    period: str,
    package_id: str,
    archive: bool = True,
) -> tuple[dict[str, LoadedSheet], dict[str, Any]]:
    package_dir = resolve_package_dir(config, period)
    excel_cfg = config["ads"]["input"]
    sheet_name = excel_cfg["sheet_name"]
    header_index = int(excel_cfg["header_row_index"])
    metadata_rows = int(excel_cfg["metadata_rows"])

    hashes: dict[str, str] = {}
    for key, file_name in excel_cfg["expected_files"].items():
        path = package_dir / file_name
        if path.exists():
            hashes[key] = file_sha256(path)

    raw_dir: Path | None = None
    manifest: dict[str, Any] = {
        "package_id": package_id,
        "period": period,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "source_type": config["ads"]["source_type"],
        "files": {},
    }
    if archive:
        raw_dir, manifest = archive_inputs(config, period, package_id, package_dir, hashes)

    loaded: dict[str, LoadedSheet] = {}
    for key, file_name in excel_cfg["expected_files"].items():
        path = package_dir / file_name
        if not path.exists():
            continue
        metadata = read_metadata(path, sheet_name, metadata_rows, header_index)
        data = pd.read_excel(path, sheet_name=sheet_name, header=header_index, dtype=str)
        data = data.dropna(how="all")
        archived_path = raw_dir / file_name if raw_dir else None
        loaded[key] = LoadedSheet(
            key=key,
            file_name=file_name,
            source_path=path,
            archived_path=archived_path,
            metadata=metadata,
            data=data,
            file_hash=hashes[key],
        )

    manifest["loaded_keys"] = sorted(loaded)
    return loaded, manifest
