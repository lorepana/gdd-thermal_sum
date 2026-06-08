"""
Aggiunge le colonne METHOD e DOY a un CSV con coppie SOS_DEKAD/EOS_DEKAD
(eventualmente SOS_2_DEKAD/EOS_2_DEKAD) espresse in dekad per diverse
combinazioni NUTS / CROP / YEAR.

Convenzioni:
- Dekad: periodo di 10 giorni a partire dal 1 gennaio (1..36).
- "YEAR" e' l'anno di fine stagione (raccolto).
- SOS > EOS  -> stagione che attraversa il capodanno: la SOS cade in
                (YEAR - 1).
- DOY codificato come stringa "YYDDD" dove YY sono le ultime due cifre
  di (YEAR - 1) e DDD e' il giorno dell'anno contato a partire dal
  1 gennaio di (YEAR - 1). Per le stagioni interamente in YEAR si
  somma quindi 365 (o 366 se YEAR-1 e' bisestile).
"""

import argparse
import calendar
import math
from datetime import datetime

import pandas as pd


# Nomi colonna nel CSV in input
COL_SOS = "SOS_DEKAD"
COL_EOS = "EOS_DEKAD"
COL_SOS2 = "SOS_2_DEKAD"
COL_EOS2 = "EOS_2_DEKAD"
COL_YEAR = "YEAR"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def dekad_to_date(dekad: int, year: int):
    """Primo giorno di calendario del dekad indicato (segue dekad2date)."""
    dekad = int(dekad)
    month = math.ceil(dekad / 3)
    day = [1, 11, 21][(dekad % 3) - 1]
    return datetime(year, month, day).date()


def dekad_to_doy(dekad: int, year: int) -> int:
    """DOY (1..365/366) del primo giorno del dekad nell'anno indicato."""
    return dekad_to_date(dekad, year).timetuple().tm_yday


def season_length(sos: int, eos: int) -> int:
    """Numero di dekad in [SOS..EOS], gestendo il wrap quando SOS > EOS."""
    sos, eos = int(sos), int(eos)
    if sos <= eos:
        return eos - sos + 1
    return (36 - sos) + eos + 1


def is_filled(value) -> bool:
    """True se la cella non e' NaN ne' stringa vuota / whitespace."""
    if value is None:
        return False
    if isinstance(value, float) and math.isnan(value):
        return False
    return str(value).strip() != ""


# ---------------------------------------------------------------------------
# Core
# ---------------------------------------------------------------------------
def compute_method_and_doy(row):
    """Ritorna (method, doy_string) per la riga, oppure (None, None) se
    la riga va saltata (SOS vuota o EOS mancante)."""
    sos, eos = row.get(COL_SOS), row.get(COL_EOS)
    sos2, eos2 = row.get(COL_SOS2), row.get(COL_EOS2)

    # 1) SOS vuota -> salta la riga
    if not is_filled(sos):
        return None, None

    sos = int(float(sos))
    eos = int(float(eos)) if is_filled(eos) else None

    # 2) Scelta della main season (solo se SOS_2 e EOS_2 sono entrambi
    #    popolati; vince quella con piu' dekad).
    main_sos, main_eos, source = sos, eos, "SOS_EOS"
    if is_filled(sos2) and is_filled(eos2):
        sos2_i, eos2_i = int(float(sos2)), int(float(eos2))
        if eos is None or season_length(sos2_i, eos2_i) > season_length(sos, eos):
            main_sos, main_eos, source = sos2_i, eos2_i, "SOS2_EOS2"

    # 3) Calcolo del DOY codificato
    year = int(row[COL_YEAR])
    prev_year = year - 1
    prev_year_length = 366 if calendar.isleap(prev_year) else 365
    yy = f"{prev_year % 100:02d}"

    if main_eos is None:
        # EOS mancante: non si puo' determinare la geometria della
        # stagione, si assume SAME_YEAR usando solo la SOS.
        doy = prev_year_length + dekad_to_doy(main_sos, year)
        case = "SAME_YEAR_NO_EOS"
    elif main_sos > main_eos:
        # Stagione invernale: la SOS e' in (year - 1).
        doy = dekad_to_doy(main_sos, prev_year)
        case = "CROSS_YEAR"
    else:
        # Stagione interamente in `year`: normalizzata in continuo
        # a partire dal 1 gennaio di (year - 1).
        doy = prev_year_length + dekad_to_doy(main_sos, year)
        case = "SAME_YEAR"

    return f"{source}|{case}", f"{yy}{doy:03d}"


def process_csv(input_path: str, output_path: str) -> None:
    df = pd.read_csv(input_path)

    methods, doys = [], []
    for _, row in df.iterrows():
        m, d = compute_method_and_doy(row)
        methods.append(m if m is not None else "")
        doys.append(d if d is not None else "")

    df["METHOD"] = methods
    df["DOY"] = doys
    df.to_csv(output_path, index=False)

    n_total = len(df)
    n_filled = sum(1 for d in doys if d != "")
    print(f"Scritte {n_total} righe -> {output_path}")
    print(f"  con DOY calcolato: {n_filled}")
    print(f"  saltate (METHOD/DOY vuoti): {n_total - n_filled}")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_csv", help="Path del CSV di input")
    parser.add_argument("output_csv", help="Path del CSV di output")
    args = parser.parse_args()
    process_csv(args.input_csv, args.output_csv)
