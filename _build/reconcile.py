"""Independent pandas check of every number the dashboards will show. Run it FIRST, before designing titles:
its output is the expected text for each title and card (paste it into sample="..." in build_workbook.py), and
afterwards it is the evidence for the scorecard's "data trust" criterion.

Reference: RetailPulse-Tableau/_build/reconcile.py.
"""
from __future__ import annotations

import pandas as pd

rows: list[tuple[str, str, str]] = []


def add(page: str, item: str, value: str) -> None:
    rows.append((page, item, value))


# TODO: load the same source as build_extract.py and compute each KPI, breakdown and title number, e.g.
# df = pd.read_parquet(...)
# add("1", "Revenue, latest YTD vs same months last year", f"₹{cy/1e7:.2f} Cr, {cy/py-1:+.1%}")

for page, item, value in rows:
    print(f"[{page}] {item}: {value}")
