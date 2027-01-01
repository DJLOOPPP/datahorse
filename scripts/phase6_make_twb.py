#!/usr/bin/env python3
"""Build the combined six-theme Tableau workbook from real ADS CSV files."""
from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_tableau_theme_workbooks import (  # noqa: E402
    ROOT_TWB,
    THEMES,
    build_workbook,
    prepare_theme,
    write_workbook,
)


def main():
    themes = [prepare_theme(theme) for theme in THEMES]
    root = build_workbook(themes, "../../data/tableau")
    write_workbook(root, ROOT_TWB)
    print(
        f"wrote {ROOT_TWB}: datasources={len(themes)} "
        f"worksheets={sum(len(t['sheets']) for t in themes)} dashboards={len(themes)}"
    )


if __name__ == "__main__":
    main()
