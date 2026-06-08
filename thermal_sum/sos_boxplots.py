"""
Per ogni coppia (NUTS_CODE/IDREGION, CROP) presente in crops_sos_mce_all.csv
genera un grafico con:
- un boxplot per anno (2017..2023) costruito da MEDIAN/PERC15/PERC25/PERC75/MIN/MAX
- scatter dei DOY corrispondenti da crops_sos_eos_50_doy.csv
- linea orizzontale costante presa da arable_sos_eos_nuts2_doy.csv
  (abbinata solo sul NUTS, anno 2023 esteso a tutti gli anni)

I valori DOY sono codificati YYDDD; sull'asse Y si plotta solo la parte
DDD mappata su un anno di riferimento, cosi' i box di anni diversi sono
direttamente confrontabili.
"""

import argparse
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages

YEARS = list(range(2017, 2024))           # 2017..2023
REF_YEAR = 2017                           # anno di riferimento per l'asse Y
STAT_COLS = ["MEDIAN", "PERC15", "PERC25", "PERC75", "MIN", "MAX"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def yyddd_to_virtual_date(value):
    """Mappa un YYDDD su una data 'virtuale' nell'anno REF_YEAR.
    Ignora YY: conta DDD giorni dal 1 gennaio di REF_YEAR (overflow
    nell'anno successivo gestito automaticamente da pandas).
    DDD > 365/366 entrano nel REF_YEAR+1 (es. DDD=446 -> 21 mar REF_YEAR+1)."""
    if pd.isna(value):
        return pd.NaT
    ddd = int(value) % 1000
    return pd.Timestamp(REF_YEAR, 1, 1) + pd.Timedelta(days=ddd - 1)


def _format_y_month(x, _pos):
    """Formatter asse Y: 'Mar' per REF_YEAR, 'Mar+1' per REF_YEAR+1, ecc."""
    d = mdates.num2date(x)
    suffix = "" if d.year == REF_YEAR else f"+{d.year - REF_YEAR}"
    return f"{d.strftime('%b')}{suffix}"


def load_data(mce_path, doy_path, arable_path):
    mce = pd.read_csv(mce_path)
    doy = pd.read_csv(doy_path)
    arable = pd.read_csv(arable_path)

    # Fix autoformat Excel: "Dec-00" -> "DEC0"
    n_mce = (mce["IDREGION"] == "Dec-00").sum()
    n_doy = (doy["NUTS_CODE"] == "Dec-00").sum()
    n_ar  = (arable["NUTS_CODE"] == "Dec-00").sum()
    mce["IDREGION"] = mce["IDREGION"].replace({"Dec-00": "DEC0"})
    doy["NUTS_CODE"] = doy["NUTS_CODE"].replace({"Dec-00": "DEC0"})
    arable["NUTS_CODE"] = arable["NUTS_CODE"].replace({"Dec-00": "DEC0"})
    if n_mce + n_doy + n_ar:
        print(f"[info] Sostituite 'Dec-00' -> 'DEC0': "
              f"{n_mce} mce, {n_doy} doy, {n_ar} arable")

    # Conversione YYDDD -> virtual date
    for c in STAT_COLS:
        mce[c + "_VDATE"] = mce[c].apply(yyddd_to_virtual_date)
    doy["DOY_VDATE"] = doy["DOY"].apply(yyddd_to_virtual_date)
    arable["DOY_VDATE"] = arable["DOY"].apply(yyddd_to_virtual_date)

    return mce, doy, arable


# ---------------------------------------------------------------------------
# Plotting
# ---------------------------------------------------------------------------
def make_plot(ax, nuts, crop, mce_sub, doy_sub, arable_vdate):
    """Costruisce un singolo grafico sulla Axes data. Ritorna True se
    almeno un boxplot e' stato disegnato."""
    boxes, positions = [], []
    perc15_xs, perc15_ys = [], []

    for year in YEARS:
        row = mce_sub[mce_sub["YEAR"] == year]
        if row.empty:
            continue
        r = row.iloc[0]
        if any(pd.isna(r[c + "_VDATE"]) for c in STAT_COLS):
            continue
        boxes.append({
            "med":    mdates.date2num(r["MEDIAN_VDATE"]),
            "q1":     mdates.date2num(r["PERC25_VDATE"]),
            "q3":     mdates.date2num(r["PERC75_VDATE"]),
            "whislo": mdates.date2num(r["MIN_VDATE"]),
            "whishi": mdates.date2num(r["MAX_VDATE"]),
            "fliers": [],   # PERC15 lo disegniamo a parte
        })
        positions.append(year)
        perc15_xs.append(year)
        perc15_ys.append(mdates.date2num(r["PERC15_VDATE"]))

    if not boxes:
        return False

    ax.bxp(
        boxes,
        positions=positions,
        widths=0.55,
        showfliers=False,
        patch_artist=True,
        boxprops=dict(facecolor="#cfe2f3", edgecolor="#1f3a93", linewidth=1.0),
        whiskerprops=dict(color="#1f3a93", linewidth=1.0),
        capprops=dict(color="#1f3a93", linewidth=1.0),
        medianprops=dict(color="#1f3a93", linewidth=1.8),
    )

    # PERC15 come marker addizionale (tick orizzontale corto)
    ax.scatter(perc15_xs, perc15_ys, marker="_", s=200,
               color="#1f3a93", linewidths=1.2,
               label="PERC15", zorder=3)

    # Scatter dei DOY osservati (solo coppie NUTS/CROP/YEAR matching)
    if not doy_sub.empty:
        ax.scatter(
            doy_sub["YEAR"],
            mdates.date2num(doy_sub["DOY_VDATE"]),
            color="#d62728", s=45, zorder=5,
            edgecolors="white", linewidths=0.8,
            label="DOY (50% threshold)"
        )

    # Linea costante arable
    if arable_vdate is not None and pd.notna(arable_vdate):
        ax.axhline(
            mdates.date2num(arable_vdate),
            color="#2ca02c", linestyle="--", linewidth=1.5,
            label="Arable ref. (2023)"
        )

    # Estetica
    ax.set_xticks(YEARS)
    ax.set_xticklabels([str(y) for y in YEARS])
    ax.set_xlim(YEARS[0] - 0.5, YEARS[-1] + 0.5)
    ax.set_xlabel("YEAR")

    ax.yaxis_date()
    ax.yaxis.set_major_locator(mdates.MonthLocator())
    ax.yaxis.set_major_formatter(plt.FuncFormatter(_format_y_month))
    ax.set_ylabel("SOS (giorno della stagione)")

    ax.set_title(f"{nuts}  -  CROP {crop}", fontsize=11)
    ax.grid(True, axis="y", alpha=0.3, linestyle=":")
    ax.legend(loc="best", fontsize=8, framealpha=0.9)
    return True


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main(mce_path, doy_path, arable_path, outdir, only_crops=None):
    mce, doy, arable = load_data(mce_path, doy_path, arable_path)

    # arable -> map NUTS_CODE -> virtual date (un solo anno=2023)
    arable_map = (
        arable.drop_duplicates("NUTS_CODE")
              .set_index("NUTS_CODE")["DOY_VDATE"]
              .to_dict()
    )

    # Pre-grouping: una volta sola, anziche' filtrare 62k righe per
    # ogni grafico (1928 grafici -> drasticamente piu' veloce).
    mce_groups = {k: g for k, g in mce.groupby(["IDREGION", "CROP"], sort=False)}
    doy_groups = {k: g for k, g in doy.groupby(["NUTS_CODE", "CROP"], sort=False)}

    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)

    crops = sorted(mce["CROP"].unique())
    if only_crops:
        crops = [c for c in crops if c in only_crops]

    for crop in crops:
        # Coppie (region, crop) presenti nel mce per questo crop
        regions = sorted({k[0] for k in mce_groups if k[1] == crop})

        pdf_path = out / f"boxplots_crop_{crop}.pdf"
        n_pages = 0
        with PdfPages(pdf_path) as pdf:
            for region in regions:
                mce_sub = mce_groups.get((region, crop))
                doy_sub = doy_groups.get((region, crop))
                if doy_sub is None:
                    doy_sub = doy.iloc[0:0]
                arable_val = arable_map.get(region)

                fig, ax = plt.subplots(figsize=(10, 5.5))
                ok = make_plot(ax, region, crop, mce_sub, doy_sub, arable_val)
                if ok:
                    fig.tight_layout()
                    pdf.savefig(fig)
                    n_pages += 1
                plt.close(fig)
        print(f"  CROP {crop}: {n_pages} pagine -> {pdf_path}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mce", required=True, help="crops_sos_mce_all.csv")
    p.add_argument("--doy", required=True, help="crops_sos_eos_50_doy.csv")
    p.add_argument("--arable", required=True, help="arable_sos_eos_nuts2_doy.csv")
    p.add_argument("--outdir", required=True, help="cartella di output per i PDF")
    p.add_argument("--crops", nargs="+", type=int, default=None,
                   help="opzionale: limita a specifici CROP (es. --crops 1410 1420)")
    args = p.parse_args()
    main(args.mce, args.doy, args.arable, args.outdir, only_crops=args.crops)
