"""
Genera un file .bat (DOS) con una riga per ogni permutazione dei
parametri di tts_launcher.py.

Parametri posizionali:
    1) year         2017..2023
    2) method       0, 1, 2
    3) nuts_code    ITC4, LV00, ES61, FRB0, RO41, TR51, LT02
    4) crop_id      1110, 1120, 1130, 1320, 1410, 1420, 1430
    5) chart_type   fissato a 1
    6) end_dekad    fissato a 27
"""
import os
from itertools import product
from pathlib import Path
import pandas as pd


temp_workspace = 'X:/dev/thermal_time_series/thermal_sum/data'
PYTHON  = r"C:\Apps\Python39\python.exe"
LAUNCH  = r"X:\dev\thermal_time_series\thermal_sum\tts_launcher.py"
CROP_CSV_PATH = temp_workspace_input = temp_workspace + os.sep + 'input' + os.sep + 'crop_nuts_csv'

YEARS   = range(2026,2027)                                       # 2017..2023
METHODS = (2,)
NUTS    = ("ITC4", "LV00", "ES61", "FRB0", "RO41", "TR51")
# CROPS   = (1110, 1120, 1130, 1320, 1410, 1420, 1430)
CROPS   = (1110,)
CHART   = 1
DEKAD   = 99

OUTFILE = Path("tts_run_all.bat")


def build_batch() -> str:
    lines = [
        "@echo off",
        "setlocal",
        "rem Auto-generated batch: tutte le permutazioni di tts_launcher.py",
        "",
    ]
    total = 0
    for crop in CROPS:
        nuts_crop_df = pd.read_csv(os.path.join(CROP_CSV_PATH, 'NUTS2_' + str(crop) + '.csv'))
        NUTS = [nt for nt in list(nuts_crop_df['IDREGION'])]
        for year, method, nuts in product(YEARS, METHODS, NUTS):
            lines.append(
                f'"{PYTHON}" "{LAUNCH}" '
                f"{year} {method} {nuts} {crop} {CHART} {DEKAD}"
            )
            total += 1

    lines.append("")
    lines.append(f"echo Done: {total} esecuzioni completate.")
    lines.append("endlocal")
    return "\r\n".join(lines) + "\r\n"


if __name__ == "__main__":
    OUTFILE.write_text(build_batch(), encoding="ascii")
    print(f"Scritto {OUTFILE}")
