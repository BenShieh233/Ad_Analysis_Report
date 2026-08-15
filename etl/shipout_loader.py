from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd


@dataclass(frozen=True)
class LoadedShipoutTables:
    snapshot_date: str
    stock_path: Path
    mapping_path: Path
    mapping_sheet: str
    stock: pd.DataFrame
    mapping: pd.DataFrame


def resolve_shipout_paths(
    config: dict[str, Any],
    snapshot_date: str,
) -> tuple[Path, Path, str]:
    cfg = config.get("shipout", {})
    input_dir = Path(cfg.get("input_dir", "input/shipout"))
    stock_files = cfg.get("raw_stock_files", ["upland.xlsx", "covina.xlsx"])
    stock_path = []
    for stock_file in stock_files:
        stock_path.append(input_dir / snapshot_date / stock_file)
    stock_file = cfg.get("stock_file", "shipout_stock.xlsx")
    mapping_file = cfg.get("mapping_file", "shipout_sku_mapping.xlsx")
    mapping_sheet = cfg.get("mapping_sheet", "Home Depot CARRO US")

    return stock_path, input_dir / mapping_file, mapping_sheet


def read_table(path: Path, sheet_name: str | None = None) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Input file not found: {path}")

    suffix = path.suffix.lower()
    if suffix in {".xlsx", ".xlsm", ".xls"}:
        return pd.read_excel(path, sheet_name=sheet_name or 0, dtype=str)
    if suffix == ".csv":
        return pd.read_csv(path, dtype=str)
    raise ValueError(f"Unsupported file type: {path.suffix}")


def load_shipout_tables(
    config: dict[str, Any],
    snapshot_date: str,
) -> LoadedShipoutTables:
    stock_path, mapping_path, mapping_sheet = resolve_shipout_paths(config, snapshot_date)
    stock = {}
    for path in stock_path:
        stock[path.name] = read_table(path).dropna(how="all")
    mapping = read_table(mapping_path, mapping_sheet)
    return LoadedShipoutTables(
        snapshot_date=snapshot_date,
        stock_path=stock_path,
        mapping_path=mapping_path,
        mapping_sheet=mapping_sheet,
        stock=stock,
        mapping=mapping.dropna(how="all"),
    )
