import os
import sys
import timeit
import shutil as sh
from datetime import datetime
import numpy
from osgeo import gdal
from rum_utility import RumObject
from globecast_geodesy import Geodesy
import pandas as pd
import numpy as np
import geopandas as gpd
import xarray as xr
from datetime import datetime
import matplotlib.pyplot as plt
import rasterio
from rasterio.enums import Resampling
# from rasterio.warp import reproject, Resampling
import rioxarray
import dask
from dask.diagnostics import ProgressBar

workspace = 'X:/dev/thermal_time_series/thermal_sum/data'
workspace_input = workspace + os.sep + 'input'
workspace_output = workspace + os.sep + 'output'

arable_afi_rst = workspace_input + os.sep + '1003_AFI.tif'
admin_nuts2 = workspace_input + os.sep + 'NUTS2_10m_5.tif'
admin_nuts3 = workspace_input + os.sep + 'NUTS3.tif'
admin_mapping_file_nuts2 = workspace_input + os.sep + 'NUTS2_EUCORE.txt'
admin_mapping_file_nuts3 = workspace_input + os.sep + 'NUTS3.txt'
admin_nuts2_shp = workspace_input + os.sep + 'LEVEL_2_CLIP_2024.shp'
admin_nuts3_shp = workspace_input + os.sep + 'LEVEL_3.shp'

workspace_input_ct = workspace_input + os.sep + 'copernicus_cty'


workspace_input_mce = workspace_input + os.sep + 'copernicus_mce'
workspace_output_mce_masked = workspace_input_mce + os.sep + 'masked_mce'


workspace_input_ct = workspace_input + os.sep + 'copernicus_cty'


#crop types codes
crop_type_codes = {'wheat' : 1110, 'barley': 1120, 'grain_maize' : 1130, 'sugar_beet': 1320, 'soybeans' : 1420, 'sunflower': 1410, 'rapeseed': 1430}

country_codes_list = [
    'AT', 'BE', 'BG', 'CY', 'CZ', 'DE', 'DK', 'EE', 'ES', 'FI',
    'FR', 'EL', 'HR', 'HU', 'IE', 'IT', 'LT', 'LU', 'LV', 'MT',
    'NL', 'PL', 'PT', 'RO', 'SE', 'SI', 'SK', 'UK', 'UA', 'UKR', 'TR'
]

def extract_sos_for_nuts(ds, mapping_file, nuts_level_name, crop_type_id, ref_year, nuts_idx, idregion) -> dict:

    ds_ram = ds.persist()
    print('DS CLIPPED')
    print(ds_ram)
    # Load NUTS lookup table
    # df_nuts_map = pd.read_csv(mapping_file, sep=';')
    # print(f"Loaded {len(df_nuts_map)} {nuts_level_name} regions from lookup file")

    # Get unique NUTS IDs from the raster (excluding 0 = NoData)
    print('Filtering nuts_mask only where the crop is present...')
     # = ds_ram.nuts_mask.where(, ds_ram.nuts_mask, numpy.nan)

    # nuts_mask = nuts_mask.compute()

    # print(nuts_mask_name)
    #
    # print(nuts_mask)
    #
    #
    # unique_nuts_ids = np.unique(nuts_mask.data.flatten())
    # unique_nuts_ids = unique_nuts_ids[unique_nuts_ids > 0]# Remove 0 (NoData)
    # unique_nuts_ids = unique_nuts_ids[unique_nuts_ids < 60000]  # Remove 0 (NoData)
    # print(unique_nuts_ids)
    # print(f"Found {len(unique_nuts_ids)} unique {nuts_level_name} IDs in raster")

    print(nuts_idx, idregion)
    print(ds_ram)
    masked_doy_array = ds_ram.mce.where(ds_ram.nuts_mask == nuts_idx).values



    #print(masked_doy_array)
    masked_doy_array_cleaned = masked_doy_array[~np.isnan(masked_doy_array) & (masked_doy_array != 0) & (masked_doy_array < 40000)]
    masked_doy_array_cleaned = np.where(masked_doy_array_cleaned > ((ref_year - 2000) * 1000), masked_doy_array_cleaned - 635, masked_doy_array_cleaned) #Normalizza sull'anno il valore del doy così da ottenere un continuum della distribuziuone e poter calcolare i percentili



    # # Write to GeoTIFF with compression
    # # Use COG (Cloud Optimized GeoTIFF) compatible settings
    # with ProgressBar():
    #     masked_doy_array_cleaned.rio.to_raster(
    #         workspace_output + os.sep + 'LV00_MCE.tif',
    #         driver="GTiff",
    #         dtype=np.uint16,
    #         compress="LZW",
    #         tiled=True,
    #         windowed=True,
    #         blockxsize=512,
    #         blockysize=512,
    #         lock=False
    #     )
    print('Masked/cleaned doy array : ')
    print(masked_doy_array_cleaned)
    if len(masked_doy_array_cleaned) > 0:
        median_doy = np.nanmedian(masked_doy_array_cleaned)
        perc_15th_doy = np.nanquantile(masked_doy_array_cleaned, 0.15)
        perc_25th_doy = np.nanquantile(masked_doy_array_cleaned, 0.25)
        perc_75th_doy = np.nanquantile(masked_doy_array_cleaned, 0.75)
        min_doy = np.nanmin(masked_doy_array_cleaned)
        max_doy = np.nanmax(masked_doy_array_cleaned)

        ds_ram.close()
        masked_doy_array_cleaned = None
        return {'IDREGION': idregion, 'MEDIAN': int(median_doy), 'PERC15': int(perc_15th_doy), 'PERC25': int(perc_25th_doy), 'PERC75': int(perc_75th_doy), 'MIN': int(min_doy), 'MAX': int(max_doy),
                       'YEAR': ref_year, 'CROPID': crop_type_id}
    else:
        ds_ram.close()
        masked_doy_array_cleaned = None
        return {'IDREGION': idregion, 'MEDIAN': -9999, 'PERC15': -9999, 'PERC25': -9999, 'PERC75': -9999, 'MIN': -9999, 'MAX': -9999,
                       'YEAR': ref_year, 'CROPID': crop_type_id}
da_mce_crop_msk = rioxarray.open_rasterio('X:\\dev\\thermal_time_series\\thermal_sum\\argis\\mce_vs_mask\\Extract_mce_1.tif', chunks={'x': 4096, 'y': 4096}, lock=False).astype("uint16")
da_admin_nuts2 = rioxarray.open_rasterio('X:\\dev\\thermal_time_series\\thermal_sum\\data\\input\\NUTS2_LV00.tif', chunks={'x': 4096, 'y': 4096}, lock=False).astype("uint16")
print('Filtering values for mce mask where == 65535....')
# da_mce_crop_msk = da_mce_crop_msk.where(da_mce_crop_msk < 60000, da_mce_crop_msk, 0)
ds_mce_crop_msk = da_mce_crop_msk.to_dataset("band").astype("uint16")
ds_mce_crop_msk = ds_mce_crop_msk.rename({1: 'mce'})
print(ds_mce_crop_msk)
print('Adding aligned NUTS masks as coordinate of emergence dataset....')
ds_mce_crop_msk.coords['nuts_mask'] = (('y', 'x'), da_admin_nuts2.sel(band=1).data)

print('Extracting sos for NUTS')
dict_sos_nuts2 = extract_sos_for_nuts(
    ds=ds_mce_crop_msk,
    # nuts_mask_name='nuts2_mask',
    mapping_file=admin_mapping_file_nuts2,
    nuts_level_name='NUTS2',
    crop_type_id=1110,
    ref_year=2017,
    nuts_idx=31782,
    idregion="LV00"
)
print(dict_sos_nuts2)