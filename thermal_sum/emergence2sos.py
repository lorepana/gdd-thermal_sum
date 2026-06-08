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
import glob
from dask.distributed import Client
# client = Client(n_workers=4, threads_per_worker=2, memory_limit="16GB")
# print(client.dashboard_link)

#input files and paths configuration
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

crop_skip_list = []
year_skip_list = []

#crop types codes
crop_type_codes = {'wheat' : 1110, 'barley': 1120, 'grain_maize' : 1130, 'sugar_beet': 1320, 'soybeans' : 1420, 'sunflower': 1410, 'rapeseed': 1430}

country_codes_list = [
    'AT', 'BE', 'BG', 'CY', 'CZ', 'DE', 'DK', 'EE', 'ES',
    'FR', 'EL', 'HR', 'HU', 'IE', 'IT', 'LT', 'LU', 'LV', 'MT',
    'NL', 'PL', 'PT', 'RO', 'SE', 'SI', 'SK', 'UK', 'UA', 'UKR', 'TR'
]

crop_mce_geotiff_list = [str(workspace_input_mce + os.sep + img) for img in
                sorted(os.listdir(workspace_input_mce))]

print(crop_mce_geotiff_list)


def doy2date(doy, year):

    date = datetime.strptime(f"{year}-{doy}", "%Y-%j")
    return date.date()

def get_feature_extent(shapefile_path, feature_id):
    """
    Read a polygon shapefile, select a feature by an ID, and retrieve its extent.

    :param shapefile_path: Path to the polygon shapefile
    :param feature_id: The ID of the feature to select
    :return: A tuple representing the geographic extent (minx, miny, maxx, maxy)
    """
    # Load the shapefile into a GeoDataFrame
    gdf = gpd.read_file(shapefile_path)

    # Select the feature by ID
    selected_feature = gdf[gdf['IDREGION'] == feature_id]

    # Check if the feature was found
    if selected_feature.empty:
        raise ValueError(f"No feature with ID {feature_id} found in the shapefile.")

    # Retrieve the geographic extent of the selected feature
    extent = list(selected_feature.total_bounds)  # returns (minx, miny, maxx, maxy)

    return extent

def create_crop_emergence_masked(input_mce_rst, cty_mask, output_masked_mce_rst):

    da_mce = rioxarray.open_rasterio(input_mce_rst, chunks={'x': 16384, 'y': 16384}, lock=False).astype("uint16")
    da_cty = rioxarray.open_rasterio(cty_mask, chunks={'x': 16384, 'y': 16384}, lock=False).astype("uint8")
    # da_mask_aligned = da_cty.rio.reproject_match(da_mce)

    da_masked = da_mce.where(da_cty == 1, other=0)
    print(da_masked)
    with ProgressBar():
        da_masked.rio.to_raster(
            output_masked_mce_rst,
            driver="GTiff",
            dtype=np.uint16,
            nodata=0,
            compress="LZW",
            tiled=True,
            windowed=True,  # scrive tile per tile senza caricare tutto in RAM
            blockxsize=16384,
            blockysize=16384,
            # lock=dask.utils.SerializableLock()
            lock=False
        )
    da_mce.close()
    da_masked.close()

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
    masked_doy_array = ds_ram.mce.where(ds_ram.nuts_mask == nuts_idx).values
    #print(masked_doy_array)
    masked_doy_array_cleaned = masked_doy_array[~np.isnan(masked_doy_array) & (masked_doy_array != 0) & (masked_doy_array < 40000)]
    masked_doy_array_cleaned = np.where(masked_doy_array_cleaned > ((ref_year - 2000) * 1000), masked_doy_array_cleaned - 635, masked_doy_array_cleaned)  #Normalizza sull'anno il valore del doy così da ottenere un continuum della distribuziuone e poter calcolare i percentili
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



for yr in range(2021, 2024):

    #### CREATION of MCE CROP MASKED'

    print('reference year: ' + str(yr))

    # for mce_rst in crop_mce_geotiff_list:
    #     ref_year = os.path.basename(mce_rst)[(len(os.path.basename(mce_rst)) - 11):-7]
    #
    #     if str(ref_year) == str(yr):
    #         for key, value in crop_type_codes.items():
    #             print('reference crop: ' + key + ' - ' + str(yr))
    #             print ('Processing masking raster: ' + os.path.basename(mce_rst))
    #             create_crop_emergence_masked(mce_rst, workspace_input_ct + os.sep + 'LC_' + str(yr) + os.sep + str(value) + '_crop.tif', workspace_output_mce_masked + os.sep + str(yr) + os.sep + 'mce_crop_' + str(value) + '.tif')


    #### CREATION of SOS CSV

    for key, value in crop_type_codes.items():

        skip = False

        for cr, yz in zip(crop_skip_list,year_skip_list):
            if value == cr and yr == yz:
                skip = True

        if skip == True:
            continue

        else:

            values_dict = {'IDREGION': [], 'MEDIAN': [], 'PERC15': [], 'PERC25': [], 'PERC75': [], 'MIN': [], 'MAX': [],
                           'YEAR': [], 'CROP': []}
            print('Processing ' + key + ' - ' + str(value))
            mce_crop_msk =  workspace_output_mce_masked + os.sep + str(yr) + os.sep + 'mce_crop_' + str(value) + '.tif'
            da_admin_nuts2 = rioxarray.open_rasterio(admin_nuts2, chunks={'x': 4096, 'y': 4096}, lock=False).astype("uint16")
            da_mce_crop_msk = rioxarray.open_rasterio(mce_crop_msk, chunks={'x': 4096, 'y': 4096}, lock=False).astype("uint16")

            print('Filtering values for mce mask where == 65535....')
            # da_mce_crop_msk = da_mce_crop_msk.where(da_mce_crop_msk < 60000, da_mce_crop_msk, 0)
            ds_mce_crop_msk = da_mce_crop_msk.to_dataset("band").astype("uint16")
            ds_mce_crop_msk = ds_mce_crop_msk.rename({1: 'mce'})


            print('Aligning rasters as they have different extensions ... ')
            #ds_mce_crop_msk, da_admin_nuts2 = xr.align(ds_mce_crop_msk, da_admin_nuts2, join="inner")
            nuts_bounds = da_admin_nuts2.rio.bounds()
            mce_bounds = ds_mce_crop_msk.rio.bounds()
            minx = np.max([nuts_bounds[0],mce_bounds[0]])
            miny = np.max([nuts_bounds[1],mce_bounds[1]])
            maxx = np.min([nuts_bounds[2],mce_bounds[2]])
            maxy = np.min([nuts_bounds[3],mce_bounds[3]])

            ds_mce_crop_msk_clipped = ds_mce_crop_msk.rio.clip_box(
                minx=minx,
                miny=miny,
                maxx=maxx,
                maxy=maxy
            )

            da_admin_nuts2_clipped = da_admin_nuts2.rio.clip_box(
                minx=minx,
                miny=miny,
                maxx=maxx,
                maxy=maxy
            )

            print('Adding aligned NUTS masks as coordinate of emergence dataset....')
            ds_mce_crop_msk_clipped.coords['nuts_mask'] = (('y', 'x'), da_admin_nuts2_clipped.sel(band=1).data)

            print('Crop mask emergence dataset:')
            print(ds_mce_crop_msk_clipped)

            # Begin the iteration on NUTS extents to keep DS size manageable
            df_idreegion_map = pd.read_csv(admin_mapping_file_nuts2, sep=';')

            for index, row in df_idreegion_map.iterrows():
                idregion, idmap = row["IDREGION"], row["LUT_ID"]
                gpdf = gpd.read_file(admin_nuts2_shp)
                feature = gpdf[gpdf["IDREGION"] == idregion]
                minx, miny, maxx, maxy = feature.total_bounds
                print('Bound retrieved for region: ' + idregion + ' -> ' + str(minx) + ', ' +
                      str(miny) + ', ' + str(maxx) + ', ' + str(maxy))

                #Clip on the nuts
                ds_mce_crop_msk_nuts = ds_mce_crop_msk_clipped.rio.clip_box(
                    minx=minx,
                    miny=miny,
                    maxx=maxx,
                    maxy=maxy
                )

                print('Extracting sos for NUTS')
                dict_sos_nuts2 = extract_sos_for_nuts(
                    ds=ds_mce_crop_msk_nuts,
                    # nuts_mask_name='nuts2_mask',
                    mapping_file=admin_mapping_file_nuts2,
                    nuts_level_name='NUTS2',
                    crop_type_id=value,
                    ref_year=yr,
                    nuts_idx=idmap,
                    idregion=idregion
                )

                print(dict_sos_nuts2)
                if dict_sos_nuts2["MEDIAN"] > 0:
                    values_dict["IDREGION"].append(dict_sos_nuts2["IDREGION"])
                    values_dict['MEDIAN'].append(dict_sos_nuts2["MEDIAN"])
                    values_dict['PERC15'].append(dict_sos_nuts2["PERC15"])
                    values_dict['PERC25'].append(dict_sos_nuts2["PERC25"])
                    values_dict['PERC75'].append(dict_sos_nuts2["PERC75"])
                    values_dict['MIN'].append(dict_sos_nuts2["MIN"])
                    values_dict['MAX'].append(dict_sos_nuts2["MAX"])
                    values_dict['YEAR'].append(dict_sos_nuts2["YEAR"])
                    values_dict['CROP'].append(dict_sos_nuts2["CROPID"])

            df_emergence_sos = pd.DataFrame.from_dict(values_dict)
            df_emergence_sos.dropna(inplace=True)

            df_emergence_sos.to_csv(
                workspace_output + os.sep + 'sos_eos/mce' + os.sep +  str(yr) + os.sep
                     + str(key) + '_MCE_SOS_' + str(yr) + '.csv')
