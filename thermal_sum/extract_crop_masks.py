#!/usr/bin/env python3
"""
Extract individual crop type masks from a GeoTIFF raster.

This script reads a crop type raster and creates a separate binary mask
for each crop code specified in a text file. Uses dask and rioxarray
for memory-efficient processing of large rasters.
"""

import os
from pathlib import Path

import dask
import numpy as np
import rioxarray
import xarray as xr
from dask.diagnostics import ProgressBar


def parse_crop_codes(codes_file="X:\\dev\\thermal_time_series\\thermal_sum\\conf\\crop_type_codes.txt") -> dict[int, str]:
    """
    Parse crop codes from a text file.

    Expected format: CODE;CROP (with header line)

    Args:
        codes_file: Path to the crop codes text file

    Returns:
        Dictionary mapping crop codes to crop names
    """
    crop_codes = {}
    with open(codes_file, 'r') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('CODE'):
                continue
            parts = line.split(';')
            if len(parts) >= 2:
                try:
                    code = int(parts[0])
                    name = parts[1]
                    crop_codes[code] = name
                except ValueError:
                    continue
    return crop_codes


def extract_crop_masks(input_raster: Path, output_dir: Path, crop_codes: dict[int, str], chunk_size: dict = None) -> None:
    """
    Extract binary masks for each crop type from the input raster.

    Args:
        input_raster: Path to input GeoTIFF with crop type codes
        output_dir: Directory for output mask files
        crop_codes: Dictionary mapping crop codes to names
        chunk_size: Dask chunk sizes (default: {'x': 2048, 'y': 2048})
    """
    if chunk_size is None:
        chunk_size = {'x': 8192, 'y': 8192}

    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Loading raster: {input_raster}")
    print(f"Chunk size: {chunk_size}")

    # Open raster with dask chunking for memory-efficient processing
    raster = rioxarray.open_rasterio(
        input_raster,
        chunks=chunk_size,
        lock=False
    )

    print(f"Raster shape: {raster.shape}")
    print(f"Raster CRS: {raster.rio.crs}")
    print(f"Raster dtype: {raster.dtype}")
    print(f"Number of crop codes to extract: {len(crop_codes)}")
    print("-" * 50)

    # Get nodata value if present
    nodata = raster.rio.nodata

    for code, name in crop_codes.items():
        output_file = output_dir / f"{code}_crop.tif"
        print(f"Extracting code {code} ({name}) -> {output_file.name}")

        # Create binary mask: 1 where code matches, 0 elsewhere
        # Use dask delayed computation
        mask = xr.where(raster == code, 1, 0).astype(np.uint8)

        # Preserve spatial attributes
        mask = mask.rio.write_crs(raster.rio.crs)
        mask = mask.rio.write_transform(raster.rio.transform())
        mask = mask.rio.write_nodata(255)  # Use 255 as nodata for uint8

        # Write to GeoTIFF with compression
        # Use COG (Cloud Optimized GeoTIFF) compatible settings
        with ProgressBar():
            mask.rio.to_raster(
                output_file,
                driver="GTiff",
                dtype=np.uint8,
                compress="LZW",
                tiled=True,
                windowed=True,
                blockxsize=16384,
                blockysize=16384,
                lock=False
            )

        print(f"  -> Saved: {output_file}")

    print("-" * 50)
    print("Extraction complete!")


def main():
    # Define paths
    base_dir = Path(__file__).parent
    data_dir = base_dir / "data" / "input" / "copernicus_cty"
    # output_dir = base_dir / "data" / "output" / "crop_masks"
    # input_rasters = [data_dir / "HRLVLCC_CTY_v01_year_S2023-HR.tif", data_dir / "HRLVLCC_CTY_v01_year_S2022-HR.tif", data_dir / "HRLVLCC_CTY_v01_year_S2021-HR.tif", data_dir / "HRLVLCC_CTY_v01_year_S2020-HR.tif", data_dir / "HRLVLCC_CTY_v01_year_S2019-HR.tif", data_dir / "HRLVLCC_CTY_v01_year_S2018-HR.tif", data_dir / "HRLVLCC_CTY_v01_year_S2017-HR.tif"]
    input_rasters = [data_dir / "HRLVLCC_CTY_v01_year_S2023-HR.tif"]
    for in_rst in input_rasters:

        # input_raster = data_dir / "HRLVLCC_CTY_v01_year_S2021-HR.tif"
        input_raster = in_rst
        output_lc_dir = "LC_20" + str(in_rst)[-9:-7]
        output_dir = base_dir / "data" / "output" / "crop_masks" / output_lc_dir
        codes_file = "X:\\dev\\thermal_time_series\\thermal_sum\\conf\\crop_type_codes.txt"

        # Validate input files exist
        if not input_raster.exists():
            raise FileNotFoundError(f"Input raster not found: {input_raster}")
        # if not codes_file.exists():
        #     raise FileNotFoundError(f"Crop codes file not found: {codes_file}")

        # Parse crop codes
        crop_codes = parse_crop_codes()
        print(f"Found {len(crop_codes)} crop codes: {list(crop_codes.keys())}")

        # Extract masks
        # Adjust chunk size based on available memory and raster size
        # For 10m resolution Europe-wide rasters, consider larger chunks
        chunk_size = {'x': 16384, 'y': 16384}

        extract_crop_masks(
            input_raster=input_raster,
            output_dir=output_dir,
            crop_codes=crop_codes,
            chunk_size=chunk_size
        )

if __name__ == "__main__":
    main()
