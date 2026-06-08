"""
Combina crops_sos_mce_all.csv e crops_sos_eos_50_doy.csv e produce un CSV
con 3 campi: NUTS_CODE, SOS, METHOD.

SOS = media (arrotondata a intero) dei valori MEDIAN (da mce) o DOY (da
50_doy), calcolata su tutti gli anni disponibili per ciascuna coppia
(NUTS_CODE, METHOD). I valori in input sono codificati come YYDDD: per
la media si usa solo la parte DDD (ultime 3 cifre), che puo' essere > 366
nei casi di stagione a cavallo di due anni.
"""

import argparse
from pathlib import Path

import pandas as pd


def is_valid_nuts(code) -> bool:
    """Filtra codici NUTS corrotti tipo 'Dec-00' (autoformat Excel)."""
    if pd.isna(code):
        return False
    return "-" not in str(code)


def main(mce_path: str, doy_path: str, out_path: str) -> None:
    mce = pd.read_csv(mce_path)
    doy = pd.read_csv(doy_path)

    # Fix autoformat Excel: "Dec-00" -> "DEC0"
    n_fixed_mce = (mce["IDREGION"] == "Dec-00").sum()
    n_fixed_doy = (doy["NUTS_CODE"] == "Dec-00").sum()
    mce["IDREGION"] = mce["IDREGION"].replace({"Dec-00": "DEC0"})
    doy["NUTS_CODE"] = doy["NUTS_CODE"].replace({"Dec-00": "DEC0"})
    if n_fixed_mce or n_fixed_doy:
        print(f"Sostituite 'Dec-00' -> 'DEC0': "
              f"{n_fixed_mce} righe in mce, {n_fixed_doy} righe in doy")

    # Deduplica righe esatte (il doy ha repliche 7x)
    before = len(doy)
    doy = doy.drop_duplicates()
    print(f"Deduplicato doy: {before} -> {len(doy)} righe")

    # Uniformo i due file su (NUTS_CODE, CROP, VALUE, METHOD)
    m1 = (mce.rename(columns={"IDREGION": "NUTS_CODE", "MEDIAN": "VALUE"})
              [["NUTS_CODE", "CROP", "VALUE", "METHOD"]])
    m1["SOURCE"] = "mce"

    m2 = (doy.rename(columns={"DOY": "VALUE"})
              [["NUTS_CODE", "CROP", "VALUE", "METHOD"]])
    m2["SOURCE"] = "doy"

    data = pd.concat([m1, m2], ignore_index=True)

    # Pulizia: VALUE e METHOD non nulli
    before = len(data)
    data = data[data["VALUE"].notna() & data["METHOD"].notna()]
    print(f"Pulizia VALUE/METHOD nulli: {before} -> {len(data)} righe")

    # Parte DDD = ultime 3 cifre del codice YYDDD
    data["DDD"] = data["VALUE"].astype(int) % 1000

    # Media per (NUTS_CODE, CROP, METHOD) -> arrotondata a intero
    out = (data.groupby(["NUTS_CODE", "CROP", "METHOD"], as_index=False)["DDD"]
                .mean()
                .rename(columns={"DDD": "SOS"}))
    out["SOS"] = out["SOS"].round().astype(int)
    out = (out[["NUTS_CODE", "CROP", "SOS", "METHOD"]]
              .sort_values(["NUTS_CODE", "CROP", "METHOD"]))

    out.to_csv(out_path, index=False)
    print(f"Scritte {len(out)} righe -> {out_path}")
    print(f"\nDistribuzione per METHOD:")
    print(out["METHOD"].value_counts().to_string())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mce", required=True, help="crops_sos_mce_all.csv")
    p.add_argument("--doy", required=True, help="crops_sos_eos_50_doy.csv")
    p.add_argument("--out", required=True, help="Output CSV path")
    args = p.parse_args()
    main(args.mce, args.doy, args.out)
