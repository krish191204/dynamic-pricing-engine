"""Download the Kaggle women's clothing ecommerce sales extract.

Source (external, not invented):
  https://www.kaggle.com/datasets/shilongzhuang/-women-clothing-ecommerce-sales-data

Requires the `kaggle` CLI (pip install kaggle) and ~/.kaggle/kaggle.json
from https://www.kaggle.com/settings (API token). Never commit that file.

Usage (from repo root):
  .venv/bin/python -m app.kaggle_sample
"""

from __future__ import annotations

import csv
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "apparel"
FULL_CSV = OUT_DIR / "kaggle_women_clothing_sales.csv"
SKU_CSV = OUT_DIR / "kaggle_sku_799.csv"
DATASET = "shilongzhuang/-women-clothing-ecommerce-sales-data"
SOURCE_SKU = "799"


def _convert(raw_csv: Path) -> tuple[int, int]:
    rows = list(csv.DictReader(raw_csv.open(encoding="utf-8-sig")))
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    def write(path: Path, selected: list[dict]) -> None:
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["date", "product", "price", "quantity", "invoice"])
            for row in selected:
                writer.writerow(
                    [
                        row["order_date"].strip(),
                        row["sku"].strip(),
                        row["unit_price"].strip(),
                        row["quantity"].strip(),
                        row["order_id"].strip(),
                    ]
                )

    write(FULL_CSV, rows)
    sku_rows = [row for row in rows if row["sku"].strip() == SOURCE_SKU]
    write(SKU_CSV, sku_rows)
    return len(rows), len(sku_rows)


def download() -> tuple[int, int]:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        cmd = [
            sys.executable,
            "-m",
            "kaggle",
            "datasets",
            "download",
            "-d",
            DATASET,
            "-p",
            str(tmp_path),
        ]
        try:
            subprocess.run(cmd, check=True)
        except FileNotFoundError as exc:
            raise SystemExit(
                "kaggle is not installed. Run: .venv/bin/pip install kaggle"
            ) from exc
        except subprocess.CalledProcessError as exc:
            raise SystemExit(
                "Kaggle download failed. Create ~/.kaggle/kaggle.json from "
                "https://www.kaggle.com/settings (API token)."
            ) from exc
        zips = list(tmp_path.glob("*.zip"))
        if not zips:
            raise SystemExit("Kaggle download produced no zip file.")
        with zipfile.ZipFile(zips[0]) as archive:
            archive.extractall(tmp_path)
        raw = next(tmp_path.glob("*.csv"), None)
        if raw is None:
            raise SystemExit("Zip had no CSV.")
        return _convert(raw)


def main() -> None:
    total, sku = download()
    print(f"Wrote {total} rows to {FULL_CSV}")
    print(f"Wrote {sku} rows for SKU {SOURCE_SKU} to {SKU_CSV}")


if __name__ == "__main__":
    main()
